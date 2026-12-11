/* 백엔드 결과 JSON (GET /result/{id}, backend/API.md) → 화면 데이터
 *
 * 1) extraction(영문 원본) 으로 칸 배치를 만든다 (fromExtraction.js)
 * 2) fields[path] 의 한국어 값·출처(✦ AI 번역 / 용어집 / 번역 확인 필요)를 칸마다 얹는다
 * 3) issues → 확인 필요 배너와 칸 표시, key_date → 요약 기한·D-day, terms → 점선 밑줄 용어,
 *    explanation → 쉬운 해설(용어 위치 포함), checklist → 체크리스트 (부서 구분 없이 한 목록)
 */
import { fromExtraction, fmtMoney, fmtDate, countryKo } from "./fromExtraction.js";

const LLM_SRC = new Set(["llm"]);
/* 근거 칸 이름: 화면에 그 경로 칸이 따로 없을 때 쓰는 한국어 이름 */
const PATH_KO = {
  bank: "송금 계좌", parties: "거래 당사자", trade: "운송·결제 조건", totals: "금액", items: "품목",
  other_fields: "그 밖의 항목", "trade.incoterms": "인도 조건", instructions: "요청 사항", notes: "비고"
};
const REVIEW_SRC = new Set(["needs_review", "pending"]);

const dayDiff = (iso, today) => {
  if (!iso || !today) return null;
  const a = Date.parse(iso + "T00:00:00Z"), b = Date.parse(today + "T00:00:00Z");
  return Number.isFinite(a) && Number.isFinite(b) ? Math.round((a - b) / 86400000) : null;
};
/* 칸 경로 → 화면 칸 이름 (issues·checklist 의 경로가 칸보다 자세할 때 가장 가까운 칸으로) */
export function rowKey(path, keys) {
  if (!path) return null;
  if (keys.has(path)) return path;
  const m = /^items\[(\d+)\]/.exec(path);
  if (m) return keys.has(`items[${m[1]}]`) ? `items[${m[1]}]` : "items";
  let p = path;
  while (p.includes(".")) { p = p.slice(0, p.lastIndexOf(".")); if (keys.has(p)) return p; }
  if (path.startsWith("totals.taxes")) return keys.has("totals.tax_total") ? "totals.tax_total" : null;
  return null;
}

