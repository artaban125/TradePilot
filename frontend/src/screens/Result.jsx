/* S3 결과 (프로토타입 renderResult)
 * 화면 데이터는 adapters/fromResult.js 가 만든다. 칸 이름(f)은 스키마 경로.
 * 원문: GET /page 이미지. 칸 좌표가 없어 원문 위 칸 표시·짝 고정은 아직 없다 (표 쪽 강조·이동만).
 * 배치 (hbj 12.04): 왼쪽 원문(크게) | 끌어서 폭 조절 | 오른쪽 결과(금액·기한, 확인 필요, 탭 3개: 쉬운 해설·거래정보·체크리스트)
 */
import { useEffect, useRef, useState } from "react";
import { Ic } from "../ui/icons.jsx";
import { CopyBtn, Segs, copyText, setTerms } from "../ui/common.jsx";
import { todoText, causeText } from "../adapters/fromResult.js";
import { locateFields } from "../adapters/pdfBoxes.js";
import MailDialog from "../ui/MailDialog.jsx";
import { mailSent } from "../api/client.js";

const COPY = ["number", "bank.iban", "bank.swift", "bank.account_number", "bank.routing_number", "totals.total", "issue_date", "due_date", "trade.latest_shipment_date"];
const money = (n) => (n == null ? "—" : n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }));

