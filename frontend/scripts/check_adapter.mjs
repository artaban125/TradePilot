/* 어댑터 검사 (node scripts/check_adapter.mjs, npm run check:adapter)
 * 1) 스키마 예시 추출 JSON → 화면 데이터: 화면에 안 나오는 스키마 칸이 없는지
 * 2) 백엔드 결과 JSON(TP_MODE=mock 으로 만든 4건) → 화면 데이터: 확인 필요·용어·할 일 근거가 칸에 이어지는지
 */
import { readFileSync } from "node:fs";
import { fromExtraction } from "../src/adapters/fromExtraction.js";
import { fromResult, rowKey } from "../src/adapters/fromResult.js";

const load = (p) => JSON.parse(readFileSync(new URL(p, import.meta.url), "utf8"));
let bad = 0;
const fail = (m) => { bad++; console.log("  ✗", m); };

for (const n of ["invoice.example.json", "purchase_order.example.json"]) {
  const { view, unshown } = fromExtraction(load(`../src/mocks/${n}`), { fileName: n });
  console.log(`${n}: 묶음 ${view.groups.length}, 칸 ${view.groups.reduce((a, g) => a + g.rows.length, 0)}, 품목 ${view.items.length}, 금액 줄 ${view.totals.length}`);
  if (unshown.length) fail(`화면에 안 나오는 칸: ${unshown.join(", ")}`);
}

for (const k of ["inv", "err", "cond", "po"]) {
  const res = load(`../src/mocks/result_${k}.json`);
  const v = fromResult(res, { today: "2024-10-14" });
  const keys = new Set([...v.groups.flatMap((g) => g.rows.map((r) => r.f)), ...v.totals.map((r) => r.f), ...v.items.map((i) => i.f), "items", ...(v.route ? ["trade.port_of_loading", "trade.port_of_discharge"] : [])]);
  const todos = Object.values(v.checklist).flat();
  console.log(`result_${k}: ${v.docBadge} · 확인 필요 ${v.issues.length} · 기한 ${v.summary.key.value} D-${v.summary.key.dday}${v.summary.key.estimated ? " (추정)" : ""} · 용어 ${Object.keys(v.terms).length} · 해설 ${v.explain.length}문단 · 할 일 ${todos.length}`);
  v.issues.forEach((i) => { if (!keys.has(i.f)) fail(`확인 필요 칸 없음: ${i.f}`); });
  todos.forEach((t) => t.src.forEach(([f]) => { if (!keys.has(f)) fail(`할 일 근거 칸 없음: ${f} (${t.t})`); }));
  for (const f of res.fields) if (!rowKey(f.path, keys) && !["doc_type", "invoice_kind"].includes(f.path)) fail(`결과 칸이 화면 칸에 안 이어짐: ${f.path}`);
  const segTerms = (r) => [...(r.segs || []), ...(r.lsegs || [])].map((s) => s.term);
  const used = new Set([...v.groups.flatMap((g) => g.rows.flatMap(segTerms)), ...v.totals.flatMap(segTerms), ...v.explain.flat().map((s) => s.term)].filter(Boolean));
  const unusedTerms = Object.keys(v.terms).filter((id) => !used.has(id));
  if (unusedTerms.length) console.log(`  · 칸·해설 글에서 못 찾은 용어: ${unusedTerms.join(", ")}`);
}
console.log(bad ? `\n문제 ${bad}건` : "\n문제 없음");
process.exit(bad ? 1 : 0);
