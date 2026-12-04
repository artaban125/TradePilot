"""VLM 추출 프롬프트 (v1, v2).

v1: members/knlee/vlm_test/scripts/eval_vlm.py (커밋 6f1cba8)의 SCHEMA_PROMPT·TEXT_HINT를 문구 그대로 복사했다.
    11.24 Qwen 기준선과 같은 조건으로 모델을 비교하기 위해 수정하지 않는다.
v2: v1에서 eval_v1 실패 유형에 맞춰 Field meaning·Rules 일부만 바꿨다 (JSON 구조·TEXT_HINT는 같음).
    - instructions / payment_instructions 구분 기준, 꼬리말 제외, notes 범위
    - vendor를 bill_to에 넣지 않기, deliver_to는 발행사와 같아도 채우기
    - 악센트 문자 그대로 옮기기
    예시 문장은 평가 데이터에 없는 문장을 쓴다 (정답 문장을 알려 주지 않기 위해).
run_eval.py --prompt v1|v2 로 고른다.
"""

PROMPT_VERSION = "v1-knlee-6f1cba8"

SCHEMA_PROMPT = """You are a document information extraction system.
Read this business document image and return ONLY one JSON object with exactly this structure:

{
  "doc_type": "invoice | purchase_order | quote | shipping_order | packing_slip",
  "number": string,
  "issue_date": "YYYY-MM-DD",
  "due_date": "YYYY-MM-DD" or null,
  "delivery_date": "YYYY-MM-DD" or null,
  "currency": "ISO 4217 code, e.g. USD, EUR, GBP",
  "parties": {
    "issuer":     {"name": string, "city": string, "country": string},
    "bill_to":    {"name": string, "city": string, "country": string} or null,
    "ship_to":    {"name": string, "city": string, "country": string} or null,
    "vendor":     {"name": string, "city": string, "country": string} or null,
    "deliver_to": {"name": string, "city": string, "country": string} or null
  },
  "items": [
    {"sku": string, "description": string, "quantity": number,
     "unit_price": "decimal string", "discount_rate": "decimal string, 2% -> 0.02, none -> 0.00",
     "line_total": "decimal string"}
  ],
  "totals": {"gross": string or null, "discount_total": string or null, "subtotal": string or null,
             "freight": string or null, "tax_total": string or null, "total": string},
  "payment_terms": string or null,
  "payment_instructions": string or null,
  "instructions": string or null,
  "carrier": string or null,
  "notes": string or null
}

Field meaning:
- issuer: the company whose letterhead/logo is on the document.
- bill_to: "Bill to" block. ship_to: "Ship to" block. Fill both if both are printed, even if identical.
- vendor: the supplier the order is placed with (purchase orders). deliver_to: "Deliver to" block.
- city: the city name only (not the street, not the postal code).
- payment_terms: the short terms line (e.g. "Net 30 days"). payment_instructions: the sentence about how to pay.
- instructions: request sentences to the vendor (purchase orders). notes: the "Notes" text.

Rules:
- Copy names, SKUs and texts exactly as printed.
- Money values: digits and a dot only, no currency symbol, no thousands separator (e.g. "12814.65").
- Discount amounts are positive numbers (e.g. "243.01").
- Use null for anything not printed in the document. Do not guess.
- Output JSON only, no explanation, no markdown fences."""

TEXT_HINT = """

The exact text of this document, extracted from the PDF text layer in reading order, is given below.
Use it to read characters and numbers precisely; use the image for layout (which value belongs to which label/column).
<<<PDF_TEXT
{text}
PDF_TEXT>>>"""