export function fromResult(res, { today } = {}) {
  const x = res.extraction || {};
  const { view: v, unshown } = fromExtraction(x, { fileName: res.meta?.file_name || "" });
  const F = Object.fromEntries((res.fields || []).map((f) => [f.path, f]));
  const ko = (p) => (F[p] && F[p].ko != null ? F[p].ko : null);
  today = today || null;

  /* ---- 용어: 칸 경로 → 용어 id ---- */
  const terms = {};
  const termAt = {};
  for (const t of res.terms || []) {
    terms[t.id] = t;
    for (const p of t.paths || []) (termAt[p] ||= []).push(t.id);
  }

  /* ---- 칸마다 한국어 값 얹기 ---- */
  const isPO = v.kind === "po";
  const apply = (r) => {
    const f = F[r.f];
    if (r.party) {                                             // 당사자: 이름 + "나라 · 도시"
      const base = r.f;
      r.r = [ko(base + ".country") || countryKo(r.party.country), r.party.city].filter(Boolean).join(" · ") || null;
      if (r.party.tax_id) r.sub = `사업자·세금 번호 ${r.party.tax_id}`;
      return r;
    }
    if (r.f === "trade.incoterms") {                           // 인도 조건: 규칙 한국어 + 장소
      const rule = ko("trade.incoterms.rule"), place = x.trade?.incoterms?.place;
      if (rule) { r.v = [rule, place].filter(Boolean).join(" · "); r.r = r.raw; }
      r.terms = termAt["trade.incoterms.rule"];
      return r;
    }
    if (!f) return r;
    r.terms = termAt[r.f];
    if (REVIEW_SRC.has(f.source)) { r.review = f.review_reason || (f.source === "pending" ? "번역하지 못했어요" : "번역 확인 필요"); return r; }
    if (r.date || f.source === "raw") return r;                // 날짜는 2024.10.21, 원문 그대로인 값은 그대로
    if (f.ko != null && f.ko !== r.v) {
      if (LLM_SRC.has(f.source)) r.ai = true;
      r.r = String(f.ko).includes(f.raw) || ["invoice_kind", "doc_type"].includes(r.f) ? null : r.r || f.raw;   // 한국어 값에 원문이 이미 있으면 원문 줄 생략
      r.v = f.ko;
    }
    return r;
  };
  v.groups.forEach((g) => g.rows.forEach(apply));
  v.totals.forEach((r) => {
    if (r.taxLabel && ko(r.taxPath)) r.l = `세금 (${ko(r.taxPath).replace(/\s*\([^)]*\)/, "")})`;
    if (r.taxPath && termAt[r.taxPath]) r.terms = termAt[r.taxPath];
  });
  /* 할인 줄: 어느 품목에 몇 % 할인인지 (스키마에 설명이 없어 품목 할인율로 만든다) */
  const disc = v.totals.find((r) => r.f === "totals.discount_total");
  v.items.forEach((it, i) => {
    const f = F[`items[${i}].description`];
    if (f) {
      if (REVIEW_SRC.has(f.source)) { it.src = "needs_review"; it.why = f.review_reason || "번역 확인 필요"; }
      else if (f.ko && f.ko !== it.raw) { it.ko = f.ko; it.src = f.source; }
    }
  });
  if (disc) {
    const by = {};
    v.items.forEach((it) => { if (it.disc) (by[it.disc] ||= []).push(it.ko || it.raw); });
    const parts = Object.entries(by).map(([rate, names]) => `${names.length > 2 ? `품목 ${names.length}종` : names.join("·")} ${rate}`);
    if (parts.length) disc.l = `할인 (${parts.join(", ")})`;
  }
  /* 경로 그림 (발주서) */
  if (v.route) {
    const sp = (s) => { const [a, ...b] = String(s || "").split(","); return [a.trim(), b.join(",").trim()]; };
    const [fa, fb] = sp(v.route.from), [ta, tb] = sp(v.route.to);
    v.route = { from: fa || "—", fromSub: fb || "선적항", to: ta || "—", toSub: tb || "도착항", mark: v.route.mark || "" };
  }

  /* ---- 칸 이름 목록 (경로 → 칸) ---- */
  const keys = new Set([...v.groups.flatMap((g) => g.rows.map((r) => r.f)), ...v.totals.map((r) => r.f), ...v.items.map((it) => it.f), "items",
    ...(v.route ? ["trade.port_of_loading", "trade.port_of_discharge"] : [])]);
  const allRows = v.groups.flatMap((g) => g.rows).concat(v.totals);
  const label = (p) => {
    const k = rowKey(p, keys);
    const r = allRows.find((y) => y.f === k);
    if (r) return [k, PATH_KO[p] || r.l.replace(/\s*\(.*\)$/, "")];
    if (k && k.startsWith("items")) return [k, "품목"];
    if (k && k.startsWith("trade.port_of")) return [k, k.endsWith("loading") ? "선적항" : "도착항"];
    // 묶음 경로(bank, parties …)는 그 아래 첫 칸으로 잇고, 이름은 한국어로 (12.03 통합화면 10번)
    const child = allRows.find((y) => y.f.startsWith(p + "."));
    const name = PATH_KO[p] || (F[p] && F[p].label) || (child && child.l.replace(/\s*\(.*\)$/, "")) || p;
    return [child ? child.f : k || p, name];
  };

  /* ---- 검산 결과 (오류·주의). 화면에는 '확인 필요' 대신 원인 이름(금액 오류 등)을 쓴다 (12-09) ---- */
  const cur = v.currency || "";
  v.issues = (res.issues || []).map((i) => {
    const f = rowKey(i.fields?.[0], keys) || i.fields?.[0];
    const out = { id: i.id, sev: i.severity === "error" ? "error" : "warning", f, fields: (i.fields || []).map((p) => rowKey(p, keys) || p), title: i.title, msg: i.message, detail: i.detail, cause: causeOf(i) };
    if (i.values) {
      const c = Number(i.values.computed), d = Number(i.values.document);
      const what = f === "totals.total" ? "총액" : "값";
      out.cmp = [[`문서에 적힌 ${what}`, fmtMoney(d), true], [`계산한 ${what}`, fmtMoney(c)], ["차이", fmtMoney(Math.abs(d - c))]];
    }
    return out;
  });
  const issueMap = {};
  v.issues.forEach((i) => i.fields.forEach((f) => { if (issueMap[f] !== "error") issueMap[f] = i.sev; }));
  v.issueMap = issueMap;
  v.causes = causeList(v.issues);

  /* ---- 요약: 금액·핵심 기한 ---- */
  const kd = res.key_date || {};
  const totIss = v.issues.find((i) => i.f === "totals.total" && i.cmp);
  v.summary.totalBad = totIss ? { computed: totIss.cmp[1][1] } : null;
  const conflict = v.issues.some((i) => i.id.startsWith("R-13"));
  const termsKo = ko("payment_terms") || x.payment_terms;
  v.summary.key = {
    label: kd.label || v.summary.key.label,
    value: fmtDate(kd.value) || "문서에 없음",
    dday: dayDiff(kd.value, today) ?? kd.d_day,   // 저장된 문서는 볼 때의 날짜로 다시 센다
    estimated: !!kd.estimated, conflict,
    sub: kd.estimated ? `문서에 없음 · ${kd.basis}으로 계산한 날짜`
      : isPO ? [x.trade?.incoterms?.rule && `인도 조건 ${[x.trade.incoterms.rule, x.trade.incoterms.place].filter(Boolean).join(" ")}`, x.trade?.port_of_loading && `${x.trade.port_of_loading} 선적`].filter(Boolean).join(" · ")
      : [x.issue_date && `발행일 ${fmtDate(x.issue_date)}`, termsKo].filter(Boolean).join(" · ")
  };
  if (v.summary.from) v.summary.from.c = [ko("parties.issuer.country") || countryKo(x.parties?.issuer?.country), x.parties?.issuer?.city].filter(Boolean).join(" ");
  const toPath = isPO ? "parties.vendor" : "parties.bill_to";
  if (v.summary.to) v.summary.to.c = [ko(toPath + ".country") || countryKo(x.parties?.[toPath.split(".")[1]]?.country), x.parties?.[toPath.split(".")[1]]?.city].filter(Boolean).join(" ");
  v.summary.amtSub = isPO
    ? (x.payment_terms ? `결제 조건: ${termsKo}` : `품목 ${v.items.length}종`)
    : [`품목 ${v.items.length}종`, x.totals?.discount_total && Number(x.totals.discount_total) ? "할인" : null, x.totals?.freight ? "운송비" : null, x.totals?.tax_total ? "세금 포함" : null].filter(Boolean).join(" · ");

  /* 핵심 기한 칸: D-day (계산한 기한도 D-day 로, '추정' 꼬리표는 12-09 뺌. 계산 근거는 칸 아래 글로) */
  // key_date.kind → 칸 경로. 발주서는 최종 선적일, 없으면 납기일(delivery_date)
  const KD_PATH = { due_date: "due_date", latest_shipment_date: "trade.latest_shipment_date", delivery_date: "delivery_date" };
  const dueRow = v.groups.flatMap((g) => g.rows).find((r) => r.f === (KD_PATH[kd.kind] || kd.kind || (isPO ? "trade.latest_shipment_date" : "due_date")));
  if (dueRow) {
    if (kd.estimated && dueRow.v == null) {
      dueRow.v = fmtDate(kd.value); dueRow.est = true; dueRow.r = `문서에 없음 · ${kd.basis}으로 계산`; dueRow.issue = "warning";
    }
    if (dueRow.v != null && v.summary.key.dday != null) dueRow.dday = v.summary.key.dday;
  }

  /* ---- 쉬운 해설: 문단 → [글 | 용어] 조각 ---- */
  const text = res.explanation?.text || "";
  const spans = [...(res.explanation?.term_spans || [])].sort((a, b) => a.start - b.start);
  const segs = [];
  let at = 0;
  for (const s of spans) {
    if (s.start < at) continue;
    if (s.start > at) segs.push({ t: text.slice(at, s.start) });
    segs.push({ t: text.slice(s.start, s.end), term: s.term_id });
    at = s.end;
  }
  if (at < text.length) segs.push({ t: text.slice(at) });
  v.explain = [];                                             // 문단 배열, 문단 = 조각 배열
  let para = [], bold = false;                                // LLM 이 쓴 **굵게** 는 별표를 빼고 굵게 그린다
  const paired = (text.split("**").length - 1) % 2 === 0;      // 짝이 안 맞으면 별표만 뺀다
  const add = (str, term) => str.split("**").forEach((p, i) => {
    if (i > 0 && paired) bold = !bold;
    if (p) para.push({ t: p, ...(term && { term }), ...(bold && { b: true }) });
  });
  for (const s of segs) {
    if (s.term) { add(s.t, s.term); continue; }
    s.t.split(/\n\n+/).forEach((p, i) => { if (i > 0) { v.explain.push(para); para = []; } add(p.replace(/\n/g, " ")); });
  }
  if (para.length) v.explain.push(para);
  v.explainSource = res.meta?.explain_source || null;

  /* ---- 체크리스트: 백엔드의 dept 는 쓰지 않고 한 목록으로 (나온 순서 그대로) ----
     12-10 결정: 할 일만 보여 준다. 확인·대조·비교·유의 같은 '확인할 것'은 핵심 업무를 가려서 뺀다
     (12-10 전 결과·보관함 문서에도 남아 있어 여기서 거른다. key 는 원래 순번 그대로 — 체크 기록이 seq 로 이어짐) */
  v.checklist = (res.checklist || []).map((c, i) => ({
    key: "c" + i,
    seq: i,
    mail: c.kind === "remit",                            // 12-11: 송금 할 일에만 '송금 요청 메일' 버튼 (백엔드 generation.mark_remit)
    ai: LLM_SRC.has(c.source) || LLM_SRC.has(c.origin),   // 기본은 대응 규칙 문장. LLM이 뽑은 항목에만 ✦ (12.03 통합화면 9번)
    rule: c.rule_id || null,
    act: isAction(c),
    basis: basisOf(c),                                   // 출처 꼬리표 (12-08): 문서 요청 / 거래 조건 / 문서 점검 / 청구 금액
    t: (c.text || "").replaceAll("**", ""), imp: !!c.important, check: !!c.needs_check,
    due: c.due ? fmtDate(c.due) : c.due_text || null, dday: c.due ? dayDiff(c.due, today) ?? (c.due === kd.value ? kd.d_day : null) : null,
    src: [...new Map((c.source_fields || []).map((p) => label(p)).filter((p) => p[0]).map((p) => [p[0], p])).values()]
  })).filter((x) => x.act);

  /* 칸 글에서 용어 위치 찾기 (해설의 term_spans 와 같은 방식) */
  for (const r of [...v.groups.flatMap((g) => g.rows), ...v.totals]) {
    if (!r.terms) continue;
    r.segs = segment(r.v, r.terms, terms);
    r.lsegs = r.f === "totals.tax_total" || r.f.startsWith("totals.taxes") ? segment(r.l, r.terms, terms) : null;
    if (r.lsegs && r.lsegs.some((x) => x.term)) r.segs = null;
  }
  v.terms = terms;
  v.unmatched = res.unmatched || [];
  v.meta = res.meta || {};
  v.extraction = res.extraction || {};   // 원문 위 칸 위치 찾기에 씀 (pdfBoxes.js)
  v.jobId = res.meta?.job_id;
  v.procSec = ((res.meta?.processing_ms || 0) / 1000).toFixed(1);
  v.unshown = unshown;
  return v;
}

