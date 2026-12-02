// ---------- 全螢幕寬範圍 K 線（看盤頁、期貨頁、個股K 共用）----------
// kFullOpen({title, key, tf, load: async tf => ({bars, note, unit}), live: () => bars|null})
//   bars：[[時間, 開, 高, 低, 收, 量]]，時間是 "YYYY-MM-DD" 或台北時間當作 UTC 的秒數
//   live(tf, d)：看盤頁每 3 秒拿一次「歷史 d.bars 接上今天」的最新 K 棒（沒有就不更新）
// 畫面：K 棒＋MA5/20/60，下面只有成交量；可以切 5分/60分/日/週/月，顯示根數 200/500/1000/全部
const KF_TFS = [["5", "5分"], ["60", "60分"], ["D", "日"], ["W", "週"], ["M", "月"]];
const KF_NS = [[200, "200根"], [500, "500根"], [1000, "1000根"], [-1, "全部"]];
const KF_MAS = [[5, "#ff9800"], [20, "#e91e63"], [60, "#00bcd4"]];
const KF_BB = {n: 20, k: 2, color: "#9c7cff"};   // 布林軌道：20 根、2 倍標準差（中軌就是 MA20）
let KF = null;

// 台股盤中（週一～五 08:59～13:36，用這台電腦的時間）：個股K、全螢幕K 盤中才每幾秒更新
// 台指期 TX／TXD：日盤 08:45～13:45，TX 再加夜盤 15:00～隔天 05:00
function twLiveSession(code){
  const n = new Date(), hm = n.getHours() * 100 + n.getMinutes(), wd = n.getDay();
  if (code === "TX" || code === "TXD") {
    const day = wd >= 1 && wd <= 5 && hm >= 844 && hm <= 1346;
    const night = (wd >= 1 && wd <= 5 && hm >= 1500) || (wd >= 2 && wd <= 6 && hm <= 501);
    return day || (code === "TX" && night);
  }
  return wd >= 1 && wd <= 5 && hm >= 859 && hm <= 1336;
}
const twLiveCode = code => /^\d/.test(code || "") || code === "TX" || code === "TXD";
// 個股的 kFullOpen 參數（個股K 的 ⛶、全螢幕上方換股都用這個）
// 盤中：每 3 秒問一次，後端 /api/stock/{code}/live 回最後 3 根（群益優先、沒登入用證交所 MIS），接到目前的 K 棒後面
function kfStockOpts(code, name, tf){
  let busy = false, got = null;
  return {key: code, br: /^\d/.test(code) ? code : null, title: name ? `${name}(${code})` : code, tf,
    load: async tf => { const c = await api(`/api/stock/${code}?tf=${tf}&n=-1`); return {bars: c.bars || [], error: c.error, unit: c.vol_unit || "張"}; },
    live: twLiveCode(code) ? (tf, d) => {
      if (!twLiveSession(code)) return null;
      if (!busy) { busy = true; api(`/api/stock/${code}/live?tf=${tf}`).then(j => { got = {tf, j}; }).catch(() => {}).finally(() => { busy = false; }); }
      if (!got || got.tf !== tf || !got.j.bars || !got.j.bars.length) return null;
      const nb = got.j.bars, first = nb[0][0]; got = null;
      const cur = d.bars || [], L = cur[cur.length - 1];
      if (L && nb.every(b => cur.some(x => x[0] === b[0] && x.every((v, k) => v === b[k])))) return null;   // 沒變
      d.bars = [...cur.filter(b => b[0] < first), ...nb];
      return d.bars;
    } : null};
}

