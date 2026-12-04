/* 원문 위 칸 위치 (hbj 12.04)
 *
 * 백엔드 결과에는 칸 좌표(bbox)가 없다. 그래서 사용자가 올린 PDF를 브라우저에서 pdf.js로 열어
 * 글자 위치를 읽고, 추출 JSON의 영문 값(번호·날짜·금액·이름 …)을 그 글자에서 찾아 상자를 만든다.
 * - 상자 좌표는 페이지 크기에 대한 비율(0~1). 백엔드 /page 이미지는 1쪽 전체를 그린 것이라 그대로 겹친다.
 * - 글자 층이 없는 PDF·이미지 파일은 찾지 못한다 → null.
 * - 값이 문서에 다른 모양으로 적혀 있으면(날짜 형식 등) 몇 가지 흔한 모양만 시도한다. 못 찾은 칸은 표시하지 않는다.
 */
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
  return [...out].filter((x) => x.length >= 2);
}

/* 추출 JSON에서 칸 경로(f)의 값을 꺼낸다. 객체면 이름 등 대표 값 */
function pick(x, f) {
  const parts = f.replace(/\[(\d+)\]/g, ".$1").split(".");
  let v = x;
  for (const p of parts) { if (v == null) return null; v = v[p]; }
  if (v && typeof v === "object" && !Array.isArray(v)) return [v.name, v.description, v.sku].filter(Boolean);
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

/** file(PDF) + 추출 JSON + 칸 경로 목록 → { 칸경로: [상자...] }. 못 읽으면 null */
export async function locateFields(file, extraction, paths) {
  if (!file || !/pdf$/i.test(file.type || file.name || "")) return null;
  const lines = await readLines(file);
  if (!lines) return null;
  const out = {};
  for (const f of paths) {
    const vals = pick(extraction || {}, f);
    if (!vals) continue;
    const cands = [...new Set(vals.flatMap(variants).map(norm))].sort((p, q) => q.length - p.length);
    for (const c of cands) {
      const boxes = [];
      for (const ln of lines) {
        let i = ln.text.indexOf(c);
        while (i >= 0) {
          // 숫자는 더 긴 숫자의 일부(예: 1,050.05 안의 50.05)면 건너뛴다
          const before = ln.text[i - 1], after = ln.text[i + c.length];
          const isNum = /^[\d.,-]+$/.test(c);
          if (!isNum || (!/[\d.,]/.test(before || "") && !/\d/.test(after || ""))) {
            const bx = boxOf(ln, i, i + c.length);
            if (bx) boxes.push(bx);
          }
          i = ln.text.indexOf(c, i + c.length);
        }
      }
      if (boxes.length) { out[f] = boxes.slice(0, 4); break; }
    }
  }
  return out;
}
