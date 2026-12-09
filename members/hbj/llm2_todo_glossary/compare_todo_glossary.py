"""LLM 2차 '할 일 뽑기'에 용어집 번역어를 넣으면 어떻게 되나 (12-09, 한병준). 서비스 코드는 바꾸지 않고 불러 쓰기만 한다.

세 방식을 같은 문장·같은 모델(A.X 4.0 Light 4비트, temperature 0)로 돌려 비교한다.
  A 지금      backend/src/generation._todo_chat 그대로
  B 고정 용어  문장에서 찾은 용어 중 번역 때 고정하는 것(lock)만 '<용어> 영어 → 한국어' 로 덧붙임 + 규칙 7
  C 모든 용어  잠그지 않는 용어(주제 이름: '반품 조건' 같은 것)까지 덧붙임 — 위험을 보이려고 넣은 나쁜 예
  D 안전한 용어 B 에서 서류·운송·조건·결제 수단 이름만, 숫자 패턴·문구 이름 빼고, 용어 하나뿐인 줄에는 안 줌 (B 결과를 보고 만듦)

입력 문장: 평가 목록 eval_v4_dev 의 정답 JSON, backend/_runs 실행 기록(12-08·09), 일부러 만든 까다로운 문장(ADV)
사용 (ws157, 저장소 맨 위에서):
  /data/dgu/miniconda3/envs/tp-serve/bin/python members/hbj/llm2_todo_glossary/compare_todo_glossary.py --out <폴더>
  --static 만 주면 GPU 없이 '프롬프트에 박힌 번역어 ↔ 용어집' 대조와 용어 찾기 통계만 낸다.
"""
from __future__ import annotations

import argparse
import collections
import glob
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(os.environ.get("TRADEPILOT_ROOT") or Path(__file__).resolve().parents[3])
sys.path.insert(0, str(ROOT / "backend" / "src"))
import generation as G  # noqa: E402
from retrieval import Retriever  # noqa: E402

RULE7 = ("\n7. <용어>가 있으면, 할 일에 그 영어 표현을 옮길 때 <용어>의 한국어를 그대로 쓴다. <용어>는 번역을 맞추는 표일 뿐이다. "
         "용어가 있다는 이유로 할 일을 만들지 않고, 용어의 뜻이나 설명을 덧붙이지 않는다.")
MAX_HINTS = 8

# 서비스에서 생길 만한 문제를 일부러 담은 문장 (발주서 po / 송장 inv)
ADV = [
    ("inv", "Returns accepted within 30 days with original packaging."),          # 주제 이름 용어(반품 조건)
    ("inv", "A credit note will be issued for the damaged units."),               # credit note ↔ 신용장(credit)
    ("inv", "Please give us advance notice of any change of consignee."),         # advance notice ↔ 선금(advance)
    ("inv", "Bank charges outside Korea are for the buyer's account."),
    ("inv", "Payment by T/T within 30 days of B/L date."),                        # 숫자 패턴 용어
    ("inv", "Title remains with the seller until paid in full."),
    ("inv", "Freight prepaid. Insurance to be covered by the buyer."),
    ("po", "Please send the B/L, packing list and certificate of origin by courier."),
    ("po", "Partial shipment and transshipment are not allowed."),
    ("po", "Kindly confirm receipt of this PO and quote the PO number on the commercial invoice."),
    ("po", "Shipment must be made under FOB Busan, Incoterms 2020."),
    ("po", "Pre-production samples must be approved before mass production."),
    ("po", "Goods will be inspected by SGS before loading; the inspection certificate must accompany the documents."),
    ("po", "Payment: 30% advance by T/T, balance against copy of B/L."),
]


def docs_from_sources(limit_dev: int):
    out, seen = [], set()

    def add(src, doc):
        if doc.get("doc_type") not in ("invoice", "purchase_order"):
            return
        sents = G.request_sentences(doc)
        if not sents:
            return
        key = json.dumps([s for _, s in sents])
        if key in seen:
            return
        seen.add(key)
        out.append({"src": src, "doc": doc, "sents": sents})

    for i, (kind, s) in enumerate(ADV, 1):
        add(f"ADV{i:02d}", {"doc_type": "purchase_order" if kind == "po" else "invoice", "notes": s})
    for f in sorted(glob.glob(str(ROOT / "backend" / "_runs" / "2026120*" / "*" / "result.json"))):
        try:
            add("run:" + Path(f).parent.name, json.load(open(f, encoding="utf-8")).get("extraction") or {})
        except Exception:  # noqa: BLE001
            pass
    n, dev = 0, ROOT / "members/jongho/vlm_test/eval_v4/data/eval_v4_dev.jsonl"     # 서버에만 있음
    for line in (open(dev, encoding="utf-8") if dev.exists() else []):
        r = json.loads(line)
        before = len(out)
        add("dev:" + r["doc_id"], json.loads(r["target"]))
        n += len(out) > before
        if n >= limit_dev:
            break
    return out


