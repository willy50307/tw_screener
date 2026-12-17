// ---------- 即時報價（大分頁）：自選股、四格看盤、錄影重播（小分頁）----------
// 資料來自群益 API（capital.py）：四格看盤每格有五檔、即時明細、盤中走勢圖；錄影 = 把逐筆和五檔變化存檔，盤後在「錄影重播」播放。
// 版面（2026-12-14）：仿群益「商品盤勢」四格（2×2），每格左邊走勢圖＋量（最高／最低標記），右邊上半統計表＋內外盤比例、中段五檔、下面逐筆明細；
// 組別切換、播放控制都放在最上面那列。（2026-11-03 ~ 12-13 是五格直式版）
const Q_SUBS = [["watch", "⭐ 自選股", "存關注的股票，看即時報價"], ["board", "🔲 四格看盤", "四檔看五檔、即時明細、走勢圖，可以錄影"],
                ["replay", "⏯ 錄影重播", "盤後重播錄下來的四格看盤"]];
let qSub = (() => { const u = new URLSearchParams(location.search).get("sub"); if (u) return u;
  try { return localStorage.getItem("qSub") || "watch"; } catch(e) { return "watch"; } })();
const Q_N = 4, Q_GRPS = 10, Q_SLOTS = Q_N * Q_GRPS;   // 每組 4 格，A~J 十組共 40 格（12/17 有永豐後從 5 組加到 10 組；群益訂 8 檔、其餘永豐接手）
const Q_REP_MIN = Q_N * 2;   // 錄影重播至少顯示 A、B 兩組按鈕（重播的組數 = 勾幾檔 ÷ 4）
// 12/17 起固定分工：A 組 4 檔用群益，B~J 組用永豐，群益剩 6 檔留給期貨／指數；沒開永豐時照舊輪流（群益 8 檔）
const Q_TK = 300;                   // 即時明細最多顯示幾筆（可以往上捲看更早的）
let qTimer = null, qCharts = Array(Q_N).fill(null);
let qRep = null;   // 重播：{name, meta, events, t0, t1, t, playing, speed}

const qHM = (t, sec) => { const d = new Date(t * 1000), p = n => String(n).padStart(2, "0");
  return `${p(d.getUTCHours())}:${p(d.getUTCMinutes())}${sec ? ":" + p(d.getUTCSeconds()) : ""}`; };
const qCls = (v, ref) => v == null || ref == null ? "" : v > ref ? "up" : v < ref ? "down" : "";
const qPct = (v, ref) => v == null || !ref ? "" : `${v >= ref ? "+" : ""}${((v / ref - 1) * 100).toFixed(2)}%`;
const qNum = v => v == null ? "–" : (+v).toLocaleString(undefined, {maximumFractionDigits: 2});

function qGo(k){
  qSub = k; try { localStorage.setItem("qSub", k); } catch(e) {}
  $("qGridMenu").classList.remove("open");
  qShow();
  if (typeof renderPages === "function") renderPages();
}

function qShow(){
  clearTimeout(qTimer);
  if (qRep && qRep.playing) qRepPause();
  const x = Q_SUBS.find(s => s[0] === qSub) || Q_SUBS[0];
  $("qSubName").textContent = x[1];
  $("qGridMenu").innerHTML = Q_SUBS.map(([k, n, d]) => `<div class="q-tile ${k === qSub ? "on" : ""}" data-k="${k}"><b>${n}</b><span>${d}</span></div>`).join("");
  $("qGridMenu").querySelectorAll(".q-tile").forEach(t => t.onclick = () => qGo(t.dataset.k));
  $("qRecBtn").style.display = qSub === "board" ? "" : "none";
  // 當沖神器設定、全螢幕按鈕：四格看盤和錄影重播才有
  $("qDtCfg").style.display = $("qFullBtn").style.display = qSub === "watch" ? "none" : "";
  if (qSub === "watch" && $("pageQuote").classList.contains("q-full")) qFullToggle(false);
  for (const k in dtSeen) delete dtSeen[k];
  $("qHeadCtl").innerHTML = "";
  qCharts.forEach(c => c && c.chart.remove()); qCharts = Array(Q_N).fill(null);
  if (qSub === "watch") qWatch();
  else if (qSub === "board") qBoardInit();
  else qReplayList();
}
function qVisible(){ return window.CUR_PAGE === "quote" && $("pageQuote").style.display !== "none"; }

// 頁面上的群益 API 開關：跟右上角那顆同步
function qCapSync(){
  const b = $("btnCapital"), q = $("qCapBtn");
  if (!b || !q) return;
  q.className = b.className; q.innerHTML = b.innerHTML; q.title = b.title;
}
setInterval(qCapSync, 1000);

// ===== 自選股 =====
async function qWatch(){
  const body = $("qBody");
  if (!body.querySelector("#qwTable")) {
    body.innerHTML = `<div class="qw-bar"><input id="qwAdd" placeholder="輸入代號加入自選（Enter），可一次貼多檔用空白隔開" autocomplete="off">
      <span class="k" id="qwSrc"></span></div>
      <table class="qw" id="qwTable"><thead><tr><th>代號</th><th>名稱</th><th>成交</th><th>漲跌</th><th>漲跌%</th><th>開</th><th>高</th><th>低</th><th>量(張)</th><th>時間</th><th></th></tr></thead><tbody></tbody></table>
      <div class="k" style="margin-top:6px">點名稱放進四格看盤（A~E 五組共 20 格，放到第一個空格，都滿了就換掉 A 組第 1 格）；按 ✕ 移除。</div>`;
    $("qwAdd").onkeydown = async e => {
      if (e.key !== "Enter") return;
      const add = e.target.value.split(/[\s,，]+/).filter(Boolean);
      e.target.value = "";
      const cur = (await api("/api/rt/watch")).rows.map(r => r.code);
      await post("/api/rt/watch", {codes: [...cur, ...add.filter(c => !cur.includes(c))]});
      qWatch();
    };
  }
  let j;
  try { j = await api("/api/rt/watch"); } catch(e) { qTimer = setTimeout(qWatch, 5000); return; }
  $("qwSrc").textContent = "報價來源：" + j.src;
  const tb = $("qwTable").querySelector("tbody");
  tb.innerHTML = j.rows.length ? j.rows.map(r => {
    const c = qCls(r.z, r.y), d = r.z != null && r.y != null ? r.z - r.y : null;
    return `<tr><td>${r.code}</td><td><a class="qw-nm" data-c="${r.code}">${r.name || ""}</a></td>
      <td class="${c}"><b>${qNum(r.z)}</b></td><td class="${c}">${d == null ? "–" : (d > 0 ? "+" : "") + d.toFixed(2)}</td><td class="${c}">${qPct(r.z, r.y)}</td>
      <td class="${qCls(r.o, r.y)}">${qNum(r.o)}</td><td class="${qCls(r.h, r.y)}">${qNum(r.h)}</td><td class="${qCls(r.l, r.y)}">${qNum(r.l)}</td>
      <td>${qNum(r.v)}</td><td class="k">${r.t || ""}</td><td><button class="btn ghost qw-del" data-c="${r.code}">✕</button></td></tr>`;
  }).join("") : `<tr><td colspan="11" class="k" style="text-align:center;padding:20px">還沒有自選股，在上面輸入代號按 Enter</td></tr>`;
  tb.querySelectorAll(".qw-del").forEach(b => b.onclick = async () => {
    await post("/api/rt/watch", {codes: j.rows.map(r => r.code).filter(c => c !== b.dataset.c)}); qWatch();
  });
  tb.querySelectorAll(".qw-nm").forEach(a => a.onclick = () => {
    const codes = qBoardCodes();
    let i = codes.indexOf(a.dataset.c);
    if (i < 0) { i = codes.indexOf("") >= 0 ? codes.indexOf("") : 0; codes[i] = a.dataset.c; }
    S.settings.rt_board = codes;
    qGrp = Math.floor(i / Q_N); try { localStorage.setItem("qGrp", qGrp); } catch(e) {}
    qGo("board");
  });
  if (qVisible() && qSub === "watch") qTimer = setTimeout(qWatch, 3000);
}