# ---------------------------------------------------------------- v2
_V2_REPLACE = [
    ('- vendor: the supplier the order is placed with (purchase orders). deliver_to: "Deliver to" block.\n',
     '- vendor: the "Vendor" / "Supplier" block of a purchase order. Put it in vendor, never in bill_to.\n'
     '  On a purchase order, bill_to and ship_to are null unless blocks with those labels are printed.\n'
     '- deliver_to: "Deliver to" block. Fill it even if it is the same company as the issuer.\n'),
    ('- payment_terms: the short terms line (e.g. "Net 30 days"). payment_instructions: the sentence about how to pay.\n'
     '- instructions: request sentences to the vendor (purchase orders). notes: the "Notes" text.\n',
     '- payment_terms: the short terms line (e.g. "Net 30 days").\n'
     '- payment_instructions: only a sentence that tells how to pay (bank account, IBAN, transfer, cheque, payment method).\n'
     '- instructions: a sentence that asks the vendor to do something (e.g. "Please send an order confirmation.",\n'
     '  "Ship all items in one delivery."). It may be printed without a label, right below the payment terms;\n'
     '  it is still instructions, not payment_instructions.\n'
     '- notes: the text under a "Notes" label only.\n'
     '- Do not put footer text (thank-you lines, website, e-mail, phone at the bottom of the page) in any field.\n'),
    ('- Copy names, SKUs and texts exactly as printed.\n',
     '- Copy names, SKUs and texts exactly as printed, including accented letters (e.g. ö, é, å; do not change ö to ø).\n'),
]
SCHEMA_PROMPT_V2 = SCHEMA_PROMPT
for _old, _new in _V2_REPLACE:
    assert SCHEMA_PROMPT_V2.count(_old) == 1, _old
    SCHEMA_PROMPT_V2 = SCHEMA_PROMPT_V2.replace(_old, _new)

# ---------------------------------------------------------------- v3a (첫 v3 초안, 기록용으로 남김)
# v2 + 일반 규칙 3개. 검증 문서 100건(Qwen 원본)에서 효과가 작았고 "instructions 는 발주서에만" 문장이
# 발주서 요청 문구 3건을 비우는 부작용을 냄 → 아래 v3 에서 수정. 결과: results/qwen25vl/dev_v3
_V3A_REPLACE = [
    ('- city: the city name only (not the street, not the postal code).\n',
     '- city: the city name only (not the street, not the postal code).\n'
     '- country: the country name only, as printed; never a state, province or region code.\n'),
    ('  it is still instructions, not payment_instructions.\n'
     '- notes: the text under a "Notes" label only.\n',
     '  it is still instructions, not payment_instructions. instructions is only for purchase orders;\n'
     '  on an invoice it is null.\n'
     '- notes: the text under a "Notes" label only. A sentence under "Notes" stays in notes even if it asks\n'
     '  for something.\n'),
]
SCHEMA_PROMPT_V3A = SCHEMA_PROMPT_V2
for _old, _new in _V3A_REPLACE:
    assert SCHEMA_PROMPT_V3A.count(_old) == 1, _old
    SCHEMA_PROMPT_V3A = SCHEMA_PROMPT_V3A.replace(_old, _new)

# ---------------------------------------------------------------- v3 (v2 개선판, 평가셋 문장은 넣지 않음)
# v2 → v3 바꾼 점 (검증 문서 100건 오류 분석 기준, 모두 정답과 같은 '칸 정의'만 추가):
#   + country: 나라 이름만, 주·지역 약자 금지        (국가 칸에 OR·MA 등 주 약자)
#   + notes:   "Notes" 아래 문장은 요청처럼 보여도 notes (송장 notes 가 instructions 로 감)
#   + description: 품목 이름 줄만, 아래 작은 설명 줄 제외 (품명에 설명 문장까지 붙임)
#   + discount_rate: 할인 열 값만, 세율은 할인이 아님   (세율 0.082 를 할인율에 넣음)
#   - v3a 의 "instructions 는 발주서에만" 문장은 뺌 (발주서 요청 문구를 비우는 부작용)
_V3_REPLACE = [
    ('- city: the city name only (not the street, not the postal code).\n',
     '- city: the city name only (not the street, not the postal code).\n'
     '- country: the country name only, as printed; never a state, province or region code.\n'
     '- description: the item name line only; do not add the smaller detail text printed under it.\n'
     '- discount_rate: from the discount column only; a tax rate is not a discount.\n'),
    ('- notes: the text under a "Notes" label only.\n',
     '- notes: the text under a "Notes" label only. A sentence under "Notes" stays in notes even if it asks\n'
     '  for something.\n'),
]
SCHEMA_PROMPT_V3 = SCHEMA_PROMPT_V2
for _old, _new in _V3_REPLACE:
    assert SCHEMA_PROMPT_V3.count(_old) == 1, _old
    SCHEMA_PROMPT_V3 = SCHEMA_PROMPT_V3.replace(_old, _new)

