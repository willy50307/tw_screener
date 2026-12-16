"""推13a 放空 × Acer2266 跳空 SOP（DUET 整理 PDF 的定義）→ analysis/推13a放空_跳空SOP回測_20261216.pdf"""
import os, subprocess, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); O = os.path.join(HERE, "out")
CSS = open(os.path.join(HERE, "..", "exh_cmp", "build_extra.py"), encoding="utf-8").read().split('CSS = """')[1].split('"""')[0]
T = pd.read_pickle(os.path.join(HERE, "cache", "trades_gap.pkl")).sort_values("t")
D = pd.read_csv(os.path.join(O, "tx_gap_sop.csv"), dtype={"d": str}).set_index("d")
f = lambda x, d=2: "–" if x is None or not np.isfinite(x) else f"{x:.{d}f}"
def tab(head, rows, hl=(), bad=()):
    h = "<table><tr>" + "".join(f"<th>{x}</th>" for x in head) + "</tr>"
    for i, r in enumerate(rows):
        c = " class=hl" if i in hl else (' style="background:#fde2e2"' if i in bad else "")
        h += f"<tr{c}>" + "".join(f'<td{" class=l" if j == 0 else ""}>{x}</td>' for j, x in enumerate(r)) + "</tr>"
    return h + "</table>"
def mdd(x): c = np.cumsum(x); return (np.maximum.accumulate(np.r_[0, c])[1:] - c).max()
def st(g, tp=3.0):
    x = g[f"net{tp}"].values; w, l = x[x > 0].sum(), -x[x < 0].sum(); dm = g.groupby("d")[f"net{tp}"].mean()
    return dict(天=g.d.nunique(), 賺天=(dm > 0).sum(), 筆=len(g), 勝率=(x > 0).mean() * 100, 平均=x.mean(), PF=w / l if l else np.inf, 累計=x.sum(), MDD=mdd(x), 停損=(g[f"how{tp}"] == "停損").mean() * 100)
ORD = ["開高SOP1", "開低SOP2", "開低SOPX", "無跳空", "開高SOP2", "開低SOP1", "開高SOPX"]
DIR = {"開高SOP1": "空", "開低SOP2": "空", "開低SOPX": "空", "無跳空": "–", "開高SOP2": "多", "開低SOP1": "多", "開高SOPX": "多"}
def sop_rows(sub, col, tps=(3.0,)):
    rows, hl, bad = [], [], []
    for s in ORD:
        g = sub[sub[col] == s]
        if not len(g): continue
        for tp in tps:
            r = st(g, tp); lab = s + (f"（停利 {tp}%）" if len(tps) > 1 else "")
            rows.append([lab, DIR[s], r["天"], f"{r['賺天']}/{r['天']}", r["筆"], f(r["勝率"], 0), f(r["平均"]), f(r["PF"]), f(r["累計"], 1), f(r["MDD"], 1), f(r["停損"], 0)])
            (hl if r["PF"] >= 1.3 and r["天"] >= 2 else bad if r["PF"] < 0.9 else []).append(len(rows) - 1)
    return tab(["SOP", "大盤方向", "天", "賺錢天", "筆", "勝率%", "每筆平均%", "獲利因子", "累計%", "最大回撤%", "停損%"], rows, hl, bad)
TF = sop_rows(T, "fin0.3", (2.5, 3.0, 3.5)); TFx = sop_rows(T[T.d != "20261216"], "fin0.3")
TW = sop_rows(T, "win0.3"); TN = sop_rows(T, "now0.3"); TNx = sop_rows(T[T.d != "20261216"], "now0.3")
# 每天
rows = []; bad = []
for d, g in T.groupby("d"):
    x = D.loc[d]; r = st(g)
    rows.append([f"{d[4:6]}/{d[6:]}", f(x.gap), x.win, x.fin, f(x.oc), g.key.nunique(), r["筆"], f(r["勝率"], 0), f(r["平均"])])
    if r["平均"] < 0: bad.append(len(rows) - 1)
