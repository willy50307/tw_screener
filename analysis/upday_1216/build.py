"""大盤偏多（非強漲日）時推13a 能不能挑股放空 → analysis/推13a放空_大盤偏多挑股回測_20261216.pdf"""
import os, sys, subprocess, numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
sys.stdout.reconfigure(encoding="utf-8")
plt.rcParams["font.family"] = "Microsoft JhengHei"; plt.rcParams["axes.unicode_minus"] = False
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "sop13a_1216"))
from tx_sop import load
CSS = open(os.path.join(HERE, "..", "exh_cmp", "build_extra.py"), encoding="utf-8").read().split('CSS = """')[1].split('"""')[0]
X = pd.read_pickle(os.path.join(HERE, "cache", "feat2.pkl")).sort_values("t")
D, B = load()
STRONG = {"20261109", "20261110", "20261111"}
f = lambda x, d=2: "–" if x is None or not np.isfinite(x) else f"{x:.{d}f}"
md = lambda d: f"{int(d[4:6])}/{int(d[6:])}"
def tab(head, rows, hl=(), bad=()):
    h = "<table><tr>" + "".join(f"<th>{x}</th>" for x in head) + "</tr>"
    for i, r in enumerate(rows):
        c = " class=hl" if i in hl else (' style="background:#fde2e2"' if i in bad else "")
        h += f"<tr{c}>" + "".join(f'<td{" class=l" if j == 0 else ""}>{x}</td>' for j, x in enumerate(r)) + "</tr>"
    return h + "</table>"
def st(g, tp=3.0):
    x = g[f"net{tp}"].values
    if not len(x): return dict(天=0, 筆=0, 勝率=np.nan, 平均=np.nan, PF=np.nan, 停利=np.nan, 停損=np.nan, 檔=0)
    w, l = x[x > 0].sum(), -x[x < 0].sum()
    return dict(天=g.d.nunique(), 檔=g.key.nunique(), 筆=len(x), 勝率=(x > 0).mean() * 100, 平均=x.mean(), PF=w / l if l else np.inf,
                停利=(g[f"how{tp}"] == "停利").mean() * 100, 停損=(g[f"how{tp}"] == "停損").mean() * 100)
# ---------- 1. 每天大盤 ----------
X["txC"] = X.d.map(lambda d: (D.loc[d, "C"] / (D.loc[d, "O"] / (1 + D.loc[d, "gap"] / 100)) - 1) * 100)
def dtype(d):
    if d in STRONG: return "強漲日（排除）"
    r = D.loc[d]
    if d == "20261216": return "破底翻急拉（低點起 +5.8%）"
    if d == "20261130": return "趨勢多大漲（+4.9%）"
    if r.oc > 0: return "往上震盪"
    return "下跌／偏空"
rows, hl, bad = [], [], []
for d, g in X.groupby("d"):
    r = D.loc[d]; s = st(g)
    rows.append([md(d), dtype(d), f(r.gap), f(r.oc), f(g.txC.iloc[0]), f(r.rng), s["檔"], s["筆"], f(s["勝率"], 0), f(s["平均"])])
    if dtype(d) in ("往上震盪",): hl.append(len(rows) - 1)
    elif s["平均"] < 0: bad.append(len(rows) - 1)
T1 = tab(["日期", "大盤型態", "台指跳空%", "日盤 收−開%", "收 vs 昨收%", "日內振幅%", "檔", "燈", "勝率%", "每筆%"], rows, hl, bad)
# ---------- 2. 分群 ----------
X["up"] = (X.tx_vs_open > 0.3) | (X.tx_30 > 0.15)
def grp(r):
    if r.d in STRONG: return "強漲日 11/9、11/10"
    if r.d == "20261216": return "12/16 破底翻急拉"
    if r.d == "20261130": return "11/30 趨勢多大漲"
    if r.d == "20261102": return "11/02 往上震盪（整天）"
    return "其他天：燈亮時台指正在往上" if r.up else "其他天：燈亮時台指往下／平"