SAFE_CATS = {"trade_document", "transport", "incoterms", "payment_method", "bank"}   # 이름이 있는 것(서류·운송·조건·결제 수단)


def hints_for(R, doc, sents, mode: str):
    """[(영어, 한국어, lock, 분류)] 문장에서 찾은 용어. 품목 용어·한국어가 원문과 같은 것은 뺀다."""
    dt, seen, out = doc.get("doc_type"), set(), []
    for path, s in sents:
        for t in R.find_terms(s, path, dt):
            if t["category"] == "product" or not t["ko"] or t["ko"].strip().lower() == t["matched"].strip().lower():
                continue
            if mode != "all" and not t["lock"]:
                continue
            # D 안전: 서류·운송·조건·결제 수단 이름만. 숫자 패턴(within 30 days)·문구 이름(as your acceptance)은 빼고,
            # 문장이 용어 하나뿐인 줄('Bank Transfer', 'Freight prepaid')에는 주지 않는다 (용어 때문에 할 일을 만듦)
            if mode == "safe" and (t["category"] not in SAFE_CATS or re.search(r"\d", t["ko"])
                                   or len(re.sub(r"[^A-Za-z]", "", s)) <= len(re.sub(r"[^A-Za-z]", "", t["matched"])) + 12):
                continue
            k = t["matched"].lower()
            if k not in seen:
                seen.add(k)
                out.append((t["matched"], t["ko"], t["lock"], t["category"]))
    return out[:MAX_HINTS]


def chat(doc, sents, R, variant):
    base = G._todo_chat(doc, sents)
    if variant == "A":
        return base, []
    mode = {"B": "lock", "C": "all", "D": "safe"}[variant]
    msgs = [{"role": "system", "content": G.TODO_SYSTEM + RULE7}]
    # 예시에도 같은 형식으로 <용어>를 붙여 모델이 쓰는 법을 보게 한다
    ex_docs = [({"doc_type": "purchase_order" if k.startswith("발주서") else "invoice"}, [("notes", s) for s in ss])
               for k, ss, _ in G.TODO_EXAMPLES]
    pairs = list(zip(base[1:-1:2], base[2:-1:2]))
    for (ed, es), (u, a) in zip(ex_docs, pairs):
        h = hints_for(R, ed, es, mode)
        msgs += [{"role": "user", "content": u["content"] + block(h)}, a]
    h = hints_for(R, doc, sents, mode)
    msgs.append({"role": "user", "content": base[-1]["content"] + block(h)})
    return msgs, h


def block(h):
    return ("\n<용어>\n" + "\n".join(f"{e} → {k}" for e, k, *_ in h) + "\n</용어>") if h else ""


def raw_rows(text):
    m = re.search(r"\[.*\]", text, re.S)
    try:
        rows = json.loads(m.group(0)) if m else []
    except json.JSONDecodeError:
        return None
    return rows if isinstance(rows, list) else None


def nos(s):
    return re.sub(r"\s+", "", s)