// ===== 四格看盤（A~E 五組，共 20 檔；正在看的那組＋下一組固定訂逐筆，錄影錄有訂到逐筆的那些）=====
// 五格版存的是每組 5 格共 10 格（A 0~4、B 5~9）：每組留前 4 檔，擠不下的第 5 檔放到別的空格（都滿了才丟掉）
function qSlots4(a){
  a = a || [];
  if (a.length !== 10) return a;
  const out = [], over = [];
  for (const g of [a.slice(0, 5), a.slice(5, 10)]) {
    const cs = g.filter(Boolean);
    out.push(...[...cs.slice(0, 4), "", "", "", ""].slice(0, 4)); over.push(...cs.slice(4));
  }
  for (const c of over) { const k = out.indexOf(""); if (k >= 0) out[k] = c; }
  return out;
}
const qBoardCodes = () => [...qSlots4(S && S.settings.rt_board), ...Array(Q_SLOTS).fill("")].slice(0, Q_SLOTS);
let qGrp = (() => { try { return Math.min(Q_GRPS - 1, +localStorage.getItem("qGrp") || 0); } catch(e) { return 0; } })();

// A／B 組切換按鈕：每組顯示裡面的股票代號
function qGrpHTML(slots, cur, id){
  const ng = Math.max(2, Math.ceil(slots.length / Q_N));   // 看盤固定 A~J 十組；重播看選幾檔，每 4 檔一組（A、B、C、D…）
  return `<div class="q-grp" id="${id}">` + [...Array(ng).keys()].map(g => {
    const cs = slots.slice(g * Q_N, g * Q_N + Q_N).filter(Boolean);
    return `<button class="btn ${g === cur ? "" : "ghost"}" data-g="${g}" title="${cs.join("、")}">${String.fromCharCode(65 + g)} 組 <span class="k">${cs.join("、") || "（空）"}</span></button>`;
  }).join("") + `</div>`;
}

function qBoardInit(){
  const codes = qBoardCodes(), mine = codes.slice(qGrp * Q_N, qGrp * Q_N + Q_N);
  qCharts.forEach(c => c && c.chart.remove()); qCharts = Array(Q_N).fill(null);
  $("qHeadCtl").innerHTML = qGrpHTML(codes, qGrp, "qbGrp");   // 組別切換放在最上面那列，省下高度給明細
  $("qBody").innerHTML = `<div class="qb-msg k" id="qbMsg"></div><div class="qb qb4" id="qb">` +
    mine.map((c, i) => qPaneHTML(i, c)).join("") + `</div>`;
  $("qbGrp").querySelectorAll("[data-g]").forEach(b => b.onclick = () => {
    qGrp = +b.dataset.g; try { localStorage.setItem("qGrp", qGrp); } catch(e) {} qBoardInit();
  });
  mine.forEach((c, i) => {
    const inp = $("qbIn" + i);
    inp.onkeydown = e => {
      if (e.key !== "Enter") return;
      const cs = qBoardCodes(); cs[qGrp * Q_N + i] = inp.value.trim(); S.settings.rt_board = cs;
      qBoardInit();
    };
  });
  qBoardTick();
}
// 版面仿群益新超級贏家「商品盤勢」：左邊走勢圖＋量，右邊統計表、內外盤比例、五檔、即時明細
// 當沖神器那塊放在左邊走勢圖上面（2026-12-14）：右邊整個高度給統計、五檔、逐筆明細，明細才不會被擠掉
function qPaneHTML(i, code, ro){
  return `<div class="qp" id="qp${i}">
    <div class="qp-head"><input id="qbIn${i}" value="${code || ""}" placeholder="代號" ${ro ? "readonly" : ""}><span class="qp-name" id="qpName${i}"></span>
      <span class="qp-px" id="qpPx${i}"></span>${qKBtnHTML(i)}</div>
    <div class="qp-main">${i < Q_N ? `<div class="qp-left"><div class="qp-dt" id="qpDt${i}"></div><div class="qp-chart" id="qpChart${i}"></div></div>` : `<div class="qp-chart" id="qpChart${i}"></div>`}
      <div class="qp-side"><table class="qp-st" id="qpSt${i}"></table><div class="qp-io" id="qpIo${i}"></div>
        <table class="qp-b5" id="qpB5${i}"></table><div class="qp-ticks" id="qpTk${i}"></div></div></div></div>`;
}

// 逐筆 → 統計（跟 capital.tick_stats 一樣，重播時在網頁算）
function qTickStats(ticks){
  if (!ticks.length) return [{}, []];
  let tot = 0, amt = 0, inner = 0, outer = 0, hi = -Infinity, lo = Infinity; const cum = [];
  for (const [, p, q, b, a] of ticks) {
    tot += q; amt += p * q; hi = Math.max(hi, p); lo = Math.min(lo, p);
    if (a > 0 && p >= a) outer += q; else if (b > 0 && p <= b) inner += q;
    cum.push(tot);
  }
  const l = ticks[ticks.length - 1];
  return [{open: ticks[0][1], high: hi, low: lo, last: l[1], lastq: l[2], t: l[0], total: tot, amount: amt * 1000,
           vwap: tot ? amt / tot : null, inner, outer}, cum];
}

async function qBoardTick(){
  clearTimeout(qTimer);
  if (!qVisible() || qSub !== "board") return;
  let j;
  try { j = await api("/api/rt/board?grp=" + qGrp + "&codes=" + qBoardCodes().join(",")); } catch(e) { qTimer = setTimeout(qBoardTick, 3000); return; }
  qRecShow(j.rec);
  if (!j.ready) {
    $("qbMsg").innerHTML = `群益 API 沒有連線（${j.msg}）。四格看盤需要群益的五檔和逐筆，請按上面的「群益 API」開關。`;
    qTimer = setTimeout(qBoardTick, 3000);
    return;
  }
  $("qbMsg").textContent = "";
  j.panes.forEach((p, i) => qPaneDraw(i, p));
  qTimer = setTimeout(qBoardTick, 1000);
}

