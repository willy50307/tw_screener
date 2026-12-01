// ---------- 主力進出（券商分點）：右側面板＋點分點看他在這檔的每日買賣超 ----------
// 點日K（個股K頁、處置頁、全螢幕K線）某一根 → 顯示那天的買超／賣超前15；Shift＋點第二根 → 兩根之間的區間合計
// 週K／月K點一下＝那一週／那個月；←→ 一天一天切換；「今天」回到最新。查過的日子存進資料庫，下次秒開
let BR = null, BR_CHART = null, brCur = null, brYear = 1;
let BR_SEL = null;      // 點選的日期 {code, date, start, tf, anchor}；null＝最新
let BR_RANGE = null;    // 目前顯示的區間 {code, start, end}（K 線圖上塗藍色）
let BR_SEQ = 0;
let BR_SHIFT = false;    // 有沒有按住 Shift（K 線圖點擊事件不一定帶得到）
for (const ev of ["keydown", "keyup"]) document.addEventListener(ev, e => { BR_SHIFT = e.shiftKey; }, true);
window.addEventListener("blur", () => { BR_SHIFT = false; });
const brAutoOn = () => lsGet("brAuto", "1") === "1";
$("brAuto").checked = brAutoOn();
$("brAuto").onchange = () => lsSet("brAuto", $("brAuto").checked ? "1" : "0");
$("brDays").value = lsGet("brDays", "1");
$("brDays").onchange = () => brSetDays($("brDays").value);
function brSetDays(v){
  lsSet("brDays", v); $("brDays").value = v;
  if (BR_SEL) { BR_SEL.start = null; BR_SEL.tf = "D"; BR_SEL.anchor = BR_SEL.date; }   // 改天數＝以點的那天往前算
  brShow();
}

// 點開股票：面板開著就更新；沒開而且有勾「自動顯示」就打開
// 只有「使用者親手點了股票」才自動打開（App 一打開或頁面自動選第一檔時不要跳出來）
let BR_CLICK_T = 0;
document.addEventListener("click", e => {
  if (e.target.closest("#pages")) { BR_CLICK_T = 0; return; }          // 切換大頁面不算點股票
  if (e.target.closest("tr.r, .ch-c, .lu-cand, #sugg div, .r[data-c], [data-c]")) BR_CLICK_T = Date.now();
}, true);
document.addEventListener("keydown", e => { if (e.key === "Enter" && e.target.id === "q") BR_CLICK_T = Date.now(); }, true);
function brOnStock(){
  const okPage = window.CUR_PAGE === "strategy" || window.CUR_PAGE === "disposal";
  if (sidePanel === "br") { if (okPage) brShow(); return; }
  if (!sidePanel && brAutoOn() && okPage && Date.now() - BR_CLICK_T < 5000) openSide("br");
}

// 顯示主力進出的地方：右側面板、全螢幕K線右邊的面板（兩個可以同時開）
function brBoxes(){
  const out = [];
  if (sidePanel === "br" && $("brBody")) out.push({el: $("brBody"), kf: false});
  if (typeof KF !== "undefined" && KF && KF.brOn && KF.brBox) out.push({el: KF.brBox, kf: true});
  return out;
}
const brMD = s => s ? s.slice(5).replace("-", "/") : "";

