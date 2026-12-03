# 화면(UI v2.3) ↔ VLM 추출 스키마 v0.2 대조

> 작성: 한병준 · 2026.12.03 · 대상: `ux/prototype_v2/ui_v2.3.html`(data.js) ↔ `schemas/*.schema.json` v0.2, `schemas/examples/*.json`
> 검사 도구: [frontend/src/adapters/fromExtraction.js](../../../frontend/src/adapters/fromExtraction.js) (12.03 저장소 `frontend/`로 옮김, 칸 이름은 스키마 경로) (스키마 JSON → 화면 데이터), `npm run check:adapter` (frontend/)
> 결과 요약: **스키마 예시 2건(송장·발주서) 모두 화면 데이터로 바뀜, 값이 있는데 화면에 안 나오는 스키마 칸 0개.** 다만 프로토타입이 스키마에 없는 값을 쓰는 곳 5곳, 프로토타입에 자리가 없던 스키마 칸 12곳을 찾음 (React에서 반영).

## 1. 칸별 대응

| 화면 묶음 | 화면 칸 | 송장 스키마 | 발주서 스키마 | 형식 바꾸기 (프런트엔드) |
| --- | --- | --- | --- | --- |
| 문서 정보 | 송장·발주 번호 | `number` | `number` | 그대로 |
| | 발행일 | `issue_date` | `issue_date` | `2024-10-06` → `2024.10.06` |
| | 통화 | `currency` | `currency` | `GBP` → "영국 파운드" (코드표, 설계서 2.2 ③) |
| | 문서 종류 | `doc_type` + `invoice_kind` | `doc_type` | commercial → 상업 송장, proforma → 견적 송장, null → 송장 |
| 당사자 | 발행사·청구처·배송지 | `parties.issuer` · `bill_to` · `ship_to` | — | 이름 + "나라 · 도시" (나라는 한국어) |
| | 발주처·공급사·납품처 | — | `parties.issuer` · `vendor` · `deliver_to` | 같음 |
| 결제·선적 조건 | 결제 기한 | `due_date` | — | 날짜 형식. D-day는 검증 모듈 |
| | 결제 조건 | `payment_terms` | `payment_terms` | 원문 → LLM 1차·용어집 번역 |
| | 결제 방식 | `trade.payment_method` | `trade.payment_method` | 용어집 |
| | 받는 은행·IBAN·SWIFT | `bank.bank_name` · `iban` · `swift` | 같음 | 그대로 |
| | 최종 선적일 | — | `trade.latest_shipment_date` | 날짜 형식 |
| | 인도 조건 | `trade.incoterms.rule` + `place` | 같음 | "FOB Busan" |
| | 운송사 | — | `carrier` | 그대로 |
| | 경로(선적항 → 도착항) | `trade.port_of_loading` · `port_of_discharge` | 같음 | |
| 비고 | 비고 / 요청 사항 | `notes` | `instructions` | LLM 1차 번역(✦) |
| 품목 | 코드·품명·수량·단가·할인·금액 | `items[].sku` · `description` · `quantity`+`unit` · `unit_price` · `discount_rate` · `line_total` | 같음 | `"0.02"` → 2%, 금액은 쉼표 |
| 금액 | 소계(할인 전)·할인·운송비·세금·총액 | `totals.gross` · `discount_total` · `freight` · `tax_total`(`taxes[]`) · `total` | 같음 | 할인은 −로 표시 |
| 요약 | 총액 · 기한 · 보낸 곳 → 받는 곳 | `totals.total` · `due_date` · `issuer` → `bill_to` | `totals.total` · `latest_shipment_date`(없으면 `delivery_date`) · `issuer` → `vendor` | |

품목 `line_total`은 **할인 후 줄 금액**이고, 품목 합 = `totals.subtotal`(할인 후)임을 예시로 확인함 (송장 12,571.64 = 12,571.64). 프로토타입도 같은 방식.

## 2. 프로토타입이 쓰는데 스키마에 없는 값 (React에서 고침)

