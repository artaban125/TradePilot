# Qwen2.5-VL-7B 실제 무역 문서 2건 시험 (스키마 v0.2)

> 2026-11-30 · RTX 4090 · Qwen2.5-VL-7B-Instruct **원본**(파인튜닝 전, bf16) · 프롬프트 `s02-20261130 (schema v0.2)`
> **문서:** Slack 공유 PDF 2건. 모두 1페이지이고 텍스트 레이어가 있다.
> - **발주서 `VP-250428`:** 구매자 VP Co., Ltd.(베트남), 공급사 AAA CO.,LTD, 품목 1개, FOB, T/T
> - **상업송장 `EMK-26-0331-SEMV`:** 판매자 Atlas Electronics(한국), 수하인 Samsung Electro-Mechanics Vietnam, 품목 14개, CIF HANOI AIRPORT, HS CODE, 선적항·도착지, 은행 SWIFT
>
> **방식:** pdf(이미지만), pdf_text(이미지 + PDF 텍스트). 이미지는 150 DPI이고, 처리 방법은 평가셋과 같다.
> **판정:** 정답 파일이 없어 **PDF 원문과 직접 대조**했다. 출력에는 `tools/normalize_extraction` → `tools/validate_json`을 적용했다.
> **파일 위치 (서버, 저장소 밖):** `/data/dgu/real_docs_20261130/` (`eval/`, `results_qwen_s02/`)

## 1. 요약

| 문서 | 방식 | 출력 토큰 | 시간 | JSON | 스키마 위반 (정리 후) | 판정 (맞음 / 확인한 칸) |
|---|---|---|---|---|---|---|
| 상업송장 | pdf | 1,934 | 36.3초 | 정상 | 1 (`bank` 칸 이름) | 약 70% |
| 상업송장 | pdf_text | 1,661 | 31.6초 | 정상 | 1 (`bank` 칸 이름) | 약 74% |
| 발주서 | pdf | 512 | 9.9초 | 정상 | 1 (vendor 칸 빠짐) | 약 65% |
| 발주서 | pdf_text | 517 | 10.1초 | 정상 | 3 (날짜 형식, vendor 칸 빠짐) | 약 60% |

**결론**
- **잘 읽는 것:** 숫자와 품목이다. 송장 품목 14줄의 품명·수량·단위·단가·금액과 합계는 두 방식 모두 **전부 맞았다**. 문서 번호, 발행일, 통화, 인코텀즈 조건(CIF, FOB)도 맞았다.
- **약한 것:** 실제 무역 문서의 **칸 배치를 스키마 칸에 연결하는 것**이 약하다.
  - 무역 조건 블록(선적항·도착지·결제 방식·선적일)이 대부분 빠졌다.
  - 계좌 칸 이름이 틀렸다.
  - 사업자 번호가 `tax_id` 대신 다른 칸으로 갔다.
  - 문서에 없는 값을 만들어 냈다(아래 4절).
- **합성 평가셋과의 차이:** 합성 평가셋의 기존 칸 정확도는 93~98%였다. 실제 문서는 레이아웃과 칸 이름(Consignee, Shipper/Exporter, M.S.D.N 등)이 달라서 정확도가 크게 떨어진다.

## 2. 상업송장 `EMK-26-0331-SEMV` 칸별 대조