// K 線圖點一下（chart.js、kfull.js 呼叫）：t＝K 棒日期、tf＝D/W/M、shift＝有按住 Shift
function brChartClick(code, t, tf, shift){
  if (!code || !/^\d/.test(code) || !t || typeof t !== "string") return;
  const cur = window.CUR_STOCK;
  if (!cur || cur.code !== code) return;
  tf = tf === "W" || tf === "M" ? tf : "D";
  if (shift && BR_SEL && BR_SEL.code === code && BR_SEL.anchor) {
    const a = BR_SEL.anchor;
    BR_SEL = {code, anchor: a, start: a < t ? a : t, date: a < t ? t : a, tf};
  } else BR_SEL = {code, date: t, start: tf === "D" ? null : t, tf, anchor: t};
  if (typeof KF !== "undefined" && KF && KF.o && KF.o.br === code) { if (!KF.brOn) kfBrToggle(true); return brShow(); }
  if (sidePanel !== "br") openSide("br"); else brShow();
}
// ‹ › 今天、日期框
function brNav(how, val){
  const cur = window.CUR_STOCK; if (!cur) return;
  if (how === "today") BR_SEL = null;
  else if (how === "date") { if (!val) return; BR_SEL = {code: cur.code, date: val, start: null, tf: "D", anchor: val}; }
  else {
    const t = BR && (how === "prev" ? BR.prev : BR.next);
    if (!t) return;
    BR_SEL = {code: cur.code, date: t, start: null, tf: "D", anchor: t};
  }
  brShow();
}
document.addEventListener("keydown", e => {
  if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
  if (e.ctrlKey || e.altKey || e.metaKey || (e.target.closest && e.target.closest("input,textarea,select,[contenteditable]"))) return;
  if (!brBoxes().length || !BR) return;
  e.preventDefault();
  brNav(e.key === "ArrowLeft" ? "prev" : "next");
});

async function brShow(){
  const boxes = brBoxes();
  if (!boxes.length) return;
  const put = h => boxes.forEach(b => b.el.innerHTML = h);
  const cur = window.CUR_STOCK;
  if (!cur) { put(`<div class="k">先點一檔股票</div>`); return; }
  if (cur.code === "TX" || cur.code === "TXD" || cur.code === "TAIEX") { put(`<div class="k">指數／期貨沒有分點資料</div>`); return; }
  const code = cur.code, days = +$("brDays").value;
  if (BR_SEL && BR_SEL.code !== code) BR_SEL = null;          // 換股票就回到最新
  const sel = BR_SEL;
  let url = `/api/broker/${code}?days=${days}`;
  if (sel) url += `&date=${sel.date}&tf=${sel.tf || "D"}` + (sel.start ? `&start=${sel.start}` : "");
  const what = sel ? (sel.start && sel.start !== sel.date ? `${brMD(sel.start)}～${brMD(sel.date)}` : brMD(sel.date)) : "最新";
  boxes.forEach(b => { const x = b.el.querySelector(".br-main"); if (x) x.classList.add("br-loading"); else b.el.innerHTML = `<div class="k">查詢 ${code} ${what} 主力進出中…</div>`; });
  const seq = ++BR_SEQ;
  let d;
  try { d = await api(url); } catch(e) { d = {error: "查詢失敗"}; }
  if (seq !== BR_SEQ || !window.CUR_STOCK || window.CUR_STOCK.code !== code) return;
  BR = d;
  BR_RANGE = d.start && d.date ? {code, start: d.start, end: d.date} : null;
  brMarkCharts();
  const name = (cur.r && cur.r.name) || "";
  brBoxes().forEach(b => brRenderBox(b, d, code, name));
}

// K 線圖把目前看的那天／區間塗藍色
function brMarkCharts(){
  const rg = BR_RANGE && window.CUR_STOCK && BR_RANGE.code === window.CUR_STOCK.code ? BR_RANGE : null;
  (typeof ChartView !== "undefined" ? ChartView.all : []).forEach(v => v._brSel && v._brSel(rg));
  if (typeof KF !== "undefined" && KF && KF.brSel) KF.brSel(rg);
}
// 某張圖的 K 棒時間 → 落在區間裡的那幾根（週K：那根所在的週一～週日、月K：那個月，跟區間有重疊就算）
function brSelData(times, rg, code, tf){
  if (!rg || rg.code !== code) return times.map(t => ({time: t, value: 0}));
  const iso = d => d.toISOString().slice(0, 10);
  const span = t => {
    if (tf === "M") { const d = new Date(t.slice(0, 7) + "-01T00:00:00Z"); d.setUTCMonth(d.getUTCMonth() + 1); d.setUTCDate(0); return [t.slice(0, 7) + "-01", iso(d)]; }
    if (tf === "W") { const d = new Date(t + "T00:00:00Z"), a = new Date(d - ((d.getUTCDay() + 6) % 7) * 864e5); return [iso(a), iso(new Date(+a + 6 * 864e5))]; }
    return [t, t];
  };
  return times.map(t => {
    if (typeof t !== "string") return {time: t, value: 0};
    const [a, b] = span(t);
    return {time: t, value: a <= rg.end && b >= rg.start ? 1 : 0};
  });
}

