/* S3 결과 (프로토타입 renderResult)
 * 화면 데이터는 adapters/fromResult.js 가 만든다. 칸 이름(f)은 스키마 경로.
 * 원문: GET /page 이미지. 칸 좌표가 없어 원문 위 칸 표시·짝 고정은 아직 없다 (표 쪽 강조·이동만).
 */
import { useEffect, useRef, useState } from "react";
import { Ic } from "../ui/icons.jsx";
import { CopyBtn, Segs, copyText, setTerms } from "../ui/common.jsx";
import { DEPTS, todoText } from "../adapters/fromResult.js";

const COPY = ["number", "bank.iban", "bank.swift", "bank.account_number", "bank.routing_number", "totals.total", "issue_date", "due_date", "trade.latest_shipment_date"];
const money = (n) => (n == null ? "—" : n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }));

function Amt({ n, cur, bad }) {
  if (n == null) return <div className="amt num">—</div>;
  const [i, d] = money(n).split(".");
  return <div className={"amt num" + (bad ? " bad" : "")}>{i}<span className="dec">.{d}</span><span className="cur">{cur}</span></div>;
}
function DdayPill({ k }) {
  if (k.estimated || k.conflict) return <span className="pill pill-warn"><Ic n="warn" />{k.conflict ? "조건과 다름" : "추정"} · 확인 필요</span>;
  if (k.dday == null) return null;
  const txt = k.dday < 0 ? `${-k.dday}일 지남` : k.dday === 0 ? "오늘" : `D-${k.dday}`;
  return <span className={"pill " + (k.dday <= 7 ? "pill-warn" : "pill-mute")}>{txt}</span>;
}
function Route({ r }) {
  return (
    <div className="route" data-link="trade.port_of_loading" id="row-trade.port_of_loading"><div className="route-line">
      <div className="port"><b>{r.from}</b><small>{r.fromSub}</small></div>
      <div className="route-track"><i /><span>{r.mark}</span></div>
      <div className="port end" id="row-trade.port_of_discharge"><b>{r.to}</b><small>{r.toSub}</small></div>
    </div></div>
  );
}
function Prop({ r, iss, fixed }) {
  const missing = r.v == null;
  const st = iss === "error" ? "alert" : iss === "warning" ? "warn" : missing ? "dash" : null;
  const plain = String(r.v || "");
  const span = fixed ? "" : r.ai || plain.length > 40 ? " full" : plain.length > 18 ? " wide" : "";
  const tip = iss === "error" ? "계산과 다름" : iss === "warning" ? "확인 필요" : "문서에 없음";
  return (
    <div className={"prop" + span + (iss ? " issue-" + iss : "") + (missing ? " is-missing" : "")} data-link={r.f} id={"row-" + r.f}>
      <span className="pl">{r.l}{st && <span className="ps" title={tip}><Ic n={st} /></span>}</span>
      <span className={"pv" + (missing ? " missing" : "")}>
        {missing ? "문서에 없음" : r.review ? <>
          <span className="raw-main">{r.raw}</span><span className="tag tag-warn" style={{ marginLeft: 6 }}>번역 확인 필요</span>
          <span className="review" style={{ display: "block", marginTop: 3, fontSize: 12, color: "var(--warn)" }}>{r.review}</span>
        </> : <>
          {r.ai && <span className="ai" style={{ marginRight: 4 }}><Ic n="spark" /></span>}
          <span className={r.mono ? "mono" : undefined}><Segs segs={r.segs} text={r.v} /></span>
          {r.est && <> <span className="pill pill-warn">추정</span></>}
          {r.dday != null && <> <span className={"date-chip" + (r.dday <= 7 ? " soon" : "")}>{r.dday < 0 ? `${-r.dday}일 지남` : `D-${r.dday}`}</span></>}
          {COPY.includes(r.f) && <CopyBtn v={plain} label={r.l} />}
        </>}
      </span>
      {(r.r || r.sub) && <span className="pr">{r.r && <>{r.ai ? "원문: " : ""}{r.r}</>}{r.sub && <>{r.r ? " · " : ""}{r.sub}</>}</span>}
    </div>
  );
}
function ItemName({ it }) {
  if (it.src === "needs_review") return <><span className="raw-main">{it.raw}</span><span className="tag tag-warn">번역 확인 필요</span><span className="review">{it.why}</span></>;
  if (!it.ko) return <>{it.raw}</>;
  return <>{it.ko}{it.src === "llm" && <span className="ai ai-item" title="AI 번역"><Ic n="spark" /></span>}<span className="raw">{it.raw}</span></>;
}
function ItemExtra({ it }) {
  const x = [it.details, it.hs && `HS ${it.hs}`, it.origin && `원산지 ${it.origin}`, it.tax && `세율 ${it.tax}`].filter(Boolean);
  return x.length ? <span className="raw">{x.join(" · ")}</span> : null;
}
function Todo({ x, on, id, onToggle, onGo }) {
  const chip = x.due ? <span className={"date-chip" + (x.dday != null && x.dday <= 7 ? " soon" : "")}>{x.dday != null ? `D-${x.dday} · ` : ""}{x.due}</span> : null;
  return (
    <div className={"todo" + (on ? " checked" : "")}>
      <input type="checkbox" className="cb" id={id} checked={!!on} onChange={(e) => onToggle(e.target.checked)} aria-label={x.t} />
      <label htmlFor={id}><div className="tt">{x.t}</div></label>
      <div className="right">{x.check && <span className="tag tag-warn">확인 필요</span>}{x.imp && <span className="tag">중요</span>}{chip}</div>
      <span />
      {x.src.length > 0 && <div className="src">근거: {x.src.map(([f, l], i) => <span key={f}>{i > 0 && " · "}<button onClick={() => onGo(f)}>{l}</button></span>)}</div>}
    </div>
  );
}