# ---------------------------------------------------------------- s01: 팀 추출 스키마 v0.1 (schemas/, 6b7fa60) 형식
# 칸 구조·순서는 tools/gold_to_schema.py 와 같다. 칸 설명은 v3(v3.1) 규칙을 그대로 옮기고, 새 칸 설명만 추가했다.
SCHEMA_PROMPT_S01 = """You are a document information extraction system.
Read this business document image and return ONLY one JSON object in the TradePilot extraction schema v0.1.
Use the structure for the document type (invoice or purchase_order). Keep the keys in this order.

Invoice:
{
  "schema_version": "0.1",
  "doc_type": "invoice",
  "number": string,
  "issue_date": "YYYY-MM-DD",
  "currency": "ISO 4217 code, e.g. USD, EUR, GBP",
  "items": [ITEM, ...],
  "totals": TOTALS,
  "payment_terms": string or null,
  "notes": string or null,
  "trade": TRADE or null,
  "invoice_kind": "commercial" | "proforma" | null,
  "parties": {"issuer": PARTY, "bill_to": PARTY, "ship_to": PARTY},
  "due_date": "YYYY-MM-DD" or null,
  "payment_instructions": string or null,
  "bank": {"bank_name": string or null, "account_name": string or null, "account_number": string or null,
           "iban": string or null, "swift": string or null} or null,
  "other_fields": {"name": "value", ...},
  "other_text": []
}

Purchase order:
{
  "schema_version": "0.1",
  "doc_type": "purchase_order",
  "number": string,
  "issue_date": "YYYY-MM-DD",
  "currency": "ISO 4217 code",
  "items": [ITEM, ...],
  "totals": TOTALS,
  "payment_terms": string or null,
  "notes": string or null,
  "trade": TRADE or null,
  "parties": {"issuer": PARTY, "vendor": PARTY, "deliver_to": PARTY},
  "delivery_date": "YYYY-MM-DD" or null,
  "instructions": string or null,
  "carrier": string or null,
  "requested_by": string or null,
  "other_fields": {"name": "value", ...},
  "other_text": []
}

PARTY = {"name": string, "city": string, "country": string} or null
ITEM = {"sku": string, "description": string, "quantity": number, "unit": string or null,
        "unit_price": "decimal string", "discount_rate": "decimal string, 2% -> 0.02, none -> 0.00",
        "tax_rate": "decimal string" or null, "line_total": "decimal string",
        "hs_code": null, "country_of_origin": null}
TOTALS = {"gross": string or null, "discount_total": string or null, "subtotal": string, "freight": string or null,
          "taxes": [{"label": string or null, "rate": "decimal string" or null, "amount": "decimal string"}, ...],
          "tax_total": string or null, "total": string}
TRADE = {"incoterms": {"rule": "EXW|FCA|CPT|CIP|DAP|DPU|DDP|FAS|FOB|CFR|CIF", "place": string} or null,
         "payment_method": string or null, "port_of_loading": string or null, "port_of_discharge": string or null,
         "latest_shipment_date": "YYYY-MM-DD" or null, "partial_shipment": "allowed" | "not_allowed" | null,
         "transshipment": "allowed" | "not_allowed" | null}

Field meaning:
- issuer: the company whose letterhead/logo is on the document (seller on an invoice, buyer on a purchase order).
- bill_to: "Bill to" block. ship_to: "Ship to" block. Fill both if both are printed, even if identical.
- vendor: the "Vendor" / "Supplier" block of a purchase order.
- deliver_to: "Deliver to" block. Fill it even if it is the same company as the issuer.
- city: the city name only (not the street, not the postal code).
- country: the country name only, as printed; never a state, province or region code.
- unit: the unit of measure printed for the item (e.g. "EA", "12 - 355 ml bottles"); null if not printed.
- tax_rate: the item's tax rate only if the item table has a tax column; otherwise null.
- taxes: one entry per printed tax line (rate 8% -> "0.08"). tax_total: the printed tax amount.
- payment_terms: the short terms line (e.g. "Net 30 days").
- payment_instructions: only a sentence that tells how to pay (bank account, IBAN, transfer, cheque, payment method).
- bank: the bank details printed on an invoice. swift: the SWIFT/BIC code. account_number: the "Account" number.
- instructions: a sentence that asks the vendor to do something (e.g. "Please send an order confirmation.",
  "Ship all items in one delivery."). It may be printed without a label, right below the payment terms;
  it is still instructions, not payment_instructions. instructions is only for purchase orders.
- notes: the text under a "Notes" label only. A sentence under "Notes" stays in notes even if it asks
  for something.
- other_fields: other printed "label: value" references not covered above, with snake_case names
  (e.g. customer_id, order_id, po_number, salesperson, account_number). Leave out the ones not printed.
- trade: only if Incoterms or other trade terms are printed; otherwise null. other_text: [].
- Do not put footer text (thank-you lines, website, e-mail, phone at the bottom of the page) in any field.

Rules:
- Copy names, SKUs and texts exactly as printed, including accented letters (e.g. ö, é, å; do not change ö to ø).
- Money values: digits and a dot only, no currency symbol, no thousands separator (e.g. "12814.65").
- Discount amounts are positive numbers (e.g. "243.01").
- Use null for anything not printed in the document. Do not guess.
- Output JSON only, no explanation, no markdown fences."""