function kFullOpen(o){
  kFullClose();
  const box = document.createElement("div");
  box.className = "kf";
  box.innerHTML = `<div class="kf-head"><b class="kf-title"></b><span class="kf-sw"><input class="kf-q" placeholder="換股：代號／名稱" title="輸入代號或名稱，Enter 換成第一個（↑↓ 選）"><div class="kf-sugg"></div></span><span class="kf-tf"></span><span class="kf-n"></span>
    <button class="kf-brbtn" title="右邊顯示主力進出：在K線上點一根看那天的分點前15，Shift＋點＝區間，←→ 換日">🏦 主力進出</button><button class="kf-bb" title="布林軌道：20 根均線 ± 2 倍標準差（開關會記住）">〰 布林</button><button class="kf-mir" title="鏡像翻轉：價格軸上下顛倒、K 棒紅綠對調，多頭走勢看起來就像空頭（再按一次恢復）">⇅ 鏡像翻轉</button><span class="kf-note k"></span><button class="kf-x" title="關閉（Esc）">✕ 關閉</button></div>
    <div class="kf-lg"></div><div class="kf-body"><div class="kf-tools"></div><div class="kf-chart"></div><div class="kf-br"></div></div>`;
  document.body.appendChild(box);
  const st = KF = {o, box, tf: KF_TFS.some(x => x[0] === o.tf) ? o.tf : "D", n: (() => { try { return +localStorage.getItem("kfN") || 500; } catch(e) { return 500; } })(), chart: null, seq: 0};
  box.querySelector(".kf-title").textContent = o.title || "";
  box.querySelector(".kf-x").onclick = kFullClose;
  box.querySelector(".kf-mir").onclick = () => { st.mirror = !st.mirror; kfMirror(); };
  st.bbOn = lsGet("kfBB", "0") === "1";
  box.querySelector(".kf-bb").onclick = () => { st.bbOn = !st.bbOn; lsSet("kfBB", st.bbOn ? "1" : "0"); kfBB(); };
  box.querySelector(".kf-bb").classList.toggle("on", st.bbOn);
  // 主力進出面板（只有個股）：開關記住，打開時跟右側面板一樣用 broker.js 畫
  st.brBox = box.querySelector(".kf-br");
  const bb = box.querySelector(".kf-brbtn");
  bb.onclick = () => kfBrToggle(!st.brOn);
  if (o.br) kfBrToggle(lsGet("kfBr", "0") === "1", true); else bb.style.display = "none";
  kfSwInit();
  st.onKey = e => {
    if (e.target.closest && e.target.closest("input,textarea,select")) return;
    if (e.key === "Escape") { if (!kdEsc()) kFullClose(); }
    else if ((e.ctrlKey || e.metaKey) && (e.key === "z" || e.key === "Z")) { e.preventDefault(); kdUndo(); }
  };
  document.addEventListener("keydown", st.onKey);
  // 盡量用真正的全螢幕（瀏覽器不給就只蓋滿視窗）；離開全螢幕時一起關掉
  try { box.requestFullscreen && box.requestFullscreen().catch(() => {}); } catch(e) {}
  // 全螢幕時按 Esc 瀏覽器會先離開全螢幕：正在畫圖就只取消工具、留在視窗裡，沒在畫才一起關掉
  st.onFs = () => { if (!document.fullscreenElement && KF === st && st.wasFs && !kdEsc()) kFullClose(); if (document.fullscreenElement) st.wasFs = true; };
  document.addEventListener("fullscreenchange", st.onFs);
  kdInit(); kfBar(); kfLoad();
}
function kfBrToggle(on, init){
  const st = KF; if (!st || !st.o.br) return;
  st.brOn = !!on;
  if (!init) lsSet("kfBr", on ? "1" : "0");
  st.box.querySelector(".kf-brbtn").classList.toggle("on", st.brOn);
  st.brBox.style.display = st.brOn ? "" : "none";
  if (st.brOn && typeof brShow === "function") brShow();
}
function kFullClose(){
  const st = KF;
  if (!st) return;
  KF = null;
  clearInterval(st.timer); cancelAnimationFrame(st.raf);
  document.removeEventListener("keydown", st.onKey);
  document.removeEventListener("fullscreenchange", st.onFs);
  if (st.chart) st.chart.remove();
  st.box.remove();
  if (document.fullscreenElement) try { document.exitFullscreen(); } catch(e) {}
  // 在全螢幕換過股：右側主力進出面板回到原本那檔
  if (st.prevStock !== undefined && window.CUR_PAGE !== "strategy") {
    window.CUR_STOCK = st.prevStock;
    if (window.brOnStock && window.CUR_STOCK) brOnStock();
  }
}
// ---------- 全螢幕上方換股 ----------
function kfSwInit(){
  const st = KF, q = st.box.querySelector(".kf-q"), sg = st.box.querySelector(".kf-sugg");
  let idx = -1, timer = 0;
  const hide = () => { sg.style.display = "none"; };
  const items = () => [...sg.querySelectorAll("[data-c]")];
  const go = el => { q.value = ""; hide(); q.blur(); kfSwitch(el.dataset.c, el.dataset.n); };
  q.oninput = () => {
    clearTimeout(timer);
    const v = q.value.trim();
    if (!v) return hide();
    timer = setTimeout(async () => {
      let res = [];
      try { res = await api(`/api/search?q=${encodeURIComponent(v)}`); } catch(e) {}
      if (KF !== st || q.value.trim() !== v) return;
      idx = res.length ? 0 : -1;
      sg.innerHTML = res.map((s, i) => `<div data-c="${s.code}" data-n="${s.name}" class="${i ? "" : "on"}">${s.code} ${s.name} <span class="k">${s.market || ""}</span></div>`).join("") ||
        `<div class="k">查無股票</div>`;
      sg.style.display = "block";
      items().forEach(el => el.onmousedown = e => { e.preventDefault(); go(el); });
    }, 150);
  };
  q.onkeydown = e => {
    const it = items();
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault(); if (!it.length) return;
      idx = (idx + (e.key === "ArrowDown" ? 1 : -1) + it.length) % it.length;
      it.forEach((el, i) => el.classList.toggle("on", i === idx));
    } else if (e.key === "Enter") { if (it[idx]) go(it[idx]); }
    else if (e.key === "Escape") { e.stopPropagation(); q.value = ""; hide(); q.blur(); }
  };
  q.onblur = () => setTimeout(hide, 150);
}
// 換成另一檔：週期、根數、鏡像、布林、主力進出開關都不變；畫的線讀新那檔自己的
function kfSwitch(code, name){
  const st = KF; if (!st || !code) return;
  st.o = kfStockOpts(code, name, st.tf);
  st.box.querySelector(".kf-title").textContent = st.o.title;
  const bb = st.box.querySelector(".kf-brbtn");
  bb.style.display = st.o.br ? "" : "none";
  if (st.prevStock === undefined) st.prevStock = window.CUR_STOCK || null;
  if (window.CUR_PAGE === "strategy" && typeof select === "function") select(code);   // 主頁也跟著換到這檔
  window.CUR_STOCK = {code, r: {code, name}, page: window.CUR_STOCK ? window.CUR_STOCK.page : ""};
  if (typeof BR_SEL !== "undefined") BR_SEL = null;
  st.brBox.style.display = st.brOn && st.o.br ? "" : "none";
  if (st.brOn && st.o.br && typeof brShow === "function") brShow();
  kfLoad();
}
function kfBar(){
  const st = KF, b = st.box;
  b.querySelector(".kf-tf").innerHTML = KF_TFS.map(([k, l]) => `<button data-tf="${k}" class="${k === st.tf ? "on" : ""}">${l}</button>`).join("");
  b.querySelector(".kf-n").innerHTML = KF_NS.map(([k, l]) => `<button data-n="${k}" class="${k === st.n ? "on" : ""}">${l}</button>`).join("");
  b.querySelectorAll(".kf-tf button").forEach(x => x.onclick = () => { st.tf = x.dataset.tf; kfBar(); kfLoad(); });
  b.querySelectorAll(".kf-n button").forEach(x => x.onclick = () => {
    st.n = +x.dataset.n; try { localStorage.setItem("kfN", st.n); } catch(e) {}
    kfBar(); kfFit();
  });
}
function kfFit(){
  const st = KF;
  if (!st || !st.chart || !st.bars) return;
  const L = st.bars.length, ts = st.chart.timeScale();
  if (st.n < 0 || L <= st.n) ts.fitContent();
  else ts.setVisibleLogicalRange({from: L - st.n, to: L + 3});
}
async function kfLoad(){
  const st = KF, seq = ++st.seq, tf = st.tf;
  clearInterval(st.timer);
  const lg = st.box.querySelector(".kf-lg"), note = st.box.querySelector(".kf-note");
  lg.innerHTML = `<span class="k">載入${KF_TFS.find(x => x[0] === tf)[1]}K中…</span>`; note.textContent = "";
  let d;
  try { d = await st.o.load(tf); } catch(e) { d = {bars: [], error: String(e)}; }
  if (KF !== st || seq !== st.seq) return;
  if (st.chart) { st.chart.remove(); st.chart = null; }
  note.textContent = d.error || d.note || "";
  if (!d.bars || !d.bars.length) { lg.innerHTML = `<span class="err">${d.error || "沒有資料"}</span>`; return; }
  kfDraw(d.bars, tf, d.unit || "");
  if (st.o.live) st.timer = setInterval(() => {
    if (KF !== st || seq !== st.seq) return clearInterval(st.timer);
    const nb = st.o.live(tf, d);
    if (nb && nb.length) kfSet(nb);
  }, 3000);
}
function kfDraw(bars, tf, unit){
  const st = KF, el = st.box.querySelector(".kf-chart"), lg = st.box.querySelector(".kf-lg");
  const intra = tf === "5" || tf === "60";
  const chart = st.chart = LW.createChart(el, {autoSize: true,
    layout: {background: {color: "#131722"}, textColor: "#d1d4dc", attributionLogo: false,
             panes: {separatorColor: "#2a2e39", separatorHoverColor: "rgba(41,98,255,.55)", enableResize: true}},
    grid: {vertLines: {color: "#1e222d"}, horzLines: {color: "#1e222d"}},
    rightPriceScale: {borderColor: "#2a2e39"},
    timeScale: {borderColor: "#2a2e39", rightOffset: 3, minBarSpacing: 0.05, timeVisible: intra, secondsVisible: false},
    crosshair: {mode: 0}, localization: typeof TW_LOCALE !== "undefined" ? TW_LOCALE : undefined});
  // 主力進出點選的那天／區間塗藍色（K 棒畫在上面）
  st.brSel = null;
  if (st.o.br && !intra) {
    const sel = chart.addSeries(LW.HistogramSeries, {priceScaleId: "brsel", priceLineVisible: false, lastValueVisible: false, color: "rgba(41,98,255,.22)"}, 0);
    chart.priceScale("brsel").applyOptions({scaleMargins: {top: 0, bottom: 0}, visible: false});
    st.brSel = rg => { if (KF === st && st.chart === chart && st.bars) sel.setData(brSelData(st.bars.map(b => b[0]), rg, st.o.br, tf)); };
    chart.subscribeClick(pr => {
      if (!pr.time || typeof brChartClick !== "function" || (st.draw && st.draw.tool !== "ptr")) return;
      brChartClick(st.o.br, pr.time, tf, !!(pr.sourceEvent && pr.sourceEvent.shiftKey) || BR_SHIFT);
    });
  }
  st.candle = chart.addSeries(LW.CandlestickSeries, {upColor: "#f23645", downColor: "#089981", borderUpColor: "#f23645", borderDownColor: "#089981",
    wickUpColor: "#f23645", wickDownColor: "#089981", priceLineVisible: false});
  st.mas = KF_MAS.map(([n, color]) => chart.addSeries(LW.LineSeries, {color, lineWidth: 1, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false}));
  const bbOpt = {color: KF_BB.color, lineWidth: 1, lineStyle: 2, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false, visible: st.bbOn};
  st.bb = [chart.addSeries(LW.LineSeries, bbOpt), chart.addSeries(LW.LineSeries, bbOpt)];
  st.vol = chart.addSeries(LW.HistogramSeries, {priceFormat: {type: "volume"}, priceLineVisible: false, lastValueVisible: false}, 1);
  try { chart.panes()[0].setStretchFactor(80); chart.panes()[1].setStretchFactor(20); } catch(e) {}
  st.unit = unit;
  kfMirror(true);
  kfSet(bars, true);
  const fmtT = t => typeof t === "number" ? new Date(t * 1000).toISOString().slice(0, 16).replace("T", " ") : t;
  const f2 = v => v == null ? "–" : (+v).toFixed(2).replace(/\.?0+$/, "");
  const show = t => {
    const bs = st.bars, i = t == null ? bs.length - 1 : st.idx[t] ?? bs.length - 1, b = bs[i];
    if (!b) return;
    const cc = (b[4] >= b[1]) !== !!st.mirror ? "up" : "down", prev = i > 0 ? bs[i - 1][4] : null;
    const chg = prev ? b[4] - prev : null, pct = prev ? chg / prev * 100 : null;
    lg.innerHTML = `${fmtT(b[0])}　開<span class="${cc}">${f2(b[1])}</span> 高<span class="${cc}">${f2(b[2])}</span> 低<span class="${cc}">${f2(b[3])}</span> 收<span class="${cc}">${f2(b[4])}</span>` +
      (prev == null ? "" : ` 漲跌<span class="${chg >= 0 ? "up" : "down"}">${chg > 0 ? "+" : ""}${f2(chg)} (${pct > 0 ? "+" : ""}${pct.toFixed(2)}%)</span>`) +
      ` 量 ${Math.round(b[5]).toLocaleString()}${st.unit}　` +
      KF_MAS.map(([n, color], k) => `<span style="color:${color}">MA${n} ${f2(st.maV[k][i])}</span>`).join(" ") +
      (st.bbOn ? ` <span style="color:${KF_BB.color}">布林上 ${f2(st.bbV[0][i])} 下 ${f2(st.bbV[1][i])}</span>` : "") +
      `　<span class="k">共 ${bs.length.toLocaleString()} 根（滾輪縮放、拖拉看更早）</span>`;
  };
  st.show = show;
  chart.subscribeCrosshairMove(pr => show(pr.time ?? null));
  show(null);
  st.fitted = false; kdLoad();
  kfFit(); requestAnimationFrame(kfFit);   // 剛建好時的範圍會被第一次排版蓋掉，下一格再設一次
}
// 布林軌道開關
function kfBB(){
  const st = KF; if (!st) return;
  st.box.querySelector(".kf-bb").classList.toggle("on", st.bbOn);
  if (st.bb) st.bb.forEach(se => se.applyOptions({visible: st.bbOn}));
  if (st.show) st.show(null);
}
// 鏡像翻轉：價格軸上下顛倒（invertScale），K 棒、成交量紅綠對調 → 漲的 K 棒畫成往下的綠K，多頭看起來像空頭。
// 價格數字還是真的；畫的線用 priceToCoordinate 換算，會自動跟著翻
function kfMirror(noData){
  const st = KF, m = !!st.mirror;
  st.box.querySelector(".kf-mir").classList.toggle("on", m);
  st.box.classList.toggle("kf-mirrored", m);
  if (!st.chart) return;
  st.chart.priceScale("right").applyOptions({invertScale: m});
  const up = m ? "#089981" : "#f23645", dn = m ? "#f23645" : "#089981";
  st.candle.applyOptions({upColor: up, downColor: dn, borderUpColor: up, borderDownColor: dn, wickUpColor: up, wickDownColor: dn});
  if (!noData && st.bars) kfSet(st.bars);
}
// 換資料（第一次或看盤頁每 3 秒更新今天那根）
function kfSet(bars, first){
  const st = KF;
  st.bars = bars; st.idx = {};
  bars.forEach((b, i) => st.idx[b[0]] = i);
  st.candle.setData(bars.map(([t, o, h, l, c]) => ({time: t, open: o, high: h, low: l, close: c})));
  st.vol.setData(bars.map(([t, o, h, l, c, v]) => ({time: t, value: v, color: (c >= o) !== !!st.mirror ? "rgba(242,54,69,.6)" : "rgba(8,153,129,.6)"})));
  st.maV = KF_MAS.map(([n], k) => {
    const out = []; let s = 0;
    bars.forEach((b, i) => { s += b[4]; if (i >= n) s -= bars[i - n][4]; out.push(i >= n - 1 ? s / n : null); });
    st.mas[k].setData(bars.map((b, i) => out[i] == null ? {time: b[0]} : {time: b[0], value: out[i]}));
    return out;
  });
  // 布林上下軌：最近 20 根收盤的平均 ± 2 倍標準差（母體標準差，和一般看盤軟體一樣）
  const {n: bn, k: bk} = KF_BB;
  st.bbV = [[], []];
  bars.forEach((b, i) => {
    if (i < bn - 1) { st.bbV[0].push(null); st.bbV[1].push(null); return; }
    let s1 = 0, s2 = 0;
    for (let j = i - bn + 1; j <= i; j++) { s1 += bars[j][4]; s2 += bars[j][4] * bars[j][4]; }
    const m = s1 / bn, sd = Math.sqrt(Math.max(0, s2 / bn - m * m));
    st.bbV[0].push(m + bk * sd); st.bbV[1].push(m - bk * sd);
  });
  st.bb.forEach((se, k) => se.setData(bars.map((b, i) => st.bbV[k][i] == null ? {time: b[0]} : {time: b[0], value: st.bbV[k][i]})));
  if (st.brSel) st.brSel(typeof BR_RANGE !== "undefined" ? BR_RANGE : null);
  if (!first && st.show) st.show(null);
}

