# 할 일 뽑기 + 용어집 비교 (12-09, 한병준)

## 프롬프트에 박힌 번역어 ↔ 용어집

| 영어 | 프롬프트 | 용어집 (발주서·송장) | 같음 |
|---|---|---|---|
| invoice | 송장 | (없음) | ✕ |
| proforma invoice | 견적송장 | 견적송장 | ○ |
| packing list | 포장명세서 | 포장명세서 | ○ |
| B/L | 선하증권(B/L) | 선하증권(B/L) | ○ |
| gross weight | 총중량 | 총중량 | ○ |
| net weight | 순중량 | 순중량 | ○ |
| acceptance | 수락 | (없음) | ✕ |
| acknowledge | 받았다고 알리기 | (없음) | ✕ |
| specification | 사양 | (없음) | ✕ |
| credit note | 대변표(크레딧 노트) | 대변표(금액 차감 통지서) | ✕ |
| debit note | 차변표(데빗 노트) | 차변표(추가 청구 통지서) | ✕ |
| restocking fee | 반품 수수료 | 반품 수수료 | ○ |

## 문장에서 찾은 용어 (73문서)

- 고정(lock) 113건 · 주제 이름(잠그지 않음) 34건
- 분류별: trade_document 42, note_phrase(주제) 32, payment_method 27, payment_term 14, note_phrase 14, transport 13, incoterms 2, bank 1, payment_term(주제) 1, payment_method(주제) 1
- 한국어에 원문에 없는 숫자가 들어간 용어: 2건 within fourteen days→14일 이내, within thirty days→30일 이내

많이 나온 용어 (영어 → 한국어: 건수)

- bank transfer → 계좌이체: 9
- within 30 days → 30일 이내: 5
- packing list → 포장명세서: 5
- as your acceptance → 주문 수락의 표시: 5
- po number on all invoices → 발주 번호 기재 요청: 5
- credit card → 신용카드: 5
- order confirmation → 주문 확인서: 5
- proforma invoice → 견적송장: 5
- working days → 영업일: 5
- business days → 영업일: 4
- tracking number → 출고·배송 조회: 4
- restocking fee → 반품 수수료: 4
- shipping documents → 선적서류: 4
- net 30 → 30일 이내 지급 (Net 30): 4
- certificate of analysis → 분석증명서(CoA): 4
- prior written approval → 사전 서면 승인: 4
- partial shipment → 분할선적: 3
- before shipment → 선적 전: 3
- acceptance of this order → 본 주문의 수락 여부: 3
- ach → ACH 이체(미국 자동결제망): 3
- shipping schedule → 선적 일정: 3
- returns accepted → 반품 조건: 2
- t/t → 전신환 송금(T/T): 2
- b/l → 선하증권(B/L): 2
- transshipment → 환적: 2

## 결과 (A 지금 · B 고정 용어 · C 모든 용어 · D 안전한 용어만)

| 항목 | A | B | C | D |
|---|---|---|---|---|
| 문서 | 73 | 73 | 73 | 73 |
| JSON 실패 | 0 | 0 | 0 | 0 |
| 모델이 쓴 할 일 | 98 | 103 | 99 | 99 |
| 남은 할 일 | 97 | 102 | 98 | 98 |
| 고정 용어가 있는 문장의 할 일×용어 | 104 | 109 | 105 | 105 |
|   그중 용어집 한국어를 씀 | 37 | 82 | 79 | 69 |
|   그중 영어를 그대로 둠 | 9 | 6 | 7 | 8 |
| 주제 이름이 할 일에 들어감 | 3 | 3 | 6 | 3 |
| 프롬프트 토큰(평균) | 1191 | 1336 | 1382 | 1300 |
| 처리 시간(초) | 20.6 | 23.2 | 23.1 | 22.2 |

## A와 B·D가 다른 문서 57건 (전부)

### ADV01 (invoice)

문장: Returns accepted within 30 days with original packaging.

용어(B): within 30 days → 30일 이내

용어(D): 없음

- A: 30일 이내 원래 포장 상태로 반품 접수하기
- B: 30일 이내 원래 포장 상태로 반품하기
- C: 30일 이내 미개봉 원래 포장 상태로 반품하기
- D: 30일 이내 원래 포장 상태로 반품 접수하기

### ADV02 (invoice)

문장: A credit note will be issued for the damaged units.

용어(B): credit note → 대변표(금액 차감 통지서)

용어(D): credit note → 대변표(금액 차감 통지서)

- A: 손상된 물품에 대한 대변표(크레딧 노트) 받기
- B: 손상된 물품에 대한 대변표 받기
- C: 손상된 물품에 대한 대변표 받기
- D: 손상된 물품에 대한 대변표 받기

### ADV03 (invoice)

문장: Please give us advance notice of any change of consignee.

용어(B): consignee → 수하인

용어(D): consignee → 수하인

- A: 수취인 변경 시 판매자에게 미리 알리기
- B: 수하인 변경 시 판매자에게 미리 알리기
- C: 수하인 변경 시 판매자에게 미리 알리기
- D: 수하인 변경 시 판매자에게 미리 알리기

### ADV04 (invoice)

문장: Bank charges outside Korea are for the buyer's account.

용어(B): Bank charges → 은행 수수료

용어(D): Bank charges → 은행 수수료

- A: 한국 외 은행 수수료는 구매자가 부담함 유의하기
- B: 한국 외 은행 수수료는 구매자가 부담하기
- C: 한국 외 은행 수수료는 구매자가 부담하기
- D: 한국 외 은행 수수료는 구매자가 부담하기

