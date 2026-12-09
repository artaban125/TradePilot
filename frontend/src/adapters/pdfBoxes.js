/* 원문 위 칸 위치 (hbj 12.04)
 *
 * 백엔드 결과에는 칸 좌표(bbox)가 없다. 그래서 사용자가 올린 PDF를 브라우저에서 pdf.js로 열어
 * 글자 위치를 읽고, 추출 JSON의 영문 값(번호·날짜·금액·이름 …)을 그 글자에서 찾아 상자를 만든다.
 * - 상자 좌표는 페이지 크기에 대한 비율(0~1). 백엔드 /page 이미지는 1쪽 전체를 그린 것이라 그대로 겹친다.
 * - 글자 층이 없는 PDF·사진·스캔: 원문 그림(/page)을 백엔드 글자 인식(POST /api/ocr, RapidOCR CPU)에 보내 글자 위치를 받는다.
 *   (12-09, 시험 기록 members/hbj/ocr_test) 글자 인식이 없는 환경(mock 등)이면 → null.
 * - OCR 은 띄어쓰기를 자주 빼먹어서('07Dec2026') 띄어쓰기를 빼고 비교한다. 전자 PDF 도 같은 규칙.
 * - 값이 문서에 다른 모양으로 적혀 있으면(날짜 형식 등) 몇 가지 흔한 모양만 시도한다. 못 찾은 칸은 표시하지 않는다.
 */
import { BASE } from "../api/client.js";
const MON = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"];
const MONTH = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"];
const norm = (s) => String(s).toLowerCase().replace(/\s+/g, " ").trim();

/* 값 하나 → 문서에서 찾아볼 글자 후보들 */
function variants(val) {
  if (val == null || val === "") return [];
  const s = String(val).trim();
  const out = new Set([s]);
  const d = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s);
  if (d) {
    const [, y, m, dd] = d, mi = +m - 1, di = +dd;
    [`${dd}/${m}/${y}`, `${m}/${dd}/${y}`, `${dd}.${m}.${y}`, `${y}.${m}.${dd}`, `${y}/${m}/${dd}`,
      `${di} ${MON[mi]} ${y}`, `${dd} ${MON[mi]} ${y}`, `${di} ${MONTH[mi]} ${y}`, `${dd} ${MONTH[mi]} ${y}`,
      `${MON[mi]} ${di}, ${y}`, `${MONTH[mi]} ${di}, ${y}`, `${di}-${MON[mi]}-${y}`, `${dd}-${MON[mi]}-${y}`, `${di} ${MON[mi]}. ${y}`
    ].forEach((x) => out.add(x));
    return [...out];
  }
  if (/^-?\d+(\.\d+)?$/.test(s)) {
    const n = Number(s);
    // 작은 정수(수량 등)는 문서 여기저기에 나와서 찾지 않는다
    if (!s.includes(".") && Math.abs(n) < 1000) return [];
    if (s.includes(".")) out.add(n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }));
    else out.add(n.toLocaleString("en-US"));
    return [...out];
  }
  if (s.length > 28) out.add(s.slice(0, 28));          // 긴 글(결제 조건 등)은 앞부분만으로도 찾아본다
  if (s.length > 20) out.add(s.slice(0, 16));          // 두 줄로 나뉜 긴 글(운송사·요청 사항)은 앞 16자로도 (12-09)
  return [...out].filter((x) => x.length >= 2);
}

/* 추출 JSON에서 칸 경로(f)의 값을 꺼낸다. 객체면 이름 등 대표 값 */
function pick(x, f) {
  const parts = f.replace(/\[(\d+)\]/g, ".$1").split(".");
  let v = x;
  for (const p of parts) { if (v == null) return null; v = v[p]; }
  if (v && typeof v === "object" && !Array.isArray(v)) {
    if (v.rule) return v.place ? [`${v.rule} ${v.place}`, v.rule] : [v.rule];   // 인코텀즈 {rule, place} (12-09: 전에는 못 찾았음)
    return [v.name, v.description, v.sku].filter(Boolean);
  }
  return Array.isArray(v) ? null : [v];
}

