"""AI Hub 상업송장 정답(gold_v02) 자동 전수 검사 — 칸 위치 오류(엉뚱한 칸에 엉뚱한 값) 찾기.

금액 검산은 하지 않는다 (AI Hub 금액은 원래 무작위). 칸마다 '들어가야 할 모양'을 검사한다.
  hard: 학습에서 뺄 오류 (번호·날짜·품목·합계·회사명·조건 칸의 모양이 틀림, 라벨 글자가 값에 섞임, 생성기 검수 표시)
  soft: 보고만 (나라·도시 추정값, 직함이 섞인 서명자, 통화 위치 등)

출력 (정답 파일은 건드리지 않음): <root>/audit/
  flags.jsonl       문서별 hard/soft 목록
  exclude.txt       학습·평가에서 뺄 문서 ID (hard)
  AUDIT_REPORT.md   양식별·항목별 집계

사용법 (서버, 저장소 최상위에서):
  python3 members/knlee/ft_data/audit_aihub.py --root data/aihub_commercial_invoice
"""
import argparse
import collections
import json
import re
from pathlib import Path

MONEY = re.compile(r"^-?\d+(\.\d+)?$")
INCOTERMS = {"EXW", "FCA", "CPT", "CIP", "DAP", "DPU", "DDP", "FAS", "FOB", "CFR", "CIF"}
PAY = {"T/T", "L/C", "D/P", "D/A", "CAD", "COW", "A/P", "C/P", "R/C", "DEBIT", "CREDIT", "CASH"}
MON = r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)"
DATEISH = re.compile(rf"(\d{{1,4}}[-/. ]\d{{1,2}}[-/. ]\d{{2,4}}|{MON}[a-z]*\.? ?\d{{1,2}},? ?\d{{2,4}}|\d{{1,2}}[- ]{MON}[a-z]*[- ]\d{{2,4}})", re.I)
# 값 안에 섞이면 안 되는 인쇄 라벨 (구역 경계를 넘어 라벨이 들어온 경우)
LABELS = ["Port of Loading", "Port of Discharge", "Final Destination", "Description of Good", "Unit Price",
          "Invoice No", "L/C No", "Notify party", "Notify Party", "Shipper/", "Shipper /", "Consignee",
          "Vessel / Voy", "Vessel/Voy", "Sailing on or about", "Date of Departure", "Terms of delivery",
          "Payment term", "Other reference", "Buyer(if", "Q'ty / Unit", "HS Code", "Signature"]
TITLE_WORDS = {"Assistant", "Manager", "Chief", "Staff", "Director", "Researcher", "President", "Chairman",
               "Advisor", "Officer", "Head", "Senior", "Junior", "CEO", "CFO", "Executive", "Supervisor"}
NO_DATE_TEMPLATES = {"T4"}  # T4는 발행일 칸이 없다


