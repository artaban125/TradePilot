/* 여러 화면이 같이 쓰는 작은 부품: 용어 설명 카드, 복사 버튼, 알림(토스트), 도움말 창 */
import { useEffect, useRef, useState } from "react";
import { Ic } from "./icons.jsx";

/* ---------- 알림 ---------- */
const listeners = new Set();
export function toast(msg) { listeners.forEach((fn) => fn(msg)); }
export function Toasts() {
  const [list, setList] = useState([]);
  useEffect(() => {
    const fn = (msg) => {
      const id = Math.random();
      setList((l) => [...l, { id, msg }]);
      setTimeout(() => setList((l) => l.filter((x) => x.id !== id)), 3200);
    };
    listeners.add(fn);
    return () => listeners.delete(fn);
  }, []);
  return list.map((t, i) => (
    <div key={t.id} className="card" role="status" style={{ position: "fixed", left: "50%", bottom: `calc(${24 + i * 52}px + env(safe-area-inset-bottom,0px))`, transform: "translateX(-50%)", padding: "10px 16px", zIndex: 120, fontSize: 13.5, boxShadow: "var(--shadow-2)" }}>{t.msg}</div>
  ));
}

/* ---------- 복사 (브라우저 안에서만) ---------- */
export function copyText(txt, label) {
  const done = () => toast(`${label}을(를) 복사했어요`);
  const fallback = () => {
    const ta = document.createElement("textarea");
    ta.value = txt; ta.style.cssText = "position:fixed;opacity:0";
    document.body.appendChild(ta); ta.select();
    try { document.execCommand("copy"); done(); } catch { toast("복사하지 못했어요. 직접 선택해서 복사해 주세요."); }
    ta.remove();
  };
  if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(txt).then(done, fallback);
  else fallback();
}
export function CopyBtn({ v, label, className = "copy", children }) {
  const [done, setDone] = useState(false);
  const dt = /^\d{4}\.\d{2}\.\d{2}/.exec(v || ""); // 날짜는 날짜만 ("추정" 같은 꼬리표 빼고)
  const val = dt ? dt[0] : v;
  return (
    <button type="button" className={className + (done ? " done" : "")} aria-label={`${label} 복사`} title="복사"
      onClick={(e) => { e.stopPropagation(); copyText(val, label); setDone(true); setTimeout(() => setDone(false), 1200); }}>
      <Ic n="copy" />{children}
    </button>
  );
}

/* ---------- 용어: 점선 밑줄 + 설명 카드 ---------- */
let TERMS = {};
export const setTerms = (t) => { TERMS = t || {}; };
export function Segs({ segs, text }) {
  if (!segs) return text ?? null;
  return segs.map((s, i) => {
    const el = s.term && TERMS[s.term]
      ? <span key={i} className={"term" + (TERMS[s.term].explain ? "" : " unreg")} tabIndex={0} data-term={s.term}>{s.t}</span>
      : <span key={i}>{s.t}</span>;
    return s.b ? <strong key={i}>{el}</strong> : el;
  });
}
const CAT_NAMES = { payment_term: "결제 조건", payment_method: "결제 방식", bank: "은행·계좌", tax_id: "세금", incoterms: "인도 조건", trade_document: "무역 서류", field_label: "항목 이름", note_phrase: "비고 표현", transport: "운송", additional: "추가 표현" };
export function Tip() {
  const ref = useRef(null);
  const [t, setT] = useState(null);
  useEffect(() => {
    const show = (el) => {
      const term = TERMS[el.dataset.term]; if (!term) return;
      setT(term);
      requestAnimationFrame(() => {
        const tip = ref.current; if (!tip) return;
        const r = el.getBoundingClientRect(), w = tip.offsetWidth, h = tip.offsetHeight;
        let y = r.bottom + 8; if (y + h > window.innerHeight - 8) y = r.top - h - 8;
        tip.style.left = Math.min(Math.max(12, r.left), window.innerWidth - w - 12) + "px";
        tip.style.top = y + "px";
      });
    };
    const hide = () => setT(null);
    const over = (e) => { const el = e.target.closest?.("[data-term]"); if (el) show(el); else hide(); };
    const key = (e) => { if (e.key === "Escape") hide(); };
    document.addEventListener("mouseover", over);
    document.addEventListener("focusin", over);
    document.addEventListener("scroll", hide, true);
    document.addEventListener("keydown", key);
    return () => { document.removeEventListener("mouseover", over); document.removeEventListener("focusin", over); document.removeEventListener("scroll", hide, true); document.removeEventListener("keydown", key); };
  }, []);
  return (
    <div className={"tip" + (t ? " on" : "")} ref={ref} role="tooltip">
      {t && (t.explain ? <>
        <div><span className="t-ko">{t.ko}</span> {t.matched && <span className="t-raw">({t.matched})</span>}</div>
        <div className="t-body">{t.explain}</div>
        <div className="t-src"><span>{CAT_NAMES[t.category] || "용어"} · 항상 같은 번역</span><span>출처: 팀 용어집{t.tier ? ` (${t.tier === "core" ? "핵심" : "추가"})` : ""}</span></div>
      </> : <>
        <div><span className="t-ko">{t.ko || t.matched}</span> {t.matched && <span className="t-raw">({t.matched})</span>}</div>
        <div className="t-body">용어집에 설명이 없는 표현이에요. 지어낸 설명을 보여 주지 않도록 설명은 비워 뒀어요.</div>
        <div className="t-src"><span className="tag tag-warn">설명 없음</span></div>
      </>)}
    </div>
  );
}