/* 1쪽 글자 → 줄 단위 [{text, spans:[{a,b,x,y,w,h}]}] (좌표는 비율) */
async function readLines(file) {
  const pdfjs = await import("pdfjs-dist");
  const { default: workerUrl } = await import("pdfjs-dist/build/pdf.worker.min.mjs?url");
  pdfjs.GlobalWorkerOptions.workerSrc = workerUrl;
  const doc = await pdfjs.getDocument({ data: await file.arrayBuffer() }).promise;
  try {
    const page = await doc.getPage(1);
    const vp = page.getViewport({ scale: 1 });
    const tc = await page.getTextContent();
    const items = [];
    for (const it of tc.items) {
      if (!it.str || !it.str.trim()) continue;
      const t = pdfjs.Util.transform(vp.transform, it.transform);
      const fh = Math.hypot(t[2], t[3]) || 10;
      items.push({ str: it.str.replace(/\s+/g, " "), x: t[4], base: t[5], w: it.width * vp.scale, fh });
    }
    if (!items.length) return null;
    items.sort((a, b) => a.base - b.base || a.x - b.x);
    const lines = [];
    for (const it of items) {
      const ln = lines.find((l) => Math.abs(l.base - it.base) < Math.max(2, it.fh * 0.3));
      ln ? ln.items.push(it) : lines.push({ base: it.base, items: [it] });
    }
    return lines.map((l) => {
      l.items.sort((a, b) => a.x - b.x);
      let text = "", prev = null;
      const spans = [];
      for (const it of l.items) {
        if (prev && it.x - (prev.x + prev.w) > it.fh * 0.15 && !text.endsWith(" ")) text += " ";
        const a = text.length;
        text += it.str.toLowerCase();
        spans.push({ a, b: text.length, x: it.x / vp.width, y: (it.base - it.fh * 0.95) / vp.height, w: it.w / vp.width, h: (it.fh * 1.25) / vp.height });
        prev = it;
      }
      return { text, spans };
    });
  } finally {
    doc.destroy();
  }
}

/* 사진·스캔: 원문 그림 → OCR 서버 → 줄 단위 (readLines 와 같은 모양). 조각 좌표는 이미 비율 */
async function ocrLines(pageSrc) {
  if (!pageSrc) return null;
  const img = await fetch(pageSrc).then((r) => (r.ok ? r.blob() : null));
  if (!img) return null;
  const res = await fetch(`${BASE}/ocr`, { method: "POST", body: img });
  if (!res.ok) return null;
  const { items } = await res.json();
  if (!items?.length) return null;
  items.sort((a, b) => a.y + a.h / 2 - (b.y + b.h / 2) || a.x - b.x);
  const lines = [];
  for (const it of items) {
    const cy = it.y + it.h / 2;
    const ln = lines.find((l) => Math.abs(l.cy - cy) < Math.max(0.004, it.h * 0.45));
    ln ? ln.items.push(it) : lines.push({ cy, items: [it] });
  }
  return lines.map((l) => {
    l.items.sort((a, b) => a.x - b.x);
    let text = "";
    const spans = [];
    for (const it of l.items) {
      if (text && !text.endsWith(" ")) text += " ";
      const a = text.length;
      text += it.str.toLowerCase();
      spans.push({ a, b: text.length, x: it.x, y: it.y, w: it.w, h: it.h });
    }
    return { text, spans };
  });
}

/* 띄어쓰기를 뺀 글자 + 원래 위치 표 */
function compact(text) {
  const keep = [];
  for (let i = 0; i < text.length; i++) if (text[i] !== " ") keep.push(i);
  return { t: keep.map((i) => text[i]).join(""), keep };
}