# ---------------------------------------------------------------- s02: 팀 추출 스키마 v0.2 (schemas/, 01a9c4e)
# 칸 구조·권장 출력 순서는 schemas/README.md 와 tools/gold_to_schema.py(ORDER) 와 같다 (발주서는 instructions 가 notes 앞).
# 칸 설명은 v3 규칙 + v0.2 새 칸(details·tax_id·routing_number·bank 공통·other_fields 정해 둔 키). 평가셋 문장은 넣지 않음.
SCHEMA_PROMPT_S02 = """You are a document information extraction system.
Read this business document image and return ONLY one JSON object in the TradePilot extraction schema v0.2.
Use the structure for the document type (invoice or purchase_order). Keep the keys in this order,
always write every key shown (use null when not printed), and do not add other keys.

Invoice:
{
  "schema_version": "0.2",
  "doc_type": "invoice",
  "invoice_kind": "commercial" | "proforma" | null,
  "number": string,
  "issue_date": "YYYY-MM-DD",
  "due_date": "YYYY-MM-DD" or null,
  "currency": "ISO 4217 code, e.g. USD, EUR, GBP",
  "parties": {"issuer": ISSUER, "bill_to": PARTY, "ship_to": PARTY},
  "items": [ITEM, ...],
  "totals": TOTALS,
  "payment_terms": string or null,
  "payment_instructions": string or null,
  "bank": BANK or null,
  "notes": string or null,
  "trade": TRADE or null,
  "other_fields": {"name": "value", ...},
  "other_text": []
}

Purchase order:
{
  "schema_version": "0.2",
  "doc_type": "purchase_order",
  "number": string,
  "issue_date": "YYYY-MM-DD",
  "delivery_date": "YYYY-MM-DD" or null,
  "currency": "ISO 4217 code",
  "parties": {"issuer": ISSUER, "vendor": PARTY, "deliver_to": PARTY},
  "items": [ITEM, ...],
  "totals": TOTALS,
  "payment_terms": string or null,
  "instructions": string or null,
  "carrier": string or null,
  "requested_by": string or null,
  "bank": BANK or null,
  "notes": string or null,
  "trade": TRADE or null,
  "other_fields": {"name": "value", ...},
  "other_text": []
}

ISSUER = {"name": string, "city": string, "country": string, "tax_id": string or null}
PARTY = {"name": string, "city": string, "country": string} or null
ITEM = {"sku": string, "description": string, "details": string or null, "quantity": number, "unit": string or null,
        "unit_price": "decimal string", "discount_rate": "decimal string, 2% -> 0.02, none -> 0.00",
        "tax_rate": "decimal string" or null, "line_total": "decimal string",
        "hs_code": null, "country_of_origin": null}
TOTALS = {"gross": string or null, "discount_total": string or null, "subtotal": string, "freight": string or null,
          "taxes": [{"label": string or null, "rate": "decimal string" or null, "amount": "decimal string"}, ...],
          "tax_total": string or null, "total": string}
BANK = {"bank_name": string or null, "account_name": string or null, "account_number": string or null,
        "routing_number": string or null, "iban": string or null, "swift": string or null}
TRADE = {"incoterms": {"rule": "EXW|FCA|CPT|CIP|DAP|DPU|DDP|FAS|FOB|CFR|CIF", "place": string} or null,
         "payment_method": string or null, "port_of_loading": string or null, "port_of_discharge": string or null,
         "latest_shipment_date": "YYYY-MM-DD" or null, "partial_shipment": "allowed" | "not_allowed" | null,
         "transshipment": "allowed" | "not_allowed" | null}

Field meaning:
- issuer: the company whose letterhead/logo is on the document (seller on an invoice, buyer on a purchase order).
  tax_id: the issuer's tax number exactly as printed with its label (e.g. "VAT GB123456789", "EIN 12-3456789").
- bill_to: "Bill to" block. ship_to: "Ship to" block. Fill both if both are printed, even if identical.
- vendor: the "Vendor" / "Supplier" block of a purchase order.
- deliver_to: "Deliver to" block. Fill it even if it is the same company as the issuer.
- city: the city name only (not the street, not the postal code).
- country: the country name only, as printed; never a state, province or region code.
- description: the item name line only. details: the smaller description line printed under the item name.
- unit: the unit of measure printed for the item; null if not printed.
- discount_rate: from the discount column only; a tax rate is not a discount.
- tax_rate: the item's tax rate only if the item table has a tax column; otherwise null.
- Rates keep the printed digits: 8.2% -> "0.082", 8.25% -> "0.0825".
- taxes: one entry per printed tax line. tax_total: the printed tax amount.
- payment_terms: the short terms line (e.g. "Net 30 days").
- payment_instructions: only a sentence that tells how to pay (bank account, IBAN, transfer, cheque, payment method).
- bank: the bank details printed on the document. account_number: the "Account" number.
  routing_number: the routing number. swift: the SWIFT/BIC code.
- instructions: a sentence that asks the vendor to do something (e.g. "Please send an order confirmation.",
  "Ship all items in one delivery."). It may be printed without a label, right below the payment terms;
  it is still instructions, not payment_instructions and not notes.
- notes: the text under a "Notes" label only. A sentence under "Notes" stays in notes even if it asks
  for something.
- other_fields: other printed "label: value" references. Use these names when they apply: order_id, order_date
  (YYYY-MM-DD), customer_id, po_number, salesperson, account_number (purchase order), approved_by.
  Leave out the ones not printed.
- trade: only if Incoterms or other trade terms are printed; otherwise null. other_text: [].
- Do not put footer text (thank-you lines, website, e-mail, phone at the bottom of the page) in any field.

Rules:
- Copy names, SKUs and texts exactly as printed, including accented letters (e.g. ö, é, å; do not change ö to ø).
- Money values: digits and a dot only, no currency symbol, no thousands separator (e.g. "12814.65").
- Discount amounts are positive numbers (e.g. "243.01").
- Use null for anything not printed in the document. Do not guess.
- Output JSON only, no explanation, no markdown fences."""