// ===== 畫圖工具（參考 XQ 分析工具）=====
// 每一筆圖形的點用 {l: 第幾根 K 棒（可以有小數、可以超過最後一根）, p: 價格} 記，縮放、拖拉都會跟著 K 線走；
// 存在瀏覽器：同一檔、同一個週期一份（kfDraw|代號|週期），點換成「K 棒時間＋偏移」才不怕資料長度變了
const KD_TOOLS = [
  ["ptr", "⬉", "指標", "一般的游標：可以拖拉、縮放 K 線"],
  ["trend", "╱", "趨勢線", "點兩下：從第一點穿過第二點一直往右延伸"],
  ["seg", "⟋", "線段", "點兩下：兩點之間的線段"],
  ["vline", "│", "垂直線", "點一下"],
  ["hline", "─", "水平線", "點一下：右邊標價格"],
  ["par", "⫽", "平行線", "先點兩下畫一條線，第三下決定另一條平行線的位置"],
  ["fib", "Φ", "黃金分割", "點兩下（起點→終點）：0.236、0.382、0.5、0.618、0.786"],
  ["up", "⬆", "向上箭頭", "點一下"],
  ["down", "⬇", "向下箭頭", "點一下"],
  ["rect", "▭", "矩形", "點兩下：對角"],
  ["circle", "◯", "圓形", "點兩下：外框的對角"],
  ["note", "✎", "註解", "點一下，輸入文字"],
  ["pen", "✐", "自由畫筆", "按住滑鼠左鍵隨意畫"],
  ["eraser", "⌫", "橡皮擦", "點一下或拖過去，碰到的圖形就刪掉"],
];
const KD_NPTS = {trend: 2, seg: 2, vline: 1, hline: 1, par: 3, fib: 2, up: 1, down: 1, rect: 2, circle: 2, note: 1};
const KD_COLORS = ["#ffeb3b", "#ff5252", "#00e676", "#40c4ff", "#e040fb", "#ffffff"];
const KD_FIB = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1];

