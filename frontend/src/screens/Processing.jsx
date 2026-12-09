/* S2 처리 중 (프로토타입 renderProc)
 * 단계는 백엔드 GET /status 의 stage 로 움직인다 (api/client.js STAGES).
 * 원문: 입력 처리가 끝나면 GET /page 이미지를 보여 주고, 단계마다 형광펜(B, 12.03 확정)을 칠한다.
 * 칸 좌표(bbox)가 없어서 형광펜 위치는 송장·발주서의 보통 배치를 따른 근사값이다 (시연용).
 */
import { useEffect, useState } from "react";
import { Ic } from "../ui/icons.jsx";
import { prefetchLines } from "../adapters/pdfBoxes.js";
import { causeText } from "../adapters/fromResult.js";

export const STEPS = [
  { t: "문서 읽기", d: "글자와 표를 인식해 항목을 찾고 있어요",
    dn: (v) => `항목 ${v.groups.reduce((a, g) => a + g.rows.filter((r) => r.v != null).length, 0)}개와 품목 ${v.items.length}줄을 찾았어요` },
  { t: "금액 검산", d: "품목 합계·세금·총액을 계산해 맞춰 보고 있어요",
    dn: (v) => (v.issues.length ? `찾은 것: ${causeText(v.causes, 3)}` : "모든 금액이 맞아요") },
  { t: "용어 확인 · 번역", d: "무역 용어집에서 용어를 찾아 한국어로 옮기고 있어요",
    dn: (v) => `무역 용어 ${Object.keys(v.terms).length}개를 찾아 정해진 번역으로 옮겼어요` },
  { t: "해설 · 할 일 작성", d: "쉬운 해설과 체크리스트를 쓰고 있어요",
    dn: (v) => `해설과 할 일 ${v.checklist.length}개를 만들었어요` }
];
/* 형광펜 띠 [위 %, 왼쪽 %, 너비 %] — 단계마다 그 단계가 읽는 영역 (근사) */
const BANDS = [
  [[6, 7, 34], [11, 7, 24], [6, 62, 30], [19, 7, 30], [19, 52, 30], [29, 7, 36], [29, 52, 36], [39, 7, 86], [44, 7, 86], [49, 7, 86], [54, 7, 86]],
  [[63, 55, 38], [67, 55, 38], [71, 55, 38], [75, 55, 38], [80, 55, 38]],
  [[19, 52, 30], [63, 7, 38], [68, 7, 38], [72, 7, 38], [86, 7, 86], [90, 7, 60]],
  []
];
const CHIP_POS = [[8, 10], [52, 30], [14, 62], [50, 80]];

export default function Processing({ fileName, file, st, stepTimes, view, pageSrc, onCancel }) {
  const step = view ? 4 : Math.max(0, st?.step ?? 0);
  const queued = st?.stage === "queued" && (st?.queue ?? 0) > 0;
  const [now, setNow] = useState(Date.now());
  const [imgOk, setImgOk] = useState(false);
  // 원문 그림이 뜨면 원문 글자(PDF 글자 층 또는 사진·스캔 OCR)를 미리 읽어 둔다 → 결과 화면에서 원문 위치가 바로 나온다 (12-09)
  useEffect(() => { if (imgOk) prefetchLines(file, pageSrc); }, [imgOk, file, pageSrc]);
  useEffect(() => { const t = setInterval(() => setNow(Date.now()), 100); return () => clearInterval(t); }, []);
  useEffect(() => { document.title = queued ? "차례 기다리는 중 · TradePilot" : step < 4 ? `${"①②③④"[step]} ${STEPS[step].t} 중 · TradePilot` : "정리 완료 · TradePilot"; }, [step, queued]);

  const elapsed = st ? (st.elapsedMs + (view ? 0 : now - st.at)) / 1000 : 0;
  const showImg = !!pageSrc && st && !["queued", "ingest"].includes(st.stage);
  const chips = st?.chips || [];
  const bar = view ? 100 : Math.min(96, 4 + (step / 4) * 92 + Math.min(1, elapsed / 30) * 4);

  return (
    <div className="s2">
      <div className={"scan-stage fx-B" + (step >= 3 ? " lit" : "")} id="stage" data-step={step + 1}>
        <div className="pg-stage">
          {showImg && <img className={"pg" + (imgOk ? " on" : "")} src={pageSrc} alt="올린 문서" onLoad={() => setImgOk(true)} />}
          {!imgOk && <div className="pg-wait"><span className="spin" aria-hidden="true" />{queued ? `앞에 ${st.queue - 1 > 0 ? `${st.queue - 1}건` : "작업"}이 있어요. 차례가 되면 시작해요` : "문서를 여는 중"}</div>}
          {imgOk && BANDS.slice(0, Math.min(step + 1, 3)).map((bs, i) => bs.map(([t, l, w], k) => (
            <i key={`${i}-${k}`} className={"hl-band" + (i < step ? " done" : "")} style={{ top: `${t}%`, left: `${l}%`, "--w": `${w}%`, animationDelay: `${k * 0.12}s` }} />
          )))}
        </div>
        {imgOk && chips.slice(0, step + 1).map((c, i) => {
          const bad = c.startsWith("!");
          return <span key={i} className={"chip-pop" + (bad ? " bad" : "")} style={{ left: CHIP_POS[i % 4][0] + "%", top: CHIP_POS[i % 4][1] + "%" }}>
            <span className="ck">{bad ? "!" : <Ic n="check" />}</span>{bad ? c.slice(1) : c}</span>;
        })}
      </div>
      <div className="card proc">
        <div><h2>문서를 분석하고 있어요</h2><p className="lead">{fileName}</p></div>
        <ol className="steps">
          {STEPS.map((s, i) => {
            const state = i < step ? "done" : i === step && !queued ? "now" : "wait";
            return (
              <li key={i} className={"step " + state}>
                <span className="dot">{state === "done" ? <Ic n="check" /> : state === "now" ? <span className="spin" aria-hidden="true" /> : i + 1}</span>
                <div><div className="st-title">{s.t}</div><div className="st-sub">{state === "done" ? (view ? s.dn(view) : "끝났어요") : s.d}</div></div>
                <span className="st-time">{state === "done" && stepTimes[i] != null ? `${stepTimes[i].toFixed(1)}초` : ""}</span>
              </li>
            );
          })}
        </ol>
        <div className="bar"><i style={{ width: bar + "%" }} /></div>
        <div className="proc-foot">
          <span>{queued ? `차례를 기다리는 중 · ${st.queue}번째` : `${elapsed.toFixed(1)}초 경과 · 보통 30초 안에 끝나요`}</span>
          {!view && <button className="btn btn-text" onClick={onCancel}>취소</button>}
        </div>
      </div>
    </div>
  );
}