### ADV05 (invoice)

문장: Payment by T/T within 30 days of B/L date.

용어(B): T/T → 전신환 송금(T/T), within 30 days of B/L date → 선하증권(B/L) 발행 후 30일 이내

용어(D): T/T → 전신환 송금(T/T)

- A: 선하증권 날짜로부터 30일 이내 T/T로 결제하기
- B: 선하증권 발행 후 30일 이내 전신환 송금하기
- C: 선하증권 발행 후 30일 이내에 전신환 송금(T/T)으로 결제하기
- D: 선하증권 날짜로부터 30일 내 전신환 송금하기

### ADV07 (invoice)

문장: Freight prepaid. / Insurance to be covered by the buyer.

용어(B): Freight prepaid → 운임 선불

용어(D): 없음

- A: 보험료 부담하기
- B: 운임 선불 확인하기 · 보험료는 구매자가 부담하기 유의하기
- C: 운임 선불 확인하기 · 보험료는 구매자가 부담하기 유의하기
- D: 보험료 부담하기

### ADV08 (purchase_order)

문장: Please send the B/L, packing list and certificate of origin by courier.

용어(B): B/L → 선하증권(B/L), packing list → 포장명세서, certificate of origin → 원산지증명서(C/O)

용어(D): B/L → 선하증권(B/L), packing list → 포장명세서, certificate of origin → 원산지증명서(C/O)

- A: 선하증권, 포장명세서, 원산지 증명서를 택배 보내기
- B: 선하증권, 포장명세서, 원산지증명서 택배 보내기
- C: 선하증권, 포장명세서, 원산지증명서 택배 보내기
- D: 선하증권, 포장명세서, 원산지증명서 택배 보내기

### ADV09 (purchase_order)

문장: Partial shipment and transshipment are not allowed.

용어(B): Partial shipment → 분할선적, transshipment → 환적

용어(D): Partial shipment → 분할선적, transshipment → 환적

- A: 부분 배송 및 재배송 금지 유의하기
- B: 분할선적 및 환적 하지 않기
- C: 분할선적 및 환적 하지 않기
- D: 분할선적 및 환적 하지 않기

### ADV10 (purchase_order)

문장: Kindly confirm receipt of this PO and quote the PO number on the commercial invoice.

용어(B): commercial invoice → 상업송장

용어(D): commercial invoice → 상업송장

- A: 발주서 수령 확인 후 송장에 발주 번호 적기
- B: 발주서 수령 확인 후 상업송장에 발주 번호 기재하기
- C: 발주서에 발주 번호 기재해 상업송장에 넣기
- D: 발주서 수령 확인 후 상업송장에 발주 번호 기재하기

### ADV11 (purchase_order)

문장: Shipment must be made under FOB Busan, Incoterms 2020.

용어(B): FOB → 본선인도(FOB), Incoterms → 인코텀즈(무역거래조건)

용어(D): FOB → 본선인도(FOB), Incoterms → 인코텀즈(무역거래조건)

- A: 부산 FOB 조건으로 선적 진행하기
- B: 본선인도(FOB) 조건으로 부산항에서 선적하기
- C: 본선인도(FOB) 조건으로 부산항에서 선적하기
- D: 본선인도(FOB) 조건으로 부산항에서 선적하기

### ADV12 (purchase_order)

문장: Pre-production samples must be approved before mass production.

용어(B): 없음

용어(D): 없음

- A: 대량 생산 전에 사전 생산 샘플 승인받기
- B: 대량 생산 전에 사전 생산 샘플 승인 받기
- C: 대량 생산 전에 사전 생산 샘플 승인 받기
- D: 대량 생산 전에 사전 생산 샘플 승인 받기

### ADV13 (purchase_order)

문장: Goods will be inspected by SGS before loading; the inspection certificate must accompany the documents.

용어(B): inspection certificate → 검사증명서

용어(D): inspection certificate → 검사증명서

- A: 선적 전 SGS에서 검사 받고 검사서 첨부하기
- B: 선적 전 SGS에서 검사 받고 검사증명서 첨부하기
- C: 선적 전 SGS에서 검사 받고 검사증명서 첨부하기
- D: 선적 전 SGS에서 검사 받고 검사증명서 첨부하기

### run:02f36b3d (invoice)

문장: Goods dispatched within 2 business days. / Tracking number will be sent by email. / A 15% restocking fee applies to returns. / Bank Transfer

용어(B): business days → 영업일, restocking fee → 반품 수수료, Bank Transfer → 계좌이체

용어(D): 없음

- A: 배송 조회 번호 이메일 받기 · 반품 시 15% 반품 수수료 적용 유의하기
- B: 2 영업일 내에 배송하기 · 배송 조회 번호를 이메일로 받기 · 반품 시 15% 반품 수수료 적용 유의하기 · 계좌이체 방식으로 결제하기
- C: 이메일로 오는 출고·배송 조회 번호 확인하기 · 반품 시 15% 반품 수수료 적용 유의하기
- D: 배송 조회 번호 이메일 확인하기 · 반품 시 15% 반품 수수료 적용 유의하기

### run:004938ab (invoice)

문장: Pay invoices via bank transfer within 10 days of receipt.

용어(B): bank transfer → 계좌이체, within 10 days → 10일 이내

용어(D): bank transfer → 계좌이체