TD = tab(["日期", "跳空%", "09:30 時窗判斷", "收盤最終", "台指 收−開%", "檔", "燈", "勝率%", "每筆平均%"], rows, (), bad)
# 多空分組 + 係數
def ols(sub, xcols, w):
    X = np.column_stack([np.ones(len(sub))] + [sub[c].values.astype(float) for c in xcols]); y = sub["net3.0"].values; W = np.sqrt(w)
    Xw, yw = X * W[:, None], y * W; b = np.linalg.lstsq(Xw, yw, rcond=None)[0]; e = yw - Xw @ b
    B = np.linalg.pinv(Xw.T @ Xw); M = np.zeros_like(B)
    for d in np.unique(sub.d):
        m = (sub.d == d).values; s_ = Xw[m].T @ e[m]; M += np.outer(s_, s_)
    G = sub.d.nunique(); V = B @ M @ B * G / (G - 1); r2 = 1 - (e ** 2).sum() / ((yw - np.average(y, weights=w) * W) ** 2).sum()
    return b, b / np.sqrt(np.diag(V)), r2
rows = []
for col, lab in [("fin0.3", "收盤最終（事後）"), ("win0.3", "09:30 時窗判斷"), ("now0.3", "燈亮當下（盤中可知）")]:
    for nm, sub in [("全部 17 天", T), ("不含 12/16", T[T.d != "20261216"])]:
        sub = sub.copy(); g = sub["g_" + col]; sub["多"] = (g == "多方").astype(float); sub["無"] = (g == "無跳空").astype(float)
        w = 1 / sub.groupby("d").d.transform("size"); b, t, r2 = ols(sub, ["多", "無"], w.values)
        a, c = st(sub[g == "空方"]), st(sub[g == "多方"])
        rows.append([lab, nm, f"{a['筆']}筆 {f(a['勝率'],0)}% {f(a['平均'])}／PF {f(a['PF'])}", f"{c['筆']}筆 {f(c['勝率'],0)}% {f(c['平均'])}／PF {f(c['PF'])}",
                     f"{b[1]:+.2f}（t={t[1]:.1f}）", f"{r2*100:.0f}%"])
TC = tab(["SOP 用哪個時點", "樣本", "空方 SOP 日：筆 勝率 每筆／PF", "多方 SOP 日：筆 勝率 每筆／PF", "多方日每筆差多少（係數）", "R²"], rows, [0, 1])
# H2
rows = []
for nm, sub in [("全部 17 天", T), ("不含 12/16", T[T.d != "20261216"])]:
    for v, lab in [(False, "還在自己開盤價上"), (True, "已跌破自己開盤價")]:
        r = st(sub[sub.below_open == v]); rows.append([nm, lab, r["天"], r["筆"], f(r["勝率"], 0), f(r["平均"]), f(r["PF"])])