// 畫一格：p = {code, name, ref, q, best5, st, ticks:[[秒,價,量,買,賣,毫秒,累計量]], bars:[[秒,開,高,低,收,張]]}
function qPaneDraw(i, p){
  if (!p) {
    ["qpName", "qpPx", "qpSt", "qpIo", "qpB5"].forEach(k => $(k + i).innerHTML = "");
    $("qpTk" + i).innerHTML = `<div class="k" style="padding:8px">輸入代號按 Enter</div>`;
    if (qCharts[i]) { qCharts[i].chart.remove(); qCharts[i] = null; }
    if (i < Q_N) dtDraw(i, null);
    return;
  }
  const st = p.st || {}, q = p.q || {};
  const ref = p.ref || st.open || null, z = st.last ?? q.z;
  // 跌停／漲停鎖住時群益的五檔、明細會給「市價」（數字是 -21474836.47 這種）：顯示成「市價」
  const px = v => !v ? "" : v < 0 || v > 1e7 ? "市價" : qNum(v);
  const c = v => v < 0 || v > 1e7 ? "" : qCls(v, ref), sgn = v => v == null ? "–" : (v > 0 ? "▲" : v < 0 ? "▼" : "") + Math.abs(v).toFixed(2);
  $("qpName" + i).textContent = `${p.name || ""}(${p.code})`;
  $("qpPx" + i).innerHTML = z == null ? `<span class="k">等待資料…</span>` :
    `<b class="${c(z)}">${qNum(z)}</b> <b class="${c(z)}">${sgn(ref ? z - ref : null)}</b> <b class="${c(z)}">${qPct(z, ref)}</b> <b class="vol">${qNum(st.total ?? q.v)}張</b>`;
  // 統計表（兩欄）
  const amt = st.amount == null ? "–" : st.amount >= 1e8 ? (st.amount / 1e8).toFixed(st.amount >= 1e10 ? 0 : 1) + "億" : (st.amount / 1e4).toFixed(0) + "萬";
  const cell = (k, v, cl = "") => `<td class="k">${k}</td><td class="${cl}">${v}</td>`;
  $("qpSt" + i).innerHTML = [
    [cell("成交", qNum(z), c(z)), cell("時間", st.t ? qHM(st.t, true) : "–")],
    [cell("漲跌", sgn(ref && z != null ? z - ref : null), c(z)), cell("單量", qNum(st.lastq), "yel")],
    [cell("漲跌幅", qPct(z, ref) || "–", c(z)), cell("總量", qNum(st.total ?? q.v))],
    [cell("最高", qNum(st.high ?? q.h), c(st.high ?? q.h)), cell("昨量", qNum(q.yv))],
    [cell("最低", qNum(st.low ?? q.l), c(st.low ?? q.l)), cell("昨收", qNum(ref))],
    [cell("均價", st.vwap ? st.vwap.toFixed(2) : "–", c(st.vwap)), cell("開盤", qNum(st.open ?? q.o), c(st.open ?? q.o))],
    [cell("振幅", ref && st.high != null ? "+" + ((st.high - st.low) / ref * 100).toFixed(2) : "–"), cell("成交值", amt)],
    [cell("內盤量", qNum(st.inner), "down"), cell("外盤量", qNum(st.outer), "up")],
    [cell("估計量", p.est ? qNum(Math.round(p.est)) : "--"), cell("本益比", p.pe ? (+p.pe).toFixed(2) : "--")],
  ].map(r => `<tr>${r.join("")}</tr>`).join("");
  const io = (st.inner || 0) + (st.outer || 0), ip = io ? st.inner / io * 100 : 50;
  $("qpIo" + i).innerHTML = io ? `<span class="down">內${ip.toFixed(2)}%</span><span class="io-bar"><span style="width:${ip}%"></span></span><span class="up">外${(100 - ip).toFixed(2)}%</span>` : "";
  // 五檔：左邊買量（粉紅條）＋買價、右邊賣價＋賣量（藍綠條）
  const b5 = p.best5;
  if (b5) {
    const mx = Math.max(1, ...b5.bid.map(x => x[1]), ...b5.ask.map(x => x[1]));
    const sb = b5.bid.reduce((a, x) => a + x[1], 0), sa = b5.ask.reduce((a, x) => a + x[1], 0);
    $("qpB5" + i).innerHTML = `<tr><th>(${sb})</th><th></th><th>買進</th><th>賣出</th><th></th><th>(${sa})</th></tr>` +
      b5.bid.map((bd, k) => { const ak = b5.ask[k];
        return `<tr><td>${bd[1] || ""}</td><td class="bb"><span style="width:${bd[1] / mx * 100}%"></span></td><td class="${c(bd[0])}">${px(bd[0])}</td>
          <td class="${c(ak[0])}">${px(ak[0])}</td><td class="ab"><span style="width:${ak[1] / mx * 100}%"></span></td><td>${ak[1] || ""}</td></tr>`; }).join("");
  } else $("qpB5" + i).innerHTML = `<tr><td class="k">五檔等待中…</td></tr>`;
  // 即時明細：時間、買進、賣出、成交、單量、總量（最新在最下面，跟超級贏家一樣）
  // 內外盤：成交在賣價（或更高）= 外盤（買方主動，紅），成交在買價（或更低）= 內盤（賣方主動，綠）
  const side = t => t[4] > 0 && t[1] >= t[4] ? ["外", "io-o"] : t[3] > 0 && t[1] <= t[3] ? ["內", "io-i"] : ["", ""];
  const tkHTML = `<table><tr><th>時間</th><th>買進</th><th>賣出</th><th>成交</th><th>單量</th><th>總量</th></tr>` +
    p.ticks.slice(-Q_TK).map(t => { const sc = side(t)[1];
      return `<tr><td>${qHM(t[0], true)}</td><td class="${c(t[3])}">${px(t[3])}</td><td class="${c(t[4])}">${px(t[4])}</td>
      <td class="${c(t[1])}">${qNum(t[1])}</td><td class="${sc || "yel"}">${t[2]}</td><td>${t[6] ?? ""}</td></tr>`; }).join("") + `</table>`;
  // 原本就在最下面才自動捲到最新；往上捲在看舊的明細時不要被拉回去
  const tk = $("qpTk" + i), atEnd = tk.dataset.code !== p.code || tk.scrollHeight - tk.scrollTop - tk.clientHeight < 24;
  tk.innerHTML = tkHTML; tk.dataset.code = p.code;
  if (atEnd) tk.scrollTop = tk.scrollHeight;
  qChartDraw(i, p.code, ref, p.bars, p.histq);
  if (i < Q_N) dtDraw(i, p, p.now ?? dtNow() - 1);   // 當沖神器：連外／連內、點燈、竭盡（daytrade.js）
}

