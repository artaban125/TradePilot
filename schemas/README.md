# schemas — 추출 JSON 스키마 (v0.1 초안)

VLM이 송장·발주서에서 뽑아내는 JSON의 **정해진 형식**입니다.
VLM(김종호) → 검증·RAG·LLM(이규남) → 화면(한병준)이 모두 이 형식을 주고받으므로, 세 파트를 잇는 **계약**입니다.

> **상태: 초안 v0.1** — W-02(12.01~12.03)에서 팀이 검토해 v1.0으로 확정합니다. 확정 전까지는 바뀔 수 있습니다.

## 파일

| 파일 | 내용 |
| --- | --- |
| `common.schema.json` | 공통 칸(문서번호·날짜·통화·품목·금액·결제조건·비고·무역 조건)과 값 형식(금액·비율·날짜·회사) |
| `invoice.schema.json` | 송장: 공통 + 청구처·배송지·지급 기한·결제 안내·계좌 |
| `purchase_order.schema.json` | 발주서: 공통 + 공급사·납품처·납기일·요청 문구·운송사·요청자 |
| `examples/invoice.example.json` | 송장 예시 (데이터셋 INV0057012) |
| `examples/purchase_order.example.json` | 발주서 예시 (데이터셋 PO-2017-1637328) |

도구: `tools/validate_json.py`(형식 검사), `tools/gold_to_schema.py`(데이터셋 정답을 이 형식으로 변환)

## 구조

```
{
  "schema_version": "0.1",
  "doc_type": "invoice" | "purchase_order",
  "number", "issue_date", "currency",
  "parties": {                      ← 문서 종류에 따라 다름
     송장:   issuer(판매자), bill_to(청구처), ship_to(배송지)
     발주서: issuer(구매자), vendor(공급사), deliver_to(납품처)
  },                                   각 회사 = {name, city, country}
  "items": [ {sku, description, quantity, unit, unit_price, discount_rate, tax_rate, line_total,
              hs_code, country_of_origin} ],
  "totals": {gross, discount_total, subtotal, freight, taxes: [{label, rate, amount}], tax_total, total},
  "payment_terms", "notes",
  송장만:   "invoice_kind", "due_date", "payment_instructions", "bank": {bank_name, account_name, account_number, iban, swift}
  발주서만: "delivery_date", "instructions", "carrier", "requested_by",
  "trade": {incoterms: {rule, place}, payment_method, port_of_loading, port_of_discharge,
            latest_shipment_date, partial_shipment, transshipment} | null,
  "other_fields": {"이름": "값"},     ← 스키마에 없는 '이름: 값' 항목
  "other_text": ["문장", ...]         ← 스키마에 없는 문장
}
```

## 값 규칙

| 종류 | 규칙 | 예 |
| --- | --- | --- |
| 금액 | 숫자와 점만 쓴 **문자열**. 통화 기호·천 단위 쉼표 없음. 할인 금액도 양수 | `"12814.65"`, `"243.01"` |
| 비율 | 소수 문자열. 2% → `"0.02"` | `"0.0825"` |
| 날짜 | `YYYY-MM-DD` | `"2024-10-21"` |
| 통화 | ISO 4217 대문자 3글자 | `"GBP"` |
| 수량 | 숫자 | `11` |
| 회사 | `name`, `city`(도시 이름만, 거리·우편번호 제외), `country` | `{"name": "Atlas Cycles PLC", "city": "Leeds", "country": "United Kingdom"}` |
| 글자 | 문서에 인쇄된 그대로 (번역·요약하지 않음) | `"Net 15 days"` |
| 없는 값 | 문서에 인쇄되지 않았으면 **`null`**. 추측 금지 | |
| 세금 | 세금이 여러 줄이면 `taxes`에 줄마다 적음. **합산은 코드가 함**. 인쇄된 합계가 있을 때만 `tax_total` | |
| 무역 조건 | 무역 문서에만 채우고, 없으면 `trade: null` | `{"incoterms": {"rule": "FOB", "place": "Shenzhen"}}` |
| 스키마 밖 정보 | 버리지 말고 `other_fields` 또는 `other_text`에 원문 그대로 | `{"customer_id": "AW00029995"}` |

## 검사

```bash
pip install jsonschema
python tools/validate_json.py schemas/examples/invoice.example.json
python tools/validate_json.py members/jongho/vlm_test/results/<run>/*.json
```

틀린 값이 있으면 어느 칸이 왜 틀렸는지 알려 줍니다.
```
FAIL result.json
     - issue_date: '06/10/2024' does not match '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
     - totals/total: '15,691.93' does not match ...
     - (최상위): 스키마에 없는 칸 ['extra_field'] → other_fields / other_text 에 넣으세요
```

## 정답(gold)을 같은 형식으로 바꾸기

```bash
python tools/gold_to_schema.py data/eval/tradepilot_eval_v1/invoice/<doc_id>/gold.json
python tools/gold_to_schema.py --eval-dir data/eval/tradepilot_eval_v1   # 전체 → 각 폴더에 gold_v0.json
```
평가셋 정답 100건을 변환해 검사한 결과 **스키마 위반 0건**입니다.

## 지금 VLM 테스트 형식(`members/knlee/vlm_test`)과 다른 점

| 항목 | 지금 테스트 형식 | v0.1 |
| --- | --- | --- |
| 버전 | 없음 | `schema_version: "0.1"` |
| 당사자 | 5개(issuer·bill_to·ship_to·vendor·deliver_to)를 모든 문서에 | 문서 종류에 맞는 3개만 |
| 날짜 | 송장에도 `delivery_date`, 발주서에도 `due_date` | 송장은 `due_date`, 발주서는 `delivery_date`만 |
| 품목 | `unit`, `tax_rate` 없음 | 추가, `hs_code`·`country_of_origin` 추가 |
| 세금 | `tax_total` 하나 | 줄별 `taxes` + 인쇄된 `tax_total` (두 줄 합산 오류 대응) |
| 계좌 | 없음 | 송장 `bank` (IBAN·SWIFT 검증용) |
| 무역 조건 | 없음 | `trade` 블록 |
| 스키마 밖 정보 | 버려짐 | `other_fields`, `other_text` |

VLM 프롬프트를 이 형식으로 바꾸는 것은 W-05(VLM 개선 실험)에서 진행합니다. 바꾼 뒤 정확도가 떨어지지 않는지 기준선과 비교합니다.

## 확정 전에 팀이 정할 것 (W-02)
1. 회사 정보에 주소 전체·전화·이메일까지 넣을지 (지금은 이름·도시·나라만)
2. `trade` 블록 칸이 충분한지 (합성 무역 문서 생성 범위와 맞춰야 함)
3. 금액을 문자열로 둘지 숫자로 둘지 (지금은 반올림 오차를 피하려고 문자열)
4. 견적서(quote)를 나중에 추가할 때 `invoice` 스키마를 확장할지
