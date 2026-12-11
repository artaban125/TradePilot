/* 화면 흐름: S0 홈 → [문서 불러오기] 팝업(S1 업로드) → S2 처리 중 → S3 결과 / S4 오류, S5 문서 보관함 (상단 버튼으로 어디서나)
 * 모양·동작은 members/hbj/ux/prototype_v2/ui_v2.3.html + app_v2.3.js 를 옮겼다. 데이터는 백엔드 API (backend/API.md).
 * 보관함: 분석이 끝나면 서버가 시연 문서만 자동 저장(backend/src/archive.py), 화면은 store/archive.js 로 읽고 체크한다. 설계는 members/hbj/ux/문서보관함_설계.md
 */
import { useEffect, useRef, useState } from "react";
import * as api from "./api/client.js";
import { fromResult, isAction } from "./adapters/fromResult.js";
import { Ic } from "./ui/icons.jsx";
import { HelpDialog, Tip, Toasts, toast } from "./ui/common.jsx";
import Upload, { checkFile } from "./screens/Upload.jsx";
import Home from "./screens/Home.jsx";
import Brand from "./ui/Brand.jsx";
import Processing from "./screens/Processing.jsx";
import Result from "./screens/Result.jsx";
import ErrorScreen from "./screens/ErrorScreen.jsx";
import Archive from "./screens/Archive.jsx";
import AdminConsole from "./ui/AdminConsole.jsx";
import mockInv from "./mocks/result_inv.json";
import mockErr from "./mocks/result_err.json";
import mockCond from "./mocks/result_cond.json";
import mockPo from "./mocks/result_po.json";
import { findSaved, getDocument, setChecked, listDocuments, onArchiveChange, checksToCk, clearArchive } from "./store/archive.js";

const POLL_MS = 500;
const MOCKS = { inv: mockInv, err: mockErr, cond: mockCond, po: mockPo };   // 관리자 콘솔 결과 시나리오
const UPLOAD_MSG = {
  ERR_UNSUPPORTED_FILE: (d) => ({ title: `${(d || "").replace(".", "").toUpperCase() || "이"} 파일은 지원하지 않아요`, msg: "PDF나 JPG·PNG 이미지로 저장해서 다시 올려 주세요." }),
  ERR_EMPTY: () => ({ title: "빈 파일이에요", msg: "파일 크기가 0바이트예요. 저장이 끝난 파일인지 확인하고 다시 올려 주세요." }),
  ERR_TOO_LARGE: (d) => ({ title: "파일이 20MB보다 커요", msg: `지금 파일은 ${d || "20MB 넘음"}이에요. 해상도를 낮춰 스캔하거나 PDF를 압축해서 올려 주세요.` })
};