// 走勢圖模式：走勢（1 分鐘收盤連線）／1分K／5分K（今天的逐筆組成）／60分K、日K、週K、月K（歷史從 /api/fut/hist 拿，今天這根用即時 1 分K 接上）。
// 所有格子共用（四格看盤、錄影重播、看盤），記在瀏覽器
let qKMode = (() => { try { return localStorage.getItem("qKMode") || "line"; } catch(e) { return "line"; } })();
// 四格看盤／錄影重播另外記一份，預設走勢（跟群益商品盤勢一樣；格子編號 0~3；看盤頁那格是 8，用上面的 qKMode）
// 2026-12-14 改四格：換一個 key（qKMode4），五格版記的 5分K 不沿用
let qKMode5 = (() => { try { return localStorage.getItem("qKMode4") || "line"; } catch(e) { return "line"; } })();
const qKM = i => i < Q_N ? qKMode5 : qKMode;
const Q_KMODES = [["line", "走勢"], ["1", "1分K"], ["5", "5分K"], ["60", "60分K"], ["D", "日K"], ["W", "週K"], ["M", "月K"]];
const Q_HIST = ["5", "60", "D", "W", "M"];   // 5分K 也接歷史：先看最近 5 個交易日
const qHistCache = {};   // "查詢字串|週期" -> {t, bars, last_date, note, error, loading}
function qHistGet(q, tf){
  const k = q + "|" + tf, h = qHistCache[k];
  if (h && (h.loading || Date.now() - h.t < 300000)) return h;   // 5 分鐘內不重抓
  const nh = qHistCache[k] = {...(h || {bars: []}), loading: true};
  api(`/api/fut/hist?tf=${tf}&${q}`).then(j => Object.assign(nh, j, {t: Date.now(), loading: false}))
    .catch(() => Object.assign(nh, {t: Date.now() - 240000, loading: false}));
  return nh;
}
// 歷史 K 棒接上今天：today = 今天的 1 分K [秒,開,高,低,收,量]（台北時間當作 UTC）
function qMergeToday(hist, today, tf, lastDate){
  const out = hist.map(b => b.slice());
  if (!today.length) return out;
  const agg = bs => [bs[0][0], bs[0][1], Math.max(...bs.map(b => b[2])), Math.min(...bs.map(b => b[3])), bs[bs.length - 1][4], bs.reduce((a, b) => a + b[5], 0)];
  let day = today[0][0] - today[0][0] % 86400;
  if (today[0][0] % 86400 >= 14 * 3600) {   // 夜盤（15:00 開始）算下一個交易日
    day += 86400; const wd = new Date(day * 1000).getUTCDay(); if (wd === 6) day += 2 * 86400; else if (wd === 0) day += 86400;
  }
  if (tf === "60" || tf === "5") {
    const P = tf === "5" ? 300 : 3600, off = out.length ? out[out.length - 1][0] % P : 0, by = {};
    for (const b of today) { const k = b[0] - ((b[0] - off) % P + P) % P; (by[k] = by[k] || []).push(b); }
    const first = Math.min(...Object.keys(by).map(Number));
    return [...out.filter(b => b[0] < first), ...Object.keys(by).map(Number).sort((a, b) => a - b).map(k => { const x = agg(by[k]); x[0] = k; return x; })];
  }
  const ds = new Date(day * 1000).toISOString().slice(0, 10);
  if (lastDate && lastDate >= ds) return out;   // 資料庫已經有今天（盤後更新過）
  const t = agg(today); t[0] = day;
  if (tf === "D") return [...out.filter(b => b[0] < day), t];
  const per = sec => { const d = new Date(sec * 1000);
    if (tf === "M") return d.getUTCFullYear() * 100 + d.getUTCMonth();
    return Math.floor((sec / 86400 + 3) / 7); };   // 週一開始的週編號
  const l = out[out.length - 1];
  if (l && per(l[0]) === per(day)) { l[0] = day; l[2] = Math.max(l[2], t[2]); l[3] = Math.min(l[3], t[3]); l[4] = t[4]; l[5] += t[5]; }
  else out.push(t);
  return out;
}
function qKBtnHTML(i){
  const m = qKM(i);
  return `<span class="qp-kbtn" data-five="${i < Q_N ? 1 : ""}">${Q_KMODES.map(([k, n]) => `<button data-km="${k}" class="${k === m ? "on" : ""}">${n}</button>`).join("")}` +
    `<button class="qp-kfull" data-kfull="${i}" title="全螢幕K線：顯示更長的範圍，下面只有成交量">⛶</button></span>`;
}
// 全螢幕K線：歷史拿全部（/api/fut/hist n=-1），今天這根每 3 秒用這格最新的 1 分K 接上
document.addEventListener("click", e => {
  const b = e.target.closest("[data-kfull]");
  if (!b) return;
  const i = +b.dataset.kfull, c = qCharts[i];
  if (!c) return;
  const code = c.code, q = c.histq, m = qKM(i), nm = ($("qpName" + i) || {}).textContent || code;
  kFullOpen({key: code, title: nm, tf: Q_HIST.includes(m) ? m : "5",
    load: async tf => { const j = await api(`/api/fut/hist?tf=${tf}&n=-1&${q}`);
      const cc = qCharts[i]; return {...j, bars: cc && cc.code === code ? qMergeToday(j.bars || [], cc.raw || [], tf, j.last_date) : j.bars || []}; },
    live: (tf, d) => { const cc = qCharts[i]; return cc && cc.code === code && cc.raw ? qMergeToday(d.bars || [], cc.raw, tf, d.last_date) : null; }});
});
document.addEventListener("click", e => {
  const b = e.target.closest(".qp-kbtn [data-km]");
  if (!b) return;
  const five = !!b.parentElement.dataset.five, sel = `.qp-kbtn[data-five="${five ? 1 : ""}"] [data-km]`;
  if (five) { qKMode5 = b.dataset.km; try { localStorage.setItem("qKMode4", qKMode5); } catch(err) {} }
  else { qKMode = b.dataset.km; try { localStorage.setItem("qKMode", qKMode); } catch(err) {} }
  document.querySelectorAll(sel).forEach(x => x.classList.toggle("on", x.dataset.km === b.dataset.km));
  qCharts.forEach((c, k) => { if (c) { c.chart.remove(); qCharts[k] = null; } });   // 下一次更新（1 秒內）用新模式重畫
  if (qRep && !qRep.playing && qSub === "replay" && window.CUR_PAGE === "quote") qRepRender();
});
// 分K 最近 k 個交易日從第幾根開始（夜盤 15:00 起算下一個交易日，週五夜盤算下週一）
function qLastDaysFrom(bars, k){
  const key = t => { let d = Math.floor((t + 9 * 3600) / 86400); const wd = (d + 3) % 7; return d + (wd === 5 ? 2 : wd === 6 ? 1 : 0); };
  let n = 0, prev = null;
  for (let i = bars.length - 1; i >= 0; i--) {
    const d = key(bars[i][0]);
    if (d !== prev) { if (++n > k) return i + 1; prev = d; }
  }
  return 0;
}
// 1 分K 併成 N 分K：[秒,開,高,低,收,量]
function qBarsN(bars, n){
  if (n <= 1) return bars;
  const out = [];
  for (const b of bars) {
    const t = b[0] - b[0] % (n * 60), l = out[out.length - 1];
    if (l && l[0] === t) { l[2] = Math.max(l[2], b[2]); l[3] = Math.min(l[3], b[3]); l[4] = b[4]; l[5] += b[5]; }
    else out.push([t, b[1], b[2], b[3], b[4], b[5]]);
  }
  return out;
}

