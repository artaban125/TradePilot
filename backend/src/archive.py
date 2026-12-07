"""문서 보관함 — 분석이 끝난 시연 문서를 SQLite에 저장하고 다시 꺼내 본다.

- 저장 위치: config.ARCHIVE_DIR (기본 backend/_archive, git 제외). 아래에 archive.db 와 files/<문서id>/
- 시연 문서(허용 목록 SHA-256)만 저장한다. 실제 회사 문서는 저장하지 않는다.
- 저장 호출은 pipeline.run() 에서 자기 try/except 로 감싸 부른다. 보관함이 실패해도 분석은 정상으로 끝난다.
- 설계: members/hbj/ux/문서보관함_설계.md (4절 스키마, 5절 API). 표준 라이브러리만 쓴다.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import shutil
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from pathlib import Path

import config

# 시연 문서 허용 목록 (SHA-256 → 파일 이름). 시연 문서를 바꾸면 여기도 바꾼다.
DEMO_SHA256 = {
    # backend/mock/docs/2026 시연 PDF 4건 (2024년 문서의 해시는 12-07 이전 git 기록에 있다)
    "dbc41c56b7fd4b17a967c49fdb3412838b6b0ff3cfe7cf7a97f4c1d4bad957a6": "INV-26-1204_AtlasCycles.pdf",
    "54e6051b1c1f355d0f0df4e8c66f36d1bb963ed07bf66d67940db3fe5a20b9e0": "INV-26-1204_net15.pdf",
    "0e3fb7520f29084eb112a9aa92ef5ea932a72be5975b4f410f3569cc25ef30b1": "INV-26-1204_rev.pdf",
    "0fca86d225bd4b48ea8d248550a8ecc9c619907c120f70011ef542a425d51277": "PO-GBR-26-0457.pdf",
    # ws157 data/eval/demo_images_2026 스캔·사진 8건 (members/hbj/demo_docs/2026/build.py)
    "1ba36589d8a81467e5cbfac8f937f67f334df52e0af9e551eb74a56464bc865d": "INV-26-1204_AtlasCycles_사진.jpg",
    "bd4159dd598a9877b19b973abcf047269aa97fc9abebc82fb7da1cbb3c749203": "INV-26-1204_AtlasCycles_스캔.jpg",
    "3a8d87a65b46d33f79f940bb935e19cccc15e5f717bb88bf46e85543bb3fd3da": "INV-26-1204_net15_사진.jpg",
    "9eb7100b4cf3f969e2b213589b4252b181610a5a26b1e8efe83eeec0e152a436": "INV-26-1204_net15_스캔.jpg",
    "c6b16beedfef122b5ef00416e5bc9fb725e1daaa39639a823beaaaf756ea6690": "INV-26-1204_rev_사진.jpg",
    "0233db00d4caeecbad50013e908dfb6c093d9f8a576068295e80c259b245a716": "INV-26-1204_rev_스캔.jpg",
    "a4bbf2d3f392b2670e332067a461730a91f0f4a355e31d10a5d7f7a703556aaf": "PO-GBR-26-0457_사진.jpg",
    "9b6251b45f2fec5093932a4254706cde5a4c40651184cb70c51887e7f3b8aed6": "PO-GBR-26-0457_스캔.jpg",
}

MIME = {".pdf": "application/pdf", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
  id TEXT PRIMARY KEY, job_id TEXT UNIQUE, file_name TEXT NOT NULL, file_sha256 TEXT,
  doc_type TEXT NOT NULL CHECK (doc_type IN ('invoice','purchase_order')), doc_kind_label TEXT,
  doc_number TEXT, issuer_name TEXT, counterpart_name TEXT, currency TEXT, total_amount REAL,
  total_mismatch INTEGER NOT NULL DEFAULT 0,
  key_date_kind TEXT CHECK (key_date_kind IN ('due_date','latest_shipment_date','delivery_date')),
  key_date TEXT, key_date_estimated INTEGER NOT NULL DEFAULT 0,
  issue_error_count INTEGER NOT NULL DEFAULT 0, issue_warn_count INTEGER NOT NULL DEFAULT 0,
  todo_total INTEGER NOT NULL DEFAULT 0, todo_done INTEGER NOT NULL DEFAULT 0,
  analyzed_at TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
  is_demo INTEGER NOT NULL DEFAULT 1, expires_at TEXT, deleted_at TEXT);
CREATE INDEX IF NOT EXISTS documents_list_idx ON documents (deleted_at, analyzed_at DESC);

CREATE TABLE IF NOT EXISTS analysis_results (
  document_id TEXT PRIMARY KEY REFERENCES documents(id) ON DELETE CASCADE,
  result_version TEXT NOT NULL, result_json TEXT NOT NULL, mode TEXT, vlm_model TEXT, llm_model TEXT, processing_ms INTEGER);

CREATE TABLE IF NOT EXISTS document_files (
  id INTEGER PRIMARY KEY AUTOINCREMENT, document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  kind TEXT NOT NULL CHECK (kind IN ('original','page_image')), page_no INTEGER NOT NULL DEFAULT 1,
  storage_path TEXT NOT NULL, mime_type TEXT NOT NULL, size_bytes INTEGER, UNIQUE (document_id, kind, page_no));

CREATE TABLE IF NOT EXISTS document_issues (
  id INTEGER PRIMARY KEY AUTOINCREMENT, document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  rule_id TEXT NOT NULL, severity TEXT NOT NULL CHECK (severity IN ('error','warning')), title TEXT NOT NULL, field_path TEXT);

CREATE TABLE IF NOT EXISTS checklist_items (
  id INTEGER PRIMARY KEY AUTOINCREMENT, document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  seq INTEGER NOT NULL, text TEXT NOT NULL,
  origin TEXT NOT NULL DEFAULT 'rule' CHECK (origin IN ('rule','llm','system')),
  rule_id TEXT, dept TEXT, important INTEGER NOT NULL DEFAULT 0, needs_check INTEGER NOT NULL DEFAULT 0,
  due_date TEXT, due_text TEXT, source_fields TEXT NOT NULL DEFAULT '[]', evidence TEXT,
  done INTEGER NOT NULL DEFAULT 0, done_at TEXT, done_by TEXT, UNIQUE (document_id, seq));

CREATE TABLE IF NOT EXISTS checklist_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT, item_id INTEGER NOT NULL REFERENCES checklist_items(id) ON DELETE CASCADE,
  action TEXT NOT NULL CHECK (action IN ('check','uncheck')), actor TEXT, at TEXT NOT NULL);

CREATE VIEW IF NOT EXISTS open_tasks AS
SELECT c.id, c.document_id, d.file_name, d.doc_type, c.seq, c.text, c.important, c.needs_check, c.origin, c.evidence,
       c.due_date, c.due_text, CAST(julianday(c.due_date) - julianday('now') AS INTEGER) AS d_day
FROM checklist_items c JOIN documents d ON d.id = c.document_id
WHERE c.done = 0 AND d.deleted_at IS NULL
ORDER BY c.due_date IS NULL, c.due_date, c.important DESC, d.analyzed_at DESC;
"""

