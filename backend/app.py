"""TradePilot 백엔드 (FastAPI) — 설계서 6장 API.

실행 (저장소 맨 위에서):
    pip install -r backend/requirements.txt
    TP_MODE=mock uvicorn app:app --app-dir backend --port 8000
API 설명: backend/API.md
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from contextlib import asynccontextmanager  # noqa: E402

from fastapi import FastAPI, File, HTTPException, Request, UploadFile  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.responses import FileResponse, JSONResponse  # noqa: E402
from pydantic import BaseModel  # noqa: E402

import archive  # noqa: E402
import config  # noqa: E402
import extraction  # noqa: E402
import llm  # noqa: E402
import mail  # noqa: E402
import ocr  # noqa: E402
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


@app.post("/ocr")
async def ocr_page(request: Request):
    """사진·스캔 원문 그림(PNG·JPG 바이트) → 글자 상자. 화면의 원문 위치 표시용 (API.md)"""
    data = await request.body()
    if not data:
        raise HTTPException(400, "그림이 없어요")
    if len(data) > config.MAX_MB * 1024 * 1024:
        raise HTTPException(413, f"그림이 너무 커요 (최대 {config.MAX_MB:g}MB)")
    from starlette.concurrency import run_in_threadpool
    try:
        return await run_in_threadpool(ocr.read, data)
    except ocr.OcrUnavailable as e:
        raise HTTPException(503, str(e)) from e
    except Exception as e:  # noqa: BLE001  그림이 아니거나 깨진 파일
        raise HTTPException(400, f"글자 인식 실패: {type(e).__name__}") from e


@app.post("/cancel/{job_id}")
def cancel(job_id: str):
    return {"cancelled": pipeline.cancel(job_id)}


@app.delete("/jobs/{job_id}")
def delete(job_id: str):
    return {"deleted": pipeline.delete(job_id)}


# ---------- 문서 보관함 (시연 문서만 저장, backend/src/archive.py) ----------

class CheckBody(BaseModel):
    done: bool


def _doc_or_404(doc_id: str) -> dict:
    d = archive.get_document(doc_id)
    if not d:
        raise HTTPException(404, "문서 없음")
    return d


@app.get("/documents")
def documents():
    return archive.list_documents()


@app.get("/documents/by-job/{job_id}")   # /documents/{doc_id} 보다 먼저 둔다
def document_by_job(job_id: str):
    doc_id = archive.find_by_job(job_id)
    if not doc_id:
        raise HTTPException(404, "문서 없음")   # 시연 문서가 아니거나 아직 저장 전
    return {"id": doc_id}


@app.get("/documents/{doc_id}")
def document(doc_id: str):
    return _doc_or_404(doc_id)


def _doc_file(doc_id: str, kind: str):
    f = archive.file_path(doc_id, kind)
    if not f:
        raise HTTPException(404, "문서 없음")
    return FileResponse(f[0], media_type=f[1])


@app.get("/documents/{doc_id}/page")
def document_page(doc_id: str):
    return _doc_file(doc_id, "page_image")


@app.get("/documents/{doc_id}/original")
def document_original(doc_id: str):
    return _doc_file(doc_id, "original")


@app.patch("/documents/{doc_id}/checklist/{seq}")
def document_check(doc_id: str, seq: int, body: CheckBody):
    r = archive.set_checked(doc_id, seq, body.done)
    if not r:
        raise HTTPException(404, "문서 없음")
    return r


@app.delete("/documents/{doc_id}")
def document_delete(doc_id: str):
    if not archive.delete_document(doc_id):
        raise HTTPException(404, "문서 없음")
    return {"deleted": True}


@app.delete("/documents")
def documents_clear():
    return {"deleted": archive.clear_all()}


@app.get("/tasks")
def tasks():
    return archive.open_tasks()


# ---------- 할 일 → 담당 부서 메일 (12-11, MCP: backend/src/mail.py · mail_server.py) ----------

class DraftBody(BaseModel):
    job_id: str
    seq: int


class SendBody(BaseModel):
    draft_id: int
    subject: str | None = None
    body: str | None = None


def _mail_err(e):
    return JSONResponse({"code": e.code, "detail": e.detail}, status_code=e.status)


@app.post("/mail/draft")
async def mail_draft(b: DraftBody):
    """송금 할 일의 메일 초안을 만든다 (보내지 않음). 사람이 화면에서 확인한 뒤 /mail/send."""
    try:
        return await mail.draft(b.job_id, b.seq)
    except mail.MailError as e:
        return _mail_err(e)


@app.post("/mail/send")
async def mail_send(b: SendBody):
    try:
        return await mail.send(b.draft_id, b.subject, b.body)
    except mail.MailError as e:
        return _mail_err(e)


@app.get("/mail/sent/{job_id}")
async def mail_sent(job_id: str):
    try:
        return {"transport": mail.transport(), "sent": await mail.sent(job_id)}
    except mail.MailError as e:
        return _mail_err(e)