function qChartDraw(i, code, ref, bars, histq){
  const el = $("qpChart" + i);
  let c = qCharts[i];
  const qKMode = qKM(i);   // 這格用哪個模式（四格看盤跟看盤頁各記各的）
  if (c && (c.code !== code || c.mode !== qKMode)) { c.chart.remove(); c = qCharts[i] = null; }
  const kline = qKMode !== "line", hist = Q_HIST.includes(qKMode), daily = hist && qKMode !== "60" && qKMode !== "5";
  const raw = bars || [];   // 今天的 1 分K（全螢幕K線拿去接歷史）
  let h = null;
  if (hist) {
    h = qHistGet(histq || "code=" + encodeURIComponent(code), qKMode);
    bars = qMergeToday(h.bars || [], bars, qKMode, h.last_date);
  } else bars = qBarsN(bars, kline ? +qKMode : 1);
  if (!c) {
    const chart = LW.createChart(el, {width: el.clientWidth, height: el.clientHeight,
      layout: {background: {color: "#000"}, textColor: "#d1d4dc", fontSize: 10, attributionLogo: false, panes: {separatorColor: "#2a2e39"}},
      grid: {vertLines: {color: "#1e222d"}, horzLines: {color: "#1e222d"}},
      rightPriceScale: {borderColor: "#2a2e39"}, timeScale: {borderColor: "#2a2e39", timeVisible: !daily, secondsVisible: false, minBarSpacing: 0.1},   // 5分K 5 天（台指含夜盤上千根）在窄格子也放得下
      crosshair: {mode: 0}, localization: typeof TW_LOCALE !== "undefined" ? TW_LOCALE : undefined});
    // 價格軸只放當天最高到最低（上下留一點邊），走勢的起伏才看得清楚；昨收虛線不在範圍內就不顯示
    const price = kline   // K 棒：紅漲綠跌（台股習慣）
      ? chart.addSeries(LW.CandlestickSeries, {upColor: "#f23645", downColor: "#00c853", borderUpColor: "#f23645", borderDownColor: "#00c853",
                                               wickUpColor: "#f23645", wickDownColor: "#00c853", priceLineVisible: false})
      : chart.addSeries(LW.LineSeries, {color: "#ffeb3b", lineWidth: 1.5, priceLineVisible: false});
    const avg = chart.addSeries(LW.LineSeries, {color: "#00c853", lineWidth: 1, priceLineVisible: false, lastValueVisible: false,
      crosshairMarkerVisible: false});
    chart.priceScale("right").applyOptions({scaleMargins: {top: 0.06, bottom: 0.04}});
    const vol = chart.addSeries(LW.HistogramSeries, {color: "#e040fb", priceFormat: {type: "volume"}, priceLineVisible: false, lastValueVisible: false}, 1);
    try { chart.panes()[0].setStretchFactor(82); chart.panes()[1].setStretchFactor(18); } catch(e) {}
    const markers = LW.createSeriesMarkers(price, []);
    // 滑鼠移到走勢上：右上角顯示那一分鐘的時間、價格、漲跌%、均價、量
    const tip = document.createElement("div");
    tip.className = "qp-tip"; el.appendChild(tip);
    const note = document.createElement("div");   // 歷史週期：資料來源說明／錯誤
    note.className = "qp-note"; el.appendChild(note);
    c = qCharts[i] = {chart, price, avg, vol, markers, note, code, mode: qKMode, ref: null, n: 0, bars: [], avgs: {}};
    chart.subscribeCrosshairMove(pr => {
      const b = pr.time != null && c.bars.find(x => x[0] === pr.time);
      if (!b) { tip.style.display = "none"; return; }
      const r = c.ref, cl = qCls(b[4], r);
      const when = daily ? new Date(b[0] * 1000).toISOString().slice(0, 10) : hist ? new Date(b[0] * 1000).toISOString().slice(5, 10) + " " + qHM(b[0]) : qHM(b[0]);
      tip.innerHTML = `<span class="k">${when}</span> <b class="${cl}">${qNum(b[4])}</b> <span class="${cl}">${qPct(b[4], r)}</span>` +
        ` <span style="color:#00c853">均 ${c.avgs[b[0]] ? c.avgs[b[0]].toFixed(2) : "–"}</span> <span class="k">量</span> ${b[5]}`;
      tip.style.display = "block";
    });
    let lastW = el.clientWidth;   // 格子原本藏起來（寬 0）時設的顯示範圍會跑掉：出現後再設一次
    new ResizeObserver(() => { const w = el.clientWidth; chart.applyOptions({width: w, height: el.clientHeight}); if ((lastW < 50 && w >= 50) || ((!hist || qKMode === "5") && w !== lastW)) c.fit(); lastW = w; }).observe(el);
  }
  c.raw = raw; c.histq = histq || "code=" + encodeURIComponent(code);
  c.note.textContent = !hist ? "" : h.loading && !(h.bars || []).length ? "載入歷史資料…" : h.error || h.note || "";
  if (ref && c.ref !== ref && !hist) {
    if (c.refLine) c.price.removePriceLine(c.refLine);
    c.refLine = c.price.createPriceLine({price: ref, color: "#9e9e9e", lineStyle: 2, lineWidth: 1, title: "昨收", axisLabelVisible: true});
    c.ref = ref;
  }
  let cv = 0, cpv = 0;
  c.price.setData(kline ? bars.map(b => ({time: b[0], open: b[1], high: b[2], low: b[3], close: b[4]}))
                        : bars.map(b => ({time: b[0], value: b[4]})));
  const avgs = bars.map(b => { cv += b[5]; cpv += b[5] * (b[2] + b[3] + b[4]) / 3; return {time: b[0], value: cv ? cpv / cv : b[4]}; });
  c.avg.setData(hist ? [] : avgs);   // 均價線只在當天的走勢、分K 有意義
  c.bars = bars; c.avgs = Object.fromEntries(avgs.map(a => [a.time, a.value]));
  c.vol.setData(bars.map(b => kline ? {time: b[0], value: b[5], color: b[4] >= b[1] ? "#f2364599" : "#00c85399"} : {time: b[0], value: b[5]}));
  if (bars.length && !hist) {   // 最高、最低標記
    const hi = bars.reduce((a, b) => b[2] > a[2] ? b : a), lo = bars.reduce((a, b) => b[3] < a[3] ? b : a);
    c.markers.setMarkers([{time: hi[0], position: "aboveBar", color: "#f23645", shape: "arrowDown", size: 0.5, text: String(hi[2])},
                          {time: lo[0], position: "belowBar", color: "#29b6f6", shape: "arrowUp", size: 0.5, text: String(lo[3])}]
                          .sort((a, b) => a.time - b.time));
  }
  c.fit = (first) => {
    const bs = c.bars, from = qKMode === "5" ? qLastDaysFrom(bs, 5) : bs.length - 120;   // 5分K 先看最近 5 個交易日，其他歷史先看最近 120 根，可以往左拖
    const P = qKMode === "line" ? 1 : +qKMode || 0;   // 幾分鐘一根（走勢 = 1）
    const go = () => {
      const ts = c.chart.timeScale();
      // 當天的走勢／1分K／5分K：每根固定寬度（K 棒 8 像素、走勢 3 像素），今天第一根貼最左邊往右排，滿了才往左推（2026-12-07）
      // 5分K 前幾天的 K 棒在左邊，往右拖就看得到
      // 四格看盤的走勢：整天 9:00~13:30（270 分鐘）一次放進格子，跟群益商品盤勢一樣；超過（期貨）才往左推
      if (i < Q_N && qKMode === "line" && !hist) return ts.setVisibleLogicalRange({from: Math.max(0, bs.length - 271), to: Math.max(270, bs.length - 1)});
      if (bs.length && (!hist || qKMode === "5")) return ts.setVisibleLogicalRange(fixedRange(ts, hist ? qLastDaysFrom(bs, 1) : 0, bs.length, P > 1 || kline ? 8 : 3));
      if (hist && from > 0) ts.setVisibleLogicalRange({from, to: bs.length + 2});
      else if (!hist || first) ts.fitContent(); };
    go(); requestAnimationFrame(go);   // 圖剛建好時設的範圍會被第一次排版蓋掉，下一格畫面再設一次
  };
  if (bars.length !== c.n) { c.fit(!c.n); c.n = bars.length; }
}

