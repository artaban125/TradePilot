(function () {
  "use strict";

  /* ---------- 아이콘 ---------- */
  const I = {
    upload: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 15V4"/><path d="m7 9 5-5 5 5"/><path d="M4 15v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3"/></svg>',
    check: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m3.5 8.5 3 3 6-7"/></svg>',
    checkCircle: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="8" cy="8" r="6.2"/><path d="m5.4 8.2 1.8 1.8 3.4-3.8"/></svg>',
    alert: '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M8.6 3.4 2.3 14.6A1.6 1.6 0 0 0 3.7 17h12.6a1.6 1.6 0 0 0 1.4-2.4L11.4 3.4a1.6 1.6 0 0 0-2.8 0Z"/><path d="M10 8v3.5"/><circle cx="10" cy="14" r=".6" fill="currentColor"/></svg>',
    warn: '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><circle cx="10" cy="10" r="7.2"/><path d="M10 6.2v4.6"/><circle cx="10" cy="13.6" r=".6" fill="currentColor"/></svg>',
    dash: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><path d="M5 8h6"/></svg>',
    arrow: '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10h12"/><path d="m12 6 4 4-4 4"/></svg>',
    back: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M10 3.5 5.5 8l4.5 4.5"/></svg>',
    plus: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><path d="M8 3.5v9M3.5 8h9"/></svg>',
    minus: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><path d="M3.5 8h9"/></svg>',
    fit: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M2.5 6V2.5H6M10 2.5h3.5V6M13.5 10v3.5H10M6 13.5H2.5V10"/></svg>',
    spark: '<svg viewBox="0 0 16 16" fill="currentColor"><path d="M8 1.5c.3 2.9 1.6 4.2 4.5 4.5-2.9.3-4.2 1.6-4.5 4.5-.3-2.9-1.6-4.2-4.5-4.5C6.4 5.7 7.7 4.4 8 1.5Z"/><path d="M12.6 9.6c.15 1.3.75 1.9 2.05 2.05-1.3.15-1.9.75-2.05 2.05-.15-1.3-.75-1.9-2.05-2.05 1.3-.15 1.9-.75 2.05-2.05Z" opacity=".7"/></svg>',
    lock: '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6"><rect x="4" y="9" width="12" height="8" rx="2"/><path d="M7 9V6.5a3 3 0 0 1 6 0V9"/></svg>',
    clock: '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><circle cx="10" cy="10" r="7"/><path d="M10 6v4l2.5 1.6"/></svg>',
    trash: '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 6h12M8 6V4.5h4V6M6 6l.7 10h6.6L14 6"/></svg>',
    doc: '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"><path d="M5 2.5h6.5L15 6v11.5H5z"/><path d="M11.5 2.5V6H15"/></svg>',
    blur: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M6 3h8l4 4v14H6z"/><path d="M9 11h6M9 14.5h3"/><path d="m3 3 18 18"/></svg>',
    question: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M6 3h8l4 4v14H6z"/><path d="M10 10.5a2 2 0 1 1 2.6 1.9c-.4.2-.6.5-.6.9v.4"/><circle cx="12" cy="16.5" r=".6" fill="currentColor"/></svg>',
    timer: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><circle cx="12" cy="13" r="7.5"/><path d="M12 9v4.2l2.6 1.6M9.5 2.8h5"/></svg>',
    expand: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M9.5 2.5h4v4M6.5 13.5h-4v-4M13.5 2.5 9 7M2.5 13.5 7 9"/></svg>',
    shrink: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M13 7H9V3M3 9h4v4M9 7l4.5-4.5M7 9l-4.5 4.5"/></svg>',
    copy: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"><rect x="5.5" y="5.5" width="8" height="8" rx="1.6"/><path d="M10.5 5.5V4a1.5 1.5 0 0 0-1.5-1.5H4A1.5 1.5 0 0 0 2.5 4v5A1.5 1.5 0 0 0 4 10.5h1.5"/></svg>',
    print: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"><path d="M4.5 6V2.5h7V6"/><rect x="2" y="6" width="12" height="5.5" rx="1.4"/><path d="M4.5 9.5h7v4h-7z"/></svg>',
    help: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"><circle cx="8" cy="8" r="6.2"/><path d="M6.3 6.3a1.8 1.8 0 1 1 2.4 1.7c-.45.17-.7.5-.7.95v.3"/><circle cx="8" cy="11.4" r=".5" fill="currentColor"/></svg>',
    offline: '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><path d="M2.5 7.5a11 11 0 0 1 15 0M5 10.4a7 7 0 0 1 10 0M7.6 13.2a3 3 0 0 1 4.8 0"/><circle cx="10" cy="16" r=".7" fill="currentColor"/><path d="m3 3 14 14"/></svg>',
    link: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"><path d="M6.5 9.5 9.5 6.5"/><path d="M7 4.6 8.3 3.3a2.6 2.6 0 0 1 3.7 3.7L10.7 8.3M5.3 7.7 4 9a2.6 2.6 0 0 0 3.7 3.7L9 11.4"/></svg>'
  };

  /* ---------- 상태 ---------- */
  const S = { vlarge: false, pin: null, scn: "inv", scr: "upload", file: null, fileErr: null, checks: {}, filter: "all", rtab: "explain", zoom: 0.92, errKind: "read", timers: [], health: "ok", fx: "B" };
  /* 글자만 남기기: 용어 표시 {{k|글}}와 태그를 지운다 (복사·내보내기용) */
  const plainText = (v) => String(v == null ? "" : v).replace(/\{\{\w+\|([^}]+)\}\}/g, "$1").replace(/<br\s*\/?>/g, " ").replace(/<[^>]+>/g, "").replace(/&amp;/g, "&").replace(/\s+/g, " ").trim();
  const $ = (q, el) => (el || document).querySelector(q);
  const $$ = (q, el) => Array.from((el || document).querySelectorAll(q));
  const screen = $("#screen");

  const T = (s) => String(s).replace(/\{\{(\w+)\|([^}]+)\}\}/g, (m, k, txt) => {
    const t = TERMS[k] || {};
    return `<span class="term${t.unreg ? " unreg" : ""}" tabindex="0" data-term="${k}">${txt}</span>`;
  });
  /* 품명: LLM 번역(✦) 또는 번역 확인 필요(원문 유지 + 이유) — UX 정의서 4.5 */
  const itemName = (it) => it.src === "needs_review"
    ? `<span class="raw-main">${it.raw}</span><span class="tag tag-warn">번역 확인 필요</span><span class="review">${it.why}</span>`
    : `${it.ko}<span class="ai ai-item" title="AI 번역">${I.spark}</span><span class="raw">${it.raw}</span>`;
  const amt = (n, cur, bad) => {
    const [i, d] = n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }).split(".");
    return `<div class="amt num${bad ? " bad" : ""}">${i}<span class="dec">.${d}</span><span class="cur">${cur}</span></div>`;
  };
  const money = (n) => n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const clearTimers = () => { S.timers.forEach(clearTimeout); S.timers = []; };
  const sc = () => SCENARIOS[S.scn];

  /* ---------- 원문 종이 ---------- */
  function paperHTML(s) {
    const p = s.paper;
    const lines = (a) => a.map((x, i) => i === 0 ? `<b style="all:unset;font-weight:700">${x}</b>` : x).join("<br>");
    const items = s.items.map((it) => `<tr><td>${it.code}</td><td>${it.raw}</td><td class="r">${it.qty}</td><td class="r">${money(it.price)}</td>${s.kind === "invoice" ? `<td class="r">${it.disc || "–"}</td>` : ""}<td class="r">${money(it.total)}</td></tr>`).join("");
    if (s.kind === "po") {
      return `<div class="paper">
        <div class="p-head"><div><div class="p-logo"><i></i>GLOBAL BIKE RETAILERS</div><div class="p-addr" data-f="buyer">${lines(p.buyer)}</div></div><div class="p-title" data-f="title">PURCHASE<br>ORDER</div></div>
        <div class="p-meta"><dl class="p-kv"><dt>PO Number</dt><dd><span data-f="no">${p.no}</span></dd><dt>PO Date</dt><dd><span data-f="date">${p.date}</span></dd><dt>Currency</dt><dd><span data-f="cur">${p.cur}</span></dd></dl>
          <dl class="p-kv"><dt>Latest Shipment</dt><dd><span data-f="shipdate">${p.shipdate}</span></dd><dt>Incoterms</dt><dd><span data-f="inco">${p.inco}</span></dd><dt>Carrier</dt><dd><span data-f="carrier">${p.carrier}</span></dd></dl></div>
        <div class="p-parties"><div data-f="vendor"><b>Vendor</b>${lines(p.vendor)}</div><div data-f="deliver"><b>Deliver To</b>${lines(p.deliver)}</div></div>
        <table class="p-items" data-f="items"><thead><tr><th>Item</th><th>Description</th><th class="r">Qty</th><th class="r">Unit Price</th><th class="r">Amount</th></tr></thead><tbody>${items}</tbody></table>
        <div class="p-bottom"><div><span class="p-sec">Payment Terms</span><span data-f="payterms">${p.payterms}</span><div style="margin-top:8px"><span class="p-sec">Port of Loading / Discharge</span>${p.pol} → ${p.pod}</div></div>
          <div class="p-totals"><div data-f="subtotal"><span>Subtotal</span><span>${p.subtotal}</span></div><div class="grand" data-f="total"><span>Total (EUR)</span><span>${p.total}</span></div></div></div>
        <div class="p-notes" data-f="notes"><span class="p-sec">Special Instructions</span>${p.notes}</div>
        <div class="p-sign"><span>Authorized by: M. Weber, Purchasing</span><span>Page 1 of 1</span></div></div>`;
    }
    return `<div class="paper">
      <div class="p-head"><div><div class="p-logo"><i></i>ATLAS CYCLES</div><div class="p-addr" data-f="seller">${lines(p.seller)}</div></div><div class="p-title" data-f="title">${p.title}</div></div>
      <div class="p-meta"><dl class="p-kv"><dt>Invoice No.</dt><dd><span data-f="no">${p.no}</span></dd><dt>Invoice Date</dt><dd><span data-f="date">${p.date}</span></dd>${p.due ? `<dt>Due Date</dt><dd><span data-f="due">${p.due}</span></dd>` : ""}</dl>
        <dl class="p-kv"><dt>Terms</dt><dd><span data-f="terms">${p.terms}</span></dd><dt>Currency</dt><dd><span data-f="cur">${p.cur}</span></dd><dt>Customer ID</dt><dd>HB-2291</dd></dl></div>
      <div class="p-parties"><div data-f="billto"><b>Bill To</b>${lines(p.billto)}</div><div data-f="shipto"><b>Ship To</b>${lines(p.shipto)}</div></div>
      <table class="p-items" data-f="items"><thead><tr><th>Item</th><th>Description</th><th class="r">Qty</th><th class="r">Unit Price</th><th class="r">Disc.</th><th class="r">Amount</th></tr></thead><tbody>${items}</tbody></table>
      <div class="p-bottom"><div data-f="bank"><span class="p-sec">Payment Details</span>Method: <span data-f="method">${p.method}</span><br>Bank: ${p.bank}<br>IBAN: <span data-f="iban">${p.iban}</span><br>SWIFT/BIC: <span data-f="swift">${p.swift}</span></div>
        <div class="p-totals"><div data-f="subtotal"><span>Subtotal</span><span>${p.subtotal}</span></div><div data-f="discount"><span>Discount</span><span>${p.discount}</span></div><div data-f="freight"><span>Freight</span><span>${p.freight}</span></div><div data-f="tax"><span>VAT</span><span>${p.tax}</span></div><div class="grand" data-f="total"><span>Total (GBP)</span><span>${p.total}</span></div></div></div>
      <div class="p-notes" data-f="notes"><span class="p-sec">Notes</span>${p.notes}</div>
      <div class="p-sign"><span>Thank you for your business.</span><span>Page 1 of 1</span></div></div>`;
  }

  /* ---------- S1 시작·업로드 ---------- */
  function renderUpload() {
    let zone;
    if (S.file && !S.fileErr) {
      const ext = S.file.name.split(".").pop().toUpperCase();
      zone = `<div class="dz-inner">
        <div class="file-chip"><span class="file-ic${ext === "PDF" ? "" : " img"}">${ext}</span>
          <div class="file-meta"><div class="file-name">${escapeHTML(S.file.name)}</div>
          <div class="file-sub"><span>${(S.file.size / 1048576).toFixed(1)} MB</span><span class="pill pill-ok">${I.check}지원 형식</span></div></div></div>
        <div class="dz-actions"><button class="btn btn-primary" id="go"${S.health === "ok" ? "" : " disabled"}>${S.health === "ok" ? "분석 시작" : S.health === "loading" ? "준비되면 시작할 수 있어요" : "지금은 분석할 수 없어요"}</button><button class="btn btn-ghost" id="pick2">다른 파일</button></div>
        <span class="muted" style="font-size:12px">시연: 올린 파일 대신 선택한 시나리오의 예시 결과를 보여 줘요</span></div>`;
    } else if (S.fileErr) {
      zone = `<div class="dz-inner"><div class="dz-icon" style="background:var(--danger-soft);color:var(--danger)">${I.alert}</div>
        <div class="dz-err">${S.fileErr.title}</div><div class="dz-sub">${S.fileErr.msg}</div>
        <div class="dz-actions"><button class="btn btn-primary" id="pick2">다른 파일 선택</button></div></div>`;
    } else {
      zone = `<div class="dz-inner"><div class="dz-icon">${I.upload}</div>
        <div class="dz-title">파일을 여기에 끌어다 놓으세요</div>
        <div class="dz-sub">또는 <button class="btn btn-primary btn-sm" id="pick" style="margin:0 4px">파일 선택</button></div>
        <div class="dz-rules"><span class="pill pill-mute">JPG · PNG · PDF</span><span class="pill pill-mute">1페이지</span><span class="pill pill-mute">최대 20MB</span><span class="pill pill-mute">영문 송장 · 발주서</span></div></div>`;
    }
    /* 서버 상태: 설계서 GET /health (모델 적재 여부). 준비 중이면 올리기는 받되 시작 버튼만 잠근다 */
    const H = {
      ok: ["h-ok", "분석 준비됨", ""],
      loading: ["h-wait", "분석 모델을 불러오는 중", "보통 1~2분 걸려요. 파일은 먼저 골라 두셔도 돼요."],
      down: ["h-down", "분석 서버에 연결할 수 없어요", "지금은 새 문서를 분석할 수 없어요. 잠시 후 다시 시도해 주세요."]
    }[S.health];
    const healthHTML = `<div class="drop-head"><span class="drop-t">새 문서 분석</span><span class="health ${H[0]}" role="status"><i></i>${H[1]}</span></div>${H[2] ? `<div class="health-note ${H[0]}">${S.health === "down" ? I.offline : `<span class="spin" aria-hidden="true"></span>`}<span>${H[2]}</span></div>` : ""}`;
    screen.innerHTML = `<div class="s1">
      <div class="s1-hero"><span class="eyebrow">영문 송장 · 발주서 정리</span>
        <h2>해외 거래 서류, 올리면<br>한글로 정리해 드려요</h2>
        <p>거래정보 표, 쉬운 해설, 부서별 할 일까지 30초 안에 만들어요. 금액은 자동으로 검산해서 틀린 곳을 먼저 알려 드려요.</p></div>
      <div class="drop">${healthHTML}<div class="drop-zone${S.fileErr ? " err" : ""}${S.health === "down" ? " off" : ""}" id="dz" role="button" tabindex="0" aria-label="파일 올리기"${S.health === "down" ? ' aria-disabled="true"' : ""}>${zone}</div></div>
</div>`;

    const dz = $("#dz");
    const pick = () => $("#file").click();
    const off = S.health === "down";
    dz.addEventListener("click", (e) => { if (off || e.target.closest("#go")) return; if (!S.file || S.fileErr || e.target.closest("#pick2")) pick(); });
    dz.addEventListener("keydown", (e) => { if (!off && (e.key === "Enter" || e.key === " ") && e.target === dz) { e.preventDefault(); pick(); } });
    ["dragenter", "dragover"].forEach((ev) => dz.addEventListener(ev, (e) => { e.preventDefault(); dz.classList.add("over"); }));
    ["dragleave", "drop"].forEach((ev) => dz.addEventListener(ev, (e) => { e.preventDefault(); dz.classList.remove("over"); }));
    dz.addEventListener("drop", (e) => { if (off) { toast("지금은 분석 서버에 연결할 수 없어요"); return; } const fs = e.dataTransfer && e.dataTransfer.files; if (fs && fs.length) acceptFile(fs[0], fs.length); });
    const go = $("#go");
    if (go) go.addEventListener("click", (e) => { e.stopPropagation(); if (go.disabled) return; go.disabled = true; go.textContent = "올리는 중…"; S.timers.push(setTimeout(() => goTo("proc"), 350)); });
  }

  function acceptFile(f, count) {
    if (S.scr !== "upload") return; // 처리 중·결과 화면에서는 새 파일을 받지 않는다 (중복 전송 방지)
    const ext = (f.name.split(".").pop() || "").toLowerCase();
    S.file = f; S.fileErr = null;
    if (f.size === 0) {
      S.fileErr = { title: "빈 파일이에요", msg: "파일 크기가 0바이트예요. 저장이 끝난 파일인지 확인하고 다시 올려 주세요." };
    } else if (!["pdf", "jpg", "jpeg", "png"].includes(ext)) {
      S.fileErr = { title: `${ext.toUpperCase() || "이"} 파일은 지원하지 않아요`, msg: "PDF나 JPG·PNG 이미지로 저장해서 다시 올려 주세요." };
    } else if (f.size > 20 * 1048576) {
      S.fileErr = { title: "파일이 20MB보다 커요", msg: `지금 파일은 ${(f.size / 1048576).toFixed(1)}MB예요. 해상도를 낮춰 스캔하거나 PDF를 압축해서 올려 주세요.` };
    } else if (count > 1) {
      toast("한 번에 한 문서만 올릴 수 있어요. 첫 파일만 선택했어요.");
    }
    renderUpload();
  }

  /* ---------- S2 처리 중 ---------- */
  const STEPS = [
    { t: "문서 읽기", d: "글자와 표를 인식해 항목을 찾고 있어요", dur: 1500,
      dn: (s) => `항목 ${s.groups.reduce((a, g) => a + g.rows.length, 0)}개와 품목 ${s.items.length}줄을 찾았어요` },
    { t: "금액 검산", d: "품목 합계·세금·총액을 계산해 맞춰 보고 있어요", dur: 900,
      dn: (s) => s.issues.length ? `확인이 필요한 곳을 ${s.issues.length}건 찾았어요` : "모든 금액이 맞아요" },
    { t: "용어 확인 · 번역", d: "무역 용어집에서 용어를 찾아 한국어로 옮기고 있어요", dur: 1100,
      dn: (s) => `무역 용어 ${s.termIds.length}개를 찾아 정해진 번역으로 옮겼어요` },
    { t: "해설 · 할 일 작성", d: "쉬운 해설과 부서별 체크리스트를 쓰고 있어요", dur: 1300,
      dn: (s) => `해설과 할 일 ${Object.values(s.checklist).reduce((a, l) => a + l.length, 0)}개를 만들었어요` }
  ];
  /* 처리 중 효과: 단계마다 그 단계가 읽는 원문 칸을 차례로 표시한다 (좌표가 없어 시연용, 원문 강조와 같음)
     12.03 확정: B 형광펜 (후보였던 C 칸 테두리 · D 흐림→선명은 쓰지 않음) */
  const FX_FIELDS = [
    ["title", "no", "date", "due", "seller", "buyer", "billto", "shipto", "vendor", "deliver", "items"],
    ["subtotal", "discount", "freight", "tax", "total"],
    ["terms", "payterms", "cur", "method", "iban", "swift", "inco", "carrier", "shipdate", "notes"],
    []
  ];
  function markStep(i, s) {
    const stage = $("#stage"); if (!stage) return;
    stage.dataset.step = i + 1;
    const bad = s.issues.map((x) => x.f);
    const els = FX_FIELDS[i].map((f) => $(`#stage [data-f="${f}"]`)).filter(Boolean);
    const gap = Math.min(160, (STEPS[i].dur - 300) / Math.max(1, els.length));
    els.forEach((el, k) => S.timers.push(setTimeout(() => el.classList.add("mk", ...(bad.includes(el.dataset.f) ? ["mk-bad"] : [])), k * gap)));
    if (i === STEPS.length - 1) stage.classList.add("lit");
  }
  function renderProc() {
    clearTimers();
    const s = sc();
    screen.innerHTML = `<div class="s2">
      <div class="scan-stage fx-${S.fx}" id="stage">${paperHTML(s)}</div>
      <div class="card proc"><div><h2>문서를 분석하고 있어요</h2><p class="lead">${escapeHTML(S.file && !S.fileErr ? S.file.name : s.file)}</p></div>
        <ol class="steps" id="steps">${STEPS.map((st, i) => `<li class="step wait" data-i="${i}"><span class="dot">${i + 1}</span><div><div class="st-title">${st.t}</div><div class="st-sub">${st.d}</div></div><span class="st-time"></span></li>`).join("")}</ol>
        <div class="bar"><i id="bar" style="width:4%"></i></div>
        <div class="proc-foot"><span id="elapsed">0.0초 경과 · 보통 30초 안에 끝나요</span><button class="btn btn-text" id="cancel">취소</button></div></div></div>`;
    document.title = "① 문서 읽기 · TradePilot";
    $("#cancel").addEventListener("click", () => { clearTimers(); goTo("upload"); toast("분석을 취소했어요. 올린 파일은 그대로 있어요."); });
    const total = STEPS.reduce((a, b) => a + b.dur, 0);
    const realTotal = parseFloat(s.procSec) * 1000;
    const t0 = performance.now();
    const tick = () => {
      const el = performance.now() - t0;
      const shown = Math.min(el / total * realTotal, realTotal) / 1000;
      const e = $("#elapsed"); if (!e) return;
      e.textContent = `${shown.toFixed(1)}초 경과 · 보통 30초 안에 끝나요`;
      $("#bar").style.width = Math.min(100, 4 + el / total * 96) + "%";
      if (el < total) S.timers.push(setTimeout(tick, 100));
    };
    tick();
    let acc = 0;
    const chipPos = [[8, 10], [52, 30], [14, 62], [50, 80]];
    STEPS.forEach((st, i) => {
      S.timers.push(setTimeout(() => {
        $$(".step").forEach((li, j) => {
          li.className = "step " + (j < i ? "done" : j === i ? "now" : "wait");
          const dot = $(".dot", li);
          dot.innerHTML = j < i ? I.check : j === i ? `<span class="spin" aria-hidden="true"></span>` : String(j + 1);
        });
        document.title = `${"①②③④"[i]} ${st.t} 중 · TradePilot`;
        markStep(i, s);
        const stage = $("#stage");
        if (stage && s.procChips[i]) {
          const bad = s.procChips[i].startsWith("!");
          const c = document.createElement("span");
          c.className = "chip-pop" + (bad ? " bad" : "");
          c.style.left = chipPos[i][0] + "%"; c.style.top = chipPos[i][1] + "%";
          c.innerHTML = `<span class="ck">${bad ? "!" : I.check}</span>${bad ? s.procChips[i].slice(1) : s.procChips[i]}`;
          stage.appendChild(c);
        }
      }, acc));
      acc += st.dur;
      S.timers.push(setTimeout(() => {
        const li = $$(".step")[i]; if (!li) return;
        li.className = "step done"; $(".dot", li).innerHTML = I.check;
        $(".st-sub", li).textContent = typeof st.dn === "function" ? st.dn(s) : st.dn;
        $(".st-time", li).textContent = (st.dur / total * parseFloat(s.procSec)).toFixed(1) + "초";
      }, acc));
    });
    S.timers.push(setTimeout(() => { S.rtab = "explain"; S.fresh = true; goTo("result"); }, acc + 450));
  }

  /* ---------- S3 결과 ---------- */
  function renderResult() {
    clearTimers();
    const s = sc();
    S.pin = null;
    if (S.vlarge) S.rtab = "info";
    /* 다른 탭을 보던 중 끝났으면 탭 제목으로 알린다. 돌아오면 원래 제목 */
    document.title = S.fresh && document.hidden ? `✓ 정리 완료 · ${s.file}` : `${s.file} · TradePilot`;
    S.fresh = false;
    const ck = S.checks[s.id] || (S.checks[s.id] = {});
    const issueMap = {}; s.issues.forEach((x) => { issueMap[x.f] = x.sev; });

    const issuesHTML = s.issues.length ? `<section class="issues" aria-label="확인 필요">
      <div class="issues-head">${I.alert}확인이 필요한 곳이 ${s.issues.length}건 있어요<span class="cnt">오류 ${s.issues.filter((x) => x.sev === "error").length} · 주의 ${s.issues.filter((x) => x.sev === "warning").length}</span></div>
      ${s.issues.map((x) => `<div class="issue ${x.sev}"><span class="ic">${x.sev === "error" ? I.alert : I.warn}</span>
        <div><b>${x.title}</b><p>${x.msg}</p>${x.cmp ? `<div class="compare">${x.cmp.map((c) => `<div class="${c[2] ? "bad" : ""}"><small>${c[0]}</small><strong class="num">${c[1]} <span style="font-size:11.5px;color:var(--ink-3);font-weight:500">${c[3] != null ? c[3] : s.currency}</span></strong></div>`).join("")}</div>` : ""}</div>
        <button class="btn btn-ghost btn-sm" data-jump="${x.f}">표에서 보기</button></div>`).join("")}</section>` : "";

    const k = s.summary.key;
    const ddayPill = k.estimated || k.conflict ? `<span class="pill pill-warn">${I.warn}${k.conflict ? "조건과 다름" : "추정"} · 확인 필요</span>` : k.dday <= 7 ? `<span class="pill pill-warn">D-${k.dday}</span>` : `<span class="pill pill-mute">D-${k.dday}</span>`;
    /* 핵심 두 가지(금액·기한)만 오른쪽 열 맨 위 한 줄로. 당사자는 해설·거래정보에, 검산 결과는 확인 필요 배너에 있음 */
    const keyline = `<div class="keyline">
      <div class="kl"><span class="k">${s.kind === "po" ? "발주 총액" : "내야 할 금액"}</span><span class="v num${s.summary.totalBad ? " bad" : ""}">${money(s.summary.total)}<small>${s.currency}</small></span>${copyBtn(money(s.summary.total), s.kind === "po" ? "발주 총액" : "금액")}${s.summary.totalBad ? `<span class="pill pill-danger">계산과 다름 · 계산 ${s.summary.totalBad.computed}</span>` : ""}</div>
      <div class="kl"><span class="k">${k.label}</span><span class="v num">${k.value}</span>${ddayPill}</div>
      <span class="kl-ok">${s.issues.length ? "" : `${I.checkCircle}검산 통과`}</span></div>`;

    const groups = s.groups.map((g) => `<div class="group${g.rows.length === 1 && g.rows[0].l === g.title ? " solo" : ""}"><div class="group-title">${g.title}</div>
      ${g.route && s.route ? routeHTML(s.route) : ""}
      <div class="pgrid${g.cols === 3 ? " c3" : ""}">${g.rows.map((r) => propHTML(r, issueMap[r.f] || r.issue, g.cols === 3)).join("")}</div></div>`).join("");

    /* 거래정보 한눈 요약: 읽은 칸 / 확인 필요 / 문서에 없음 / 번역 상태 */
    const allRows = s.groups.flatMap((g) => g.rows).concat(s.totals);
    const issueRows = allRows.filter((r) => issueMap[r.f] || r.issue);
    const missRows = allRows.filter((r) => r.v == null);
    const readN = allRows.length - missRows.length;
    const aiN = s.items.filter((it) => it.src !== "needs_review").length + s.groups.flatMap((g) => g.rows).filter((r) => r.ai).length;
    const reviewN = s.items.filter((it) => it.src === "needs_review").length;
    const infoStat = `<div class="info-stat">
      <span class="st ok">${I.checkCircle}문서에서 읽은 칸 <b>${readN}</b></span>
      ${issueRows.length ? `<button class="st warn" data-jump="${issueRows[0].f}">${I.warn}확인 필요 <b>${issueRows.length}</b></button>` : ""}
      ${missRows.length ? `<button class="st mute" data-jump="${missRows[0].f}">${I.dash}문서에 없음 <b>${missRows.length}</b></button>` : ""}
      <span class="st ai">${I.spark}AI 번역 <b>${aiN}</b></span>
      ${reviewN ? `<button class="st warn" data-jump="items">번역 확인 필요 <b>${reviewN}</b></button>` : ""}
      <span class="st-note">표시 없는 칸은 문서에서 그대로 읽은 값이에요</span></div>`;

    const itemRows = s.items.map((it) => `<tr data-link="items"><td class="code">${it.code}</td><td>${itemName(it)}</td><td class="r">${it.qty} ${it.unit}</td><td class="r">${money(it.price)}</td>${s.kind === "invoice" ? `<td class="r">${it.disc || '<span class="muted">–</span>'}</td>` : ""}<td class="r"><b>${money(it.total)}</b></td></tr>`).join("");
    const totals = s.totals.map((t) => {
      const iss = issueMap[t.f] || t.issue;
      const st = iss === "error" ? I.alert : t.v == null ? I.dash : I.checkCircle;
      return `<div class="trow${t.total ? " total" : ""}${iss ? " issue-" + iss : ""}" data-link="${t.f}" id="row-${t.f}"><span class="tl">${T(t.l)}</span><span class="tv">${t.v == null ? `<span class="muted" style="font-weight:400">문서에 없음</span><small>${t.note || ""}</small>` : `${t.v}${t.sub ? `<small>${t.sub}</small>` : ""}`}</span><span class="ps${t.v == null ? " none" : ""}" title="${iss === "error" ? "계산과 다름" : t.v == null ? "문서에 없음" : "계산 일치"}">${st}</span></div>`;
    }).join("");

    const allTodos = DEPTS.flatMap((d) => (s.checklist[d.id] || []).map((x, i) => ({ ...x, key: d.id + i })));
    const doneN = allTodos.filter((x) => ck[x.key]).length;

    /* 문서 요약 패널: 넓은 화면에서 결과 열 오른쪽에 고정. 탭과 상관없이 핵심을 늘 보여 줌 */
    const rowOf = (f) => s.groups.flatMap((g) => g.rows).find((r) => r.f === f);
    const sideKeys = s.kind === "po" ? ["inco", "carrier", "payterms"] : ["bank", "iban", "swift", "terms"];
    const kvRow = (f) => { const r = rowOf(f); if (!r) return ""; const iss = issueMap[f] || r.issue;
      return `<div class="kv-row${iss ? " issue-" + iss : ""}" data-link="${f}"><dt>${T(r.l)}</dt><dd>${r.v == null ? '<span class="muted">문서에 없음</span>' : T(r.v)}${r.v != null && COPY.includes(f) ? copyBtn(plainText(r.v), plainText(r.l)) : ""}</dd></div>`; };
    const regN = s.termIds.filter((id) => !TERMS[id].unreg).length, unregN = s.termIds.length - regN;
    const amtSub = s.summary.totalBad ? `<span class="pill pill-danger">계산과 다름</span><span>계산한 총액 <b class="num">${s.summary.totalBad.computed}</b></span>` : `<span>${s.kind === "po" ? "선지급 30% 6,298.50 · 잔금 14,696.50" : "품목 5종 · 할인 · 운송비 · 세금 포함"}</span>`;
    const party = (p) => `<div class="pt"><span class="pt-role">${p.role}</span><div><b>${p.name}</b><small>${p.c}</small></div></div>`;
    const side = `<aside class="side" aria-label="문서 요약">
      <section class="card side-card sc-key">
        <div class="sc-k">${s.kind === "po" ? "발주 총액" : "내야 할 금액"}</div>
        ${amt(s.summary.total, s.currency, !!s.summary.totalBad)}
        <div class="sc-s">${amtSub}</div>
        <div class="sc-line"></div>
        <div class="sc-k">${k.label}${ddayPill}</div>
        <div class="sc-date num">${k.value}</div>
        <div class="sc-s"><span>${k.sub}</span></div>
      </section>
      <section class="card side-card">
        <h4 class="sc-h">거래 당사자</h4>
        <div class="parties">${party(s.summary.from)}${party(s.summary.to)}</div>
      </section>
      <section class="card side-card">
        <h4 class="sc-h">${s.kind === "po" ? "선적·결제 조건" : "송금 정보"}</h4>
        <dl class="kv">${sideKeys.map(kvRow).join("")}</dl>
      </section>
      <button class="card side-todo" id="side-todo"><span>부서별 할 일</span><b class="num">${doneN} / ${allTodos.length} 완료</b><span class="bar"><i style="width:${allTodos.length ? doneN / allTodos.length * 100 : 0}%"></i></span></button>
    </aside>`;
    const depts = DEPTS.map((d) => {
      let list = (s.checklist[d.id] || []).map((x, i) => ({ ...x, key: d.id + i }));
      const left = list.filter((x) => !ck[x.key]).length;
      if (S.filter === "imp") list = list.filter((x) => x.imp || x.check);
      if (S.filter === "due") list = list.filter((x) => x.due);
      const rows = list.length ? list.map((x) => todoHTML(x, ck[x.key])).join("") : `<div class="empty-row">${(s.checklist[d.id] || []).length ? "이 조건에 맞는 할 일이 없어요" : `이 문서에는 ${d.name} 부서 할 일이 없어요`}</div>`;
      return `<div class="dept"><div class="dept-head"><h4>${d.name}</h4><span class="left">${(s.checklist[d.id] || []).length ? `남은 할 일 ${left}개` : "해당 없음"}</span></div>${rows}</div>`;
    }).join("");

    screen.innerHTML = `
      <div class="r-body">
        <div class="split ${S.vlarge ? "v-large" : "v-mini"}">
          <div class="lcol">
          <aside class="card viewer" aria-label="원문">
            <div class="v-bar"><span class="v-title"><b style="color:var(--ink)">원문</b> · 1 / 1쪽</span>
              <button class="v-toggle" id="vtoggle" aria-label="${S.vlarge ? "원문 작게 보기" : "원문 크게 보기"}">${S.vlarge ? I.shrink + "<span>작게</span>" : I.expand + "<span>크게 보기</span>"}</button>
              <span class="v-tools"><button id="zo" aria-label="축소">${I.minus}</button><span class="z" id="zv">${Math.round(S.zoom * 100)}%</span><button id="zi" aria-label="확대">${I.plus}</button><button id="zf" aria-label="화면에 맞춤">${I.fit}</button></span></div>
            <div class="v-canvas" id="canvas">${paperHTML(s)}</div>
            <p class="v-hint">누르면 크게 볼 수 있어요.<br>표 칸을 누르면 원문 위치가 고정돼요.</p>
          </aside>
          </div>
          <div class="col" id="rcol">
            ${keyline}
            ${issuesHTML}
            <nav class="rnav" role="tablist" aria-label="결과 영역">
              <button role="tab" id="tab-explain" aria-controls="sec-explain" aria-selected="${S.rtab === "explain"}" tabindex="${S.rtab === "explain" ? 0 : -1}" data-tab="explain">쉬운 해설</button>
              <button role="tab" id="tab-info" aria-controls="sec-info" aria-selected="${S.rtab === "info"}" tabindex="${S.rtab === "info" ? 0 : -1}" data-tab="info">거래정보</button>
              <button role="tab" id="tab-todo" aria-controls="sec-todo" aria-selected="${S.rtab === "todo"}" tabindex="${S.rtab === "todo" ? 0 : -1}" data-tab="todo">부서별 할 일 <span class="n">${allTodos.length - doneN}</span></button>
            </nav>
            <div class="sec tabwrap" id="sec-explain" role="tabpanel" aria-labelledby="tab-explain"${S.rtab === "explain" ? "" : " hidden"}>
              <section class="card">
                <div class="sec-head"><h3>쉬운 해설</h3><span class="aside"><span class="ai">${I.spark}AI 작성</span></span></div>
                <div class="sec-body">${s.explain.split("\n\n").map((p) => `<p class="explain">${T(p)}</p>`).join("")}
                  <p class="explain-note">${I.checkCircle.replace("<svg", '<svg class="ico"')}숫자와 날짜는 문서 값을 그대로 옮겼어요. 점선 밑줄 단어에 마우스를 올리면 뜻과 출처가 나와요.</p></div>
              </section>
            </div>
            <section class="card sec" id="sec-info" role="tabpanel" aria-labelledby="tab-info"${S.rtab === "info" ? "" : " hidden"}>
              <div class="sec-head"><h3>거래정보</h3><span class="aside">올리면 원문 위치 표시 · 누르면 고정 <span class="tag">시연용</span></span></div>
              ${infoStat}
              ${groups}
              <div class="group"><div class="group-title">품목 ${s.items.length}개</div>
                <div class="tbl-wrap" style="padding:0 14px 2px"><table class="items" id="row-items"><thead><tr><th>코드</th><th>품명</th><th class="r">수량</th><th class="r">단가</th>${s.kind === "invoice" ? '<th class="r">할인</th>' : ""}<th class="r">금액 (${s.currency})</th></tr></thead><tbody>${itemRows}</tbody></table></div></div>
              <div class="group group-totals"><div class="group-title">금액 (${s.currency})</div><div class="totals">${totals}</div></div>
            </section>
            <section class="card sec" id="sec-todo" role="tabpanel" aria-labelledby="tab-todo"${S.rtab === "todo" ? "" : " hidden"}>
              <div class="sec-head"><h3>부서별 할 일</h3><span class="aside"><span class="ai">${I.spark}AI 작성</span>· 금액·날짜는 문서 값<button class="btn btn-ghost btn-xs" id="todo-copy">${I.copy}글로 복사</button></span></div>
              <div class="cl-top"><div class="cl-prog"><span class="t"><b>${allTodos.length}개 중 ${doneN}개</b> 완료</span><div class="bar"><i style="width:${allTodos.length ? doneN / allTodos.length * 100 : 0}%"></i></div></div>
                <span class="seg" id="flt"><button data-f="all" aria-pressed="${S.filter === "all"}">전체</button><button data-f="imp" aria-pressed="${S.filter === "imp"}">중요</button><button data-f="due" aria-pressed="${S.filter === "due"}">기한 있음</button></span></div>
              <div class="dept-grid">${depts}</div>
            </section>
            <p class="foot-note"><span>✦ 표시는 AI가 쓴 글이라 틀릴 수 있어요. 표의 값과 원문으로 확인하세요.</span><span>업로드 문서와 결과는 사내 서버에만 저장하고 시연 후 삭제해요.</span></p>
          </div>
          ${side}
        </div>
      </div>`;

    // 원문 표시: 문제 칸
    s.issues.forEach((x) => { $$(`#canvas [data-f="${x.f}"]`).forEach((el) => el.classList.add(x.sev === "error" ? "bad" : "warnbox")); });
    applyZoom();
    $("#bar-doc").innerHTML = `<button class="btn btn-ghost btn-sm" id="new">${I.back}새 문서</button><span class="sep"></span><b class="bd-file" title="${s.file}">${s.file}</b><span class="pill pill-accent">${s.docBadge}</span><button class="btn btn-ghost btn-sm bd-print" id="print" title="인쇄하거나 PDF로 저장">${I.print}<span>인쇄·PDF</span></button>`;
    $("#new").addEventListener("click", () => { S.file = null; S.fileErr = null; goTo("upload"); });
    $("#print").addEventListener("click", () => window.print());
    $("#todo-copy").addEventListener("click", () => copyText(todoText(s, ck), "할 일 목록"));
    $("#side-todo").addEventListener("click", () => showTab("todo"));
    $("#vtoggle").addEventListener("click", (e) => { e.stopPropagation(); setLarge(!S.vlarge); });
    $("#canvas").addEventListener("click", () => { if (!S.vlarge) setLarge(true); });
    $(".split").addEventListener("transitionend", (e) => { if (e.propertyName === "grid-template-columns") applyZoom(); });
    $("#zi").addEventListener("click", () => { S.zoom = Math.min(1.6, S.zoom + 0.1); applyZoom(); });
    $("#zo").addEventListener("click", () => { S.zoom = Math.max(0.5, S.zoom - 0.1); applyZoom(); });
    $("#zf").addEventListener("click", () => { const c = $("#canvas"); S.zoom = Math.max(0.5, Math.min(1.6, (c.clientWidth - 40) / 600)); applyZoom(); });
    $$("[data-jump]").forEach((b) => b.addEventListener("click", () => jumpTo(b.dataset.jump)));
    $$(".todo .src button").forEach((b) => b.addEventListener("click", () => jumpTo(b.dataset.go)));
    $$(".cb").forEach((c) => c.addEventListener("change", () => { ck[c.dataset.k] = c.checked; const y = $("#rcol").scrollTop; renderResult(); $("#rcol").scrollTop = y; }));
    $$("#flt button").forEach((b) => b.addEventListener("click", () => { S.filter = b.dataset.f; const y = $("#rcol").scrollTop; renderResult(); $("#rcol").scrollTop = y; }));
    const tabs = $$(".rnav [role=tab]");
    tabs.forEach((b, i) => {
      b.addEventListener("click", () => showTab(b.dataset.tab));
      b.addEventListener("keydown", (e) => {
        const d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
        if (!d) return;
        e.preventDefault();
        const nb = tabs[(i + d + tabs.length) % tabs.length];
        showTab(nb.dataset.tab); nb.focus();
      });
    });
    bindLinks();
  }

  /* ---------- 값 복사 · 내보내기 (브라우저 안에서만, 서버 기능 없음) ---------- */
  const COPY = ["no", "iban", "swift", "bank", "total", "date", "due", "shipdate"];
  function copyBtn(v, label) {
    const dt = /^\d{4}\.\d{2}\.\d{2}/.exec(v); if (dt) v = dt[0]; // 날짜는 날짜만 ("추정" 같은 꼬리표 빼고)
    return `<button class="copy" data-copy="${escapeHTML(v)}" data-label="${escapeHTML(label)}" aria-label="${escapeHTML(label)} 복사" title="복사">${I.copy}</button>`;
  }
  function copyText(txt, label) {
    const done = () => toast(`${label}을(를) 복사했어요`);
    if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(txt).then(done, () => fallback());
    else fallback();
    function fallback() {
      const ta = document.createElement("textarea"); ta.value = txt; ta.style.cssText = "position:fixed;opacity:0";
      document.body.appendChild(ta); ta.select();
      try { document.execCommand("copy"); done(); } catch (e) { toast("복사하지 못했어요. 직접 선택해서 복사해 주세요."); }
      ta.remove();
    }
  }
  document.addEventListener("click", (e) => {
    const b = e.target.closest("[data-copy]"); if (!b) return;
    e.stopPropagation(); copyText(b.dataset.copy, b.dataset.label || "값");
    b.classList.add("done"); setTimeout(() => b.classList.remove("done"), 1200);
  }, true);
  function todoText(s, ck) {
    const out = [`[${s.docBadge}] ${s.file} · 부서별 할 일`];
    DEPTS.forEach((d) => {
      const list = s.checklist[d.id] || []; if (!list.length) return;
      out.push("", `■ ${d.name}`);
      list.forEach((x, i) => out.push(`${ck[d.id + i] ? "☑" : "☐"} ${plainText(x.t)}${x.due ? ` (기한 ${x.due})` : ""}${x.check ? " [확인 필요]" : ""}`));
    });
    return out.join("\n");
  }

  /* 결과 탭: 고른 탭의 내용만 보여 준다 (다시 그리지 않아 체크·스크롤 상태 유지) */
  function showTab(name) {
    if (S.rtab === name) return;
    S.rtab = name;
    $$(".rnav [role=tab]").forEach((b) => { const on = b.dataset.tab === name; b.setAttribute("aria-selected", String(on)); b.tabIndex = on ? 0 : -1; });
    $$(".col .sec[role=tabpanel]").forEach((p) => { p.hidden = p.id !== "sec-" + name; });
    // 긴 탭을 내려 보다가 바꾸면 새 탭의 맨 위가 보이게 올린다
    // 탭 막대는 sticky라 offsetTop이 붙은 위치를 돌려주므로, 위의 확인 필요 배너 아래를 원래 자리로 계산한다
    const col = $("#rcol");
    if (col) { const iss = $(".issues", col); const top = iss ? iss.offsetTop + iss.offsetHeight : 0; if (col.scrollTop > top) col.scrollTop = top; }
  }

  function routeHTML(r) {
    return `<div class="route"><div class="route-line"><div class="port"><b>${r.from}</b><small>${r.fromSub}</small></div><div class="route-track"><i></i><span>${r.mark}</span></div><div class="port end"><b>${r.to}</b><small>${r.toSub}</small></div></div></div>`;
  }
  function propHTML(r, iss, fixed) {
    const missing = r.v == null;
    const st = iss === "error" ? I.alert : iss === "warning" ? I.warn : missing ? I.dash : "";
    const val = missing ? "문서에 없음" : T(r.v);
    const plain = String(r.v || "").replace(/<[^>]+>/g, "").replace(/\{\{\w+\|([^}]+)\}\}/g, "$1");
    const span = fixed ? "" : r.ai || plain.length > 40 ? " full" : plain.length > 18 ? " wide" : "";
    const tip = iss === "error" ? "계산과 다름" : iss === "warning" ? "확인 필요" : "문서에 없음";
    return `<div class="prop${span}${iss ? " issue-" + iss : ""}${missing ? " is-missing" : ""}" data-link="${r.f}" id="row-${r.f}">
      <span class="pl">${T(r.l)}${st ? `<span class="ps" title="${tip}">${st}</span>` : ""}</span>
      <span class="pv${missing ? " missing" : ""}">${r.ai ? `<span class="ai" style="margin-right:4px">${I.spark}</span>` : ""}${val}${!missing && COPY.includes(r.f) ? copyBtn(plainText(r.v), plainText(r.l)) : ""}</span>
      ${r.r ? `<span class="pr">${r.ai ? "원문: " : ""}${r.r}</span>` : ""}</div>`;
  }
  function todoHTML(x, on) {
    const chip = x.due ? `<span class="date-chip${x.dday != null && x.dday <= 7 ? " soon" : ""}">${x.dday != null ? `D-${x.dday} · ` : ""}${x.due}</span>` : "";
    return `<div class="todo${on ? " checked" : ""}"><input type="checkbox" class="cb" id="cb-${S.scn}-${x.key}" data-k="${x.key}" ${on ? "checked" : ""} aria-label="${escapeHTML(x.t)}">
      <label for="cb-${S.scn}-${x.key}"><div class="tt">${x.t}</div></label>
      <div class="right">${x.check ? '<span class="tag tag-warn">확인 필요</span>' : ""}${x.imp ? '<span class="tag">중요</span>' : ""}${chip}</div>
      <span></span><div class="src">근거: ${x.src.map((p) => `<button data-go="${p[0]}">${p[1]}</button>`).join(" · ")}</div></div>`;
  }
  /* 원문: 평소에는 작은 미리보기(폭에 맞춤), 크게 보기에서는 사용자가 고른 배율 */
  function applyZoom() {
    const p = $("#canvas .paper"), c = $("#canvas"); if (!p || !c) return;
    const z = S.vlarge ? S.zoom : Math.max(0.18, (c.clientWidth - 24) / 600);
    p.style.zoom = z;
    const zv = $("#zv"); if (zv) zv.textContent = Math.round(z * 100) + "%";
  }
  function setLarge(on) {
    if (on && !S.vlarge) { S.prevTab = S.rtab; showTab("info"); }
    if (!on && S.vlarge && S.prevTab) { showTab(S.prevTab); S.prevTab = null; }
    S.vlarge = on;
    const sp = $(".split"); if (!sp) return;
    sp.classList.toggle("v-large", on); sp.classList.toggle("v-mini", !on);
    const b = $("#vtoggle");
    if (b) { b.innerHTML = on ? I.shrink + "<span>작게</span>" : I.expand + "<span>크게 보기</span>"; b.setAttribute("aria-label", on ? "원문 작게 보기" : "원문 크게 보기"); }
    applyZoom();
    setTimeout(() => { applyZoom(); const m = S.pin && $(`#canvas [data-f="${S.pin}"]`); if (m && S.vlarge) scrollInCanvas(m, true); }, 300);
  }
  window.addEventListener("resize", () => { if (S.scr === "result") applyZoom(); });

  function bindLinks() {
    const hl = (f, on) => {
      $$(`#canvas [data-f="${f}"]`).forEach((el) => el.classList.toggle("hl", on));
      $$(`[data-link="${f}"]`).forEach((el) => el.classList.toggle("hl", on));
    };
    $$("[data-link]").forEach((row) => {
      row.addEventListener("mouseenter", () => { hl(row.dataset.link, true); if (S.pin) return; const t = $(`#canvas [data-f="${row.dataset.link}"]`); if (t) scrollInCanvas(t); });
      row.addEventListener("mouseleave", () => hl(row.dataset.link, false));
      row.addEventListener("click", (e) => { if (e.target.closest("button, a, input")) return; togglePin(row.dataset.link, "table"); });
    });
    $$("#canvas [data-f]").forEach((el) => {
      el.addEventListener("mouseenter", (e) => { e.stopPropagation(); hl(el.dataset.f, true); });
      el.addEventListener("mouseleave", () => hl(el.dataset.f, false));
      el.addEventListener("click", (e) => { e.stopPropagation(); if (!S.vlarge) { setLarge(true); setPin(el.dataset.f, "paper"); return; } togglePin(el.dataset.f, "paper"); });
    });
  }

  /* ---------- 매칭 고정: 표 칸 또는 원문을 누르면 짝을 고정하고 반대쪽을 보여 줌 ---------- */
  function setPin(f, from) {
    $$(".pin").forEach((el) => el.classList.toggle("pin", false));
    S.pin = f || null;
    if (!S.pin) return;
    const rows = $$(`[data-link="${f}"]`), marks = $$(`#canvas [data-f="${f}"]`);
    rows.concat(marks).forEach((el) => el.classList.add("pin"));
    const row = document.getElementById("row-" + f) || rows[0];
    if (from === "table" && marks[0]) scrollInCanvas(marks[0], true);
    if (from === "paper" && row) {
      const panel = row.closest(".sec[role=tabpanel]");
      if (panel && panel.hidden) showTab(panel.id.replace("sec-", ""));
      const r = row.getBoundingClientRect();
      if (r.top < 80 || r.bottom > window.innerHeight - 20) row.scrollIntoView({ block: "center", behavior: "smooth" });
    }
  }
  const togglePin = (f, from) => setPin(S.pin === f ? null : f, from);
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape" || S.scr !== "result") return;
    if (S.pin) setPin(null); else if (S.vlarge) setLarge(false);
  });
  document.addEventListener("click", (e) => {
    if (!S.pin || S.scr !== "result") return;
    if (e.target.closest("[data-link], .viewer, .rnav, #pinchip, #tip, [data-term]")) return;
    setPin(null);
  });
  function scrollInCanvas(t, force) {
    const c = $("#canvas"); if (!c) return;
    const cr = c.getBoundingClientRect(), tr = t.getBoundingClientRect();
    if (force || tr.top < cr.top + 20 || tr.bottom > cr.bottom - 20) c.scrollTo({ top: c.scrollTop + (tr.top - cr.top) - c.clientHeight / 3, behavior: "smooth" });
  }
  function jumpTo(f) {
    const row = document.getElementById("row-" + f);
    if (!row) return;
    const panel = row.closest(".sec[role=tabpanel]");
    if (panel && panel.hidden) showTab(panel.id.replace("sec-", ""));
    row.scrollIntoView({ block: "center", behavior: "smooth" });
    row.classList.remove("flash"); void row.offsetWidth; row.classList.add("flash");
    const t = $(`#canvas [data-f="${f}"]`); if (t) { t.classList.add("hl"); scrollInCanvas(t); setTimeout(() => t.classList.remove("hl"), 1800); }
  }

  /* ---------- S4 오류 ---------- */
  const ERRS = {
    read: { ic: I.blur, title: "문서 글자를 읽지 못했어요", msg: "흐리거나 기울어진 스캔일 수 있어요. 더 선명하게 다시 스캔해서 올려 주세요.",
      meta: [["이렇게 해 보세요", "300dpi 이상, 문서가 반듯하게 놓인 상태로 스캔"], ["지원하는 문서", "영문 상업 송장 · 발주서, 1페이지"]], main: "다시 올리기", sub: "예시 문서로 해 보기", code: "ERR_UNREADABLE" },
    type: { ic: I.question, title: "송장이나 발주서가 아닌 것 같아요", msg: "TradePilot은 영문 상업 송장과 발주서만 정리할 수 있어요. 올린 문서가 맞는지 확인해 주세요.",
      meta: [["읽은 문서", "영문 견적 요청서(RFQ)로 보여요"], ["지원하는 문서", "영문 상업 송장 · 발주서, 1페이지"]], main: "다른 문서 올리기", sub: "예시 문서로 해 보기", code: "ERR_UNSUPPORTED_DOC" },
    timeout: { ic: I.timer, title: "처리 시간이 너무 오래 걸렸어요", msg: "서버가 바쁠 수 있어요. 같은 파일로 잠시 후 다시 시도해 주세요.",
      meta: [["걸린 시간", "60초 넘게 응답 없음"], ["다시 해도 같다면", "담당자에게 아래 오류 코드를 알려 주세요"]], main: "다시 시도", sub: "다른 파일 올리기", code: "ERR_TIMEOUT · req 7f3a91" },
    multi: { ic: I.question, title: "1페이지 문서만 올릴 수 있어요", msg: "올린 PDF가 3페이지예요. 송장이나 발주서가 있는 페이지 1장만 따로 저장해서 올려 주세요.",
      meta: [["올린 파일", "PDF 3페이지"], ["지원하는 문서", "영문 상업 송장 · 발주서, 1페이지"]], main: "다시 올리기", sub: "예시 문서로 해 보기", code: "ERR_MULTI_PAGE" },
    broken: { ic: I.blur, title: "파일을 열 수 없어요", msg: "파일이 손상되었거나 암호가 걸려 있을 수 있어요. 원본을 다시 저장하거나 암호를 풀어서 올려 주세요.",
      meta: [["이렇게 해 보세요", "PDF는 다시 내보내기, 이미지는 다시 스캔"], ["지원하는 문서", "영문 상업 송장 · 발주서, 1페이지"]], main: "다시 올리기", sub: "예시 문서로 해 보기", code: "ERR_FILE_BROKEN" },
    server: { ic: I.alert, title: "처리하다가 문제가 생겼어요", msg: "문서 문제가 아니라 서버 쪽 문제예요. 잠시 후 같은 파일로 다시 시도해 주세요.",
      meta: [["문서는", "문제없어요. 다시 올리지 않아도 돼요"], ["다시 해도 같다면", "담당자에게 아래 오류 코드를 알려 주세요"]], main: "다시 시도", sub: "다른 파일 올리기", code: "ERR_INTERNAL · req 2c81d0" }
  };
  const RETRY = ["timeout", "server"];
  function renderError() {
    clearTimers();
    const e = ERRS[S.errKind];
    document.title = "처리하지 못했어요 · TradePilot";
    const fname = S.file && !S.fileErr ? S.file.name : sc().file;
    screen.innerHTML = `<div class="s4"><div class="card err-card"><div class="err-ic${RETRY.includes(S.errKind) ? " sys" : ""}">${e.ic}</div>
      <span class="err-file">${I.doc}${escapeHTML(fname)}</span><h2>${e.title}</h2><p>${e.msg}</p>
      <div class="err-meta">${e.meta.map((m) => `<div><b>${m[0]}</b>${m[1]}</div>`).join("")}</div>
      <div class="err-actions"><button class="btn btn-primary" id="e-main">${e.main}</button><button class="btn btn-ghost" id="e-sub">${e.sub}</button></div>
      <div class="err-foot"><span class="err-code">${e.code}</span><button class="btn btn-text btn-xs" data-copy="${e.code}" data-label="오류 코드">${I.copy}코드 복사</button><button class="btn btn-text btn-xs" data-help>${I.help}도움말</button></div></div></div>`;
    $("#e-main").addEventListener("click", () => { if (RETRY.includes(S.errKind)) goTo("proc"); else { S.file = null; goTo("upload"); } });
    $("#e-sub").addEventListener("click", () => { S.file = null; if (RETRY.includes(S.errKind)) goTo("upload"); else { setScenario("inv", false); goTo("proc"); } });
  }

  /* ---------- 화면 전환 ---------- */
  function goTo(scr) {
    S.scr = scr;
    $$("#seg-scr button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.scr === scr || (scr === "err" && b.dataset.scr === "err-read"))));
    const errSeg = $("#seg-err"); if (errSeg) errSeg.hidden = scr !== "err";
    if (scr === "upload") { clearTimers(); document.title = "TradePilot · 무역 서류 정리"; renderUpload(); }
    else if (scr === "proc") renderProc();
    else if (scr === "result") renderResult();
    else renderError();
    screen.className = "app-main scr-" + scr;
    if (scr !== "result") $("#bar-doc").innerHTML = "";
    screen.scrollTop = 0;
  }
  function setScenario(k, rerender) {
    S.scn = k; S.filter = "all";
    $$("#seg-scn button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.scn === k)));
    if (rerender) goTo(S.scr === "err" ? "err" : S.scr);
  }

  /* ---------- 용어 설명 카드 ---------- */
  const tip = $("#tip");
  function showTip(el) {
    const t = TERMS[el.dataset.term]; if (!t) return;
    tip.innerHTML = t.unreg
      ? `<div><span class="t-ko">${t.ko}</span> <span class="t-raw">(${t.raw})</span></div><div class="t-body">용어집에 없는 표현이라 AI가 직역했어요. 지어낸 설명을 보여 주지 않도록 설명은 비워 뒀어요.</div><div class="t-src"><span class="tag tag-warn">용어집 미등록</span><span>미등록 목록에 기록됨</span></div>`
      : `<div><span class="t-ko">${t.ko}</span> <span class="t-raw">(${t.raw})</span></div>${t.disp && t.disp !== t.ko ? `<div class="t-disp">이 문서에서는 <b>${t.disp}</b></div>` : ""}<div class="t-body">${t.explain}</div><div class="t-src"><span>${CAT_NAMES[t.cat] || "용어"} · 항상 같은 번역</span><span>출처: ${(t.refs || []).map((r) => REF_NAMES[r] || r).join(" · ")}</span></div>`;
    const r = el.getBoundingClientRect();
    tip.classList.add("on");
    const w = tip.offsetWidth, h = tip.offsetHeight;
    let x = Math.min(Math.max(12, r.left), window.innerWidth - w - 12);
    let y = r.bottom + 8; if (y + h > window.innerHeight - 8) y = r.top - h - 8;
    tip.style.left = x + "px"; tip.style.top = y + "px";
  }
  const hideTip = () => tip.classList.remove("on");
  document.addEventListener("mouseover", (e) => { const el = e.target.closest("[data-term]"); if (el) showTip(el); else hideTip(); });
  document.addEventListener("focusin", (e) => { const el = e.target.closest("[data-term]"); if (el) showTip(el); else hideTip(); });
  document.addEventListener("scroll", hideTip, true);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") hideTip(); });

  /* ---------- 토스트 ---------- */
  function toast(msg) {
    const t = document.createElement("div");
    t.className = "card"; t.setAttribute("role", "status");
    t.style.cssText = "position:fixed;left:50%;bottom:calc(24px + env(safe-area-inset-bottom,0px));transform:translateX(-50%);padding:10px 16px;z-index:120;font-size:13.5px;box-shadow:var(--shadow-2)";
    t.textContent = msg; document.body.appendChild(t); setTimeout(() => t.remove(), 3200);
  }
  function escapeHTML(s) { return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }

  /* ---------- 시연 조작 ---------- */
  $$("#seg-scn button").forEach((b) => b.addEventListener("click", () => setScenario(b.dataset.scn, true)));
  $$("#seg-scr button").forEach((b) => b.addEventListener("click", () => goTo(b.dataset.scr === "err-read" ? "err" : b.dataset.scr)));
  (function addErrSeg() {
    const wrap = document.createElement("span");
    wrap.id = "seg-err"; wrap.hidden = true;
    wrap.innerHTML = `오류 종류 <span class="seg">${[["read", "판독 불가"], ["type", "문서 종류 아님"], ["multi", "여러 페이지"], ["broken", "파일 손상"], ["timeout", "시간 초과"], ["server", "서버 오류"]].map(([k, l]) => `<button data-err="${k}" aria-pressed="${k === S.errKind}">${l}</button>`).join("")}</span>`;
    $("#seg-scr").parentElement.after(wrap);
    $$("button", wrap).forEach((b) => b.addEventListener("click", () => { S.errKind = b.dataset.err; $$("button", wrap).forEach((x) => x.setAttribute("aria-pressed", String(x === b))); renderError(); }));
  })();
  (function addHealthSeg() {
    const wrap = document.createElement("span");
    wrap.innerHTML = `서버 상태 <span class="seg" id="seg-health">${[["ok", "준비됨"], ["loading", "준비 중"], ["down", "연결 안 됨"]].map(([k, l]) => `<button data-h="${k}" aria-pressed="${k === S.health}">${l}</button>`).join("")}</span>`;
    $("#seg-scr").parentElement.after(wrap);
    $$("button", wrap).forEach((b) => b.addEventListener("click", () => { S.health = b.dataset.h; $$("button", wrap).forEach((x) => x.setAttribute("aria-pressed", String(x === b))); if (S.scr === "upload") renderUpload(); }));
  })();
  /* 도움말: 앱 막대 오른쪽. 어느 화면에서나 열 수 있음 */
  (function addHelp() {
    const btn = document.createElement("button");
    btn.className = "btn btn-text btn-sm bar-help"; btn.setAttribute("data-help", ""); btn.innerHTML = `${I.help}<span>도움말</span>`;
    $(".app-bar .secure").before(btn);
    const dlg = document.createElement("dialog");
    dlg.className = "help"; dlg.setAttribute("aria-labelledby", "help-t");
    dlg.innerHTML = `<div class="help-head"><h2 id="help-t">TradePilot 사용 방법</h2><button class="btn btn-text btn-sm" data-close aria-label="닫기">닫기</button></div>
      <ol class="help-steps">
        <li><b>문서 올리기</b><span>영문 상업 송장이나 발주서 1페이지를 PDF·JPG·PNG로 올려요 (최대 20MB).</span></li>
        <li><b>30초 기다리기</b><span>글자 읽기 → 금액 검산 → 용어 번역 → 해설·할 일 작성 순서로 진행돼요.</span></li>
        <li><b>결과 확인하기</b><span>틀린 금액·모순된 조건은 맨 위 <b>확인 필요</b>에 먼저 나와요. 표 칸을 누르면 원문 위치가 보여요.</span></li>
      </ol>
      <dl class="help-faq">
        <dt>✦ 표시는 뭔가요?</dt><dd>AI가 쓴 글(해설·번역·할 일)이에요. 틀릴 수 있으니 표의 값과 원문으로 확인하세요. 표시 없는 칸은 문서에서 그대로 읽은 값이에요.</dd>
        <dt>점선 밑줄 단어는요?</dt><dd>무역 용어예요. 마우스를 올리면 뜻과 출처(용어집)가 나와요.</dd>
        <dt>결과를 밖으로 가져가려면?</dt><dd>값 옆 복사 버튼, 할 일의 <b>글로 복사</b>, 위쪽 <b>인쇄·PDF</b>를 쓰세요.</dd>
        <dt>올린 문서는 어디에 남나요?</dt><dd>사내 서버에만 저장하고 시연이 끝나면 지워요. 회사 밖으로 보내지 않아요.</dd>
      </dl>`;
    document.body.appendChild(dlg);
    document.addEventListener("click", (e) => {
      if (e.target.closest("[data-help]")) { hideTip(); dlg.showModal(); }
      else if (e.target.closest("[data-close]") || e.target === dlg) dlg.close();
    });
  })();
  /* 다른 탭에서 돌아오면 "정리 완료" 제목을 원래대로 */
  document.addEventListener("visibilitychange", () => { if (!document.hidden && document.title.startsWith("✓")) document.title = `${sc().file} · TradePilot`; });
  /* 처리 중에 창을 닫으려 하면 한 번 묻는다 */
  window.addEventListener("beforeunload", (e) => { if (S.scr === "proc") { e.preventDefault(); e.returnValue = ""; } });
  $("#file").addEventListener("change", (e) => { const fs = e.target.files; if (fs && fs.length) acceptFile(fs[0], fs.length); e.target.value = ""; });

  /* ---------- 디자인 근거 ---------- */
  function renderDesign() {
    const toks = [["--bg", "바탕", "Mercury 회색"], ["--surface", "카드", "흰 카드"], ["--ink", "글자", ""], ["--ink-2", "보조 글자", ""], ["--accent", "강조", "Mercury·Ramp 남색"], ["--accent-soft", "강조 배경", ""], ["--ok", "통과", "Rossum 체크"], ["--warn", "주의", "Mercury 연체 주황"], ["--danger", "오류", "Stripe 누락 빨강"], ["--line", "구분선", "Linear"]];
    $("#ds").innerHTML = `
      <div class="ds-intro"><h2>하나의 스타일로 묶은 방법</h2>
        <p>참고 서비스마다 장점이 달라서, 각 서비스의 <b>패턴</b>만 가져오고 <b>색·글꼴·간격·모서리·그림자</b>는 아래 토큰 하나로 통일했어요. 기본 톤은 금융 업무 도구 중 가장 차분하고 완성도가 높은 Mercury를 따랐고, 상태 색은 Stripe, 정보 밀도는 Linear, 체크리스트는 Things 3에서 가져왔어요.</p>
        <div class="principles">
          <div><b>색은 상태에만</b>강조색(남색)은 버튼·링크·AI 표시에만, 빨강·주황은 문제에만 써요.</div>
          <div><b>숫자가 주인공</b>금액은 크게, 소수점은 작게, 모든 숫자는 같은 폭(tabular)으로 맞춰요.</div>
          <div><b>카드는 역할별로</b>요약·해설·거래정보·할 일만 카드로 나누고, 안쪽은 구분선으로 정리해요.</div>
          <div><b>✦ = AI가 쓴 글</b>해설·번역 문장·체크리스트에만 붙여 문서 값과 구분해요.</div>
        </div></div>
      <div><h3 class="sec-t">색 토큰</h3><div class="tokens">${toks.map(([v, n, src]) => `<div class="tok"><div class="sw" style="background:var(${v})"></div><div><b>${n}</b><span>${v}</span>${src ? `<br><span style="font-family:var(--font-ko)">${src}</span>` : ""}</div></div>`).join("")}</div></div>
      <div><h3 class="sec-t">글자 크기 단계</h3><div class="type-scale">
        <div><small>36 · 화면 제목</small><span style="font-size:30px;font-weight:700;letter-spacing:-0.03em;font-family:var(--font-ko)">한글로 정리해 드려요</span></div>
        <div><small>28 · 금액</small><span class="amt num" style="display:inline-block">15,691<span class="dec">.93</span><span class="cur">GBP</span></span></div>
        <div><small>15.5 · 해설 본문</small><span class="explain" style="font-size:15.5px">총 15,691.93파운드를 2024년 10월 21일까지 보내면 됩니다.</span></div>
        <div><small>14 · 표 값</small><span style="font-size:14px;font-weight:500">30일 이내 지급 (Net 30)</span></div>
        <div><small>12.5 · 보조 설명</small><span style="font-size:12.5px;color:var(--ink-3)">원문: Net 30</span></div>
        <div><small>글꼴</small><span>Inter(숫자·영문) + Noto Sans KR(한글) · 원문 종이는 Helvetica 계열</span></div></div></div>
      <div><h3 class="sec-t">화면 영역별 참고 근거</h3><div class="maps">${DESIGN_MAP.map((m) => `<div class="map"><div class="map-ours"><span class="eyebrow">${m.area}</span><h4>${m.name}</h4><ul class="take">${m.take.map((t) => `<li>${t}</li>`).join("")}</ul><p class="drop-it">${m.drop}</p></div>
        <div class="map-refs">${m.refs.map(([img, svc, cap]) => `<a class="ref" href="img/${img}" target="_blank" rel="noopener"><img src="img/${img}" alt="${svc}: ${cap}"><b>${svc}</b><span>${cap}</span></a>`).join("")}</div></div>`).join("")}</div></div>
      <div><h3 class="sec-t">살펴본 서비스 ${SERVICES.length}곳</h3><div class="svc-list"><table><thead><tr><th>서비스</th><th>본 화면</th><th>가져온 것 / 제외 이유</th><th>출처</th></tr></thead><tbody>
        ${SERVICES.map(([n, w, t, u, used]) => `<tr><td><b>${n}</b>${used ? "" : ' <span class="tag">제외</span>'}</td><td>${w}</td><td class="${used ? "" : "x"}">${t}</td><td><a href="${u}" target="_blank" rel="noopener">열기</a></td></tr>`).join("")}</tbody></table></div></div>`;
  }

  /* ---------- UX 정의서 ---------- */
  let mdLoaded = false;
  function loadMD() {
    if (mdLoaded) return; mdLoaded = true;
    fetch("ux.md").then((r) => { if (!r.ok) throw new Error(r.status); return r.text(); }).then((txt) => {
      const html = window.marked ? window.marked.parse(txt) : `<pre>${escapeHTML(txt)}</pre>`;
      const el = $("#md"); el.innerHTML = html;
      $$("table", el).forEach((t) => { const w = document.createElement("div"); w.className = "tblw"; t.parentNode.insertBefore(w, t); w.appendChild(t); });
    }).catch(() => { $("#md").innerHTML = '<p class="md-loading">UX 정의서를 불러오지 못했어요. 새로고침해 주세요.</p>'; mdLoaded = false; });
  }

  /* ---------- 바깥 탭 ---------- */
  function route() {
    const v = (location.hash || "#proto").slice(1);
    const view = ["proto", "ux", "design"].includes(v) ? v : "proto";
    $$(".tabs a").forEach((a) => a.setAttribute("aria-current", a.dataset.view === view ? "page" : "false"));
    $("#v-proto").hidden = view !== "proto"; $("#v-ux").hidden = view !== "ux"; $("#v-design").hidden = view !== "design";
    if (view === "ux") loadMD();
    hideTip();
  }
  window.addEventListener("hashchange", route);

  /* ---------- 시연 조작: 평소에는 숨김, 오른쪽 아래 보이지 않는 버튼으로 열고 닫음 ---------- */
  $("#demo-toggle").addEventListener("click", () => {
    const on = !document.body.classList.contains("demo-on");
    document.body.classList.toggle("demo-on", on);
    $("#demo-toggle").setAttribute("aria-expanded", String(on));
  });

  renderDesign();
  route();
  goTo("upload");
})();
