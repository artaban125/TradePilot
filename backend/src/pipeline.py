"""처리 흐름 (설계서 1장): [1] 입력 → [2] VLM → [3] 검증 → [4] 키워드 RAG → [5] LLM 1차 → [6] LLM 2차 → [7] 결과.

작업은 한 번에 한 건씩 차례로 처리한다 (GPU 하나에 VLM·LLM 상주, 설계서 6장). 상태는 메모리에 둔다(서버를 다시 켜면 사라짐).
"""
from __future__ import annotations

import json
import queue
import shutil
import threading
import time
import traceback
import uuid
from pathlib import Path

import archive
import config
import extraction
import generation
import ingest
import quality
import result
import translation
import validation
from errors import PipelineError

# 단계 이름 (GET /status 의 stage). 화면 단계 ①~④ 대응은 frontend/src/api/client.js STAGES
STAGES = ["queued", "ingest", "extract", "validate", "retrieve", "translate", "generate", "done"]

_retriever = None


def retriever():
    global _retriever
    if _retriever is None:
        from retrieval import Retriever
        _retriever = Retriever()
    return _retriever


class Job:
    def __init__(self, file_name: str, path: Path):
        self.id = uuid.uuid4().hex[:12]
        self.file_name = file_name
        self.path = path
        self.dir = path.parent
        self.stage = "queued"
        self.error: PipelineError | None = None
        self.cancelled = False
        self.created = time.time()
        self.started = None
        self.finished = None
        self.result_file = self.dir / "result.json"
        self.page_image: Path | None = None
        self.chips: list[str] = []   # 처리 중 화면에 보이는 중간 결과 (찾은 값 일부)

    def status(self) -> dict:
        now = self.finished or time.time()
        return {"id": self.id, "stage": self.stage, "step": STAGES.index(self.stage), "steps": len(STAGES) - 1,
                "done": self.stage == "done", "cancelled": self.cancelled,
                "error": {"code": self.error.code, "detail": self.error.detail, **self.error.extra} if self.error else None,
                "queue_position": _queue_position(self), "elapsed_ms": int((now - (self.started or self.created)) * 1000),
                "chips": self.chips}


JOBS: dict[str, Job] = {}
_q: "queue.Queue[Job]" = queue.Queue()
_lock = threading.Lock()


def _queue_position(job: Job) -> int:
    with _lock:
        waiting = [j for j in JOBS.values() if j.stage == "queued" and not j.cancelled]
    waiting.sort(key=lambda j: j.created)
    return waiting.index(job) + 1 if job in waiting else 0


def submit(file_name: str, data: bytes) -> Job:
    ingest.check_upload(file_name, len(data))
    d = config.DATA_DIR / time.strftime("%Y%m%d") / uuid.uuid4().hex[:8]
    d.mkdir(parents=True, exist_ok=True)
    p = d / ("upload" + Path(file_name).suffix.lower())
    p.write_bytes(data)
    job = Job(file_name, p)
    with _lock:
        JOBS[job.id] = job
    _q.put(job)
    return job


def _stage(job: Job, name: str, timings: dict, fn, *a):
    if job.cancelled:
        raise _Cancelled()
    if time.time() - job.started > config.TIMEOUT_SEC:
        raise PipelineError("ERR_TIMEOUT", f"{config.TIMEOUT_SEC:.0f}초 넘김")
    job.stage = name
    t = time.time()
    out = fn(*a)
    if config.MODE == "mock":
        time.sleep(config.MOCK_STAGE_SEC)
    timings[name] = time.time() - t
    return out


class _Cancelled(Exception):
    pass


def run(job: Job) -> None:
    job.started = time.time()
    timings: dict = {}
    mock = extraction.load_mock(job.file_name) if config.MODE == "mock" else None
    today = config.today()
    try:
        info = _stage(job, "ingest", timings, ingest.ingest, job.path, job.dir)
        job.page_image = info["page_image"]
        if config.MODE == "model":
            quality.check(info)                 # 사진·스캔이 너무 흐리면 모델에 넣지 않음 (TC-08)
        doc, repaired = _stage(job, "extract", timings, extraction.extract, info["page_image"], info.get("pdf_text"), job.file_name)
        if doc.get("doc_type") not in ("invoice", "purchase_order"):
            raise PipelineError("ERR_UNSUPPORTED_DOC", str(doc.get("doc_type")))
        cur = doc.get("currency")
        tot = (doc.get("totals") or {}).get("total")
        job.chips = [x for x in [doc.get("number"), ((doc.get("parties") or {}).get("issuer") or {}).get("name"),
                                 f"{cur} {float(tot):,.2f}" if cur and tot else None, doc.get("payment_terms")] if x]
        val = _stage(job, "validate", timings, validation.validate, doc, info.get("pdf_text"), today, repaired)
        rag = _stage(job, "retrieve", timings, retriever().retrieve, val["doc"], val["flags"], today)
        trans = _stage(job, "translate", timings, translation.translate, rag["fields"], rag["terms"], mock and mock.get("llm1"))
        ko = {f["path"]: f.get("ko") for f in rag["fields"]}
        ko.update({p: v["ko"] for p, v in trans.items() if v["ko"]})
        cur_ko = ko.get("currency")
        llm2 = mock and mock.get("llm2")

        def gen():
            ex, src, todos = generation.generate(val["doc"], ko, val["issues"], val["key_date"], cur_ko, llm2, rag["terms"])
            cl = generation.checklist(val["doc"], rag["rules"], val["issues"], val["key_date"], llm2, todos, rag["terms"])
            return ex, src, cl
        ex, src, cl = _stage(job, "generate", timings, gen)
        res = result.build(job_id=job.id, file_name=job.file_name, mode=config.MODE, ingest_info=info, val=val, rag=rag,
                           trans=trans, explain=ex, explain_src=src, checklist=cl, timings=timings)
        job.result_file.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        job.stage = "done"
        try:
            archive.save_job(job, res)      # 문서 보관함: 시연 문서만 저장 (실패해도 분석 결과는 그대로)
        except Exception:  # noqa: BLE001
            traceback.print_exc()
    except _Cancelled:
        pass
    except PipelineError as e:
        job.error = e
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        job.error = PipelineError("ERR_INTERNAL", f"{type(e).__name__}: {e}")
    finally:
        job.finished = time.time()


def _worker():
    while True:
        job = _q.get()
        if not job.cancelled:
            run(job)
        _q.task_done()


def start_worker() -> None:
    threading.Thread(target=_worker, name="tp-worker", daemon=True).start()


def get(job_id: str) -> Job | None:
    return JOBS.get(job_id)


def cancel(job_id: str) -> bool:
    j = JOBS.get(job_id)
    if not j or j.stage == "done":
        return False
    j.cancelled = True
    return True


def delete(job_id: str) -> bool:
    """올린 문서와 결과를 서버에서 지운다 (시연 후 삭제)."""
    j = JOBS.pop(job_id, None)
    if not j:
        return False
    j.cancelled = True
    shutil.rmtree(j.dir, ignore_errors=True)
    return True