/** 글을 [글 | 용어] 조각으로. 용어의 한국어 표기 → 괄호 뺀 표기 → 원문 표현 순으로 찾고, 하나도 못 찾았는데
 *  용어가 하나뿐이면 칸 전체를 그 용어로 본다 */
export function segment(text, ids, terms) {
  if (text == null) return null;
  const cands = [];
  for (const id of ids || []) {
    const t = terms[id]; if (!t) continue;
    const k = t.ko || "";
    for (const c of new Set([k, k.replace(/\s*\([^)]*\)/g, "").trim(), t.matched || ""])) if (c.length >= 2) cands.push([c, id]);
  }
  cands.sort((a, b) => b[0].length - a[0].length);
  const taken = [], done = new Set();
  for (const [c, id] of cands) {
    if (done.has(id)) continue;
    let i = text.indexOf(c);
    while (i >= 0) {
      if (!taken.some(([a, b]) => a < i + c.length && i < b)) { taken.push([i, i + c.length, id]); done.add(id); break; }
      i = text.indexOf(c, i + 1);
    }
  }
  if (!taken.length) return ids && ids.length === 1 ? [{ t: text, term: ids[0] }] : [{ t: text }];
  taken.sort((a, b) => a[0] - b[0]);
  const out = []; let at = 0;
  for (const [a, b, id] of taken) { if (a > at) out.push({ t: text.slice(at, a) }); out.push({ t: text.slice(a, b), term: id }); at = b; }
  if (at < text.length) out.push({ t: text.slice(at) });
  return out;
}

