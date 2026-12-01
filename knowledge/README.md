# knowledge

키워드 기반 RAG의 지식 베이스입니다. 표의 한국어 번역과 해설 지식을 모두 여기서 가져옵니다. 담당: **이규남 · 한병준 (공동)**

> 현재 용어집은 `members/hbj/rag_data/glossary/`에 있습니다. 구성과 사용법은 `members/hbj/rag_data/README.md`를 보세요.
> 스키마 확정(W-02) 후 검수를 마친 파일을 이 폴더(`knowledge/`)로 옮깁니다. 아직 없는 파일(`doc_types`·`rules`·`examples`)도 이 폴더에 만듭니다.

| 파일 | 내용 | 규모 | 상태 |
| --- | --- | --- | --- |
| `glossary_core.yaml` | 핵심 무역 용어집: 표기(`keys`), 숫자 패턴(`pattern`), 한국어(`ko`), 화면 표기(`display`), 쉬운 설명(`explain`), 찾을 칸(`fields`) | 233개 | 초안 (팀 검수 전) |
| `schema_field_labels.yaml` | 스키마 칸 이름 → 한국어 표 제목, enum 값·`other_fields` 키 번역 | 63칸 + 키 13개 | 초안 |
| `glossary_all.jsonl` | 통합 용어집: 핵심 용어 + 스키마 칸 이름 + 기존 용어집 4종 + 국가·통화·EN16931 코드표 | 8,922개 | 자동 생성 |
| `hs_codes.jsonl` | 관세청 HS부호 2026 (`items[].hs_code` 조회용) | 12,469개 | 자동 생성 |
| `trade_qa.jsonl` | KOTRA 무역투자 질의응답 (해설 문체·지식 참고용) | 291건 | 자동 생성 |
| `doc_types.yaml` | 문서 종류 안내: 받으면 누가 무엇을 하는지 | 3~5개 | 예정 |
| `rules.yaml` | 조건별 대응 규칙: 조건 → 설명·할 일·확인 등급·담당 부서 | 40~60개 | 예정 |
| `examples.yaml` | 해설 모범 예시 | 10~20개 | 예정 |

**스키마 버전 주의**: 위 용어집은 추출 JSON 스키마 **v0.1** 기준입니다. VLM 학습은 v0.2로 진행 중이므로 v0.2 반영이 필요합니다. 특히 `other_fields` 정해 둔 키 12개(notify_party, vessel, voyage_no, lc_number, lc_date, lc_issuing_bank, bl_number, final_destination, sailing_on_or_about, shipping_marks, signed_by, delivery_terms)가 `schema_field_labels.yaml`에 없습니다.

항목 예시 (`glossary_core.yaml`의 `term_net_days`, `keys`·`explain`은 일부 줄임):

```yaml
- id: term_net_days
  category: payment_term
  keys: ["Net 30", "Net 30 days"]          # 실제: Net 15 ~ Net 90 의 9개
  pattern: '\bnet\s*(\d{1,3})(?:\s*days?)?\b'   # 숫자를 잡아 display의 {N}에 넣음
  ko: 외상 지급 기한
  display: "{N}일 이내 지급 (Net {N})"
  explain: 송장을 받은 날부터 정해진 날수 안에 돈을 보내라는 뜻입니다.
  doc_types: [invoice, purchase_order]
  refs: [corpus, ksure]
```
