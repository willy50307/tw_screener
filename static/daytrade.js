// ---------- 當沖神器（五格看盤每格上面那條）----------
// 仿權證小哥「當沖飆股神手」的想法（2026-11-29）：
//   每 5 秒一格，比這 5 秒的外盤量（成交在賣價以上 = 買方主動）跟內盤量（成交在買價以下 = 賣方主動），
//   多的那邊算這格的方向；同方向連著出現 → 連外次／連內次 +1，連量 = 這段連續期間的總成交量。
//   紅 = 外盤、綠 = 內盤（不是漲跌）。外內一樣多、或這 5 秒沒成交的格子不算，也不會打斷連續。
//   點燈：連次 ≥ N 而且 均量比 ≥ M（這段每格平均量 ÷ 這檔今天到目前每 5 秒平均量）→ 連次、連量一起框起來。
//         只有爆量、連次還不夠 → 連量畫圈圈。
//   竭盡：亮著的紅燈被一格內盤打斷 = 買盤竭盡（多單出場／找空點）；綠燈被外盤打斷 = 賣盤竭盡。
//   收盤集合競價那筆自己算一格。只是提醒工具，不會下單。
// 只算「已經走完」的 5 秒格，正在跑的那 5 秒不算，燈號才不會一下亮一下滅。
const DT_SEC = 5;
const DT_DEF = {n: 10, m: 3, sound: true, on: true};
let dtOpt = (() => { try { return {...DT_DEF, ...JSON.parse(localStorage.getItem("dtOpt") || "{}")}; } catch(e) { return {...DT_DEF}; } })();
const dtSave = () => { try { localStorage.setItem("dtOpt", JSON.stringify(dtOpt)); } catch(e) {} };
const dtSeen = {};   // 代號 -> Set（已經提醒過的事件），第一次畫的時候舊事件全部當作看過
let dtLog = [];      // 最近的提醒（最上面那列顯示）

// 逐筆 [[秒,價,量,買,賣,…]] → 5 秒格 [[格開始秒, 外盤量, 內盤量, 總量, 最後價]]（跟 capital.slots5 一樣，重播時用）
function dtSlots(ticks){
  const by = new Map();
  for (const t of ticks) {
    const s = t[0] - t[0] % DT_SEC, [, p, q, b, a] = t;
    let o = by.get(s); if (!o) by.set(s, o = [s, 0, 0, 0, p]);
    if (a > 0 && p >= a) o[1] += q; else if (b > 0 && p <= b) o[2] += q;
    o[3] += q; o[4] = p;
  }
  return [...by.values()].sort((x, y) => x[0] - y[0]);
}

// 現在時間（台北時間當作 UTC 的秒數，跟逐筆一樣）
const dtNow = () => Math.floor(Date.now() / 1000 - new Date().getTimezoneOffset() * 60);

// 從 5 秒格算連次、連量、燈號、竭盡事件；now 之前走完的格子才算
function dtCalc(slots, now, opt = dtOpt){
  const ev = [], last = {o: null, i: null};
  let cum = 0, run = null, avg5 = null;
  for (const [s, o, i, v, p] of slots) {
    if (s + DT_SEC > now) break;
    // 今天到上一格為止每 5 秒平均量：09:00 開盤到現在經過幾格（13:25~13:30 收盤集合競價前沒有成交，最多算到 13:25 再加收盤那格）
    const d9 = s - s % 86400 + 9 * 3600, el = Math.floor((Math.min(s, d9 + 16500) - d9) / DT_SEC);
    avg5 = el >= 12 && cum > 0 ? cum / el : null;   // 開盤第一分鐘還沒有基準
    cum += v;
    const side = o > i ? "o" : i > o ? "i" : null;
    if (!side) continue;
    if (!run || run.side !== side) {
      if (run) {
        last[run.side] = run;
        if (run.lit) ev.push({t: s, kind: "exh", side: run.side, n: run.n, vol: run.vol, p, from: run.start});
      }
      run = {side, n: 0, vol: 0, start: s, lit: false, spike: false, p0: p};
    }
    run.n++; run.vol += v; run.p = p; run.t = s;
    run.ratio = avg5 ? run.vol / run.n / avg5 : null;
    run.spike = run.ratio != null && run.ratio >= opt.m;
    if (!run.lit && run.n >= opt.n && run.spike) { run.lit = true; ev.push({t: s, kind: "lit", side, n: run.n, vol: run.vol, p, ratio: run.ratio}); }
  }
  if (run) last[run.side] = run;
  return {run, last, ev, avg5, cum};
}

