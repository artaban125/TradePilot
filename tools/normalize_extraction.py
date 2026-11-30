"""VLM이 낸 추출 JSON의 '형식'만 스키마(v0.2)에 맞게 다듬습니다. 값의 뜻은 바꾸지 않습니다.

하는 일
  - 금액: 통화 기호·천 단위 구분자·공백 제거, 할인 합계는 양수로
          영미식 "$1,234.50" → "1234.50", 유럽식 "$ 1.234,50" / "889,20" → "1234.50" / "889.20"
          (마지막 구분자 뒤가 1~2자리면 소수점, 3자리 묶음이면 천 단위. 판단할 수 없으면 그대로 둠)
  - 수량: "2,00" 같은 문자열 → 숫자 2
  - 비율: "8.25%" → "0.0825", "8,25%" → "0.0825" (인쇄된 자릿수 유지)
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
_NUM_JUNK = re.compile(r"[^\d.,\-]")   # 숫자·점·쉼표·부호만 남김 (통화 기호·공백·글자 제거)


def to_plain_number(s: str) -> str | None:
    """숫자 표기를 '점 소수점, 구분자 없음' 문자열로 바꾼다. 판단할 수 없으면 None.

    판단 규칙 (마지막 구분자 기준)
      - 점과 쉼표가 모두 있으면, 뒤에 나온 쪽이 소수점이고 앞의 것은 천 단위 구분자
            "1,234.56" → "1234.56"   (영미식)     "1.234,56" → "1234.56"   (유럽식)
      - 쉼표만 있을 때
            쉼표 뒤가 1~2자리 → 소수점          "889,20" → "889.20",  "2,5" → "2.5"
            쉼표 뒤가 3자리씩 묶음 → 천 단위    "1,234" → "1234",    "12,345,678" → "12345678"
            그 밖 ("1,2345")                  → None (판단 불가)
      - 점만 있을 때
            점이 2개 이상이고 3자리씩 묶음 → 천 단위 "1.234.567" → "1234567"
            점이 1개 → 소수점 그대로            "1.234" → "1.234"   (영미식 기본값)
    """
    s = s.replace(" ", "").replace(" ", "").replace("'", "")   # 공백·스위스식 1'234.50
    if not s or not re.search(r"\d", s):
        return None
    has_dot, has_comma = "." in s, "," in s
    if has_dot and has_comma:
        dec = "." if s.rfind(".") > s.rfind(",") else ","
        thou = "," if dec == "." else "."
        s = s.replace(thou, "").replace(dec, ".")
    elif has_comma:
        parts = s.split(",")
        if len(parts) == 2 and 1 <= len(parts[1]) <= 2:
            s = parts[0] + "." + parts[1]
        elif all(len(p) == 3 for p in parts[1:]) and 1 <= len(parts[0]) <= 3:
            s = "".join(parts)
        else:
            return None
    elif has_dot and s.count(".") > 1:
        parts = s.split(".")
        if all(len(p) == 3 for p in parts[1:]) and 1 <= len(parts[0]) <= 3:
            s = "".join(parts)
        else:
            return None
    return s if re.fullmatch(r"\d+(\.\d+)?", s) else None


def money(v):
    if v is None or isinstance(v, (int, float)) and not isinstance(v, bool):
        return None if v is None else f"{v}"
    s = str(v).strip()
    if s == "":
        return None
    neg = s.startswith("-") or s.endswith("-") or (s.startswith("(") and s.endswith(")"))
    num = to_plain_number(_NUM_JUNK.sub("", s).strip("-"))
    if num is None:
        return v  # 판단할 수 없으면 그대로 두고 검사에서 알리게 함
    return f"-{num}" if neg else num


def quantity(v):
    """수량이 "2,00", "1,000" 같은 문자열이면 숫자로 (유럽식 소수점 쉼표 처리)."""
    if v is None or isinstance(v, (int, float)) and not isinstance(v, bool):
        return v
    num = to_plain_number(_NUM_JUNK.sub("", str(v)))
    if num is None:
        return v
    f = float(num)
    return int(f) if f.is_integer() else f


def rate(v):
    if v is None:
        return None
    s = str(v).strip().replace(" ", "")
    if s.endswith("%"):
        num = to_plain_number(s[:-1])          # "8,25%" (유럽식)도 처리
        if num is not None:
            _, _, fp = num.partition(".")
            digits = len(fp) + 2
            return f"{float(num) / 100:.{digits}f}"
    elif re.fullmatch(r"\d+,\d+", s):
        return s.replace(",", ".")             # 비율은 천 단위가 없으므로 쉼표는 소수점: "0,0825" → "0.0825"
    return s


def normalize(doc: dict) -> dict:
    d = dict(doc)
    dt = d.get("doc_type")
    d["schema_version"] = SCHEMA_VERSION
    for it in d.get("items") or []:
        for k in MONEY_ITEM:
            if k in it:
                it[k] = money(it[k])
        if "quantity" in it:
            it["quantity"] = quantity(it["quantity"])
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
