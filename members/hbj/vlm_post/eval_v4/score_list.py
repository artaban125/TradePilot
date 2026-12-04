"""통합 평가 목록(jsonl) 채점: 정답 = 목록의 target(스키마 v0.2), 예측 = run_list.py 결과 → 후처리기 → 비교.

칸 묶음 (지시문 2-2)
  기본    number, issue_date, currency, totals.total
  당사자  parties.*.name, parties.*.country   (AI Hub 는 city 정답이 null 이라 city 제외)
  품목    items.description, quantity, unit, unit_price, line_total, discount_rate
  무역    trade.* (incoterms.rule·place, payment_method, port_of_loading·discharge, latest_shipment_date, …)
  새 칸   items.hs_code, items.country_of_origin, other_fields 정해 둔 키, other_text
          (12-02부터 other_fields.buyer 를 새 칸으로 채점. 이전 보고서는 기타에 들어 있었음)
  기타    그 밖 (due/delivery_date, payment_*, instructions, notes, bank, taxes, 합계 보조, sku·details·tax_rate,
          tax_id, AI Hub 외 city, other_fields 정해 두지 않은 키)
정확도 = 정답에 값이 있는 칸 중 맞힌 비율. 환각률 = 정답이 비어 있는 칸 중 예측이 값을 쓴 비율 (묶음별).
표기 통일(나라 이름·공백)은 정답·예측 양쪽에 똑같이 적용. AI Hub(arithmetic_consistent=false)는 검산 flags(R-09·R-10)를 뺀다.
보고서 맨 위 = 설계서 목표 범위 (기본·당사자·품목·금액·무역, 금액 = totals.*) — 이규남 target_score.py 와 같은 계산.
정답 other_fields 키에도 후처리 R-22 와 같은 동의어 정리를 적용한다 (PP.canon_keys = syn_list.py).
  정답 수정 완료 (AI Hub terms_of_delivery 12-02 한병준, 합성 PO origin 12-01 이규남). 안전용으로 유지 (두 번 해도 결과 같음).

  python score_list.py --list <eval_v4_dev.jsonl> --pred-dir <results> --prompt s05 --report <md>
  python score_list.py --list <eval_v4_dev.jsonl> --self          # 정답 = 예측 (100% 이어야 함)
"""
import argparse, collections, json, statistics, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent / "scripts"))
sys.path.insert(0, str(HERE))
import postprocess as PP  # noqa: E402
import schema_v02 as S  # noqa: E402
import score  # noqa: E402
from prompt_s05 import ALL_PROMPTS  # noqa: E402

FIXED_KEYS = {"order_id", "order_date", "customer_id", "po_number", "salesperson", "account_number", "approved_by",
              "notify_party", "vessel", "voyage_no", "lc_number", "lc_date", "lc_issuing_bank", "bl_number",
              "final_destination", "sailing_on_or_about", "shipping_marks", "signed_by", "delivery_terms",
              "country_of_origin", "buyer"}   # buyer: 12-02 정해 둔 키 추가 (한병준, 용어집 44cae74)
ITEM_MAIN = ["description", "quantity", "unit", "unit_price", "line_total", "discount_rate"]
ITEM_NEW = ["hs_code", "country_of_origin"]
ITEM_ETC = ["sku", "details", "tax_rate"]
TRADE = ["incoterms.rule", "incoterms.place", "payment_method", "port_of_loading", "port_of_discharge",
         "latest_shipment_date", "partial_shipment", "transshipment"]
GROUPS = ["기본", "당사자", "품목", "무역", "새 칸", "기타"]
# 설계서 목표 범위 "필드 F1 (기본·당사자·품목·금액·무역)": compare() 결과를 그대로 쓰고 묶음만 다시 모은다
# (금액 = totals.*, 그래서 기본의 totals.total 과 기타의 totals.* 가 금액으로 감). 이규남 target_score.py 와 같은 계산.
TARGET_GROUPS = ["기본", "당사자", "품목", "금액", "무역"]


def target_group(grp, k):
    g = "금액" if k.startswith("totals.") else grp
    return g if g in TARGET_GROUPS else None


def g(d, path):
    for k in path.split("."):
        d = d.get(k) if isinstance(d, dict) else None
    return d