function kdInit(){
  const st = KF, d = st.draw = {tool: "ptr", shapes: [], hist: [], pend: null, mouse: null,
    color: (() => { try { return localStorage.getItem("kdColor") || KD_COLORS[0]; } catch(e) { return KD_COLORS[0]; } })()};
  const cv = d.cv = document.createElement("canvas");
  cv.className = "kd-cv";
  st.box.querySelector(".kf-chart").appendChild(cv);
  kdTools();
  cv.addEventListener("pointerdown", kdDown);
  cv.addEventListener("pointermove", kdMove);
  cv.addEventListener("pointerup", kdUp);
  cv.addEventListener("pointerleave", () => { d.mouse = null; });
  cv.addEventListener("wheel", e => { e.preventDefault(); kdSetTool("ptr"); }, {passive: false});   // 畫圖中滾輪：回到指標，下一下就能縮放
  const loop = () => { if (KF !== st) return; kdRender(); st.raf = requestAnimationFrame(loop); };
  st.raf = requestAnimationFrame(loop);
}
function kdTools(){
  const d = KF.draw, box = KF.box.querySelector(".kf-tools");
  box.innerHTML = KD_TOOLS.map(([k, ic, nm, tip]) => `<button data-kt="${k}" class="${d.tool === k ? "on" : ""}" title="${nm}：${tip}"><i>${ic}</i>${nm}</button>`).join("") +
    `<div class="kd-sep"></div>` +
    `<button data-ka="undo" title="返回上一步（Ctrl+Z）"><i>↶</i>返回</button>` +
    `<button data-ka="clear" title="清除這個週期所有畫的線（可以按返回救回來）"><i>✖</i>清除全部</button>` +
    `<div class="kd-sep"></div><div class="kd-colors">` +
    KD_COLORS.map(c => `<span data-kc="${c}" class="${c === d.color ? "on" : ""}" style="background:${c}" title="顏色"></span>`).join("") + `</div>`;
  box.querySelectorAll("[data-kt]").forEach(b => b.onclick = () => kdSetTool(b.dataset.kt));
  box.querySelector('[data-ka="undo"]').onclick = kdUndo;
  box.querySelector('[data-ka="clear"]').onclick = () => { if (!d.shapes.length && !(d.hidden || []).length) return; kdPush(); d.shapes = []; d.hidden = []; kdSave(); };
  box.querySelectorAll("[data-kc]").forEach(b => b.onclick = () => {
    d.color = b.dataset.kc; try { localStorage.setItem("kdColor", d.color); } catch(e) {}
    kdTools();
  });
  box.querySelector('[data-ka="undo"]').disabled = !d.hist.length;
}
function kdSetTool(t){
  const d = KF && KF.draw; if (!d) return;
  d.tool = t; d.pend = null;
  d.cv.style.pointerEvents = t === "ptr" ? "none" : "auto";
  d.cv.style.cursor = t === "ptr" ? "" : "crosshair";
  kdTools();
}
// Esc：正在畫一半 → 取消這筆；拿著工具 → 回到指標；都沒有 → 回傳 false（讓視窗關掉）
function kdEsc(){
  const d = KF && KF.draw; if (!d) return false;
  if (d.pend) { d.pend = null; return true; }
  if (d.tool !== "ptr") { kdSetTool("ptr"); return true; }
  return false;
}
function kdPush(){
  const d = KF.draw;
  d.hist.push(JSON.stringify(d.shapes));
  if (d.hist.length > 200) d.hist.shift();
  kdTools();
}
function kdUndo(){
  const d = KF && KF.draw; if (!d) return;
  if (d.pend) { d.pend = null; return; }
  if (!d.hist.length) return;
  d.shapes = JSON.parse(d.hist.pop());
  kdSave(); kdTools();
}
function kdAdd(s){ const d = KF.draw; kdPush(); d.shapes.push(s); kdSave(); }