TH2 = tab(["樣本", "燈亮時個股", "天", "筆", "勝率%", "每筆平均%", "獲利因子"], rows)
t16 = T[T.d == "20261216"]; nowc = t16.groupby("now0.3")["net3.0"].agg(["size", "mean"])
fx = st(T[T["fin0.3"] == "開低SOPX"]); fh1 = st(T[T["fin0.3"] == "開高SOP1"]); fl2 = st(T[T["fin0.3"] == "開低SOP2"])
fhx = st(T[T["fin0.3"] == "開高SOPX"]); fl1 = st(T[T["fin0.3"] == "開低SOP1"]); nx = st(T[T["now0.3"] == "開低SOPX"])
sp = {tp: st(T[T["g_fin0.3"] == "空方"], tp) for tp in (2.5, 3.0, 3.5)}
H = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>
<h1>推13a 買盤竭盡放空 × 台指期「跳空 SOP」回測（第二版）</h1>
<div class="sub">2026-12-16｜SOP 定義照 DUET 整理的《跳空 SOP 整理_竭盡放空比對_20261216》（Acer2266 交易醫生）第 3、8 章｜錄影 17 天、507 檔日（含今天 163 檔），推13a 燈 {len(T)} 顆（13:00 後不做）｜燈後 5 秒進場放空，停損 1%、停利 2.5／3.0／3.5%，沒碰到 13:25 平倉，每筆扣 0.25%｜台指期日盤 5 分 K</div>
<div class="box"><b>重點</b><ol>
<li><b>今天 09:30 前看是「開低 SOP2」（反彈站不上開盤＝空方），收盤卻翻成「開低 SOP1」（站上開盤＝多方）</b>。台指開低 −1.05%，08:55 先站上開盤（SOP1），09:00 又跌回去變 SOP2，照 PDF 的假設這是放空最有利的盤；結果 09:50 破底後一路拉，10:15 後站回開盤上方。推13a 今天 {len(t16)} 顆燈每筆 −0.99%。也就是作者說的盲點：<b>SOP1／SOP2 會來回翻，09:30 的判斷今天是錯的</b>。</li>
<li><b>收盤最終是空方 SOP 的日子，推13a 都能用</b>：開低 SOPX（開盤就是高點、一直站不上開盤）每筆 +{f(fx['平均'])}%、獲利因子 {f(fx['PF'])}（{fx['天']} 天全賺）；開高 SOP1 +{f(fh1['平均'])}%、{f(fh1['PF'])}；開低 SOP2 +{f(fl2['平均'])}%、{f(fl2['PF'])}。</li>
<li><b>收盤最終是多方 SOP 的日子不能用</b>：開低 SOP1（今天、11/02）每筆 {f(fl1['平均'])}%、獲利因子 {f(fl1['PF'])}；開高 SOPX（開盤就是低點一路漲，11/09、11/30）每筆 {f(fhx['平均'])}%、{f(fhx['PF'])}。這 4 天沒有一天賺。</li>
<li><b>影響係數</b>：用收盤最終 SOP 分，多方 SOP 日比空方 SOP 日<b>每筆少約 1.0~1.3%</b>（見第 3 節，t 值都很大）。但改成「09:30 判斷」或「燈亮當下的狀態」，差距就縮小很多、甚至看不出來，因為多方日常常是開盤後才翻過來。</li>
<li><b>盤中最好用的一型是「開低 SOPX」</b>：燈亮當下台指開低、而且從開盤到現在都沒站上開盤價，{nx['天']} 天 {nx['筆']} 筆，每筆 +{f(nx['平均'])}%、獲利因子 {f(nx['PF'])}。只要台指一站上開盤價（變 SOP1），就要先停空，等它再跌回開盤下。</li>
<li><b>停利</b>：空方 SOP 日 2.5%／3%／3.5% 每筆 +{f(sp[2.5]['平均'])}／+{f(sp[3.0]['平均'])}／+{f(sp[3.5]['平均'])}%，3~3.5% 較好。多方日停利放多少都一樣虧。</li>
<li><b>PDF 的 H2（個股已跌破自己開盤價才空比較好）不成立</b>：推13a 燈亮時個股已跌破開盤的反而比較差（第 5 節）。</li>
</ol></div>
<h2>0. 分類規則（照 DUET PDF 第 8 章，參數用起始值）</h2>
<table><tr><th>項目</th><th>規則</th></tr>
<tr><td class=l>跳空</td><td class=l>今日 08:45 開 vs 前一日日盤收；|跳空| &lt; 0.3% 算「無跳空」（另跑 0.5%，結論一樣，數字在 out/gap_stats.csv）。</td></tr>
<tr><td class=l>越過開盤價</td><td class=l>5 分 K 收盤離開盤價 ≥0.1%（PDF 建議 1 分 K、連 1~3 根；我們只有 5 分 K，用 1 根）。</td></tr>
<tr><td class=l>開高 SOP1／SOP2／SOPX</td><td class=l>跌破開盤 → SOP1（空）；SOP1 後又站回開盤 → SOP2（多）；一直沒跌破 → SOPX（多，開盤＝低點）。</td></tr>
<tr><td class=l>開低 SOP1／SOP2／SOPX</td><td class=l>站上開盤 → SOP1（多）；SOP1 後又跌回開盤下 → SOP2（空）；一直沒站上 → SOPX（空，開盤＝高點）。</td></tr>
<tr><td class=l>三種時點</td><td class=l>09:30 時窗（作者的判斷時間）／收盤最終（事後，整天來回翻時取最後狀態）／燈亮當下（只用燈亮前的 K 棒，盤中真的看得到）。</td></tr></table>
<h2 class="pb">1. 收盤最終 SOP × 推13a 放空（全部燈）</h2>
{TF}
<p class="small">橘底＝可以用（獲利因子 ≥1.3 且 ≥2 天），紅底＝不能用。這次 17 天裡沒有一天收盤是開高 SOP2。</p>
<h3>不含 12/16（停利 3%）</h3>{TFx}
<h2 class="pb">2. 每天明細（停利 3%，紅底＝虧錢的日子）</h2>
{TD}
<h2 class="pb">3. 大盤方向分兩組＋影響係數（停利 3%）</h2>
{TC}
<p class="small">空方 SOP＝開高 SOP1、開低 SOP2、開低 SOPX；多方 SOP＝開高 SOP2、開低 SOP1、開高 SOPX。係數＝多方日每筆比空方日多（負＝少）幾 %，每天權重相同、標準誤用同一天叢集，|t|&gt;2 大致算顯著。</p>
<h2>4. 盤中能用的版本</h2>
<h3>09:30 時窗判斷</h3>{TW}
<h3>燈亮當下的 SOP 狀態</h3>{TN}
<h3>燈亮當下的 SOP 狀態（不含 12/16）</h3>{TNx}
<p class="small">今天的燈：當下狀態是開低 SOP1 的 {int(nowc.loc['開低SOP1','size'])} 顆每筆 {f(nowc.loc['開低SOP1','mean'])}%，開低 SOP2 的 {int(nowc.loc['開低SOP2','size'])} 顆每筆 {f(nowc.loc['開低SOP2','mean'])}%。今天在 SOP2 狀態下空也一樣虧，所以盤中濾網只能少虧、擋不掉破底翻。</p>
<h2>5. PDF 的 H2：個股已跌破自己開盤價才空？（停利 3%）</h2>
{TH2}
<div class="warn"><b>怎麼用</b>：<b>台指開低、而且一直站不上開盤價（開低 SOPX）時，推13a 放空照做</b>；開高跌破開盤（開高 SOP1）也可以做。<b>台指站在開盤價上方時（開高 SOPX、開低站上開盤的 SOP1）先不要空</b>，等它跌回開盤下。像今天這種先跌破開盤、09:50 破底再拉回開盤上的盤，09:30 會被判成空方，SOP 濾網擋不到，只能靠第一版的「台指離今日低點 ≥1.5% 停空」來少虧。停利 3%～3.5%。<br>
<b>限制</b>：只有 17 天錄影，每種 SOP 只有 1~4 天（今天一天占 6 成的燈），只能看方向；5 分 K 判斷越過開盤價比 PDF 建議的 1 分 K 粗。要下結論需要更多天的錄影，或請 DUET 用群益 1 分 K 把 8 月以來每天的分類補齊再對。</div>
</body></html>"""
open(os.path.join(HERE, "report_gap.html"), "w", encoding="utf-8").write(H)
out = os.path.abspath(os.path.join(HERE, "..", "推13a放空_跳空SOP回測_20261216.pdf"))
chrome = next(p for p in [r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"] if os.path.exists(p))
subprocess.run([chrome, "--headless", "--disable-gpu", "--allow-file-access-from-files", "--no-pdf-header-footer", f"--print-to-pdf={out}",
                "file:///" + os.path.join(HERE, "report_gap.html").replace("\\", "/")], check=True, capture_output=True)
print(out, os.path.getsize(out))
