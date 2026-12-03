/* S4 오류 (프로토타입 renderError). 오류 코드 → 종류는 api/client.js ERROR_MAP */
import { useEffect } from "react";
import { Ic } from "../ui/icons.jsx";
import { CopyBtn } from "../ui/common.jsx";

const SUPPORT = ["지원하는 문서", "영문 상업 송장 · 발주서, 1페이지"];
const ERRS = {
  read: { ic: "blur", title: "문서 글자를 읽지 못했어요", msg: "흐리거나 기울어진 스캔일 수 있어요. 더 선명하게 다시 스캔해서 올려 주세요.",
    meta: () => [["이렇게 해 보세요", "300dpi 이상, 문서가 반듯하게 놓인 상태로 스캔"], SUPPORT] },
  type: { ic: "question", title: "송장이나 발주서가 아닌 것 같아요", msg: "TradePilot은 영문 상업 송장과 발주서만 정리할 수 있어요. 올린 문서가 맞는지 확인해 주세요.",
    meta: () => [["확인할 것", "견적서·포장 명세서·선하증권은 아직 정리하지 못해요"], SUPPORT] },
  multi: { ic: "question", title: "1페이지 문서만 올릴 수 있어요", msg: (e) => `올린 PDF가 ${e.pages || "여러 "}페이지예요. 송장이나 발주서가 있는 페이지 1장만 따로 저장해서 올려 주세요.`,
    meta: (e) => [["올린 파일", `PDF ${e.pages || "여러 "}페이지`], SUPPORT] },
  broken: { ic: "blur", title: "파일을 열 수 없어요", msg: "파일이 손상되었거나 암호가 걸려 있을 수 있어요. 원본을 다시 저장하거나 암호를 풀어서 올려 주세요.",
    meta: () => [["이렇게 해 보세요", "PDF는 다시 내보내기, 이미지는 다시 스캔"], SUPPORT] },
  timeout: { ic: "timer", title: "처리 시간이 너무 오래 걸렸어요", msg: "서버가 바쁠 수 있어요. 같은 파일로 잠시 후 다시 시도해 주세요.",
    meta: (e) => [["걸린 시간", e.detail || "120초 넘게 응답 없음"], ["다시 해도 같다면", "담당자에게 아래 오류 코드를 알려 주세요"]] },
  server: { ic: "alert", title: "처리하다가 문제가 생겼어요", msg: "문서 문제가 아니라 서버 쪽 문제예요. 잠시 후 같은 파일로 다시 시도해 주세요.",
    meta: () => [["문서는", "문제없어요. 다시 올리지 않아도 돼요"], ["다시 해도 같다면", "담당자에게 아래 오류 코드를 알려 주세요"]] }
};
export const RETRY = ["timeout", "server"];

export default function ErrorScreen({ kind, err, fileName, jobId, onRetry, onUpload }) {
  const e = ERRS[kind] || ERRS.server;
  const retry = RETRY.includes(kind);
  const code = `${err?.code || "ERR_INTERNAL"}${jobId ? ` · req ${jobId}` : ""}`;
  useEffect(() => { document.title = "처리하지 못했어요 · TradePilot"; }, []);
  return (
    <div className="s4"><div className="card err-card">
      <div className={"err-ic" + (retry ? " sys" : "")}><Ic n={e.ic} /></div>
      <span className="err-file"><Ic n="doc" />{fileName}</span>
      <h2>{e.title}</h2><p>{typeof e.msg === "function" ? e.msg(err || {}) : e.msg}</p>
      <div className="err-meta">{e.meta(err || {}).map((m) => <div key={m[0]}><b>{m[0]}</b>{m[1]}</div>)}</div>
      <div className="err-actions">
        <button className="btn btn-primary" onClick={retry ? onRetry : onUpload}>{retry ? "다시 시도" : "다시 올리기"}</button>
        <button className="btn btn-ghost" onClick={onUpload}>다른 파일 올리기</button>
      </div>
      <div className="err-foot"><span className="err-code">{code}</span>
        <CopyBtn v={code} label="오류 코드" className="btn btn-text btn-xs">코드 복사</CopyBtn>
        <button className="btn btn-text btn-xs" data-help><Ic n="help" />도움말</button></div>
    </div></div>
  );
}
