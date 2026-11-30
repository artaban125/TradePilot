"""생성 문서 검사: 스키마 / 검산 / 인쇄 확인(PDF 글자 레이어) / 1쪽 여부.

단독 실행: python check.py <출력폴더>   (이미 만든 데이터를 다시 검사)
"""
import json
import re
import sys
import unicodedata
from decimal import Decimal as D
from pathlib import Path

_REPO_TOOLS = Path(__file__).resolve().parents[3] / "tools"
_V = None


def _validators():
    global _V
    if _V is None:
        try:
            sys.path.insert(0, str(_REPO_TOOLS))
            from validate_json import load_validators, check  # noqa
            _V = (load_validators(), check)
        except Exception as e:  # jsonschema 미설치 등
            print(f"[경고] 스키마 검증 건너뜀: {e}", file=sys.stderr)
            _V = False
    return _V


def norm(s):
    s = unicodedata.normalize("NFKC", str(s))
    return re.sub(r"\s+", "", s).lower()


def schema_errors(gold):
    v = _validators()
    if not v:
        return []
    vals, check = v
    return [str(e) for e in check(gold, vals)]


def arith_errors(g):
    errs = []
    t = g["totals"]
    s = D(0)
    for i, it in enumerate(g["items"]):
        if it["line_total"] is None:
            continue
        lt = D(it["line_total"])
        s += lt
        if it["quantity"] is not None and it["unit_price"]:
            exp = D(str(it["quantity"])) * D(it["unit_price"]) * (1 - D(it["discount_rate"] or 0))
            if abs(exp - lt) > D("0.011"):
                errs.append(f"items[{i}] {exp} != {lt}")
    m = lambda k: D(t[k]) if t.get(k) else D(0)
    if t.get("gross") and abs(m("gross") - s) > D("0.011"):
        errs.append(f"gross {t['gross']} != sum {s}")
    base = s - m("discount_total")
    if t.get("subtotal") and abs(m("subtotal") - base) > D("0.011"):
        errs.append(f"subtotal {t['subtotal']} != {base}")
    for tx in t["taxes"]:
        if tx.get("rate") and tx.get("amount"):
            exp = base * D(tx["rate"])
            if abs(exp - D(tx["amount"])) > D("0.6"):
                errs.append(f"tax {tx['amount']} != {exp}")
    exp_total = base + m("freight") + m("tax_total")
    if t.get("total") and abs(exp_total - m("total")) > D("0.011"):
        errs.append(f"total {t['total']} != {exp_total}")
    return errs


def printed_errors(printed, pdf_text):
    txt = norm(pdf_text)
    return [f"{p}: {disp!r}" for p, (_g, disp) in printed.items() if norm(disp) and norm(disp) not in txt]


def check_doc(gold, printed, pages, pdf_text):
    probs = []
    if pages != 1:
        probs.append(f"pages={pages}")
    probs += ["schema: " + e for e in schema_errors(gold)]
    probs += ["arith: " + e for e in arith_errors(gold)]
    probs += ["not_printed: " + e for e in printed_errors(printed, pdf_text)]
    return probs


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent))
    from render import pdf_info
    out = Path(sys.argv[1])
    bad = 0
    metas = sorted(out.glob("*.meta.json"))
    for mp in metas:
        doc_id = mp.name[: -len(".meta.json")]
        meta = json.loads(mp.read_text(encoding="utf-8"))
        gold = json.loads((out / f"{doc_id}.gold.json").read_text(encoding="utf-8"))
        pages, text = pdf_info(out / f"{doc_id}.pdf")
        probs = check_doc(gold, {k: tuple(v) for k, v in meta["printed"].items()}, pages, text)
        if probs:
            bad += 1
            print(doc_id, probs[:5])
    print(f"검사 {len(metas)}건, 문제 {bad}건")
