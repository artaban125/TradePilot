/* 백엔드 API (설계서 6장 + backend/API.md)
 *   GET /health · POST /analyze · GET /status/{id} · GET /result/{id} · GET /page/{id} · POST /cancel/{id} · DELETE /jobs/{id}
 * 개발 중에는 vite 가 /api 를 백엔드로 넘긴다 (vite.config.js, .env 의 VITE_API_BASE_URL).
 * 모델 없이 화면만 볼 때는 백엔드를 TP_MODE=mock 으로 켠다 (프런트엔드에는 따로 목업 모드를 두지 않음).
 */
export const BASE = import.meta.env.VITE_API_PREFIX ?? "/api";

/* 백엔드 단계 → 화면 단계 (0 문서 읽기 · 1 금액 검산 · 2 용어 확인·번역 · 3 해설·할 일 작성 · 4 끝) */
export const STAGES = { queued: -1, ingest: 0, extract: 0, validate: 1, retrieve: 2, translate: 2, generate: 3, done: 4 };
/* 백엔드 오류 코드 → 화면 오류 종류 (ErrorScreen ERRS) */
export const ERROR_MAP = {
  ERR_UNREADABLE: "read", ERR_UNSUPPORTED_DOC: "type", ERR_MULTI_PAGE: "multi", ERR_FILE_BROKEN: "broken",
  ERR_TIMEOUT: "timeout", ERR_INTERNAL: "server", NETWORK: "server"
};
/* 올리기 전에 막히는 오류 (업로드 칸 안에 보여 줌) */
export const UPLOAD_ERRORS = ["ERR_UNSUPPORTED_FILE", "ERR_EMPTY", "ERR_TOO_LARGE"];

export class ApiError extends Error {
  constructor(code, detail, extra = {}, status = 0) {
    super(`${code}${detail ? `: ${detail}` : ""}`);
    Object.assign(this, { code, detail, extra, status });
  }
}

async function http(path, opts) {
  let r;
  try { r = await fetch(BASE + path, opts); }
  catch { throw new ApiError("NETWORK", "서버에 연결할 수 없음"); }
  let body = null;
  try { body = await r.json(); } catch { /* 본문 없음 */ }
  if (!r.ok) {
    const { code, detail, ...extra } = body || {};
    throw new ApiError(code || (r.status === 503 ? "NOT_READY" : "ERR_INTERNAL"), detail ?? (typeof body?.detail === "string" ? body.detail : null), extra, r.status);
  }
  return body;
}

/** 서버 상태 → "ok" | "loading" | "down" (+ 기준일 today) */
export async function health() {
  try {
    const h = await http("/health");
    return { state: h.ready ? "ok" : h.loading ? "loading" : "down", today: h.today, mode: h.mode, error: h.error };
  } catch {
    return { state: "down" };
  }
}

export async function analyze(file) {
  const fd = new FormData();
  fd.append("file", file);
  const r = await http("/analyze", { method: "POST", body: fd });
  return { id: r.id, fileName: r.file_name || file.name, queue: r.queue_position };
}

/** { step(0~4), stage, done, error: {code, detail, ...} | null, queue, elapsedMs, chips } */
export async function status(id) {
  const s = await http(`/status/${id}`);
  return { step: STAGES[s.stage] ?? 0, stage: s.stage, done: !!s.done, error: s.error, queue: s.queue_position,
           elapsedMs: s.elapsed_ms, chips: s.chips || [], cancelled: s.cancelled };
}

export const result = (id) => http(`/result/${id}`);
export const pageUrl = (id) => `${BASE}/page/${id}`;
export const cancel = (id) => http(`/cancel/${id}`, { method: "POST" }).catch(() => null);
export const remove = (id) => http(`/jobs/${id}`, { method: "DELETE" }).catch(() => null);

/* ---- 할 일 → 담당 부서 메일 (12-11). 백엔드가 메일 MCP 서버를 부른다. 보내기는 사람이 [전송]을 눌렀을 때만 ---- */
const jsonPost = (path, body) => http(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
export const mailDraft = (jobId, seq) => jsonPost("/mail/draft", { job_id: jobId, seq });
export const mailSend = (draftId, subject, body) => jsonPost("/mail/send", { draft_id: draftId, subject, body });
export const mailSent = (jobId) => http(`/mail/sent/${jobId}`);
