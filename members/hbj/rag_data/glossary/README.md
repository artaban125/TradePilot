# TradePilot 용어집 (통합본 v0.1)

작성: 한병준 / 2026.11.30 / 관련 작업: W-07 키워드 기반 RAG
배경과 데이터 선정 이유: [`../RAG_데이터_점검.md`](../RAG_데이터_점검.md)

## 파일

| 파일 | 형식을 고른 이유 | 내용 | 규모 |
| --- | --- | --- | --- |
| `glossary_core.yaml` | YAML: 사람이 직접 고치는 파일 (설계서 2.2 형식) | **핵심 용어집**. 서버 문서에 실제로 나오는 표현 + 무역 핵심 용어. 대표 번역(`ko`)과 쉬운 설명(`explain`) 포함 | 205개 |
| `glossary_all.jsonl` | JSONL: 자동 생성, 크고 한 줄에 한 항목 | 핵심 + 기존 용어집 4종 + 국가·통화·EN16931 코드표를 **한 스키마로 통합** | 8,818개 |
| `hs_codes.jsonl` | JSONL | 관세청 HS부호 2026 (용량이 커서 분리) | 12,469개 |
| `trade_qa.jsonl` | JSONL | KOTRA 무역투자 질의응답 (용어가 아니라 해설 문체·지식 참고용) | 291건 |
| `validation_report.md` | 자동 생성 | 원천별 정합성 검증 결과 + 서버 문서 대비 적중률 | |
| `build_glossary.py` | | 위 파일을 다시 만드는 스크립트 | |

## 통합한 원천 (12종)

- **기존 보유 5종** (포털 최신본과 MD5가 같은 것을 확인)
  - 무역위원회 단어사전
  - 무역보험용어집
  - KOTRA 국제비즈니스 용어정리 (2개는 같은 파일)
  - 통상관련 용어집 PDF(2013)
- **새로 받은 7종**
  - 외교부 국가코드, 국제교류재단 국가코드, 고비즈 통화정보
  - EN16931 코드 목록 v18, Peppol UNCL4461 (대조용)
  - 관세청 HS부호, KOTRA 무역투자 Q&A
- **서버 문서 데이터** `tradepilot_ft_v2`에서 뽑은 실제 표현 (검증 기준)

원본 파일은 `data/glossary_raw/`(git 제외)에 있습니다. 출처 URL과 라이선스는 항목마다 `source`에 들어 있습니다.

## 항목 스키마 (`glossary_all.jsonl`)

```json
{"id": "inco_fob", "tier": "core", "category": "incoterms", "status": "trade",
 "keys": ["FOB", "Free on Board"], "match_keys": ["FOB", "Free on Board"], "exact_keys": [],
 "pattern": null, "ko": "본선인도(FOB)", "display": "본선인도 (FOB {PLACE})",
 "explain": "판매자가 수출항에서 배에 물건을 실으면 끝입니다…", "definition": null,
 "refs": ["motie", "ksure", "kotra"], "match_ok": true, "flags": [], "source": {"dataset": "core", "...": "..."}}
```

| 칸 | 의미 |
| --- | --- |
| `tier` | `core` 핵심(바로 사용) / `reference` 무역실무 관련 기존 용어집 항목 / `code_table` 국가·통화·코드표 / `low` 관련성이 낮지만 보관 (WTO·반덤핑·금융·법률 등) |
| `match_ok` | 키워드 매칭에 써도 되는지 |
| `match_keys` | 자유 문장(비고·결제 안내)에서 단어 경계로 매칭하는 키 |
| `exact_keys` | 칸 이름이나 칸 값 **전체가** 이 키와 같을 때만 매칭하는 키. 한 단어 일반어(`Total`, `Bank`)나 2글자 약어(`PO`, `CO`)가 회사명·상품코드에 잘못 걸리는 것을 막음 |
| `ko` / `explain` / `definition` | 대표 번역 / 쉬운 설명(core만) / 원 용어집 설명문(reference·low) |
| `flags` | 품질 표시: `no_english_key`, `long_definition`, `outdated_incoterms`, `dated_2013`, `no_korean_name` 등 |

## 사용 방법 (권장)

1. 키워드 RAG는 `tier in (core, reference)`이고 `match_ok`인 항목만 메모리에 올린다. `core`가 우선이다.
2. 같은 키가 여러 항목에 걸리면 **core 번역을 쓴다** (출처 간 번역 불일치 69건은 `validation_report.md` 13장 참고).
3. 국가명·통화는 `code_table`에서 코드로 찾아 `ko`로 바꾼다.
4. `low`, `hs_codes`, `trade_qa`는 해설 생성 때 참고하는 근거로만 쓴다.

## 다시 만들기

```bash
pip install pyyaml openpyxl pypdf olefile
python members/hbj/rag_data/glossary/build_glossary.py
```

## 검증 요약 (자세한 내용은 `validation_report.md`)

- 서버 문서 데이터 대비 핵심 용어집 적중률은 **96.3%**(빈도 가중)다.
  - 결제조건·결제 안내·발주서 지시문은 100%다.
  - 비고는 72/100종이다. 매칭되지 않은 28종은 정비 요령·인사말처럼 무역 용어가 없는 문장이다.
- 참고 용어집 키가 서버 문서에서 잘못 걸린 경우는 0건이다. 처음 5건(`CO`, `TT`, `Federal` 등)이 있었는데 키 분리로 해결했다.
- 원천 데이터에서 찾은 문제와 처리
  - KOTRA 파일: 확장자는 .hwpx지만 실제로는 HWP5다. 별도 파서로 602개를 추출했다.
  - 무역보험용어집: cp949 인코딩이고, 2,056개 중 1,956개에 영문 키가 없다.
  - 고비즈 통화정보: 폐지된 통화 66종이 포함돼 있다.
  - 외교부와 국제교류재단의 국가 한글명이 14개국에서 다르다. 외교부 명칭을 채택했다.
  - HS부호: 7~9자리 코드 1,142개는 오류가 아니라 중간 분류 제목이다. '기타' 3,174건에는 상위 분류 이름을 문맥으로 붙였다.
- **`explain`과 무역 용어 `ko`는 초안이라 팀 검수가 필요하다.**