function brNavHtml(d, kf){
  const sel = BR_SEL, latest = !sel;
  const lbl = d.days > 1 ? `${brMD(d.start)}～${brMD(d.date)}（${d.days} 個交易日${d.tf === "W" ? "・週K" : d.tf === "M" ? "・月K" : ""}）` : brMD(d.date);
  const dsel = kf ? `<select class="br-kdays" title="統計天數（以點的那天往前算）">${[[1, "近一日"], [5, "近五日"], [10, "近十日"], [20, "近20日"]]
    .map(([v, t]) => `<option value="${v}" ${+$("brDays").value === v ? "selected" : ""}>${t}</option>`).join("")}</select>` : "";
  return `<div class="br-nav">${dsel}<button data-nav="prev" title="前一個交易日（←）">‹</button>
    <input type="date" class="br-date" value="${d.date || ""}" min="2021-12-01" max="${d.latest || ""}" title="選一天">
    <button data-nav="next" title="下一個交易日（→）" ${d.next ? "" : "disabled"}>›</button>
    <button data-nav="today" class="${latest ? "on" : ""}" title="回到最新">今天</button>
    <span class="br-when ${latest ? "k" : "br-picked"}">${latest ? "最新" : d.start !== d.date ? "區間" : "點選日"}：${lbl}</span></div>
    <div class="k br-tip">在K線上點一根看那天；按住 Shift 再點一根＝區間；←→ 換日</div>`;
}

function brSumHtml(d){
  const sb = d.buy.reduce((a, r) => a + r.net, 0), ss = d.sell.reduce((a, r) => a + r.net, 0), net = sb + ss;
  const pc = d.vol ? net / d.vol * 100 : null;
  const sn = (v, nd = 0) => v == null ? "–" : `<span class="${cls(v)}">${v > 0 ? "+" : ""}${nd ? fmt(v, nd) : Math.round(v).toLocaleString()}</span>`;
  const big = pc != null && Math.abs(pc) >= 10;
  const tag = net >= 0 ? (big ? "大買" : "買超") : (big ? "大賣" : "賣超");
  const one = d.days > 1 ? `${d.days}日` : "1日";
  return `<div class="br-sum2"><table class="br-sumt">
    <tr><td>區間成交量</td><td>${d.vol != null ? d.vol.toLocaleString() + " 張" : "–"}</td></tr>
    <tr><td>買超前15名合計</td><td class="up">${Math.round(sb).toLocaleString()} 張</td></tr>
    <tr><td>賣超前15名合計</td><td class="down">${Math.round(Math.abs(ss)).toLocaleString()} 張</td></tr>
    <tr><td title="買超前15合計 − 賣超前15合計">${one}籌碼集中</td><td>${sn(net)} 張</td></tr>
    <tr><td title="籌碼集中 ÷ 區間成交量">${one}籌碼集中(%)</td><td>${sn(pc, 2)}${pc != null ? "%" : ""}</td></tr>
    <tr><td title="往前 20 個交易日的區間前15大買超−賣超 ÷ 20 日成交量">20日籌碼集中(%)</td><td>${sn(d.c20, 2)}${d.c20 != null ? "%" : ""}</td></tr>
    <tr><td title="區間成交量 ÷ 發行股數">區間周轉率</td><td>${d.turnover != null ? fmt(d.turnover, 2) + "%" : "–"}</td></tr>
    <tr><td>平均買超／賣超成本</td><td>${d.cost_b ? fmt(d.cost_b) : "–"}／${d.cost_s ? fmt(d.cost_s) : "–"}</td></tr>
  </table><div class="br-big ${net >= 0 ? "up-bd" : "down-bd"}"><div class="k">${d.days > 1 ? "區間" : brMD(d.date)} 主力動向</div>
    <b class="${net >= 0 ? "up" : "down"}">${tag}</b><b class="${net >= 0 ? "up" : "down"}">${Math.round(Math.abs(net)).toLocaleString()} 張</b></div></div>`;
}

