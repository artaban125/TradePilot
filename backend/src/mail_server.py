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

import os
import smtplib
import sqlite3
import time
from email.message import EmailMessage
from email.utils import formataddr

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
    return c


def _row(r) -> dict:
    return {"draft_id": r["id"], "job_id": r["job_id"], "seq": r["seq"], "dept": r["dept"], "dept_label": DEPTS.get(r["dept"], r["dept"]),
            "to": r["to_addr"], "subject": r["subject"], "body": r["body"], "status": r["status"], "transport": r["transport"],
            "created_at": r["created_at"], "sent_at": r["sent_at"], "error": r["error"]}


@mcp.tool()
def draft_email(job_id: str, seq: int, dept: str, subject: str, body: str) -> dict:
    """담당 부서에 보낼 메일 초안을 저장한다. 보내지는 않는다. dept: finance|purchasing|production|logistics"""
    if dept not in DEPTS:
        raise ToolError(f"모르는 부서: {dept}")
    if not subject.strip() or not body.strip():
        raise ToolError("제목과 본문이 필요합니다")
    with db() as c:
        cur = c.execute("INSERT INTO mail (job_id, seq, dept, to_addr, subject, body, status, transport, created_at) VALUES (?,?,?,?,?,?,'draft',?,?)",
                        (job_id, seq, dept, dept_addr(dept), subject, body, TRANSPORT, time.time()))
        return _row(c.execute("SELECT * FROM mail WHERE id=?", (cur.lastrowid,)).fetchone())


def _smtp_send(to: str, subject: str, body: str) -> None:
    msg = EmailMessage()
    msg["From"] = formataddr((FROM_NAME, USER))
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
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
                _smtp_send(to, subject, body)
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