def fields(doc, dt, source):
    """(묶음, 칸 이름, 값) — 품목·other_text 는 따로."""
    doc = doc if isinstance(doc, dict) else {}
    out = [("기본", k, g(doc, k)) for k in ("number", "issue_date", "currency", "totals.total")]
    parties = doc.get("parties") if isinstance(doc.get("parties"), dict) else {}
    for role in S.PARTIES[dt]:
        p = parties.get(role) if isinstance(parties.get(role), dict) else {}
        out += [("당사자", f"parties.{role}.name", p.get("name")), ("당사자", f"parties.{role}.country", p.get("country"))]
        if source != "aihub":
            out.append(("기타", f"parties.{role}.city", p.get("city")))
        if role == "issuer":
            out.append(("기타", "parties.issuer.tax_id", p.get("tax_id")))
    tr = doc.get("trade") if isinstance(doc.get("trade"), dict) else {}
    out += [("무역", f"trade.{k}", g(tr, k)) for k in TRADE]
    scal = ["due_date", "payment_instructions"] if dt == "invoice" else ["delivery_date", "instructions", "carrier",
                                                                           "requested_by"]
    out += [("기타", k, doc.get(k)) for k in scal + ["payment_terms", "notes"]]
    t = doc.get("totals") if isinstance(doc.get("totals"), dict) else {}
    out += [("기타", f"totals.{k}", t.get(k)) for k in ("gross", "discount_total", "subtotal", "freight", "tax_total")]
    b = doc.get("bank") if isinstance(doc.get("bank"), dict) else {}
    out += [("기타", f"bank.{k}", b.get(k)) for k in S.BANK_KEYS]
    of = doc.get("other_fields") if isinstance(doc.get("other_fields"), dict) else {}
    for k, v in of.items():
        out.append(("새 칸" if k in FIXED_KEYS else "기타", f"other_fields.{k}" if k in FIXED_KEYS else "other_fields.(기타 키)",
                    v))
    return out


def norm(key, v):
    if key.endswith(("hs_code",)):
        return "".join(ch for ch in str(v) if ch.isalnum()).lower() if v not in (None, "") else None
    return S.norm(key.replace("other_fields.(기타 키)", "other_fields.x"), v)


def compare(gold, pred, dt, source):
    """→ list of (묶음, 칸, 결과)  결과: 'ok' | 'wrong' | 'halluc' | 'null_ok'"""
    res = []
    gf = fields(gold, dt, source)
    pf = {(grp, k): v for grp, k, v in fields(pred, dt, source)}
    gkeys = set()
    for grp, k, gv in gf:
        if k == "other_fields.(기타 키)":
            continue
        gkeys.add((grp, k))
        pv = pf.get((grp, k))
        res.append((grp, k, _cmp(k, gv, pv)))
    # other_fields: 정답에 없는 키를 예측이 쓴 경우 (정해 둔 키만 환각으로 셈)
    for (grp, k), pv in pf.items():
        if (grp, k) not in gkeys and k.startswith("other_fields.") and k != "other_fields.(기타 키)" and pv:
            res.append((grp, k, "halluc"))
    gof = {k: v for k, v in (gold.get("other_fields") or {}).items() if k not in FIXED_KEYS}
    pof = (pred.get("other_fields") if isinstance(pred, dict) and isinstance(pred.get("other_fields"), dict) else {})
    for k, v in gof.items():
        res.append(("기타", "other_fields.(기타 키)", _cmp("other_fields.x", v, pof.get(k))))
    gi = [x for x in gold.get("items") or [] if isinstance(x, dict)]
    pi = [x for x in (pred.get("items") if isinstance(pred, dict) else None) or [] if isinstance(x, dict)]
    for a, b in score.match_items(gi, pi):
        for k in ITEM_MAIN + ITEM_NEW + ITEM_ETC:
            grp = "품목" if k in ITEM_MAIN else "새 칸" if k in ITEM_NEW else "기타"
            res.append((grp, f"items.{k}", _cmp(f"items.{k}", a.get(k), (b or {}).get(k))))
    gt = [score.norm_text(x) for x in gold.get("other_text") or []]
    pt = [score.norm_text(x) for x in (pred.get("other_text") if isinstance(pred, dict) else None) or [] if isinstance(x, str)]
    res += [("새 칸", "other_text", "ok" if x in pt else "wrong") for x in gt]
    res += [("새 칸", "other_text", "halluc") for x in pt if x not in gt]
    return res