_write = threading.Lock()
_dir: Path | None = None
_ready = False


# ---------- 위치와 연결 ----------

def base() -> Path:
    return _dir or config.ARCHIVE_DIR


def use_dir(path) -> None:
    """저장 위치를 바꾸고 다시 만든다 (시험용)."""
    global _dir, _ready
    _dir, _ready = Path(path), False
    init()


def init() -> None:
    global _ready
    if _ready:
        return
    (base() / "files").mkdir(parents=True, exist_ok=True)
    c = _connect()
    try:
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript(SCHEMA)
    finally:
        c.close()
    _ready = True


def _connect() -> sqlite3.Connection:
    # 분석 작업 스레드와 API 스레드가 함께 쓰므로 부를 때마다 새로 연다
    c = sqlite3.connect(base() / "archive.db", timeout=10)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c


@contextmanager
def _db(write: bool = False):
    """연결 하나를 열고, 끝나면 커밋(오류면 되돌림)하고 닫는다. 쓰기는 전역 잠금으로 한 번에 하나씩."""
    init()
    lock = _write if write else None
    if lock:
        lock.acquire()
    c = _connect()
    try:
        with c:
            yield c
    finally:
        c.close()
        if lock:
            lock.release()


def _now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


# ---------- 시연 문서 판단 ----------

def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def is_demo(sha: str) -> bool:
    return sha in DEMO_SHA256


# ---------- 결과 JSON → 요약 칸 ----------

def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _kind_label(doc_type: str, ex: dict) -> str:
    # 화면 배지와 같게 (frontend adapters/fromExtraction.js docKind)
    if doc_type == "purchase_order":
        return "발주서"
    return {"proforma": "견적 송장", "commercial": "상업 송장"}.get(ex.get("invoice_kind"), "송장")


