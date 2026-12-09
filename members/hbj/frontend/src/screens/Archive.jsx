/* S5 문서 보관함 (hbj 12.04) — 설계: members/hbj/ux/문서보관함_설계.md
 * 두 보기: 문서 목록 | 남은 할 일(모든 문서의 안 한 일, 기한 순). 체크하면 바로 저장.
 */
import { useEffect, useMemo, useState } from "react";
import { Ic } from "../ui/icons.jsx";
import { toast } from "../ui/common.jsx";
import { fromResult, causeList, causeText, causeTone } from "../adapters/fromResult.js";
import { listDocuments, deleteDocument, setChecked, onArchiveChange, clearArchive } from "../store/archive.js";

const money = (n) => (n == null ? "—" : n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }));
const when = (iso) => { const d = new Date(iso); const p = (n) => String(n).padStart(2, "0"); return `${d.getFullYear()}.${p(d.getMonth() + 1)}.${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`; };
const dText = (dd) => (dd == null ? null : dd < 0 ? `${-dd}일 지남` : dd === 0 ? "오늘" : `D-${dd}`);
const BUCKETS = [["err", "검산 오류"], ["late", "기한 지남"], ["soon", "7일 이내"], ["later", "기한 명시 작업"], ["none", "기한 미표기"]];
const PER = 8;    // 한 쪽에 보이는 수(할 일 묶음마다, 문서 목록도 같게)

/* < 1/n > 쪽 넘기기 (할 일 묶음·문서 목록 공용) */
function Pager({ cur, pages, onGo, label }) {
  if (pages <= 1) return null;
  return (
    <span className="ar-pager" aria-label={label}>
      <button onClick={() => onGo(-1)} disabled={cur === 0} aria-label="이전 쪽"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M10 3.5 5.5 8l4.5 4.5" /></svg></button>
      <span className="num"><b>{cur + 1}</b>/{pages}</span>
      <button onClick={() => onGo(1)} disabled={cur === pages - 1} aria-label="다음 쪽"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="m6 3.5 4.5 4.5L6 12.5" /></svg></button>
    </span>
  );
}
const bucketOf = (t) => (t.docErr.length ? "err" : t.dday == null ? "none" : t.dday < 0 ? "late" : t.dday <= 7 ? "soon" : "later");

/* 검산 원인 꼬리표: "금액 오류 2" (오류는 빨강, 주의는 노랑) */
export function CausePills({ causes, max = 9 }) {
  const xs = causes.slice(0, max), rest = causes.length - xs.length;
  return <>{xs.map((c) => <span key={c.l} className={"pill pill-" + causeTone(c)}>
    {causeTone(c) !== "mute" && <Ic n={c.sev === "error" ? "alert" : "warn"} />}{c.l}{c.n > 1 ? ` ${c.n}` : ""}</span>)}
    {rest > 0 && <span className="pill pill-mute">외 {rest}</span>}</>;
}

/** 저장된 문서 → 목록 한 줄과 할 일들 */
export function summarize(doc, today) {
  const v = fromResult(doc.result, { today });
  const done = (k) => !!doc.checks?.[k.replace(/^c/, "")]?.done;
  const docErr = v.causes.filter((c) => c.sev === "error");     // 검산 오류가 있는 문서의 할 일은 '검산 오류' 묶음으로
  const todos = v.checklist.map((x) => ({ ...x, done: done(x.key), seq: x.key.replace(/^c/, ""), docId: doc.id, fileName: doc.fileName, docBadge: v.docBadge, docErr }));
  const k = v.summary.key;
  return {
    id: doc.id, fileName: doc.fileName, analyzedAt: doc.analyzedAt, kind: v.kind, badge: v.docBadge,
    number: v.groups.flatMap((g) => g.rows).find((r) => r.f === "number")?.v || "",
    party: v.summary.from?.name || "", total: v.summary.total, currency: v.currency, totalBad: !!v.summary.totalBad,
    keyLabel: k.label, keyValue: k.value, dday: k.dday, keyEst: !!(k.estimated || k.conflict),
    errN: v.issues.filter((x) => x.sev === "error").length, issueN: v.issues.length, causes: v.causes,
    todos, open: todos.filter((t) => !t.done).length
  };
}