def static_report(R, cases):
    lines = ["## 프롬프트에 박힌 번역어 ↔ 용어집", "", "| 영어 | 프롬프트 | 용어집 (발주서·송장) | 같음 |", "|---|---|---|---|"]
    rule2 = G.TODO_SYSTEM.split("2.")[1].split("3.")[0]
    for en, ko in re.findall(r"([A-Za-z/ ]+?) → ((?:[^,()\n]|\([^)]*\))+)", rule2):
        en = en.strip()
        got = set()
        for dt in ("invoice", "purchase_order"):
            got |= {t["ko"] for t in R.find_terms(en, "notes", dt) if t["matched"].lower() == en.lower()}
        g = " / ".join(sorted(got)) or "(없음)"
        lines.append(f"| {en} | {ko.strip()} | {g} | {'○' if ko.strip() in got else '✕'} |")
    cnt, lock_cnt, cat = collections.Counter(), collections.Counter(), collections.Counter()
    nums = []
    for c in cases:
        for e, k, lock, ca in hints_for(R, c["doc"], c["sents"], "all"):
            cnt[(e.lower(), k)] += 1
            lock_cnt[lock] += 1
            cat[(ca, lock)] += 1
            extra = set(re.findall(r"\d+", k)) - set(re.findall(r"\d+", " ".join(s for _, s in c["sents"])))
            if extra:
                nums.append((c["src"], e, k))
    lines += ["", f"## 문장에서 찾은 용어 ({len(cases)}문서)", "",
              f"- 고정(lock) {lock_cnt[True]}건 · 주제 이름(잠그지 않음) {lock_cnt[False]}건",
              "- 분류별: " + ", ".join(f"{a}{'' if b else '(주제)'} {n}" for (a, b), n in cat.most_common()),
              f"- 한국어에 원문에 없는 숫자가 들어간 용어: {len(nums)}건 " + ", ".join(f"{e}→{k}" for _, e, k in nums[:5]),
              "", "많이 나온 용어 (영어 → 한국어: 건수)", ""]
    lines += [f"- {e} → {k}: {n}" for (e, k), n in cnt.most_common(25)]
    return lines


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--dev", type=int, default=160)
    ap.add_argument("--static", action="store_true")
    ap.add_argument("--batch", type=int, default=4)        # 서비스 백엔드가 GPU 13GB 를 쓰고 있어 작게
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    R = Retriever()
    cases = docs_from_sources(a.dev)
    print(f"문서 {len(cases)}건, 문장 {sum(len(c['sents']) for c in cases)}개", flush=True)
    rep = ["# 할 일 뽑기 + 용어집 비교 (12-09, 한병준)", "", *static_report(R, cases)]
    if a.static:
        (out / "report.md").write_text("\n".join(rep) + "\n", encoding="utf-8")
        return
    import llm
    model = llm.LocalLLM(os.environ.get("TRADEPILOT_LLM") or "/data/dgu/DA1_TradePilot_LLM_V1/models/A.X-4.0-Light",
                         batch_size=a.batch)
    res = {c["src"]: {"sents": [s for _, s in c["sents"]], "doc_type": c["doc"]["doc_type"]} for c in cases}
    stat = {}
    for v in "ABCD":
        chats, hs = zip(*[chat(c["doc"], c["sents"], R, v) for c in cases])
        toks = [len(model.tok.encode(model.tok.apply_chat_template(ch, add_generation_prompt=True, tokenize=False), add_special_tokens=False)) for ch in chats]
        t0 = time.time()
        outs = model.generate(list(chats), G.MAX_NEW_TOKENS)
        sec = time.time() - t0
        s = collections.Counter()
        for c, o, h in zip(cases, outs, hs):
            po = c["doc"]["doc_type"] == "purchase_order"
            kept = G.parse_todos(o, c["sents"], po)
            raw = raw_rows(o)
            s["문서"] += 1
            s["JSON 실패"] += raw is None
            s["모델이 쓴 할 일"] += len(raw or [])
            s["남은 할 일"] += len(kept)
            for t in kept:
                src = t["evidence"]
                for e, k, lock, _ in hints_for(R, c["doc"], c["sents"], "lock"):
                    if e.lower() in src.lower():
                        s["고정 용어가 있는 문장의 할 일×용어"] += 1
                        s["  그중 용어집 한국어를 씀"] += nos(k) in nos(t["text"])
                        s["  그중 영어를 그대로 둠"] += e.lower() in t["text"].lower()
                for e, k, lock, _ in hints_for(R, c["doc"], c["sents"], "all"):
                    if not lock and e.lower() in src.lower() and nos(k) in nos(t["text"]):
                        s["주제 이름이 할 일에 들어감"] += 1
            res[c["src"]][v] = {"todos": [t["text"] for t in kept], "raw": o, "hints": [f"{e} → {k}" for e, k, *_ in h]}
        s["프롬프트 토큰(평균)"] = round(sum(toks) / len(toks))
        s["처리 시간(초)"] = round(sec, 1)
        stat[v] = s
        print(v, dict(s), flush=True)
    (out / "results.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    keys = list(dict.fromkeys(k for v in "ABCD" for k in stat[v]))
    rep += ["", "## 결과 (A 지금 · B 고정 용어 · C 모든 용어 · D 안전한 용어만)", "", "| 항목 | A | B | C | D |", "|---|---|---|---|---|"]
    rep += [f"| {k} | {stat['A'][k]} | {stat['B'][k]} | {stat['C'][k]} | {stat['D'][k]} |" for k in keys]
    diff = [k for k, r in res.items() if r["A"]["todos"] != r["B"]["todos"] or r["A"]["todos"] != r["D"]["todos"]]
    rep += ["", f"## A와 B·D가 다른 문서 {len(diff)}건 (전부)", ""]
    for k in diff:
        r = res[k]
        rep += [f"### {k} ({r['doc_type']})", "", "문장: " + " / ".join(r["sents"]), "",
                "용어(B): " + (", ".join(r["B"]["hints"]) or "없음"), "", "용어(D): " + (", ".join(r["D"]["hints"]) or "없음"), "",
                "- A: " + (" · ".join(r["A"]["todos"]) or "(없음)"), "- B: " + (" · ".join(r["B"]["todos"]) or "(없음)"),
                "- C: " + (" · ".join(r["C"]["todos"]) or "(없음)"), "- D: " + (" · ".join(r["D"]["todos"]) or "(없음)"), ""]
    (out / "report.md").write_text("\n".join(rep) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
