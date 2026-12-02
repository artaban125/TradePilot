"""other_fields 키 동의어 정리: 문서 라벨 그대로 쓴 키를 정해 둔 키(B안)로 바꾼다.

- 목록은 무역 서류에서 흔히 쓰는 라벨의 **의미**로 정했다 (평가 정답을 보고 맞춘 것이 아님).
- 정해 둔 키로만 바꾼다. 정해 두지 않은 라벨끼리는 바꾸지 않는다.
- 바꿀 키가 이미 있으면 덮어쓰지 않고 그대로 둔다.
- approved_by(승인자)와 signed_by(서명자)는 뜻이 달라 서로 바꾸지 않는다.

추론 결과 폴더를 읽어 키를 정리한 사본을 만든다 (원본은 그대로):
  python members/knlee/vlm_ft/key_synonyms.py <results/run> <results/run_syn>
"""
import json
import re
import sys
from pathlib import Path

SYNONYMS = {
    "signed_by": ["name_of_authorized_signatory", "authorized_signatory", "authorised_signatory",
                  "name_of_authorised_signatory", "signatory", "signatory_name", "signature", "signed"],
    "lc_number": ["letter_of_credit_no", "letter_of_credit_number", "lc_no", "l_c_no", "lc",
                  "documentary_credit_no", "documentary_credit_number", "credit_no", "credit_number"],
    "lc_date": ["letter_of_credit_date", "l_c_date", "date_of_lc", "date_of_issue_of_lc"],
    "lc_issuing_bank": ["issuing_bank", "opening_bank", "lc_opening_bank", "lc_issuing_bank_name"],
    "bl_number": ["bill_of_lading_no", "bill_of_lading_number", "bl_no", "b_l_no", "b_l_number"],
    "delivery_terms": ["terms_of_delivery", "delivery_term", "delivery_condition", "delivery_conditions"],
    "vessel": ["vessel_name", "name_of_vessel", "ocean_vessel", "carrying_vessel"],
    "voyage_no": ["voyage", "voyage_number", "voy_no"],
    "notify_party": ["notify", "notify_party_name", "notify_address"],
    "shipping_marks": ["shipping_mark", "marks_and_numbers", "marks_and_nos", "marks_nos", "marks"],
    "sailing_on_or_about": ["sailing_on_about", "on_or_about", "sailing_date_on_or_about"],
    "po_number": ["purchase_order_no", "purchase_order_number", "po_no", "p_o_no"],
    "country_of_origin": ["origin", "country_of_origin_of_goods", "made_in"],
    "buyer": ["buyer_if_not_consignee", "buyer_if_other_than_consignee", "buyer_other_than_consignee"],
}
ALIAS = {a: k for k, al in SYNONYMS.items() for a in al}


def snake(k):
    return re.sub(r"_+", "_", re.sub(r"[^0-9a-z]+", "_", str(k).lower())).strip("_")


def normalize_keys(pred):
    """pred(dict)의 other_fields 키를 정리한다. 바꾼 (원래 키, 새 키) 목록을 돌려준다."""
    of = pred.get("other_fields") if isinstance(pred, dict) else None
    if not isinstance(of, dict):
        return []
    changed, out = [], {}
    for k, v in of.items():
        t = ALIAS.get(snake(k))
        if t and t not in of and t not in out:
            out[t] = v
            changed.append((k, t))
        else:
            out[k] = v
    pred["other_fields"] = out
    return changed


def main():
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    n_files = n_changed = 0
    count = {}
    for f in src.rglob("*.json"):
        out = dst / f.relative_to(src)
        out.parent.mkdir(parents=True, exist_ok=True)
        rec = json.loads(f.read_text(encoding="utf-8"))
        if f.name != "run_config.json" and isinstance(rec.get("pred"), dict):
            ch = normalize_keys(rec["pred"])
            n_files += 1
            n_changed += bool(ch)
            for a, b in ch:
                count[f"{snake(a)} → {b}"] = count.get(f"{snake(a)} → {b}", 0) + 1
        out.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{src}: {n_files}건 중 {n_changed}건 키 정리")
    for k, c in sorted(count.items(), key=lambda x: -x[1]):
        print(f"  {c:4d}  {k}")


if __name__ == "__main__":
    main()
