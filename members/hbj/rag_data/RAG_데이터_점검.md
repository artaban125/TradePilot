# RAG 용어집 데이터 점검 및 다운로드 목록

작성: 한병준 / 2026.11.30 / 관련 작업: W-07 키워드 기반 RAG

## 1. 결론

- 지금 모은 용어집 4종은 **참고 자료로만 쓰고, 주 데이터로 쓰지 않는다.**
- 실제로 처리할 문서(서버 `tradepilot_ft_v2/clean`, 17,139건)에 나오는 표현을 용어집이 거의 다루지 않는다.
- 용어집은 **문서에서 뽑은 표현 목록 + 무역 핵심 용어**로 150~250개를 직접 큐레이션한다.
  기존 용어집과 아래 공식 코드표는 번역(`ko`)을 정하는 근거로 쓰고, 항목마다 `source`에 출처를 적는다.
- **진행 상황 (11.30)**: 데이터를 내려받아 통합 용어집을 만들었고, 추출 JSON 스키마 v0.1(`schemas/`)에 맞췄다.
  - 결과물: [`glossary/`](glossary/README.md)
  - 핵심 용어 233개 (이규남 추가안 선별 반영 포함)
  - 스키마 칸 이름 번역표 63칸
  - 전체 8,922개

## 2. 실제 문서 데이터에 나오는 표현 (17,139건 전수 집계)

| 구분 | 스키마 v0.1 칸 | 결과 |
| --- | --- | --- |
| 국제무역 용어 (Incoterms, L/C, T/T, D/P, B/L, HS code, packing list, consignee 등) | `trade.*` | **0건** (`trade: null`) |
| 결제조건 | `payment_terms` | 송장 5종 (`Paid by credit card` 54%, `Net 15/30/45/60 days`), 발주서 3종 (Net 30/45/60) |
| 결제 안내 문장 | `payment_instructions` | 11종 (bank transfer, wire transfer, ACH, check, PayPal, credit transfer) |
| 발주서 요청 문장 | `instructions` | 1종 (주문 확인·PO 번호 기재 요청) |
| 은행 정보 | `bank.*` | IBAN·BIC/SWIFT 3,025건, routing no. 3,693건 |
| 세금·사업자 번호 | `totals.taxes[].label`, `other_fields` | VAT 5,740건, EIN 11,003건 |
| 비고 | `notes` | 100종 (연체료, 반품·restocking fee, 보증, 무료배송, tracking) → 전부 직접 검수 가능 |
| 칸 이름 | 스키마 칸 자체 | 약 40개 (Bill To, Ship To, Deliver To, Vendor, Requested By, PO Number, Due Date, Freight, Subtotal 등) |
| 기타 | `currency`, `items[].unit`, `carrier`, `parties.*.country` | 통화 USD·GBP, 단위 EA, 운송사 8곳, 국가 약 30개 |

원본이 AdventureWorks·Northwind 계열 상거래 문서라 무역 용어가 없다.
**무역 용어 평가는 합성 무역 문서(W-03)로 해야 한다.**

## 3. 기존 용어집 4종 점검

| 파일 | 규모 | 문제 | 판정 |
| --- | --- | --- | --- |
| 산업통상부 무역위원회 단어사전 (2024, CSV) | 457 | WTO·반덤핑 위주, 무역실무 약 80건 | 실무 항목만 참고 (영문 칸 있음) |
| 한국무역보험공사 무역보험용어집 (2020, CSV·cp949) | 2,056 | 영문 키 없음, 일반 경제·행정 용어 섞임, 폐지된 인코텀즈(DES/DEQ/DAF/DDU) 포함 | 결제·서류 용어 `ko` 참고용 |
| KOTRA 국제비즈니스 용어정리 (2023) | 약 600 | 확장자만 .hwpx, 실제는 HWP5. 두 파일이 같은 파일. ODA·법률 위주. 일반 영단어 표제어(Agreement, Pattern 등)는 오매칭 위험 | 사용 안 함 |
| 통상관련 용어집 PDF (2013) | 159쪽 | 오래된 통상정책 용어 | 사용 안 함 |

- 데이터에 나오는 ACH, IBAN, SWIFT, credit card, subtotal, purchase order, delivery note, VAT는 4종 모두 **표제어 0건**이다.
- 출처마다 번역이 다르다 (예: CIF). 대표 번역 1개를 정해야 용어 일관성 100%가 가능하다.

## 4. 다운로드해서 쓸 데이터

### 우선 (P0: 현재 문서 데이터 대응)

