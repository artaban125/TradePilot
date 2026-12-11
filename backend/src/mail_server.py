"""메일 MCP 서버 (12-11). 백엔드(mail.py)가 stdio 로 띄워 부른다. 메일 계정은 이 프로세스만 안다.

도구
- draft_email(job_id, seq, dept, subject, body): 초안 저장. 보내지 않는다.
- send_email(draft_id, subject?, body?): 초안 전송. 사람이 화면에서 [전송]을 눌렀을 때만 백엔드가 부른다.
- list_mail(job_id): 그 문서의 초안·보낸 메일.

보내는 곳 (TP_MAIL_TRANSPORT)
- outbox: 실제로 보내지 않고 보낸 메일함(SQLite)에만 남긴다. 계정이 없을 때 기본값.
- gmail: Gmail SMTP(앱 비밀번호)로 실제 전송. TP_MAIL_USER·TP_MAIL_APP_PASSWORD 가 있으면 auto 가 이것을 고른다.
받는 주소는 TP_MAIL_ALLOW(쉼표) 안에서만 쓴다. 부서 주소는 TP_MAIL_TO_<DEPT>(없으면 허용 목록 첫 주소).
"""
from __future__ import annotations

import html
import io
import os
import smtplib
import sqlite3
import time
from email.message import EmailMessage
from email.utils import formataddr, make_msgid

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

DB = os.environ.get("TP_MAIL_DB") or os.path.join(os.path.dirname(__file__), "..", "_archive", "mail.db")
USER = os.environ.get("TP_MAIL_USER", "").strip()
PASSWORD = os.environ.get("TP_MAIL_APP_PASSWORD", "").replace(" ", "").strip()
ALLOW = [a.strip().lower() for a in os.environ.get("TP_MAIL_ALLOW", "").split(",") if a.strip()]
_t = os.environ.get("TP_MAIL_TRANSPORT", "auto").strip().lower()
TRANSPORT = ("gmail" if USER and PASSWORD else "outbox") if _t == "auto" else _t
DEPTS = {"finance": "경영지원실", "purchasing": "구매팀", "production": "생산팀", "logistics": "물류팀"}
FROM_NAME = "TradePilot"
# 본문에 넣을 원문 이미지는 이 폴더들 안의 파일만 (백엔드가 실행 기록·보관함 폴더를 넘긴다)
FILE_ROOTS = [os.path.realpath(p) for p in os.environ.get("TP_MAIL_FILE_ROOTS", "").split(os.pathsep) if p.strip()]

mcp = MCPServer("tradepilot-mail")


def dept_addr(dept: str) -> str:
    a = os.environ.get(f"TP_MAIL_TO_{dept.upper()}", "").strip().lower()
    if a:
        return a
    if ALLOW:
        return ALLOW[0]
    return f"{dept}@example.com"   # outbox 시험용 가짜 주소


def db() -> sqlite3.Connection:
    os.makedirs(os.path.dirname(os.path.abspath(DB)), exist_ok=True)
    c = sqlite3.connect(DB, timeout=10)
    c.row_factory = sqlite3.Row
    c.execute("CREATE TABLE IF NOT EXISTS mail (id INTEGER PRIMARY KEY, job_id TEXT NOT NULL, seq INTEGER NOT NULL, dept TEXT NOT NULL,"
              " to_addr TEXT NOT NULL, subject TEXT NOT NULL, body TEXT NOT NULL, status TEXT NOT NULL, transport TEXT,"
              " created_at REAL NOT NULL, sent_at REAL, error TEXT)")
    if "image_path" not in [r[1] for r in c.execute("PRAGMA table_info(mail)")]:
        c.execute("ALTER TABLE mail ADD COLUMN image_path TEXT")     # 12-11: 본문에 넣을 원문 1쪽 이미지
    return c


def _row(r) -> dict:
    return {"draft_id": r["id"], "job_id": r["job_id"], "seq": r["seq"], "dept": r["dept"], "dept_label": DEPTS.get(r["dept"], r["dept"]),
            "to": r["to_addr"], "subject": r["subject"], "body": r["body"], "status": r["status"], "transport": r["transport"],
            "created_at": r["created_at"], "sent_at": r["sent_at"], "error": r["error"], "has_image": bool(r["image_path"])}


def _image_ok(path: str | None) -> str | None:
    """허용 폴더 안에 실제로 있는 이미지 파일이면 그 경로, 아니면 None."""
    if not path:
        return None
    rp = os.path.realpath(path)
    if not any(rp == r or rp.startswith(r + os.sep) for r in FILE_ROOTS):
        raise ToolError("허용되지 않은 위치의 이미지")
    return rp if os.path.isfile(rp) else None