- A: 송장을 받은 후 10일 이내에 은행 송금으로 결제하기
- B: 송장을 10일 이내에 계좌이체하기
- C: 송장을 10일 이내에 계좌이체하기
- D: 송장을 받은 후 10일 이내에 계좌이체하기

### run:04673786 (purchase_order)

문장: Kindly sign and return a copy of this order as your acceptance. / Goods subject to inspection on arrival.

용어(B): as your acceptance → 주문 수락의 표시

용어(D): as your acceptance → 주문 수락의 표시

- A: 발주서에 서명해 돌려보내기 · 도착 시 검사 대상임을 유의하기
- B: 주문 수락 표시로 서명해 돌려보내기 · 도착 시 검사 대상임을 유의하기
- C: 발주서에 서명해 돌려보내기 · 도착 후 검수 진행하기
- D: 주문 수락 표시로 서명해 돌려보내기 · 도착 시 검사 대상임을 유의하기

### run:10db6299 (purchase_order)

문장: Please quote our PO number on all invoices, packing lists and shipping documents.

용어(B): shipping documents → 선적서류

용어(D): shipping documents → 선적서류

- A: 모든 송장, 포장명세서, 배송 문서에 발주처의 PO 번호 적기
- B: 모든 송장, 포장명세서, 선적서류에 발주처의 PO 번호 적기
- C: 모든 송장, 포장명세서, 선적서류에 발주처의 PO 번호 기재하기
- D: 모든 송장, 포장명세서, 선적서류에 발주처의 PO 번호 적기

### run:111bda5b (invoice)

문장: Settle invoices via bank transfer or corporate credit card within 30 days of receipt.

용어(B): bank transfer → 계좌이체, corporate credit card → 법인 신용카드, within 30 days → 30일 이내

용어(D): bank transfer → 계좌이체, corporate credit card → 법인 신용카드

- A: 송장을 받은 후 30일 이내에 은행 송금 또는 법인 신용카드로 결제하기
- B: 송장을 30일 이내에 계좌이체나 법인 신용카드로 결제하기
- C: 송장을 30일 이내에 계좌이체나 법인 신용카드로 결제하기
- D: 송장을 30일 이내에 계좌이체나 법인 신용카드로 결제하기

### run:1ccdacf2 (purchase_order)

문장: Please confirm acceptance of this order by return e-mail.

용어(B): acceptance of this order → 본 주문의 수락 여부

용어(D): acceptance of this order → 본 주문의 수락 여부

- A: 발주서 수락 확인 이메일 회신 보내기
- B: 주문 수락 여부를 회신 이메일로 보내기
- C: 주문 수락을 확인받기 위해 이메일로 회신 보내기
- D: 본 주문의 수락 여부를 회신 이메일로 확인하기

### run:33ff9f50 (invoice)

문장: Seller retains title until the consignment ledger is reconciled.

용어(B): 없음

용어(D): 없음

- A: 송장 수령 후 재고 장부와 일치하는지 확인하기
- B: 송장 수령 후 재고 장부와 일치하는지 확인하기
- C: 송장 수령 후 재고 장부와 일치하는지 확인하기
- D: 송장 수령 후 재고 장부와 일치 확인받기

### run:409ab002 (purchase_order)

문장: Packing list must be attached to each pallet.

용어(B): Packing list → 포장명세서

용어(D): Packing list → 포장명세서

- A: 각 팔레트마다 포장명세서 부착하기
- B: 각 팔레트에 포장명세서 붙이기
- C: 각 팔레트에 포장명세서 붙이기
- D: 각 팔레트에 포장명세서 붙이기

### run:4165ac12 (invoice)

문장: Returns accepted within fourteen days of purchase. / Invoices can be paid via wire transfer or check within thirty days.

용어(B): within fourteen days → 14일 이내, wire transfer → 전신 송금, within thirty days → 30일 이내

용어(D): wire transfer → 전신 송금

- A: 구매 후 14일 이내 반품 접수하기 · 송장은 30일 이내 은행 송금 또는 수표로 결제하기
- B: 구매 후 14일 이내 반품 가능 유의하기 · 송장은 30일 이내 전신 송금 또는 수표로 결제하기
- C: 구매 후 14일 이내 반품 조건 유의하기 · 송장은 30일 이내 전신 송금 또는 수표로 결제하기
- D: 구매 후 14일 이내 반품 가능 유의하기 · 송장은 30일 이내 전신 송금 또는 수표로 결제하기

### run:5423199a (purchase_order)

문장: Please pack each bicycle individually and mark the P/N number on every carton. / Have photos before shipment.

용어(B): before shipment → 선적 전

용어(D): 없음

- A: 각 자전거를 개별적으로 포장하고 상자마다 P/N 번호 표시하기 · 선적 전에 사진 촬영하기
- B: 각 자전거를 개별적으로 포장하고 상자마다 P/N 번호 표시하기 · 선적 전에 사진 촬영하기
- C: 각 자전거를 개별적으로 포장하고 상자마다 P/N 번호 표시하기 · 선적 전에 사진 촬영하기
- D: 각 자전거를 개별적으로 포장하고 상자에 P/N 번호 표시하기 · 선적 전에 사진 촬영하기

### run:652777f5 (invoice)

문장: Pay invoices via BACS, CHAPS, or corporate card; terms are net 30 from invoice date.

용어(B): BACS → BACS(영국 계좌이체), CHAPS → CHAPS(영국 당일 송금), corporate card → 법인 신용카드, net 30 → 30일 이내 지급 (Net 30)