# ---------------------------------------------------------------- s03: s02 + 실제 무역 문서 대응 (2026-11-30)
# 근거: 「VLM 출력 규칙 후처리기 요건」 9절, 후처리기 검토 의견 (이규남), 실제 무역 문서 2건 시험 결과.
#   1) 실제 무역 문서 칸 이름 대응표 — 한병준 용어집(glossary_all.jsonl)의 lbl_*·tr_*·tax_*·bank_* 라벨만 사용 (일반 용어)
#   2) 예시 문장은 유지하되(대안 2) "문서에 같은 글자가 없으면 예시를 쓰지 말 것" 명시
#   3) discount_rate: 할인 열이 없으면 null ("0.00" 은 할인 열에 할인 없음이 인쇄된 경우만)
#   4) 합계 보조 칸(gross·discount_total·freight·tax_total): 인쇄된 줄만, 없으면 null ("0.00" 금지)
#   5) details: 설명 줄이 없으면 null, 수량·단위 반복 금지
_S03_REPLACE = [
    ('"unit_price": "decimal string", "discount_rate": "decimal string, 2% -> 0.02, none -> 0.00",',
     '"unit_price": "decimal string", "discount_rate": "decimal string (2% -> 0.02)" or null,'),
    ('- description: the item name line only. details: the smaller description line printed under the item name.\n',
     '- description: the item name line only. details: the smaller description line printed under the item name;\n'
     '  null if there is none. Never put the quantity or unit in details.\n'),
    ('- discount_rate: from the discount column only; a tax rate is not a discount.\n',
     '- discount_rate: from the discount column only; a tax rate is not a discount. "0.00" only when the discount\n'
     '  column shows no discount for the item; null when the item table has no discount column.\n'),
    ('- taxes: one entry per printed tax line. tax_total: the printed tax amount.\n',
     '- taxes: one entry per printed tax line. tax_total: the printed tax amount.\n'
     '- gross, discount_total, freight, tax_total: only when that line is printed; otherwise null (never "0.00").\n'),
    ('- Do not put footer text (thank-you lines, website, e-mail, phone at the bottom of the page) in any field.\n',
     '- Do not put footer text (thank-you lines, website, e-mail, phone at the bottom of the page) in any field.\n'
     '- Quoted examples in this prompt only show the kind of value. Never output an example text unless the same\n'
     '  text is printed in the document.\n'
     '\n'
     'Label map (trade documents use other labels for the same fields):\n'
     '- issuer: "Shipper", "Exporter", "Seller" on an invoice; "Buyer", "Purchaser" on a purchase order.\n'
     '- bill_to: "Bill To", "Sold To", "Invoice To", "Consignee". ship_to: "Ship To", "Delivery Address".\n'
     '- vendor: "Vendor", "Supplier", "Seller", "To" (the company the order is sent to).\n'
     '- issuer.tax_id: "VAT No.", "EIN", "Tax ID", "TIN", "Company Registration Number", "Business Registration No."\n'
     '- trade.incoterms: "Incoterms", "Terms of Delivery", "Delivery Terms", "Price Term" (e.g. "FOB Busan" -> rule FOB,\n'
     '  place Busan; place is null when only the rule is printed).\n'
     '- trade.payment_method: "Payment", "Terms of Payment" when the value is a method such as T/T, L/C, D/P, D/A.\n'
     '- trade.port_of_loading: "Port of Loading", "POL", "Port of Shipment", "Loading Port".\n'
     '- trade.port_of_discharge: "Port of Discharge", "POD", "Port of Destination", "Final Destination".\n'
     '- items[].hs_code: "HS Code", "HTS Code", "Tariff Code" printed for the item.\n'
     '- bank: "Bank Details", "Remit To". account_name: "Beneficiary". swift: "SWIFT", "BIC", "Swift Code".\n'
     '- other_fields: "Order No." -> order_id, "Order Date" -> order_date, "Customer ID" / "Customer No." -> customer_id,\n'
     '  "PO Number" / "P/O No." on an invoice -> po_number, "Salesperson" -> salesperson,\n'
     '  "Account No." on a purchase order -> account_number, "Approved By" -> approved_by.\n'
     '- notes: "Notes", "Remarks", "Comments"; but text that belongs to another field (payment terms, bank details,\n'
     '  delivery terms) goes to that field.\n'),
]
SCHEMA_PROMPT_S03 = SCHEMA_PROMPT_S02.replace("schema v0.2.\n", "schema v0.2.\n", 1)
for _old, _new in _S03_REPLACE:
    assert SCHEMA_PROMPT_S03.count(_old) == 1, _old
    SCHEMA_PROMPT_S03 = SCHEMA_PROMPT_S03.replace(_old, _new)

