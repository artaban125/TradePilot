/* 화면 흐름: S1 시작·업로드 → S2 처리 중 → S3 결과 / S4 오류
 * 모양·동작은 members/hbj/ux/prototype_v2/ui_v2.3.html + app_v2.3.js 를 옮겼다. 데이터는 백엔드 API (backend/API.md).
 */
import { useEffect, useRef, useState } from "react";
import * as api from "./api/client.js";
import { fromResult } from "./adapters/fromResult.js";
import { Ic } from "./ui/icons.jsx";
import { HelpDialog, Tip, Toasts, toast } from "./ui/common.jsx";
import Upload, { checkFile } from "./screens/Upload.jsx";
import Processing from "./screens/Processing.jsx";
import Result from "./screens/Result.jsx";
import ErrorScreen from "./screens/ErrorScreen.jsx";

const POLL_MS = 500;
const UPLOAD_MSG = {
  ERR_UNSUPPORTED_FILE: (d) => ({ title: `${(d || "").replace(".", "").toUpperCase() || "이"} 파일은 지원하지 않아요`, msg: "PDF나 JPG·PNG 이미지로 저장해서 다시 올려 주세요." }),
  ERR_EMPTY: () => ({ title: "빈 파일이에요", msg: "파일 크기가 0바이트예요. 저장이 끝난 파일인지 확인하고 다시 올려 주세요." }),
  ERR_TOO_LARGE: (d) => ({ title: "파일이 20MB보다 커요", msg: `지금 파일은 ${d || "20MB 넘음"}이에요. 해상도를 낮춰 스캔하거나 PDF를 압축해서 올려 주세요.` })
};