X["g"] = X.apply(grp, axis=1)
GO = ["11/02 往上震盪（整天）", "其他天：燈亮時台指正在往上", "其他天：燈亮時台指往下／平", "11/30 趨勢多大漲", "12/16 破底翻急拉", "強漲日 11/9、11/10"]
def grows(sub, tps=(3.0,)):
    rows, hl, bad = [], [], []
    for gname in GO:
        g = sub[sub.g == gname]
        if not len(g): continue
        for tp in tps:
            s = st(g, tp)
            rows.append([gname + (f"（停利{tp}%）" if len(tps) > 1 else ""), s["天"], s["檔"], s["筆"], f(s["勝率"], 0), f(s["平均"]), f(s["PF"]), f(s["停利"], 0), f(s["停損"], 0)])
            (hl if s["平均"] > 0.3 else bad if s["平均"] < 0 else []).append(len(rows) - 1)
    return tab(["大盤情況", "天", "檔", "燈", "勝率%", "每筆平均%", "獲利因子", "停利%", "停損%"], rows, hl, bad)
T2 = grows(X, (2.5, 3.0, 3.5))
# ---------- 3. 12/16 時段 ----------
W = X[X.d == "20261216"].copy(); W["h"] = W.hm.str[:4] + "0"
def txat(d, t):
    b = B[(B.d == d)].set_index("ts"); i = b.index.searchsorted(t, side="right") - 1
    return b.close.iloc[max(i, 0)]