| 데이터 | 용도 | 형식·라이선스 | 링크 |
| --- | --- | --- | --- |
| EN16931 코드 목록 v18 (EU 전자송장 표준) | 결제수단(UNCL4461: credit transfer, credit card, direct debit 등), 단위(Rec 20), 통화(ISO 4217), 국가 코드의 **영문 표준 명칭** | XLSX, EU 공개 | [xlsx](https://ec.europa.eu/digital-building-blocks/sites/download/attachments/467108974/EN16931%20code%20lists%20values%20v18%20-%20used%20from%202026-11-15.xlsx) · [안내 페이지](https://ec.europa.eu/digital-building-blocks/sites/spaces/DIGITAL/pages/467108974/Registry+of+supporting+artefacts+to+implement+EN16931) |
| Peppol UNCL4461 결제수단 코드 (84개) | 결제수단 `keys`의 표준 영문명 확인용 | 웹 페이지 | [Peppol](https://docs.peppol.eu/poacc/billing/3.0/codelist/UNCL4461/) |
| 외교부 국가·지역별 표준코드 | 국가명 한↔영 (231개국, 번역 규칙 "국가명만 한국어") | CSV, 제한 없음 | [data.go.kr 15076566](https://www.data.go.kr/data/15076566/fileData.do) |
| 서버 문서 데이터 자체 | 칸 이름·결제조건·비고 문장 **추출 목록** (용어집 `keys`의 1차 출처, 적중률 측정 기준) | 팀 데이터 | `ws157:/data/dgu/DA1_TradePilot_LLM_V1/TradePilot/data/train/tradepilot_ft_v2/` |

### 다음 (P1: 무역 핵심 용어, W-03 합성 문서 대응)

| 데이터 | 용도 | 형식·라이선스 | 링크 |
| --- | --- | --- | --- |
| 무역위원회 단어사전 (보유 중) | L/C, B/L, CIF, FOB, C/O, HS, AWB 등 `ko` 근거 | CSV, 제한 없음 | [data.go.kr 15134089](https://www.data.go.kr/data/15134089/fileData.do) |
| 무역보험용어집 (보유 중) | 신용장·추심·선적서류 계열 `ko` 근거 | CSV, 제한 없음 | [data.go.kr 15064534](https://www.data.go.kr/data/15064534/fileData.do) |
| 관세청 HS부호 (2026) | HS code 항목의 한·영 품목명 (합성 문서의 HS 코드 생성·검증) | XLSX, 공공누리 1유형 (출처표시) | [data.go.kr 15049722](https://www.data.go.kr/data/15049722/fileData.do) |
| ICC Incoterms 2020 | 11개 규칙 목록·명칭의 기준. **원문은 저작권이 있으므로 설명은 직접 작성** | 공식 페이지 | [ICC](https://iccwbo.org/business-solutions/incoterms-2020/) |

### 참고 (P2: 해설·규칙 작성 참고)

| 데이터 | 용도 | 링크 |
| --- | --- | --- |
| KOTRA 무역투자 질의응답 데이터셋 (수출무역 특화 LLM 학습용, 2025) | 해설·대응 규칙 문체 참고. 강사 피드백 12번("기존 학습 데이터 확인")에 대한 답 | [data.go.kr 15151938](https://www.data.go.kr/data/15151938/fileData.do) |

### 쓰지 않을 것

- KOTRA 용어정리, 통상관련 용어집 PDF: 범위가 다르고 오매칭 위험이 크다.
- 우리말샘: 일괄 다운로드 경로를 확인하지 못했다 (Open API만 있음). 필요할 때만 검토한다.

## 5. 직접 만들어야 하는 것 (공개 데이터 없음)

| 할 일 | 상태 |
| --- | --- |
| **칸 이름 고정 번역표**: 스키마 v0.1 칸 기준 | 완료: `glossary/schema_field_labels.yaml` (63칸 + `other_fields` 키 13개, enum 값 번역 포함) |
| **결제조건 항목**: `Net {N}` 템플릿, Paid by credit card, Due on receipt, 2/10 Net 30, EOM | 완료 (초안): `glossary_core.yaml` |
| **비고 문장 대응** (100종): 연체료·반품·보증 표현의 `keys` | 완료 (초안): 70/100종 매칭. 나머지는 무역 용어가 없는 문장 |
| 모든 핵심 항목의 `explain`(쉬운 설명) | 초안 작성. **팀 검수 필요** (기존 용어집 설명은 길고 딱딱해서 그대로 못 씀) |
| `rules.yaml`(조건 → 할 일 → 담당 부서), `doc_types.yaml`, `examples.yaml` | 남음 |

## 6. 팀 확인 필요

- `glossary_core.yaml`의 `ko`·`explain` 검수 (이규남·한병준)
- 합성 무역 문서(W-03)에 넣을 무역 용어를 이 목록(P1)에서 고를지
- 공공누리 1유형 자료(관세청 HS부호)는 출처 표시를 README에 남긴다
- **W-02 스키마 확정 때 같이 볼 것**: 서버 정답에는 인쇄돼 있는데 v0.1 변환에서 빠지는 값 (`glossary/validation_report.md` 16장)
  - (해결됨, 7687647) 송장 계좌번호 2,536건: `tools/gold_to_schema.py`가 항상 null로 넣던 버그
  - 라우팅 번호 3,548건: 지금은 `other_fields.bank_routing`에 보관. 스키마 칸 추가 여부 결정 필요
  - 발주서 은행 정보 2,530건: 스키마 `bank`가 송장 전용이라 버려짐
  - 주문일 6,654건, 품목 상세 설명 8,278줄: 변환기가 버림 → `other_fields.order_date` 등 제안