용어(D): BACS → BACS(영국 계좌이체), CHAPS → CHAPS(영국 당일 송금), corporate card → 법인 신용카드

- A: 송장은 BACS, CHAPS, 또는 법인카드로 결제하기
- B: 송장은 BACS, CHAPS, 법인 신용카드로 30일 이내 지급하기
- C: 송장은 BACS, CHAPS, 법인 신용카드로 30일 이내 지급하기
- D: 송장은 BACS, CHAPS, 법인 신용카드로 결제하기

### run:6b1fecb3 (invoice)

문장: Overdue balances charged 15% per month past due. / Net 30 terms unless otherwise agreed; pay by ACH, check, or credit card at your convenience.

용어(B): Net 30 → 30일 이내 지급 (Net 30), ACH → ACH 이체(미국 자동결제망), credit card → 신용카드

용어(D): ACH → ACH 이체(미국 자동결제망), credit card → 신용카드

- A: 연체 시 월 15% 이자 부과되니 기한 내 결제하기 · 신용 조건 30일 내 결제, ACH, 수표, 신용카드 중 편리한 방법으로 결제하기
- B: 연체 시 월 15% 이자 부과되니 기한 내 결제하기 · 30일 이내 결제 조건으로 ACH, 체크, 신용카드 중 편한 방법으로 결제하기
- C: 연체 시 월 15% 이자 적용 유의하기 · 30일 이내 결제 조건으로 ACH, 체크, 신용카드 중 편한 방법으로 결제하기
- D: 연체된 금액은 월 15% 이자가 붙으니 기한 내 결제하기 · 신용카드, 체크, ACH 이체로 30일 내 결제하기

### run:6bcaa4fb (invoice)

문장: All products backed by a 12‑month warranty. / Pay invoices via bank transfer within 10 days of receipt.

용어(B): bank transfer → 계좌이체, within 10 days → 10일 이내

용어(D): bank transfer → 계좌이체

- A: 송장을 받은 후 10일 이내에 은행 송금으로 결제하기
- B: 송장을 10일 이내에 계좌이체하기
- C: 송장을 10일 이내에 계좌이체하여 결제하기
- D: 송장을 받은 후 10일 이내에 계좌이체로 결제하기

### run:6e0adc5f (invoice)

문장: Net 30 terms unless otherwise agreed; pay by ACH, check, or credit card at your convenience.

용어(B): Net 30 → 30일 이내 지급 (Net 30), ACH → ACH 이체(미국 자동결제망), credit card → 신용카드

용어(D): ACH → ACH 이체(미국 자동결제망), credit card → 신용카드

- A: 30일 내 결제 조건 유의하기, ACH, 수표, 신용카드로 결제하기
- B: ACH 이체, 수표, 신용카드 중 편한 방법으로 결제하기
- C: 30일 이내 결제 조건 유의하기, ACH, 체크, 신용카드 중 편한 방법으로 결제하기
- D: 신용 카드, 체크, ACH 이체로 30일 내 결제하기

### run:70e08268 (invoice)

문장: Pay invoices by bank transfer within 30 days.

용어(B): bank transfer → 계좌이체, within 30 days → 30일 이내

용어(D): bank transfer → 계좌이체

- A: 송장을 30일 내 은행 송금으로 결제하기
- B: 송장을 30일 이내에 계좌이체하기
- C: 송장을 30일 이내에 계좌이체하기
- D: 송장을 30일 내 계좌이체하기

### run:bdf021aa (invoice)

문장: Goods dispatched within 2 business days. / Tracking number will be sent by email. / A 15% restocking fee applies to returns. / Bank Transfer NatWest, London GB29 NWBK 6016 1331 9268 19 NWBKGB2L

용어(B): business days → 영업일, restocking fee → 반품 수수료, Bank Transfer → 계좌이체

용어(D): Bank Transfer → 계좌이체

- A: 배송 조회 번호 이메일 확인하기 · 반품 시 15% 반품 수수료 적용 유의하기
- B: 2 영업일 내에 배송받기 · 배송 조회 번호 이메일 확인하기 · 반품 시 15% 반품 수수료 적용 유의하기 · NatWest 은행 계좌로 계좌이체 정보 확인하기
- C: 이메일로 오는 배송 조회 번호 확인하기 · 반품 시 15% 반품 수수료 적용 유의하기
- D: 이메일로 오는 배송 조회 번호 확인하기 · 반품 시 15% 반품 수수료 적용 유의하기 · NatWest 은행 계좌로 계좌이체하기

### run:d9b22b6a (purchase_order)

문장: Please send the order confirmation and proforma invoice within 3 working days. / Certificate of analysis to accompany each shipment.

용어(B): order confirmation → 주문 확인서, proforma invoice → 견적송장, working days → 영업일, Certificate of analysis → 분석증명서(CoA)

용어(D): order confirmation → 주문 확인서, proforma invoice → 견적송장, Certificate of analysis → 분석증명서(CoA)

- A: 주문 확인서와 견적송장을 3일 내 보내기 · 각 선적과 함께 분석서 첨부하기
- B: 주문 확인서와 견적송장을 3영업일 내에 보내기 · 각 선적과 함께 분석증명서(CoA) 첨부하기
- C: 주문 확인서와 견적송장을 3영업일 내에 보내기 · 각 선적과 함께 분석증명서(CoA) 첨부하기
- D: 주문 확인서와 견적송장을 3일 내 보내기 · 각 선적에 분석증명서(CoA) 첨부하기

