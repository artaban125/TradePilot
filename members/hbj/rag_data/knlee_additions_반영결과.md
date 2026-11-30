# 이규남 추가안(glossary_additions.yaml) 반영 결과

검토·반영: 한병준 / 2026.11.30
대상: [`members/knlee/glossary_additions.yaml`](../../knlee/glossary_additions.yaml) (커밋 7687647)
결과: `glossary/glossary_core.yaml` v0.3. 핵심 용어 205개 → **233개**이며, 반영한 항목은 `refs`에 `knlee`로 표시했습니다.

## 요약

| 구분 | 제안 | 반영 | 바꿔서 반영 | 반영 안 함 |
| --- | --- | --- | --- | --- |
| A. 새 용어 | 15 | 13 | 1 (`po_governing_law`) | 1 (`pay_net_terms`, 중복) |
| B. 키 추가 | 50 | 약 35 | 약 12 (대상 변경·새 항목으로 분리·정규식 전환) | 3 (`OUR`/`SHA`/`BEN` 단독, `P.O.`, `upon receipt`·`ship by`·`SGS`) |
| C. 설명 보완 | 2 | 2 | +2 (FAS·CIF에도 확대) | - |

검증 결과 (`glossary/validation_report.md`)
- 서버 문서 대비 칸별 적중률은 96.1%로 그대로 유지됐습니다.
- 스키마 경로 오류 0, 키 중복 0, 참고 용어집 오매칭 0입니다.

## 바꿔서 반영한 것

| 제안 | 바꾼 내용 | 이유 |
| --- | --- | --- |
| 새 id `pk_*`, `cu_*`, `po_*` | `tr_*`, `td_*`, `note_*`로 이름 변경 | 기존 id 규칙(카테고리 앞글자)에 맞춤 |
| `pay_net_terms` (새 용어) | 새 항목을 만들지 않음. "payable within / due in N days"는 `term_within_days_of` 정규식에 합침 | `term_net_days`와 같은 용어. 항목이 2개면 번역 일관성이 깨짐 |
| `po_governing_law` | `note_governing_law`. 키에 `place of arbitration`, `arbitration clause` 추가 | `jurisdiction`·`arbitration`은 한 단어라 자유 문장 매칭에서 제외됨 |
| `{N}`이 든 키 | 정규식(`pattern`)으로 전환: `{N}% deposit`, `+/-{N}%` | `{N}`은 문자 그대로는 매칭되지 않음. `{N} days after sight`, `returned within {N} days`는 기존 키로 이미 잡힘 |
| `bank_beneficiary` ← `beneficiary bank` | 새 항목 `bank_beneficiary_bank` "수취 은행" (→ `bank.bank_name`) | 수취인과 수취 은행은 다른 뜻 |
| `td_shipping_documents` ← `MSDS`, `test report`, `certificate of analysis` | 새 항목 `td_msds`, `td_test_report`, `td_coa` | 모두 '선적서류'로 번역되는 것을 막음 |
| `note_delivery_note` ← `delivery order`, `goods received note` | 새 항목 `td_delivery_order`(화물인도지시서), `td_goods_received_note`(입고 확인서) | 납품서와 다른 서류 |
| `unit_ctn` ← `number of packages`, `pallets` | 새 항목 `tr_packages`(포장 수량), `unit_pallet`(팔레트, EN16931 `XPX`) | 칸 이름과 단위가 '상자'로 번역되는 것을 막음 |
| `tr_fcl`/`tr_lcl` ← `container no`, `seal no` | `container no` → `tr_container`, `seal no` → 새 항목 `tr_seal_no` | 컨테이너 번호는 FCL/LCL과 무관 |
| `pay_credit_card` ← `corporate card` | `pay_corporate_card`(법인 신용카드)로 | 대상이 틀림 |
| 대상이 2개인 제안 9건 | 하나로 정함 (예: `total amount` → `lbl_total`, `import clearance` → `tr_customs_clearance`, `EORI` → 새 항목 `tax_eori`) | 같은 키가 두 항목에 있으면 매칭 결과가 불안정 |
| `quotation no`, `PI No`, `contract no`, `B/L No` | 새 칸 이름 `lbl_quote_no`, `lbl_pi_no`, `lbl_contract_no`, `lbl_bl_no` | 번호 칸이 문서 이름(견적서 등)으로 번역되는 것을 막음 |
| `bank_charges` 칸 제한 | `fields`에 `payment_terms` 추가 | 결제조건 칸의 "Charges: OUR"도 인식 |

## 반영하지 않은 것

| 제안 | 이유 |
| --- | --- |
| `OUR`, `SHA`, `BEN` 단독 키 (`case_sensitive`) | 우리 형식에는 대소문자 구분 칸이 없어 무시됨 → 결제 안내 문장의 "our secure online portal"에 다시 걸림. 지금 쓰는 정규식(`Charges: OUR` 형태)으로 처리 |
| `P.O.` | 서버 데이터 324건에 주소 "P.O. Box"가 있음. 대신 `P.O. No`, `P.O. Number`로 반영 |
| `upon receipt`, `ship by` | "inspect goods upon receipt", "we ship by sea"처럼 다른 뜻으로 쓰일 수 있음 |
| `SGS` | 검사 회사 이름이라 '검사증명서'로 번역하면 틀림 |
| `please confirm this order`, `returns`, `{N} days after sight` 등 | 기존 키로 이미 잡힘 (중복) |

## 같이 고친 것

- `tools/gold_to_schema.py` 수정(7687647)에 맞춤
  - 번역표의 `other_fields` 키를 `routing`에서 **`bank_routing`**으로 바꿈
  - 빌드 스크립트의 공백 검사가 계좌번호 버그를 "해결됨"으로 보고하도록 고침
- `term_within_days_of`의 키 정리: 숫자가 든 문구를 그대로 키로 두면 정규식보다 먼저 잡혀서 "30일 이내"의 숫자가 빠졌음. 그래서 숫자는 정규식만 잡도록 함.
