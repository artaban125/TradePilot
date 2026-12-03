"""TradePilot 백엔드 (FastAPI) — 설계서 6장 API.

실행 (저장소 맨 위에서):
    pip install -r backend/requirements.txt
    TP_MODE=mock TP_TODAY=2024-10-14 uvicorn app:app --app-dir backend --port 8000
API 설명: backend/API.md
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from contextlib import asynccontextmanager  # noqa: E402

from fastapi import FastAPI, File, HTTPException, UploadFile  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.responses import FileResponse, JSONResponse  # noqa: E402

import config  # noqa: E402
import extraction  # noqa: E402
import llm  # noqa: E402
import pipeline  # noqa: E402
from errors import PipelineError  # noqa: E402

STATE = {"loading": True, "load_error": None}


@asynccontextmanager
async def lifespan(_app):
    import threading

    def load():
        try:
            pipeline.retriever()          # 용어집·규칙 읽기
            extraction.load_model()       # model 모드: VLM 상주
            llm.load_model()              # model 모드: LLM 상주
        except Exception as e:  # noqa: BLE001
            STATE["load_error"] = f"{type(e).__name__}: {e}"
        finally:
            STATE["loading"] = False

    threading.Thread(target=load, daemon=True).start()
    pipeline.start_worker()
    yield


app = FastAPI(title="TradePilot API", version="0.1", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"])


def _err(e: PipelineError, status=400):
    return JSONResponse({"code": e.code, "detail": e.detail, **e.extra}, status_code=status)


@app.get("/health")
def health():
    ready = not STATE["loading"] and not STATE["load_error"] and extraction.model_ready() and llm.model_ready()
    return {"ready": ready, "loading": STATE["loading"], "mode": config.MODE, "error": STATE["load_error"],
            "today": config.today().isoformat()}


@app.post("/analyze")
async def analyze(file: UploadFile = File(...)):
    if not health()["ready"]:
        return _err(PipelineError("ERR_INTERNAL", "모델을 불러오는 중"), 503)
    data = await file.read()
    try:
        job = pipeline.submit(file.filename or "upload", data)
    except PipelineError as e:
        return _err(e)
    return {"id": job.id, "file_name": job.file_name, "queue_position": job.status()["queue_position"]}


def _job(job_id: str):
    j = pipeline.get(job_id)
    if not j:
        raise HTTPException(404, "작업 없음")
    return j


@app.get("/status/{job_id}")
def status(job_id: str):
    return _job(job_id).status()


@app.get("/result/{job_id}")
def get_result(job_id: str):
    j = _job(job_id)
    if j.stage != "done":
        return JSONResponse({"code": "NOT_READY", "stage": j.stage}, status_code=409)
    return FileResponse(j.result_file, media_type="application/json")


@app.get("/page/{job_id}")
def page(job_id: str):
    j = _job(job_id)
    if not j.page_image or not Path(j.page_image).exists():
        raise HTTPException(404, "원문 이미지 없음")
    return FileResponse(j.page_image, media_type="image/png")


@app.post("/cancel/{job_id}")
def cancel(job_id: str):
    return {"cancelled": pipeline.cancel(job_id)}


@app.delete("/jobs/{job_id}")
def delete(job_id: str):
    return {"deleted": pipeline.delete(job_id)}