// ===== 錄影 =====
function qRecShow(r){
  const b = $("qRecBtn");
  if (!r) return;
  b.classList.toggle("rec-on", !!r.on);
  // r.start 是「台北時間當作 UTC」的秒數，所以現在時間也要換成同一種
  const el = Math.max(0, Math.floor(Date.now() / 1000 - new Date().getTimezoneOffset() * 60) - r.start);
  b.innerHTML = r.on ? `<span class="rec-dot"></span>錄影中 ${qHM(el, true)}　${r.n} 筆　■ 停止`
                     : `<span class="rec-dot"></span>錄影`;
  b.dataset.on = r.on ? "1" : "";
}
async function qRecToggle(){
  const on = !$("qRecBtn").dataset.on;
  const j = await post("/api/rt/record", {on, codes: qBoardCodes()});
  if (j && j.error) alert(j.error);
  if (on && !(j && j.error)) alert("開始錄影：A~E 共 " + qBoardCodes().filter(Boolean).length + " 檔（逐筆只錄得到正在看的那組和下一組，最多 9 檔）");
  if (!on) alert("錄好了，可以到「⏯ 錄影重播」播放");
  qBoardTick();
}

// ===== 錄影重播 =====
// 「📁 選錄影」小框：日期 → 族群 → 個股，個股可以跨族群勾好幾檔一起重播；每 4 檔一組（A、B、C、D…）
// 族群 = 那天每段正式錄影（看盤錄的那幾檔，叫「當日關注」）＋補抓時指定的族群（tools/backfill_ticks.py 族群=代號,代號；沒指定歸「補抓」）
// 同一檔同一天有好幾段時，用正式錄影（有五檔）優先，其次補抓檔（只有逐筆）
let qrList = [], qrDay = "", qrGrpK = "", qrPick = [];
let qrUD = {};   // 日期 → 那天日盤加權指數 1 收紅 / -1 收黑 / 0 平盤（taiex_k）
const qrDayOf = n => n.slice(0, 8);
const qrMD = d => `${d.slice(4, 6)}/${d.slice(6, 8)}`;
const qrIsBf = r => r.name.includes("_backfill_");                 // 群益補抓：只有逐筆
const qrIsHist = r => r.name.includes("_hist_");                   // 歷史資料（朋友 RIDGE 檔轉的）：逐筆＋五檔
const qrIsGrp = r => qrIsBf(r) || qrIsHist(r);                     // 照族群分的檔；其他 = 盤中看盤錄影（當日關注）
const qrRank = r => qrIsBf(r) ? 2 : qrIsHist(r) ? 1 : 0;           // 同一檔有好幾份：看盤錄影 > 歷史資料 > 補抓
function qrStocks(day){   // 這天每一檔 → {code, name, src（錄影檔名）, bf（只有補抓）}
  const out = {};
  for (const r of qrList.filter(r => qrDayOf(r.name) === day).sort((a, b) => qrRank(a) - qrRank(b)))
    for (const c of r.codes) if (!out[c]) out[c] = {code: c, name: r.names[c] || "", src: r.name, bf: qrIsBf(r)};
  return out;
}
function qrGroups(day){   // [{k, name, codes}]：正式錄影一段一組（照格子順序），補抓照族群
  const rs = qrList.filter(r => qrDayOf(r.name) === day), out = [], bf = {};
  const recs = rs.filter(r => !qrIsGrp(r)).sort((a, b) => a.name < b.name ? -1 : 1);   // 盤中看盤錄的那幾檔 = 當日關注（一天錄好幾段就分開列）
  for (const r of recs)
    out.push({k: "rec:" + r.name, name: "⭐ 當日關注" + (recs.length > 1 ? ` ${r.name.slice(9, 11)}:${r.name.slice(11, 13)}` : ""), codes: (r.slots || r.codes).filter(Boolean)});
  for (const r of rs.filter(qrIsGrp)) for (const [g, i] of Object.entries(r.groups || {[qrIsHist(r) ? "歷史資料" : "補抓"]: 0})) (bf[g] = bf[g] || []).push([i, r.codes[0]]);
  // 排序：⭐ 當日關注（上面已放）→ 歷史資料 → 其他族群 → 補抓（沒指定族群的）
  const gRank = g => g === "歷史資料" ? 0 : g === "補抓" ? 2 : 1;
  for (const g of Object.keys(bf).sort((a, b) => gRank(a) - gRank(b) || a.localeCompare(b, "zh-Hant")))
    out.push({k: "g:" + g, name: g, codes: bf[g].sort((a, b) => a[0] - b[0]).map(x => x[1])});
  return out;
}
async function qReplayList(){
  qrList = await api("/api/rt/recordings");
  try { qrUD = await api("/api/rt/taiex_updown") || {}; } catch(e) { qrUD = {}; }
  // 選錄影、播放、倍速、時間軸、組別全部放在最上面那列（跟標題同一列），下面整個高度給四格
  $("qHeadCtl").innerHTML = `<div class="qr-ctl"><span class="qr-pick-wrap"><button class="btn ghost" id="qrPickBtn" title="選日期、勾股票">📁 選錄影 ▾</button>
      <div class="qr-pick" id="qrPick"></div></span>
    <span class="qr-pick-wrap"><button class="btn ghost" id="qrBfBtn" title="每天收盤後自動用群益補抓這些族群的股票（盤中看盤 10 檔不受影響）">⚙ 每日補抓</button>
      <div class="qr-pick qr-bf-box" id="qrBf"></div></span><span class="k" id="qrNow">${qrList.length ? "" : "還沒有錄影：到「🔲 四格看盤」按 ● 錄影"}</span>
    <span class="qr-play" id="qrCtl" style="display:none">
      <button class="btn" id="qrPlay">▶ 播放</button>
      <select id="qrSpeed"><option value="1">1 倍速</option><option value="5">5 倍速</option><option value="20" selected>20 倍速</option><option value="60">60 倍速</option></select>
      <input type="range" id="qrSlider" min="0" max="1" value="0"><b id="qrTime"></b><span id="qrGrp"></span></span></div>`;
  $("qBody").innerHTML = `<div class="qb qb4" id="qb"></div>`;
  $("qrPickBtn").onclick = e => { e.stopPropagation(); const m = $("qrPick"); m.classList.toggle("open"); if (m.classList.contains("open")) qrPickDraw(); };
  $("qrPick").onclick = e => e.stopPropagation();
  $("qrBfBtn").onclick = e => { e.stopPropagation(); const m = $("qrBf"); m.classList.toggle("open"); if (m.classList.contains("open")) qrBfDraw(); };
  $("qrBf").onclick = e => e.stopPropagation();
  if (!qrList.length) return;
  // 一進來先播最近一段正式錄影（沒有就最近一天的全部股票）
  const first = qrList.find(r => !qrIsGrp(r)) || qrList[0];
  qrDay = qrDayOf(first.name);
  qrPick = qrIsGrp(first) ? (qrGroups(qrDay)[0] || {codes: []}).codes.slice(0, Q_SLOTS) : (first.slots || first.codes).filter(Boolean);
  qRepLoadPick();
}
// 日期前的小燈：大盤收紅＝紅燈、收黑＝綠燈、平盤＝灰燈、還沒收盤資料＝不顯示
function qrUDDot(d){
  const v = qrUD[d];
  if (v === undefined) return "";
  const [c, t] = v > 0 ? ["#e53935", "大盤收紅"] : v < 0 ? ["#1e9e3e", "大盤收黑"] : ["#999", "大盤平盤"];
  return `<span title="${t}" style="display:inline-block;width:8px;height:8px;border-radius:50%;background:${c};margin-right:4px;vertical-align:middle"></span>`;
}
function qrPickDraw(){
  const days = [...new Set(qrList.map(r => qrDayOf(r.name)))].sort().reverse();
  if (!qrDay) qrDay = days[0];
  const st = qrStocks(qrDay), gs = qrGroups(qrDay);
  if (!gs.find(g => g.k === qrGrpK)) qrGrpK = (gs[0] || {}).k || "";
  const G = gs.find(g => g.k === qrGrpK) || {codes: []}, n = qrPick.length;
  const nPick = g => g.codes.filter(c => qrPick.includes(c)).length;
  const dCnt = d => Object.keys(qrStocks(d)).length;
  const sc = $("qrPick").querySelector(".qr-days"), top = sc ? sc.scrollTop : 0;
  $("qrPick").innerHTML = `<div class="qr-days">${days.map(d => `<div class="qr-day ${d === qrDay ? "on" : ""}" data-d="${d}">${qrUDDot(d)}📁 ${qrMD(d)} <span class="k">${dCnt(d)} 檔</span></div>`).join("")}</div>
    <div class="qr-days qr-grps">${gs.map(g => `<div class="qr-day ${g.k === qrGrpK ? "on" : ""}" data-g="${g.k}">${g.name} <span class="k">${nPick(g) ? `<b class="qr-slot">${nPick(g)}</b>／` : ""}${g.codes.length}</span></div>`).join("") || `<div class="k" style="padding:6px 10px">沒有族群</div>`}</div>
    <div class="qr-right">
      <div class="qr-segs"><b>${G.name || ""}</b><button class="btn ghost" id="qrAll">勾這組全部</button><button class="btn ghost" id="qrGNone">取消這組</button><button class="btn ghost" id="qrNone">全部清除</button></div>
      <div class="qr-stocks">${G.codes.map(c => { const x = st[c] || {code: c, name: ""}, k = qrPick.indexOf(c);
        return `<label class="qr-stk ${k >= 0 ? "on" : ""}" title="${x.bf ? "補抓：只有逐筆，沒有五檔" : "錄影：逐筆＋五檔"}"><input type="checkbox" data-c="${c}" ${k >= 0 ? "checked" : ""}>
          ${k >= 0 ? `<b class="qr-slot">${String.fromCharCode(65 + (k / Q_N | 0))}${k % Q_N + 1}</b>` : ""}${x.name}(${c})${x.bf ? `<span class="qr-bf">補</span>` : ""}</label>`; }).join("") || `<span class="k">這組沒有股票</span>`}</div>
      <div class="qr-foot"><span class="k">可以跨族群勾，勾選順序就是格子順序，每 4 檔一組：已選 ${n} 檔 → ${Math.ceil(n / Q_N)} 組</span>
        <button class="btn" id="qrGo" ${n ? "" : "disabled"}>▶ 載入重播</button></div></div>`;
  const m = $("qrPick");
  m.querySelector(".qr-days").scrollTop = top;
  m.querySelectorAll("[data-d]").forEach(d => d.onclick = () => { if (qrDay !== d.dataset.d) { qrDay = d.dataset.d; qrPick = []; qrGrpK = ""; } qrPickDraw(); });
  m.querySelectorAll("[data-g]").forEach(d => d.onclick = () => { qrGrpK = d.dataset.g; qrPickDraw(); });
  m.querySelectorAll("[data-c]").forEach(cb => cb.onchange = () => {
    const c = cb.dataset.c; qrPick = qrPick.filter(x => x !== c); if (cb.checked) qrPick.push(c); qrPickDraw(); });
  $("qrAll").onclick = () => { qrPick = [...qrPick, ...G.codes.filter(c => !qrPick.includes(c))]; qrPickDraw(); };
  $("qrGNone").onclick = () => { qrPick = qrPick.filter(c => !G.codes.includes(c)); qrPickDraw(); };
  $("qrNone").onclick = () => { qrPick = []; qrPickDraw(); };
  $("qrGo").onclick = () => { m.classList.remove("open"); qRepLoadPick(); };
}
document.addEventListener("click", () => { for (const id of ["qrPick", "qrBf"]) { const m = $(id); if (m) m.classList.remove("open"); } });