@mcp.tool()
def draft_email(job_id: str, seq: int, dept: str, subject: str, body: str, image_path: str | None = None) -> dict:
    """담당 부서에 보낼 메일 초안을 저장한다. 보내지는 않는다. dept: finance|purchasing|production|logistics.
    image_path: 본문에 넣을 원문 1쪽 이미지 (서버 안 경로, 허용 폴더만)"""
    if dept not in DEPTS:
        raise ToolError(f"모르는 부서: {dept}")
    if not subject.strip() or not body.strip():
        raise ToolError("제목과 본문이 필요합니다")
    with db() as c:
        cur = c.execute("INSERT INTO mail (job_id, seq, dept, to_addr, subject, body, status, transport, created_at, image_path)"
                        " VALUES (?,?,?,?,?,?,'draft',?,?,?)",
                        (job_id, seq, dept, dept_addr(dept), subject, body, TRANSPORT, time.time(), _image_ok(image_path)))
        return _row(c.execute("SELECT * FROM mail WHERE id=?", (cur.lastrowid,)).fetchone())


def _page_jpeg(path: str, width: int = 1100) -> bytes:
    """원문 이미지를 메일용으로 줄인다 (폭 1100px JPEG, 보통 100~300KB)."""
    from PIL import Image
    im = Image.open(path).convert("RGB")
    if im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=85, optimize=True)
    return buf.getvalue()


def build_message(to: str, subject: str, body: str, image_path: str | None) -> EmailMessage:
    """글자 본문 + (원문 이미지가 있으면) 같은 글에 원문 1쪽을 넣은 HTML 본문."""
    msg = EmailMessage()
    msg["From"] = formataddr((FROM_NAME, USER or "tradepilot@example.com"))
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    if image_path and os.path.isfile(image_path):
        cid = make_msgid(domain="tradepilot.local")
        text = html.escape(body).replace("\n", "<br>")
        msg.add_alternative(
            f'<div style="font-family:Malgun Gothic,Apple SD Gothic Neo,sans-serif;font-size:14px;line-height:1.6;color:#111">{text}'
            f'<p style="margin:20px 0 6px;font-weight:bold">원문 1쪽</p>'
            f'<img src="cid:{cid[1:-1]}" alt="원문 1쪽" style="max-width:100%;width:640px;border:1px solid #d0d5dd;border-radius:6px"></div>',
            subtype="html")
        msg.get_payload()[1].add_related(_page_jpeg(image_path), maintype="image", subtype="jpeg", cid=cid, filename="page1.jpg")
    return msg


def _smtp_send(to: str, subject: str, body: str, image_path: str | None = None) -> None:
    msg = build_message(to, subject, body, image_path)
    with smtplib.SMTP("smtp.gmail.com", 587, timeout=20) as s:
        s.starttls()
        s.login(USER, PASSWORD)
        s.send_message(msg)


@mcp.tool()
def send_email(draft_id: int, subject: str | None = None, body: str | None = None) -> dict:
    """초안을 전송한다. 사람이 고친 제목·본문이 있으면 그것으로 보낸다."""
    with db() as c:
        r = c.execute("SELECT * FROM mail WHERE id=?", (draft_id,)).fetchone()
        if not r:
            raise ToolError("없는 초안")
        if r["status"] == "sent":
            raise ToolError("이미 보낸 초안")
        subject = (subject if subject is not None else r["subject"]).strip()
        body = body if body is not None else r["body"]
        if not subject or not body.strip():
            raise ToolError("제목과 본문이 필요합니다")
        to = r["to_addr"]
        if TRANSPORT == "gmail":
            if not (USER and PASSWORD):
                raise ToolError("메일 계정이 설정되지 않았습니다")
            if to.lower() not in ALLOW:
                raise ToolError("허용 목록에 없는 받는 주소")
            try:
                _smtp_send(to, subject, body, r["image_path"])
            except Exception as e:  # noqa: BLE001
                c.execute("UPDATE mail SET error=? WHERE id=?", (f"{type(e).__name__}", draft_id))
                raise ToolError(f"메일 서버 전송 실패: {type(e).__name__}") from e
        c.execute("UPDATE mail SET subject=?, body=?, status='sent', transport=?, sent_at=?, error=NULL WHERE id=?",
                  (subject, body, TRANSPORT, time.time(), draft_id))
        return _row(c.execute("SELECT * FROM mail WHERE id=?", (draft_id,)).fetchone())


@mcp.tool()
def list_mail(job_id: str) -> list[dict]:
    """그 문서의 초안·보낸 메일 (최근 것이 뒤)."""
    with db() as c:
        return [_row(r) for r in c.execute("SELECT * FROM mail WHERE job_id=? ORDER BY id", (job_id,)).fetchall()]


if __name__ == "__main__":
    mcp.run()   # stdio