/** 백엔드 generation.item_type 과 같은 규칙. 확인·대조·비교·검토·유의로 끝나거나
 *  '다르면 …', '없으면 …'처럼 확인 결과에 따라 하는 일 → check, 나머지 → action */
const CHECK_END = /(확인|재확인|대조|비교|검토|점검|유의)(하기)?\s*(\(.*\))?\s*$/;
const IF_THEN = /^\S*(으면|이면|면|에는)\s/;
export function itemType(text) {
  const t = String(text || "").trim();
  return CHECK_END.test(t) || IF_THEN.test(t) ? "check" : "action";
}
/** 할 일(action) = 송장 송금 + 문서가 요청한 일. 12-08 전 결과는 type 이 없어 같은 기준으로 (규칙이면 확인, AI 항목은 글로).
 *  12-10 전 결과의 '이미 결제된 송장이라 송금하지 않기 …' 줄은 check 로 저장됐지만 할 일로 본다 */
export function isAction(c) {
  if (!c.rule_id && /송금하지 않기/.test(c.text || "")) return true;
  return (c.type || (c.rule_id ? "check" : itemType(c.text))) === "action";
}

/** 할 일이 어디서 나왔는지. LLM 이 비고·요청 문장에서 뽑음 → 문서 요청, 결제·인도·운송 규칙(PAY·INC·TRN) → 거래 조건
 *  (문서에 적힌 조건에서 따라오는 일반적인 일), 검산·빠진 칸·기한 규칙(CHK·MIS·DDY) → 문서 점검, 규칙 없음 → 송장 청구 금액 */
