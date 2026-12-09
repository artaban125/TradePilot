/* S0 홈 (hbj 12.07) — 흐름: 홈 → [문서 불러오기] 팝업으로 업로드 → 결과 → 문서 보관함
 * 홈에서는 상단 막대를 숨긴다. 로고(홈)와 도움말만 화면 안 왼쪽 위·오른쪽 위에 둔다
 * 시안 두 가지(관리자 콘솔에서 바꿈, b 확정)
 *   a: 소개 + 내 현황(보관함 요약 카드 3개, 최근 문서)
 *   b: 소개 + 서비스 특징 4개
 * 디자인: 밝은 바탕에 강조색 오로라 빛(흐린 색 덩어리) + 옅은 격자, 큰 제목 일부만 그라데이션 글자.
 *   참고한 흐름: AI 제품 첫 화면의 '부드러운 빛 + 강조색 하나 + 가는 테두리 + 실제 제품 화면 보여 주기'
 */
import { useEffect, useMemo, useState } from "react";
import { Ic } from "../ui/icons.jsx";
import { listDocuments, onArchiveChange } from "../store/archive.js";
import { summarize } from "./Archive.jsx";
import { causeList, causeText, causeTone } from "../adapters/fromResult.js";
import Brand from "../ui/Brand.jsx";

const money = (n) => (n == null ? "—" : n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }));
const dText = (dd) => (dd == null ? null : dd < 0 ? `${-dd}일 지남` : dd === 0 ? "오늘" : `D-${dd}`);

const FEATURES = [
  ["doc", "AI가 서류를 읽어요", "PDF는 물론 스캔·사진 송장도 칸마다 값을 뽑아 표로 정리해요.", "fx-read"],
  ["check", "금액을 다시 계산해요", "품목·세금·합계를 검산해서 문서와 다른 곳을 먼저 알려 드려요.", "fx-calc"],
  ["spark", "쉬운 한국어로 풀어 줘요", "거래 조건과 무역 용어를 해설하고, 용어에 밑줄로 뜻을 달아요.", "fx-explain"],
  ["clock", "할 일과 기한을 챙겨요", "결제·선적 기한까지 남은 날과 해야 할 일을 체크리스트로 남겨요.", "fx-todo"]
];

function Hero({ onUpload, onArchive }) {
  return (
    <section className="home-hero">
      <span className="home-badge"><span className="home-spark"><Ic n="spark" /></span>AI 무역 서류 비서<i />사내 서버에서만 처리</span>
      <h1>해외 거래 서류,<br /><span className="grad">올리는 순간 한글로</span> 정리돼요</h1>
      <p>영문 송장·발주서를 AI가 읽고 거래정보 표, 쉬운 해설, 체크리스트를 30초 안에 만들어요.<br />금액은 자동으로 검산해서 틀린 곳부터 알려 드려요.</p>
      <div className="home-cta">
        <button className="btn btn-primary home-go" onClick={onUpload}><Ic n="upload" />문서 불러오기</button>
        <button className="btn btn-ghost home-sub" onClick={onArchive}>문서 보관함</button>
      </div>
      <ol className="home-flow" aria-label="사용 순서">
        <li><b>1</b>문서 불러오기</li><li aria-hidden="true" className="fl-ar" />
        <li><b>2</b>AI 분석 약 30초</li><li aria-hidden="true" className="fl-ar" />
        <li><b>3</b>결과·할 일 확인</li>
      </ol>
    </section>
  );
}