def _cmp(k, gv, pv):
    empty = lambda v: v in (None, "", [], {})
    if empty(gv):
        # 금액·비율은 null 과 0 을 같게 본다 (score.norm 규칙)
        if empty(pv) or norm(k, pv) == norm(k, gv):
            return "null_ok"
        return "halluc"
    return "ok" if norm(k, gv) == norm(k, pv) else "wrong"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", required=True)
    ap.add_argument("--pred-dir")
    ap.add_argument("--prompt", default="s05", choices=ALL_PROMPTS)
    ap.add_argument("--self", action="store_true", help="정답을 예측으로 넣어 채점 (100% 확인)")
    ap.add_argument("--no-postprocess", action="store_true")
    ap.add_argument("--report")
    a = ap.parse_args()
    prompt_text = ALL_PROMPTS[a.prompt][1]
    rows = [json.loads(l) for l in open(ROOT / a.list, encoding="utf-8")]
    acc = collections.defaultdict(collections.Counter)   # (source, 묶음) → ok/wrong/halluc/null_ok
    tacc = collections.defaultdict(collections.Counter)  # (source, template, 묶음)
    wrong = collections.defaultdict(collections.Counter); ex = {}
    doc = collections.defaultdict(collections.Counter); secs = collections.defaultdict(list)
    flags = collections.defaultdict(collections.Counter)
    tgt = collections.defaultdict(collections.Counter)   # (source, 목표 묶음)
    gold_syn = collections.Counter()                      # 정답 키 동의어 정리 (R-22 와 같은 표)
    for r in rows:
        gold = json.loads(r["target"]); src, dt = r["source"], r["doc_type"]
        if a.self:
            raw, rec = json.loads(r["target"]), {}
        else:
            f = ROOT / a.pred_dir / src / f"{r['doc_id']}.json"
            if not f.exists():
                continue
            rec = json.loads(f.read_text(encoding="utf-8")); raw = rec.get("pred")
            secs[src].append(rec.get("seconds", 0))
        doc[src]["n"] += 1
        if raw is None:
            doc[src]["json_fail"] += 1
        else:
            doc[src]["viol_raw"] += bool(S.validate(S.normalize(raw)))
        if a.no_postprocess or raw is None:
            pred = S.normalize(raw) if raw is not None else {}
        else:
            pdf_text = None
            if r["mode"] in ("pdf", "pdf_text") and (ROOT / r["doc_dir"] / "pdf_text.txt").exists():
                pdf_text = (ROOT / r["doc_dir"] / "pdf_text.txt").read_text(encoding="utf-8")
            pp = PP.postprocess(raw, pdf_text, prompt_text)
            pred = pp["doc"]
            for fl in pp["flags"]:
                if fl["rule"] in ("R-09", "R-10", "R-11") and not r.get("arithmetic_consistent", True):
                    continue
                flags[src][fl["action"]] += 1
        if raw is not None:
            doc[src]["viol_post"] += bool(S.validate(pred))
        gold = json.loads(json.dumps(gold))
        for k0, k1 in PP.canon_keys(gold):
            gold_syn[f"{src}: {PP.snake(k0)} → {k1}"] += 1
        gold, pred = PP.canon_doc(gold), PP.canon_doc(pred if isinstance(pred, dict) else {})
        res = compare(gold, pred, dt, src)
        allok = True
        for grp, k, rr in res:
            acc[(src, grp)][rr] += 1; tacc[(src, r["template"], grp)][rr] += 1
            if target_group(grp, k):
                tgt[(src, target_group(grp, k))][rr] += 1
            if rr in ("wrong", "halluc"):
                allok = allok and rr != "wrong"
                wrong[src][(k, rr)] += 1
                ex.setdefault((src, k, rr), r["doc_id"])
        doc[src]["perfect"] += allok

    pct = lambda c: f"{100 * c['ok'] / (c['ok'] + c['wrong']):.1f}%" if c["ok"] + c["wrong"] else "-"
    hal = lambda c: f"{100 * c['halluc'] / (c['halluc'] + c['null_ok']):.1f}%" if c["halluc"] + c["null_ok"] else "-"
    srcs = [s for s in ("hf", "aihub", "synth_po") if doc[s]["n"]]
    L = ["※ 12-02부터 buyer 를 새 칸으로 채점 (이전 보고서는 기타). 목표 범위 점수에는 영향 없음.", "",
         "**목표 범위 정확도** (설계서: 기본·당사자·품목·금액·무역. 금액 = totals.*, 새 칸·기타 제외)", "",
         "| 데이터 | 문서 | " + " | ".join(TARGET_GROUPS) + " | 목표 범위 | 환각률 |",
         "|---" * (len(TARGET_GROUPS) + 4) + "|"]
    for s in srcs + ["전체"]:
        ss = srcs if s == "전체" else [s]
        c = {grp: sum((tgt[(x, grp)] for x in ss), collections.Counter()) for grp in TARGET_GROUPS}
        tot = sum(c.values(), collections.Counter())
        L.append(f"| {s} | {sum(doc[x]['n'] for x in ss)} | " + " | ".join(pct(c[grp]) for grp in TARGET_GROUPS)
                 + f" | **{pct(tot)}** ({tot['ok']}/{tot['ok'] + tot['wrong']}) | {hal(tot)} |")
    L += ["", "**칸 묶음별 정확도** (전체 = 새 칸·기타 포함)", "",
          "| 데이터 | 문서 | " + " | ".join(GROUPS) + " | 전체 | 환각률 | 스키마 위반 (정리 전→후) | JSON 실패 | 평균 시간 |",
          "|---" * (len(GROUPS) + 7) + "|"]
    for s in srcs + ["전체"]:
        ss = srcs if s == "전체" else [s]
        c = {grp: sum((acc[(x, grp)] for x in ss), collections.Counter()) for grp in GROUPS}
        tot = sum(c.values(), collections.Counter())
        n = sum(doc[x]["n"] for x in ss)
        sec = [t for x in ss for t in secs[x]]
        L.append(f"| {s} | {n} | " + " | ".join(pct(c[grp]) for grp in GROUPS) + f" | **{pct(tot)}** | {hal(tot)} | "
                 f"{sum(doc[x]['viol_raw'] for x in ss)} → {sum(doc[x]['viol_post'] for x in ss)} | "
                 f"{sum(doc[x]['json_fail'] for x in ss)} | {statistics.mean(sec):.1f}s |" if sec else
                 f"| {s} | {n} | " + " | ".join(pct(c[grp]) for grp in GROUPS) + f" | **{pct(tot)}** | {hal(tot)} | "
                 f"{sum(doc[x]['viol_raw'] for x in ss)} → {sum(doc[x]['viol_post'] for x in ss)} | "
                 f"{sum(doc[x]['json_fail'] for x in ss)} | - |")
    L += ["", "**칸 묶음별 환각률** (정답이 비어 있는 칸에 값을 쓴 비율)", "",
          "| 데이터 | " + " | ".join(GROUPS) + " |", "|---" * (len(GROUPS) + 1) + "|"]
    for s in srcs:
        L.append(f"| {s} | " + " | ".join(hal(acc[(s, grp)]) for grp in GROUPS) + " |")
    L += ["", "**양식별 정확도**", "", "| 데이터 / 양식 | " + " | ".join(GROUPS) + " |", "|---" * (len(GROUPS) + 1) + "|"]
    for key in sorted({(s, t) for s, t, _ in tacc}):
        L.append(f"| {key[0]} / {key[1]} | " + " | ".join(pct(tacc[(key[0], key[1], grp)]) for grp in GROUPS) + " |")
    L += ["", "**자주 틀린 칸 (데이터별 상위 12)**"]
    for s in srcs:
        L.append(f"\n- {s}: " + ", ".join(f"`{k}` {'오답' if rr == 'wrong' else '환각'} {c}회"
                                          for (k, rr), c in wrong[s].most_common(12)))
    if not a.self and not a.no_postprocess:
        L += ["", "**후처리 flags** (AI Hub 검산 R-09~R-11 제외): " +
              ", ".join(f"{s} fixed {flags[s]['fixed']} / review {flags[s]['review']} / error {flags[s]['error']}"
                        for s in srcs)]
    if gold_syn:
        L += ["", "**정답 키 동의어 정리** (예측의 R-22 와 같은 표를 정답에도 적용, 안전용 — 정답 수정 후에는 0건이어야 함): " +
              ", ".join(f"{k} {c}건" for k, c in gold_syn.most_common())]
    text = "\n".join(L)
    print(text)
    if a.report:
        Path(ROOT / a.report).write_text(f"# 통합 평가 (eval_v4 dev) — {a.pred_dir or 'self'} · {ALL_PROMPTS[a.prompt][0]}\n\n"
                                         + text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
