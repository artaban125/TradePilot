/* 문서 보관함 저장소 (hbj 12.04 → 12.07 서버 저장)
 *
 * 서버(백엔드 SQLite, backend/src/archive.py)에 저장한다. 화면은 이 파일의 함수만 쓴다.
 *   listDocuments  ↔ GET    /documents
 *   getDocument    ↔ GET    /documents/{id}  (+ /page, /original 을 Blob 으로)
 *   findSaved      ↔ GET    /documents/by-job/{jobId}
 *   setChecked     ↔ PATCH  /documents/{id}/checklist/{seq}
 *   deleteDocument ↔ DELETE /documents/{id}
 *   clearArchive   ↔ DELETE /documents
 *
 * 저장은 서버가 한다. 분석이 끝나면 백엔드가 **시연 문서(허용 목록 SHA-256)만** 자동으로 저장하고,
 * 실제 회사 문서는 저장하지 않는다. 화면은 저장됐는지 findSaved 로 물어보기만 한다.
 *
 * 돌려주는 모양 (서버 응답 그대로)
 *   { id, jobId, fileName, analyzedAt, updatedAt, docType, result(JSON), checks: { [seq]: { done, at } } }
 */
import { BASE } from "../api/client.js";

const listeners = new Set();
const changed = () => listeners.forEach((fn) => fn());
export const onArchiveChange = (fn) => { listeners.add(fn); return () => listeners.delete(fn); };

async function call(path, opts) {
  const r = await fetch(BASE + path, opts);
  if (!r.ok) { const e = new Error(`보관함 ${r.status}`); e.status = r.status; throw e; }
  return r.json();
}
const blob = (path) => fetch(BASE + path).then((r) => (r.ok ? r.blob() : null)).catch(() => null);

/** 목록: 최근 분석순 */
export const listDocuments = () => call("/documents");

/** 문서 하나 + 1쪽 이미지·원본(Blob). 없으면 null */
export async function getDocument(id) {
  try {
    const [doc, page, original] = await Promise.all([call(`/documents/${id}`), blob(`/documents/${id}/page`), blob(`/documents/${id}/original`)]);
    return { ...doc, page, original };
  } catch { return null; }
}

/** 분석한 작업이 보관함에 저장됐는지. 서버가 결과를 낸 직후에 저장하므로 0.3초 간격으로 몇 번 묻는다.
 *  저장됐으면 문서 id, 시연 문서가 아니라 저장 안 됐으면 null. 서버에 연결이 안 되면(옛 서버 포함) 오류를 던진다 */
export async function findSaved(jobId, tries = 10) {
  for (let i = 0; i < tries; i++) {
    const r = await fetch(`${BASE}/documents/by-job/${jobId}`);
    if (r.ok) { changed(); return (await r.json()).id; }
    if (r.status !== 404 || (await r.json().catch(() => ({}))).detail !== "문서 없음") throw new Error(`보관함 ${r.status}`);
    await new Promise((ok) => setTimeout(ok, 300));
  }
  return null;
}

/** 체크·해제. seq 는 결과 JSON checklist 순서(화면 키 "c" + seq) */
export async function setChecked(id, seq, done) {
  await call(`/documents/${id}/checklist/${seq}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ done: !!done }) });
  changed();
}

/** 보관함 비우기: 서버 보관함의 문서를 모두 지운다 */
export async function clearArchive() {
  await call("/documents", { method: "DELETE" });
  changed();
}

export async function deleteDocument(id) {
  await call(`/documents/${id}`, { method: "DELETE" });
  changed();
}

/** 체크 상태 → 화면 체크 맵 { c0: true, ... } */
export const checksToCk = (checks) => Object.fromEntries(Object.entries(checks || {}).filter(([, c]) => c.done).map(([k]) => ["c" + k, true]));