// 存讀：點 → {t: K棒時間, d: 偏移, p}
// 存在選股王後端 data/kdraw.json（換瀏覽器、清快取都還在），localStorage 留一份備份；
// 對不到目前 K 棒的圖形（例如 5 分K 已經捲出範圍）先藏起來、存檔時原封不動留著，不會被洗掉
const kdId = () => KF.o.key || KF.o.title;
const kdKey = () => `kfDraw|${kdId()}|${KF.tf}`;
function kdSave(){
  const st = KF, bs = st.bars, d = st.draw; if (!bs || !bs.length || !d.loaded) return;
  const enc = pt => { const i = Math.max(0, Math.min(bs.length - 1, Math.round(pt.l))); return {t: bs[i][0], d: +(pt.l - i).toFixed(3), p: pt.p}; };
  const out = d.shapes.map(s => ({...s, pts: s.pts.map(enc)})).concat(d.hidden || []);
  try { if (out.length) localStorage.setItem(kdKey(), JSON.stringify(out)); else localStorage.removeItem(kdKey()); } catch(e) {}
  fetch("/api/kdraw", {method: "POST", headers: {"Content-Type": "application/json"}, keepalive: true,
    body: JSON.stringify({key: kdId(), tf: st.tf, shapes: out})}).catch(() => {});
}
// K 棒時間 → 第幾根：剛好有就用；沒有（資料長度變了、盤中那根還沒收）就找最接近的前一根；比第一根還早 → null（藏起來）
function kdIdx(t){
  const st = KF, bs = st.bars;
  if (st.idx[t] != null) return st.idx[t];
  if (!bs.length || t < bs[0][0]) return null;
  let lo = 0, hi = bs.length - 1;
  while (lo < hi) { const m = (lo + hi + 1) >> 1; if (bs[m][0] <= t) lo = m; else hi = m - 1; }
  return lo;
}
async function kdLoad(){
  const st = KF, d = st.draw, tf = st.tf, key = kdKey();
  d.pend = null; d.hist = []; d.shapes = []; d.hidden = []; d.loaded = false;
  kdTools();
  let arr = null;
  try { const j = await api(`/api/kdraw?key=${encodeURIComponent(kdId())}`); if (j && !j.error) arr = j[tf] || []; } catch(e) {}
  if (KF !== st || kdKey() !== key || st.draw !== d || !st.bars) return;
  let local = [];
  try { local = JSON.parse(localStorage.getItem(key) || "[]"); } catch(e) {}
  const migrate = (arr == null || !arr.length) && local.length;   // 舊版只存在瀏覽器的 → 搬到後端
  if (arr == null || migrate) arr = local;
  const drawn = d.shapes;                                           // 讀檔中已經先畫的，接在後面
  d.shapes = [];
  arr.forEach(s => {
    const pts = s.pts.map(q => { const i = kdIdx(q.t); return i == null ? null : {l: i + q.d, p: q.p}; });
    if (pts.every(Boolean)) d.shapes.push({...s, pts}); else d.hidden.push(s);
  });
  d.shapes.push(...drawn);
  d.loaded = true;
  if (migrate || drawn.length) kdSave();
  kdTools();
}