// 最上面那列：設定（連次、爆量倍數、聲音）＋最新一則提醒
function dtCfgHTML(){
  return `<label title="當沖神器：每 5 秒比外盤量、內盤量，連續同方向就累計；連次夠多又爆量就點燈，燈滅 = 竭盡">
      <input type="checkbox" id="dtOn" ${dtOpt.on ? "checked" : ""}> 當沖神器</label>
    <label title="連續幾格同方向才點燈">連次≥<input type="number" id="dtN" min="2" max="99" value="${dtOpt.n}"></label>
    <label title="這段每 5 秒平均量是今天平均的幾倍才算爆量">爆量≥<input type="number" id="dtM" min="1" max="50" step="0.5" value="${dtOpt.m}">倍</label>
    <button class="btn ghost" id="dtSnd" title="點燈、竭盡時發出聲音">${dtOpt.sound ? "🔔" : "🔕"}</button>
    <span class="dt-log" id="dtLog" title="最近的提醒（滑鼠移上去看更多）"></span>`;
}
function dtCfgBind(){
  const re = () => { dtSave(); for (const k in dtSeen) delete dtSeen[k];   // 門檻改了重新算，舊事件不再叫
    if (qSub === "replay" && qRep) qRepRender(); };
  $("dtOn").onchange = e => { dtOpt.on = e.target.checked; document.body.classList.toggle("dt-off", !dtOpt.on); re(); };
  $("dtN").onchange = e => { dtOpt.n = Math.max(2, +e.target.value || DT_DEF.n); re(); };
  $("dtM").onchange = e => { dtOpt.m = Math.max(1, +e.target.value || DT_DEF.m); re(); };
  $("dtSnd").onclick = e => { dtOpt.sound = !dtOpt.sound; e.target.textContent = dtOpt.sound ? "🔔" : "🔕"; dtSave(); if (dtOpt.sound) dtBeep("lit"); };
  document.body.classList.toggle("dt-off", !dtOpt.on);
  dtLogShow();
}
function dtLogShow(){
  const el = $("dtLog");
  if (!el) return;
  el.innerHTML = dtLog.slice(0, 1).map(x => `<span class="${x.cls}">${x.txt}</span>`).join("");
  el.title = dtLog.length ? dtLog.slice(0, 15).map(x => x.txt).join("\n") : "最近的提醒";
}

// 聲音：瀏覽器自己合成（不用下載音效檔）；竭盡兩聲、點燈一聲
let dtAC = null;
function dtBeep(kind){
  try {
    dtAC = dtAC || new (window.AudioContext || window.webkitAudioContext)();
    const n = kind === "exh" ? 2 : 1;
    for (let k = 0; k < n; k++) {
      const o = dtAC.createOscillator(), g = dtAC.createGain(), t = dtAC.currentTime + k * 0.22;
      o.frequency.value = kind === "exh" ? 520 : 880;
      g.gain.setValueAtTime(0.15, t); g.gain.exponentialRampToValueAtTime(0.001, t + 0.18);
      o.connect(g).connect(dtAC.destination); o.start(t); o.stop(t + 0.2);
    }
  } catch(e) {}
}

const dtV = v => v == null ? "–" : v >= 10000 ? (v / 10000).toFixed(1) + "萬" : Math.round(v).toLocaleString();
const dtEvTxt = (e, nm) => {
  const side = e.side === "o" ? "連外" : "連內";
  if (e.kind === "lit") return `${qHM(e.t, true)} ${nm} ${e.side === "o" ? "紅燈亮" : "綠燈亮"}：${side} ${e.n} 次 ${dtV(e.vol)} 張，均量比 ${e.ratio.toFixed(1)} 倍 @${qNum(e.p)}`;
  return `${qHM(e.t, true)} ${nm} ${e.side === "o" ? "買盤竭盡" : "賣盤竭盡"}：${side} ${e.n} 次 ${dtV(e.vol)} 張結束 @${qNum(e.p)}`;
};

