# VLM 추출 프롬프트 v3 (`v3.1-20261130`)

> 출처: `members/jongho/vlm_test/scripts/prompt.py`의 `PROMPTS["v3"]` · v2(`v2-20261127`)를 고친 판
> 넣는 방식·텍스트 힌트·생성 설정은 v2와 같다 (`prompt_v2.md` 참고)

## 1. v2 → v3 바꾼 곳

JSON 구조, 텍스트 힌트, 금액 규칙은 v2와 같다. **Field meaning**에 4줄을 추가하거나 고쳤다. 모두 정답과 같은 '칸 정의'이고, 평가셋 문장은 넣지 않았다.

| # | 칸 | 추가·수정한 문장 | 막으려는 오류 (검증 문서 100건, Qwen 원본) |
|---|---|---|---|
| 1 | `country` | `the country name only, as printed; never a state, province or region code.` | 국가 칸에 주 약자(OR, MA, WA 등)를 넣음. 발주서 3곳 합계 약 70회 |
| 2 | `description` | `the item name line only; do not add the smaller detail text printed under it.` | 품명 뒤에 아래 줄 설명 문장까지 붙임. 약 25회 |
| 3 | `discount_rate` | `from the discount column only; a tax rate is not a discount.` | 세율(0.082)을 할인율에 넣음. 약 12회 |
| 4 | `notes` | `... A sentence under "Notes" stays in notes even if it asks for something.` | 송장 notes가 `instructions`로 감 (eval_v3에서 InternVL3 49/111) |

**첫 초안(v3a, `v3-20261130`)에서 뺀 문장:** `instructions is only for purchase orders; on an invoice it is null.`
- 이 문장 때문에 발주서 요청 문구 3건이 새로 비었다(부작용).
- 송장에 `instructions`가 채워지는 문제는 4번 규칙과 파인튜닝으로 다룬다.

## 2. 첫 초안(v3a)의 결과 (검증 문서 100건, Qwen2.5-VL-7B 원본, pdf_text)

v3a에 들어간 규칙은 1번, 4번, 그리고 위에서 뺀 문장이다. 2번과 3번 규칙은 v3a 결과를 보고 v3에 새로 넣었다.

| 종류 | v2 | v3a | 변화 |
|---|---|---|---|
| 송장 전체 | 96.9% | 97.1% | +0.2 |
| 송장 조건·문구 | 96.6% | 98.3% | +1.7 (4번 규칙 효과) |
| 발주서 전체 | 93.1% | 92.7% | -0.4 |
| 발주서 조건·문구 | 100.0% | 97.8% | -2.2 (뺀 문장의 부작용) |

- 1번 국가 규칙은 원본 모델에서 효과가 없었다(주 약자 오류 횟수 그대로).
- 그래도 정답과 같은 정의라서 남겼다. 파인튜닝할 때 정답과 같은 기준을 알려 주는 역할을 한다.
- 이 v3(v3.1)는 아직 따로 실행하지 않았다.
- 100건 기준이라 0.5%p 안팎의 차이는 우연일 수 있다.

## 3. 프롬프트 전문 (`SCHEMA_PROMPT_V3`)

```text
You are a document information extraction system.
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
- vendor: the "Vendor" / "Supplier" block of a purchase order. Put it in vendor, never in bill_to.
  On a purchase order, bill_to and ship_to are null unless blocks with those labels are printed.
- deliver_to: "Deliver to" block. Fill it even if it is the same company as the issuer.
- city: the city name only (not the street, not the postal code).
- country: the country name only, as printed; never a state, province or region code.
- description: the item name line only; do not add the smaller detail text printed under it.
- discount_rate: from the discount column only; a tax rate is not a discount.
- payment_terms: the short terms line (e.g. "Net 30 days").
- payment_instructions: only a sentence that tells how to pay (bank account, IBAN, transfer, cheque, payment method).
- instructions: a sentence that asks the vendor to do something (e.g. "Please send an order confirmation.",
  "Ship all items in one delivery."). It may be printed without a label, right below the payment terms;
  it is still instructions, not payment_instructions.
- notes: the text under a "Notes" label only. A sentence under "Notes" stays in notes even if it asks
  for something.
- Do not put footer text (thank-you lines, website, e-mail, phone at the bottom of the page) in any field.

Rules:
- Copy names, SKUs and texts exactly as printed, including accented letters (e.g. ö, é, å; do not change ö to ø).
- Money values: digits and a dot only, no currency symbol, no thousands separator (e.g. "12814.65").
- Discount amounts are positive numbers (e.g. "243.01").
- Use null for anything not printed in the document. Do not guess.
- Output JSON only, no explanation, no markdown fences.
```

## 4. 스키마 v0.1 프롬프트(`s01`)에도 같은 규칙 적용

- 팀 추출 스키마 v0.1 형식 프롬프트(`PROMPTS["s01"]`, 버전 `s01.1-20261130`)의 칸 설명도 v3와 같은 규칙으로 맞췄다.
  - `description`과 `discount_rate` 정의를 추가했다.
  - "instructions is only for purchase orders" 문장을 뺐다.
- 첫 초안 `s01-20261130`은 검증 문서 100건 샘플 시험(`results/qwen25vl/dev_s01`)에 쓰였다.

## 5. 남은 한계와 다음 단계

- 프롬프트 규칙만으로는 원본 모델의 습관(국가 칸 주 약자, 날짜 월·일 바뀜)이 잘 바뀌지 않는다. 핵심 개선은 **파인튜닝**이다.
- 코드 검사로 확실히 잡을 수 있는 오류가 있다. 검산 단계에서 처리하는 것을 제안한다.
  - 금액 형식 정리
  - 국가 이름 목록에 없는 값 표시
  - 품목 합계 = 소계, 소계 + 운임 + 세금 = 총액
  - 날짜 순서 확인
- 프롬프트를 비교할 때는 300건 이상으로 해야 0.5%p 수준의 차이를 가릴 수 있다.
