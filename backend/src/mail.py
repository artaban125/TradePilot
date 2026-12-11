"""할 일 → 담당 부서 메일 (12-11). 백엔드가 MCP 클라이언트가 되어 메일 MCP 서버(mail_server.py)의 도구를 부른다.

흐름: 화면 [송금 요청 메일] → POST /mail/draft → 결과 JSON 에서 금액·계좌·기한을 코드로 꺼내 초안 구성 → MCP draft_email
      → 팝업에서 사람이 확인·수정 → [전송] → POST /mail/send → MCP send_email.
LLM 은 도구를 부르지 않는다 (12-11 시험: A.X 직접 호출은 35건 중 29건만 성공하고, 초안만 저장하고도 '전송했다'고 답한 일이 있었다).
지금은 송금 할 일(checklist 의 kind='remit')만 메일로 보낸다. 금액이 맞지 않는 송장은 버튼 자체가 없다 (generation.mark_remit).
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import archive
import config
import pipeline

SERVER = Path(__file__).with_name("mail_server.py")
MAIL_DB = Path(os.environ.get("TP_MAIL_DB") or config.ARCHIVE_DIR / "mail.db")
ENV_KEYS = ("TP_MAIL_TRANSPORT", "TP_MAIL_USER", "TP_MAIL_APP_PASSWORD", "TP_MAIL_ALLOW", "TP_MAIL_TO_FINANCE",
            "TP_MAIL_TO_PURCHASING", "TP_MAIL_TO_PRODUCTION", "TP_MAIL_TO_LOGISTICS")
WATCH = ("totals.total", "due_date", "payment_terms", "currency")      # 송금 메일에 경고로 보여 줄 칸 (bank.* 도)


class MailError(Exception):
    def __init__(self, code: str, detail: str, status: int = 400):
        super().__init__(detail)
        self.code, self.detail, self.status = code, detail, status


def transport() -> str:
    t = os.environ.get("TP_MAIL_TRANSPORT", "auto").strip().lower()
    if t == "auto":
        return "gmail" if os.environ.get("TP_MAIL_USER") and os.environ.get("TP_MAIL_APP_PASSWORD") else "outbox"
    return t


# ---------------------------------------------------------------- 결과 찾기
def load_result(job_id: str) -> tuple[dict, bool]:
    """(결과 JSON, 시연 문서인가). 처리 중인 작업이 없으면 보관함(시연 문서만 저장)에서 찾는다."""
    res, demo, _ = _find(job_id)
    return res, demo


def page_image(job_id: str) -> str | None:
    """메일 본문에 넣을 원문 1쪽 이미지 (작업 폴더 → 보관함 순서)."""
    return _find(job_id)[2]


def _find(job_id: str) -> tuple[dict, bool, str | None]:
    j = pipeline.get(job_id)
    if j and j.stage == "done" and j.result_file.exists():
        res = json.loads(j.result_file.read_text(encoding="utf-8"))
        try:
            demo = archive.is_demo(archive.sha256_file(j.path))
        except OSError:
            demo = False
        img = str(j.page_image) if j.page_image and Path(j.page_image).exists() else None
        return res, demo, img
    doc_id = archive.find_by_job(job_id)
    d = archive.get_document(doc_id) if doc_id else None
    if d and d.get("result"):
        f = archive.file_path(doc_id, "page_image")
        return d["result"], True, (str(f[0]) if f else None)
    raise MailError("NOT_FOUND", "문서 결과를 찾을 수 없어요", 404)


# ---------------------------------------------------------------- 초안 (숫자는 모두 추출 결과에서 코드가 채운다)
def _money(v):
    try:
        return f"{float(v):,.2f}"
    except (TypeError, ValueError):
        return None


def build_draft(res: dict, seq: int) -> dict:
    cl = res.get("checklist") or []
    if not (0 <= seq < len(cl)):
        raise MailError("NOT_FOUND", "할 일을 찾을 수 없어요", 404)
    item = cl[seq]
    if item.get("kind") != "remit":
        raise MailError("MAIL_NOT_ALLOWED", "이 할 일은 메일로 보낼 수 없어요")
    x = res.get("extraction") or {}
    t, b = x.get("totals") or {}, x.get("bank") or {}
    p = x.get("parties") or {}
    issuer = (p.get("issuer") or {}).get("name") or "공급사"
    buyer = (p.get("bill_to") or {}).get("name")
    cur = x.get("currency") or ""
    total = _money(t.get("total"))
    kd = res.get("key_date") or {}
    due = x.get("due_date") or (kd.get("value") if kd.get("kind") == "due_date" else None)
    dday = kd.get("d_day") if kd.get("kind") == "due_date" else None
    due_s = due + (f" (D-{dday})" if isinstance(dday, int) and dday > 0 else " (오늘)" if dday == 0 else
                   f" ({-dday}일 지남)" if isinstance(dday, int) else "") if due else "문서에 없음 — 공급사에 확인 필요"
    kind = {"commercial": "상업 송장", "proforma": "견적 송장"}.get(x.get("invoice_kind"), "송장")
    number = x.get("number") or "(번호 없음)"

    subject = f"[송금 요청] {issuer} {kind} {number} — {total} {cur}".strip() + (f" (기한 {due})" if due else "")
    rows = [("송장 번호", number), ("공급사", issuer), ("청구 대상", buyer), ("금액", f"{total} {cur}".strip()),
            ("지급 기한", due_s), ("결제 조건", x.get("payment_terms")), ("받는 은행", b.get("bank_name")),
            ("예금주", b.get("account_name")), ("계좌 번호", b.get("account_number")), ("IBAN", b.get("iban")),
            ("SWIFT", b.get("swift")), ("Routing", b.get("routing_number"))]
    body = [f"경영지원실 담당자님께,", "", f"{issuer}에서 보낸 {kind} {number}의 대금 송금을 요청드립니다.", ""]
    body += [f"- {k}: {v}" for k, v in rows if v]
    issues = [i for i in res.get("issues") or [] if i.get("severity") in ("error", "warning")
              and any(f in WATCH or f.startswith("bank.") for f in i.get("fields") or [])]
    warnings = [i.get("title") or i.get("message") for i in issues]
    if item.get("needs_check") and not warnings:
        warnings.append("이 할 일에 '확인 필요' 표시가 있어요")
    if warnings:
        body += ["", "※ 확인 필요"] + [f"- {w}" for w in warnings]
    body += ["", "처음 거래하는 공급사이거나 계좌가 바뀐 경우, 송금 전에 공급사에 전화로 계좌를 확인해 주세요.",
             "", f"— TradePilot에서 만든 초안입니다 (원본: {(res.get('meta') or {}).get('file_name') or '-'})"]
    return {"dept": item.get("dept") or "finance", "subject": subject, "body": "\n".join(body), "warnings": warnings,
            "todo": item.get("text")}


# ---------------------------------------------------------------- MCP 호출
async def call(tool: str, args: dict):
    """도구 하나 (call_many 참고)."""
    return (await call_many([(tool, args)]))[0]


async def call_many(calls: list[tuple[str, dict]]) -> list:
    """메일 MCP 서버를 stdio 로 한 번 띄워 도구를 차례로 부른다 (띄우는 데 약 0.5~1초). 하나라도 실패하면 MailError."""
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    env = {k: v for k, v in os.environ.items() if k in ENV_KEYS or k in ("PATH", "HOME", "SYSTEMROOT", "TEMP", "TMP", "LANG")}
    env["TP_MAIL_DB"] = str(MAIL_DB)
    env["TP_MAIL_FILE_ROOTS"] = os.pathsep.join(str(p) for p in (config.DATA_DIR, config.ARCHIVE_DIR))
    env["PYTHONIOENCODING"] = "utf-8"
    params = StdioServerParameters(command=sys.executable, args=[str(SERVER)], env=env)
    outs = []
    async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
        await s.initialize()
        for tool, args in calls:
            out = await s.call_tool(tool, args)
            outs.append(_parse(out))
            if isinstance(outs[-1], MailError):
                break                     # 오류는 연결을 닫은 뒤에 올린다 (안에서 올리면 anyio 가 ExceptionGroup 으로 감쌈)
    if outs and isinstance(outs[-1], MailError):
        raise outs[-1]
    return outs


def _parse(out):
    text = out.content[0].text if out.content else ""
    if out.is_error:
        msg = text.split(": ", 1)[-1] if text.startswith("Error executing tool") else text
        return MailError("MAIL_TOOL_ERROR", msg or "메일 도구 오류", 502 if "전송 실패" in msg else 400)
    data = out.structured_content
    if isinstance(data, dict) and set(data) == {"result"}:
        data = data["result"]
    return data if data is not None else json.loads(text)


def _public(m: dict) -> dict:
    keep = ("draft_id", "seq", "dept", "dept_label", "to", "subject", "body", "status", "transport", "created_at", "sent_at", "has_image")
    return {k: m.get(k) for k in keep}


async def draft(job_id: str, seq: int) -> dict:
    res, demo = load_result(job_id)
    tr = transport()
    if tr == "gmail" and not demo:
        raise MailError("MAIL_DEMO_ONLY", "실제 메일은 시연 문서만 보낼 수 있어요 (회사 문서는 밖으로 보내지 않아요)", 403)
    d = build_draft(res, seq)
    img = page_image(job_id)
    m, ms = await call_many([("draft_email", {"job_id": job_id, "seq": seq, "dept": d["dept"], "subject": d["subject"], "body": d["body"],
                                              "image_path": img}),
                             ("list_mail", {"job_id": job_id})])
    sent = [x for x in ms if x["seq"] == seq and x["status"] == "sent"]
    return {**_public(m), "warnings": d["warnings"], "todo": d["todo"], "transport": tr,
            "already_sent": _public(sent[-1]) if sent else None}


async def send(draft_id: int, subject: str | None, body: str | None) -> dict:
    return _public(await call("send_email", {"draft_id": draft_id, "subject": subject, "body": body}))


async def sent(job_id: str) -> list[dict]:
    return [_public(x) for x in await call("list_mail", {"job_id": job_id}) if x["status"] == "sent"]