### run:f35b31c7 (invoice)

문장: Store products chilled as indicated on packaging. / Pay invoices by bank transfer within 30 days.

용어(B): bank transfer → 계좌이체, within 30 days → 30일 이내

용어(D): bank transfer → 계좌이체

- A: 송장을 30일 내 은행 송금으로 결제하기
- B: 송장을 30일 이내 계좌이체하기
- C: 송장을 30일 이내 계좌이체하기
- D: 송장을 30일 내 계좌이체로 결제하기

### run:f6d4d53f (invoice)

문장: Returns must be reported within seven days and kept at 10% or less of order value. / Pay invoices net thirty days via check, ACH transfer, or credit card through your account manager or our online billing system.

용어(B): ACH transfer → ACH 이체(미국 자동결제망), credit card → 신용카드, online billing system → 온라인 결제 시스템

용어(D): ACH transfer → ACH 이체(미국 자동결제망), credit card → 신용카드, online billing system → 온라인 결제 시스템

- A: 반품 신고는 7일 이내 하고, 주문 가치의 10% 이하로 유지하기 · 송장은 30일 내 결제(수표, ACH, 신용카드)로 처리하기
- B: 반품 신고는 7일 이내 하고, 주문 가치의 10% 이하로 유지하기 · 송장은 30일 내 결제(수표, ACH 이체, 신용카드)로 처리하기
- C: 반품 신고는 7일 이내 하고, 주문 가치의 10% 이하로 유지하기 · 송장은 30일 내 결제(수표, ACH 이체, 신용카드)로 처리하기
- D: 반품 신고는 7일 이내 하고, 주문 가치의 10% 이하로 하기 · 송장은 30일 내 결제(수표, ACH 이체, 신용카드)로 처리하기

### run:fcc68e08 (invoice)

문장: Thank you for your order – freshness guaranteed. / Net 30 terms unless otherwise agreed; pay by ACH, check, or credit card at your convenience.

용어(B): Net 30 → 30일 이내 지급 (Net 30), ACH → ACH 이체(미국 자동결제망), credit card → 신용카드

용어(D): ACH → ACH 이체(미국 자동결제망), credit card → 신용카드

- A: Net 30 조건에 따라 결제하기 (ACH, 체크, 신용카드 중 선택)
- B: 30일 이내 결제 조건 유의하기
- C: 30일 이내 결제 조건 유의하기
- D: Net 30 조건에 따라 ACH, 체크, 신용카드로 결제하기

### run:0039923d (purchase_order)

문장: Please confirm this order and quote our PO number on all invoices and delivery notes.

용어(B): delivery notes → 납품서

용어(D): 없음

- A: 주문을 확인하고 모든 송장·배송서에 발주처의 PO 번호 적기
- B: 주문을 확인하고 모든 송장·납품서에 발주처의 PO 번호 적기
- C: 주문을 확인하고 모든 송장 및 납품서에 발주처의 PO 번호 기재하기
- D: 주문을 확인하고 모든 송장 및 납품서에 발주처의 PO 번호 적기

### run:0a239d65 (purchase_order)

문장: Please advise shipping schedule within 7 days.

용어(B): shipping schedule → 선적 일정

용어(D): shipping schedule → 선적 일정

- A: 배송 일정 7일 내에 알리기
- B: 7일 내에 선적 일정 알려주기
- C: 7일 내에 선적 일정 알려주기
- D: 7일 내에 선적 일정 알려주기

### run:0b0f364d (purchase_order)

문장: Please advise shipping schedule within 7 days. / Certificate of analysis to accompany each shipment.

용어(B): shipping schedule → 선적 일정, Certificate of analysis → 분석증명서(CoA)

용어(D): shipping schedule → 선적 일정, Certificate of analysis → 분석증명서(CoA)

- A: 7일 내에 배송 일정 알려주기 · 각 선적마다 분석서 첨부하기
- B: 7일 내에 선적 일정 알려주기 · 각 shipment에 분석증명서(CoA) 첨부하기
- C: 7일 내에 선적 일정 알려주기 · 각 선적에 분석증명서(CoA) 첨부하기
- D: 7일 내에 선적 일정 알려주기 · 각 shipment에 분석증명서(CoA) 첨부하기

### run:1a1c986f (invoice)

문장: Please settle invoices via bank transfer using the details provided on your statement or through our secure online portal.

용어(B): bank transfer → 계좌이체, secure online portal → 온라인 결제 시스템

용어(D): bank transfer → 계좌이체, secure online portal → 온라인 결제 시스템

- A: 송장을 은행 송금이나 판매자 온라인 포털로 결제하기
- B: 제공된 계좌이체 정보나 판매자 온라인 결제 시스템으로 송장 결제하기
- C: 송장을 계좌이체나 온라인 결제 시스템으로 결제하기
- D: 제공된 계좌이체 정보나 판매자 온라인 결제 시스템으로 송장 결제하기

### run:2bd6407c (purchase_order)

문장: Please confirm acceptance of this order by return e-mail. / Supplier name and PO number must appear on all invoices.

용어(B): acceptance of this order → 본 주문의 수락 여부

용어(D): acceptance of this order → 본 주문의 수락 여부