// ⚙ 每日補抓：族群清單一行一個「族群=代號,代號」，收盤後（預設 13:35）選股王自己跑 tools/backfill_ticks.py
async function qrBfDraw(){
  let j;
  try { j = await api("/api/rt/bf"); } catch(e) { j = null; }
  if (!j || j.groups === undefined) { $("qrBf").innerHTML = `<div style="padding:10px">要重開選股王才有這個功能</div>`; return; }
  $("qrBf").innerHTML = `<div class="qr-right">
    <div><b>每日補抓族群</b> <span class="k">一行一個族群：<code>族群=代號,代號,代號</code>；同一檔可以放好幾個族群；# 開頭 = 先不補</span></div>
    <textarea id="qrBfTxt" spellcheck="false" placeholder="AI伺服器=2382,3231,2356&#10;記憶體=2408,2344">${(j.groups || "").replace(/</g, "&lt;")}</textarea>
    <div class="qr-foot"><span><label><input type="checkbox" id="qrBfOn" ${j.on ? "checked" : ""}> 每個交易日</label>
        <input type="time" id="qrBfTime" value="${j.time || "13:35"}"> 自動補抓
        <span class="k" id="qrBfMsg">${j.running ? "補抓中…" : (j.msg || "")}</span></span>
      <span><button class="btn ghost" id="qrBfSave">存檔</button> <button class="btn" id="qrBfRun" ${j.running ? "disabled" : ""}>存檔並立刻補抓</button></span></div></div>`;
  const body = run => ({bf_groups: $("qrBfTxt").value, bf_time: $("qrBfTime").value, bf_on: $("qrBfOn").checked, run});
  $("qrBfSave").onclick = async () => { await post("/api/rt/bf", body(false)); $("qrBfMsg").textContent = "已存"; };
  $("qrBfRun").onclick = async () => {
    const r = await post("/api/rt/bf", body(true));
    if (r && r.error) return alert(r.error);
    $("qrBfMsg").textContent = "補抓中…（每 10 檔約 1 分鐘）"; $("qrBfRun").disabled = true;
    const poll = async () => { const k = await api("/api/rt/bf"); if (k.running) return setTimeout(poll, 5000);
      $("qrBfMsg").textContent = k.msg; $("qrBfRun").disabled = false; qrList = await api("/api/rt/recordings"); };
    setTimeout(poll, 5000);
  };
}