export default function Archive({ today, onOpen, onUpload, initFlt, look = "2" }) {
  const root = "ar" + (look === "2" ? " ar-v2" : "");   // 스타일 1(기존) | 2(홈과 통일), 관리자 콘솔에서 바꿈
  const [docs, setDocs] = useState(null);
  const [mode, setMode] = useState("docs");          // docs | tasks
  const [q, setQ] = useState("");
  const [flt, setFlt] = useState(initFlt || "all");             // 문서: all | open | soon | issue (위 요약 카드로 고름)
  const [sort, setSort] = useState(initFlt === "soon" ? "due" : "recent");        // recent | due
  const [showDone, setShowDone] = useState(false);
  const [pg, setPg] = useState({});                  // 묶음별 쪽 번호 { late: 0, ... }
  const [dpg, setDpg] = useState(0);                 // 문서 목록 쪽 번호

  useEffect(() => {
    document.title = "문서 보관함 · TradePilot";
    const load = () => listDocuments().then(setDocs).catch(() => setDocs([]));
    load();
    return onArchiveChange(load);
  }, []);

  useEffect(() => setPg({}), [q, showDone]);   // 거르기가 바뀌면 첫 쪽부터
  useEffect(() => setDpg(0), [flt, q, sort]);

  const rows = useMemo(() => (docs || []).map((d) => { try { return summarize(d, today); } catch { return null; } }).filter(Boolean), [docs, today]);
  const ql = q.trim().toLowerCase();
  const match = (r) => !ql || [r.fileName, r.number, r.party].some((s) => String(s || "").toLowerCase().includes(ql));

  const allTodos = rows.flatMap((r) => r.todos.map((t) => ({ ...t, dday: t.dday })));
  const openTodos = allTodos.filter((t) => !t.done);
  const soonN = openTodos.filter((t) => t.dday != null && t.dday <= 7).length;
  const issueDocs = rows.filter((r) => r.issueN > 0).length;
  const docCauses = causeText(causeList(rows.flatMap((r) => r.causes.map((c) => ({ cause: c.l, sev: c.sev })))), 2);   // 원인별 문서 수
  const openDocs = rows.filter((r) => r.open > 0).length;

  const soonDoc = (r) => r.todos.some((t) => !t.done && t.dday != null && t.dday <= 7);
  const FLT = { open: ["남은 할 일이 있는 문서", (r) => r.open > 0], soon: ["기한 7일 이내 문서", soonDoc], issue: ["검산 오류·주의 문서", (r) => r.issueN > 0] };
  const pick = (f) => { setMode("docs"); setFlt((cur) => (cur === f ? "all" : f)); if (f === "soon") setSort("due"); };

  let list = rows.filter(match).filter((r) => flt === "all" || FLT[flt][1](r));
  if (sort === "due") list = [...list].sort((a, b) => (a.dday ?? 1e9) - (b.dday ?? 1e9));
  const dPages = Math.ceil(list.length / PER), dCur = Math.max(0, Math.min(dpg, dPages - 1));
  const shown = list.slice(dCur * PER, dCur * PER + PER);

  const tasks = (showDone ? allTodos : openTodos)
    .filter((t) => !ql || [t.t, t.fileName].some((s) => s.toLowerCase().includes(ql)))
    .sort((a, b) => (a.dday ?? 1e9) - (b.dday ?? 1e9));

  const toggle = async (t, on) => {
    await setChecked(t.docId, t.seq, on);
    if (on) toast("한 일로 표시했어요");
  };
  const clearAll = async () => {
    if (!window.confirm(`문서 보관함을 모두 비울까요?\n문서 ${rows.length}건의 결과·원문·체크 기록이 지워지고 되돌릴 수 없어요.`)) return;
    await clearArchive();
    toast("문서 보관함을 비웠어요");
  };
  const del = async (r) => {
    if (!window.confirm(`'${r.fileName}'을(를) 보관함에서 지울까요?\n분석 결과와 체크 기록이 함께 지워져요.`)) return;
    await deleteDocument(r.id);
    toast("보관함에서 지웠어요");
  };

  if (docs === null) return <div className={root}><p className="muted">보관함을 여는 중…</p></div>;
  if (!rows.length) return (
    <div className={root + " ar-empty"}>
      <div className="card ar-empty-card"><span className="ar-empty-ic"><Ic n="doc" /></span><h2>아직 보관한 문서가 없어요</h2>
        <p>시연 문서를 분석하면 여기에 저장돼요. 체크리스트에서 한 일과 남은 일도 함께 남아요.<br />실제 회사 문서는 저장하지 않아요.</p>
        <button className="btn btn-primary" onClick={onUpload}><Ic n="upload" />문서 불러오기</button></div>
    </div>
  );

  return (
    <div className={root}>
      <div className="ar-head">
        <div><h2>문서 보관함</h2><p className="ar-sub">분석한 문서 {rows.length}건 · 남은 할 일 {openTodos.length}개 <span className="ar-local" title="시연 문서만 사내 서버 보관함에 저장돼요. 실제 회사 문서는 저장하지 않아요">시연 문서만 · 사내 서버 보관함</span>
          <button className="btn btn-text btn-sm ar-clear" onClick={clearAll}><Ic n="trash" />보관함 비우기</button></p></div>
        <label className="ar-search"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round"><circle cx="7" cy="7" r="4.5" /><path d="m10.5 10.5 3 3" /></svg>
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder={mode === "docs" ? "파일 이름 · 번호 · 거래처 검색" : "할 일 · 파일 이름 검색"} aria-label="검색" /></label>
      </div>

      <div className="ar-stats">
        <button className="card ar-stat" aria-pressed={mode === "docs" && flt === "open"} onClick={() => pick("open")}>
          <span className="k">남은 할 일</span><b className="num">{openTodos.length}<small>개</small></b><span className="s">문서 {openDocs}건</span></button>
        <button className={"card ar-stat" + (soonN ? " warn" : "")} aria-pressed={mode === "docs" && flt === "soon"} onClick={() => pick("soon")}>
          <span className="k">기한 7일 이내</span><b className="num">{soonN}<small>개</small></b><span className="s">문서 {rows.filter(soonDoc).length}건 · 기한 지난 일 포함</span></button>
        <button className={"card ar-stat" + (issueDocs ? " danger" : "")} aria-pressed={mode === "docs" && flt === "issue"} onClick={() => pick("issue")}>
          <span className="k">검산 오류·주의 문서</span><b className="num">{issueDocs}<small>건</small></b><span className="s">{docCauses || "금액·날짜 오류, 기한 없음 등"}</span></button>
      </div>

      <nav className="rnav ar-nav" role="tablist" aria-label="보관함 보기">
        {[["docs", "문서", rows.length], ["tasks", "남은 할 일", openTodos.length]].map(([id, name, n]) => (
          <button key={id} role="tab" aria-selected={mode === id} onClick={() => setMode(id)}>{name}<span className="n">{n}</span></button>))}
      </nav>

      {mode === "docs" ? (
        <section className="card ar-list">
          <div className="ar-tools">
            <span className="ar-filter">{flt === "all" ? <>전체 문서 <b>{list.length}</b>건</>
              : <><span className="pill pill-accent">{FLT[flt][0]}</span><b>{list.length}</b>건<button className="btn btn-text btn-sm" onClick={() => setFlt("all")}>전체 보기</button></>}</span>
            <span className="ar-tr">
              <span className="seg">{[["recent", "최근 분석순"], ["due", "기한 가까운순"]].map(([s, l]) => <button key={s} aria-pressed={sort === s} onClick={() => setSort(s)}>{l}</button>)}</span>
              <Pager cur={dCur} pages={dPages} label="문서 목록 쪽 넘기기" onGo={(d) => setDpg(Math.max(0, Math.min(dPages - 1, dCur + d)))} />
            </span>
          </div>
          {list.length ? shown.map((r) => {
            const pct = r.todos.length ? ((r.todos.length - r.open) / r.todos.length) * 100 : 0;
            return (
              <div key={r.id} className="ar-row" role="button" tabIndex={0} onClick={() => onOpen(r.id)} onKeyDown={(e) => { if (e.key === "Enter") onOpen(r.id); }}>
                <span className="ar-ic"><Ic n="doc" /></span>
                <div className="ar-main">
                  <div className="ar-t"><b title={r.fileName}>{r.fileName}</b><span className="pill pill-accent">{r.badge}</span>{r.party && <span className="ar-party">{r.party}</span>}</div>
                  <div className="ar-m">
                    <span className={"num" + (r.totalBad ? " bad" : "")}>{money(r.total)} {r.currency}</span>
                    <span className="dot" />{r.keyLabel} <span className="num">{r.keyValue}</span>
                    {r.keyEst ? <span className="pill pill-warn">추정</span> : r.dday != null && <span className={"pill " + (r.dday <= 7 ? "pill-warn" : "pill-mute")}>{dText(r.dday)}</span>}
                    <CausePills causes={r.causes} />
                  </div>
                </div>
                <div className="ar-prog" title={`할 일 ${r.todos.length}개 중 ${r.todos.length - r.open}개 완료`}>
                  <span>{r.open ? <>남은 할 일 <b>{r.open}</b></> : <><Ic n="checkCircle" />모두 완료</>}</span>
                  <span className="bar"><i style={{ width: pct + "%" }} /></span>
                </div>
                <span className="ar-when">{when(r.analyzedAt)}</span>
                <button className="ar-del" onClick={(e) => { e.stopPropagation(); del(r); }} aria-label={`${r.fileName} 지우기`} title="보관함에서 지우기"><Ic n="trash" /></button>
              </div>
            );
          }) : <div className="empty-row ar-none">조건에 맞는 문서가 없어요</div>}
        </section>
      ) : (
        <section className="card ar-list" id="sec-todo">
          <div className="ar-tools">
            <label className="ar-done"><input type="checkbox" className="cb" checked={showDone} onChange={(e) => setShowDone(e.target.checked)} />완료한 일도 보기</label>
          </div>
          {tasks.length ? BUCKETS.map(([b, name]) => {
            const all = tasks.filter((t) => bucketOf(t) === b);
            if (!all.length) return null;
            const pages = Math.ceil(all.length / PER), cur = Math.min(pg[b] || 0, pages - 1);
            const g = all.slice(cur * PER, cur * PER + PER);
            const go = (d) => setPg((p) => ({ ...p, [b]: Math.max(0, Math.min(pages - 1, cur + d)) }));
            return (
              <div key={b} className={"ar-bucket b-" + b}><div className="ar-bh">{name}<span>{all.length}</span>
                <Pager cur={cur} pages={pages} label={`${name} 쪽 넘기기`} onGo={go} /></div>
                {g.map((t) => (
                  /* 12-09: 체크는 체크박스로만. 나머지를 누르면 그 할 일이 있는 결과 화면(할 일 탭, 그 줄 강조)을 연다 */
                  <div key={t.docId + t.key} className={"todo ar-go" + (t.done ? " checked" : "")} role="button" tabIndex={0}
                    title="이 할 일이 있는 결과 보기" onClick={() => onOpen(t.docId, "todo", t.key)}
                    onKeyDown={(e) => { if (e.target === e.currentTarget && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); onOpen(t.docId, "todo", t.key); } }}>
                    <input type="checkbox" className="cb" id={`ar-${t.docId}-${t.key}`} checked={t.done} onClick={(e) => e.stopPropagation()} onChange={(e) => toggle(t, e.target.checked)} aria-label={t.t} />
                    <div><div className="tt">{!t.act && <span className="tag" title="처리하기 전에 확인할 것">확인</span>} {t.t}</div></div>
                    <div className="right">{b === "err" && <CausePills causes={t.docErr} />}
                      {t.due && <span className={"date-chip" + (t.dday != null && t.dday <= 7 ? " soon" : "")}>{t.dday != null ? `${dText(t.dday)} · ` : ""}{t.due}</span>}</div>
                    <span />
                    <div className="src">문서: <button onClick={(e) => { e.stopPropagation(); onOpen(t.docId, "todo", t.key); }}>{t.fileName}</button></div>
                  </div>
                ))}
              </div>
            );
          }) : <div className="empty-row ar-none">{openTodos.length || showDone ? "조건에 맞는 할 일이 없어요" : "남은 할 일이 없어요. 모두 끝냈어요"}</div>}
        </section>
      )}
    </div>
  );
}
