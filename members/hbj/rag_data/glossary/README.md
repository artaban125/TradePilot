# TradePilot 용어집 (통합본 v0.3, 추출 JSON 스키마 v0.2 반영)

작성: 한병준 / 2026.11.30 / 관련 작업: W-07 키워드 기반 RAG
배경과 데이터 선정 이유: [`../RAG_데이터_점검.md`](../RAG_데이터_점검.md)
기준 스키마: [`schemas/`](../../../../schemas/) v0.2 (12-02 반영. W-02에서 v1.0 확정 후 다시 맞춤)

## 파일

| 파일 | 형식을 고른 이유 | 내용 | 규모 |
| --- | --- | --- | --- |
| `schema_field_labels.yaml` | YAML: 사람이 고치는 파일 | **스키마 칸 → 한국어 칸 이름 번역표**. 화면 표 제목, enum 값(인코텀즈·송장 종류·분할선적 허용 여부) 번역, `other_fields` 키 번역 | 66칸 + other_fields 키 24개 |
| `glossary_core.yaml` | YAML: 사람이 고치는 파일 (설계서 2.2 형식) | **핵심 용어집**. 서버 문서에 실제로 나오는 표현 + 무역 핵심 용어. 대표 번역(`ko`), 쉬운 설명(`explain`), 찾을 칸(`fields`). 이규남 추가안 선별 반영(`refs: knlee`) | 233개 |
| `glossary_all.jsonl` | JSONL: 자동 생성, 크고 한 줄에 한 항목 | 핵심 + 스키마 칸 이름 + 기존 용어집 4종 + 국가·통화·EN16931 코드표를 **한 스키마로 통합** | 8,922개 |
| `hs_codes.jsonl` | JSONL | 관세청 HS부호 2026 (용량이 커서 분리, `items[].hs_code` 조회용) | 12,469개 |
| `trade_qa.jsonl` | JSONL | KOTRA 무역투자 질의응답 (용어가 아니라 해설 문체·지식 참고용) | 291건 |
| `validation_report.md` | 자동 생성 | 원천별 정합성 검증, 스키마 정합성, 서버 문서 대비 칸별 적중률, 스키마 검토 사항 | |
| `build_glossary.py` | | 위 파일을 다시 만드는 스크립트 | |

## 스키마와 어떻게 연결되나

VLM이 문서를 스키마 v0.2 JSON으로 바꾼 뒤, 용어집은 **칸 단위로** 쓰입니다.

```
추출 JSON                          용어집
─────────────────────────────────  ─────────────────────────────────────────────
"payment_terms": "Net 30 days"  →  core term_net_days (fields에 payment_terms 포함) → "30일 이내 지급 (Net 30)"
"trade": {"incoterms":            →  schema_field_labels: trade.incoterms.rule 값 FOB → "본선인도(FOB)"
   {"rule": "FOB"}}                   core inco_fob (schema_value) → 해설용 explain
"parties": {"bill_to": …}         →  schema_field_labels: parties.bill_to → 표 제목 "청구처"
"parties.*.country": "Germany"    →  glossary_all country_DE → "독일"
"currency": "GBP"                 →  glossary_all currency_GBP → "영국 파운드"
"items[].hs_code": "0102909010"   →  hs_codes.jsonl → "젖소"
"other_fields": {"customer_id"…}  →  schema_field_labels.other_fields_keys → "고객 번호"
"notes": "Late payments incur…"   →  core note_late_payment·note_monthly_interest (fields에 notes 포함)
```

- **표 제목**은 문서 라벨이 아니라 `schema_field_labels.yaml`에서 가져옵니다. 거래처마다 라벨이 달라도 표 제목은 같습니다.
- **용어 매칭은 칸별로** 합니다. 핵심 용어마다 `fields`(찾을 칸)가 있습니다.
  - 예: 수표 `check`는 결제 칸에서만 찾으므로, 비고의 "check tire pressure"에는 걸리지 않습니다.
  - `fields`가 따로 없으면 카테고리 기본값을 씁니다 (`build_glossary.py`의 `CATEGORY_FIELDS`).
- **enum 값**은 스키마와 1:1로 맞췄습니다.
  - 인코텀즈 11개, `invoice_kind`, `partial_shipment`·`transshipment`
  - 구 인코텀즈(DDU, DAT 등)는 enum에 없어서 `other_text`로 들어오므로, 용어집의 `deprecated` 항목으로 경고합니다.

## 항목 스키마 (`glossary_all.jsonl`)

```json
{"id": "inco_fob", "tier": "core", "category": "incoterms", "status": "trade",
 "keys": ["FOB", "Free on Board"], "match_keys": ["FOB", "Free on Board"], "exact_keys": [],
 "fields": ["trade.incoterms.rule", "payment_terms", "notes", "other_fields", "other_text"],
 "schema_value": {"trade.incoterms.rule": "FOB"}, "ko": "본선인도(FOB)",
 "explain": "판매자가 수출항에서 배에 물건을 실으면 끝입니다…", "match_ok": true, "source": {"dataset": "core", "...": "..."}}
```

