# frontend

React(Vite) 사용자 화면입니다. 담당: **한병준**

화면 모양·동작은 UX 프로토타입 [`members/hbj/ux/prototype_v2/ui_v2.3.html`](../members/hbj/ux/prototype_v2/ui_v2.3.html)을 그대로 옮겼고, 데이터는 백엔드 API([backend/API.md](../backend/API.md))에서 받습니다.

| 화면 | 파일 | 내용 |
| --- | --- | --- |
| 시작·업로드 | `src/screens/Upload.jsx` | 끌어다 놓기·파일 선택, 형식·용량·빈 파일 검사, 서버 상태(`/health`) |
| 처리 중 | `src/screens/Processing.jsx` | 단계 ①~④(`/status`), 원문 이미지 + 형광펜, 찾은 값 표시, 취소 |
| 결과 | `src/screens/Result.jsx` | 원문 이미지 · 확인 필요 · 쉬운 해설 · 거래정보 · 부서별 할 일 · 문서 요약, 복사·인쇄 |
| 오류 | `src/screens/ErrorScreen.jsx` | 판독 불가·문서 종류 아님·여러 페이지·파일 손상·시간 초과·서버 오류, 오류 코드 복사 |

| 그 밖 | 내용 |
| --- | --- |
| `src/api/client.js` | API 호출. 백엔드 단계 → 화면 단계 `STAGES`, 오류 코드 → 화면 오류 `ERROR_MAP` |
| `src/adapters/fromExtraction.js` | 추출 JSON(스키마 v0.2) → 칸 배치. 칸 이름은 스키마 경로 (`totals.total`, `bank.iban` …) |
| `src/adapters/fromResult.js` | 결과 JSON → 화면 데이터: 칸마다 한국어 값·✦ AI 번역·번역 확인 필요, 확인 필요, 용어 밑줄, 해설, 할 일 |
| `src/ui/` | 아이콘, 용어 설명 카드, 복사, 알림, 도움말 |
| `src/styles.css` | `ui_v2.3.html`의 CSS + 맨 아래 React 판 추가분 |
| `src/mocks/` | 스키마 예시 2건, 백엔드 목업 결과 4건 (어댑터 검사용) |
| `scripts/check_adapter.mjs` | 어댑터 검사 `npm run check:adapter` (스키마 칸이 화면에 다 나오는지, 확인 필요·할 일 근거가 칸에 이어지는지) |

## 내 PC에서 실행

```bash
# 1) 백엔드 (저장소 맨 위에서, 모델 없이 목업 모드)
pip install -r backend/requirements.txt
TP_MODE=mock TP_TODAY=2024-10-14 uvicorn app:app --app-dir backend --port 8000

# 2) 화면 (frontend/ 에서)
cp .env.example .env
npm install
npm run dev          # http://localhost:5173
```

- 시연용 문서: `backend/mock/docs/` (정상 송장 · 금액 오류 송장 · 조건 모순 송장 · 발주서). 목업 모드는 파일 이름으로 결과를 고릅니다 ([API.md](../backend/API.md)).
- `npm run build` → `dist/` (정적 파일). 백엔드와 같은 주소에서 내보낼 때는 `VITE_API_PREFIX`로 API 경로를 바꿉니다 (기본 `/api`).

## ws157에서 돌릴 때 (아직 하지 않음 — 요청 받은 뒤)

12.03 읽기 전용 확인: 루트 디스크(`/`, 홈 포함) **4.1G 남음**, `/data` 780G 남음, RAM 55Gi 여유, GPU는 LLM 1차 작업 중, **Node.js 없음**.
그래서 Node·npm 캐시·`node_modules`를 모두 `/data` 아래에 둡니다. 서버 안 파일은 고치지 않고 `git pull`로만 받습니다.

```bash
# 1) Node를 /data의 conda 환경으로 (약 150MB)
/data/dgu/miniconda3/bin/conda create -y -p /data/dgu/miniconda3/envs/tp-web nodejs=20
export NPM_CONFIG_CACHE=/data/dgu/npm-cache
# 2) 받기
cd /data/dgu/DA1_TradePilot_LLM_V1/TradePilot && git pull
# 3) 백엔드 (결과 파일도 /data로)
TP_MODE=mock TP_DATA_DIR=/data/dgu/tp_runs uvicorn app:app --app-dir backend --port 8000
# 4) 화면
cd frontend && /data/dgu/miniconda3/envs/tp-web/bin/npm install && cp .env.example .env && /data/dgu/miniconda3/envs/tp-web/bin/npm run dev
# 5) 내 PC에서 보기: ssh -L 5173:localhost:5173 ws157 → http://localhost:5173
```

## 아직 없는 것

- 원문 위 칸 위치 표시: 추출 결과에 칸 좌표(bbox)가 없어서, 표 칸을 눌러도 원문 위에는 표시하지 않습니다. 처리 중 형광펜 위치도 보통 배치를 따른 근사값입니다.
- 실제 모델 모드(`TP_MODE=model`)로는 아직 화면을 돌려 보지 않았습니다.
