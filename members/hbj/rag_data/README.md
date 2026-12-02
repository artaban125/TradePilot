# rag_data — 키워드 RAG 용어집 (W-07)

작성: 한병준 / 2026.11.30 / 기준 스키마: `schemas/` v0.2 (12-02 반영)

**이 폴더만 보면 됩니다. 아래 순서로 읽어 주세요.**

| 순서 | 파일 | 누가 | 무엇을 |
| --- | --- | --- | --- |
| 1 | [`RAG_데이터_점검.md`](RAG_데이터_점검.md) | 전원 (5분) | 기존 용어집이 왜 부족했고, 어떤 데이터를 받아 어떻게 만들었는지 |
| 2 | [`glossary/README.md`](glossary/README.md) | 전원 | 파일 구성과 추출 JSON 스키마 칸과의 연결, 사용 방법 |
| 3 | [`glossary/glossary_core.yaml`](glossary/glossary_core.yaml) | 이규남·한병준 | **검수 대상**: 핵심 용어 233개의 번역(`ko`)과 쉬운 설명(`explain`) |
| 4 | [`glossary/schema_field_labels.yaml`](glossary/schema_field_labels.yaml) | 전원 (특히 W-02 스키마 확정 때) | 스키마 칸 → 화면 표 제목 한국어 번역표 |
| 참고 | [`glossary/validation_report.md`](glossary/validation_report.md) 16장 | 김종호·이규남 | v0.1에서 빠지던 값과 v0.2 반영 여부 |
| 참고 | [`knlee_additions_반영결과.md`](knlee_additions_반영결과.md) | 이규남 | `glossary_additions.yaml` 선별 반영 결과와 이유 |

## 읽지 않아도 되는 파일

- `glossary/*.jsonl`: 코드가 읽는 데이터 파일
- `glossary/build_glossary.py`: 위 파일들을 다시 만드는 스크립트

## 폴더 구조

```
rag_data/
├─ README.md                    ← 지금 이 파일
├─ RAG_데이터_점검.md            ← 1. 배경·데이터 선정 이유
├─ knlee_additions_반영결과.md   ← 이규남 추가안 반영 기록
└─ glossary/
   ├─ README.md                 ← 2. 사용법
   ├─ glossary_core.yaml        ← 3. 검수 대상 (핵심 용어)
   ├─ schema_field_labels.yaml  ← 4. 스키마 칸 번역표
   ├─ validation_report.md      ← 검증 결과 (자동 생성)
   ├─ glossary_all.jsonl        ← 통합 용어집 8,922개 (자동 생성)
   ├─ hs_codes.jsonl            ← HS부호 12,469개 (자동 생성)
   ├─ trade_qa.jsonl            ← KOTRA 질의응답 291건 (자동 생성)
   └─ build_glossary.py         ← 재생성 스크립트
```