| 칸 | 의미 |
| --- | --- |
| `tier` | `core`: 핵심 용어 + 스키마 칸 이름 (바로 사용)<br>`reference`: 무역실무 관련 기존 용어집 항목<br>`code_table`: 국가·통화·코드표<br>`low`: 관련성이 낮지만 보관 (WTO·반덤핑·금융·법률 등) |
| `category` | `schema_field`(스키마 칸 이름), `field_label`(문서 라벨), `payment_term`, `incoterms`, `country` 등 |
| `fields` | 이 용어를 찾을 추출 JSON 칸 (스키마 v0.2 경로, `*`는 아무 칸) |
| `schema_field` | 문서 라벨 항목이 가리키는 스키마 칸 (예: `Bill To` → `parties.bill_to`, `Customer ID` → `other_fields.customer_id`) |
| `schema_value` | 스키마 enum 값과의 연결 (예: `trade.incoterms.rule = FOB`) |
| `values` | 스키마 칸 이름 항목의 enum 값 번역 |
| `match_ok` | 키워드 매칭에 써도 되는지 |
| `match_keys` | 자유 문장(비고·결제 안내)에서 단어 경계로 매칭하는 키 |
| `exact_keys` | 칸 값이나 `other_fields` 키 **전체가** 같을 때만 매칭하는 키. 한 단어 일반어(`Total`, `Bank`)나 2글자 약어(`PO`, `CO`)가 회사명·상품코드에 걸리는 것을 막음 |
| `ko` / `explain` / `definition` | 대표 번역 / 쉬운 설명(core만) / 원 용어집 설명문(reference·low) |
| `flags` | 품질 표시: `no_english_key`, `long_definition`, `outdated_incoterms`, `dated_2013`, `no_korean_name` 등 |

## 사용 방법 (권장)

1. **화면 표 제목**: `schema_field_labels.yaml`에서 칸 경로로 찾는다. `parties.issuer`는 문서 종류마다 이름이 다르다.
2. **값 번역**
   - enum 칸은 `values`에서 찾는다.
   - 국가·통화는 `glossary_all`의 `code_table`에서 코드나 이름으로 찾는다.
   - HS 코드는 `hs_codes.jsonl`에서 찾는다.
3. **텍스트 칸 용어 매칭** (`payment_terms`, `payment_instructions`, `notes`, `instructions`, `other_text`)
   - `tier in (core, reference)`이고 `match_ok`이면서 `fields`에 그 칸이 들어 있는 항목만 쓴다. `core`가 우선이다.
4. **번역이 겹치면 core 번역**을 쓴다. 출처 간 번역 불일치 80건은 `validation_report.md` 13장에 있다.
5. `low`, `trade_qa`는 해설 생성 때 참고하는 근거로만 쓴다.

## 다시 만들기

```bash
pip install pyyaml openpyxl pypdf olefile
python members/hbj/rag_data/glossary/build_glossary.py
```
원천 파일은 `members/hbj/rag_data/raw/`(git 제외, `rag_data/.gitignore`)에 있어야 합니다. 이 폴더는 팀원 PC에 없으므로, 다시 만들려면 한병준에게 받거나 아래 출처에서 내려받아 같은 파일명으로 넣습니다. 출처 URL과 라이선스는 항목마다 `source`에 들어 있습니다.

## 검증 요약 (자세한 내용은 `validation_report.md`)

- **스키마 정합성** (15장)
  - 스키마 v0.2의 칸 82개(회사 칸은 `parties.*`로 묶어 66줄)를 번역표가 빠짐없이 덮는다 (누락 0, 남는 칸 0, 문서 종류 불일치 0).
  - enum 5종의 값도 번역 누락 0이다.
  - 핵심 용어의 `fields`·`schema_field` 경로 오류는 0이다.
- **서버 문서 대비 칸별 적중률** (14장): 96.1%(빈도 가중)다.
  - `payment_terms`, `payment_instructions`, `instructions`는 100%다.
  - `notes`는 70/100종이다. 매칭되지 않은 문장은 정비 요령·인사말처럼 무역 용어가 없는 문장이다.
  - 칸 제한(`fields`)으로 걸러 낸 잘못된 매칭도 함께 기록했다 (예: 비고의 "after the due date"가 칸 이름 '지급 기한'으로 잡히던 261회).
- **참고 용어집 키가 서버 문서에서 잘못 걸린 경우**: 0건이다.
- **스키마 검토 사항** (16장): v0.1 시험에서 빠지던 값은 v0.2에서 모두 반영됐다.
  - 송장 계좌번호 2,536건 (변환기 수정, 7687647), 라우팅 번호 3,548건 (`bank.routing_number`), 발주서 은행 정보 2,530건 (`bank` 공통 칸)
  - 주문일 6,654건 (`other_fields.order_date`), 품목 상세 설명 8,278줄 (`items[].details`)
- **other_fields 정해 둔 키** (12-02): 11-30 팀 확정 B안의 무역 키 12개(notify_party, vessel, voyage_no, lc_number, lc_date, lc_issuing_bank, bl_number, final_destination, sailing_on_or_about, shipping_marks, signed_by, delivery_terms)와 `country_of_origin`의 한국어 표 제목을 넣었다. `signed_by`(서명자)와 `approved_by`(승인자)는 다른 칸이다. `buyer`는 12-03 회의 결정 후 추가한다.
- **원천 데이터 문제**
  - KOTRA 파일: 확장자는 .hwpx지만 실제로는 HWP5다.
  - 무역보험용어집: cp949 인코딩이고 영문 키가 거의 없다.
  - 고비즈 통화정보: 폐지된 통화 66종이 포함돼 있다.
  - 국가 한글명이 외교부와 재단 사이에 14개국에서 다르다. 외교부 명칭을 채택했다.
  - HS 7~9자리 코드 1,142개는 오류가 아니라 중간 분류 제목이다.
- **`explain`과 무역 용어 `ko`는 초안이라 팀 검수가 필요하다.**
