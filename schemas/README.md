# schemas — 추출 JSON 스키마 (v0.2)

VLM이 송장·발주서에서 뽑아내는 JSON의 **정해진 형식**입니다.
VLM(김종호) → 검증·RAG·LLM(이규남) → 화면(한병준)이 모두 이 형식을 주고받으므로, 세 파트를 잇는 **계약**입니다.

> **상태: v0.2 (2026-11-30)**: v0.1을 실제 데이터로 시험한 결과(김종호 11-30 보고, 한병준 용어집 검증 16장)를 반영했습니다.
> W-02(12.01~12.03)에서 팀이 확인해 v1.0으로 확정합니다. **VLM 학습 정답은 v0.2로 다시 만들어 주세요.**

## v0.1 → v0.2 변경 사항

| # | 변경 | 이유 (근거) |
| --- | --- | --- |
| 1 | `bank`를 **공통 칸**으로 옮김 (발주서에도 허용) | 발주서 2,530건에 은행 정보가 인쇄되어 있는데 v0.1에서는 버려졌음 (한병준) |
| 2 | `bank.routing_number` 칸 추가 | 송장 2,536건·발주서 1,012건에 인쇄. v0.1에서는 칸이 없어 버리거나 `other_fields`로 갔음 (한병준·김종호) |
| 3 | 회사에 `tax_id` 칸 추가 (`parties.*.tax_id`, 주로 발행사) | VAT·EIN 번호가 발행사에 항상 인쇄됨 (VAT 5,740건, EIN 11,003건) |
| 4 | 품목에 `details` 칸 추가: 품목 이름 아래 설명 줄 | `description`에 설명 줄까지 붙이는 오류 26건 (김종호), 설명 줄 8,278개 (한병준) |
| 5 | **권장 출력 순서** 정함: 발주서는 `instructions`를 `notes`보다 앞에 | 요청 문구 19건이 `notes`로 들어감. 프롬프트 칸 순서 영향 (김종호) |
| 6 | `other_fields` **정해 둔 키** 명시: `order_id`, `order_date`, `customer_id`, `po_number`, `salesperson`, `account_number`, `approved_by` | 주문일 6,654건 등 스키마 밖 값을 같은 이름으로 모으기 위해 |
| 7 | 세율은 **인쇄된 자릿수 그대로** (8.2%로 인쇄 → `"0.082"`) 규칙 명시 | 세금 줄의 55%가 소수 첫째 자리로만 인쇄됨 (김종호) |
| 8 | **VLM 출력 → `tools/normalize_extraction.py` → 검사** 순서 도입 | 스키마 위반 약 650칸이 금액의 `$`, 27건이 빠진 칸 (김종호). 형식은 코드로 고치고 모델은 내용에 집중 |
| - | `other_fields.bank_routing` (커밋 7687647의 임시 규칙) 폐지 → `bank.routing_number` | #2로 정식 칸이 생김 |

## 파일

| 파일 | 내용 |
| --- | --- |
| `common.schema.json` | 공통 칸(문서번호·날짜·통화·품목·금액·결제조건·계좌·비고·무역 조건)과 값 형식(금액·비율·날짜·회사) |
| `invoice.schema.json` | 송장: 공통 + 판매자·청구처·배송지, 지급 기한, 결제 안내, 송장 종류 |
| `purchase_order.schema.json` | 발주서: 공통 + 구매자·공급사·납품처, 납기일, 요청 문구, 운송사, 요청자 |
| `examples/*.example.json` | 송장(INV0057012)·발주서(PO-2017-1637328) 예시 |

도구 (`tools/`)

| 도구 | 하는 일 |
| --- | --- |
| `normalize_extraction.py` | VLM 출력의 **형식만** 다듬음. 금액 기호·쉼표 제거, "8.25%" → "0.0825", 빠진 칸을 null로 채움 |
| `validate_json.py` | 스키마 검사. 틀린 칸과 이유, 스키마에 없는 칸을 알려 줌 (`pip install jsonschema`) |
| `gold_to_schema.py` | 데이터셋 정답(gold.json)을 v0.2 형식으로 변환. 권장 출력 순서로 씀 |

## 구조와 권장 출력 순서

검사는 칸 순서와 상관없이 통과하지만, **VLM 프롬프트와 학습 정답은 아래 순서로 맞춰 주세요.** 순서가 모델의 칸 혼동에 영향을 줍니다.

```
송장 (invoice)
  schema_version, doc_type, invoice_kind, number, issue_date, due_date, currency,
  parties { issuer, bill_to, ship_to },
  items [ { sku, description, details, quantity, unit, unit_price, discount_rate, tax_rate, line_total,
            hs_code, country_of_origin } ],
  totals { gross, discount_total, subtotal, freight, taxes [ {label, rate, amount} ], tax_total, total },
  payment_terms, payment_instructions, bank, notes, trade, other_fields, other_text

발주서 (purchase_order)
  schema_version, doc_type, number, issue_date, delivery_date, currency,
  parties { issuer, vendor, deliver_to },
  items [ ... 송장과 같음 ... ],
  totals { ... 송장과 같음 ... },
  payment_terms, instructions, carrier, requested_by, bank, notes, trade, other_fields, other_text

회사 (party)  = { name, city, country, tax_id }      tax_id는 선택 (주로 issuer)
계좌 (bank)   = { bank_name, account_name, account_number, routing_number, iban, swift }
무역 (trade)  = { incoterms {rule, place}, payment_method, port_of_loading, port_of_discharge,
                  latest_shipment_date, partial_shipment, transshipment }  | null
```

