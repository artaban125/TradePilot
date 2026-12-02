"""프롬프트 s05 = s04 + 세 데이터(HF·AI Hub·합성 PO) 정답 규칙 맞춤 (이규남 「프롬프트 s05 수정 지시문」 2026-11-30).

scripts/prompt.py 는 고치지 않고 여기서 s04 를 불러 바꾼다 (커밋 없이 시험용).
바꾼 곳 3가지: [1] 품목 hs_code·country_of_origin 허용  [2] other_text 허용  [3] other_fields 정해 둔 키 추가
s06: [4] 발주서 당사자 역할 [5] buyer  (s05 는 시험 학습 모델 재현용으로 그대로 둠, 12-02 회의 결정·이규남 작업 지시)
예시 값은 지시문의 예시 대신 **학습·평가 데이터에 없는 가짜 값**을 쓴다 (예시 복사 환각·R-18 오탐 방지, 사용자 결정 11-30).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from prompt import PROMPTS, SCHEMA_PROMPT_S04, TEXT_HINT  # noqa: E402,F401

_REPLACE = [
    # [1] hs_code·country_of_origin
    ('        "hs_code": null, "country_of_origin": null}\n',
     '        "hs_code": string or null, "country_of_origin": string or null}\n'),
    ('- tax_rate: the item\'s tax rate only if the item table has a tax column; otherwise null.\n',
     '- tax_rate: the item\'s tax rate only if the item table has a tax column; otherwise null.\n'
     '- hs_code: the HS code printed for the item, as printed (e.g. "9999.99"); null if not printed.\n'
     '- country_of_origin: the origin printed for the item (item column only); null if not printed.\n'
     '  A document-level "Country of Origin" goes to other_fields.country_of_origin.\n'),
    # [2] other_text
    ('- trade: only if Incoterms or other trade terms are printed; otherwise null. other_text: [].\n',
     '- trade: only if Incoterms or other trade terms are printed; otherwise null.\n'
     '- other_text: printed sentences that fit no field (e.g. "AMOUNT IN WORDS: FORTY TWO UNITS ONLY",\n'
     '  "Goods remain property of the seller until paid."), exactly as printed; [] if none.\n'
     '  Do not put footer text (thank-you lines, website, e-mail, phone) here.\n'),
    # [3] other_fields 정해 둔 키 추가
    ('  "Approved By" -> approved_by. Other labels: snake_case of the label. Leave out the ones not printed.\n',
     '  "Approved By" / "Authorized by" -> approved_by, "Notify Party" -> notify_party, "Vessel" -> vessel,\n'
     '  "Voyage No." / "Voy." -> voyage_no (split "SEA EXAMPLE V.001" into the two), "L/C No." -> lc_number,\n'
     '  L/C date -> lc_date, "L/C Issuing Bank" -> lc_issuing_bank, "B/L No." -> bl_number,\n'
     '  "Final Destination" -> final_destination, "Sailing on or about" -> sailing_on_or_about,\n'
     '  "Shipping Marks" / "Marks" -> shipping_marks, signer under "Signed by" / "Signature" /\n'
     '  "Authorised Signatory" -> signed_by, pre-2010 terms such as DEQ, DES, DAF, DDU -> delivery_terms\n'
     '  (trade.incoterms stays null). Other labels: snake_case of the label. Leave out the ones not printed.\n'
     '  Values exactly as printed; only order_date is written as YYYY-MM-DD (other dates as printed,\n'
     '  e.g. "01-Jan-1999").\n'),
]

SCHEMA_PROMPT_S05 = SCHEMA_PROMPT_S04
for _old, _new in _REPLACE:
    n = SCHEMA_PROMPT_S05.count(_old)
    assert n == 1, (n, _old)
    SCHEMA_PROMPT_S05 = SCHEMA_PROMPT_S05.replace(_old, _new)
assert SCHEMA_PROMPT_S05.count('"other_text": []') == 2
SCHEMA_PROMPT_S05 = SCHEMA_PROMPT_S05.replace('"other_text": []', '"other_text": [string, ...]')

ALL_PROMPTS = dict(PROMPTS)
ALL_PROMPTS["s05"] = ("s05-20261201 (schema v0.2)", SCHEMA_PROMPT_S05)

# s06 = s05 + 발주서 당사자 역할 + buyer 정해 둔 키 (12-02 회의 결정)
_REPLACE_S06 = [
    # [4] 발주서 issuer/vendor 역할 (레터헤드 없는 양식 P03에서 19/25 뒤바뀜)
    ('- vendor: the "Vendor" / "Supplier" block of a purchase order.\n',
     '- vendor: the "Vendor" / "Supplier" block of a purchase order.\n'
     '- On a purchase order the issuer is the buyer who places the order, even without a letterhead: take it from\n'
     '  the "Buyer" / "Purchaser" / "Ordered by" block. A "Vendor" / "Supplier" / "Seller" / "To" / "Messrs." block\n'
     '  is always vendor, never issuer.\n'),
    # [5] buyer 정해 둔 키 (AI Hub T4 "Buyer (if not consignee)" 50/50 이 ship_to 로 감)
    ('  "Final Destination" -> final_destination, "Sailing on or about" -> sailing_on_or_about,\n',
     '  "Final Destination" -> final_destination, "Sailing on or about" -> sailing_on_or_about,\n'
     '  "Buyer (if not consignee)" on an invoice -> buyer (not ship_to),\n'),
]
SCHEMA_PROMPT_S06 = SCHEMA_PROMPT_S05
for _old, _new in _REPLACE_S06:
    n = SCHEMA_PROMPT_S06.count(_old)
    assert n == 1, (n, _old)
    SCHEMA_PROMPT_S06 = SCHEMA_PROMPT_S06.replace(_old, _new)
ALL_PROMPTS["s06"] = ("s06-20261202 (schema v0.2)", SCHEMA_PROMPT_S06)

if __name__ == "__main__":
    import difflib
    print(ALL_PROMPTS["s05"][0], len(SCHEMA_PROMPT_S05), "chars (s04", len(SCHEMA_PROMPT_S04), ")")
    for line in difflib.unified_diff(SCHEMA_PROMPT_S04.splitlines(), SCHEMA_PROMPT_S05.splitlines(), lineterm="", n=0):
        if line.startswith(("+", "-")) and not line.startswith(("+++", "---")):
            print(line)