function DdayPill({ k }) {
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
  const tip = iss === "error" ? "계산과 다름" : iss === "warning" ? "주의" : "문서에 없음";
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
const hhmm = (t) => new Date(t * 1000).toLocaleTimeString("ko-KR", { hour: "2-digit", minute: "2-digit" });

function Todo({ x, on, id, onToggle, onGo, sent, onMail }) {
  /* 12-10: 결과 화면 할 일은 디데이만 (날짜는 마우스를 올리면). 디데이를 못 구하면 날짜·기한 글 그대로. 보관함은 디데이 · 연.월.일 */
  const dd = x.dday == null ? null : x.dday < 0 ? `${-x.dday}일 지남` : x.dday === 0 ? "오늘" : `D-${x.dday}`;
  const chip = x.due ? <span className={"date-chip" + (x.dday != null && x.dday <= 7 ? " soon" : "")} title={dd ? `기한 ${x.due}` : undefined}>{dd || x.due}</span> : null;
  return (
    <div className={"todo" + (on ? " checked" : "")}>
      <input type="checkbox" className="cb" id={id} checked={!!on} onChange={(e) => onToggle(e.target.checked)} aria-label={x.t} />
      <label htmlFor={id}><div className="tt">{x.t}{x.ai && <span className="ai ai-item" title="AI가 뽑은 항목"><Ic n="spark" /></span>}</div></label>
      <div className="right">{x.basis && <span className={"tag basis b-" + x.basis.k} title={x.basis.tip}>{x.basis.l}</span>}{chip}
        {x.mail && onMail && <button className={"btn btn-xs mail-btn" + (sent ? " sent" : "")} onClick={() => onMail(x)}
          title={sent ? `${hhmm(sent.sent_at)}에 ${sent.dept_label}에 보냄 · 누르면 다시 보낼 수 있어요` : "경영지원실에 보낼 송금 요청 메일을 만들어요 (보내기 전에 확인)"}>
          <Ic n={sent ? "check" : "mail"} />{sent ? `보냄 · ${hhmm(sent.sent_at)}` : "송금 요청 메일"}</button>}</div>
      <span />
      {x.src.length > 0 && <div className="src">근거: {x.src.map(([f, l], i) => <span key={f}>{i > 0 && " · "}<button onClick={() => onGo(f)}>{l}</button></span>)}</div>}
    </div>
  );
}

export default function Result({ v, pageSrc, file, checks, onCheck, initialTab, focusTodo, archived }) {
  const [rtab, setRtab] = useState(initialTab || "explain");
  const [zoom, setZoom] = useState(null);         // null = 폭에 맞춤
  const [leftW, setLeftW] = useState(() => Number(localStorage.getItem("tp.leftW")) || null);  // 원문 칸 폭(px), null = 반반
  const [ck, setCk] = useState(() => checks || {});   // 체크 상태. 바꿀 때마다 onCheck 로 보관함에 저장
  const [canvasW, setCanvasW] = useState(300);
  const canvas = useRef(null);
  const col = useRef(null);
  const split = useRef(null);
  const [mailReq, setMailReq] = useState(null);    // 메일 창에 넘길 할 일 { jobId, seq, text }
  const [sentMail, setSentMail] = useState({});    // 할 일 순번 → 보낸 메일 (12-11)
  useEffect(() => {
    if (!v.jobId || !v.checklist.some((x) => x.mail)) return;
    let live = true;
    mailSent(v.jobId).then((r) => { if (live) setSentMail(Object.fromEntries((r.sent || []).map((m) => [m.seq, m]))); }).catch(() => {});
    return () => { live = false; };
  }, [v.jobId]);
  const [boxes, setBoxes] = useState(undefined);   // 원문 위 칸 상자 { 칸경로: [상자] }. undefined 찾는 중, null 지원 안 함
  setTerms(v.terms);

  /* 보관함에서 할 일을 눌러 열었으면 그 할 일 줄로 내려가 잠깐 강조 (12-09) */
  useEffect(() => {
    if (!focusTodo) return;
    const t = setTimeout(() => {
      const row = document.getElementById(`cb-${v.jobId}-${focusTodo}`)?.closest(".todo");
      if (!row) return;
      row.scrollIntoView({ block: "center", behavior: "smooth" });
      row.classList.remove("flash"); void row.offsetWidth; row.classList.add("flash");
    }, 120);
    return () => clearTimeout(t);
  }, [focusTodo, v.jobId]);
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
  useEffect(() => { if (leftW) localStorage.setItem("tp.leftW", String(Math.round(leftW))); else localStorage.removeItem("tp.leftW"); }, [leftW]);

  /* 경계 끌기: 원문 칸 폭을 정한다. 양쪽 최소 폭을 지키고, 두 번 누르면 반반으로 */
  const clampW = (w) => { const W = split.current?.clientWidth || 0; return Math.max(260, Math.min(W - 380, w)); };
  const dragStart = (e) => {
    e.preventDefault();
    const el = split.current; if (!el) return;
    const left = el.getBoundingClientRect().left;
    const bar = e.currentTarget; bar.setPointerCapture(e.pointerId);
    document.body.classList.add("is-resizing");
    const move = (ev) => setLeftW(clampW(ev.clientX - left));
    const up = () => { document.body.classList.remove("is-resizing"); bar.removeEventListener("pointermove", move); bar.removeEventListener("pointerup", up); bar.removeEventListener("pointercancel", up); };
    bar.addEventListener("pointermove", move); bar.addEventListener("pointerup", up); bar.addEventListener("pointercancel", up);
  };
  const dragKey = (e) => {
    const d = e.key === "ArrowLeft" ? -40 : e.key === "ArrowRight" ? 40 : 0;
    if (e.key === "Home" || e.key === "End") { e.preventDefault(); setLeftW(e.key === "Home" ? clampW(0) : clampW(1e5)); return; }
    if (!d) return;
    e.preventDefault();
    const cur = leftW ?? (canvas.current?.closest(".lcol")?.clientWidth || 400);
    setLeftW(clampW(cur + d));
  };

  const im = v.issueMap || {};
  const k = v.summary.key;
  const showTab = (name) => {
    if (rtab === name) return;
    setRtab(name);
    const c = col.current;
    if (c) { const iss = c.querySelector(".issues"); const top = iss ? iss.offsetTop + iss.offsetHeight : 0; if (c.scrollTop > top) c.scrollTop = top; }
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
  const hl = (f, on) => document.querySelectorAll(`[data-link="${CSS.escape(f)}"], [data-src="${CSS.escape(f)}"]`).forEach((el) => el.classList.toggle("hl", on));
  /* 표 칸 ↔ 원문 상자: 마우스를 올리면 짝이 같이 밝아지고, 표 쪽이면 원문을 그 위치로 */
  const linkProps = (e) => {
    const row = e.target.closest("[data-src], [data-link]");
    if (!row) return;
    const f = row.dataset.src || row.dataset.link;
    const on = e.type === "mouseover";
    hl(f, on);
    if (on && !row.classList.contains("src-box")) {
      const c = canvas.current, b = c?.querySelector(`.src-box[data-link="${CSS.escape(f)}"]`);
      if (c && b) {
        const cr = c.getBoundingClientRect(), br = b.getBoundingClientRect();
        if (br.top < cr.top + 20 || br.bottom > cr.bottom - 20) c.scrollBy({ top: br.top - cr.top - cr.height / 3, behavior: "smooth" });
        if (br.left < cr.left || br.right > cr.right) c.scrollBy({ left: br.left - cr.left - 40, behavior: "smooth" });
      }
    }
  };

  const issuesBox = v.issues.length > 0 && (
    <section className="issues" aria-label="검산 결과">
      <div className="issues-head"><Ic n="alert" />검산에서 {v.issues.length}건을 찾았어요<span className="cnt">{causeText(v.causes, 4)}</span></div>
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
  useEffect(() => {
    let off = false;
    const paths = [...allRows.map((r) => r.f), ...v.items.map((it) => it.f)];
    setBoxes(undefined);
    locateFields(file, v.extraction, paths, pageSrc).then((b) => { if (!off) setBoxes(b); }).catch(() => { if (!off) setBoxes(null); });
    return () => { off = true; };
  }, [file, v, pageSrc]); // eslint-disable-line react-hooks/exhaustive-deps
  const labelOf = (f) => allRows.find((r) => r.f === f)?.l || v.items.find((it) => it.f === f)?.raw || f;
  const missRows = allRows.filter((r) => r.v == null);
  const aiN = v.items.filter((it) => it.src === "llm").length + v.groups.flatMap((g) => g.rows).filter((r) => r.ai).length;
  const reviewN = v.items.filter((it) => it.src === "needs_review").length + allRows.filter((r) => r.review).length;
  const firstReview = v.items.find((it) => it.src === "needs_review")?.f || allRows.find((r) => r.review)?.f;

  const allTodos = v.checklist;
  const todoList = allTodos;   // 12-09: 할 일의 확인 필요 꼬리표·거르기 뺌 (경고는 맨 위 배너와 보관함 문서 목록에 있음)
  const doneN = allTodos.filter((x) => ck[x.key]).length;
  const fitZ = Math.max(0.3, (canvasW - 40) / 600);
  const z = zoom ?? fitZ;
  const setZ = (nz) => setZoom(Math.max(0.3, Math.min(2, nz)));

  return (
    <div className="r-body" onMouseOver={linkProps} onMouseOut={linkProps}>
      <div className="split v-large v-resizable" ref={split} style={leftW ? { "--left-w": leftW + "px" } : undefined}>
        <div className="lcol">
          <aside className="card viewer" aria-label="원문">
            <div className="v-bar"><span className="v-title"><b style={{ color: "var(--ink)" }}>원문</b> · 1 / 1쪽</span>
              <span className="v-tools"><button onClick={() => setZ(z - 0.1)} aria-label="축소"><Ic n="minus" /></button><span className="z">{Math.round(z * 100)}%</span>
                <button onClick={() => setZ(z + 0.1)} aria-label="확대"><Ic n="plus" /></button>
                <button onClick={() => setZoom(null)} aria-label="폭에 맞춤" aria-pressed={zoom == null} title="폭에 맞춤"><Ic n="fit" /></button></span></div>
            <div className="v-canvas" id="canvas" ref={canvas}>
              {pageSrc ? <div className="pg-wrap" style={{ width: 600 * z }}>
                <img className="pg on" src={pageSrc} alt={`원문: ${v.file}`} />
                {boxes && Object.entries(boxes).flatMap(([f, bs]) => bs.map((b, i) => {
                  const iss = im[f] || allRows.find((r) => r.f === f)?.issue;
                  return <span key={f + i} className={"src-box" + (iss === "error" ? " bad" : iss === "warning" ? " warnbox" : "")} data-link={f}
                    style={{ left: b.x * 100 + "%", top: b.y * 100 + "%", width: b.w * 100 + "%", height: b.h * 100 + "%" }}
                    title={labelOf(f)} onClick={() => jumpTo(f)} />;
                }))}
              </div> : <p className="muted">원문 이미지가 없어요</p>}
            </div>
            <p className="v-foot">{boxes === undefined ? "원문에서 칸 위치를 찾는 중…" : boxes === null ? "이 파일은 원문 위치를 찾지 못했어요" : `거래정보 칸에 마우스를 올리면 원문 위치가 표시돼요 · ${Object.keys(boxes).length}칸 찾음${boxes.via === "ocr" ? ` · 사진·스캔 글자 인식(OCR)${boxes.ocrMs != null ? ` ${(boxes.ocrMs / 1000).toFixed(1)}초` : ""}${boxes.early ? ", 처리 중에 미리 읽음" : ""}` : ""}`}</p>
          </aside>
        </div>
        <div className="splitter" role="separator" aria-orientation="vertical" aria-label="원문과 결과 사이 폭 조절" tabIndex={0}
          title="끌어서 폭 조절 · 두 번 누르면 반반" onPointerDown={dragStart} onDoubleClick={() => setLeftW(null)} onKeyDown={dragKey}><i /></div>
        <div className="col" id="rcol" ref={col}>
          {keyline}
          {issuesBox}
          <nav className="rnav" role="tablist" aria-label="결과 영역">
            {[["explain", "쉬운 해설"], ["info", "거래정보"], ["todo", "할 일"]].map(([id, name], i, arr) => (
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
            <div className="sec-head"><h3>거래정보</h3></div>
            <div className="info-stat">
              <span className="st ok"><Ic n="checkCircle" />문서에서 읽은 칸 <b>{allRows.length - missRows.length}</b></span>
              {issueRows.length > 0 && <button className="st warn" onClick={() => jumpTo(issueRows[0].f)}><Ic n="warn" />{causeText(v.causes, 2)}</button>}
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
                  <tr key={it.f} data-link="items" data-src={it.f} id={"row-" + it.f}><td className="code">{it.code}</td><td><ItemName it={it} /><ItemExtra it={it} /></td><td className="r">{it.qty ?? "—"} {it.unit}</td><td className="r">{money(it.price)}</td>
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
            <div className="sec-head"><h3>할 일</h3><span className="aside">
              {allTodos.some((x) => x.ai) && <span className="ai"><Ic n="spark" />AI 작성 {allTodos.filter((x) => x.ai).length}개</span>}· 금액·날짜는 문서 값
              <button className="btn btn-ghost btn-xs" onClick={() => copyText(todoText(v, ck), "할 일")}><Ic n="copy" />글로 복사</button></span></div>
            <div className="cl-top"><div className="cl-prog"><span className="t"><b>{allTodos.length}개 중 {doneN}개</b> 완료</span><div className="bar"><i style={{ width: `${allTodos.length ? (doneN / allTodos.length) * 100 : 0}%` }} /></div></div></div>
            <div className="cl-list">
              {todoList.length ? [["할 일", "실제로 처리할 일", true]].map(([name, hint, act]) => {
                const xs = todoList.filter((x) => x.act === act);
                if (!xs.length) return null;
                return (
                  <div key={name} className="cl-group">
                    <div className="cl-gh"><b>{name}</b><span className="n">{xs.length}</span><span className="hint">{hint}</span></div>
                    {xs.map((x) => <Todo key={x.key} x={x} on={ck[x.key]} id={`cb-${v.jobId}-${x.key}`} onToggle={(on) => { setCk((c) => ({ ...c, [x.key]: on })); onCheck?.(x.key, on); }} onGo={jumpTo}
                      sent={sentMail[x.seq]} onMail={v.jobId ? (t) => setMailReq({ jobId: v.jobId, seq: t.seq, text: t.t }) : null} />)}
                  </div>
                );
              })
                : <div className="empty-row">{allTodos.length ? "이 조건에 맞는 항목이 없어요" : "이 문서에는 할 일이 없어요"}</div>}
            </div>
          </section>
          <p className="foot-note"><span>✦ 표시는 AI가 쓴 글이라 틀릴 수 있어요. 표의 값과 원문으로 확인하세요.</span><span>{archived
            ? "시연 문서라 사내 서버의 문서 보관함에도 저장했어요. 보관함에서 지울 수 있어요."
            : "올린 문서는 사내 서버에서 처리하고 시연 후 삭제해요. 시연 문서가 아니면 문서 보관함에 저장하지 않아요."}</span></p>
        </div>
      </div>
      <MailDialog req={mailReq} pageSrc={pageSrc} onClose={() => setMailReq(null)} onSent={(seq, m) => setSentMail((s) => ({ ...s, [seq]: m }))} />
    </div>
  );
}
