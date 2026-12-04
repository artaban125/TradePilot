# members/hbj/frontend — 작업용 복사본

`members/hbj/frontend/`는 팀 폴더 `frontend/`를 복사한 작업용 사본이다. 여기서 고치고 확인한 뒤 문제가 없으면 `frontend/`에 반영한다.

## 기준

| 항목 | 값 |
| --- | --- |
| 복사한 날 | 2026-12-04 |
| 기준 커밋 | `c64b296` (`frontend/`를 마지막으로 바꾼 커밋은 `3a42eaa`). 12-04에 아래 변경을 모두 `frontend/`에 반영했다. 다음 기준은 그 반영 커밋이다 |
| 복사 범위 | git이 추적하는 `frontend/` 파일 26개. `node_modules`, `dist`, `.env`는 빠짐 |

복사본 안의 `README.md`는 원본과 같게 둔다. 12-04 반영 때 원본 README를 고친 뒤 복사본에도 그대로 옮겼다.

## 실행

```bash
cd members/hbj/frontend
cp .env.example .env      # ws157에서는 VITE_PORT=5174로 바꾼다 (5173은 팀 화면이 사용 중)
npm install
npm run dev
```

## 반영 순서

1. `frontend/`가 기준 커밋 뒤로 바뀌었는지 확인한다.
   ```bash
   git log --oneline c64b296..HEAD -- frontend
   ```
   바뀐 것이 있으면 그 변경을 먼저 이 복사본에 합친다.
2. 내가 바꾼 부분만 확인한다.
   ```bash
   git diff --no-index frontend members/hbj/frontend
   ```
3. 팀에 알린 뒤, 바뀐 부분만 `frontend/`에 옮긴다. 통째로 덮어쓰지 않는다.
4. 반영이 끝나면 이 표의 기준 커밋을 새로 적거나, 복사본을 지운다.

## 바꾼 것 (반영할 때 이 목록을 보고 옮긴다)

| 날짜 | 내용 | 파일 |
| --- | --- | --- |
| 12-04 | '부서별 할 일'을 '체크리스트'로 이름을 바꾸고, 부서 구분 없이 한 목록으로 만들었다. 백엔드의 `dept` 값은 받기만 하고 쓰지 않는다. | `adapters/fromResult.js`, `adapters/fromExtraction.js`, `screens/Result.jsx`, `Processing.jsx`, `Upload.jsx`, `scripts/check_adapter.mjs` |
| 12-04 | 결과 화면을 '원문 크게 보기' 배치 하나로 바꿨다. 왼쪽은 원문, 오른쪽은 금액·기한, 확인 필요, 탭 3개(쉬운 해설·거래정보·체크리스트)다. 작게 보기와 오른쪽 요약 패널은 없앴다. | `screens/Result.jsx`, `styles.css` |
| 12-04 | 원문과 결과 사이 경계를 끌어서 폭을 바꾼다. 두 번 누르면 반반으로 돌아가고, 키보드 ←/→로도 움직인다. 폭은 브라우저에 기억된다. 1100px보다 좁은 창에서는 위아래로 쌓인다. | `screens/Result.jsx`, `styles.css` |
| 12-04 | 거래정보 칸에 마우스를 올리면 원문의 같은 위치가 밝아진다(반대 방향도 된다). 백엔드에 좌표가 없어서, 브라우저가 올린 PDF의 글자 위치를 pdf.js로 읽어 값을 찾는다. 이미지 파일과 스캔 PDF는 지원하지 않는다. **새 패키지 `pdfjs-dist`** | `adapters/pdfBoxes.js`(새 파일), `screens/Result.jsx`, `App.jsx`, `package.json`, `package-lock.json` |
| 12-04 | 이규남 「통합화면 수정할 내용」(12-03) 8번: 결제 방식 칸이 비어 있어도 지급 안내 글에 방식(Method, Transfer 등)이 있으면 "결제 방식: 문서에 없음"을 숨긴다. | `adapters/fromExtraction.js` |
| 12-04 | 같은 문서 9번: 체크리스트 머리의 "AI 작성"을 "규칙 기반"으로 바꿨다. 항목에 `source: "llm"`이 오면 그 항목에만 ✦를 붙인다. | `adapters/fromResult.js`, `screens/Result.jsx` |
| 12-04 | 같은 문서 10번: 근거의 묶음 경로(`bank`, `parties`, `trade` …)를 한국어 이름(송금 계좌, 거래 당사자 …)으로 바꾸고, 그 아래 첫 칸으로 잇는다. | `adapters/fromResult.js` |
| 12-04 | 같은 문서 11번: 거래정보 위쪽에 두 번 나오던 "표시 없는 칸은 …" 안내 중 제목 옆 것을 지웠다. | `screens/Result.jsx` |

**12-04 반영**: 위 변경을 모두 `frontend/`에 옮겼다. 이 날짜에는 팀원 변경이 없어 파일을 그대로 복사했다. README의 결과 화면 설명, 새 파일, 아직 없는 것도 고쳤다. 확인은 내 PC 목업 모드에서 시연 문서 4건으로 했다.