/* ---------- 도움말 ---------- */
export function HelpDialog() {
  const ref = useRef(null);
  useEffect(() => {
    const click = (e) => {
      const d = ref.current; if (!d) return;
      if (e.target.closest("[data-help]")) d.showModal();
      else if (e.target.closest("[data-close]") || e.target === d) d.close();
    };
    document.addEventListener("click", click);
    return () => document.removeEventListener("click", click);
  }, []);
  return (
    <dialog className="help" ref={ref} aria-labelledby="help-t">
      <div className="help-head"><h2 id="help-t">TradePilot 사용 방법</h2><button className="btn btn-text btn-sm" data-close aria-label="닫기">닫기</button></div>
      <ol className="help-steps">
        <li><b>문서 올리기</b><span>영문 상업 송장이나 발주서 1페이지를 PDF·JPG·PNG로 올려요 (최대 20MB).</span></li>
        <li><b>30초 기다리기</b><span>글자 읽기 → 금액 검산 → 용어 번역 → 해설·할 일 작성 순서로 진행돼요.</span></li>
        <li><b>결과 확인하기</b><span>금액 오류·날짜 오류 같은 <b>검산 결과</b>가 맨 위에 먼저 나와요. 버튼을 누르면 해당 칸으로 가요.</span></li>
      </ol>
      <dl className="help-faq">
        <dt>✦ 표시는 뭔가요?</dt><dd>AI가 쓴 글(해설·번역·할 일)이에요. 틀릴 수 있으니 표의 값과 원문으로 확인하세요. 표시 없는 칸은 문서에서 그대로 읽은 값이에요.</dd>
        <dt>점선 밑줄 단어는요?</dt><dd>무역 용어예요. 마우스를 올리면 뜻과 출처(용어집)가 나와요.</dd>
        <dt>결과를 밖으로 가져가려면?</dt><dd>값 옆 복사 버튼, 할 일의 <b>글로 복사</b>, 위쪽 <b>인쇄·PDF</b>를 쓰세요.</dd>
        <dt>올린 문서는 어디에 남나요?</dt><dd>사내 서버에서 처리하고 시연이 끝나면 지워요. 문서 내용은 할 일의 <b>송금 요청 메일</b>에서 직접 [전송]을 눌렀을 때만 메일(원문 1쪽 이미지 포함)로 나가요. 받는 주소는 정해진 주소만 쓸 수 있어요. <b>문서 보관함</b>에는 시연 문서만 사내 서버에 저장되고, 실제 회사 문서는 저장하지 않아요. 보관함에서 하나씩 지우거나 <b>보관함 비우기</b>로 모두 지울 수 있어요.</dd>
      </dl>
    </dialog>
  );
}
