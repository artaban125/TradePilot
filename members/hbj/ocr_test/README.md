# 사진·스캔 문서 원문 위치 시험 (hbj 12-09)

전자 PDF는 화면(`frontend/src/adapters/pdfBoxes.js`)이 PDF 글자 층에서 추출 값을 찾아 원문 위에 상자를 그린다. 사진·스캔은 글자 층이 없어 못 그린다.
이 시험은 **VLM은 그대로 두고**, OCR(RapidOCR, CPU)로 글자와 위치를 만든 뒤 같은 방식으로 값을 찾는다.

## 결과 (시연 문서, 보관함에 저장된 사진 4·스캔 4, 비교용 전자 PDF 4)

| 문서 | 찾은 칸 | OCR 시간 (이 PC CPU) |
|---|---|---|
| 사진·스캔 8건 | 96.3~100% (평균 97.3%) | 2.6~5.3초 (평균 약 4초) |
| 전자 PDF 4건 (지금 서비스 방식) | 95.2~100% | - |

- 못 찾은 칸은 송장 `totals.subtotal` 하나뿐. VLM이 12571.64로 읽었는데 문서에는 12,814.65라 문서에 그 숫자가 없다 (PDF도 같음).
- OCR은 띄어쓰기를 자주 뺀다(`07Dec2026`, `GBRCentralWarehouse`). 띄어쓰기를 빼고 비교하니 50~78% → 96~100%.
- 두 줄로 나뉜 긴 글(운송사, 요청 사항)은 앞 16자로도 찾게 함. **이 두 가지는 pdfBoxes.js 에는 아직 없음** — 서비스에 넣으면 전자 PDF도 같은 규칙을 쓰는 게 좋다.

## 처리 시간
- OCR은 VLM(문서당 약 10초, GPU)과 **동시에 CPU에서** 돌리면 분석 시간이 늘지 않는다. 또는 결과 화면을 열 때 따로 불러도 된다.
- 서버 CPU 시간은 아직 재지 않음. RapidOCR GPU판(onnxruntime-gpu)은 1초 안쪽으로 알려져 있으나 GPU는 VLM이 쓰고 있어 CPU가 무난.

## hbj 화면 복사본에 넣음 (12-09)
- `members/hbj/frontend/src/adapters/pdfBoxes.js`: PDF 글자 층이 없으면 원문 그림(`/page`)을 `POST /ocr` 로 보내 같은 방식으로 찾음. 띄어쓰기 무시·앞 16자 규칙은 전자 PDF 에도 적용
- `Result.jsx`: 그림 주소를 넘기고, 아래 안내에 "사진·스캔 글자 인식(OCR) n초" 표시
- `vite.config.js`: `/ocr` → `VITE_OCR_URL` (이 PC의 `ocr_server.py`, 포트 5191)
- 띄우기 (이 PC, 팀 서버 백엔드를 15173 터널로 씀):
  1. `ssh -N -L 15173:127.0.0.1:5173 ws157`
  2. `.venv/Scripts/python ocr_server.py` (ocr_test 에서)
  3. `npx vite --host 127.0.0.1 --port 5174` (members/hbj/frontend 에서, `.env`: `VITE_API_BASE_URL=http://127.0.0.1:15173/api`, `VITE_OCR_URL=http://127.0.0.1:5191`)
  4. http://localhost:5174 → 보관함에서 사진·스캔 문서 열기
- 확인: 스캔 송장 24칸(5.6초), 사진 발주서 19칸(4.8초), 전자 PDF 발주서 17칸(OCR 안 씀)
- 인코텀즈 칸: 값이 `{rule, place}` 묶음이라 전에는 찾으러 가지도 않았음(팀 화면도 같음) → 'FOB Busan', 'FOB' 로 찾게 고침
- 처리 시간: 분석 시간은 그대로. **처리 중 화면에 원문 그림이 뜨면 OCR 을 미리 시작**(`prefetchLines`)하고 결과 화면이 그 결과를 씀 → 결과 화면에서 기다림 1ms(시험). 보관함에서 여는 문서는 처리 중 화면이 없어 여는 순간 OCR(2~5초)
- 그림 크기별 OCR (이 PC CPU, 8건 평균): 원본 4.2초 95.7% · 긴 변 1600 4.0초 · 1280 3.6초 · 1024 2.9초 95.2% → 줄여도 큰 이득 없음

## 실행 (시험 스크립트)
```bash
python -m venv .venv && .venv/Scripts/python -m pip install rapidocr_onnxruntime pymupdf
# data/: 보관함 API(/documents, /documents/{id}/page|original)에서 받은 시연 문서 (git 제외)
.venv/Scripts/python ocr_test.py          # → out/results.json
python -m http.server 5190 --bind 127.0.0.1   # → http://localhost:5190/viewer.html
```

## 새 시험 문서 (12-09, `sample_gen/make_samples.py`)
- 가상 회사·값으로 송장 1건(대만 부품사 → 한빛바이크, USD, **CIF Busan**, L/C 60일)과 발주서 1건(호주 소매상 → 한빛바이크, AUD, **FCA Incheon Airport**, 날짜 DD/MM/YYYY)
- 각각 전자 PDF·스캔 JPG·사진 JPG. 출력: `.venv/Scripts/python sample_gen/make_samples.py <폴더>` (사용자 PC 바탕화면 `샘플데이터`에 만들어 둠)
- 시연 허용 목록에 없는 문서라 팀 서버 보관함에는 저장되지 않음 (결과 화면 시험만)
