/* S5 문서 보관함 (hbj 12.04) — 설계: members/hbj/ux/문서보관함_설계.md
 * 두 보기: 문서 목록 | 남은 할 일(모든 문서의 안 한 일, 기한 순). 체크하면 바로 저장.
 */
import { useEffect, useMemo, useState } from "react";
import { Ic } from "../ui/icons.jsx";
import { toast } from "../ui/common.jsx";
import { fromResult } from "../adapters/fromResult.js";
import { listDocuments, deleteDocument, setChecked, onArchiveChange, clearArchive } from "../store/archive.js";

const money = (n) => (n == null ? "—" : n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }));
const when = (iso) => { const d = new Date(iso); const p = (n) => String(n).padStart(2, "0"); return `${d.getFullYear()}.${p(d.getMonth() + 1)}.${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`; };
const dText = (dd) => (dd == null ? null : dd < 0 ? `${-dd}일 지남` : dd === 0 ? "오늘" : `D-${dd}`);
const BUCKETS = [["late", "기한 지남"], ["soon", "7일 이내"], ["later", "그 뒤"], ["none", "기한 없음"]];
const bucketOf = (t) => (t.dday == null ? "none" : t.dday < 0 ? "late" : t.dday <= 7 ? "soon" : "later");

/** 저장된 문서 → 목록 한 줄과 할 일들 */
function summarize(doc, today) {
  const v = fromResult(doc.result, { today });
  const done = (k) => !!doc.checks?.[k.replace(/^c/, "")]?.done;
  const todos = v.checklist.map((x) => ({ ...x, done: done(x.key), seq: x.key.replace(/^c/, ""), docId: doc.id, fileName: doc.fileName, docBadge: v.docBadge }));
  const k = v.summary.key;
  return {
    id: doc.id, fileName: doc.fileName, analyzedAt: doc.analyzedAt, kind: v.kind, badge: v.docBadge,
    number: v.groups.flatMap((g) => g.rows).find((r) => r.f === "number")?.v || "",
    party: v.summary.from?.name || "", total: v.summary.total, currency: v.currency, totalBad: !!v.summary.totalBad,
    keyLabel: k.label, keyValue: k.value, dday: k.dday, keyEst: !!(k.estimated || k.conflict),
    errN: v.issues.filter((x) => x.sev === "error").length, issueN: v.issues.length,
    todos, open: todos.filter((t) => !t.done).length
  };
}