## 값 규칙

| 종류 | 규칙 | 예 |
| --- | --- | --- |
| 금액 | 숫자와 점만 쓴 **문자열**. 통화 기호·천 단위 쉼표 없음. 할인 합계는 양수 | `"12814.65"`, `"243.01"` |
| 비율 | 소수 문자열. **인쇄된 자릿수 그대로** (8.25% → `"0.0825"`, 8.2% → `"0.082"`) | `"0.02"` |
| 날짜 | `YYYY-MM-DD` | `"2024-10-21"` |
| 통화 | ISO 4217 대문자 3글자 | `"GBP"` |
| 수량 | 숫자 | `11` |
| 회사 | `name`, `city`(도시 이름만), `country`(나라 이름. 주·지역 약자 아님), `tax_id`(선택) | `{"name": "Atlas Cycles PLC", "city": "Leeds", "country": "United Kingdom", "tax_id": "VAT GB656081621"}` |
| 품목 | `description` = 품목 이름 줄, `details` = 그 아래 설명 줄 | |
| 글자 | 문서에 인쇄된 그대로 (번역·요약하지 않음) | `"Net 15 days"` |
| 없는 값 | 문서에 인쇄되지 않았으면 **`null`**. 칸 자체를 빼지 않음. 추측 금지 | |
| 세금 | 줄마다 `taxes`에 적음. **합산은 코드가 함**. 인쇄된 합계가 있을 때만 `tax_total` | |
| 계좌 | 송장·발주서 모두 인쇄된 경우에만 `bank` | |
| 무역 조건 | 무역 문서에만 채우고, 없으면 `trade: null` | `{"incoterms": {"rule": "FOB", "place": "Shenzhen"}}` |
| 스키마 밖 정보 | 버리지 말고 `other_fields`(정해 둔 키 우선) 또는 `other_text`에 원문 그대로 | `{"order_date": "2024-10-01"}` |

`other_fields` 정해 둔 키: `order_id`(주문 번호), `order_date`(주문일), `customer_id`(고객 번호), `po_number`(송장에 적힌 발주 번호), `salesperson`(영업 담당), `account_number`(발주서의 거래처 번호), `approved_by`(승인자). 그 밖의 키는 문서 라벨을 snake_case로 씁니다.

## 사용 순서

```bash
pip install jsonschema
python tools/normalize_extraction.py pred.json -o pred_norm.json   # 1. 형식 정리
python tools/validate_json.py pred_norm.json                         # 2. 검사
```
```
FAIL pred_norm.json
     - issue_date: '06/10/2024' does not match '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
     - (최상위): 스키마에 없는 칸 ['extra_field'] → other_fields / other_text 에 넣으세요
```

정답 변환
```bash
python tools/gold_to_schema.py data/eval/tradepilot_eval_v1/invoice/<doc_id>/gold.json
python tools/gold_to_schema.py --eval-dir data/eval/tradepilot_eval_v1   # 전체 → 각 폴더에 gold_v0.json
```

**검증 결과 (v0.2)**
- 영문 test split 송장 1,077건 + 발주서 3,110건을 변환해 검사했고 **스키마 위반 0건**입니다.
- 일부러 틀린 VLM 출력으로 정규화를 시험했습니다. 금액 `$`·쉼표, `"9.69%"`, 빠진 `ship_to`·`payment_instructions`, 옛 버전 번호가 섞인 출력은 검사 오류 5건이 나왔지만, 정규화 후 **0건**이 되었습니다.

## 팀원별 할 일 (v0.2 반영)

| 담당 | 할 일 |
| --- | --- |
| 김종호 | 학습 정답을 v0.2로 재생성 (`bank` 공통, `routing_number`, `tax_id`, `details`, 출력 순서). 프롬프트 `s01`을 v0.2 칸·순서로 수정한 뒤 샘플 재시험. **채점 전 `normalize_extraction.py` 적용**. 서버 사본(`schemas_v0_1/`)과 자체 변환기 대신 이 폴더와 `tools/`를 써 주세요 |
| 한병준 | `schema_field_labels.yaml`을 v0.2로 수정: `bank`(공통), `bank.routing_number`, `parties.*.tax_id`, `items[].details` 추가, `other_fields.bank_routing` 삭제 |
| 이규남 | 검증 엔진(W-06)에 정규화 → 검사 순서 반영 |

## W-02에서 확정할 남은 안건
1. 회사 주소 전체·전화·이메일까지 넣을지 (지금은 이름·도시·나라·세금 번호)
2. `trade` 블록 칸이 충분한지 (합성 무역 문서 생성 범위와 맞춰야 함)
3. 금액을 문자열로 둘지 숫자로 둘지 (지금은 반올림 오차를 피하려고 문자열)
4. 품목 `unit`: 이 데이터에서는 인쇄된 단위가 없어 모두 null임 (김종호). 칸을 유지할지
5. 견적서(quote)를 나중에 추가할 때 `invoice` 스키마를 확장할지
