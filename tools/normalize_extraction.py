"""VLM이 낸 추출 JSON의 '형식'만 스키마(v0.2)에 맞게 다듬습니다. 값의 뜻은 바꾸지 않습니다.

하는 일
  - 금액: 통화 기호·천 단위 쉼표·공백 제거 ("$1,234.50" → "1234.50"), 할인 합계는 양수로
  - 비율: "8.25%" → "0.0825" (인쇄된 자릿수 유지), "2" 같은 정수 퍼센트는 그대로 두지 않고 0.02로
  - 빠진 칸: 문서 종류별 필수 당사자와 최상위 칸이 없으면 null로 채움 (VLM이 칸을 빼먹은 경우)
  - schema_version 채움
하지 않는 일
  - 값 추측, 날짜 형식 변환(일/월 순서는 나라마다 달라 검증 단계에서 처리), 스키마에 없는 칸 삭제(검사에서 알려 줌)

사용법:
    python tools/normalize_extraction.py pred.json -o pred_norm.json
    from normalize_extraction import normalize   # 코드에서 사용
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

SCHEMA_VERSION = "0.2"
MONEY_ITEM = ["unit_price", "line_total"]
MONEY_TOTALS = ["gross", "discount_total", "subtotal", "freight", "tax_total", "total"]
PARTIES = {"invoice": ["issuer", "bill_to", "ship_to"], "purchase_order": ["issuer", "vendor", "deliver_to"]}
TOP = {
    "invoice": ["invoice_kind", "number", "issue_date", "due_date", "currency", "payment_terms",
                "payment_instructions", "bank", "notes", "trade"],
    "purchase_order": ["number", "issue_date", "delivery_date", "currency", "payment_terms", "instructions",
                       "carrier", "requested_by", "bank", "notes", "trade"],
}
_MONEY_JUNK = re.compile(r"[^\d.\-]")


def money(v):
    if v is None or isinstance(v, (int, float)) and not isinstance(v, bool):
        return None if v is None else f"{v}"
    s = str(v).strip()
    if s == "":
        return None
    neg = s.startswith("-") or (s.startswith("(") and s.endswith(")"))
    s = _MONEY_JUNK.sub("", s.replace(",", ""))
    if s in ("", ".", "-"):
        return v  # 숫자가 아니면 그대로 두고 검사에서 알리게 함
    s = s.lstrip("-")
    return f"-{s}" if neg else s


def rate(v):
    if v is None:
        return None
    s = str(v).strip().replace(" ", "")
    if s.endswith("%"):
        num = s[:-1]
        if re.fullmatch(r"\d+(\.\d+)?", num):
            ip, _, fp = num.partition(".")
            digits = len(fp) + 2
            return f"{float(num) / 100:.{digits}f}"
    return s


def normalize(doc: dict) -> dict:
    d = dict(doc)
    dt = d.get("doc_type")
    d["schema_version"] = SCHEMA_VERSION
    for it in d.get("items") or []:
        for k in MONEY_ITEM:
            if k in it:
                it[k] = money(it[k])
        for k in ("discount_rate", "tax_rate"):
            if k in it:
                it[k] = rate(it[k])
    t = d.get("totals")
    if isinstance(t, dict):
        for k in MONEY_TOTALS:
            if k in t:
                t[k] = money(t[k])
        if t.get("discount_total"):
            t["discount_total"] = t["discount_total"].lstrip("-")
        for tx in t.get("taxes") or []:
            if "amount" in tx:
                tx["amount"] = money(tx["amount"])
            if "rate" in tx:
                tx["rate"] = rate(tx["rate"])
    if dt in PARTIES:
        p = d.get("parties") if isinstance(d.get("parties"), dict) else {}
        for role in PARTIES[dt]:
            p.setdefault(role, None)
        d["parties"] = p
        for k in TOP[dt]:
            d.setdefault(k, None)
    d.setdefault("items", [])
    d.setdefault("other_fields", {})
    d.setdefault("other_text", [])
    return d


def main():
    ap = argparse.ArgumentParser(description="추출 JSON 형식 정리 (스키마 v0.2)")
    ap.add_argument("src", type=Path)
    ap.add_argument("-o", "--out", type=Path)
    a = ap.parse_args()
    res = json.dumps(normalize(json.loads(a.src.read_text(encoding="utf-8"))), ensure_ascii=False, indent=2)
    if a.out:
        a.out.write_text(res, encoding="utf-8")
    else:
        print(res)


if __name__ == "__main__":
    main()