def strings(o, path=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from strings(v, f"{path}.{k}" if path else k)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from strings(v, f"{path}[{i}]")
    elif isinstance(o, str):
        yield path, o


def audit(g, meta):
    t = meta.get("template")
    hard, soft = [], []
    H = lambda code, detail="": hard.append(f"{code}:{detail}"[:160])
    S = lambda code, detail="": soft.append(f"{code}:{detail}"[:160])

    # 생성기 검수 표시
    for why in meta.get("needs_review") or []:
        H("needs_review", why)

    # 번호·날짜
    num = g.get("number")
    if not num or not re.search(r"\d", num):
        H("number_missing", num)
    elif DATEISH.fullmatch(num.strip()):
        H("number_is_date", num)
    elif len(num.split()) > 2:
        H("number_multiword", num)
    if t not in NO_DATE_TEMPLATES and not g.get("issue_date"):
        H("issue_date_missing")

    # 품목
    items = g.get("items") or []
    if not items:
        H("no_items")
    for i, it in enumerate(items):
        d = it.get("description") or ""
        if not re.search(r"[A-Za-z]{2}", d):
            H("item_desc_bad", f"[{i}] {d}")
        elif MONEY.match(d.replace(",", "")) or re.fullmatch(r"[\d\s.,$%-]+", d):
            H("item_desc_numeric", f"[{i}] {d}")
        q = it.get("quantity")
        if not isinstance(q, (int, float)) or q <= 0:
            H("item_qty_bad", f"[{i}] {q}")
        for k in ("unit_price", "line_total"):
            v = it.get(k)
            if v is None or not MONEY.match(str(v)):
                H(f"item_{k}_bad", f"[{i}] {v}")
        u = it.get("unit")
        if u and (len(u) > 12 or re.search(r"\d", u)):
            H("item_unit_bad", f"[{i}] {u}")
        hs = it.get("hs_code")
        if hs and not re.fullmatch(r"\d{4}([.\- ]?\d{2,4}){0,3}", hs):
            H("item_hs_bad", f"[{i}] {hs}")
        if it.get("sku") and re.search(r"[A-Za-z]{4,}\s+[A-Za-z]{4,}", it["sku"]):
            H("item_sku_wordy", f"[{i}] {it['sku']}")

    # 합계
    tot = (g.get("totals") or {}).get("total")
    if tot is None or not MONEY.match(str(tot)):
        H("total_bad", tot)

    # 회사
    for role in ("issuer", "bill_to"):
        p = (g.get("parties") or {}).get(role)
        if not p or not p.get("name"):
            H(f"{role}_missing")
            continue
        n = p["name"]
        if not re.search(r"[A-Za-z]{2}", n) or re.search(r"\d{5,}|\b(TEL|FAX)\b\s*[\):.]|@|\)\+", n):
            H(f"{role}_name_bad", n)
        c = p.get("country") or ""
        if re.search(r"\d", c) or len(c) > 40:
            S(f"{role}_country_odd", c)
        city = p.get("city") or ""
        if re.search(r"\d{3,}", city):
            S(f"{role}_city_odd", city)

    # 무역 조건
    tr = g.get("trade") or {}
    inc = tr.get("incoterms") or {}
    if inc.get("rule") and inc["rule"] not in INCOTERMS:
        H("incoterm_bad", inc["rule"])
    pm = tr.get("payment_method")
    if pm and pm not in PAY:
        H("payment_method_bad", pm)
    for k in ("port_of_loading", "port_of_discharge"):
        v = tr.get(k)
        if v and (not re.search(r"[A-Za-z]{3}", v) or re.search(r"\d{4,}", v)):
            H(f"{k}_bad", v)

    # other_fields 모양
    of = g.get("other_fields") or {}
    for k in ("lc_date", "sailing_on_or_about", "date_of_departure"):
        v = of.get(k)
        if v and not DATEISH.search(v):
            H(f"of_{k}_not_date", v)
    if of.get("voyage_no") and not re.search(r"\d", of["voyage_no"]):
        H("of_voyage_bad", of["voyage_no"])
    if of.get("vessel") and not re.search(r"[A-Za-z]{2}", of["vessel"]):
        H("of_vessel_bad", of["vessel"])
    for k in ("lc_number", "bl_number"):
        v = of.get(k)
        if v and (" " in v.strip() and len(v.split()) > 2):
            H(f"of_{k}_wordy", v)
    sb = of.get("signed_by") or ""
    if set(sb.split()) & TITLE_WORDS:
        S("signed_by_has_title", sb)
    if "currency" in of and not g.get("currency"):
        S("currency_in_other_fields", of["currency"])

    # 라벨 글자가 값에 섞임
    for path, v in strings(g):
        if path in ("schema_version", "doc_type", "invoice_kind"):
            continue
        for lab in LABELS:
            if lab in v:
                H("label_leak", f"{path}={v[:60]}")
                break
    return hard, soft


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="data/aihub_commercial_invoice")
    a = ap.parse_args()
    root = Path(a.root)
    out = root / "audit"
    out.mkdir(exist_ok=True)
    split_of = {}
    for s in ("train", "val", "test", "test_unseen"):
        p = root / "ft" / f"{s}.jsonl"
        if p.exists():
            for line in open(p, encoding="utf-8"):
                split_of[json.loads(line)["doc_id"]] = s

    per_t = collections.Counter()
    hard_t = collections.Counter()
    code_t = collections.Counter()
    soft_t = collections.Counter()
    excl, rows = [], []
    for mp in sorted((root / "gold_v02").glob("*.meta.json")):
        did = mp.name[: -len(".meta.json")]
        meta = json.loads(mp.read_text(encoding="utf-8"))
        g = json.loads((mp.parent / f"{did}.json").read_text(encoding="utf-8"))
        t = meta.get("template")
        hard, soft = audit(g, meta)
        per_t[t] += 1
        if hard:
            hard_t[t] += 1
            excl.append(did)
        for h in set(x.split(":")[0] for x in hard):
            code_t[(t, h)] += 1
        for s in set(x.split(":")[0] for x in soft):
            soft_t[(t, s)] += 1
        rows.append({"doc_id": did, "template": t, "split": split_of.get(did), "hard": hard, "soft": soft})

    with open(out / "flags.jsonl", "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    (out / "exclude.txt").write_text("\n".join(excl) + ("\n" if excl else ""), encoding="utf-8")

    L = ["# AI Hub 상업송장 정답 자동 전수 검사 (칸 위치 오류)", "",
         "스크립트 `members/knlee/ft_data/audit_aihub.py`. 금액 검산은 하지 않음(원래 무작위).", "",
         "## 양식별", "", "| 양식 | 문서 | hard(뺄 문서) | 비율 |", "|---|---|---|---|"]
    for t in sorted(per_t):
        L.append(f"| {t} | {per_t[t]} | {hard_t[t]} | {hard_t[t] / per_t[t]:.1%} |")
    tot = sum(per_t.values())
    L.append(f"| 합계 | {tot} | {sum(hard_t.values())} | {sum(hard_t.values()) / max(1, tot):.1%} |")
    by_split = collections.Counter(r["split"] for r in rows if r["hard"])
    L += ["", f"분할별 hard: {dict(by_split)}", "", "## hard 항목 (양식, 항목, 문서 수)", ""]
    L += [f"- {t} `{c}`: {n}" for (t, c), n in sorted(code_t.items())]
    L += ["", "## soft 항목 (보고만)", ""]
    L += [f"- {t} `{c}`: {n}" for (t, c), n in sorted(soft_t.items())]
    L += ["", "## hard 예시 (항목별 3건)", ""]
    shown = collections.Counter()
    for r in rows:
        for h in r["hard"]:
            c = h.split(":")[0]
            if shown[c] < 3:
                shown[c] += 1
                L.append(f"- {r['doc_id']} ({r['template']}, {r['split']}): `{h}`")
    (out / "AUDIT_REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