// 把勾的股票從各自的錄影檔拿出來，合成一段重播（每檔只留自己的逐筆／五檔）
async function qRepLoadPick(){
  if (!qrPick.length) return;
  qRepPause();
  const st = qrStocks(qrDay);
  const codes = qrPick.filter(c => st[c]), bySrc = {};
  for (const c of codes) (bySrc[st[c].src] = bySrc[st[c].src] || []).push(c);
  $("qrNow").textContent = `讀取中…（${Object.keys(bySrc).length} 個檔）`;
  const meta = {k: "meta", codes, names: {}, ref: {}, shares: {}, t: Infinity}, byCode = {};
  for (const [src, cs] of Object.entries(bySrc)) {
    const ev = await api("/api/rt/recording/" + src + "?codes=" + cs.join(","));   // 後端會先濾掉別檔（舊版後端整個回傳，這裡再濾一次）
    const m = ev.find(e => e.k === "meta") || {};
    meta.t = Math.min(meta.t, m.t || Infinity);
    for (const c of cs) { meta.names[c] = (m.names || {})[c] || ""; meta.ref[c] = (m.ref || {})[c]; meta.shares[c] = (m.shares || {})[c]; byCode[c] = []; }
    for (const e of ev) if (byCode[e.c] && cs.includes(e.c)) byCode[e.c].push(e);
  }
  let t1 = meta.t + 1;
  for (const c in byCode) for (const e of byCode[c]) if ((e.k === "t" || e.k === "b") && e.t > t1) t1 = e.t;
  const slots = [...codes, ...Array(Q_REP_MIN).fill("")].slice(0, Math.max(Q_REP_MIN, Math.ceil(codes.length / Q_N) * Q_N));
  qRep = {name: qrDay, meta, byCode, slots, t0: meta.t, t1, t: meta.t, playing: false, speed: 20, grp: 0};
  for (const k in dtSeen) delete dtSeen[k];
  $("qrNow").textContent = `${qrMD(qrDay)}・${codes.length} 檔`;
  qRepPanes();
  $("qrCtl").style.display = "";
  const sl = $("qrSlider"); sl.min = qRep.t0; sl.max = t1; sl.value = qRep.t0;
  sl.oninput = () => { qRep.t = +sl.value; qRepRender(); };
  $("qrPlay").onclick = () => qRep.playing ? qRepPause() : qRepPlay();
  $("qrSpeed").onchange = e => qRep.speed = +e.target.value;
  qRepRender();
}
// 重播時切換 A／B 組：重建四格，時間軸不動
function qRepPanes(){
  const {slots, grp} = qRep;
  qCharts.forEach(c => c && c.chart.remove()); qCharts = Array(Q_N).fill(null);
  $("qb").innerHTML = [...Array(Q_N).keys()].map(i => qPaneHTML(i, slots[grp * Q_N + i], true)).join("");
  $("qrGrp").innerHTML = slots.slice(Q_N).some(Boolean) ? qGrpHTML(slots, grp, "qrGrpBtns") : "";   // 組數 = 勾幾檔 ÷ 4
  $("qrGrp").querySelectorAll("[data-g]").forEach(b => b.onclick = () => { qRep.grp = +b.dataset.g; qRepPanes(); qRepRender(); });
}
function qRepPlay(){
  if (qRep.t >= qRep.t1) qRep.t = qRep.t0;
  qRep.playing = true; $("qrPlay").textContent = "⏸ 暫停";
  const step = () => {
    if (!qRep || !qRep.playing) return;
    qRep.t = Math.min(qRep.t1, qRep.t + qRep.speed * 0.25);
    $("qrSlider").value = qRep.t; qRepRender();
    if (qRep.t >= qRep.t1) return qRepPause();
    qRep.timer = setTimeout(step, 250);
  };
  step();
}
function qRepPause(){ if (!qRep) return; qRep.playing = false; clearTimeout(qRep.timer); const b = $("qrPlay"); if (b) b.textContent = "▶ 播放"; }
function qRepRender(){
  const {meta, byCode, t} = qRep;
  $("qrTime").textContent = qHM(Math.floor(t), true);
  qRep.slots.slice(qRep.grp * Q_N, qRep.grp * Q_N + Q_N).forEach((code, i) => {
    if (!code) return qPaneDraw(i, null);
    let ticks = [], best5 = null;
    for (const e of byCode[code] || []) {
      if (e.k === "h") ticks = ticks.concat(e.ticks.filter(x => x[0] <= t));
      else if (e.k === "t" && e.t <= t) ticks.push([e.t, e.p, e.q, e.b, e.a, e.ms]);
      else if (e.k === "b" && e.t <= t) best5 = e;
    }
    const by = {};
    for (const x of ticks) {
      const m = x[0] - x[0] % 60, b = by[m];
      if (!b) by[m] = [m, x[1], x[1], x[1], x[1], x[2]];
      else { b[2] = Math.max(b[2], x[1]); b[3] = Math.min(b[3], x[1]); b[4] = x[1]; b[5] += x[2]; }
    }
    const bars = Object.values(by).sort((a, b) => a[0] - b[0]).map(b => [...b.slice(0, 5), b[5]]);
    const [st, cum] = qTickStats(ticks);
    qPaneDraw(i, {code, name: meta.names[code], ref: meta.ref[code], q: null, best5, st, ticksAll: ticks, now: t, shares: (meta.shares || {})[code],
                  ticks: ticks.slice(-Q_TK).map((x, k) => [...x.slice(0, 6), cum[cum.length - Math.min(Q_TK, ticks.length) + k]]), bars});
  });
}

$("qGridBtn").onclick = e => { e.stopPropagation(); $("qGridMenu").classList.toggle("open"); };
document.addEventListener("click", e => { if (!e.target.closest("#qGridMenu")) $("qGridMenu").classList.remove("open"); });
$("qCapBtn").onclick = () => $("btnCapital").click();
$("qRecBtn").onclick = qRecToggle;
$("qDtCfg").innerHTML = dtCfgHTML(); dtCfgBind();
$("qFullBtn").onclick = () => qFullToggle();
