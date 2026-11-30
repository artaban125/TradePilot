# VLM 추출 프롬프트 v2 (`v2-20261127`)

> 출처: `members/jongho/vlm_test/scripts/prompt.py`의 `PROMPTS["v2"]` · 사용 모델: Qwen2.5-VL-7B, InternVL3-8B (같은 프롬프트)

## 넣는 방식

- 시스템 프롬프트 없이 **user 메시지 하나**에 `[이미지, 프롬프트]` 순서로 넣는다. 각 모델의 `apply_chat_template`를 쓴다.
- 입력 방식은 세 가지다.

| 입력 방식 | 이미지 | 텍스트 |
|---|---|---|
| scan | `scan.jpg` | 기본 프롬프트 |
| pdf | `pdf.png` | 기본 프롬프트 |
| pdf_text | `pdf.png` | 기본 프롬프트 + 텍스트 힌트(`TEXT_HINT`) |

- 생성 설정은 아래와 같다.
  - `do_sample=False`, `max_new_tokens=2000`
  - 이미지는 최대 1.6M 픽셀로 줄인다.
  - InternVL3는 타일을 최대 6개까지 쓴다.

## 1. 기본 프롬프트 (`SCHEMA_PROMPT_V2`)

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
- payment_terms: the short terms line (e.g. "Net 30 days").
- payment_instructions: only a sentence that tells how to pay (bank account, IBAN, transfer, cheque, payment method).
- instructions: a sentence that asks the vendor to do something (e.g. "Please send an order confirmation.",
  "Ship all items in one delivery."). It may be printed without a label, right below the payment terms;
  it is still instructions, not payment_instructions.
- notes: the text under a "Notes" label only.
- Do not put footer text (thank-you lines, website, e-mail, phone at the bottom of the page) in any field.

Rules:
- Copy names, SKUs and texts exactly as printed, including accented letters (e.g. ö, é, å; do not change ö to ø).
- Money values: digits and a dot only, no currency symbol, no thousands separator (e.g. "12814.65").
- Discount amounts are positive numbers (e.g. "243.01").
- Use null for anything not printed in the document. Do not guess.
- Output JSON only, no explanation, no markdown fences.
```

## 2. 텍스트 힌트 (`TEXT_HINT`, pdf_text 방식만)

기본 프롬프트 바로 뒤에 붙인다. `{text}` 자리에는 `pdf_text.txt` 내용 전체가 들어간다.

```text
The exact text of this document, extracted from the PDF text layer in reading order, is given below.
Use it to read characters and numbers precisely; use the image for layout (which value belongs to which label/column).
<<<PDF_TEXT
{text}
PDF_TEXT>>>
```

## 3. v1(`v1-knlee-6f1cba8`)에서 바뀐 곳

JSON 구조, 텍스트 힌트, 금액 규칙은 v1과 같다. **Field meaning**의 몇 줄과 **Rules** 첫 줄만 바꿨다.

| 구분 | v1 | v2 | 고치려던 문제 |
|---|---|---|---|
| `vendor` | `the supplier the order is placed with (purchase orders)` | Vendor/Supplier 블록은 `vendor`에만 넣는다. 발주서에서는 그 제목이 없으면 `bill_to`/`ship_to`가 null | InternVL3가 발주서 공급사를 `bill_to`에 넣음 |
| `deliver_to` | `"Deliver to" block` | 발행사와 같은 회사여도 채운다 | Qwen이 납품처를 비워 둠 |
| `payment_terms` / `payment_instructions` | 한 줄: `the sentence about how to pay` | 두 줄로 나눔. 결제 방법(계좌, IBAN, 송금, 수표)을 말하는 문장만 결제 안내 | 발주서 요청 문장이 결제 안내로 들어감 |
| `instructions` | `request sentences to the vendor (purchase orders)` | 무언가를 해 달라는 문장. 예시 2개, 제목 없이 결제 조건 아래 있어도 `instructions` | 같은 문제 |
| `notes` | `the "Notes" text` | "Notes" 제목 아래 글만 | `notes` 범위가 애매함 |
| 꼬리말 | 없음 | 감사 문장, 웹사이트, 이메일, 전화는 어느 칸에도 넣지 않는다 (새 규칙) | Qwen이 꼬리말을 `instructions`에 넣음 |
| Rules 첫 줄 | `Copy names, SKUs and texts exactly as printed.` | 악센트 문자도 그대로, ö를 ø로 바꾸지 않는다 | InternVL3가 악센트 문자를 바꿈 |

- **예시 문장:** "Please send an order confirmation."과 "Ship all items in one delivery."는 정답 문장과 뜻만 같은 문장이다. 데이터 전체에 없다는 것을 확인했다. 정답 문장("Please confirm this order…")을 예시로 넣으면 점수가 실제보다 높게 나올 수 있어서 바꿨다.

## 4. 효과 (eval_v3 발주서 170건, pdf_text, `gold_printed` 기준)

같은 문서, 같은 모델로 프롬프트만 바꿔 비교했다.

| 지표 | Qwen v1 | Qwen v2 | InternVL3 v1 | InternVL3 v2 |
|---|---|---|---|---|
| `instructions` 정확 | 12/167 | **166/167** | 35/167 | **155/167** |
| `instructions`가 결제 안내로 들어감 | 155 | 1 | 132 | 12 |
| 필드 정확도 | 87.8% | **94.6%** | 94.6% | **98.0%** |
| 조건·문구 그룹 | 67.0% | **99.8%** | 71.1% | **96.4%** |
| 당사자 그룹 | 73.7% | **86.6%** | 91.4% | **95.0%** |
| 모든 필드 맞힌 문서 | 2/170 | **72/170** | 27/170 | **115/170** |
| 문서당 시간 | 8.9초 | 9.0초 | 8.3초 | 8.4초 |

- **결론:** 발주서 `instructions` 개선은 두 모델 모두 **프롬프트 덕분**이다. 같은 문서로 확인했다.
- v1에서는 43개 발행사 전체에서 요청 문장이 결제 안내로 들어갔다. Cobalt에서만 생기던 문제가 아니었다.
- 프롬프트 효과는 Qwen에서 더 컸다(필드 정확도 +6.8%p, InternVL3 +3.4%p).
- 당사자 그룹 상승은 v2의 `vendor`/`bill_to`/`deliver_to` 규칙 효과로 보인다. 칸별로 따로 확인하지는 않았다.
- **알려진 부작용:** InternVL3는 송장 `notes`를 `instructions`에 넣는 경우가 많다(eval_v3 pdf_text 49/111). 송장 `instructions` 칸에 꼬리말을 넣는 경우도 있다(121/260). 이 부분은 파인튜닝으로 0건이 됐다.