export default function Archive({ today, onOpen, onUpload }) {
  const [docs, setDocs] = useState(null);
  const [mode, setMode] = useState("docs");          // docs | tasks
  const [q, setQ] = useState("");
  const [flt, setFlt] = useState("all");             // 문서: all | open | issue | invoice | po
  const [sort, setSort] = useState("recent");        // recent | due
  const [tflt, setTflt] = useState("all");           // 할 일: all | imp | due | check
  const [showDone, setShowDone] = useState(false);

  useEffect(() => {
    document.title = "문서 보관함 · TradePilot";
    const load = () => listDocuments().then(setDocs).catch(() => setDocs([]));
    load();
    return onArchiveChange(load);
  }, []);

  const rows = useMemo(() => (docs || []).map((d) => { try { return summarize(d, today); } catch { return null; } }).filter(Boolean), [docs, today]);
  const ql = q.trim().toLowerCase();
  const match = (r) => !ql || [r.fileName, r.number, r.party].some((s) => String(s || "").toLowerCase().includes(ql));

  const allTodos = rows.flatMap((r) => r.todos.map((t) => ({ ...t, dday: t.dday })));
  const openTodos = allTodos.filter((t) => !t.done);
  const soonN = openTodos.filter((t) => t.dday != null && t.dday <= 7).length;
  const issueDocs = rows.filter((r) => r.issueN > 0).length;
  const openDocs = rows.filter((r) => r.open > 0).length;

  let list = rows.filter(match).filter((r) => flt === "all" || (flt === "open" && r.open) || (flt === "issue" && r.issueN) || (flt === "invoice" && r.kind === "invoice") || (flt === "po" && r.kind === "po"));
  if (sort === "due") list = [...list].sort((a, b) => (a.dday ?? 1e9) - (b.dday ?? 1e9));

  const tasks = (showDone ? allTodos : openTodos)
    .filter((t) => !ql || [t.t, t.fileName].some((s) => s.toLowerCase().includes(ql)))
    .filter((t) => tflt === "all" || (tflt === "imp" && (t.imp || t.check)) || (tflt === "due" && t.due) || (tflt === "check" && t.check))
    .sort((a, b) => (a.dday ?? 1e9) - (b.dday ?? 1e9) || (b.imp - a.imp));

  const toggle = async (t, on) => {
    await setChecked(t.docId, t.seq, on);
    if (on) toast("한 일로 표시했어요");
  };
  const clearAll = async () => {
    if (!window.confirm(`이 브라우저의 문서 보관함을 모두 비울까요?\n문서 ${rows.length}건의 결과·원문·체크 기록이 지워지고 되돌릴 수 없어요.`)) return;
    await clearArchive();
    toast("문서 보관함을 비웠어요");
  };
  const del = async (r) => {
    if (!window.confirm(`'${r.fileName}'을(를) 보관함에서 지울까요?\n분석 결과와 체크 기록이 함께 지워져요.`)) return;
    await deleteDocument(r.id);
    toast("보관함에서 지웠어요");
  };

  if (docs === null) return <div className="ar"><p className="muted">보관함을 여는 중…</p></div>;
  if (!rows.length) return (
    <div className="ar ar-empty">
      <div className="card ar-empty-card"><span className="ar-empty-ic"><Ic n="doc" /></span><h2>아직 보관한 문서가 없어요</h2>
        <p>시연 문서를 분석하면 여기에 저장돼요. 체크리스트에서 한 일과 남은 일도 함께 남아요.<br />실제 회사 문서는 저장하지 않아요.</p>
        <button className="btn btn-primary" onClick={onUpload}><Ic n="upload" />문서 불러오기</button></div>
    </div>
  );

  return (
    <div className="ar">
      <div className="ar-head">
        <div><h2>문서 보관함</h2><p className="ar-sub">분석한 문서 {rows.length}건 · 남은 할 일 {openTodos.length}개 <span className="ar-local" title="서버 DB가 생기기 전까지 이 브라우저에만 저장돼요. 실제 회사 문서는 저장하지 않아요">시연 문서만 · 이 브라우저에 임시 저장</span>
          <button className="btn btn-text btn-sm ar-clear" onClick={clearAll}><Ic n="trash" />보관함 비우기</button></p></div>
        <label className="ar-search"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round"><circle cx="7" cy="7" r="4.5" /><path d="m10.5 10.5 3 3" /></svg>
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder={mode === "docs" ? "파일 이름 · 번호 · 거래처 검색" : "할 일 · 파일 이름 검색"} aria-label="검색" /></label>
      </div>

      <div className="ar-stats">
        <button className="card ar-stat" onClick={() => { setMode("tasks"); setTflt("all"); setShowDone(false); }}>
          <span className="k">남은 할 일</span><b className="num">{openTodos.length}<small>개</small></b><span className="s">문서 {openDocs}건</span></button>
        <button className={"card ar-stat" + (soonN ? " warn" : "")} onClick={() => { setMode("tasks"); setTflt("due"); setShowDone(false); }}>
          <span className="k">기한 7일 이내</span><b className="num">{soonN}<small>개</small></b><span className="s">기한 지난 일 포함</span></button>
        <button className={"card ar-stat" + (issueDocs ? " danger" : "")} onClick={() => { setMode("docs"); setFlt("issue"); }}>
          <span className="k">확인 필요 문서</span><b className="num">{issueDocs}<small>건</small></b><span className="s">금액·기한 경고가 있는 문서</span></button>
      </div>

      <nav className="rnav ar-nav" role="tablist" aria-label="보관함 보기">
        {[["docs", "문서", rows.length], ["tasks", "남은 할 일", openTodos.length]].map(([id, name, n]) => (
          <button key={id} role="tab" aria-selected={mode === id} onClick={() => setMode(id)}>{name}<span className="n">{n}</span></button>))}
      </nav>

      {mode === "docs" ? (
        <section className="card ar-list">
          <div className="ar-tools">
            <span className="seg">{[["all", "전체"], ["open", "할 일 남음"], ["issue", "확인 필요"], ["invoice", "송장"], ["po", "발주서"]].map(([f, l]) => <button key={f} aria-pressed={flt === f} onClick={() => setFlt(f)}>{l}</button>)}</span>
            <span className="seg">{[["recent", "최근 분석순"], ["due", "기한 가까운순"]].map(([s, l]) => <button key={s} aria-pressed={sort === s} onClick={() => setSort(s)}>{l}</button>)}</span>
          </div>
          {list.length ? list.map((r) => {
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
                    {r.issueN > 0 && <span className={"pill " + (r.errN ? "pill-danger" : "pill-warn")}><Ic n={r.errN ? "alert" : "warn"} />확인 필요 {r.issueN}</span>}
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
            <span className="seg">{[["all", "전체"], ["imp", "중요"], ["due", "기한 있음"], ["check", "확인 필요"]].map(([f, l]) => <button key={f} aria-pressed={tflt === f} onClick={() => setTflt(f)}>{l}</button>)}</span>
            <label className="ar-done"><input type="checkbox" className="cb" checked={showDone} onChange={(e) => setShowDone(e.target.checked)} />완료한 일도 보기</label>
          </div>
          {tasks.length ? BUCKETS.map(([b, name]) => {
            const g = tasks.filter((t) => bucketOf(t) === b);
            if (!g.length) return null;
            return (
              <div key={b} className={"ar-bucket b-" + b}><div className="ar-bh">{name}<span>{g.length}</span></div>
                {g.map((t) => (
                  <div key={t.docId + t.key} className={"todo" + (t.done ? " checked" : "")}>
                    <input type="checkbox" className="cb" id={`ar-${t.docId}-${t.key}`} checked={t.done} onChange={(e) => toggle(t, e.target.checked)} aria-label={t.t} />
                    <label htmlFor={`ar-${t.docId}-${t.key}`}><div className="tt">{t.t}</div></label>
                    <div className="right">{t.check && <span className="tag tag-warn">확인 필요</span>}{t.imp && <span className="tag">중요</span>}
                      {t.due && <span className={"date-chip" + (t.dday != null && t.dday <= 7 ? " soon" : "")}>{t.dday != null ? `${dText(t.dday)} · ` : ""}{t.due}</span>}</div>
                    <span />
                    <div className="src">문서: <button onClick={() => onOpen(t.docId, "todo")}>{t.fileName}</button></div>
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
