// ---------- 全螢幕寬範圍 K 線（看盤頁、期貨頁、個股K 共用）----------
// kFullOpen({title, tf, load: async tf => ({bars, note, unit}), live: () => bars|null})
//   bars：[[時間, 開, 高, 低, 收, 量]]，時間是 "YYYY-MM-DD" 或台北時間當作 UTC 的秒數
//   live(tf, d)：看盤頁每 3 秒拿一次「歷史 d.bars 接上今天」的最新 K 棒（沒有就不更新）
// 畫面：K 棒＋MA5/20/60，下面只有成交量；可以切 5分/60分/日/週/月，顯示根數 200/500/1000/全部
const KF_TFS = [["5", "5分"], ["60", "60分"], ["D", "日"], ["W", "週"], ["M", "月"]];
const KF_NS = [[200, "200根"], [500, "500根"], [1000, "1000根"], [-1, "全部"]];
const KF_MAS = [[5, "#ff9800"], [20, "#e91e63"], [60, "#00bcd4"]];
let KF = null;

function kFullOpen(o){
  kFullClose();
  const box = document.createElement("div");
  box.className = "kf";
  box.innerHTML = `<div class="kf-head"><b class="kf-title"></b><span class="kf-tf"></span><span class="kf-n"></span>
    <span class="kf-note k"></span><button class="kf-x" title="關閉（Esc）">✕ 關閉</button></div>
    <div class="kf-lg"></div><div class="kf-chart"></div>`;
  document.body.appendChild(box);
  const st = KF = {o, box, tf: KF_TFS.some(x => x[0] === o.tf) ? o.tf : "D", n: (() => { try { return +localStorage.getItem("kfN") || 500; } catch(e) { return 500; } })(), chart: null, seq: 0};
  box.querySelector(".kf-title").textContent = o.title || "";
  box.querySelector(".kf-x").onclick = kFullClose;
  st.onKey = e => { if (e.key === "Escape") kFullClose(); };
  document.addEventListener("keydown", st.onKey);
  // 盡量用真正的全螢幕（瀏覽器不給就只蓋滿視窗）；離開全螢幕時一起關掉
  try { box.requestFullscreen && box.requestFullscreen().catch(() => {}); } catch(e) {}
  st.onFs = () => { if (!document.fullscreenElement && KF === st && st.wasFs) kFullClose(); if (document.fullscreenElement) st.wasFs = true; };
  document.addEventListener("fullscreenchange", st.onFs);
  kfBar(); kfLoad();
}
function kFullClose(){
  const st = KF;
  if (!st) return;
  KF = null;
  clearInterval(st.timer);
  document.removeEventListener("keydown", st.onKey);
  document.removeEventListener("fullscreenchange", st.onFs);
  if (st.chart) st.chart.remove();
  st.box.remove();
  if (document.fullscreenElement) try { document.exitFullscreen(); } catch(e) {}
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
  st.candle = chart.addSeries(LW.CandlestickSeries, {upColor: "#f23645", downColor: "#089981", borderUpColor: "#f23645", borderDownColor: "#089981",
    wickUpColor: "#f23645", wickDownColor: "#089981", priceLineVisible: false});
  st.mas = KF_MAS.map(([n, color]) => chart.addSeries(LW.LineSeries, {color, lineWidth: 1, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false}));
  st.vol = chart.addSeries(LW.HistogramSeries, {priceFormat: {type: "volume"}, priceLineVisible: false, lastValueVisible: false}, 1);
  try { chart.panes()[0].setStretchFactor(80); chart.panes()[1].setStretchFactor(20); } catch(e) {}
  st.unit = unit;
  kfSet(bars, true);
  const fmtT = t => typeof t === "number" ? new Date(t * 1000).toISOString().slice(0, 16).replace("T", " ") : t;
  const f2 = v => v == null ? "–" : (+v).toFixed(2).replace(/\.?0+$/, "");
  const show = t => {
    const bs = st.bars, i = t == null ? bs.length - 1 : st.idx[t] ?? bs.length - 1, b = bs[i];
    if (!b) return;
    const cc = b[4] >= b[1] ? "up" : "down", prev = i > 0 ? bs[i - 1][4] : null;
    const chg = prev ? b[4] - prev : null, pct = prev ? chg / prev * 100 : null;
    lg.innerHTML = `${fmtT(b[0])}　開<span class="${cc}">${f2(b[1])}</span> 高<span class="${cc}">${f2(b[2])}</span> 低<span class="${cc}">${f2(b[3])}</span> 收<span class="${cc}">${f2(b[4])}</span>` +
      (prev == null ? "" : ` 漲跌<span class="${chg >= 0 ? "up" : "down"}">${chg > 0 ? "+" : ""}${f2(chg)} (${pct > 0 ? "+" : ""}${pct.toFixed(2)}%)</span>`) +
      ` 量 ${Math.round(b[5]).toLocaleString()}${st.unit}　` +
      KF_MAS.map(([n, color], k) => `<span style="color:${color}">MA${n} ${f2(st.maV[k][i])}</span>`).join(" ") +
      `　<span class="k">共 ${bs.length.toLocaleString()} 根（滾輪縮放、拖拉看更早）</span>`;
  };
  st.show = show;
  chart.subscribeCrosshairMove(pr => show(pr.time ?? null));
  show(null);
  kfFit(); requestAnimationFrame(kfFit);   // 剛建好時的範圍會被第一次排版蓋掉，下一格再設一次
}
// 換資料（第一次或看盤頁每 3 秒更新今天那根）
function kfSet(bars, first){
  const st = KF;
  st.bars = bars; st.idx = {};
  bars.forEach((b, i) => st.idx[b[0]] = i);
  st.candle.setData(bars.map(([t, o, h, l, c]) => ({time: t, open: o, high: h, low: l, close: c})));
  st.vol.setData(bars.map(([t, o, h, l, c, v]) => ({time: t, value: v, color: c >= o ? "rgba(242,54,69,.6)" : "rgba(8,153,129,.6)"})));
  st.maV = KF_MAS.map(([n], k) => {
    const out = []; let s = 0;
    bars.forEach((b, i) => { s += b[4]; if (i >= n) s -= bars[i - n][4]; out.push(i >= n - 1 ? s / n : null); });
    st.mas[k].setData(bars.map((b, i) => out[i] == null ? {time: b[0]} : {time: b[0], value: out[i]}));
    return out;
  });
  if (!first && st.show) st.show(null);
}