rows, bad, hl = [], [], []
for h, g in W.groupby(W.hm.str[:2] + ":" + (W.hm.str[3].astype(int) // 3 * 3).astype(str) + "0"):
    s = st(g); rows.append([h, s["筆"], s["檔"], f(g.tx_vs_open.mean()), f(g.tx_30.mean()), f(s["勝率"], 0), f(s["平均"]), f(s["停利"], 0)])
    (bad if s["平均"] < -0.5 else hl if s["平均"] > 0 else []).append(len(rows) - 1)
T3 = tab(["時段（30 分）", "燈", "檔", "台指 vs 開盤%", "台指近30分%", "勝率%", "每筆%", "停利%"], rows, hl, bad)
# 圖：12/16、11/30、11/02 台指 + 燈
fig, axs = plt.subplots(1, 3, figsize=(15, 3.6))
for ax, d in zip(axs, ["20261102", "20261130", "20261216"]):
    b = B[B.d == d].sort_values("ts"); tt = pd.to_datetime(b.ts, unit="s")
    ax.plot(tt, b.close, color="#444", lw=1.2)
    g = X[X.d == d]
    for how, c in [("停利", "#1a9a4b"), ("停損", "#d03b3b"), ("收盤", "#999")]:
        gg = g[g["how3.0"] == how]
        ax.scatter(pd.to_datetime(gg.t, unit="s"), [txat(d, t) for t in gg.t], s=14, color=c, alpha=.7, label=f"{how} {len(gg)}")
    ax.set_title(f"{md(d)} 台指期 5 分 K 收盤＋推13a 燈（點在燈亮時刻）", fontsize=10); ax.legend(fontsize=8, loc="best")
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%H:%M")); ax.tick_params(labelsize=8); ax.grid(alpha=.3)
plt.tight_layout(); plt.savefig(os.path.join(HERE, "fig", "tx_lamps.png"), dpi=130); plt.close()
# ---------- 4. 成功股 ----------
def wins(g, n=40):
    g = g[g["net3.0"] > 0].sort_values("t").head(n); rows = []
    for _, r in g.iterrows():
        rows.append([f"{r['name']}({r.code})", md(r.d), r.hm, r.grp, f(r.chg), f(r.rs), f(r.gchg), f(r.from_hi), f(r.obr, 0), f(r.vwap_dev), f(r.tx_vs_open), r["how3.0"], f(r["net3.0"])])
    return rows
WH = ["股票", "日", "燈亮", "族群", "當時漲幅%", "比台指強%", "族群平均%", "離今日高%", "外盤比%", "離均價%", "台指vs開盤%", "出場", "淨%"]
A = X[X.g.isin(["11/02 往上震盪（整天）", "11/30 趨勢多大漲", "其他天：燈亮時台指正在往上"])]
T4a = tab(WH, wins(A, 60))
T4b = tab(WH, wins(W, 60))
# 每檔統計（偏多情況，多次燈）
def bystock(g):
    o = g.groupby(["code", "name"]).agg(燈=("net3.0", "size"), 賺=("net3.0", lambda x: (x > 0).sum()), 合計=("net3.0", "sum")).reset_index()
    return o
# ---------- 5. 特徵：贏 vs 輸 ----------
P = X[~X.d.isin(STRONG) & ((X.g != "其他天：燈亮時台指往下／平"))].copy()
P["win"] = P["net3.0"] > 0
FE = [("chg", "燈亮時漲幅%"), ("rs", "比台指強多少%（漲幅−台指漲幅）"), ("gchg", "同族群平均漲幅%"), ("rgrp", "比族群強多少%"), ("from_hi", "離今日最高%"),
      ("pos_open", "比自己開盤%"), ("vwap_dev", "離今日均價%"), ("obr", "今日外盤比%"), ("volr", "已成交量 / 5日均量%"), ("gapO", "開盤跳空%"),
      ("r5", "前5日漲跌%"), ("ma20", "離20日均線%"), ("cap", "市值（億）"), ("tx_vs_open", "台指 vs 開盤%"), ("tx_30", "台指近30分%"), ("tx_from_lo", "台指離今日低%")]
rows = []
for c, nm in FE:
    a = P[P.win][c].median(); b = P[~P.win][c].median()
    a2 = P[P.win & (P.d != "20261216")][c].median(); b2 = P[~P.win & (P.d != "20261216")][c].median()
    rows.append([nm, f(a), f(b), f(a2), f(b2)])
T5 = tab(["特徵（中位數）", "賺的燈（全部）", "虧的燈（全部）", "賺的燈（不含12/16）", "虧的燈（不含12/16）"], rows)
# 四分位：12/16 與其他天方向一致的
def qtab(c, nm):
    Q = X[~X.d.isin(STRONG) & (X.g != "其他天：燈亮時台指往下／平")].copy()
    Q["q"] = pd.qcut(Q[c], 4, duplicates="drop"); rows = []
    for q, g in Q.groupby("q"):
        a, b = st(g[g.d == "20261216"]), st(g[g.d != "20261216"])
        rows.append([f"{q.left:.1f} ~ {q.right:.1f}", len(g), f(st(g)["平均"]), a["筆"], f(a["平均"]), b["筆"], f(b["勝率"], 0), f(b["平均"])])
    return f"<h3>{nm}</h3>" + tab(["區間", "燈", "全部 每筆%", "12/16 燈", "12/16 每筆%", "其他偏多 燈", "其他偏多 勝率%", "其他偏多 每筆%"], rows)
Q5 = "".join(qtab(c, nm) for c, nm in [("chg", "燈亮時漲幅%"), ("from_hi", "離今日最高%"), ("obr", "今日外盤比%"), ("gchg", "同族群平均漲幅%（同族群至少 2 檔有錄影）"), ("rs", "比台指強多少%")])
# ---------- 6. 濾網 ----------
ABC = (X.chg > -1) & (X.from_hi > -2.5) & (X.obr >= 48); NR = ~(X.tx_from_lo > 2)
RU = [("全部燈", X.chg > -99), ("A 燈亮時漲幅 > −1%（沒先轉弱）", X.chg > -1), ("B 離今日最高 < 2.5%", X.from_hi > -2.5), ("C 今日外盤比 ≥ 48%", X.obr >= 48),
      ("D 族群平均漲 > 0.5%", X.gchg > 0.5), ("A+B+C", ABC), ("A+B+C+D", ABC & (X.gchg > 0.5)), ("同一檔停損一次就不再空", X.k1), ("A+B+C＋停損一次就停", ABC & X.k1),
      ("09:30 前的燈", X["min"] < 30), ("台指離今日低 < 2%（沒在急拉）", NR)]
G6 = ["11/02 往上震盪（整天）", "其他天：燈亮時台指正在往上", "其他天：燈亮時台指往下／平", "11/30 趨勢多大漲", "12/16 破底翻急拉", "強漲日 11/9、11/10"]
rows, hl = [], []
for nm, c in RU:
    r = [nm]
    for gname in G6:
        s = st(X[c & (X.g == gname)]); r.append(f"{s['筆']}／{f(s['勝率'], 0)}／{f(s['平均'])}" if s["筆"] else "–")
    rows.append(r)
T6 = tab(["濾網 → 燈數／勝率%／每筆%"] + ["11/02 往上震盪", "其他天 台指往上時", "其他天 台指往下時", "11/30 大漲", "12/16 急拉", "強漲日"], rows, (5, 6, 8))
# 每天 A+B+C（偏多時刻）
rows = []
for d, g in X[X.g == "其他天：燈亮時台指正在往上"].groupby("d"):
    a, b = st(g), st(g[ABC.loc[g.index]])
    rows.append([md(d), a["筆"], f(a["勝率"], 0), f(a["平均"]), b["筆"], f(b["勝率"], 0), f(b["平均"])])
T7 = tab(["日（燈亮時台指正在往上）", "全部燈", "勝率%", "每筆%", "A+B+C 燈", "勝率%", "每筆%"], rows)
# 數字給結論
s_up = st(X[X.g == "其他天：燈亮時台指正在往上"]); s_upf = st(X[(X.g == "其他天：燈亮時台指正在往上") & ABC])
s_dn = st(X[X.g == "其他天：燈亮時台指往下／平"]); s16 = st(W); s16f = st(W[ABC.loc[W.index]]); s1102 = st(X[X.d == "20261102"]); s1130 = st(X[X.d == "20261130"])
w16 = W[W["net3.0"] > 0]
H = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>
<h1>推13a 買盤竭盡放空：大盤往上、但不是強漲日時，能不能挑股放空？</h1>
<div class="sub">2026/12/16 ｜ 資料：當沖神器錄影 10/29–12/16（17 個交易日、507 檔次、1,264 顆推13a 燈），台指期日盤 5 分 K ｜ 停損 1%、停利 3%（另列 2.5%、3.5%），沒碰到 13:25 平倉，成本 0.25%，燈後 5 秒進場，13:00 後的燈不做</div>
<div class="box"><b>結論</b><ol>
<li><b>真正「整天往上震盪」的日子，錄影裡只有 11/02 一天（{s1102['檔']} 檔、{s1102['筆']} 顆燈）</b>：每筆 {f(s1102['平均'])}%、勝率 {f(s1102['勝率'],0)}%，富喬(1815) 一路漲到 +9%，8 顆燈 7 次停損、1 次收盤小賠。樣本太少，<b>還不能證明「非強漲的多方日照樣能空」</b>。</li>
<li><b>大漲日一律不要空</b>：11/30（+4.9%）每筆 {f(s1130['平均'])}%，12/16 破底翻急拉 {s16['筆']} 顆燈勝率只有 {f(s16['勝率'],0)}%、每筆 {f(s16['平均'])}%。12/16 從 09:50 到 11:20 台指一路拉，這段的燈 <b>幾乎全部停損</b>；11:30 以後台指漲勢放慢，才開始有停利（{len(w16)} 顆賺錢燈大多在 11:37–11:41）。<b>挑股救不了大漲日</b>：用下面的濾網 12/16 仍是每筆 {f(s16f['平均'])}%。</li>
<li><b>可以做的是「下跌／整理日裡，台指正在往上彈的時候」</b>：{s_up['天']} 天 {s_up['筆']} 顆燈每筆 {f(s_up['平均'])}%；加上選股濾網 A+B+C 後 {s_upf['筆']} 顆、勝率 {f(s_upf['勝率'],0)}%、每筆 <b>{f(s_upf['平均'])}%</b>，跟台指往下時（每筆 {f(s_dn['平均'])}%）差不多。也就是說<b>大盤盤中小彈不用怕，怕的是整天的大漲盤</b>。</li>
<li><b>成功股的共同特徵（每種大盤下方向都一致，可當選股濾網）</b>：
 <br>A 燈亮時個股漲幅 &gt; −1%（還沒明顯轉弱），已經跌下來的股票再空反而容易被軋；
 <br>B 離今日最高 &lt; 2.5%，也就是燈亮在高點附近，不是已經殺下來的反彈；
 <br>C 今日外盤比 ≥ 48%，整天是買盤推上來的；
 <br>D 同族群平均漲 &gt; 0.5%（族群熱）效果更好，但早期錄影一天只有 10 檔，有族群資料的天數少。
 <br><b>「比大盤強」本身不是好壞指標</b>：比台指弱 2% 以上的最差，但特別強的也沒有比較好；重點是個股自己還在高檔、還是買盤主導。</li>
<li><b>停損一次就不再空同一檔</b>能少虧（11/02 富喬、11/30 台玻(1802)／啟碁(6285) 都是同一檔被連續停損）。</li>
</ol></div>
<div class="warn"><b>限制</b>：非強漲的多方日只有 11/02 一天；早期錄影一天只有 8–10 檔，12/09 起才有 50～188 檔。上面「台指往上彈時」的結果是 12 天裡的盤中時段，不是整天多方。要真正回答「往上震盪日能不能空」，需要更多這種日子的逐筆：①現在每天 13:35 自動補抓 187 檔，之後遇到往上震盪日就會累積；②要回補過去幾個月，需要永豐 Shioaji（要開戶＋API Key）或 FinMind 付費版，這兩個都要你先同意才會動。</div>

<h2>1. 每天的大盤型態與推13a 結果（停利 3%）</h2>
{T1}
<p class="small">台指「收 vs 昨收」＝日盤收盤對前一天日盤收盤。11/11、11/24 沒有完整錄影，不在樣本裡。橘底＝往上震盪日；紅底＝每筆虧。</p>
<img src="fig/tx_lamps.png" style="width:100%">
<p class="small">綠點停利、紅點停損、灰點收盤平倉，點的位置是燈亮那一刻的台指。12/16 中間那段急拉整排紅點。</p>

<h2 class="pb">2. 依大盤情況分組</h2>
{T2}
<p class="small">「燈亮時台指正在往上」＝台指比當天開盤高 0.3% 以上，或近 30 分鐘漲 0.15% 以上（11/02、11/30、12/16、強漲日另外列）。</p>

<h2>3. 12/16 每 30 分鐘</h2>
{T3}

<h2 class="pb">4. 濾網效果（每格＝燈數／勝率%／每筆%）</h2>
{T6}
<h3>「其他天 台指往上時」逐日：A+B+C 有沒有每天都比較好</h3>
{T7}

<h2 class="pb">5. 成功股的共同特徵</h2>
<p>樣本：不含強漲日、而且燈亮時大盤偏多的燈（含 12/16、11/30、11/02）。</p>
{T5}
<h3>四分位：12/16 和其他天方向是否一致</h3>
{Q5}

<h2 class="pb">6. 成功股清單</h2>
<h3>11/02、11/30 與其他天「台指正在往上」時賺錢的燈</h3>
{T4a}
<h3>12/16 賺錢的燈（{len(w16)} 顆）</h3>
{T4b}
<p class="small">比台指強＝個股漲幅 − 台指對昨收漲幅；族群平均＝同族群其他有錄影的股票當下平均漲幅（少於 2 檔是 –）；離均價＝離今日成交均價。</p>
</body></html>"""
open(os.path.join(HERE, "report.html"), "w", encoding="utf-8").write(H)
out = os.path.abspath(os.path.join(HERE, "..", "推13a放空_大盤偏多挑股回測_20261216.pdf"))
chrome = next(p for p in [r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"] if os.path.exists(p))
subprocess.run([chrome, "--headless", "--disable-gpu", "--allow-file-access-from-files", "--no-pdf-header-footer", f"--print-to-pdf={out}",
                "file:///" + os.path.join(HERE, "report.html").replace("\\", "/")], check=True, capture_output=True)
print(out, os.path.getsize(out))
print(s_up, s_upf, s_dn, s16, s16f, s1102, s1130, sep="\n")