def _origin(c: dict) -> str:
    # 합의 6번: source 가 있으면 그 값(llm), 없으면 rule_id 있으면 rule, 둘 다 없으면 system(송금 할 일)
    if c.get("source") in ("rule", "llm", "system"):
        return c["source"]
    return "rule" if c.get("rule_id") else "system"


def _summary(res: dict) -> dict:
    meta, ex = res.get("meta") or {}, res.get("extraction") or {}
    parties = ex.get("parties") or {}
    doc_type = meta.get("doc_type")
    other = parties.get("vendor" if doc_type == "purchase_order" else "bill_to") or {}
    issues, kd = res.get("issues") or [], res.get("key_date") or {}
    return {
        "doc_type": doc_type, "doc_kind_label": _kind_label(doc_type, ex),
        "doc_number": ex.get("number"), "issuer_name": (parties.get("issuer") or {}).get("name"),
        "counterpart_name": other.get("name"), "currency": ex.get("currency"),
        "total_amount": _num((ex.get("totals") or {}).get("total")),
        "total_mismatch": int(any(i.get("rule") == "R-10" and i.get("severity") == "error" for i in issues)),
        "key_date_kind": kd.get("kind"), "key_date": kd.get("value"), "key_date_estimated": int(bool(kd.get("estimated"))),
        "issue_error_count": sum(i.get("severity") == "error" for i in issues),
        "issue_warn_count": sum(i.get("severity") == "warning" for i in issues),
        "todo_total": len(res.get("checklist") or []),
    }


# ---------- 저장 ----------

def save_job(job, res: dict) -> str | None:
    """분석이 끝난 작업을 보관함에 저장하고 문서 id 를 돌려준다. 시연 문서가 아니면 None (아무것도 안 씀)."""
    sha = sha256_file(job.path)
    if not is_demo(sha):
        return None
    init()
    doc_id = str(uuid.uuid4())
    d = base() / "files" / doc_id
    d.mkdir(parents=True, exist_ok=True)
    files = []
    ext = Path(job.path).suffix.lower()
    orig = d / f"original{ext}"
    shutil.copyfile(job.path, orig)
    files.append(("original", orig, MIME.get(ext, "application/octet-stream")))
    if job.page_image and Path(job.page_image).exists():
        pg = d / "page.png"
        shutil.copyfile(job.page_image, pg)
        files.append(("page_image", pg, "image/png"))

    meta, s, now = res.get("meta") or {}, _summary(res), _now()
    try:
        with _db(write=True) as c:
            c.execute(f"INSERT INTO documents (id, job_id, file_name, file_sha256, {', '.join(s)}, analyzed_at, created_at, updated_at, is_demo) "
                      f"VALUES (?, ?, ?, ?, {', '.join('?' * len(s))}, ?, ?, ?, 1)",
                      (doc_id, job.id, job.file_name, sha, *s.values(), now, now, now))
            c.execute("INSERT INTO analysis_results VALUES (?, ?, ?, ?, ?, ?, ?)",
                      (doc_id, res.get("version") or "0.1", json.dumps(res, ensure_ascii=False), meta.get("mode"),
                       config.VLM_MODEL or None, config.LLM_MODEL or None, meta.get("processing_ms")))
            c.executemany("INSERT INTO document_files (document_id, kind, storage_path, mime_type, size_bytes) VALUES (?, ?, ?, ?, ?)",
                          [(doc_id, k, str(p.relative_to(base())), m, p.stat().st_size) for k, p, m in files])
            c.executemany("INSERT INTO document_issues (document_id, rule_id, severity, title, field_path) VALUES (?, ?, ?, ?, ?)",
                          [(doc_id, i.get("rule") or "?", i.get("severity"), i.get("title") or "", (i.get("fields") or [None])[0])
                           for i in res.get("issues") or []])
            c.executemany("INSERT INTO checklist_items (document_id, seq, text, origin, rule_id, dept, important, needs_check, "
                          "due_date, due_text, source_fields, evidence) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                          [(doc_id, n, x.get("text") or "", _origin(x), x.get("rule_id"), x.get("dept"), int(bool(x.get("important"))),
                            int(bool(x.get("needs_check"))), x.get("due"), x.get("due_text"),
                            json.dumps(x.get("source_fields") or [], ensure_ascii=False), x.get("evidence"))
                           for n, x in enumerate(res.get("checklist") or [])])
    except Exception:
        shutil.rmtree(d, ignore_errors=True)   # DB에 못 넣었으면 복사한 파일도 지운다
        raise
    print(f"[archive] 저장 {job.file_name} sha256={sha[:12]}… → 문서 {doc_id}", flush=True)
    return doc_id