function Status({ today, onOpen, onArchive, onUpload }) {
  const [docs, setDocs] = useState(null);
  useEffect(() => {
    const load = () => listDocuments().then(setDocs).catch(() => setDocs([]));
    load();
    return onArchiveChange(load);
  }, []);
  const rows = useMemo(() => (docs || []).map((d) => { try { return summarize(d, today); } catch { return null; } }).filter(Boolean), [docs, today]);
  if (docs === null) return <section className="home-panel"><p className="muted">현황을 불러오는 중…</p></section>;

  const open = rows.flatMap((r) => r.todos).filter((t) => !t.done);
  const soonDocs = rows.filter((r) => r.todos.some((t) => !t.done && t.dday != null && t.dday <= 7));
  const soonN = open.filter((t) => t.dday != null && t.dday <= 7).length;
  const issueDocs = rows.filter((r) => r.issueN > 0);
  const cards = [
    ["open", "남은 할 일", open.length, "개", `문서 ${rows.filter((r) => r.open).length}건`, ""],
    ["soon", "기한 7일 이내", soonN, "개", `문서 ${soonDocs.length}건 · 기한 지난 일 포함`, soonN ? "warn" : ""],
    ["issue", "검산 오류·주의 문서", issueDocs.length, "건", causeText(causeList(rows.flatMap((r) => r.causes.map((c) => ({ cause: c.l, sev: c.sev })))), 2) || "금액·날짜 오류, 기한 미표기 등", issueDocs.length ? "danger" : ""]
  ];

  return (
    <section className="home-panel" aria-label="내 현황">
      <div className="home-ph"><h2>내 현황</h2><button className="btn btn-text btn-sm" onClick={() => onArchive()}>문서 보관함 전체 보기<Ic n="arrow" /></button></div>
      <div className="home-stats">
        {cards.map(([f, k, n, u, s, tone]) => (
          <button key={f} className={"home-stat " + tone} onClick={() => onArchive(f)}>
            <span className="k">{k}</span><b className="num">{n}<small>{u}</small></b><span className="s">{s}</span>
          </button>))}
      </div>
      <div className="home-recent">
        <div className="home-rh">최근 분석한 문서</div>
        {rows.length ? rows.slice(0, 4).map((r) => (
          <button key={r.id} className="home-row" onClick={() => onOpen(r.id)}>
            <span className="ic"><Ic n="doc" /></span>
            <span className="t"><b>{r.fileName}</b><span className="m">{r.party || r.badge} · <span className="num">{money(r.total)} {r.currency}</span></span></span>
            <span className="pill pill-accent">{r.badge}</span>
            {r.issueN > 0 ? <span className={"pill pill-" + causeTone(r.causes[0])}>{r.causes[0].l}{r.causes.length > 1 ? ` 외 ${r.causes.length - 1}` : ""}</span>
              : r.dday != null ? <span className={"pill " + (r.dday <= 7 ? "pill-warn" : "pill-mute")}>{dText(r.dday)}</span> : <span />}
            <span className="go"><Ic n="arrow" /></span>
          </button>))
          : <div className="home-empty">아직 분석한 문서가 없어요. <button className="btn btn-text btn-sm" onClick={onUpload}>첫 문서 불러오기</button></div>}
      </div>
    </section>
  );
}

function Features() {
  return (
    <section className="home-feat" aria-label="TradePilot이 하는 일">
      {FEATURES.map(([ic, t, d, cls]) => (
        <div key={cls} className={"home-fc " + cls}>
          <span className="fi"><Ic n={ic} /></span><h3>{t}</h3><p>{d}</p>
          <div className="fx" aria-hidden="true">
            {cls === "fx-read" && <><i style={{ width: "72%" }} /><i style={{ width: "54%" }} /><i style={{ width: "64%" }} /><span className="scan" /></>}
            {cls === "fx-calc" && <><span className="row"><span>계산한 총액</span><b className="num">15,691.93</b></span><span className="row bad"><span>문서의 총액</span><b className="num">15,961.93</b></span></>}
            {cls === "fx-explain" && <span className="txt">결제 조건은 <u>30일 이내 지급(Net 30)</u>이에요.</span>}
            {cls === "fx-todo" && <><span className="row"><span className="cb on" />송금하기<span className="pill pill-warn">D-7</span></span><span className="row"><span className="cb" />입고 일정 잡기</span></>}
          </div>
        </div>))}
    </section>
  );
}

export default function Home({ variant = "b", today, onUpload, onArchive, onOpen, onHome }) {
  useEffect(() => { document.title = "TradePilot · AI 무역 서류 비서"; }, []);
  return (
    <div className={"home home-" + variant}>
      <div className="home-aurora" aria-hidden="true"><i /><i /><i /></div>
      <div className="home-gridbg" aria-hidden="true" />
      {/* 홈에서는 상단 막대를 숨기고, 홈 버튼(로고)과 도움말만 화면 안 왼쪽 위·오른쪽 위에 둔다 */}
      <div className="home-top"><Brand onClick={onHome} /><button className="btn home-help" data-help><Ic n="help" /><span>도움말</span></button></div>
      <Hero onUpload={onUpload} onArchive={() => onArchive()} />
      {variant === "a" ? <Status today={today} onOpen={onOpen} onArchive={onArchive} onUpload={onUpload} /> : <Features />}
    </div>
  );
}