// 滑鼠位置 → 資料座標
function kdPt(e){
  const st = KF, r = st.draw.cv.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
  const l = st.chart.timeScale().coordinateToLogical(x), p = st.candle.coordinateToPrice(y);
  return l == null || p == null ? null : {l, p, x, y};
}
// 平行線：第三點換成「另一條線往上或往下差多少價」
function kdPar(s){
  const [a, b, c] = s.pts, k = b.l === a.l ? 0 : (c.l - a.l) / (b.l - a.l);
  s.dp = c.p - (a.p + (b.p - a.p) * k); s.pts = [a, b];
}
function kdDown(e){
  const st = KF, d = st.draw;
  if (!st.chart || e.button !== 0) return;
  const pt = kdPt(e); if (!pt) return;
  try { d.cv.setPointerCapture(e.pointerId); } catch(err) {}
  if (d.tool === "pen") { d.pend = {type: "pen", color: d.color, pts: [{l: pt.l, p: pt.p}]}; return; }
  if (d.tool === "eraser") { d.erasing = true; d.erased = false; kdErase(pt); return; }
  const n = KD_NPTS[d.tool]; if (!n) return;
  if (!d.pend) d.pend = {type: d.tool, color: d.color, pts: []};
  d.pend.pts.push({l: pt.l, p: pt.p});
  if (d.pend.pts.length < n) return;
  const s = d.pend; d.pend = null;
  if (s.type === "par") kdPar(s);
  if (s.type === "note") {
    const txt = prompt("註解文字：");
    if (!txt) return;
    s.text = txt;
  }
  kdAdd(s);
  kdSetTool("ptr");   // 畫完一筆回到指標（畫筆、橡皮擦會一直拿著）
}
function kdMove(e){
  const d = KF.draw, pt = kdPt(e);
  d.mouse = pt;
  if (!pt) return;
  if (d.tool === "pen" && d.pend && (e.buttons & 1)) d.pend.pts.push({l: pt.l, p: pt.p});
  if (d.tool === "eraser" && d.erasing) kdErase(pt);
}
function kdUp(){
  const d = KF.draw;
  if (d.tool === "pen" && d.pend) { const s = d.pend; d.pend = null; if (s.pts.length > 1) kdAdd(s); }
  d.erasing = false;
}
function kdErase(pt){
  const d = KF.draw;
  for (let i = d.shapes.length - 1; i >= 0; i--) {
    if (!kdHit(d.shapes[i], pt.x, pt.y)) continue;
    if (!d.erased) { kdPush(); d.erased = true; }   // 一次拖拉算一步，按一下返回全部救回
    d.shapes.splice(i, 1); kdSave(); return;
  }
}