/* 줄 글자의 [a, b) 구간 → 상자 */
function boxOf(line, a, b) {
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
  for (const s of line.spans) {
    if (s.b <= a || s.a >= b) continue;
    const len = Math.max(1, s.b - s.a);
    const ca = Math.max(a, s.a) - s.a, cb = Math.min(b, s.b) - s.a;
    x0 = Math.min(x0, s.x + (s.w * ca) / len); x1 = Math.max(x1, s.x + (s.w * cb) / len);
    y0 = Math.min(y0, s.y); y1 = Math.max(y1, s.y + s.h);
  }
  if (!Number.isFinite(x0)) return null;
  const pad = 0.003;
  return { x: x0 - pad, y: y0 - pad / 2, w: x1 - x0 + pad * 2, h: y1 - y0 + pad };
}

/* 원문 글자 줄 캐시: 처리 중 화면에서 미리 읽어 두고(prefetchLines) 결과 화면이 그대로 쓴다 (12-09)
 * 키는 원문 그림 주소(같은 작업이면 처리 중·결과 화면이 같은 주소). 값은 Promise<{ lines, via, ms, early }> */
const lineCache = new Map();
function getLines(file, pageSrc, early = false) {
  const key = pageSrc || null;
  if (key && lineCache.has(key)) return lineCache.get(key);
  const p = (async () => {
    let lines = null;
    if (file && /pdf$/i.test(file.type || file.name || "")) lines = await readLines(file).catch(() => null);
    if (lines) return { lines, via: "pdf", ms: null, early };
    const t0 = performance.now();
    lines = await ocrLines(pageSrc).catch(() => null);
    return { lines, via: "ocr", ms: Math.round(performance.now() - t0), early };
  })();
  if (key) {
    lineCache.set(key, p);
    if (lineCache.size > 12) lineCache.delete(lineCache.keys().next().value);
    p.then((r) => { if (!r.lines) lineCache.delete(key); });   // 실패(OCR 서버 없음 등)는 다음에 다시 시도
  }
  return p;
}

/** 처리 중 화면에서 원문 그림이 뜨면 부른다: PDF 글자 층 또는 OCR 을 미리 읽어 둔다. 기다리지 않는다 */
export function prefetchLines(file, pageSrc) {
  if (pageSrc) getLines(file, pageSrc, true);
}

/** file(PDF) + 추출 JSON + 칸 경로 목록 (+ 원문 그림 주소) → { 칸경로: [상자...] }. 못 읽으면 null
 *  결과의 via: "pdf"(PDF 글자 층) | "ocr"(사진·스캔 글자 인식), ocrMs: OCR 시간, early: 처리 중에 미리 읽었는지 */
export async function locateFields(file, extraction, paths, pageSrc) {
  const { lines, via, ms: ocrMs, early } = await getLines(file, pageSrc);
  if (!lines) return null;
  const packed = lines.map((ln) => compact(ln.text));
  const out = {};
  for (const f of paths) {
    const vals = pick(extraction || {}, f);
    if (!vals) continue;
    const cands = [...new Set(vals.flatMap(variants).map((x) => norm(x).replace(/ /g, "")))].filter(Boolean).sort((p, q) => q.length - p.length);
    for (const c of cands) {
      const boxes = [];
      lines.forEach((ln, k) => {
        const { t, keep } = packed[k];
        let i = t.indexOf(c);
        while (i >= 0) {
          const a = keep[i], b = keep[i + c.length - 1] + 1;    // 원래 글자 위치
          // 숫자는 더 긴 숫자의 일부(예: 1,050.05 안의 50.05)면 건너뛴다 (원래 글자로 앞뒤를 본다)
          const before = ln.text[a - 1], after = ln.text[b];
          const isNum = /^[\d.,-]+$/.test(c);
          if (!isNum || (!/[\d.,]/.test(before || "") && !/\d/.test(after || ""))) {
            const bx = boxOf(ln, a, b);
            if (bx) boxes.push(bx);
          }
          i = t.indexOf(c, i + c.length);
        }
      });
      if (boxes.length) { out[f] = boxes.slice(0, 4); break; }
    }
  }
  Object.defineProperties(out, { via: { value: via }, ocrMs: { value: ocrMs }, early: { value: early } });
  return out;
}
