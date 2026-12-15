"""15a／13a／09 專題（＋比較模式）、燈後要等多久、停損放多寬、開盤 3 分判斷多空 → analysis/當沖神器_15a13a09專題_20261216.pdf"""
import os, json, subprocess, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); O = os.path.join(HERE, "out"); C = os.path.join(HERE, "cache")
TIPS = json.load(open(os.path.join(C, "tips.json"), encoding="utf-8"))
M = ["p15a", "p15", "p13a", "p13", "p09a", "p09", "p28", "p03", "p25", "p10"]
NM = {m: TIPS[m]["name"] for m in M if m in TIPS}; NM.update({"p15a": "推15a 平衡・評分＋確認＋反彈頂", "p13a": "推13a 小哥式・轉弱後確認＋反彈頂", "p09a": "推09a 平衡・轉弱後確認＋反彈頂"})
STAR = {"p15a", "p15", "p13a", "p13", "p09a", "p09"}
f = lambda x, d=1: "–" if x is None or not np.isfinite(x) else f"{x:.{d}f}"
def T(head, rows, hl=()):
    h = "<table><tr>" + "".join(f"<th>{x}</th>" for x in head) + "</tr>"
    for i, r in enumerate(rows): h += f'<tr{" class=hl" if i in hl else ""}>' + "".join(f'<td{" class=l" if j == 0 else ""}>{x}</td>' for j, x in enumerate(r)) + "</tr>"
    return h + "</table>"
# 1 成績
A = pd.read_csv(os.path.join(O, "score_a.csv"), dtype={"var": str}); PK = {"p15a": "p15a_5", "p13a": "p13a_21", "p09a": "p09a_20"}
A["m"] = A["mode"].map({v: k for k, v in PK.items()}).fillna(A["mode"]); A = A[A.m.isin(M)].set_index(["m", "seg"])
r1 = []; hl1 = []
for i, m in enumerate(M):
    v, t = A.loc[(m, "驗證")], A.loc[(m, "調參")]
    r1.append([NM[m], f(v.perday, 2), f(v.top, 0), f(t.top, 0), f(v.win, 0), f(t.win, 0), f(v.r15x, 2), f(v.wash, 0), f(v.catch, 0), f(v.c_main, 0), f(v.c_reb, 0), f(v.gap, 2), f(v.cont, 0)])
    if m in STAR: hl1.append(i)
T1 = T(["模式", "每檔每天", "在頂% 驗證", "在頂% 調參", "勝率% 驗證", "勝率% 調參", "15分跌 扣基準", "被洗%", "抓頂%", "抓主峰%", "抓反彈頂%", "離頂%", "再創高%"], r1, hl1)
# 2 各日期
P = pd.read_csv(os.path.join(O, "s3_bydate.csv"), header=[0, 1], index_col=0)
G = ["調參(11/02~12/11)", "12/09、12/11", "12/14", "12/15"]
T2 = T(["模式"] + [f"{g}<br>在頂%／勝率%（顆）" for g in G], [[NM[m]] + [f"{f(P.loc[m, ('top', g)], 0)}／{f(P.loc[m, ('win', g)], 0)}（{int(P.loc[m, ('n', g)])}）" for g in G] for m in M], [i for i, m in enumerate(M) if m in STAR])
# 3 等幾秒
E = pd.read_pickle(os.path.join(C, "s3_entry.pkl")); E = E[E.took]
E["g"] = np.where(E.seg == "調參", "調參", np.where(E.key.str[:8] == "20261215", "12/15", "12/09+11"))
R = ["立刻", "等10秒", "等30秒", "等60秒", "等2分", "30秒沒創新高", "60秒沒創新高", "跌破燈價0.2%", "跌破燈價0.4%"]
take = pd.read_csv(os.path.join(O, "s3_entry.csv")).groupby("rule")["take"].mean()
g3 = E.groupby(["rule", "g"]).net.mean().unstack(); u3 = E.groupby("rule").up5.median(); u75 = E.groupby("rule").up5.quantile(.75); w3 = E.groupby("rule").wait.median(); sl = E.groupby("rule").slip.mean()
T3 = T(["進場方式", "實際等幾秒（中位）", "有進場的燈%", "比燈後馬上進貴多少%", "進場後 5 分內先往上刷（中位／前25%）", "每筆淨損益 調參", "12/09+11", "12/15"],
       [[r, f(w3[r], 0), f(take[r], 0), f(sl[r], 2), f"{f(u3[r], 2)}／{f(u75[r], 2)}", f(g3.loc[r, '調參'], 2), f(g3.loc[r, '12/09+11'], 2), f(g3.loc[r, '12/15'], 2)] for r in R], [1])