function brRenderBox(b, d, code, name){
  const el = b.el;
  const bind = () => {
    el.querySelectorAll("[data-nav]").forEach(x => x.onclick = () => brNav(x.dataset.nav));
    const di = el.querySelector(".br-date"); if (di) di.onchange = () => brNav("date", di.value);
    const ks = el.querySelector(".br-kdays"); if (ks) ks.onchange = () => brSetDays(ks.value);
  };
  if (d.error) {
    el.innerHTML = (d.date ? brNavHtml(d, b.kf) : "") + `<div class="k" style="margin-top:6px">${d.error}</div>`;
    return bind();
  }
  const tb = (rows, buy) => `<table class="lu-t br-t"><tr><th>${buy ? "買超" : "賣超"}券商</th><th>${buy ? "買超" : "賣超"}</th><th>買進</th><th>賣出</th><th>佔比</th></tr>
    ${rows.map((r, i) => `<tr class="br-row" data-i="${buy ? "B" : "S"}${i}" title="點一下看 ${r.branch} 在 ${name} 的每日買賣超">
      <td>${r.dt ? "🎯" : ""}${r.branch}</td><td class="${buy ? "up" : "down"}"><b>${Math.abs(r.net).toLocaleString()}</b></td>
      <td>${r.buy.toLocaleString()}</td><td>${r.sell.toLocaleString()}</td><td class="k">${r.pct}</td></tr>`).join("")}</table>`;
  el.innerHTML = `<div class="br-main">${brNavHtml(d, b.kf)}
    <div class="br-title"><b>${code} ${name}</b> <span class="k">單位：張｜🎯＝隔日沖分點</span></div>
    ${brSumHtml(d)}
    ${brInstHtml(d.inst, d.date)}
    ${tb(d.buy, true)}<div style="height:8px"></div>${tb(d.sell, false)}
    <div class="k" style="margin-top:6px">點任一分點，可以看他在這檔股票最近一年的每日買賣超。資料：富邦 e 點通，每天約傍晚更新，最早到 2021 年底。</div></div>`;
  bind();
  if (d.inst && d.inst.end) brInstBind(el, code, d.inst.end);
  el.querySelectorAll(".br-row").forEach(tr => tr.onclick = () => {
    const k = tr.dataset.i, r = (k[0] === "B" ? d.buy : d.sell)[+k.slice(1)];
    brOpen(code, name, r);
  });
}

// 三大法人買賣超（張）：外資(含外資自營)、投信、自營(避險)、自營(自行)
function brInstHtml(I, brDate){
  if (!I) return "";
  if (!I.days || !I.days.length) return `<div class="k br-inst-none">三大法人：資料庫沒有這檔的法人資料</div>`;
  const v = n => `<td class="${cls(n)}"><b>${n > 0 ? "+" : ""}${n.toLocaleString()}</b></td>`;
  const row = (t, x, c) => `<tr${c ? ` class="${c}"` : ""}><td>${t}</td>${INST_W.map(([k]) => v(x[k]).replace("<td ", `<td data-w="${k}" `)).join("")}</tr>`;
  const md = s => s.slice(5).replace("-", "/");
  const many = I.days.length > 1;
  const body = many
    ? (I.days.length <= 10 ? I.days.slice().reverse().map(x => row(md(x.date), x)).join("") : "") + row("合計", I.sum, "br-inst-sum")
    : row(md(I.end), I.days[0]);
  const late = I.end !== brDate ? `<span class="down">（${md(brDate)} 法人尚未公布，顯示 ${md(I.end)}）</span>` : "";
  return `<div class="br-inst"><div class="k" style="margin-bottom:2px">三大法人買賣超｜單位：張${late}</div>
    <table class="lu-t br-t br-inst-t"><tr><th>日期</th>${INST_W.map(([k, t]) => `<th data-w="${k}" title="點一下看${t}近20天買賣超">${t} ▾</th>`).join("")}</tr>${body}</table>
    <div class="br-inst-box"></div></div>`;
}