- A: 발주서 수락 확인 이메일 회신 보내기 · 모든 송장에 공급업체 이름과 PO 번호 기재하기
- B: 주문 수락을 확인받기 위해 이메일로 회신 보내기 · 모든 송장에 공급업체 이름과 PO 번호 기재하기
- C: 주문 수락을 확인받기 위해 이메일로 회신 보내기 · 모든 송장에 공급업체 이름과 발주 번호 기재하기
- D: 주문 수락을 이메일로 회신하기 · 모든 송장에 공급업체 이름과 PO 번호 기재하기

### run:349d7de7 (purchase_order)

문장: Please quote our PO number on all invoices, packing lists and shipping documents. / Certificate of analysis to accompany each shipment.

용어(B): shipping documents → 선적서류, Certificate of analysis → 분석증명서(CoA)

용어(D): shipping documents → 선적서류, Certificate of analysis → 분석증명서(CoA)

- A: 모든 송장, 포장명세서, 배송 문서에 발주처의 PO 번호 적기 · 각 선적과 함께 분석 증명서 첨부하기
- B: 모든 송장·포장명세서·선적서류에 발주처의 PO 번호 적기 · 각 선적과 함께 분석증명서(CoA) 첨부하기
- C: 모든 송장, 포장명세서, 선적서류에 발주처 PO 번호 기재하기 · 각 선적서류에 분석증명서(CoA) 첨부하기
- D: 모든 송장·포장명세서·선적서류에 발주처의 PO 번호 적기 · 각 선적과 함께 분석증명서(CoA) 첨부하기

### run:3bd3c166 (purchase_order)

문장: Kindly sign and return a copy of this order as your acceptance.

용어(B): as your acceptance → 주문 수락의 표시

용어(D): as your acceptance → 주문 수락의 표시

- A: 발주서에 서명해 돌려보내기
- B: 주문 수락 표시로 서명해 발주처에 돌려보내기
- C: 주문 수락 표시로 서명해 돌려보내기
- D: 주문 수락 표시로 서명해 돌려보내기

### run:07237954 (purchase_order)

문장: Please confirm acceptance of this order by return e-mail. / Packing list must be attached to each pallet.

용어(B): acceptance of this order → 본 주문의 수락 여부, Packing list → 포장명세서

용어(D): acceptance of this order → 본 주문의 수락 여부, Packing list → 포장명세서

- A: 발주서 수락 확인 이메일 회신 보내기 · 각 팔레트에 포장명세서 부착하기
- B: 주문 수락을 이메일로 회신하기 · 각 팔레트에 포장명세서 붙이기
- C: 주문 수락을 이메일로 회신하기 · 각 팔레트에 포장명세서 붙이기
- D: 주문 수락 여부를 회신 이메일로 보내기 · 각 팔레트에 포장명세서 붙이기

### run:1179c4f4 (purchase_order)

문장: Certificate of analysis to accompany each shipment.

용어(B): Certificate of analysis → 분석증명서(CoA)

용어(D): Certificate of analysis → 분석증명서(CoA)

- A: 각 선적마다 분석서 첨부하기
- B: 각 선적마다 분석증명서(CoA) 첨부하기
- C: 각 선적마다 분석증명서(CoA) 첨부하기
- D: 각 선적마다 분석증명서(CoA) 첨부하기

### run:17fdb37b (purchase_order)

문장: Please send the order confirmation and proforma invoice within 3 working days.

용어(B): order confirmation → 주문 확인서, proforma invoice → 견적송장, working days → 영업일

용어(D): order confirmation → 주문 확인서, proforma invoice → 견적송장

- A: 주문 확인서와 견적송장을 3일 내 보내기
- B: 주문 확인서와 견적송장을 3영업일 내에 보내기
- C: 주문 확인서와 견적송장을 3영업일 내에 보내기
- D: 주문 확인서와 견적송장을 3일 내로 보내기

### run:1a91d9de (purchase_order)

문장: Delivery after the agreed date may be refused.

용어(B): 없음

용어(D): 없음

- A: 약정 날짜 이후 배송되면 거절될 수 있음 유의하기
- B: 약정 날짜 이후 배송되면 거절하기
- C: 약정 날짜를 넘긴 배송은 거절될 수 있으니 유의하기
- D: 약정일을 넘긴 배송은 거절될 수 있으니 유의하기

### run:1c5cd870 (invoice)

문장: Settle invoices via bank transfer or credit card, quoting the invoice number within 30 days.

용어(B): bank transfer → 계좌이체, credit card → 신용카드, within 30 days → 30일 이내

용어(D): bank transfer → 계좌이체, credit card → 신용카드

- A: 송장 번호 언급하여 30일 내 은행 송금 또는 카드 결제하기
- B: 송장 번호 언급해 30일 이내 계좌이체 또는 신용카드 결제하기
- C: 송장 번호를 기재해 30일 이내에 계좌이체 또는 신용카드로 결제하기
- D: 송장 번호quote하여 30일 내 계좌이체 또는 신용카드 결제하기

### run:20732949 (purchase_order)

문장: Please advise shipping schedule within 7 days. / Supplier name and PO number must appear on all invoices.

용어(B): shipping schedule → 선적 일정

용어(D): shipping schedule → 선적 일정

- A: 7일 내에 배송 일정 알려주기 · 모든 송장에 공급업체 이름과 발주 번호 기재하기
- B: 7일 내에 선적 일정 알려주기 · 모든 송장에 공급업체 이름과 발주 번호 기재하기
- C: 7일 내에 선적 일정 알려주기 · 모든 송장에 공급업체 이름과 발주 번호 기재하기
- D: 7일 내에 선적 일정 알려주기 · 모든 송장에 공급업체 이름과 발주 번호 기재하기

