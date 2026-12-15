// ---------- ⭐ 選股過濾（籌碼整理 → 選股過濾）：收盤後篩竭盡放空優先股 ----------
// 後端 scrfilter.py；規則來源 analysis/竭盡放空_高點後大段跌幅研究_20261215.pdf
let SFD = null, sfDate = "", sfMinVol = +lsGet("sfMinVol", 500) || 500, sfPoll = null;
const SF_SEC = [
  ["s7", "⑦ 過熱指標（11 個旗標中 ≥3 個）", "研究：高點後平均跌 5.2～6.2%（一般 4.1%）；10:00 前出現竭盡空下去平均 +1.1%。紅星＝跟下面 ①～⑥ 重疊"],
  ["s1", "① 連續漲停 ≥2 天", "隔天<b>沒開高（&lt;2%）</b>最好空：69% 高點後跌 ≥4%；開低更好。<b>開盤就漲停／開 ≥7% 不要空</b>（收盤還鎖 50～83%）"],
  ["s2", "② 凱基城中／凱基站前／台新松德／統一南京 買超 ≥ 成交量 3%", "隔天高點後跌幅比一般分點大買再深 0.3～0.8%；凱基城中最穩"],
  ["s3", "③ 融資增 ≥5% 且 當日大紅（漲 ≥5%）", "研究：前段 +0.84／後段 +0.72（比基準多跌幾 %）；融資大增單獨出現沒效果，要配大紅"],
  ["s4", "④ 主力買超 ≥5% 量 但 外資賣超 ≥5% 量", "研究：前段 +0.48／後段 +0.89"],
  ["s5", "⑤ 收漲 ≥3% 但 主力賣超 ≥5% 量（拉高出貨）", "研究：前段 +0.41／後段 +0.71"],
  ["s6", "⑥ 證交所／櫃買公布注意股", "研究：+0.80／+1.02；<b>週轉率類最強（黃星）</b> +1.04／+1.41。處置中的反而跌得淺"],
];
const sfStar = r => r.star === "r" ? `<span title="過熱且跟 ①～⑥ 重疊" style="color:#ff4d4f">★</span>` : r.star === "y" ? `<span title="${r.att ? "週轉率類注意" : "①②③ 重疊"}" style="color:#f2c200">★</span>` : "";
const sfAtt = t => (t || "").replace(/<[^>]+>/g, "").replace(/最近/g, "").slice(0, 70);
function sfCols(k){
  const base = [["", r => `<td>${sfStar(r)}</td>`], ["代號", chCode], ["名稱", chName], ["收盤", r => `<td>${fmt(r.close)}</td>`],
    ["漲跌", r => `<td>${chP(r.ret)}</td>`], ["量(張)", r => `<td>${chL(r.vol)}</td>`],
    ["過熱", r => `<td>${r.hot >= 3 ? `<b class="up">${r.hot}</b>` : r.hot}</td>`]];
  const also = ["也在", r => `<td style="text-align:left">${(r.also || []).join("、")}</td>`];
  const ex = {
    s7: [["旗標", r => `<td style="text-align:left;white-space:normal;max-width:360px">${r.flags.join("、")}</td>`], ["也在（重疊）", r => `<td style="text-align:left">${(r.also || []).map(x => `<b>${x}</b>`).join("、")}</td>`]],
    s1: [["連板", r => `<td><b>${r.nlu}</b> 天</td>`], also],
    s2: [["分點買超", r => `<td style="text-align:left">${r.br4.map(b => `${b[0]} ${chL(b[1])}張（${b[2]}%）`).join("<br>")}</td>`], also],
    s3: [["融資增", r => `<td>${chP(r.m_p, 1)}</td>`], also],
    s4: [["主力", r => `<td>${chP(r.mf_p, 1)}</td>`], ["外資", r => `<td>${chP(r.fi_p, 1)}</td>`], ["投信", r => `<td>${chP(r.it_p, 1)}</td>`]],
    s5: [["主力", r => `<td>${chP(r.mf_p, 1)}</td>`], ["外資", r => `<td>${chP(r.fi_p, 1)}</td>`]],
    s6: [["週轉", r => `<td>${r.turn == null ? "–" : fmt(r.turn, 1) + "%"}</td>`], ["注意內容", r => `<td style="text-align:left;white-space:normal;max-width:420px" class="k">${sfAtt(r.att)}</td>`]],
  }[k];
  return [...base, ...ex];
}
function sfStatusHtml(st){
  const p = st.parts || {}, ok = (k, wait) => p[k] ? "✅" : `⏳<span class="k">${wait}</span>`;
  const run = st.running ? `⏳ ${st.msg} ${st.progress || ""}` : (st.last ? `上次更新 ${st.last}` : "");
  return `法人 ${ok("inst", "約 17 點")}｜融資 ${ok("margin", "約 21～22 點")}｜注意股 ${ok("att", "約 21 點後才算齊")}｜四分點 ${ok("branch", "傍晚")}｜主力 ${ok("mf", "要先有法人")}
    　${st.complete ? "<b class='down'>資料齊全</b>" : "<span class='k'>還沒齊：晚上 7:10 起每 20 分鐘自動更新，齊了就停</span>"}
    ${run ? "｜" + run : ""}${st.error ? `｜<span class="up">❌ ${st.error}</span>` : ""}`;
}
async function sfShow(force){
  if (!SFD || force || (sfDate && SFD.date !== sfDate)) {
    if (!SFD) $("chBody").innerHTML = `<div class="k" style="padding:20px">整理選股過濾中…</div>`;
    try { SFD = await api(`/api/scr?min_vol=${sfMinVol}` + (sfDate ? "&date=" + sfDate : "")); }
    catch(e) { $("chBody").innerHTML = `<div class="k" style="padding:20px">載入失敗：${e}</div>`; return; }
  }
  if (chTab !== "scr") return;
  const S = SFD;
  if (S.error) { $("chBody").innerHTML = `<div class="k" style="padding:20px">${S.error}</div>`; return; }
  $("chDate").innerHTML = S.dates.map(d => `<option ${d === S.date ? "selected" : ""}>${d}</option>`).join("");
  const sec = ([k, title, note]) => `<div class="lu-box"><div class="lu-title">${title}　<span class="k">${(S.sec[k] || []).length} 檔</span></div>
      <div class="k" style="margin:-2px 0 6px">${note}</div><div class="ch-scroll">${chTable(sfCols(k), S.sec[k] || [])}</div></div>`;
  $("chBody").innerHTML = `
    <div class="lu-box brief-sum"><div class="lu-title">⭐ 選股過濾（竭盡放空優先）${S.date}　<span class="k">隔天盤中出現買盤竭盡時，這些股票比較容易跌一大段</span>
      <span class="tfbar" style="position:static;display:inline-flex;float:right"><button id="scrUpd">🔄 更新</button></span></div>
      <div id="scrSt" style="margin:4px 0">${sfStatusHtml(S.status)}</div>
      <div class="k">成交量 ≥ <input id="scrMv" type="number" value="${sfMinVol}" step="100" style="width:70px"> 張（${S.n_univ} 檔）｜
        <span style="color:#f2c200">★</span> 黃星＝①②③ 同時出現兩項以上、或週轉率類注意股｜<span style="color:#ff4d4f">★</span> 紅星＝過熱而且跟 ①～⑥ 重疊（「也在」欄寫重疊什麼）｜
        研究也發現：<b>10:00 前</b>的竭盡才容易有大段；處置中、法人連賣、月線下的股票拉上去回不深</div></div>
    ${SF_SEC.map(sec).join("")}`;
  document.querySelectorAll("#chBody .ch-c").forEach(e => e.onclick = () => { showPage("macd"); setTimeout(() => select(e.dataset.c), 300); });
  $("scrMv").onchange = e => { sfMinVol = Math.max(0, +e.target.value || 0); try { localStorage.setItem("sfMinVol", sfMinVol); } catch(err) {} sfShow(true); };
  $("scrUpd").onclick = async () => { await post("/api/scr/update", {date: S.date}); sfWatch(); };
  if (S.status.running) sfWatch();
}
function sfWatch(){
  clearTimeout(sfPoll);
  sfPoll = setTimeout(async () => {
    let st; try { st = await api("/api/scr/status" + (SFD ? "?date=" + SFD.date : "")); } catch(e) { return; }
    if (chTab !== "scr") return;
    if ($("scrSt")) $("scrSt").innerHTML = sfStatusHtml(st);
    if (st.running) sfWatch(); else sfShow(true);
  }, 2500);
}
// 每 5 分鐘看一次：背景自動更新抓到新資料 → 開著這個分頁就重畫
setInterval(async () => {
  if (!SFD || window.CUR_PAGE !== "chips" || chTab !== "scr" || (sfDate && sfDate !== SFD.dates[0])) return;
  let st; try { st = await api("/api/scr/status"); } catch(e) { return; }
  if (!st.running && (st.date !== SFD.date || JSON.stringify(st.done) !== JSON.stringify(SFD.status.done) || st.parts.margin !== SFD.status.parts.margin)) sfShow(true);
}, 300000);