const INST_W = [["fi", "外資"], ["it", "投信"], ["dh", "自營避險"], ["dp", "自營"], ["tot", "合計"]];
let BR_INST_W = null;
// 點三大法人表的欄位：下方展開該法人近 20 天每日買賣超（到點選的那天為止）
function brInstBind(root, code, end){
  BR_INST_W = null;
  root.querySelectorAll(".br-inst-t [data-w]").forEach(el => el.onclick = () => {
    const w = el.dataset.w, box = root.querySelector(".br-inst-box");
    if (BR_INST_W === w) { BR_INST_W = null; box.innerHTML = ""; brInstMark(root); return; }
    BR_INST_W = w; brInstMark(root); brInstHist(box, code, w, end);
  });
}
function brInstMark(root){
  root.querySelectorAll(".br-inst-t [data-w]").forEach(el => el.classList.toggle("on", el.dataset.w === BR_INST_W));
}
async function brInstHist(box, code, w, end){
  const t = INST_W.find(x => x[0] === w)[1];
  box.innerHTML = `<div class="k">查詢 ${t} 近20天…</div>`;
  let d;
  try { d = await api(`/api/inst/${code}?n=20&end=${end}`); } catch(e) { d = {error: "查詢失敗"}; }
  if (BR_INST_W !== w || !box.isConnected) return;
  if (d.error || !d.days || !d.days.length) { box.innerHTML = `<div class="k">${d.error || "沒有法人資料"}</div>`; return; }
  const days = d.days, mx = Math.max(1, ...days.map(x => Math.abs(x[w])));
  let cum = 0; const cums = days.map(x => cum += x[w]);
  let streak = 0; const sg = Math.sign(days[days.length - 1][w]);
  for (let i = days.length - 1; i >= 0 && sg && Math.sign(days[i][w]) === sg; i--) streak++;
  const buyN = days.filter(x => x[w] > 0).length;
  const sn = n => `${n > 0 ? "+" : ""}${n.toLocaleString()}`;
  const rows = days.map((x, i) => ({x, c: cums[i]})).reverse().map(({x, c}) => {
    const n = x[w], pct = Math.abs(n) / mx * 50;
    const bar = n >= 0 ? `<span class="bi-bar up-bg" style="left:50%;width:${pct}%"></span>` : `<span class="bi-bar down-bg" style="right:50%;width:${pct}%"></span>`;
    return `<tr><td>${x.date.slice(5).replace("-", "/")}</td><td>${x.close != null ? fmt(x.close) : "–"}</td><td class="${cls(n)}"><b>${sn(n)}</b></td>
      <td class="bi-cell"><span class="bi-mid"></span>${bar}</td><td class="${cls(c)}">${sn(c)}</td></tr>`;
  }).join("");
  box.innerHTML = `<div class="br-inst-hist"><div class="br-title"><b>${t}</b> <span class="k">近 ${days.length} 個交易日｜單位：張</span></div>
    <div class="k" style="margin-bottom:4px">合計 <b class="${cls(cums[cums.length - 1])}">${sn(cums[cums.length - 1])}</b>｜買超 ${buyN} 天、賣超 ${days.length - buyN} 天｜${sg ? `目前連${sg > 0 ? "買" : "賣"} ${streak} 天` : ""}</div>
    <table class="lu-t br-t"><tr><th>日期</th><th>收盤</th><th>買賣超</th><th style="width:38%"></th><th>累計</th></tr>${rows}</table></div>`;
}

async function brOpen(code, name, r){
  brCur = {code, name, r};
  $("brDlgTitle").innerHTML = `${r.branch} 對 ${name}（${code}） 主力進出`;
  $("brYears").innerHTML = [[0.25, "3月"], [0.5, "半年"], [1, "1年"], [2, "2年"], [3, "3年"]]
    .map(([y, n]) => `<button data-y="${y}" class="${y === brYear ? "on" : ""}">${n}</button>`).join("");
  document.querySelectorAll("#brYears button").forEach(b => b.onclick = () => { brYear = +b.dataset.y; brOpen(code, name, r); });
  $("brDlgClose").onclick = () => $("dlgBr").close();
  if (!$("dlgBr").open) $("dlgBr").showModal();
  $("brDlgSum").innerHTML = `<span class="k">查詢中…</span>`;
  let h;
  try { h = await api(`/api/broker/${code}/hist?b=${encodeURIComponent(r.bid)}&bhid=${encodeURIComponent(r.bhid)}&years=${brYear}`); } catch(e) { h = {error: "查詢失敗"}; }
  if (brCur.r !== r) return;
  if (h.error) { $("brDlgSum").innerHTML = `<span class="k">${h.error}</span>`; return; }
  brRender(h);
}

