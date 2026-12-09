"""OCR 글자 위치 서버 (hbj 시험용, 이 PC에서만).

hbj 화면 복사본(members/hbj/frontend)이 사진·스캔 문서의 원문 위치를 찾을 때 부른다.
  POST /ocr   본문: 이미지(PNG·JPG) 바이트
  → {"ms": OCR 시간, "w": 폭, "h": 높이, "items": [{"str", "x", "y", "w", "h", "score"}]}   좌표는 페이지 대비 비율(0~1)
실제 서비스에 넣을 때는 이 일을 백엔드가 맡는다 (규남 님과 합의 필요).

실행: .venv/Scripts/python ocr_server.py   (포트 5191, 127.0.0.1 에만)
"""
from __future__ import annotations

import io
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np
from PIL import Image
from rapidocr_onnxruntime import RapidOCR

PORT = 5191
ENGINE = RapidOCR()
LOCK = threading.Lock()   # OCR 은 한 번에 한 장


def ocr(data: bytes) -> dict:
    img = Image.open(io.BytesIO(data)).convert("RGB")
    W, H = img.size
    t0 = time.perf_counter()
    with LOCK:
        res, _ = ENGINE(np.array(img))
    ms = round((time.perf_counter() - t0) * 1000)
    items = []
    for quad, text, score in res or []:
        xs, ys = [p[0] for p in quad], [p[1] for p in quad]
        items.append({"str": text, "x": min(xs) / W, "y": min(ys) / H, "w": (max(xs) - min(xs)) / W,
                      "h": (max(ys) - min(ys)) / H, "score": round(float(score), 3)})
    return {"ms": ms, "w": W, "h": H, "items": items}


class H(BaseHTTPRequestHandler):
    def _send(self, code: int, body: dict):
        b = json.dumps(body, ensure_ascii=False).encode("utf8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        self._send(200, {"ok": True, "engine": "RapidOCR (CPU)"})

    def do_POST(self):
        if self.path.rstrip("/") not in ("/ocr", ""):
            return self._send(404, {"detail": "없는 주소"})
        n = int(self.headers.get("Content-Length") or 0)
        try:
            out = ocr(self.rfile.read(n))
        except Exception as e:  # 그림이 아니거나 깨진 파일
            return self._send(400, {"detail": f"OCR 실패: {e}"})
        print(f"OCR {out['ms']} ms · 글자 상자 {len(out['items'])}개 · {out['w']}x{out['h']}", flush=True)
        self._send(200, out)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    ENGINE(np.zeros((64, 64, 3), np.uint8))   # 모델 미리 올리기
    print(f"OCR 서버: http://127.0.0.1:{PORT}/ocr", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
