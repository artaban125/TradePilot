# 한병준 — LLM · Frontend · PM

> **팀원 필독 (12.03)** — LLM 2차(쉬운 해설) 출력은 **3~4문단, 문단 사이 빈 줄(`\n\n`)**로 내 주세요. 화면이 빈 줄 기준으로 문단을 나눕니다.
> 규칙 전체: [ux/LLM_출력규칙.md](ux/LLM_출력규칙.md) · 최신 화면: [ux/prototype_v2/ui_v2.3.html](ux/prototype_v2/ui_v2.3.html) (M 디자인, 버전별 html은 `ui_v2.x.html`)
>
> **팀원 필독 (12.04)**: 문서 보관함(분석한 문서 저장, 체크리스트의 한 일·안 한 일 저장) 설계와 **DB 스키마 제안**을 [ux/문서보관함_설계.md](ux/문서보관함_설계.md)에 정리했습니다.
> 화면은 `members/hbj/frontend/` 복사본에서만 만들었고, 저장은 아직 브라우저(IndexedDB)에 임시로 합니다. 서버 DB와 API는 이 문서 7절의 정할 것을 보고 같이 정해 주세요(특히 백엔드 담당 이규남 님).

개인 실험 공간입니다. 노트북, 실험 스크립트, 메모를 자유롭게 둡니다.
검증된 코드는 `backend/`, `frontend/` 등 본 폴더로 옮깁니다.