function brRender(h){
  const rows = h.rows;   // [日期, 收盤, 買進, 賣出, 買賣超, 累計, 均價估算]
  const per = n => {     // 最近 n 天統計
    const x = rows.slice(-n), net = x.reduce((a, r) => a + r[4], 0);
    const buy = x.reduce((a, r) => a + r[2], 0), sell = x.reduce((a, r) => a + r[3], 0);
    const cost = net ? x.reduce((a, r) => a + r[4] * r[6], 0) / net : null;
    return {net, buy, sell, cost};
  };
  const card = (t, p) => `<div class="mcard"><span class="k">${t}</span><b class="${cls(p.net)}">${p.net > 0 ? "+" : ""}${Math.round(p.net).toLocaleString()} 張</b>
    <span class="k">買 ${Math.round(p.buy).toLocaleString()}／賣 ${Math.round(p.sell).toLocaleString()}${p.cost && p.cost > 0 ? `｜成本約 ${fmt(p.cost)}` : ""}</span></div>`;
  const last = rows[rows.length - 1];
  $("brDlgSum").innerHTML = `<div class="ch-cards">${card("最近 1 日", per(1))}${card("近 5 日", per(5))}${card("近 20 日", per(20))}${card("整段期間", per(rows.length))}</div>
    <div class="k">最後資料日 ${last ? last[0] : "–"}｜股價 ${last ? fmt(last[1]) : "–"}｜成本＝買賣超張數 × 當天均價（(高+低+2×收)/4）估算</div>`;
  const el = $("brChart");
  if (BR_CHART) { try { BR_CHART.remove(); } catch(e) {} }
  const ch = BR_CHART = LW.createChart(el, {autoSize: true, layout: {background: {color: "#1e222d"}, textColor: "#d1d4dc", panes: {separatorColor: "#2a2e39"}},
    grid: {vertLines: {color: "#262b38"}, horzLines: {color: "#262b38"}}, rightPriceScale: {borderColor: "#2a2e39"},
    timeScale: {borderColor: "#2a2e39", rightOffset: 2}, crosshair: {mode: 0}, localization: TW_LOCALE});
  const px = ch.addSeries(LW.LineSeries, {color: "#ffd600", lineWidth: 2, priceLineVisible: false});
  px.setData(rows.filter(r => r[1] != null).map(r => ({time: r[0], value: r[1]})));
  const net = ch.addSeries(LW.HistogramSeries, {priceLineVisible: false}, 1);
  net.setData(rows.map(r => ({time: r[0], value: r[4], color: r[4] >= 0 ? "#f23645" : "#089981"})));
  const cum = ch.addSeries(LW.LineSeries, {color: "#4fc3f7", lineWidth: 1, priceLineVisible: false, priceScaleId: "cum"}, 1);
  cum.setData(rows.map(r => ({time: r[0], value: r[5]})));
  try { const pn = ch.panes(); [62, 38].forEach((f, i) => pn[i].setStretchFactor(f)); } catch(e) {}
  ch.timeScale().fitContent();
  $("brDlgTable").innerHTML = `<table class="lu-t"><tr><th>日期</th><th>收盤</th><th>買進(張)</th><th>賣出(張)</th><th>買賣總額</th><th>買賣超(張)</th><th>期間累計</th></tr>
    ${rows.slice().reverse().filter(r => r[2] || r[3]).map(r => `<tr><td>${r[0]}</td><td>${fmt(r[1])}</td><td>${r[2].toLocaleString()}</td><td>${r[3].toLocaleString()}</td>
      <td>${(r[2] + r[3]).toLocaleString()}</td><td class="${cls(r[4])}"><b>${r[4] > 0 ? "+" : ""}${r[4].toLocaleString()}</b></td><td class="${cls(r[5])}">${Math.round(r[5]).toLocaleString()}</td></tr>`).join("")}</table>
    <div class="k">圖：黃線＝股價；下方柱子＝每日買賣超（紅買綠賣）、藍線＝期間累計買賣超</div>`;
}
