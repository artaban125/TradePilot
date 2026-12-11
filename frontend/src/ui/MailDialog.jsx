/* 할 일 → 담당 부서 메일 창 (12-11). 열리면 백엔드가 초안을 만들고(MCP draft_email), 사람이 확인·수정한 뒤 [전송]을 눌러야 보낸다.
   받는 사람은 백엔드 허용 목록에서 정해져 화면에서 바꿀 수 없다. 금액·계좌·기한은 백엔드가 추출 값으로 채운다. */
import { useEffect, useRef, useState } from "react";
import { Ic } from "./icons.jsx";
import { toast } from "./common.jsx";
import { mailDraft, mailSend } from "../api/client.js";

const hhmm = (t) => (t ? new Date(t * 1000).toLocaleTimeString("ko-KR", { hour: "2-digit", minute: "2-digit" }) : "");
const ERR = {
  MAIL_NOT_ALLOWED: "이 할 일은 메일로 보낼 수 없어요.",
  NOT_FOUND: "문서 결과를 찾을 수 없어요. 문서를 다시 올려 주세요.",
  NETWORK: "서버에 연결할 수 없어요.",
};

export default function MailDialog({ req, pageSrc, onClose, onSent }) {
  const ref = useRef(null);
  const [d, setD] = useState(null);         // 초안
  const [err, setErr] = useState(null);
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [busy, setBusy] = useState(false);
  const [edit, setEdit] = useState(false);   // false: 받는 사람이 볼 모양(미리보기) / true: 제목·본문 고치기

  useEffect(() => {
    if (!req) return;
    setD(null); setErr(null); setBusy(false); setEdit(false);
    ref.current?.showModal();
    let live = true;
    mailDraft(req.jobId, req.seq)
      .then((x) => { if (!live) return; setD(x); setSubject(x.subject); setBody(x.body); })
      .catch((e) => live && setErr(ERR[e.code] || e.detail || "초안을 만들지 못했어요."));
    return () => { live = false; };
  }, [req]);

  const close = () => { ref.current?.close(); onClose(); };
  const send = async () => {
    setBusy(true); setErr(null);
    try {
      const r = await mailSend(d.draft_id, subject, body);
      toast(r.transport === "gmail" ? `${r.dept_label}에 메일을 보냈어요` : `${r.dept_label} 메일을 보낸 메일함에 기록했어요 (실제 발송 안 함)`);
      onSent(req.seq, r);
      close();
    } catch (e) {
      setErr(ERR[e.code] || e.detail || "보내지 못했어요. 잠시 후 다시 눌러 주세요.");
      setBusy(false);
    }
  };

  return (
    <dialog className="help mail-dlg" ref={ref} aria-labelledby="mail-t" onCancel={(e) => { e.preventDefault(); if (!busy) close(); }}>
      <div className="help-head"><h2 id="mail-t"><Ic n="mail" />송금 요청 메일</h2>
        <button className="btn btn-text btn-sm" onClick={close} disabled={busy} aria-label="닫기">닫기</button></div>
      <div className="mail-body">
        {req && <p className="mail-todo">할 일: {req.text}</p>}
        {!d && !err && <p className="mail-wait">초안을 만드는 중…</p>}
        {d && <>
          {d.already_sent && <div className="mail-note warn"><Ic n="warn" />이 할 일은 {hhmm(d.already_sent.sent_at)}에 이미 보냈어요. 다시 보내면 한 통 더 가요.</div>}
          {d.warnings?.length > 0 && <div className="mail-note warn"><Ic n="warn" /><div><b>보내기 전에 확인하세요</b>{d.warnings.map((w) => <div key={w}>· {w}</div>)}</div></div>}
          <div className="mail-mode" role="tablist" aria-label="보기 방식">
            <button role="tab" aria-selected={!edit} className={!edit ? "on" : ""} onClick={() => setEdit(false)} disabled={busy}>보낼 내용 보기</button>
            <button role="tab" aria-selected={edit} className={edit ? "on" : ""} onClick={() => setEdit(true)} disabled={busy}>내용 고치기</button>
          </div>
          {!edit ? (
            /* 받는 사람이 메일함에서 보게 될 모양 그대로 (보내는 사람·받는 사람·제목·본문·원문 1쪽) */
            <div className="mail-preview" aria-label="보낼 메일 미리보기">
              <div className="mp-head">
                <div><span>보내는 사람</span><b>TradePilot</b></div>
                <div><span>받는 사람</span><b>{d.dept_label} &lt;{d.to}&gt;</b></div>
                <div><span>제목</span><b className="mp-subj">{subject}</b></div>
              </div>
              <div className="mp-body">{body}</div>
              {d.has_image && pageSrc && <div className="mp-img"><p>원문 1쪽</p><img src={pageSrc} alt="원문 1쪽" /></div>}
              {d.has_image && !pageSrc && <p className="mail-hint mail-img"><Ic n="checkCircle" />본문 아래에 원문 1쪽 이미지가 함께 들어가요.</p>}
            </div>
          ) : <>
            <label className="mail-f"><span>받는 사람 (바꿀 수 없음)</span><input value={`${d.dept_label} <${d.to}>`} readOnly /></label>
            <label className="mail-f"><span>제목</span><input value={subject} onChange={(e) => setSubject(e.target.value)} disabled={busy} /></label>
            <label className="mail-f"><span>본문</span><textarea rows={14} value={body} onChange={(e) => setBody(e.target.value)} disabled={busy} /></label>
            {d.has_image && <p className="mail-hint mail-img"><Ic n="checkCircle" />원문 1쪽 이미지는 본문 아래에 그대로 들어가요.</p>}
          </>}
          <p className="mail-hint">{d.transport === "gmail" ? "[전송]을 누르면 위 내용 그대로 실제 메일로 보내요." : "지금은 실제로 보내지 않고 보낸 메일함에만 기록해요."} 금액·계좌·기한은 문서에서 읽은 값이에요. 원문과 맞는지 확인하세요.</p>
        </>}
        {err && <div className="mail-note err"><Ic n="alert" />{err}</div>}
      </div>
      <div className="mail-foot">
        <button className="btn btn-ghost" onClick={close} disabled={busy}>취소</button>
        <button className="btn btn-primary" onClick={send} disabled={!d || busy || !subject.trim() || !body.trim()}><Ic n="mail" />{busy ? "보내는 중…" : "전송"}</button>
      </div>
    </dialog>
  );
}