export default function App() {
  const [scr, setScr] = useState("upload");      // upload | proc | result | err
  const [health, setHealth] = useState({ state: "check" });
  const [file, setFile] = useState(null);
  const [fileErr, setFileErr] = useState(null);
  const [starting, setStarting] = useState(false);
  const [job, setJob] = useState(null);          // { id, fileName }
  const [st, setSt] = useState(null);            // 마지막 /status (+ at: 받은 시각)
  const [stepTimes, setStepTimes] = useState([]);
  const [view, setView] = useState(null);
  const [err, setErr] = useState(null);          // { kind, code, detail, ... }
  const stepStart = useRef({});

  /* 서버 상태: 시작 화면에 있는 동안 3초마다 */
  useEffect(() => {
    if (scr !== "upload") return;
    let stop = false, t;
    const tick = async () => { const h = await api.health(); if (stop) return; setHealth(h); t = setTimeout(tick, h.state === "ok" ? 5000 : 3000); };
    tick();
    return () => { stop = true; clearTimeout(t); };
  }, [scr]);
  useEffect(() => { if (scr === "upload") document.title = "TradePilot · 무역 서류 정리"; }, [scr]);

  /* 처리 중에 창을 닫으려 하면 한 번 묻는다 */
  useEffect(() => {
    const fn = (e) => { if (scr === "proc") { e.preventDefault(); e.returnValue = ""; } };
    window.addEventListener("beforeunload", fn);
    return () => window.removeEventListener("beforeunload", fn);
  }, [scr]);

  function pick(f) {
    if (scr !== "upload") return;                // 처리 중·결과 화면에서는 새 파일을 받지 않는다
    setFile(f);
    setFileErr(checkFile(f));
  }

  async function start(f = file) {
    if (!f || starting) return;
    setStarting(true);
    try {
      const j = await api.analyze(f);
      setJob(j); setSt(null); setView(null); setErr(null); setStepTimes([]); stepStart.current = {};
      setScr("proc");
    } catch (e) {
      if (UPLOAD_MSG[e.code]) { setFileErr(UPLOAD_MSG[e.code](e.detail)); setScr("upload"); }
      else if (e.code === "NOT_READY") { toast("분석 모델을 아직 불러오는 중이에요. 잠시 후 다시 눌러 주세요."); setScr("upload"); }
      else { setErr({ kind: api.ERROR_MAP[e.code] || "server", code: e.code, detail: e.detail, ...e.extra }); setScr("err"); }
    } finally {
      setStarting(false);
    }
  }

  /* 처리 중: /status 를 짧게 물어보고, 끝나면 /result */
  useEffect(() => {
    if (scr !== "proc" || !job) return;
    let stop = false, t;
    const tick = async () => {
      try {
        const s = await api.status(job.id);
        if (stop) return;
        const now = Date.now();
        setSt({ ...s, at: now });
        // 단계 걸린 시간: 화면 단계가 바뀐 순간을 기록
        const ss = stepStart.current;
        if (s.step >= 0 && ss[s.step] == null) {
          for (let i = 0; i <= s.step; i++) ss[i] ??= now;   // 건너뛴 단계(너무 빨리 끝남)는 0초
          setStepTimes(() => [0, 1, 2, 3].map((i) => (ss[i] != null && (ss[i + 1] != null || s.step > i) ? ((ss[i + 1] ?? now) - ss[i]) / 1000 : null)));
        }
        if (s.cancelled) return;
        if (s.error) { setErr({ kind: api.ERROR_MAP[s.error.code] || "server", ...s.error }); setScr("err"); return; }
        if (s.done) {
          const res = await api.result(job.id);
          if (stop) return;
          const v = fromResult(res, { today: health.today });
          setView(v);
          setTimeout(() => { if (!stop) setScr("result"); }, 700);
          return;
        }
        t = setTimeout(tick, POLL_MS);
      } catch (e) {
        if (!stop) { setErr({ kind: "server", code: e.code || "NETWORK", detail: e.detail }); setScr("err"); }
      }
    };
    tick();
    return () => { stop = true; clearTimeout(t); };
  }, [scr, job]); // eslint-disable-line react-hooks/exhaustive-deps

  function cancel() {
    if (job) api.cancel(job.id);
    setScr("upload");
    toast("분석을 취소했어요. 올린 파일은 그대로 있어요.");
  }
  function newDoc() { setFile(null); setFileErr(null); setJob(null); setView(null); setScr("upload"); }

  const pageSrc = job ? api.pageUrl(job.id) : null;
  return (
    <div className="shell">
      <section className="view">
        <div className="app">
          <header className="app-bar">
            <div className="brand"><span className="brand-mark"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M3 11.5 8 3l5 8.5" /><path d="M5.2 8h5.6" /><path d="M2 13.5h12" /></svg></span>TradePilot</div>
            <div className="bar-doc">{scr === "result" && view && <>
              <button className="btn btn-ghost btn-sm" onClick={newDoc}><Ic n="back" />새 문서</button><span className="sep" />
              <b className="bd-file" title={view.file}>{view.file}</b><span className="pill pill-accent">{view.docBadge}</span>
              <button className="btn btn-ghost btn-sm bd-print" onClick={() => window.print()} title="인쇄하거나 PDF로 저장"><Ic n="print" /><span>인쇄·PDF</span></button>
            </>}</div>
            <button className="btn btn-text btn-sm bar-help" data-help><Ic n="help" /><span>도움말</span></button>
            <span className="secure"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.6"><rect x="3" y="7" width="10" height="7" rx="1.5" /><path d="M5.5 7V5a2.5 2.5 0 0 1 5 0v2" /></svg>사내 서버에서만 처리<span className="long">&nbsp;· 외부 전송 없음</span></span>
          </header>
          <main className={"app-main scr-" + scr} aria-live="polite">
            {scr === "upload" && <Upload health={health.state} file={file} fileErr={fileErr} onPick={pick} onStart={() => start()} starting={starting} />}
            {scr === "proc" && <Processing fileName={job?.fileName} st={st} stepTimes={stepTimes} view={view} pageSrc={pageSrc} onCancel={cancel} />}
            {scr === "result" && view && <Result v={view} pageSrc={pageSrc} file={file} />}
            {scr === "err" && <ErrorScreen kind={err?.kind} err={err} fileName={job?.fileName || file?.name || ""} jobId={job?.id}
              onRetry={() => { setScr("upload"); start(file); }} onUpload={newDoc} />}
          </main>
        </div>
      </section>
      <Tip />
      <HelpDialog />
      <Toasts />
    </div>
  );
}