x = E[E["rule"].isin(["立刻", "等10秒", "等60秒", "等2分"])].pivot_table(index="mode", columns=["g", "rule"], values="net")
T3b = T(["模式", "調參 立刻", "調參 等10秒", "調參 等2分", "12/09+11 立刻", "等10秒", "等2分", "12/15 立刻", "等10秒", "等2分"],
        [[NM[m]] + [f(x.loc[m, (g, r)], 2) for g in ("調參", "12/09+11", "12/15") for r in ("立刻", "等10秒", "等2分")] for m in M], [i for i, m in enumerate(M) if m in STAR])
# 4 停損
S = pd.read_pickle(os.path.join(C, "s3_stop.pkl")); SS = ["停損0.6%", "停損1%", "停損1.5%", "停損2%", "高點+0.3%", "高點+0.6%"]
s4 = S.pivot_table(index=["seg", "rule"], columns="stop", values="net"); base = pd.read_csv(os.path.join(O, "s3_base_stop.csv"), index_col=0)
T4 = T(["段", "進場", *SS], [[seg, r] + [f(s4.loc[(seg, r), s], 2) for s in SS] for seg in ("調參", "驗證") for r in ("立刻", "等10秒", "等60秒")], [1, 4])
s4m = S[S.rule == "等10秒"].pivot_table(index="mode", columns=["seg", "stop"], values="net")
T4b = T(["模式（等10秒進場）", "調參 停損1%", "調參 停損1.5%", "調參 停損2%", "驗證 停損1%", "驗證 停損1.5%", "驗證 停損2%"],
        [[NM[m]] + [f(s4m.loc[m, (seg, s)], 2) for seg in ("調參", "驗證") for s in ("停損1%", "停損1.5%", "停損2%")] for m in M], [i for i, m in enumerate(M) if m in STAR])
# 5 a 版多出來的燈
XA = {"p15a": ((184, .115, 114, -.400), (340, .181, 290, -.437)), "p13a": ((104, .153, 48, -.398), (216, .310, 135, -.197)), "p09a": ((119, .108, 70, -.478), (245, .340, 192, -.214))}
T5 = T(["a 版", "調參：跟原版一起亮的燈（顆／每筆）", "調參：a 版多出來的燈", "驗證：跟原版一起亮的燈", "驗證：a 版多出來的燈"],
       [[NM[m]] + [f"{a}顆／{b:+.2f}%" for a, b in ((d[0], d[1]), (d[2], d[3]))] + [f"{a}顆／{b:+.2f}%" for a, b in ((e[0], e[1]), (e[2], e[3]))] for m, (d, e) in XA.items()])
# 6 開盤
OP = pd.read_csv(os.path.join(O, "s3_open.csv")); OP = OP[OP.n >= 15].sort_values("x60", ascending=False)
T6 = T(["模式", "方向", "檔日", "幾天", "第一顆燈（開盤後幾分）", "到10點 猜對%", "到10點 往猜的方向走%", "扣同日平均 30分", "60分", "到收盤", "扣同日平均60分 調參（檔日）", "驗證"],
       [[r["name"], r.side, int(r.n), int(r.ndays), f(r.tmed, 1), f(r.hit60, 0), f(r.avg60, 2), f(r.x30, 2), f(r.x60, 2), f(r.xc, 2), f"{f(r.x60_t, 2)}（{int(r.n_t)}）", f(r.x60_v, 2)] for _, r in OP.iterrows()])