### run:43e5b663 (invoice)

문장: Partial shipment not allowed. / Transshipment allowed. / Please quote invoice number on all remittances.

용어(B): Partial shipment → 분할선적, Transshipment → 환적

용어(D): 없음

- A: 부분 선적 요청하지 않기 · 재선적 허용 여부 확인하기 · 송장 번호 기재하여 송금하기
- B: 분할선적 요청하지 않기 · 환적 허용 여부 확인하기 · 모든 송금에 송장 번호 기재하기
- C: 분할선적 요청하지 않기 · 환적 허용 여부 확인하기 · 모든 송금에 송장 번호 기재하기
- D: 부분 배송 요청하지 않기 · 재배송 허용 여부 확인하기 · 송장 번호 기재하여 송금하기

### run:9c63c059 (purchase_order)

문장: Kindly sign and return a copy of this order as your acceptance. / Any change in specification requires prior written approval.

용어(B): as your acceptance → 주문 수락의 표시, prior written approval → 사전 서면 승인

용어(D): as your acceptance → 주문 수락의 표시, prior written approval → 사전 서면 승인

- A: 발주서에 서명해 돌려보내기 · 사양 변경 시 사전 서면 승인 받기
- B: 주문 수락 표시로 서명해 돌려보내기 · 사양 변경 시 사전 서면 승인 받기
- C: 주문서에 서명해 발주처에 돌려보내기 · 사양 변경 시 사전 서면 승인 받기
- D: 주문 수락 표시로 서명해 돌려보내기 · 사양 변경 시 사전 서면 승인 받기

### run:a941461b (purchase_order)

문장: Lithium batteries must be shipped under UN3480 with a valid MSDS and UN38.3 test summary. / Chargers must carry RCM marking for the Australian market. / Send pre-shipment photos and packing list to orders@pacifictrail.example before dispatch. / Partial shipment allowed. / Quote PO number on invoice and every carton.

용어(B): MSDS → 물질안전보건자료(MSDS), packing list → 포장명세서, Partial shipment → 분할선적

용어(D): MSDS → 물질안전보건자료(MSDS), packing list → 포장명세서

- A: 리튬 배터리를 UN3480 규정에 따라 MSDS와 UN38.3 테스트 요약서와 함께 선적하기 · 충전기에 호주 시장용 RCM 마크 부착하기 · 선적 전 사진과 포장명세서 발주처에 보내기 · 부분 선적 허용하기 · 송장과 모든 상자에 발주처 PO 번호 기재하기
- B: 리튬 배터리를 UN3480 규정에 따라 MSDS와 UN38.3 테스트 요약서와 함께 선적하기 · 충전기에 호주 시장용 RCM 마크 부착하기 · 선적 전 사진과 포장명세서 발주처에 보내기 · 분할선적 허용하기 · 송장과 모든 상자에 발주 번호 표기하기
- C: 리튬 배터리를 UN3480 규정에 따라 MSDS와 UN38.3 테스트 요약서와 함께 선적하기 · 충전기에 호주 시장용 RCM 마크 부착하기 · 출고 전 사진과 포장명세서를 orders@pacifictrail.example로 보내기 · 분할선적 허용하기 · 송장과 모든 상자에 발주 번호 기재하기
- D: 리튬 배터리를 UN3480 규정에 따라 선적하고 유효한 MSDS와 UN38.3 테스트 요약서 첨부하기 · 충전기에 호주 시장용 RCM 마크 부착하기 · 선적 전 사진과 포장명세서 발주처에 보내기 · 부분 선적 허용하기 · 송장과 모든 상자에 발주 번호 표기하기

### dev:1c4fbaa1611771c4 (invoice)

문장: Frames are covered by a 5‑year limited warranty; components have a 2‑year guarantee.

용어(B): 없음

용어(D): 없음

- A: 프레임 5년, 부품 2년 보증 기간 유의하기
- B: 프레임 5년, 부품 2년 보증 기간 유의하기
- C: 프레임 5년, 부품 2년 보증 확인하기
- D: 프레임 5년, 부품 2년 보증 확인하기

### dev:P01_kr_classic_0004 (purchase_order)

문장: Please send the order confirmation and proforma invoice within 3 working days. / Any change in specification requires prior written approval.

용어(B): order confirmation → 주문 확인서, proforma invoice → 견적송장, working days → 영업일, prior written approval → 사전 서면 승인

용어(D): order confirmation → 주문 확인서, proforma invoice → 견적송장, prior written approval → 사전 서면 승인

- A: 주문 확인서와 견적송장을 3일 내 보내기 · 사양 변경 시 사전 서면 승인 받기
- B: 주문 확인서와 견적송장을 3영업일 내에 보내기 · 사양 변경 시 사전 서면 승인 받기
- C: 주문 확인서와 견적송장을 3영업일 내에 보내기 · 사양 변경 시 사전 서면 승인 받기
- D: 주문 확인서와 견적송장을 3일 내 보내기 · 사양 변경 시 사전 서면 승인 받기

### dev:P01_kr_classic_0009 (purchase_order)

문장: Kindly sign and return a copy of this order as your acceptance. / Supplier name and PO number must appear on all invoices.

용어(B): as your acceptance → 주문 수락의 표시

용어(D): as your acceptance → 주문 수락의 표시

