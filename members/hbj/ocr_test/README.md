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

## 실행
```bash
python -m venv .venv && .venv/Scripts/python -m pip install rapidocr_onnxruntime pymupdf
# data/: 보관함 API(/documents, /documents/{id}/page|original)에서 받은 시연 문서 (git 제외)
.venv/Scripts/python ocr_test.py          # → out/results.json
python -m http.server 5190 --bind 127.0.0.1   # → http://localhost:5190/viewer.html
```
