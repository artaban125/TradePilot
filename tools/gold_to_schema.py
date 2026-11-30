"""데이터셋 정답(gold.json)을 TradePilot 추출 스키마(v0.1) 형식으로 바꿉니다.

VLM 출력과 정답을 같은 형식으로 맞춰 두면 채점·검증 코드가 단순해집니다.

사용법:
    python tools/gold_to_schema.py <gold.json> [-o out.json]
    python tools/gold_to_schema.py --eval-dir data/eval/tradepilot_eval_v1      # 평가셋 전체 → <doc>/gold_v0.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

SCHEMA_VERSION = "0.1"


def party(p: dict | None) -> dict | None:
    if not p:
        return None
    addr = p.get("address") or {}
    return {"name": p.get("name"), "city": addr.get("city"), "country": addr.get("country")}


def item(i: dict) -> dict:
    return {
        "sku": i.get("sku"),
        "description": i.get("description"),
        "quantity": i.get("quantity"),
        "unit": i.get("unit"),
        "unit_price": i.get("unit_price"),
        "discount_rate": i.get("discount_rate"),
        "tax_rate": i.get("tax_rate"),
        "line_total": i.get("line_total"),
        "hs_code": None,
        "country_of_origin": None,
    }


def totals(t: dict) -> dict:
    return {
        "gross": t.get("gross"),
        "discount_total": t.get("discount_total"),
        "subtotal": t.get("subtotal"),
        "freight": t.get("freight"),
        "taxes": [{"label": x.get("label"), "rate": x.get("rate"), "amount": x.get("amount")} for x in t.get("taxes") or []],
        "tax_total": t.get("tax_total"),
        "total": t.get("total"),
    }


def convert(g: dict) -> dict:
    dt = g["doc_type"]
    P = g.get("parties") or {}
    dates, refs, extra = g.get("dates") or {}, g.get("refs") or {}, g.get("extra") or {}
    out = {
        "schema_version": SCHEMA_VERSION,
        "doc_type": dt,
        "number": g.get("number"),
        "issue_date": g.get("issue_date"),
        "currency": g.get("currency"),
        "items": [item(i) for i in g.get("items") or []],
        "totals": totals(g.get("totals") or {}),
        "payment_terms": extra.get("payment_terms"),
        "notes": g.get("notes") or extra.get("notes"),
        "trade": None,
    }
    used_refs = set()
    if dt == "invoice":
        bank = (P.get("issuer") or {}).get("bank")
        out.update({
            "invoice_kind": None,
            "parties": {"issuer": party(P.get("issuer")), "bill_to": party(P.get("bill_to")), "ship_to": party(P.get("ship_to"))},
            "due_date": dates.get("due_date"),
            "payment_instructions": extra.get("payment_instructions"),
            # gold의 계좌번호 키는 "account" (이전에는 "account_number"를 읽어 항상 null이 되던 버그)
            "bank": {"bank_name": bank.get("bank_name"), "account_name": None,
                     "account_number": bank.get("account") or bank.get("account_number"),
                     "iban": bank.get("iban"), "swift": bank.get("bic") or bank.get("swift")} if bank else None,
        })
    elif dt == "purchase_order":
        out.update({
            "parties": {"issuer": party(P.get("issuer")), "vendor": party(P.get("vendor")), "deliver_to": party(P.get("deliver_to"))},
            "delivery_date": dates.get("delivery_date"),
            "instructions": extra.get("instructions"),
            "carrier": refs.get("carrier"),
            "requested_by": refs.get("requested_by"),
        })
        used_refs |= {"carrier", "requested_by"}
    else:
        raise ValueError(f"지원하지 않는 문서 종류: {dt}")
    other = {k: (str(v) if v is not None else None) for k, v in refs.items() if k not in used_refs}
    # 스키마 v0.1에 칸이 없는 라우팅 번호는 버리지 않고 other_fields에 보관 (W-02에서 bank.routing 칸 추가 여부 결정)
    routing = ((P.get("issuer") or {}).get("bank") or {}).get("routing")
    if routing:
        other["bank_routing"] = str(routing)
    out["other_fields"] = other
    out["other_text"] = []
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="gold.json → TradePilot 스키마 v0.1")
    ap.add_argument("gold", nargs="?", type=Path)
    ap.add_argument("-o", "--out", type=Path)
    ap.add_argument("--eval-dir", type=Path, help="평가셋 폴더 전체 변환 (<type>/<doc_id>/gold.json → gold_v0.json)")
    a = ap.parse_args()
    if a.eval_dir:
        n = 0
        for g in sorted(a.eval_dir.glob("*/*/gold.json")):
            res = convert(json.loads(g.read_text(encoding="utf-8")))
            (g.parent / "gold_v0.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
            n += 1
        print(f"변환 {n}건 → 각 문서 폴더의 gold_v0.json")
        return
    if not a.gold:
        ap.error("gold.json 경로 또는 --eval-dir 를 지정하세요")
    res = json.dumps(convert(json.loads(a.gold.read_text(encoding="utf-8"))), ensure_ascii=False, indent=2)
    if a.out:
        a.out.write_text(res, encoding="utf-8")
    else:
        print(res)


if __name__ == "__main__":
    main()