export default function Result({ v, pageSrc }) {
  const [rtab, setRtab] = useState("explain");
  const [vlarge, setVlarge] = useState(false);
  const [zoom, setZoom] = useState(0.92);
  const [filter, setFilter] = useState("all");
  const [ck, setCk] = useState({});
  const [canvasW, setCanvasW] = useState(300);
  const canvas = useRef(null);
  const col = useRef(null);
  const prevTab = useRef(null);
  setTerms(v.terms);

  useEffect(() => {
    document.title = document.hidden ? `✓ 정리 완료 · ${v.file}` : `${v.file} · TradePilot`;
    const vis = () => { if (!document.hidden && document.title.startsWith("✓")) document.title = `${v.file} · TradePilot`; };
    document.addEventListener("visibilitychange", vis);
    return () => document.removeEventListener("visibilitychange", vis);
  }, [v.file]);
  useEffect(() => {
    const c = canvas.current; if (!c) return;
    const ro = new ResizeObserver(() => setCanvasW(c.clientWidth));
    ro.observe(c);
    return () => ro.disconnect();
  }, []);
  useEffect(() => {
    const key = (e) => { if (e.key === "Escape" && vlarge) large(false); };
    document.addEventListener("keydown", key);
    return () => document.removeEventListener("keydown", key);
  });

  const im = v.issueMap || {};
  const k = v.summary.key;
  const showTab = (name) => {
    if (rtab === name) return;
    setRtab(name);
    const c = col.current;
    if (c) { const iss = c.querySelector(".issues"); const top = iss ? iss.offsetTop + iss.offsetHeight : 0; if (c.scrollTop > top) c.scrollTop = top; }
  };
  const large = (on) => {
    if (on && !vlarge) { prevTab.current = rtab; setRtab("info"); }
    if (!on && vlarge && prevTab.current) { setRtab(prevTab.current); prevTab.current = null; }
    setVlarge(on);
  };
  const jumpTo = (f) => {
    const go = () => {
      const row = document.getElementById("row-" + f) || document.querySelector(`[data-link="${CSS.escape(f)}"]`);
      if (!row) return;
      row.scrollIntoView({ block: "center", behavior: "smooth" });
      row.classList.remove("flash"); void row.offsetWidth; row.classList.add("flash");
    };
    const inInfo = !!document.querySelector(`#sec-info [id="row-${CSS.escape(f)}"], #sec-info [data-link="${CSS.escape(f)}"]`);
    if (inInfo && rtab !== "info") { setRtab("info"); setTimeout(go, 30); } else go();
  };
  const hl = (f, on) => document.querySelectorAll(`[data-link="${CSS.escape(f)}"]`).forEach((el) => el.classList.toggle("hl", on));
  const linkProps = (e) => {
    const row = e.target.closest("[data-link]");
    if (!row) return;
    hl(row.dataset.link, e.type === "mouseover");
  };

  const issuesBox = v.issues.length > 0 && (
    <section className="issues" aria-label="확인 필요">
      <div className="issues-head"><Ic n="alert" />확인이 필요한 곳이 {v.issues.length}건 있어요<span className="cnt">오류 {v.issues.filter((x) => x.sev === "error").length} · 주의 {v.issues.filter((x) => x.sev === "warning").length}</span></div>
      {v.issues.map((x) => (
        <div key={x.id} className={"issue " + x.sev}><span className="ic"><Ic n={x.sev === "error" ? "alert" : "warn"} /></span>
          <div><b>{x.title}</b><p>{x.msg}</p>
            {x.cmp && <div className="compare">{x.cmp.map((c) => <div key={c[0]} className={c[2] ? "bad" : ""}><small>{c[0]}</small><strong className="num">{c[1]} <span style={{ fontSize: 11.5, color: "var(--ink-3)", fontWeight: 500 }}>{v.currency}</span></strong></div>)}</div>}
          </div>
          <button className="btn btn-ghost btn-sm" onClick={() => jumpTo(x.f)}>표에서 보기</button></div>
      ))}
    </section>
  );

  const totalLabel = v.kind === "po" ? "발주 총액" : "내야 할 금액";
  const keyline = (
    <div className="keyline">
      <div className="kl"><span className="k">{totalLabel}</span><span className={"v num" + (v.summary.totalBad ? " bad" : "")}>{money(v.summary.total)}<small>{v.currency}</small></span>
        {v.summary.total != null && <CopyBtn v={money(v.summary.total)} label={totalLabel} />}
        {v.summary.totalBad && <span className="pill pill-danger">계산과 다름 · 계산 {v.summary.totalBad.computed}</span>}</div>
      <div className="kl"><span className="k">{k.label}</span><span className="v num">{k.value}</span><DdayPill k={k} /></div>
      <span className="kl-ok">{v.issues.length ? "" : <><Ic n="checkCircle" />검산 통과</>}</span>
    </div>
  );

  const allRows = v.groups.flatMap((g) => g.rows).concat(v.totals);
  const issueRows = allRows.filter((r) => im[r.f] || r.issue);
  const missRows = allRows.filter((r) => r.v == null);
  const aiN = v.items.filter((it) => it.src === "llm").length + v.groups.flatMap((g) => g.rows).filter((r) => r.ai).length;
  const reviewN = v.items.filter((it) => it.src === "needs_review").length + allRows.filter((r) => r.review).length;
  const firstReview = v.items.find((it) => it.src === "needs_review")?.f || allRows.find((r) => r.review)?.f;

  const allTodos = DEPTS.flatMap((d) => (v.checklist[d.id] || []).map((x, i) => ({ ...x, key: d.id + i })));
  const doneN = allTodos.filter((x) => ck[x.key]).length;
  const rowOf = (f) => v.groups.flatMap((g) => g.rows).find((r) => r.f === f);
  const sideKeys = v.kind === "po" ? ["trade.incoterms", "carrier", "payment_terms"] : ["bank.bank_name", "bank.iban", "bank.account_number", "bank.swift", "payment_terms"];
  const kvRow = (f) => {
    const r = rowOf(f); if (!r || (r.v == null && ["bank.account_number"].includes(f))) return null;
    const iss = im[f] || r.issue;
    return <div key={f} className={"kv-row" + (iss ? " issue-" + iss : "")} data-link={f} onClick={() => jumpTo(f)}><dt>{r.l}</dt>
      <dd>{r.v == null ? <span className="muted">문서에 없음</span> : <span className={r.mono ? "mono" : undefined}><Segs segs={r.segs} text={r.v} /></span>}{r.v != null && COPY.includes(f) && <CopyBtn v={r.v} label={r.l} />}</dd></div>;
  };
  const party = (p) => p && <div className="pt"><span className="pt-role">{p.role}</span><div><b>{p.name}</b><small>{p.c}</small></div></div>;

  const z = vlarge ? zoom : Math.max(0.18, (canvasW - 24) / 600);
  const setZ = (nz) => setZoom(Math.max(0.5, Math.min(1.6, nz)));

  return (
    <div className="r-body" onMouseOver={linkProps} onMouseOut={linkProps}>
      <div className={"split " + (vlarge ? "v-large" : "v-mini")}>
        <div className="lcol">
          <aside className="card viewer" aria-label="원문">
            <div className="v-bar"><span className="v-title"><b style={{ color: "var(--ink)" }}>원문</b> · 1 / 1쪽</span>
              <button className="v-toggle" onClick={(e) => { e.stopPropagation(); large(!vlarge); }} aria-label={vlarge ? "원문 작게 보기" : "원문 크게 보기"}>
                <Ic n={vlarge ? "shrink" : "expand"} /><span>{vlarge ? "작게" : "크게 보기"}</span></button>
              <span className="v-tools"><button onClick={() => setZ(zoom - 0.1)} aria-label="축소" disabled={!vlarge}><Ic n="minus" /></button><span className="z">{Math.round(z * 100)}%</span>
                <button onClick={() => setZ(zoom + 0.1)} aria-label="확대" disabled={!vlarge}><Ic n="plus" /></button>
                <button onClick={() => { large(true); setZ((canvasW - 40) / 600); }} aria-label="화면에 맞춤"><Ic n="fit" /></button></span></div>
            <div className="v-canvas" id="canvas" ref={canvas} onClick={() => { if (!vlarge) large(true); }}>
              {pageSrc ? <img className="pg on" src={pageSrc} alt={`원문: ${v.file}`} style={{ width: 600 * z }} /> : <p className="muted">원문 이미지가 없어요</p>}
            </div>
            <p className="v-hint">누르면 크게 볼 수 있어요.<br />문서 위 칸 위치 표시는 아직 지원하지 않아요.</p>
          </aside>
        </div>
        <div className="col" id="rcol" ref={col}>
          {keyline}
          {issuesBox}
          <nav className="rnav" role="tablist" aria-label="결과 영역">
            {[["explain", "쉬운 해설"], ["info", "거래정보"], ["todo", "부서별 할 일"]].map(([id, name], i, arr) => (
              <button key={id} role="tab" id={"tab-" + id} aria-controls={"sec-" + id} aria-selected={rtab === id} tabIndex={rtab === id ? 0 : -1}
                onClick={() => showTab(id)}
                onKeyDown={(e) => { const d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0; if (!d) return; e.preventDefault(); const n = arr[(i + d + arr.length) % arr.length][0]; showTab(n); document.getElementById("tab-" + n)?.focus(); }}>
                {name}{id === "todo" && <span className="n">{allTodos.length - doneN}</span>}</button>
            ))}
          </nav>
          <div className="sec tabwrap" id="sec-explain" role="tabpanel" aria-labelledby="tab-explain" hidden={rtab !== "explain"}>
            <section className="card">
              <div className="sec-head"><h3>쉬운 해설</h3><span className="aside">{v.explainSource === "template" ? <span className="tag">정해진 틀 문장</span> : <span className="ai"><Ic n="spark" />AI 작성</span>}</span></div>
              <div className="sec-body">{v.explain.map((p, i) => <p key={i} className="explain"><Segs segs={p} /></p>)}
                <p className="explain-note"><Ic n="checkCircle" className="ico" />숫자와 날짜는 문서 값을 그대로 옮겼어요. 점선 밑줄 단어에 마우스를 올리면 뜻과 출처가 나와요.</p></div>
            </section>
          </div>
          <section className="card sec" id="sec-info" role="tabpanel" aria-labelledby="tab-info" hidden={rtab !== "info"}>
            <div className="sec-head"><h3>거래정보</h3><span className="aside">표시 없는 칸은 문서에서 그대로 읽은 값</span></div>
            <div className="info-stat">
              <span className="st ok"><Ic n="checkCircle" />문서에서 읽은 칸 <b>{allRows.length - missRows.length}</b></span>
              {issueRows.length > 0 && <button className="st warn" onClick={() => jumpTo(issueRows[0].f)}><Ic n="warn" />확인 필요 <b>{issueRows.length}</b></button>}
              {missRows.length > 0 && <button className="st mute" onClick={() => jumpTo(missRows[0].f)}><Ic n="dash" />문서에 없음 <b>{missRows.length}</b></button>}
              <span className="st ai"><Ic n="spark" />AI 번역 <b>{aiN}</b></span>
              {reviewN > 0 && <button className="st warn" onClick={() => jumpTo(firstReview)}>번역 확인 필요 <b>{reviewN}</b></button>}
              <span className="st-note">표시 없는 칸은 문서에서 그대로 읽은 값이에요</span>
            </div>
            {v.groups.map((g) => (
              <div key={g.title} className={"group" + (g.rows.length === 1 && g.rows[0].l === g.title ? " solo" : "")}><div className="group-title">{g.title}</div>
                {g.route && v.route && <Route r={v.route} />}
                <div className={"pgrid" + (g.cols === 3 ? " c3" : "")}>{g.rows.map((r) => <Prop key={r.f} r={r} iss={im[r.f] || r.issue} fixed={g.cols === 3} />)}</div></div>
            ))}
            <div className="group"><div className="group-title">품목 {v.items.length}개</div>
              <div className="tbl-wrap" style={{ padding: "0 14px 2px" }}><table className="items" id="row-items"><thead><tr><th>코드</th><th>품명</th><th className="r">수량</th><th className="r">단가</th>{v.kind === "invoice" && <th className="r">할인</th>}<th className="r">금액 ({v.currency})</th></tr></thead>
                <tbody>{v.items.map((it) => (
                  <tr key={it.f} data-link="items" id={"row-" + it.f}><td className="code">{it.code}</td><td><ItemName it={it} /><ItemExtra it={it} /></td><td className="r">{it.qty ?? "—"} {it.unit}</td><td className="r">{money(it.price)}</td>
                    {v.kind === "invoice" && <td className="r">{it.disc || <span className="muted">–</span>}</td>}<td className="r"><b>{money(it.total)}</b></td></tr>
                ))}</tbody></table></div></div>
            <div className="group group-totals"><div className="group-title">금액 ({v.currency})</div><div className="totals">
              {v.totals.map((t) => {
                const iss = im[t.f] || t.issue;
                const bad = iss === "error" && v.summary.totalBad && t.f === "totals.total";
                return (
                  <div key={t.f} className={"trow" + (t.total ? " total" : "") + (iss ? " issue-" + iss : "")} data-link={t.f} id={"row-" + t.f}>
                    <span className="tl">{t.lsegs ? <Segs segs={t.lsegs} /> : t.l}</span>
                    <span className="tv">{t.v == null ? <><span className="muted" style={{ fontWeight: 400 }}>문서에 없음</span></> : <>{t.v}{bad && <small>계산 {v.summary.totalBad.computed}</small>}</>}</span>
                    <span className={"ps" + (t.v == null ? " none" : "")} title={iss === "error" ? "계산과 다름" : t.v == null ? "문서에 없음" : "계산 일치"}><Ic n={iss === "error" ? "alert" : t.v == null ? "dash" : "checkCircle"} /></span>
                  </div>
                );
              })}
            </div></div>
          </section>
          <section className="card sec" id="sec-todo" role="tabpanel" aria-labelledby="tab-todo" hidden={rtab !== "todo"}>
            <div className="sec-head"><h3>부서별 할 일</h3><span className="aside"><span className="ai"><Ic n="spark" />AI 작성</span>· 금액·날짜는 문서 값
              <button className="btn btn-ghost btn-xs" onClick={() => copyText(todoText(v, ck), "할 일 목록")}><Ic n="copy" />글로 복사</button></span></div>
            <div className="cl-top"><div className="cl-prog"><span className="t"><b>{allTodos.length}개 중 {doneN}개</b> 완료</span><div className="bar"><i style={{ width: `${allTodos.length ? (doneN / allTodos.length) * 100 : 0}%` }} /></div></div>
              <span className="seg">{[["all", "전체"], ["imp", "중요"], ["due", "기한 있음"]].map(([f, l]) => <button key={f} aria-pressed={filter === f} onClick={() => setFilter(f)}>{l}</button>)}</span></div>
            <div className="dept-grid">{DEPTS.map((d) => {
              const full = (v.checklist[d.id] || []).map((x, i) => ({ ...x, key: d.id + i }));
              const left = full.filter((x) => !ck[x.key]).length;
              const list = filter === "imp" ? full.filter((x) => x.imp || x.check) : filter === "due" ? full.filter((x) => x.due) : full;
              return (
                <div key={d.id} className="dept"><div className="dept-head"><h4>{d.name}</h4><span className="left">{full.length ? `남은 할 일 ${left}개` : "해당 없음"}</span></div>
                  {list.length ? list.map((x) => <Todo key={x.key} x={x} on={ck[x.key]} id={`cb-${v.jobId}-${x.key}`} onToggle={(on) => setCk((c) => ({ ...c, [x.key]: on }))} onGo={jumpTo} />)
                    : <div className="empty-row">{full.length ? "이 조건에 맞는 할 일이 없어요" : `이 문서에는 ${d.name} 부서 할 일이 없어요`}</div>}</div>
              );
            })}</div>
          </section>
          <p className="foot-note"><span>✦ 표시는 AI가 쓴 글이라 틀릴 수 있어요. 표의 값과 원문으로 확인하세요.</span><span>업로드 문서와 결과는 사내 서버에만 저장하고 시연 후 삭제해요.</span></p>
        </div>
        <aside className="side" aria-label="문서 요약">
          <section className="card side-card sc-key">
            <div className="sc-k">{totalLabel}</div>
            <Amt n={v.summary.total} cur={v.currency} bad={!!v.summary.totalBad} />
            <div className="sc-s">{v.summary.totalBad ? <><span className="pill pill-danger">계산과 다름</span><span>계산한 총액 <b className="num">{v.summary.totalBad.computed}</b></span></> : <span>{v.summary.amtSub}</span>}</div>
            <div className="sc-line" />
            <div className="sc-k">{k.label}<DdayPill k={k} /></div>
            <div className="sc-date num">{k.value}</div>
            <div className="sc-s"><span>{k.sub}</span></div>
          </section>
          <section className="card side-card"><h4 className="sc-h">거래 당사자</h4><div className="parties">{party(v.summary.from)}{party(v.summary.to)}</div></section>
          <section className="card side-card"><h4 className="sc-h">{v.kind === "po" ? "선적·결제 조건" : "송금 정보"}</h4><dl className="kv">{sideKeys.map(kvRow)}</dl></section>
          <button className="card side-todo" onClick={() => showTab("todo")}><span>부서별 할 일</span><b className="num">{doneN} / {allTodos.length} 완료</b><span className="bar"><i style={{ width: `${allTodos.length ? (doneN / allTodos.length) * 100 : 0}%` }} /></span></button>
        </aside>
      </div>
    </div>
  );
}
