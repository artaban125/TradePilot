# 핵심 용어집(glossary_core.yaml) 전수 검수 기록 — 2026-12-02

- 검수: 한병준, 233개 전수 1차. 이규남 12-02 작업 지시 3번
- 기준: 스키마 v0.2, other_fields 정해 둔 키(B안 + buyer, 12-02)
- 보는 것: 한국어 번역(ko), 쉬운 설명(explain)이 맞는지, 키가 엉뚱한 곳에 걸릴 위험, 스키마 칸 연결(schema_field·fields)
- 결과: 29곳 수정. 버전 0.3 → 0.4
  - 다시 만든 뒤 검사: 스키마 정합성 오류 0, 용어 id·경로 오류 0, 문서 데이터 대비 적중률 변화 없음
  - 스키마 칸과 연결된 칸 이름 항목은 58개 → 62개가 됐습니다.

## 고친 것

| 구분 | 항목 | 고친 내용 | 이유 |
| --- | --- | --- | --- |
| 칸 연결 | `lbl_buyer` | 연결 칸을 `parties.issuer`에서 `other_fields.buyer`로 바꿈. 설명에 "Buyer (if not consignee)" 뜻 추가 | buyer를 정해 둔 키로 추가함. 발주서·송장별 칸은 note에 적음 |
| 칸 연결 | `lbl_vendor` | note 추가: 송장의 'Seller'는 발행 회사(`parties.issuer`)로 들어감 | 연결은 발주서 기준이라 송장에서 헷갈릴 수 있음 |
| 칸 연결 | `tp_issuing_bank`, `tr_place_of_delivery`, `tr_country_of_origin`, `tr_shipping_marks` | 각각 `lc_issuing_bank`, `final_destination`, `country_of_origin`, `shipping_marks` 키에 연결 | 정해 둔 키와 용어 연결 |
| 칸 연결 | `bank_routing` | 찾을 칸(fields)에 `bank.routing_number` 추가 | v0.2에서 정식 칸이 생김 |
| 칸 연결 | `tax_vat_no`, `tax_ein`, `tax_tax_id`, `tax_eori` | 찾을 칸에 `parties.*.tax_id` 추가 | v0.2에서 회사 세금 번호 칸이 생김 |
| 번역 | `lbl_authorized_signature` | "서명(승인권자)" → "서명권자 서명" | 승인자(`approved_by`)와 서명자(`signed_by`)는 다른 칸인데 번역이 섞여 있었음 |
| 번역 | `term_deposit_balance` | "계약금·잔금" → "선금·잔금" (표시도 "{N}% 선금") | 무역 실무에서는 선금이라고 씀 |
| 번역 | `tax_reverse_charge` | "역발행 과세(구매자 납부)" → "구매자 부가세 납부(리버스 차지)" | 역발행은 세금계산서 발행 방식을 가리키는 다른 말이라 틀린 번역이었음 |
| 번역 | `tr_shipping_marks` | "화인(상자 표시)" → "화인(포장 표시)" | 칸 이름 번역표와 맞춤 |
| 설명 | `lbl_approved_by` | "서명자와는 다른 칸" 추가 | 서명자·승인자 구분 |
| 설명 | `lbl_notes` | "판매자가 덧붙인" → "문서를 보낸 쪽이 덧붙인" | 발주서는 구매자가 보냄 |
| 설명 | `lbl_account_no` | note를 v0.1 기준에서 v0.2 기준으로 고침 | bank가 공통 칸이 됨 |
| 설명 | `term_eom` | "송장을 받은 달" → "송장 발행일이 속한 달", 예시 추가 | EOM은 발행일 기준이라 틀린 설명이었음 |
| 설명 | `bank_routing`, `tax_vat_no` | ABA·미국 송장 용도 추가, "판매자의" → "회사의" | 구매자 번호일 수도 있음 |
| 설명 | `inco_cif`, `inco_cip` | 판매자 보험 수준 추가: CIF는 최소 보장 ICC(C), CIP는 2020년판 ICC(A) | 구매자가 추가 보험을 들지 판단하는 데 필요 |
| 설명 | `inco_dap`, `inco_ddp` | "구매자 나라의", "문 앞까지" → "지정한 도착 장소". DAP에 내리는 작업은 구매자 몫이라는 내용 추가 | 장소는 계약에서 정하는 것이고, 하역 책임이 빠져 있었음 |
| 설명 | `tp_sight_lc`, `tp_usance`, `tp_oa` | "돈을 받는" 같은 판매자 관점 문장을 양쪽에 쓸 수 있는 문장으로 바꿈 | 송장은 구매자, 발주서는 판매자 관점이라 양쪽에서 읽힘 |
| 키 | `term_cia` | "Prepaid" 키 삭제 | "Freight Prepaid"(운임 선불)나 "이미 지급함" 표시와 헷갈림 |
| 키 | `tr_latest_shipment` | "Shipment Date" 키 삭제 | 실제 선적일 라벨(`lbl_ship_date`)과 겹치는데, 선적 기한과는 뜻이 다름 |
| 헤더 | 파일 머리 | version 0.4, updated 2026-12-02, 검수 기록 링크 | |

## 확인했지만 그대로 둔 것

- **일반어 키** (`wire`, `Duty`, `Collection`, `Draft`, `Rate`, `Balance`, `deposit`)
  - 카테고리별 찾을 칸(CATEGORY_FIELDS)이 결제·비고·기타 칸으로 제한돼 있습니다. 그래서 품명(`items[].description`)의 "copper wire", "heavy duty" 같은 말에는 걸리지 않습니다.
- **2글자 약어** (`PO`, `PI`, `LD`, `HS`, `GW`, `NW`)
  - `exact_keys`로 칸 값 전체가 같을 때만 걸리게 처리돼 있습니다.
- **`tr_etd`("출항 예정일(ETD)")와 `sailing_on_or_about`("출항 예정일")의 이름이 같음**
  - 앞의 것은 용어 해설이고 뒤의 것은 표 제목이라, 화면에서 함께 나오지 않습니다. 이규남 님 예시 번역을 유지했습니다.
- **구 인코텀즈 5개**: 판수가 맞습니다 (DDU·DES·DEQ·DAF는 2000년판, DAT는 2010년판).

## 남은 것

- 참고 용어집(low·reference 계층, 3,741개)은 해설 근거로만 쓰고 매칭에는 쓰지 않아 이번 검수 범위가 아닙니다.
