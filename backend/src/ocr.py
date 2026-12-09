"""사진·스캔 원문 위치용 글자 인식 (RapidOCR, CPU).

화면(frontend/src/adapters/pdfBoxes.js)이 글자 층이 없는 사진·스캔의 원문 그림을 보내면
글자 상자를 돌려준다. 화면은 이 상자에서 거래정보 칸 값의 위치를 찾아 원문 위에 표시한다.
분석(VLM·LLM)과는 상관없고 GPU 도 쓰지 않는다. 처음 부를 때 모델을 올린다 (약 1초).
시험 기록: members/hbj/ocr_test (12-09, 시연 8건 96~100%)
"""
from __future__ import annotations

import io
import threading
import time

_ENGINE = None
_LOCK = threading.Lock()        # 한 번에 한 장 (CPU 를 나눠 쓰지 않게)


class OcrUnavailable(RuntimeError):
    pass


def _engine():
    global _ENGINE
    if _ENGINE is None:
        try:
            from rapidocr_onnxruntime import RapidOCR
        except ImportError as e:  # mock 모드 등 OCR 패키지가 없는 환경
            raise OcrUnavailable("글자 인식(rapidocr_onnxruntime)이 설치되지 않았어요") from e
        _ENGINE = RapidOCR()
    return _ENGINE


def read(data: bytes) -> dict:
    """이미지 바이트 → {"ms", "w", "h", "items": [{"str", "x", "y", "w", "h", "score"}]} (좌표는 그림 대비 0~1)"""
    import numpy as np
    from PIL import Image

    img = Image.open(io.BytesIO(data)).convert("RGB")
    W, H = img.size
    with _LOCK:
        eng = _engine()
        t0 = time.perf_counter()
        res, _ = eng(np.array(img))
    ms = round((time.perf_counter() - t0) * 1000)
    items = []
    for quad, text, score in res or []:
        xs, ys = [p[0] for p in quad], [p[1] for p in quad]
        items.append({"str": text, "x": min(xs) / W, "y": min(ys) / H, "w": (max(xs) - min(xs)) / W,
                      "h": (max(ys) - min(ys)) / H, "score": round(float(score), 3)})
    return {"ms": ms, "w": W, "h": H, "items": items}