export default function App() {
  const [scr, setScr] = useState("home");        // home | proc | result | err | archive
  const [upOpen, setUpOpen] = useState(false);   // 문서 불러오기 팝업
  const [homeVar, setHomeVar] = useState("b");   // 홈 시안: b(소개+특징) 확정(12-07). a(소개+현황)는 관리자 콘솔에서만
  const [arLook, setArLook] = useState("2");     // 화면 스타일(홈 제외: 보관함·결과·처리 중·오류) 1(기존) | 2(홈과 통일), 관리자 콘솔에서 바꿈
  const [arFlt, setArFlt] = useState(null);      // 홈 현황 카드로 보관함을 열 때 처음 거르기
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
  const jobRef = useRef(null);                   // 지금 화면의 작업 id (보관함 확인 결과가 늦게 와도 다른 문서에 붙지 않게)
  jobRef.current = job?.id || null;
  const [saved, setSaved] = useState(null);      // 결과 화면의 보관함 문서 { id, checks, page(url), tab }. null = 보관함에 없음
  const [openN, setOpenN] = useState(0);         // 보관함 전체의 남은 할 일 수 (상단 버튼 숫자)
  const [scn, setScn] = useState(null);          // 관리자 콘솔: 보고 있는 예시 결과
  const [healthForce, setHealthForce] = useState(null);   // 관리자 콘솔: 시작 화면 서버 표시 강제 (null = 실제 값)
  const [backTo, setBackTo] = useState("home");  // 결과 화면 뒤로 가기: 들어오기 전 화면 home | archive
  const today = health.today || new Date().toISOString().slice(0, 10);

  /* 상단 버튼 숫자: 보관함이 바뀔 때마다 다시 센다 */
  useEffect(() => {
    const count = () => listDocuments().then((ds) => setOpenN(ds.reduce((a, d) => a + (d.result?.checklist || []).filter((c, i) => isAction(c) && !d.checks?.[i]?.done).length, 0))).catch(() => {});
    count();
    return onArchiveChange(count);
  }, []);
  /* 보관함에서 연 원문 이미지 주소는 다른 문서로 갈 때 놓아 준다 */
  useEffect(() => () => { if (saved?.page) URL.revokeObjectURL(saved.page); }, [saved]);

  /* 서버 상태: 홈이나 문서 불러오기 팝업에 있는 동안 3초마다 */
  const watchHealth = upOpen || scr === "home";
  useEffect(() => {
    if (!watchHealth) return;
    let stop = false, t;
    const tick = async () => { const h = await api.health(); if (stop) return; setHealth(h); t = setTimeout(tick, h.state === "ok" ? 5000 : 3000); };
    tick();
    return () => { stop = true; clearTimeout(t); };
  }, [watchHealth]);
  useEffect(() => { if (upOpen) document.title = "문서 불러오기 · TradePilot"; else if (scr === "home") document.title = "TradePilot · AI 무역 서류 비서"; }, [upOpen, scr]);
  /* 팝업: Esc로 닫고, 뒤 화면은 스크롤하지 않는다 */
  useEffect(() => {
    if (!upOpen) return;
    const k = (e) => { if (e.key === "Escape" && !starting) setUpOpen(false); };
    addEventListener("keydown", k);
    document.body.classList.add("modal-on");
    return () => { removeEventListener("keydown", k); document.body.classList.remove("modal-on"); };
  }, [upOpen, starting]);

  /* 처리 중에 창을 닫으려 하면 한 번 묻는다 */
  useEffect(() => {
    const fn = (e) => { if (scr === "proc") { e.preventDefault(); e.returnValue = ""; } };
    window.addEventListener("beforeunload", fn);
    return () => window.removeEventListener("beforeunload", fn);
  }, [scr]);

  function pick(f) {
    if (!upOpen) return;                         // 팝업이 열려 있을 때만 새 파일을 받는다
    setFile(f);
    setFileErr(checkFile(f));
  }

  async function start(f = file) {
    if (!f || starting) return;
    setStarting(true);
    try {
      const j = await api.analyze(f);
      setJob(j); setSt(null); setView(null); setErr(null); setStepTimes([]); stepStart.current = {};
      setUpOpen(false); setBackTo("home"); setScr("proc");
    } catch (e) {
      if (UPLOAD_MSG[e.code]) { setFileErr(UPLOAD_MSG[e.code](e.detail)); setUpOpen(true); }
      else if (e.code === "NOT_READY") { toast("분석 모델을 아직 불러오는 중이에요. 잠시 후 다시 눌러 주세요."); setUpOpen(true); }
      else { setErr({ kind: api.ERROR_MAP[e.code] || "server", code: e.code, detail: e.detail, ...e.extra }); setUpOpen(false); setScr("err"); }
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
          // 보관함: 저장은 서버가 한다(시연 문서만). 화면은 저장됐는지만 묻는다
          // 결과 화면으로 넘어간 뒤에 답이 올 수 있으므로 stop 이 아니라 '아직 같은 작업인가'로 거른다
          const jid = job.id;
          findSaved(jid).then((id) => {
            if (jobRef.current !== jid) return;
            if (id) { setSaved({ id, checks: {}, page: null }); toast("시연 문서라 문서 보관함에 저장했어요"); }
            else toast("시연 문서가 아니라서 문서 보관함에 저장하지 않았어요");
          }).catch(() => { if (jobRef.current === jid) toast("문서 보관함에 저장하지 못했어요. 결과는 그대로 볼 수 있어요."); });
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
    setScr("home"); setUpOpen(true);
    toast("분석을 취소했어요. 올린 파일은 그대로 있어요.");
  }
  function reset() { setScn(null); setFile(null); setFileErr(null); setJob(null); setView(null); setSaved(null); }
  /* 로고: 홈으로 */
  function goHome() { reset(); setUpOpen(false); setScr("home"); }
  function goBack() { if (backTo === "archive") { reset(); goArchive(); } else goHome(); }
  /* 문서 불러오기: 지금 화면 위에 팝업. 처리 중이면 멈추고 홈 위에 띄운다 */
  function openUpload() { leave(() => { setFile(null); setFileErr(null); if (scr === "proc") { reset(); setScr("home"); } setUpOpen(true); }); }
  function goArchive(f = null) { leave(() => { setUpOpen(false); setArFlt(f); setScr("archive"); }); }

  /* 상단 버튼으로 옮겨 갈 때: 분석 중이면 한 번 묻고 멈춘다 */
  function leave(go) {
    if (scr === "proc") {
      if (!window.confirm("분석을 멈추고 이동할까요?\n지금까지 처리한 내용은 저장되지 않아요.")) return;
      if (job) api.cancel(job.id);
    }
    go();
  }
  /* 보관함에서 문서 열기: 다시 분석하지 않고 저장된 결과·원문·체크로 결과 화면을 그린다 */
  async function openSaved(id, tab, focus) {
    const d = await getDocument(id);
    if (!d) { toast("문서를 찾지 못했어요"); return; }
    const v = fromResult(d.result, { today });
    const f = d.original ? new File([d.original], d.fileName, { type: d.original.type }) : null;
    if (scr !== "result") setBackTo(scr === "archive" ? "archive" : "home");
    setJob(null); setFile(f); setView(v);
    setSaved({ id, checks: d.checks, page: d.page ? URL.createObjectURL(d.page) : null, tab, focus });
    setScr("result");
  }
  /* 관리자 콘솔 */
  const admin = {
    scr, scn, errKind: err?.kind, healthForce,
    arLook, onArLook: setArLook,
    homeVar, onHomeVar: (k) => { setHomeVar(k); leave(goHome); },
    onScreen: (s) => (s === "upload" ? openUpload() : s === "archive" ? goArchive() : leave(goHome)),
    onScenario: (k) => leave(() => { if (scr !== "result") setBackTo(scr === "archive" ? "archive" : "home"); setJob(null); setFile(null); setSaved(null); setScn(k); setView(fromResult(MOCKS[k], { today })); setScr("result"); }),
    onError: (k) => leave(() => { setErr({ kind: k, code: "DEMO", detail: "관리자 콘솔 미리보기", pages: 3 }); setScr("err"); }),
    onHealth: (h) => { setHealthForce(h); if (!upOpen) openUpload(); },
    onClear: async () => { if (!window.confirm("문서 보관함을 모두 비울까요?\n되돌릴 수 없어요.")) return; await clearArchive(); toast("문서 보관함을 비웠어요"); }
  };
  const onCheck = (key, on) => { if (saved?.id) setChecked(saved.id, key.replace(/^c/, ""), on); };

  const pageSrc = saved?.page || (job ? api.pageUrl(job.id) : null);
  return (
    <div className="shell">
      <section className="view">
        <div className={"app" + (scr === "home" ? " no-bar" : "") + (arLook === "2" ? " look2" : "")}>
          {scr !== "home" && <header className="app-bar">
            <Brand onClick={() => leave(goHome)} />
            {scr === "result" && <button className="btn btn-ghost btn-sm bar-back" onClick={goBack} aria-label="뒤로 가기" title={backTo === "archive" ? "문서 보관함으로 돌아가요" : "처음 화면으로 돌아가요"}>
              <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M13 8H3.5M7.5 4l-4 4 4 4" /></svg>
            </button>}
            <div className="bar-doc">{scr === "result" && view && <>
              <span className="sep" /><b className="bd-file" title={view.file}>{view.file}</b><span className="pill pill-accent">{view.docBadge}</span>
            </>}</div>
            <nav className="bar-nav" aria-label="메뉴">
              <button className="btn btn-ghost btn-sm" aria-current={upOpen ? "page" : undefined} onClick={openUpload} title="새 문서를 올려 분석해요"><Ic n="upload" /><span>문서 불러오기</span></button>
              <button className="btn btn-ghost btn-sm" aria-current={scr === "archive" && !upOpen ? "page" : undefined} onClick={() => goArchive()} title="분석한 문서와 남은 할 일을 봐요">
                <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round"><rect x="2" y="3" width="12" height="3.2" rx="1" /><path d="M3 6.2v6.3a1 1 0 0 0 1 1h8a1 1 0 0 0 1-1V6.2" /><path d="M6.5 9h3" strokeLinecap="round" /></svg>
                <span>문서 보관함</span>{openN > 0 && <span className="bar-n" aria-label={`남은 할 일 ${openN}개`}>{openN}</span>}</button>
              <button className="btn btn-ghost btn-sm bd-print" onClick={() => window.print()} disabled={scr !== "result"} title={scr === "result" ? "인쇄하거나 PDF로 저장" : "결과 화면에서 쓸 수 있어요"}><Ic n="print" /><span>인쇄·PDF</span></button>
            </nav>
            <button className="btn btn-text btn-sm bar-help" data-help><Ic n="help" /><span>도움말</span></button>
            <span className="secure" title="회사 문서는 밖으로 보내지 않아요. 시연 문서만 할 일의 송금 요청 메일을 [전송]했을 때 시연용 메일로 보내요."><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.6"><rect x="3" y="7" width="10" height="7" rx="1.5" /><path d="M5.5 7V5a2.5 2.5 0 0 1 5 0v2" /></svg>사내 서버에서만 처리<span className="long">&nbsp;· 회사 문서 외부 전송 없음</span></span>
          </header>}
          <main className={"app-main scr-" + scr} aria-live="polite">
            {scr === "home" && <Home variant={homeVar} today={today} onUpload={openUpload} onArchive={goArchive} onOpen={openSaved} onHome={goHome} />}
            {scr === "proc" && <Processing fileName={job?.fileName} file={file} st={st} stepTimes={stepTimes} view={view} pageSrc={pageSrc} onCancel={cancel} />}
            {scr === "result" && view && <Result key={job?.id || saved?.id || "demo-" + scn} v={view} pageSrc={pageSrc} file={file}
              checks={checksToCk(saved?.checks)} onCheck={onCheck} initialTab={saved?.tab} focusTodo={saved?.focus} archived={!!saved?.id} />}
            {scr === "archive" && <Archive key={arFlt || "all"} today={today} onOpen={openSaved} onUpload={openUpload} initFlt={arFlt} look={arLook} />}
            {scr === "err" && <ErrorScreen kind={err?.kind} err={err} fileName={job?.fileName || file?.name || ""} jobId={job?.id}
              onRetry={() => start(file)} onUpload={openUpload} />}
          </main>
        </div>
      </section>
      {upOpen && (
        <div className="up-back" onMouseDown={(e) => { if (e.target === e.currentTarget && !starting) setUpOpen(false); }}>
          <div className="up-modal" role="dialog" aria-modal="true" aria-label="문서 불러오기">
            <button className="up-x" onClick={() => setUpOpen(false)} disabled={starting} aria-label="닫기"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"><path d="m4 4 8 8M12 4l-8 8" /></svg></button>
            <Upload health={healthForce || health.state} file={file} fileErr={fileErr} onPick={pick} onStart={() => start()} starting={starting} />
          </div>
        </div>)}
      <Tip />
      <HelpDialog />
      <Toasts />
      <AdminConsole {...admin} />
    </div>
  );
}