| 칸 | 문서 원문 | pdf | pdf_text | 판정 |
|---|---|---|---|---|
| `invoice_kind` | COMMERCIAL INVOICE | commercial | commercial | ✅ |
| `number` | EMK-26-0331-SEMV | ✅ | ✅ | ✅ |
| `issue_date` | March 31, 2026 | 2026-03-31 | 2026-03-31 | ✅ |
| `currency` | USD | USD | USD | ✅ |
| `parties.issuer` 이름·나라 | Atlas Electronics Ltd. / KOREA | ✅ | ✅ | ✅ |
| `parties.issuer.city` | HWASEONG-CITY | ✅ | ✅ | ✅ |
| `parties.issuer.tax_id` | Company Registration Number : 609-81-00000 | 없음 | 없음 (`other_fields`로 감) | ❌ |
| `parties.bill_to` (Consignee) 이름 | SAMSUNG ELECTRO-MECHANICS VIETNAM CO., LTD | ✅ | ✅ | ✅ |
| `parties.bill_to.city` | Thai Nguyen (Province) | "Yen Binh industrial zone, …" | 같음 | ❌ 주소 앞부분을 넣음 |
| `parties.bill_to.country` | "Vitnam" (원문 오타) | Vietnam | Vietnam | ⚠️ 오타를 고쳐 씀 ("인쇄된 그대로" 규칙과 다름) |
| `parties.ship_to` | 따로 없음 (Notify Party: SAME AS CONSIGNEE) | 수하인 복사 | 수하인 복사 | ⚠️ 해석에 따라 다름 |
| 품목 14줄: 품명·수량·단위·단가·금액 | 표 14줄 | **14/14** | **14/14** | ✅ |
| 품목 `sku` | 없음 (줄 번호 1~14) | "1"~"14" | "1"~"14" | ⚠️ 줄 번호를 sku로 씀 |
| 품목 `details` | 없음 | "6 EA" 등 수량을 반복 | 같음 | ❌ |
| `hs_code` | H.S CODE : 8543.90-0000 (문서 전체) | 없음 | 없음 | ❌ |
| 묶음 줄 | UV Dryer Modify service, 1 SET | 빠짐 | 빠짐 | ❌ |
| `totals.subtotal` / `total` | TOTAL / G. TOTAL USD 8,419.00 | 8419.00 | 8419.00 | ✅ |
| `totals.discount_total` / `freight` / `tax_total` | 인쇄 안 됨 | "0.00" | "0.00" | ⚠️ null이어야 함 |
| `payment_terms` | T/T | T/T | T/T | ✅ |
| `payment_instructions` | 없음 | "T/T" (중복) | "T/T" (중복) | ❌ |
| `bank.bank_name` | INDUSTRIAL BANK OF KOREA | ✅ | ✅ | ✅ |
| `bank.swift` | IBKOKRSEXXX | IBKOKRSEXXX**X** | ✅ | pdf ❌ / pdf_text ✅ |
| `bank.account_number` | TEST-ACCOUNT-001 | `account` 칸에 넣음 | `account` 칸에 넣음 | ❌ 칸 이름 틀림 (스키마 위반) |
| `bank` 기타 | Branch, Address | `branch`, `address` 칸 추가 | 같음 | ❌ 없는 칸 추가 (스키마 위반) |
| `notes` | 없음 | "Same as consignee" | 같음 | ❌ Notify Party 내용을 넣음 |
| `trade.incoterms` | CIF HANOI AIRPORT | CIF / HANOI AIRPORT | 같음 | ✅ |
| `trade.payment_method` | T/T | 없음 | 없음 | ❌ |
| `trade.port_of_loading` | INCHEON AIRPORT, KOREA | 없음 | 없음 | ❌ |
| `trade.port_of_discharge` | HANOI AIRPORT, VIETNAM (Final destination) | 없음 | 없음 | ❌ |
| `trade.latest_shipment_date` | Sailing on/or About March 31, 2026 | 없음 | 없음 | ❌ (선적 예정일이라 해석 필요) |
| `other_fields` | P/O No: 20260311/PO/SEMV-DTK | `customer_id`에 PO 번호, `order_id`에 송장 번호, `salesperson`에 ATTN, `approved_by`에 회사명 | `po_number` ✅ (`p/o_no`로 한 번 더 씀) | pdf ❌ / pdf_text ⚠️ |

## 3. 발주서 `VP-250428` 칸별 대조

| 칸 | 문서 원문 | pdf | pdf_text | 판정 |
|---|---|---|---|---|
| `number` | Ref. No. : VP-250428 | ✅ | ✅ | ✅ |
| `issue_date` | Date : 2025/04/28 | 2025-04-28 | "2025/04/28" | pdf ✅ / pdf_text ❌ 형식 (스키마 위반) |
| `delivery_date` | Delivery time: on May-25 | 2025-05-25 | "2025/05/25" | ⚠️ "May-25"는 2025년 5월인지 5월 25일인지 모호한데 날짜로 확정함 |
| `currency` | US$ | USD | USD | ✅ |
| `parties.issuer` (Buyer) | VP Co., Ltd. / Vietnam | ✅ | ✅ | ✅ |
| `parties.issuer.city` | Binh Xuyen District, Vinh Phuc Province | "Vinh Phuc Province" | "Vinh Phuc" | ⚠️ |
| `parties.issuer.tax_id` | M.S.D.N Registration Number 2500729323 | 없음 (`other_fields`로 감) | 같음 | ❌ |
| `parties.vendor` | To Company: AAA CO.,LTD | 이름 ✅ (도시·나라 칸을 뺌) | 같음 | ✅ 이름 / ❌ 칸 누락 (스키마 위반) |
| `parties.deliver_to` | 없음 | null | null | ✅ |
| 품목 (1줄) | TCVL Vacuum Pad, 1 SET, 9,900.00 | 품명·수량·단위·단가·금액 ✅ | ✅ | ✅ |
| 품목 `sku` | 없음 | 품명을 반복 | 품명을 반복 | ❌ |
| `totals` | TOTAL 9,900.00 | ✅ | ✅ | ✅ |
| `payment_terms` | 50% payment after order by T/T, 50% paid after completion by T/T | ✅ | ✅ ("* " 포함) | ✅ |
| `instructions` | 없음 | **"Please send an order confirmation."** | "*Delivery term: FOB *Delivery time: on May-25" | ❌ pdf: **프롬프트 예시 문장을 그대로 출력** / pdf_text: 납품 조건을 넣음 |
| `trade.incoterms.rule` | FOB | FOB | FOB | ✅ |
| `trade.incoterms.place` | 인쇄 안 됨 | "Thang Long Vinh Phuc Industrial Park" | "Vinh Phuc" | ❌ 없는 값을 만들어 냄 |
| `trade.payment_method` | T/T | 없음 | 없음 | ❌ |
| `other_fields` | - | 칸 이름이 snake_case가 아님 (`"M.S.D.N Registration Number"`, `"Address"`, `"Telephone & Fax"`) | 같음 | ❌ 규칙 위반, 회사 주소를 중복 |