// 畫一格的當沖神器條：p = 這格資料（slots 或 ticksAll）、now = 算到哪一秒
function dtDraw(i, p, now){
  const el = $("qpDt" + i);
  if (!el) return;
  if (!p || !dtOpt.on) { el.innerHTML = ""; return; }
  const slots = p.slots || dtSlots(p.ticksAll || []);
  // r = 走完的格子（點燈、竭盡、提醒用，不會閃）；rl = 連正在跑的這 5 秒也算進去（顯示用，每秒跟著逐筆跳）
  const r = dtCalc(slots, now), rl = dtCalc(slots, Infinity), run = rl.run, st = p.st || {};
  const nm = `${p.name || ""}(${p.code})`;
  // 分子分母：上面 = 連次、下面 = 連量（張）；紅 = 外盤連次、綠 = 內盤連次。一邊是正在連的這段，另一邊是上一段（淡一點）
  const box = side => {
    const x = rl.last[side], cur = run && run.side === side, cls = side === "o" ? "dt-o" : "dt-i";
    const lit = cur && run.lit, spike = cur && !run.lit && run.spike;
    return `<span class="dt-box ${cls} ${cur ? "cur" : "old"} ${lit ? "lit" : ""}" title="${side === "o" ? "外盤" : "內盤"}${cur ? "正在連續" : "上一段"}：${x ? x.n : 0} 次、${x ? Math.round(x.vol).toLocaleString() : 0} 張${x && x.ratio ? "，均量比 " + x.ratio.toFixed(1) + " 倍" : ""}">
      <span class="dt-k">${side === "o" ? "連外" : "連內"}${cur ? "" : "<br>上段"}</span>
      <span class="dt-frac"><b class="dt-num">${x ? x.n : 0}</b><b class="dt-den dt-vol ${spike ? "spike" : ""}">${x ? dtV(x.vol) : 0}</b></span></span>`;
  };
  const turn = p.shares && st.total ? (st.total * 1000 / p.shares * 100).toFixed(2) + "%" : "–";
  const ratio = run && run.ratio != null ? run.ratio.toFixed(1) + "倍" : "–";
  const evs = r.ev.slice(-3).reverse();
  el.innerHTML = `<div class="dt-row">${box("o")}${box("i")}</div>
    <div class="dt-row dt-sub"><span title="今天成交股數 ÷ 發行股數">週轉 <b>${turn}</b></span>
      <span title="正在連續這段每 5 秒平均量 ÷ 今天每 5 秒平均量">均量比 <b class="${run && run.spike ? "yel" : ""}">${ratio}</b></span>
      <span title="今天到目前每 5 秒平均成交量">5秒均量 <b>${r.avg5 ? r.avg5.toFixed(1) : "–"}</b></span></div>
    <div class="dt-ev">${evs.length ? evs.map(e => `<div class="${e.kind === "exh" ? (e.side === "o" ? "dt-exh-o" : "dt-exh-i") : (e.side === "o" ? "up" : "down")}">${dtEvTxt(e, "").replace("  ", " ")}</div>`).join("")
      : `<div class="k">還沒有點燈（連次≥${dtOpt.n}、均量比≥${dtOpt.m}倍）</div>`}</div>`;
  // 新事件：叫一聲、這格閃一下、最上面那列記一筆；第一次畫（或重播拉時間軸跳過去）的舊事件不叫
  let seen = dtSeen[p.code];
  const first = !seen;
  if (first) seen = dtSeen[p.code] = new Set();
  let ring = null;
  for (const e of r.ev) {
    const k = e.t + e.kind;
    if (seen.has(k)) continue;
    seen.add(k);
    if (first || now - e.t > 20) continue;
    dtLog.unshift({txt: dtEvTxt(e, nm), cls: e.kind === "exh" ? (e.side === "o" ? "dt-exh-o" : "dt-exh-i") : (e.side === "o" ? "up" : "down")});
    ring = ring === "exh" ? ring : e.kind;
  }
  if (ring) {
    dtLog = dtLog.slice(0, 50); dtLogShow();
    if (dtOpt.sound) dtBeep(ring);
    const pane = $("qp" + i);
    if (pane) { pane.classList.remove("dt-flash-exh", "dt-flash-lit"); void pane.offsetWidth; pane.classList.add(ring === "exh" ? "dt-flash-exh" : "dt-flash-lit"); }
  }
}

// ===== 全螢幕：只留即時報價頁（五格看盤／錄影重播），其他全部藏起來；錄影在後端錄，全螢幕不影響 =====
function qFullToggle(on){
  const pg = $("pageQuote");
  on = on ?? !pg.classList.contains("q-full");
  pg.classList.toggle("q-full", on);
  document.body.classList.toggle("q-full-on", on);
  $("qFullBtn").textContent = on ? "✕ 離開全螢幕" : "⛶ 全螢幕";
  try {
    if (on && !document.fullscreenElement) document.documentElement.requestFullscreen().catch(() => {});
    if (!on && document.fullscreenElement) document.exitFullscreen().catch(() => {});
  } catch(e) {}
}
document.addEventListener("fullscreenchange", () => {   // 按 Esc 離開瀏覽器全螢幕時，版面也一起還原
  if (!document.fullscreenElement && $("pageQuote").classList.contains("q-full")) qFullToggle(false);
});
document.addEventListener("keydown", e => {
  if (e.key === "Escape" && $("pageQuote").classList.contains("q-full") && !document.fullscreenElement && !document.querySelector(".kf")) qFullToggle(false);
});