# ---------- 읽기 ----------

def _checks(c, doc_id: str) -> dict:
    rows = c.execute("SELECT seq, done, done_at FROM checklist_items WHERE document_id = ? AND done_at IS NOT NULL", (doc_id,))
    return {str(r["seq"]): {"done": bool(r["done"]), "at": r["done_at"]} for r in rows}


def _doc(c, r) -> dict:
    res = c.execute("SELECT result_json FROM analysis_results WHERE document_id = ?", (r["id"],)).fetchone()
    return {"id": r["id"], "jobId": r["job_id"], "fileName": r["file_name"], "analyzedAt": r["analyzed_at"],
            "updatedAt": r["updated_at"], "docType": r["doc_type"],
            "result": json.loads(res["result_json"]) if res else None, "checks": _checks(c, r["id"])}


def list_documents() -> list[dict]:
    with _db() as c:
        rows = c.execute("SELECT * FROM documents WHERE deleted_at IS NULL ORDER BY analyzed_at DESC").fetchall()
        return [_doc(c, r) for r in rows]


def get_document(doc_id: str) -> dict | None:
    with _db() as c:
        r = c.execute("SELECT * FROM documents WHERE id = ? AND deleted_at IS NULL", (doc_id,)).fetchone()
        return _doc(c, r) if r else None


def find_by_job(job_id: str) -> str | None:
    with _db() as c:
        r = c.execute("SELECT id FROM documents WHERE job_id = ? AND deleted_at IS NULL", (job_id,)).fetchone()
        return r["id"] if r else None


def file_path(doc_id: str, kind: str):
    """(경로, mime) 또는 None. kind 는 original 또는 page_image."""
    with _db() as c:
        r = c.execute("SELECT f.storage_path, f.mime_type FROM document_files f JOIN documents d ON d.id = f.document_id "
                      "WHERE f.document_id = ? AND f.kind = ? AND d.deleted_at IS NULL ORDER BY f.page_no LIMIT 1",
                      (doc_id, kind)).fetchone()
    if not r:
        return None
    p = base() / r["storage_path"]
    return (p, r["mime_type"]) if p.exists() else None


# ---------- 체크·삭제 ----------

def set_checked(doc_id: str, seq: int, done: bool) -> dict | None:
    now = _now()
    with _db(write=True) as c:
        it = c.execute("SELECT c.id FROM checklist_items c JOIN documents d ON d.id = c.document_id "
                       "WHERE c.document_id = ? AND c.seq = ? AND d.deleted_at IS NULL", (doc_id, seq)).fetchone()
        if not it:
            return None
        c.execute("UPDATE checklist_items SET done = ?, done_at = ? WHERE id = ?", (int(done), now, it["id"]))
        c.execute("INSERT INTO checklist_events (item_id, action, actor, at) VALUES (?, ?, NULL, ?)",
                  (it["id"], "check" if done else "uncheck", now))
        c.execute("UPDATE documents SET todo_done = (SELECT COUNT(*) FROM checklist_items WHERE document_id = ? AND done = 1), "
                  "updated_at = ? WHERE id = ?", (doc_id, now, doc_id))
    return {"seq": seq, "done": done, "at": now}


def delete_document(doc_id: str) -> bool:
    """삭제 표시만 한다(deleted_at). 파일은 그대로 둔다."""
    with _db(write=True) as c:
        n = c.execute("UPDATE documents SET deleted_at = ?, updated_at = ? WHERE id = ? AND deleted_at IS NULL",
                      (_now(), _now(), doc_id)).rowcount
    return n > 0


def clear_all() -> int:
    """삭제 안 된 문서를 모두 삭제 표시하고 개수를 돌려준다 (보관함 비우기)."""
    now = _now()
    with _db(write=True) as c:
        return c.execute("UPDATE documents SET deleted_at = ?, updated_at = ? WHERE deleted_at IS NULL", (now, now)).rowcount


def open_tasks() -> list[dict]:
    with _db() as c:
        rows = [dict(r) for r in c.execute("SELECT * FROM open_tasks")]
    today = config.today()                       # 뷰의 d_day 는 DB 의 오늘이라 설정한 기준일(TP_TODAY)로 다시 센다
    for r in rows:
        r["d_day"] = (dt.date.fromisoformat(r["due_date"][:10]) - today).days if r.get("due_date") else None
    return rows
