/* 문서 보관함 저장소 (hbj 12.04, 임시)
 *
 * 서버 DB가 아직 없어서 브라우저 IndexedDB에 저장한다. 함수는 members/hbj/ux/문서보관함_설계.md 5절 API와 짝이 맞다.
 *   saveDocument   ↔ POST   /documents
 *   listDocuments  ↔ GET    /documents
 *   getDocument    ↔ GET    /documents/{id}  (+ /page, /original)
 *   setChecked     ↔ PATCH  /documents/{id}/checklist/{seq}
 *   deleteDocument ↔ DELETE /documents/{id}
 * 서버가 생기면 이 파일 안만 fetch 로 바꾼다. 화면 쪽은 그대로.
 *
 * 저장 모양
 *   docs  : { id, jobId, fileName, analyzedAt, updatedAt, result(JSON), checks: { [seq]: { done, at } } }
 *   files : { id, page: Blob|null, original: Blob|null }   (큰 파일은 목록에서 읽지 않게 따로)
 */
const DB = "tradepilot-archive", VER = 1;
const listeners = new Set();
const changed = () => listeners.forEach((fn) => fn());
export const onArchiveChange = (fn) => { listeners.add(fn); return () => listeners.delete(fn); };

let dbp = null;
function db() {
  if (!dbp) dbp = new Promise((ok, fail) => {
    const rq = indexedDB.open(DB, VER);
    rq.onupgradeneeded = () => {
      const d = rq.result;
      if (!d.objectStoreNames.contains("docs")) d.createObjectStore("docs", { keyPath: "id" }).createIndex("analyzedAt", "analyzedAt");
      if (!d.objectStoreNames.contains("files")) d.createObjectStore("files", { keyPath: "id" });
    };
    rq.onsuccess = () => ok(rq.result);
    rq.onerror = () => fail(rq.error);
  });
  return dbp;
}
const req = (r) => new Promise((ok, fail) => { r.onsuccess = () => ok(r.result); r.onerror = () => fail(r.error); });
async function tx(stores, mode, fn) {
  const d = await db();
  const t = d.transaction(stores, mode);
  const out = await fn(...[].concat(stores).map((s) => t.objectStore(s)));
  await new Promise((ok, fail) => { t.oncomplete = ok; t.onerror = () => fail(t.error); t.onabort = () => fail(t.error); });
  return out;
}

/** 분석이 끝난 결과를 저장. 같은 jobId가 이미 있으면 결과만 바꾸고 체크는 둔다 */
export async function saveDocument({ result, fileName, page, original }) {
  const jobId = result?.meta?.job_id || null;
  const now = new Date().toISOString();
  const old = jobId ? (await listDocuments()).find((d) => d.jobId === jobId) : null;
  const id = old?.id || (crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) + Math.random().toString(16).slice(2));
  const doc = { id, jobId, fileName: fileName || result?.meta?.file_name || "문서", analyzedAt: old?.analyzedAt || now, updatedAt: now, result, checks: old?.checks || {} };
  await tx(["docs", "files"], "readwrite", (docs, files) => { docs.put(doc); files.put({ id, page: page || null, original: original || null }); });
  changed();
  return doc;
}

/** 목록: 최근 분석순 */
export async function listDocuments() {
  const all = await tx("docs", "readonly", (docs) => req(docs.getAll()));
  return all.sort((a, b) => (a.analyzedAt < b.analyzedAt ? 1 : -1));
}

/** 문서 하나 + 파일 */
export async function getDocument(id) {
  return tx(["docs", "files"], "readonly", async (docs, files) => {
    const [doc, f] = await Promise.all([req(docs.get(id)), req(files.get(id))]);
    return doc ? { ...doc, page: f?.page || null, original: f?.original || null } : null;
  });
}

/** 체크·해제. seq 는 결과 JSON checklist 순서(화면 키 "c" + seq) */
export async function setChecked(id, seq, done) {
  await tx("docs", "readwrite", async (docs) => {
    const doc = await req(docs.get(id));
    if (!doc) return;
    doc.checks = { ...(doc.checks || {}), [seq]: { done: !!done, at: new Date().toISOString() } };
    doc.updatedAt = new Date().toISOString();
    docs.put(doc);
  });
  changed();
}

export async function deleteDocument(id) {
  await tx(["docs", "files"], "readwrite", (docs, files) => { docs.delete(id); files.delete(id); });
  changed();
}

/** 체크 상태 → 화면 체크 맵 { c0: true, ... } */
export const checksToCk = (checks) => Object.fromEntries(Object.entries(checks || {}).filter(([, c]) => c.done).map(([k]) => ["c" + k, true]));