# ---------------------------------------------------------------- s04: s02 + s03 에서 효과가 있었던 부분만 (2026-11-30)
# 근거: 검증 문서 100건(Qwen 원본, 후처리 적용) s02 송장 94.6 / 발주서 92.4%, s03 94.7 / 91.0%.
#   s03 의 긴 무역 칸 대응표는 무역 칸 개선 효과가 없었고 프롬프트가 길어져 구조가 흔들렸으며(amount·tax_4%·P0),
#   AI Hub 정답(Final Destination → other_fields)과도 충돌해 넣지 않는다. 무역 칸은 학습 데이터 정답이 가르친다.
# s02 에 더한 것 (모두 v0.2 정답 규칙과 같은 '칸 정의'):
#   1) other_fields 라벨 대응 (스키마 v0.2 에 정해 둔 키) — s03 에서 기타 칸 +25%p
#   2) discount_rate: 할인 열이 없으면 null   3) 인쇄 안 된 합계 보조 칸 null
#   4) details: 설명 줄이 없으면 null, 수량·단위 반복 금지   5) 예시 문장 복사 금지 한 줄
_S04_REPLACE = _S03_REPLACE[:4] + [
    ('- Do not put footer text (thank-you lines, website, e-mail, phone at the bottom of the page) in any field.\n',
     '- Do not put footer text (thank-you lines, website, e-mail, phone at the bottom of the page) in any field.\n'
     '- Quoted examples in this prompt only show the kind of value; never output one unless it is printed.\n'),
    ('- other_fields: other printed "label: value" references. Use these names when they apply: order_id, order_date\n'
     '  (YYYY-MM-DD), customer_id, po_number, salesperson, account_number (purchase order), approved_by.\n'
     '  Leave out the ones not printed.\n',
     '- other_fields: other printed "label: value" references, with these names when they apply:\n'
     '  "Order No." / "Order ID" -> order_id, "Order Date" -> order_date (YYYY-MM-DD),\n'
     '  "Customer ID" / "Customer No." -> customer_id, "PO Number" / "P/O No." on an invoice -> po_number,\n'
     '  "Salesperson" / "Sales Rep" -> salesperson, "Account No." on a purchase order -> account_number,\n'
     '  "Approved By" -> approved_by. Other labels: snake_case of the label. Leave out the ones not printed.\n'),
]
SCHEMA_PROMPT_S04 = SCHEMA_PROMPT_S02
for _old, _new in _S04_REPLACE:
    assert SCHEMA_PROMPT_S04.count(_old) == 1, _old
    SCHEMA_PROMPT_S04 = SCHEMA_PROMPT_S04.replace(_old, _new)

PROMPTS = {  # --prompt 이름 -> (버전 문자열, 스키마 프롬프트)
    "v1": (PROMPT_VERSION, SCHEMA_PROMPT),
    "v2": ("v2-20261127", SCHEMA_PROMPT_V2),
    "v3a": ("v3-20261130", SCHEMA_PROMPT_V3A),        # 첫 v3 초안 (dev_v3 결과의 버전 문자열 그대로)
    "v3": ("v3.1-20261130", SCHEMA_PROMPT_V3),
    "s01": ("s01-20261130 (schema v0.1)", SCHEMA_PROMPT_S01),
    "s02": ("s02-20261130 (schema v0.2)", SCHEMA_PROMPT_S02),
    "s03": ("s03-20261130 (schema v0.2)", SCHEMA_PROMPT_S03),
    "s04": ("s04-20261130 (schema v0.2)", SCHEMA_PROMPT_S04),
}