- A: 발주서에 서명해 발주처에 돌려보내기 · 모든 송장에 공급업체 이름과 발주 번호 기재하기
- B: 주문 수락 표시로 서명해 발주처에 돌려보내기 · 모든 송장에 공급업체 이름과 PO 번호 기재하기
- C: 발주서에 서명해 발주처에 돌려보내기 · 모든 송장에 공급업체 이름과 발주 번호 기재하기
- D: 주문 수락 표시로 서명해 발주처에 돌려보내기 · 모든 송장에 공급업체 이름과 PO 번호 기재하기

### dev:P02_us_erp_0015 (purchase_order)

문장: Please quote our PO number on all invoices, packing lists and shipping documents. / Delivery after the agreed date may be refused.

용어(B): shipping documents → 선적서류

용어(D): shipping documents → 선적서류

- A: 모든 송장, 포장명세서, 배송 문서에 발주처의 PO 번호 적기 · 약정 날짜 이후 배송되면 거절될 수 있음 유의하기
- B: 모든 송장, 포장명세서, 선적서류에 발주처의 PO 번호 적기 · 약정일 이후 배송되면 거절될 수 있음 유의하기
- C: 모든 송장, 포장명세서, 선적서류에 발주처 PO 번호 기재하기 · 약정일 이후 배송되면 거절될 수 있음 유의하기
- D: 모든 송장, 포장명세서, 선적서류에 발주처의 PO 번호 적기 · 약정일 이후 배송되면 거절될 수 있음 유의하기

### dev:P02_us_erp_0026 (purchase_order)

문장: Please send the order confirmation and proforma invoice within 3 working days. / Delivery after the agreed date may be refused.

용어(B): order confirmation → 주문 확인서, proforma invoice → 견적송장, working days → 영업일

용어(D): order confirmation → 주문 확인서, proforma invoice → 견적송장

- A: 주문 확인서와 견적송장을 3일 내로 보내기 · 약정일 이후 배송되면 거절될 수 있음 유의하기
- B: 주문 확인서와 견적송장을 3영업일 내에 보내기 · 약정일을 넘긴 배송은 거절될 수 있음을 유의하기
- C: 주문 확인서와 견적송장을 3영업일 내에 보내기 · 약정일을 넘긴 배송은 거절될 수 있으니 유의하기
- D: 주문 확인서와 견적송장을 3일 내로 보내기 · 약정일을 넘긴 배송은 거절될 수 있음 유의하기

### dev:P02_us_erp_0138 (purchase_order)

문장: Please send the order confirmation and proforma invoice within 3 working days. / Packing list must be attached to each pallet.

용어(B): order confirmation → 주문 확인서, proforma invoice → 견적송장, working days → 영업일, Packing list → 포장명세서

용어(D): order confirmation → 주문 확인서, proforma invoice → 견적송장, Packing list → 포장명세서

- A: 주문 확인서와 견적송장을 3일 내 보내기 · 각 팔레트에 포장명세서 붙이기
- B: 주문 확인서와 견적송장을 3영업일 내에 보내기 · 각 팔레트에 포장명세서 붙이기
- C: 주문 확인서와 견적송장을 3영업일 내에 보내기 · 각 팔레트에 포장명세서 붙이기
- D: 주문 확인서와 견적송장을 3일 내로 보내기 · 각 팔레트에 포장명세서 붙이기

### dev:P08_ae_lpo_0018 (purchase_order)

문장: Kindly sign and return a copy of this order as your acceptance. / Delivery after the agreed date may be refused.

용어(B): as your acceptance → 주문 수락의 표시

용어(D): as your acceptance → 주문 수락의 표시

- A: 발주서에 서명해 돌려보내기 · 약정일 이후 배송되면 거절하기
- B: 주문 수락 표시로 서명해 돌려보내기 · 약정 날짜 이후 배송되면 거절하기
- C: 주문서에 서명해 발주처에 돌려보내기 · 약정일을 넘긴 배송은 거절될 수 있음 유의하기
- D: 주문 수락 표시로 서명해 돌려보내기 · 약정 날짜 이후 배송되면 거절될 수 있음 유의하기

### dev:P08_ae_lpo_0028 (purchase_order)

문장: Any change in specification requires prior written approval.

용어(B): prior written approval → 사전 서면 승인

용어(D): prior written approval → 사전 서면 승인

- A: 사양 변경 시 사전에 서면 승인 받기
- B: 사양 변경 시 사전 서면 승인 받기
- C: 사양 변경 시 사전 서면 승인 받기
- D: 사양 변경 시 사전 서면 승인 받기

### dev:P08_ae_lpo_0066 (purchase_order)

문장: Please quote our PO number on all invoices, packing lists and shipping documents. / Any change in specification requires prior written approval.

용어(B): shipping documents → 선적서류, prior written approval → 사전 서면 승인

용어(D): shipping documents → 선적서류, prior written approval → 사전 서면 승인

- A: 모든 송장, 포장명세서, 배송 문서에 발주처의 PO 번호 적기 · 사양 변경 시 사전 서면 승인 받기
- B: 모든 송장·포장명세서·선적서류에 발주처의 PO 번호 적기 · 사양 변경 시 사전 서면 승인 받기
- C: 모든 송장, 포장명세서, 선적서류에 발주처의 PO 번호 기재하기 · 사양 변경 시 사전 서면 승인 받기
- D: 모든 송장, 포장명세서, 선적서류에 발주처의 PO 번호 적기 · 사양 변경 시 사전 서면 승인 받기

