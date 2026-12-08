# backend

FastAPI 서버와 AI 파이프라인입니다. 담당: **이규남** (VLM 추출 모듈은 **김종호**)

| 파일 | 역할 | WBS | 상태 |
| --- | --- | --- | --- |
| `app.py` | FastAPI 진입점, 업로드 → 결과 JSON 반환 | W-09 | 있음 (12.03) |
| `src/ingest.py` | 입력 처리: PDF → 이미지, 전자 PDF 텍스트 추출 | W-05 | 있음 |
| `src/extraction.py` | VLM(Qwen2.5-VL) 필드 추출 → JSON | W-04, W-05 | 있음 (12.03 서버에서 실행 확인) |
| `src/validation.py` | 날짜·금액 정규화, 품목·세금·총액 검산, 누락 탐지 | W-06 | 있음 (종호 postprocess.py 사용) |
| `src/retrieval.py` | 키워드 기반 RAG: 무역 용어집 매칭, 규칙 조회, 미등록 표현 수집 | W-07 | 있음 |
| `src/translation.py` | LLM 번역: 용어 자리표시 고정 → 번역 → 숫자·용어·부정 표현 검사 → 걸리면 한 번 더 번역 → 용어집 번역 복원 → 말투 정리 | W-08 | 있음 (12.03 서버에서 실행 확인) |
| `src/generation.py` | LLM 해석: 쉬운 해설·부서별 체크리스트 생성. 사실에 없는 숫자나 날짜가 나오면 정해진 틀 문장을 씀 | W-08 | 초안 (프롬프트 개선 남음) |
| `src/evaluation.py` | 필드 F1, 오류 탐지율 등 평가 | W-12 | 없음 |
| `prompts/` | VLM·LLM 프롬프트 (파일명에 버전 표기, 예: `vlm_extract_v1.txt`) | W-05, W-08 | `llm_translate_v1.txt` (VLM은 종호 prompt_s05 s06 사용) |
| `src/config.py` · `src/errors.py` | 설정(환경 변수), 오류 코드 | W-09 | 있음 |
| `src/llm.py` | LLM(A.X 4.0 Light) 4bit 상주·생성. **`AutoTokenizer`를 쓰면 안 됨**(transformers 5에서 숫자가 쪼개져 `10월`이 `1월`로 바뀜) | W-08 | 있음 (12.03 서버에서 실행 확인) |
| `src/pipeline.py` · `src/result.py` | 처리 순서·작업 줄(한 번에 한 건), 화면용 결과 JSON | W-09 | 있음 |
| `mock/` | 목업 모드 결과(`demo_*.json`)와 시연용 PDF(`docs/`) | W-10 | 있음 |

## 실행

**팀 GPU 서버 (12.08부터 Docker로 운영)**: 백엔드(GPU)와 화면(nginx) 컨테이너 2개. 설치·설정·서버 넘기기 전 정리는 [deploy/README.md](deploy/README.md)

```bash
git pull && cd backend/deploy && docker compose up -d --build   # 새 버전 반영 (화면을 고쳤을 때도 이 명령)
docker compose ps                                                # 상태 (backend 가 healthy 면 준비 끝)
docker compose logs -f backend                                   # 로그
```

**내 PC (목업 모드, 모델 없이)**

```bash
pip install -r backend/requirements.txt
TP_MODE=mock uvicorn app:app --app-dir backend --port 8000
```

- `TP_MODE=mock`: 모델 없이 `mock/demo_*.json`으로 결과를 만듭니다 (화면 개발·시연용). 원문 이미지·검산·용어 찾기(RAG)는 실제로 돕니다.
- `TP_MODE=model`: `VLM_MODEL`, `LLM_MODEL` 경로의 모델을 4bit로 불러 둡니다. 확정 모델(12.03): VLM `qwen25vl-ft-v4-full5k-s06-bf16gc-merged`, LLM `A.X-4.0-Light`.
- API·결과 JSON 형식: [API.md](API.md)
- 화면: `frontend/` (React)