## 작업 기록
| 날짜 | 작업 | 결과 |
| --- | --- | --- |
| 11.29 | agent/MCP 구조 전환 검토 | `TradePilot_agent_MCP_검토.txt` |
| 11.30 | RAG 용어집 데이터 점검·다운로드 (W-07) | `rag_data/RAG_데이터_점검.md` |
| 11.30 | 통합 용어집 생성, 추출 JSON 스키마 v0.1 반영 (W-07) | `rag_data/glossary/` (핵심 205개, 스키마 칸 번역표 63칸, 전체 8,894개) |
| 11.30 | 이규남 추가안 선별 반영 (W-07) | 핵심 233개, `rag_data/knlee_additions_반영결과.md` |
| 11.30 | 용어집 원천 데이터 hbj 폴더로 이동 (W-07) | `rag_data/raw/` (git 제외) |
| 11.30 | 팀원 보고서 검토 (김종호 VLM 보고서 3건·후처리기 보고서, 이규남 후처리기 검토 의견) | 무역 칸 누락은 프롬프트로 해결되지 않음 → 무역 데이터 필요 |
| 11.30 | 공개 무역 문서 데이터 탐색 (AI Hub, DocILE, FATURA, RVL-CDIP, ovrseas, DevLCodes 3-way) | 송장은 AI Hub 상업송장 채택, 무역 발주서는 공개 데이터 없음 |
| 11.30 | AI Hub 상업송장 데이터 확인, 평가셋 제안서 작성 (W-03) | 양식 기반 합성 송장(무역 칸 포함), 칸 위치로 정답 자동 생성 가능 확인 |
| 11.30 | AI Hub 상업송장 ws157 서버 이전 (W-03, 이규남 지시문 2절) | zip 15개, sha256 15/15, 이미지·라벨 2,604쌍 → 서버 `data/aihub_commercial_invoice/` (처음 위치 `/data/dgu/aihub_ocr_logistics/`에서 이규남이 이동) |
| 11.30 | AI Hub 상업송장 양식 분류·분할 (W-03, 지시문 3절) | `aihub_split/split_commercial_invoice.py` · 양식 5종 + 기타 68건 · train 1,232 / dev 411 / test 410 / test_unseen 551 |
| 11.30 | AI Hub 상업송장 스키마 v0.2 정답 자동 생성 (W-03, 지시문 4절 1번) | `aihub_split/build_gold_v02.py` · 2,536건 · `validate_json` 전부 통과 · 검수 필요 24건 |
| 11.30 | AI Hub 상업송장 작업 결과 보고서 작성 (W-03) | 서버 `TRANSFER_REPORT.md`·`SPLIT_REPORT.md`·`GOLD_REPORT.md`, 팀 공유 결과보고 |
| 11.30 | 이규남 정답 생성기 검토 의견 반영 (W-03) | 서버 경로 `data/aihub_commercial_invoice`로 변경 반영 · T2 결제 방식↔인도 조건 뒤바뀜 수정(2020 이전 조건 180건) · T3 인코텀즈 null 정상 확인(컨테이너 조건) · other_fields 날짜 원문 유지 · `arithmetic_consistent` 표시 추가 |
| 11.30 | AI Hub 정답 생성기 보강 (W-03) | 검수 필요 24건 → 2건(라벨 자체 누락) · 바뀐 15건 모두 기존 오류 수정 · 이규남 검토반영 결과보고 작성 |
| 11.30 | AI Hub 학습·평가 목록 변환 (W-03) | `aihub_split/build_ft_jsonl.py` · train 1,231 / val(dev) 411 / test 409 / test_unseen 483 · `train_qlora.py` 형식(mode=scan), 이미지 로더 확인 |
| 11.30 | other_fields 키 확정(B안) 반영 (W-03) | T2·T3 `vessel_voyage` → `vessel` + `voyage_no` (1,034건, 실패 0) · validate 2,536/2,536 · 남은 불일치: `buyers_ref`(T3) / `buyer_reference`(T4) |
| 11.30 | AI Hub 라벨 글자 ↔ 이미지 대조 시험 (W-03) | OCR(RapidOCR) 1차 대조 + 불일치 직접 판정, 120장·단어 9,742개 · 본 양식 T1~T5 라벨 글자 오류 0건 · misc(실제 스캔)는 라벨 오류 6건·구두점 누락 4건 · OCR 정확도 문제로 전체 실행 중단, 표본 직접 판정안(14%) 제안 → 이규남 자동 전수 검사로 대체 |
| 11.30 | AI Hub 정답 도시·통화·서명자 수정 (W-03, 이규남 수정 지시문) | city 모두 null · country는 주소 끝 나라 이름(못 찾음 1곳) · T4 통화 정식 칸 474건 · T5 직함 분리 160건 · audit 제외 반영 → test 408 / test_unseen 482 · validate 2,536/2,536 |
| 12.03 | UX·UI 확정: 결과 화면 재배치(3단), 디자인 시안 7종 비교 → **M안(색 액자 창) 최종** | `ux/prototype_v2/ui_v2.2.html`(옛 final.html), `ux/prototype_v2/design_compare.html`, `ux/TASK_UXUI.md` |
| 12.03 | LLM 출력 규칙(쉬운 해설 문단) 작성 | `ux/LLM_출력규칙.md` |
| 12.03 | 화면 v2.3: 시작·처리 중·오류 화면 보강, 값 복사·인쇄·할 일 복사. html 버전 이름 정리(`ui_v2.1~2.3.html`) | `ux/prototype_v2/ui_v2.3.html`, `ux/TradePilot_UX정의서.md` v0.4 |
| 12.03 | 백엔드(FastAPI, 목업 모드)·React 화면을 설계서 위치에 만듦, UI ↔ 스키마 대조 | `../../backend/`(API.md), `../../frontend/`, `ux/UI_스키마_대조.md` |
| 12.03 | 백엔드·화면 작업 기록 정리 (한 일, 검증, 서버 모델 확인, 남은 일) | `작업기록_1203_백엔드_프론트.md` |
| 12.04 | 화면 작업용 복사본을 만들고 결과 화면을 개편했다. 원문 크게 + 탭 3개, 폭 조절, 체크리스트 한 목록, 원문 위 칸 위치 표시, 통합화면 수정 8~11번. `frontend/`에 반영했다(e2d184e) | `frontend/`(복사본), `ux/문서보관함_설계.md` 9절(변경 기록) |
| 12.04 | 문서 보관함: 요건, 화면 설계, **DB 스키마(SQL)**, API 제안을 썼다. 복사본에 상단 메뉴 3개, 보관함 페이지, 자동 저장, 체크 기록을 구현했다(브라우저 임시 저장, `frontend/`에는 아직 반영하지 않음) | `ux/문서보관함_설계.md`, `frontend/src/screens/Archive.jsx`, `frontend/src/store/archive.js` |
| 12.04 | 후처리기 작업용 복사본: 김종호 님 `vlm_test/scripts`·`eval_v4` 중 1~5번 작업(JSON 복구, 소계 검산, payment_method, 요청 사항, 역할 바뀜)에 필요한 파일을 0f67c21 기준으로 같은 폴더 깊이에 복사했다. 복사본에서 고치고 dev 554+100건 재채점 뒤 바뀐 부분만 원본에 반영한다. 백엔드는 원본을 불러 쓴다. 시험 `test_postprocess.py` 21/21 통과 | `vlm_post/` |
| 12.04 | 12-07 작업지시 할 일 1·2: VLM 출력 JSON 복구 `repair_json`(실제 사례 복구, 정상 653건 그대로, pred=null 65건 중 18건), R-10 소계 검산이 gross 를 봄(정답 잘못된 경고 11→0, 점수 변화 없음). ws157 CPU 재채점 | `vlm_post/작업결과_할일1-5_한병준.md`, `vlm_post/scripts/repair_json.py` |
| 12.04 | 12-07 작업지시 할 일 3~5: payment_method 는 정답에도 값을 넣는 쪽 제안(T4 환각률 3.4→0.1%, 김종호 님과 확정 전, 정답 빌더 한 줄), R-23 발주서 요청 사항 notes→instructions(시연 발주서 PDF 1건, 평가·정답 0건), R-24 발행처·공급사 바뀜(처음 보는 양식 P03 당사자 58.0→87.0%, 목표 범위 96.9→98.4%, dev 변화 없음). 시험 24/24 | `vlm_post/작업결과_할일1-5_한병준.md`, `vlm_post/scripts/postprocess.py`, `aihub_split/build_gold_v02.py` |
| 12.04 | 12-07 작업지시 할 일 6(김종호 님 대신): 스캔·사진 시연 문서에서 틀린 칸 원인을 GPU 실험(시연 4건 × 입력 10가지)으로 찾음. 흑백·해상도·글자 힌트 탓이 아니라 스캔 잡음·JPEG 에 모델이 흔들림, 'Latest Shipment' 는 학습에 없던 라벨. 흰 배경 전처리(스캔 90건 98.4→98.3%)·프롬프트 한 줄(100건 98.4→97.8%) 모두 점수를 깎아 안 씀. 시연은 PDF·송장 사진으로 | `vlm_post/작업결과_할일1-5_한병준.md` 6절, `vlm_post/scan6/` |
| 12.07 | 문서 보관함 서버 구현: 백엔드 SQLite 보관함·API 9개(분석 끝나면 시연 문서만 자동 저장, 실패해도 분석은 그대로), 화면을 서버 저장으로 바꾸고 `frontend/`에 반영, 숨은 관리자 콘솔. 시험 112개 통과 | `../../backend/src/archive.py`, `../../tests/test_archive.py`, `ux/문서보관함_TASK_1207.md`, `ux/문서보관함_설계.md` |