CSS = open(os.path.join(HERE, "build_extra.py"), encoding="utf-8").read().split('CSS = """')[1].split('"""')[0]
g = lambda r, c: g3.loc[r, c]
H = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>
<h1>推15a／推13a／推09（＋原版）專題：成績、燈後要等多久、停損多寬、開盤 3 分判斷多空</h1>
<div class="sub">2026-12-16｜同一批錄影（調參段 99 檔日、驗證段 245 檔日；12/16 今天的錄影還沒有，所以你今天的模擬單沒在裡面）｜只看買盤竭盡＝放空｜放空損益扣來回成本 0.25%（證交稅 0.15%＋手續費約 3 折）｜橘底 = 這次的主角</div>
<div class="box"><b>重點</b><ol>
<li><b>「先往上刷一小段」是常態</b>：不管哪個模式，燈亮後馬上空，5 分鐘內先往上刷的中位數 {f(u3['立刻'],2)}%、四分之一的單刷超過 {f(u75['立刻'],2)}%。停損 1% 會被洗掉 4~5 成。</li>
<li><b>要不要等：等 10 秒（1~2 根 5 秒格）最好，等 1 分鐘以上只有在弱勢日有用</b>。等 10 秒是唯一三段資料都比「立刻」好的（每筆 {f(g('立刻','調參'),2)}→{f(g('等10秒','調參'),2)}%、{f(g('立刻','12/09+11'),2)}→{f(g('等10秒','12/09+11'),2)}%、{f(g('立刻','12/15'),2)}→{f(g('等10秒','12/15'),2)}%）。等 2 分在 12/15（整天往下）很好（{f(g('等2分','12/15'),2)}%），但在調參段和 12/09、12/11 都變差（{f(g('等2分','調參'),2)}%、{f(g('等2分','12/09+11'),2)}%）——行情強的日子，等越久越可能錯過、或被拉上去。</li>
<li><b>不要等「跌破燈價」才空</b>：等跌破 0.2% 再空，每筆反而更差（三段都比立刻差），因為跌破後常常反彈回來刷停損。</li>
<li><b>停損放寬到 1.5~2% 比 1% 好</b>，兩段一致（等 10 秒進場：停損 1% {f(s4.loc[('調參','等10秒'),'停損1%'],2)}／{f(s4.loc[('驗證','等10秒'),'停損1%'],2)}% → 1.5% {f(s4.loc[('調參','等10秒'),'停損1.5%'],2)}／{f(s4.loc[('驗證','等10秒'),'停損1.5%'],2)}%，調參／驗證）。代價是單筆虧損變大，部位要相對縮小。</li>
<li><b>原版推15、推13、推09 拿來放空是賺的，a 版多出來的燈是虧的</b>：等 10 秒、停損 1.5%，推15 每筆 {f(s4m.loc['p15',('調參','停損1.5%')],2)}／{f(s4m.loc['p15',('驗證','停損1.5%')],2)}%、推13 {f(s4m.loc['p13',('調參','停損1.5%')],2)}／{f(s4m.loc['p13',('驗證','停損1.5%')],2)}%、推09 {f(s4m.loc['p09',('調參','停損1.5%')],2)}／{f(s4m.loc['p09',('驗證','停損1.5%')],2)}%（亂空基準 {f(base.loc['調參','n15'],2)}／{f(base.loc['驗證','n15'],2)}%）。但 a 版「原版沒亮、a 版才亮」的反彈燈，每筆 −0.20~−0.48%，比亂空還差。<b>更正上一份 PDF</b>：a 版的反彈燈「在頂」雖然有 3~4 成，但反彈頂之後跌得少、又常常再被拉上去，<b>不適合直接進場，只適合當提醒</b>。</li>
<li><b>你感覺 15 和 15a 準，有道理但要分開看</b>：12/15 推15 在頂 {f(P.loc['p15',('top','12/15')],0)}%、勝率 {f(P.loc['p15',('win','12/15')],0)}%（亂亮在頂只有約 4%）；推15a 在頂 {f(P.loc['p15a',('top','12/15')],0)}%。12/14 只有 8 檔錄影，推15 只亮 8 顆、推15a 15 顆，樣本太少不能下結論。放空進場用推15（或推13、推09），推15a 只當提醒。</li>
<li><b>開盤 3 分內判斷多空：目前沒有一個模式可以用</b>。推09／推10／推15 在 09:03 前亮買盤竭盡的檔日，到 10 點扣掉同一天平均還多跌 0.8%，但只有 26~29 檔日、5 天，而且調參段那 5 檔是反的（−1.4%）。09:03 前亮賣盤竭盡（看多）的反而更常繼續跌（猜對只有 12~22%），<b>開盤的賣盤竭盡不能拿來做多</b>。簡單的開盤 3 分指標（比開盤高或低、外盤比、跳空）扣同日平均後也都在 ±0.3% 內，沒有方向性。</li>
</ol></div>
<h2>0. 每個成績標準的意思</h2>
<table><tr><th>標準</th><th>白話</th></tr>
<tr><td class=l>真拉升、真的頂</td><td class=l>用 5 秒價找波段：從低點漲 ≥2%（昨收的 %）、之後又跌 ≥1.5%，這個高點才算「真的頂」。小波動不算。</td></tr>
<tr><td class=l>在頂%</td><td class=l>這個模式亮的燈，有幾成亮在真的頂附近（頂的前後 5 分鐘內、價格差 ≤0.6%）。<b>越高 = 燈越準</b>。亂亮的基準約 4%。</td></tr>
<tr><td class=l>抓頂%</td><td class=l>反過來看：所有真的頂裡，有幾成被這個模式至少一顆燈抓到。<b>越高 = 越不會漏</b>。抓主峰／抓反彈頂 = 分開算（主峰 = 離當時今日最高 1.5% 內；反彈頂 = 比當時今日最高低 1.5% 以上）。</td></tr>
<tr><td class=l>勝率%</td><td class=l>燈亮後 30 分鐘內，價格「先跌 1%」才「漲 0.5%」的比例（先跌到就算贏）。亂亮的基準約 24~30%。</td></tr>
<tr><td class=l>15分跌 扣基準</td><td class=l>燈亮後 15 分鐘平均跌幾 %（昨收的 %），扣掉「同一段資料每分鐘亂亮一顆」的平均。扣掉是因為 12/15 整天往下，不扣會讓每個模式看起來都很好。</td></tr>
<tr><td class=l>被洗%</td><td class=l>燈亮後 30 分鐘內，價格又漲到燈價 +1% 的比例 = 停損 1% 會被打到的比例。<b>越低越好</b>。</td></tr>
<tr><td class=l>離頂%</td><td class=l>燈的價格比「前後 30 分鐘內最高價」低幾 %（中位數）。0 = 剛好空在最高點。</td></tr>
<tr><td class=l>再創高%</td><td class=l>燈亮後 15 分鐘內又比之前 45 分鐘的最高再高 0.5% 的比例 = 空太早、行情還沒走完。<b>越低越好</b>。</td></tr>
<tr><td class=l>每檔每天</td><td class=l>平均一檔股票一天亮幾顆買盤竭盡。</td></tr>
<tr><td class=l>先往上刷</td><td class=l>（這次新加）進場後 5 分鐘內最高價比進場價高幾 %（進場價的 %）。就是你說的「空完先往上刷一小段」。</td></tr>
<tr><td class=l>每筆淨損益</td><td class=l>（這次新加）模擬放空：停利 1.5%、停損 1%（第 4 節另外比停損寬度）、最多抱 30 分鐘或到 13:25，扣成本 0.25% 之後平均每筆賺幾 %（進場價的 %）。</td></tr>
<tr><td class=l>調參段／驗證段</td><td class=l>調參段 = 模式當初就是用這 99 檔日調出來的（成績會偏好）；驗證段 = 模式沒看過的 245 檔日（12/09、12/11 共 90、12/15 共 155），<b>以驗證段為主</b>。</td></tr></table>
<h2 class="pb">1. 成績總表</h2>
{T1}
<p class="small">15 分跌扣基準、被洗、抓頂、離頂、再創高都是驗證段。推15a／推13a／推09a 抓的頂比原版多（尤其反彈頂），但在頂、勝率都比原版低。</p>
<h2>2. 各日期成績（在頂%／勝率%，括號是燈數）</h2>
{T2}
<p class="small">12/14 只有 8 檔錄影（在調參段裡），每個模式只亮 3~15 顆，看看就好。</p>
<h2 class="pb">3. 看到燈要不要等？（10 個模式合起來；停損 1%、停利 1.5%）</h2>
{T3}
<p class="small">「30／60 秒沒創新高」= 燈亮後等到連續 30／60 秒沒有再創新高才空（最多等 10 分鐘）。「跌破燈價」= 燈後 2 分鐘內跌破燈價 0.2%／0.4% 才空，沒跌破就不做。</p>
{T3b}
<h2 class="pb">4. 停損要放多寬？（停利 1.5%，每筆淨損益 %）</h2>
{T4}
<p class="small">「高點+0.3%」= 停損放在燈前 1 分鐘最高價再上去 0.3%（中位數離進場價 0.9%）。亂空基準（每 2 分鐘亂空一次）：停損 1% {f(base.loc['調參','n1'],2)}／{f(base.loc['驗證','n1'],2)}%、1.5% {f(base.loc['調參','n15'],2)}／{f(base.loc['驗證','n15'],2)}%、2% {f(base.loc['調參','n2'],2)}／{f(base.loc['驗證','n2'],2)}%（調參／驗證）。</p>
{T4b}
<h2 class="pb">5. a 版多出來的燈拿來放空：虧（等 10 秒、停損 1.5%）</h2>
{T5}
<p class="small">「跟原版一起亮」= 原版同一檔前後 1 分鐘內也有亮。</p>
<h2>6. 開盤 3 分內判斷多空（09:03 前第一顆竭盡燈；買盤竭盡 = 看空、賣盤竭盡 = 看多；只列 ≥15 檔日的）</h2>
{T6}
<p class="small">344 檔日裡 09:03→10:00 有 74% 是跌的（樣本偏弱，尤其 11/19、12/14、12/15），所以「猜對%」看空一定很高；要看「扣同日平均」：同一天所有股票平均的走勢扣掉，剩下的才是燈的功勞。</p>
<div class="warn"><b>怎麼用</b>：放空進場看推15、推13、推09（原版）亮的燈，等 10 秒左右（1~2 根 5 秒格），停損放 1.5% 左右、部位縮小；推15a、推13a、推09a 多出來的反彈燈只當「注意這檔又到高點了」的提醒，要等原版也亮再進。弱勢日（大盤一路往下）可以等更久（1~2 分），強勢日不要等。開盤 3 分內不要靠竭盡燈判斷方向，開盤的賣盤竭盡更不能做多。<br>
<b>限制</b>：驗證段只有 3 天、12/15 一天就占 155 檔日；損益模擬用 5 秒格最後成交價進場，沒算滑價；開盤 3 分的樣本每個模式只有 15~130 檔日、4~15 天。</div>
</body></html>"""
open(os.path.join(HERE, "report_s3.html"), "w", encoding="utf-8").write(H)
out = os.path.abspath(os.path.join(HERE, "..", "當沖神器_15a13a09專題_20261216.pdf"))
chrome = next(p for p in [r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"] if os.path.exists(p))
subprocess.run([chrome, "--headless", "--disable-gpu", "--allow-file-access-from-files", "--no-pdf-header-footer", f"--print-to-pdf={out}",
                "file:///" + os.path.join(HERE, "report_s3.html").replace("\\", "/")], check=True, capture_output=True)
print(out, os.path.getsize(out))
print(g3.round(3)); print(u3.round(2), u75.round(2))