| # | 프로토타입 | 문제 | React에서 |
| --- | --- | --- | --- |
| 1 | 날짜 칸 아래 원문 "21 Sep 2024" | 스키마는 `YYYY-MM-DD`로 바꾼 값만 있음. 인쇄된 원문 표기 없음 | 날짜 칸은 원문 줄 없이 표시 |
| 2 | 받는 은행 "NatWest · 영국 런던" | `bank`에 은행 도시·나라 없음 | 은행 이름만 |
| 3 | 송장 결제 방식 "Bank Transfer" | 송장은 `trade`가 대개 null. "어떻게 보내라"는 문장은 `payment_instructions`에 있음 | 결제 방식은 있을 때만, **지급 안내 문장 칸 추가** |
| 4 | 할인 줄 "(자전거·페달 2%)" | 스키마에 할인 대상 설명 없음 | 품목의 `discount_rate`로 프런트엔드가 계산해 붙임 |
| 5 | 통화·나라 한국어 이름 | 스키마는 코드·영문 그대로 | 지금은 프런트엔드 표(`CURRENCY_KO`·`COUNTRY_KO`), 코드표가 나오면 교체 |

## 3. 스키마에 있는데 프로토타입에 자리가 없던 칸 (React에 추가)

| # | 스키마 칸 | 화면에 넣은 곳 | 비고 |
| --- | --- | --- | --- |
| 1 | 발주서 `delivery_date` (**필수**) | 선적·결제 조건 "납기일" | 요약 기한은 최종 선적일, 없으면 납기일 |
| 2 | 발주서 `requested_by` | 요청 사항 묶음 "요청자" | |
| 3 | 발주서 `notes` | 요청 사항 묶음 "비고" (`instructions`와 따로) | |
| 4 | 발주서 `bank` | 선적·결제 조건 아래 계좌 | 예시 발주서에 계좌가 인쇄되어 있음 |
| 5 | 발주서 세금 (`totals.taxes`) | 금액 "세금" | 프로토타입 발주서 금액에 세금 줄 없었음 |
| 6 | `bank.account_number` · `routing_number` · `account_name` | 계좌 칸 (있을 때만) | 미국 송장은 IBAN 대신 계좌·라우팅 번호 |
| 7 | 송장 `payment_instructions` | 결제·인도 조건 "지급 안내" | LLM 1차 번역 대상 |
| 8 | `totals.subtotal` (할인 후) | 할인이 있으면 "소계 (할인 후)" 줄 | |
| 9 | `totals.taxes[]` 여러 줄 | 세금 줄마다 따로 (세율 표시) | |
| 10 | `other_fields` (고객 번호·영업 담당 등) | "그 밖의 항목" 묶음 (있을 때만) | 키 이름은 한국어 표로 |
| 11 | `parties.*.tax_id` | 당사자 칸 데이터에 포함 | 표시 위치는 React에서 정함 (작은 글씨) |
| 12 | `items[].details` · `tax_rate` · `hs_code` · `country_of_origin`, `trade.partial_shipment` · `transshipment`, `other_text` | 화면 데이터에 포함 | 값이 있을 때만 표시 |

## 4. 스키마로는 채울 수 없는 화면 부분 (백엔드 결과 JSON, 상의 필요)

VLM 추출 스키마는 **영문 값**만 담는다. 아래는 이후 단계(검증·RAG·LLM)의 결과로, 12.03 백엔드 `GET /result/{id}` 형식([backend/API.md](../../../backend/API.md))으로 정해 연결함 (`frontend/src/adapters/fromResult.js`).

| 화면 부분 | 만드는 단계 | 결과 JSON | 지금 |
| --- | --- | --- | --- |
| 확인 필요(검산 오류·누락), 칸 강조 | [3] 데이터 검증 (종호 후처리기 R-09~R-14) | `issues[]` (`fields`, `values`) | 연결됨 |
| D-day, 추정 기한(Net 30으로 계산) | [3] 데이터 검증 | `key_date` | 연결됨 |
| 한국어 값·✦ 표시·번역 확인 필요 | [4] RAG + [5] LLM 1차 | `fields[].ko` · `source` · `review_reason` | 연결됨 (목업 모드는 LLM 대신 목업 번역) |
| 용어 카드(점선 밑줄) | [4] 키워드 RAG | `terms[]`, `explanation.term_spans` | 연결됨 |
| 쉬운 해설 · 부서별 할 일 | [6] LLM 2차 | `explanation.text`, `checklist[]` | 연결됨 (목업 / LLM 없으면 정해진 틀 문장·규칙 todo) |
| 처리 단계 이름 | `GET /status/{id}` | `stage` | `frontend/src/api/client.js`의 `STAGES` |
| 원문 이미지 | [1] 입력 처리 | `GET /page/{id}` (PNG) | 연결됨 |
| 원문 위치(bbox) | VLM | 스키마에 없음 | 원문 위 칸 표시는 하지 않음, 처리 중 형광펜은 근사 |
