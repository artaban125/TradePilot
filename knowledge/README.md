# knowledge

키워드 기반 RAG의 지식 베이스입니다. 표의 한국어 번역과 해설 지식을 모두 여기서 가져옵니다. 담당: **이규남 · 한병준 (공동)**

> 현재 용어집은 `members/hbj/rag_data/glossary/`에 있습니다. 구성과 사용법은 `members/hbj/rag_data/README.md`를 보세요.

| 파일 | 내용 | 상태 |
| --- | --- | --- |
| `glossary_core.yaml` | 핵심 무역 용어집: 표기(`keys`), 숫자 패턴(`pattern`), 한국어(`ko`), 화면 표기(`display`), 쉬운 설명(`explain`) | 초안 (팀 검수 전) |
| `schema_field_labels.yaml` | 스키마 칸 이름 → 한국어 표 제목 | 초안 (최종 스키마 확정 후 갱신) |
| `glossary_all.jsonl` 등 | 국가·통화·HS 코드표 (자동 생성) | 완료 |
| `doc_types.yaml` | 문서 종류 안내: 받으면 누가 무엇을 하는지 | 예정 |
| `rules.yaml` | 조건별 대응 규칙: 조건 → 설명·할 일·확인 등급·담당 부서 | 예정 |
| `examples.yaml` | 해설 모범 예시 | 예정 |

```yaml
- id: term_net_days
  category: payment_term
  keys: ["Net 30", "Net 30 days"]
  pattern: '\bnet\s*(\d{1,3})(?:\s*days?)?\b'   # 숫자를 잡아 display의 {N}에 넣음
  ko: 외상 지급 기한
  display: "{N}일 이내 지급 (Net {N})"
  explain: 송장을 받은 날부터 정해진 날수 안에 돈을 보내라는 뜻입니다.
  doc_types: [invoice, purchase_order]
  refs: [corpus, ksure]
```
