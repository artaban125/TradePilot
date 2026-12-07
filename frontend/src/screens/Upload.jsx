/* S1 업로드 (프로토타입 renderUpload). 12-07부터 홈 위에 뜨는 '문서 불러오기' 팝업 안에서 쓴다(App.jsx .up-modal) */
import { useRef, useState } from "react";
import { Ic } from "../ui/icons.jsx";
import { toast } from "../ui/common.jsx";

/* 올리기 전 검사 (백엔드 ingest.check_upload 와 같은 규칙) */
export function checkFile(f) {
  const ext = (f.name.split(".").pop() || "").toLowerCase();
  if (f.size === 0) return { title: "빈 파일이에요", msg: "파일 크기가 0바이트예요. 저장이 끝난 파일인지 확인하고 다시 올려 주세요." };
  if (!["pdf", "jpg", "jpeg", "png"].includes(ext)) return { title: `${ext.toUpperCase() || "이"} 파일은 지원하지 않아요`, msg: "PDF나 JPG·PNG 이미지로 저장해서 다시 올려 주세요." };
  if (f.size > 20 * 1048576) return { title: "파일이 20MB보다 커요", msg: `지금 파일은 ${(f.size / 1048576).toFixed(1)}MB예요. 해상도를 낮춰 스캔하거나 PDF를 압축해서 올려 주세요.` };
  return null;
}

const H = {
  ok: ["h-ok", "분석 준비됨", ""],
  loading: ["h-wait", "분석 모델을 불러오는 중", "보통 1~2분 걸려요. 파일은 먼저 골라 두셔도 돼요."],
  down: ["h-down", "분석 서버에 연결할 수 없어요", "지금은 새 문서를 분석할 수 없어요. 잠시 후 다시 시도해 주세요."],
  check: ["h-wait", "서버 확인 중", ""]
};

export default function Upload({ health, file, fileErr, onPick, onStart, starting }) {
  const input = useRef(null);
  const [over, setOver] = useState(false);
  const off = health === "down";
  const h = H[health] || H.check;
  const pick = () => input.current && input.current.click();
  const accept = (fs) => {
    if (!fs || !fs.length) return;
    if (fs.length > 1) toast("한 번에 한 문서만 올릴 수 있어요. 첫 파일만 선택했어요.");
    onPick(fs[0]);
  };

  let zone;
  if (file && !fileErr) {
    const ext = file.name.split(".").pop().toUpperCase();
    zone = (
      <div className="dz-inner">
        <div className="file-chip"><span className={"file-ic" + (ext === "PDF" ? "" : " img")}>{ext}</span>
          <div className="file-meta"><div className="file-name">{file.name}</div>
            <div className="file-sub"><span>{(file.size / 1048576).toFixed(1)} MB</span><span className="pill pill-ok"><Ic n="check" />지원 형식</span></div></div></div>
        <div className="dz-actions">
          <button className="btn btn-primary" id="go" disabled={health !== "ok" || starting} onClick={(e) => { e.stopPropagation(); onStart(); }}>
            {starting ? "올리는 중…" : health === "ok" ? "분석 시작" : health === "loading" ? "준비되면 시작할 수 있어요" : health === "down" ? "지금은 분석할 수 없어요" : "서버 확인 중…"}
          </button>
          <button className="btn btn-ghost" id="pick2" onClick={(e) => { e.stopPropagation(); pick(); }}>다른 파일</button>
        </div>
      </div>
    );
  } else if (fileErr) {
    zone = (
      <div className="dz-inner"><div className="dz-icon" style={{ background: "var(--danger-soft)", color: "var(--danger)" }}><Ic n="alert" /></div>
        <div className="dz-err">{fileErr.title}</div><div className="dz-sub">{fileErr.msg}</div>
        <div className="dz-actions"><button className="btn btn-primary" onClick={(e) => { e.stopPropagation(); pick(); }}>다른 파일 선택</button></div></div>
    );
  } else {
    zone = (
      <div className="dz-inner"><div className="dz-icon"><Ic n="upload" /></div>
        <div className="dz-title">파일을 여기에 끌어다 놓으세요</div>
        <div className="dz-sub">또는 <button className="btn btn-primary btn-sm" style={{ margin: "0 4px" }} onClick={(e) => { e.stopPropagation(); pick(); }}>파일 선택</button></div>
        <div className="dz-rules"><span className="pill pill-mute">JPG · PNG · PDF</span><span className="pill pill-mute">1페이지</span><span className="pill pill-mute">최대 20MB</span><span className="pill pill-mute">영문 송장 · 발주서</span></div></div>
    );
  }

  return (
    <div className="s1">
      <div className="s1-hero"><span className="eyebrow">영문 송장 · 발주서</span>
        <h2>문서 불러오기</h2>
        <p>1페이지 문서를 올리면 약 30초 안에 거래정보 표, 쉬운 해설, 체크리스트로 정리해 드려요.</p></div>
      <div className="drop">
        <div className="drop-head"><span className="drop-t">새 문서 분석</span><span className={"health " + h[0]} role="status"><i />{h[1]}</span></div>
        {h[2] && <div className={"health-note " + h[0]}>{off ? <Ic n="offline" /> : <span className="spin" aria-hidden="true" />}<span>{h[2]}</span></div>}
        <div className={"drop-zone" + (fileErr ? " err" : "") + (off ? " off" : "") + (over ? " over" : "")} role="button" tabIndex={0} aria-label="파일 올리기" aria-disabled={off || undefined}
          onClick={() => { if (!off && (!file || fileErr)) pick(); }}
          onKeyDown={(e) => { if (!off && (e.key === "Enter" || e.key === " ") && e.target === e.currentTarget) { e.preventDefault(); pick(); } }}
          onDragEnter={(e) => { e.preventDefault(); setOver(true); }} onDragOver={(e) => { e.preventDefault(); setOver(true); }}
          onDragLeave={(e) => { e.preventDefault(); setOver(false); }}
          onDrop={(e) => { e.preventDefault(); setOver(false); if (off) { toast("지금은 분석 서버에 연결할 수 없어요"); return; } accept(e.dataTransfer && e.dataTransfer.files); }}>
          {zone}
        </div>
      </div>
      <input type="file" ref={input} hidden accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
        onChange={(e) => { accept(e.target.files); e.target.value = ""; }} />
    </div>
  );
}