## 4. 주의할 오류: 문서에 없는 값을 만들어 냄

| 사례 | 내용 | 원인 추정 |
|---|---|---|
| 발주서 `instructions` (pdf) | 문서에 없는 "Please send an order confirmation."을 출력 | **프롬프트 예시 문장을 그대로 복사.** 합성 데이터에서는 요청 문장이 늘 있어서 드러나지 않았던 문제 |
| 발주서 `trade.incoterms.place` | 인쇄되지 않은 FOB 장소를 구매자 주소로 채움 | "null로 두라"는 규칙보다 칸을 채우려는 경향이 강함 |
| 송장 `bank.swift` (pdf) | IBKOKRSEXXX → IBKOKRSEXXX**X** | 이미지만 볼 때 같은 글자가 반복되는 부분을 잘못 셈. pdf_text에서는 맞음 |
| 송장 합계 보조 칸 | 인쇄 안 된 할인·운임·세금을 "0.00"으로 | 프롬프트의 할인율 기본값 규칙("none -> 0.00")이 다른 칸으로 번진 것으로 보임 |

## 5. 해석과 시사점

1. **합성 평가셋 점수만으로는 실제 성능을 보장하지 못한다.**
   - 합성 문서는 레이아웃 4종이고, 칸 이름(Bill to, Vendor 등)이 스키마와 거의 같다.
   - 실제 무역 문서는 Shipper/Exporter, Consignee, Notify Party, M.S.D.N 같은 다른 이름과 배치를 쓴다.
2. **무역 칸은 학습 데이터가 없다.**
   - 합성 학습 데이터에는 `trade`, `hs_code` 정답이 없다(모두 null).
   - 지금 데이터로 파인튜닝하면 이 칸들을 **항상 비우도록 학습될 위험**이 있다. 오히려 원본보다 나빠질 수 있다.
   - 무역 문서를 포함한 학습 데이터(합성 무역 문서 생성 또는 실제 문서에 정답 달기)가 필요하다.
3. **프롬프트 예시 문장 문제:** 실제 문서에서는 예시 문장을 그대로 출력하는 환각이 생긴다. 예시를 빼거나, "예시 문장을 출력하지 말 것"을 명시해야 한다. 검증 단계에서 프롬프트 예시 문장과 똑같은 출력을 걸러 내는 방법도 있다.
4. **형식 정리로도 남는 위반:** `normalize_extraction`은 `bank` 칸 이름 오류(`account` → `account_number`), 중첩된 빠진 칸(vendor의 city·country), 날짜 형식("2025/04/28")을 고치지 못한다. 팀 도구에 보완할지 W-02/W-06에서 정해야 한다.
5. **실제 문서 평가셋이 필요하다.** 2건으로는 경향만 볼 수 있다. 실제 문서 10~30건에 정답을 달아 두면 파인튜닝 전후를 같은 기준으로 비교할 수 있다.

## 6. 바로 할 수 있는 다음 단계 (진행하지 않음)

| 작업 | 시간 |
|---|---|
| 같은 2건을 InternVL3-8B(원본, 파인튜닝 모델)로도 시험해 비교 | 약 5분 |
| 프롬프트 예시 문장 제거판(s02 수정)으로 재시험 | 약 2분 |
| 두 문서의 v0.2 정답 JSON을 직접 작성해 칸별 정확도 계산 | 약 20분 (정답은 사람 확인 필요) |
