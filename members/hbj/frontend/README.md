# frontend

React(Vite) 사용자 화면입니다. 담당: **한병준**

화면 모양·동작은 UX 프로토타입 [`members/hbj/ux/prototype_v2/ui_v2.3.html`](../members/hbj/ux/prototype_v2/ui_v2.3.html)을 그대로 옮겼고, 데이터는 백엔드 API([backend/API.md](../backend/API.md))에서 받습니다.

| 화면 | 파일 | 내용 |
| --- | --- | --- |
| 시작·업로드 | `src/screens/Upload.jsx` | 끌어다 놓기·파일 선택, 형식·용량·빈 파일 검사, 서버 상태(`/health`) |
| 처리 중 | `src/screens/Processing.jsx` | 단계 ①~④(`/status`), 원문 이미지 + 형광펜, 찾은 값 표시, 취소 |
| 결과 | `src/screens/Result.jsx` | 왼쪽 원문(확대·축소, 칸 위치 표시) ↔ 오른쪽 금액·기한 · 확인 필요 · 탭(쉬운 해설 · 거래정보 · 할 일·확인). 가운데 경계를 끌어 폭 조절(두 번 누르면 반반), 복사·인쇄 |
| 오류 | `src/screens/ErrorScreen.jsx` | 판독 불가·문서 종류 아님·여러 페이지·파일 손상·시간 초과·서버 오류, 오류 코드 복사 |

| 그 밖 | 내용 |
| --- | --- |
| `src/api/client.js` | API 호출. 백엔드 단계 → 화면 단계 `STAGES`, 오류 코드 → 화면 오류 `ERROR_MAP` |
| `src/adapters/fromExtraction.js` | 추출 JSON(스키마 v0.2) → 칸 배치. 칸 이름은 스키마 경로 (`totals.total`, `bank.iban` …) |
| `src/adapters/fromResult.js` | 결과 JSON → 화면 데이터: 칸마다 한국어 값·✦ AI 번역·번역 확인 필요, 확인 필요, 용어 밑줄, 해설, 체크리스트(12-10부터 할 일만 — 백엔드 `type`이 check인 확인 문장은 예전 결과에서도 거름. 항목마다 출처 꼬리표) |
| `src/adapters/pdfBoxes.js` | 원문 위 칸 위치: 올린 PDF의 글자 위치를 브라우저에서 pdf.js(`pdfjs-dist`)로 읽어 추출 값과 맞춘다. 이미지·스캔 PDF는 지원 안 함 |
| `src/screens/Archive.jsx` · `src/store/archive.js` | 문서 보관함(12-07): 문서 목록·남은 할 일. **저장은 백엔드**(SQLite, `backend/API.md` '문서 보관함')가 하고 시연 문서만 저장한다. 화면은 API만 부른다 |
| `src/ui/` | 아이콘, 용어 설명 카드, 복사, 알림, 도움말, `AdminConsole.jsx`(오른쪽 아래 투명 버튼을 누르면 나오는 시연용 관리자 콘솔) |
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

- 시연용 문서: `backend/mock/docs/2026/` (정상 송장 · 금액 오류 송장 · 조건 모순 송장 · 발주서). 목업 모드는 파일 이름으로 결과를 고릅니다 ([API.md](../backend/API.md)).
- `npm run build` → `dist/` (정적 파일). 백엔드와 같은 주소에서 내보낼 때는 `VITE_API_PREFIX`로 API 경로를 바꿉니다 (기본 `/api`).

## 팀 GPU 서버 (12.08부터 Docker)

서버에서는 화면이 vite 개발 서버가 아니라 **빌드한 정적 파일(nginx 컨테이너)**로 나갑니다. 그래서 `frontend/`를 고친 뒤에는 `git pull`만으로는 반영되지 않고, 다시 빌드해야 합니다. 설치·설정·되돌리기는 [backend/deploy/README.md](../backend/deploy/README.md).

```bash
git pull && cd backend/deploy && docker compose up -d --build   # 화면을 고쳤을 때도 이 명령
docker compose ps                                                # backend 가 healthy 면 준비 끝
```

- 내 PC에서 보기: `ssh -N -L 15173:127.0.0.1:5173 <서버>` → http://localhost:15173 (서버 5173 포트는 nginx 컨테이너)
- 빌드 과정: `Dockerfile.web`이 `frontend/`를 `npm ci` → `vite build` 하고 nginx가 `/api/…`를 백엔드로 넘깁니다 (`vite.config.js` proxy와 같은 규칙). `frontend/` 파일은 고치지 않습니다.
- 서버 주소·경로·`.env`는 커밋하지 않습니다 (공개 저장소).

## 아직 없는 것

- 이미지·스캔 문서의 원문 위 칸 위치 표시: 추출 결과에 칸 좌표(bbox)가 없어서, 글자 층이 있는 PDF만 브라우저에서 위치를 찾습니다. 처리 중 형광펜 위치도 보통 배치를 따른 근사값입니다.