export function basisOf(c) {
  if (LLM_SRC.has(c.source) || LLM_SRC.has(c.origin)) return { k: "req", l: "문서 요청", tip: "문서의 비고·요청 문장에 적힌 일이에요" };
  const p = String(c.rule_id || "").split("-")[0];
  if (["PAY", "INC", "TRN"].includes(p)) return { k: "terms", l: "거래 조건", tip: "문서에 적힌 결제·인도 조건에서 일반적으로 따라오는 일이에요 (문서가 직접 요청한 일은 아니에요)" };
  if (["CHK", "MIS", "DDY"].includes(p)) return { k: "doc", l: "문서 점검", tip: "금액 검산·빠진 칸·지난 기한 때문에 생긴 일이에요" };
  return c.rule_id ? { k: "terms", l: "규칙", tip: "대응 규칙에서 나온 일이에요" } : { k: "bill", l: "청구 금액", tip: "송장의 총액과 결제 기한으로 만든 일이에요" };
}

/* 복사·내보내기용 글자 */
export function todoText(v, ck) {
  const line = (x) => `${ck[x.key] ? "☑" : "☐"} ${x.t}${x.due ? ` (기한 ${x.due})` : ""}`;
  return [`[${v.docBadge}] ${v.file} · 할 일`, "", ...v.checklist.map(line)].join("\n");
}

/* 검산 경고 → 원인 이름 (12-09). 규칙 번호는 backend validation.TITLES 와 같음 */
const CAUSE = {
  "R-09": "금액 오류", "R-10": "금액 오류", "R-11": "금액 오류", "V-03": "금액 오류", "V-05": "금액 오류",
  "R-12": "날짜 오류", "R-13": "기한 불일치", "V-01": "기한 미표기", "V-06": "날짜 못 읽음",
  "R-14": "통화 오류", "R-24": "당사자 바뀜", "V-07": "이상한 문구", "V-04": "덜 읽힘"
};
export function causeOf(i) {
  const rule = i.rule || String(i.id || "").split(":")[0];
  return CAUSE[rule] || (i.severity === "error" ? "값 오류" : "기타 주의");
}
/** 경고 목록 → [{ l: 원인 이름, sev: error|warning, n: 건수 }] (오류 먼저) */
export function causeList(issues) {
  const m = new Map();
  for (const i of issues || []) {
    const c = m.get(i.cause) || { l: i.cause, sev: "warning", n: 0 };
    c.n += 1; if (i.sev === "error") c.sev = "error";
    m.set(i.cause, c);
  }
  return [...m.values()].sort((a, b) => (a.sev === "error" ? 0 : 1) - (b.sev === "error" ? 0 : 1));
}
/** 꼬리표 색: 오류 danger(빨강) · 주의 warn(주황) · '기한 미표기'는 D-day 꼬리표처럼 mute(회색) (12-09) */
export const causeTone = (c) => (c.l === "기한 미표기" ? "mute" : c.sev === "error" ? "danger" : "warn");
/** "금액 오류 2 · 기한 미표기" (max 개 넘으면 "외 N") */
export function causeText(causes, max = 3) {
  const xs = (causes || []).slice(0, max).map((c) => c.l + (c.n > 1 ? ` ${c.n}` : ""));
  const rest = (causes || []).length - max;
  return xs.join(" · ") + (rest > 0 ? ` 외 ${rest}` : "");
}
