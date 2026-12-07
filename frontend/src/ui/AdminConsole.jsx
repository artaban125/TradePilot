/* 관리자 콘솔 (hbj 12.07) — 시연·점검용. 평소에는 보이지 않는다.
 * 화면 오른쪽 아래 모서리(40×40, 투명 버튼)를 누르면 열리고, 다시 누르면 닫힌다. Esc로도 닫힌다.
 * prototype_v2 '시연 조작'(app_v2.3.js)을 React로 옮긴 것. 스타일은 styles.css .demo / .demo-toggle
 */
import { useEffect, useState } from "react";
import * as api from "../api/client.js";

const SCR = [["home", "홈"], ["upload", "문서 불러오기"], ["archive", "문서 보관함"]];
const HOME = [["a", "A 소개+현황"], ["b", "B 소개+특징"]];
const LOOK = [["1", "1 기존"], ["2", "2 홈과 통일"]];
const SCN = [["inv", "정상 송장"], ["err", "금액 오류 송장"], ["cond", "조건 모순 송장"], ["po", "발주서"]];
const ERR = [["read", "판독 불가"], ["type", "문서 종류 아님"], ["multi", "여러 페이지"], ["broken", "파일 손상"], ["timeout", "시간 초과"], ["server", "서버 오류"]];
const HEALTH = [[null, "실제 값"], ["ok", "준비됨"], ["loading", "준비 중"], ["down", "연결 안 됨"]];

function Seg({ items, value, onPick }) {
  return <span className="seg">{items.map(([k, l]) => <button key={String(k)} aria-pressed={value === k} onClick={() => onPick(k)}>{l}</button>)}</span>;
}

export default function AdminConsole({ scr, scn, errKind, healthForce, homeVar, onHomeVar, arLook, onArLook, onScreen, onScenario, onError, onHealth, onClear }) {
  const [open, setOpen] = useState(false);
  const [srv, setSrv] = useState(null);

  useEffect(() => { document.body.classList.toggle("demo-on", open); }, [open]);
  /* 열 때마다 실제 서버 상태를 한 번 읽는다 */
  useEffect(() => { if (open) api.health().then(setSrv); }, [open]);
  useEffect(() => {
    if (!open) return;
    const k = (e) => { if (e.key === "Escape") setOpen(false); };
    addEventListener("keydown", k);
    return () => removeEventListener("keydown", k);
  }, [open]);

  return (
    <>
      <div className="demo" id="demo" role="group" aria-label="관리자 콘솔">
        <span className="lbl">관리자 콘솔</span>
        <span className="muted">서버 {srv ? <b>{srv.state === "ok" ? "준비됨" : srv.state === "loading" ? "준비 중" : "연결 안 됨"}</b> : "확인 중…"}
          {srv?.mode && <> · 모드 <b>{srv.mode}</b></>}{srv?.today && <> · 기준일 <b>{srv.today}</b></>}</span>
        <span>화면 <Seg items={SCR} value={scr} onPick={onScreen} /></span>
        <span>홈 시안 <Seg items={HOME} value={homeVar} onPick={onHomeVar} /></span>
        <span>화면 스타일(홈 제외) <Seg items={LOOK} value={arLook} onPick={onArLook} /></span>
        <span>결과 시나리오 <Seg items={SCN} value={scr === "result" ? scn : null} onPick={onScenario} /></span>
        <span>오류 화면 <Seg items={ERR} value={scr === "err" ? errKind : null} onPick={onError} /></span>
        <span>문서 불러오기 서버 표시 <Seg items={HEALTH} value={healthForce} onPick={onHealth} /></span>
        <button className="btn btn-text btn-sm" onClick={onClear}>보관함 비우기</button>
        <span className="note">결과 시나리오는 서버 없이 예시 결과 JSON(src/mocks)으로 그려요(원문 이미지 없음) · 오른쪽 아래 모서리를 다시 누르거나 Esc로 닫아요</span>
      </div>
      <button className="demo-toggle" aria-label="관리자 콘솔 열기·닫기" aria-expanded={open} aria-controls="demo" onClick={() => setOpen((o) => !o)} />
    </>
  );
}