// 幾何：把圖形換成畫面上的線段（畫圖、橡皮擦共用）
const kdFmt = v => (Math.abs(v) >= 1000 ? v.toFixed(0) : v.toFixed(2)).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
function kdGeom(s){
  const st = KF, ts = st.chart.timeScale(), W = ts.width(), H = st.chart.panes()[0].getHeight();
  const pts = s.pts.map(q => ({x: ts.logicalToCoordinate(q.l), y: st.candle.priceToCoordinate(q.p)}));
  if (pts.some(q => q.x == null || q.y == null)) return null;
  const g = {segs: [], text: [], path: false};
  const ray = (a, b) => {   // 從 a 穿過 b 一直延伸到邊界
    if (Math.abs(b.x - a.x) < 1e-6) return [a.x, 0, a.x, H];
    const ex = b.x >= a.x ? W : 0;
    return [a.x, a.y, ex, a.y + (b.y - a.y) * (ex - a.x) / (b.x - a.x)];
  };
  const [a, b] = pts;
  switch (s.type) {
    case "seg": g.segs.push([a.x, a.y, b.x, b.y]); break;
    case "trend": g.segs.push(ray(a, b)); break;
    case "vline": g.segs.push([a.x, 0, a.x, H]); break;
    case "hline": g.segs.push([0, a.y, W, a.y]); g.text.push({x: W - 4, y: a.y - 4, s: kdFmt(s.pts[0].p), align: "right"}); break;
    case "par": {
      const y2 = st.candle.priceToCoordinate(s.pts[0].p + s.dp); if (y2 == null) return null;
      const dy = y2 - a.y;
      g.segs.push(ray(a, b), ray({x: a.x, y: a.y + dy}, {x: b.x, y: b.y + dy}));
      break;
    }
    case "fib": {
      const x0 = Math.min(a.x, b.x);
      g.segs.push([a.x, a.y, b.x, b.y]);
      KD_FIB.forEach(r => {
        const p = s.pts[1].p - (s.pts[1].p - s.pts[0].p) * r, y = st.candle.priceToCoordinate(p);
        if (y == null) return;
        g.segs.push([x0, y, W, y]);
        g.text.push({x: x0 + 3, y: y - 3, s: `${r} (${kdFmt(p)})`, align: "left"});
      });
      break;
    }
    case "rect":
      g.segs.push([a.x, a.y, b.x, a.y], [b.x, a.y, b.x, b.y], [b.x, b.y, a.x, b.y], [a.x, b.y, a.x, a.y]);
      g.rect = [a.x, a.y, b.x - a.x, b.y - a.y];
      break;
    case "circle": {
      const cx = (a.x + b.x) / 2, cy = (a.y + b.y) / 2, rx = Math.abs(b.x - a.x) / 2, ry = Math.abs(b.y - a.y) / 2;
      for (let k = 0; k < 64; k++) {
        const t1 = k / 64 * 2 * Math.PI, t2 = (k + 1) / 64 * 2 * Math.PI;
        g.segs.push([cx + rx * Math.cos(t1), cy + ry * Math.sin(t1), cx + rx * Math.cos(t2), cy + ry * Math.sin(t2)]);
      }
      g.path = true;
      break;
    }
    case "up": case "down": {   // 箭頭尖端在點的位置
      const sg = s.type === "up" ? 1 : -1, x = a.x, y = a.y;
      g.fill = [[x, y], [x - 8, y + sg * 10], [x - 3, y + sg * 10], [x - 3, y + sg * 22], [x + 3, y + sg * 22], [x + 3, y + sg * 10], [x + 8, y + sg * 10]];
      g.box = [x - 8, Math.min(y, y + sg * 22), x + 8, Math.max(y, y + sg * 22)];
      break;
    }
    case "note": g.note = {x: a.x, y: a.y, s: s.text || ""}; g.box = [a.x, a.y - 10, a.x + 14 * (s.text || "").length + 10, a.y + 10]; break;
    case "pen": for (let k = 1; k < pts.length; k++) g.segs.push([pts[k - 1].x, pts[k - 1].y, pts[k].x, pts[k].y]); g.path = true; break;
  }
  return g;
}
function kdHit(s, x, y){
  const g = kdGeom(s); if (!g) return false;
  const near = ([x1, y1, x2, y2]) => {
    const dx = x2 - x1, dy = y2 - y1, L = dx * dx + dy * dy, t = L ? Math.max(0, Math.min(1, ((x - x1) * dx + (y - y1) * dy) / L)) : 0;
    return Math.hypot(x - x1 - t * dx, y - y1 - t * dy) < 7;
  };
  if (g.segs.some(near)) return true;
  return !!g.box && x >= g.box[0] - 3 && x <= g.box[2] + 3 && y >= g.box[1] - 3 && y <= g.box[3] + 3;
}
function kdRender(){
  const st = KF, d = st.draw, cv = d.cv;
  const wrap = cv.parentElement, w = wrap.clientWidth, h = wrap.clientHeight, dpr = window.devicePixelRatio || 1;
  if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) {
    cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr); cv.style.width = w + "px"; cv.style.height = h + "px";
  }
  const ctx = cv.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);
  if (!st.chart || !st.candle || !st.bars) return;
  let W, H;
  try { W = st.chart.timeScale().width(); H = st.chart.panes()[0].getHeight(); } catch(e) { return; }
  if (!st.fitted && W > 0) { st.fitted = true; kfFit(); }   // 圖剛建好時還沒排版（寬 0），等真的有寬度再設一次顯示範圍
  ctx.save();
  ctx.beginPath(); ctx.rect(0, 0, W, H); ctx.clip();   // 只畫在 K 線那一格（不蓋到價格軸、成交量）
  const list = [...d.shapes];
  if (d.pend) {   // 畫到一半：用滑鼠位置當下一個點預覽
    const s = {...d.pend, pts: [...d.pend.pts]};
    if (d.mouse && s.type !== "pen") s.pts.push({l: d.mouse.l, p: d.mouse.p});
    if (s.type === "par") { if (s.pts.length === 3) kdPar(s); else s.type = "trend"; }
    if (s.type === "pen" || s.pts.length >= (KD_NPTS[s.type] || 1)) list.push(s);
  }
  ctx.font = "13px 'Microsoft JhengHei', sans-serif";
  for (const s of list) {
    let g; try { g = kdGeom(s); } catch(e) { g = null; }
    if (!g) continue;
    ctx.strokeStyle = ctx.fillStyle = s.color; ctx.lineWidth = s.type === "pen" ? 2 : 1.5; ctx.lineJoin = ctx.lineCap = "round";
    if (g.segs.length) {
      ctx.beginPath();
      g.segs.forEach(([x1, y1, x2, y2], k) => {
        if (!g.path || k === 0) ctx.moveTo(x1, y1);
        ctx.lineTo(x2, y2);
      });
      ctx.stroke();
    }
    if (g.rect) { ctx.globalAlpha = 0.1; ctx.fillRect(...g.rect); ctx.globalAlpha = 1; }
    if (g.fill) { ctx.beginPath(); g.fill.forEach(([x, y], k) => k ? ctx.lineTo(x, y) : ctx.moveTo(x, y)); ctx.closePath(); ctx.fill(); }
    g.text.forEach(t => { ctx.textAlign = t.align; ctx.fillText(t.s, t.x, t.y); });
    if (g.note) {
      const tw = ctx.measureText(g.note.s).width + 10;
      g.box = [g.note.x, g.note.y - 10, g.note.x + tw, g.note.y + 10];
      ctx.globalAlpha = 0.85; ctx.fillStyle = "#1e222d"; ctx.fillRect(g.note.x, g.note.y - 10, tw, 20); ctx.globalAlpha = 1;
      ctx.strokeStyle = s.color; ctx.lineWidth = 1; ctx.strokeRect(g.note.x, g.note.y - 10, tw, 20);
      ctx.fillStyle = s.color; ctx.textAlign = "left"; ctx.fillText(g.note.s, g.note.x + 5, g.note.y + 5);
    }
  }
  ctx.restore();
}
