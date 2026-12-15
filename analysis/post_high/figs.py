"""PDF 用圖 → fig/"""
import os, sys, sqlite3, numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.stdout.reconfigure(encoding="utf-8")
from lib import *
plt.rcParams.update({"font.family": ["Microsoft JhengHei", "DejaVu Sans"], "axes.unicode_minus": False, "font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#bbbbbb", "axes.grid": True, "grid.color": "#eeeeee", "grid.linewidth": 0.8,
                     "axes.axisbelow": True, "xtick.color": "#666666", "ytick.color": "#666666", "axes.labelcolor": "#444444"})
S1, S2, S3, GR = "#257de0", "#f47230", "#00b894", "#9c9c9c"
SEQ = ["#bcd7f6", "#7fb2ee", "#3f8be3", "#1d5fae"]
FIG = os.path.join(HERE, "fig"); OUT = os.path.join(HERE, "out")
def save(fig, n): fig.savefig(os.path.join(FIG, n), dpi=170, bbox_inches="tight"); plt.close(fig)
def lab(ax, bars, fmt="{:.2f}", dy=0.03):
    for b in bars:
        h = b.get_height()
        if np.isfinite(h): ax.text(b.get_x() + b.get_width() / 2, h + dy * (1 if h >= 0 else -4), fmt.format(h), ha="center", va="bottom", fontsize=7.5, color="#333")

# f1 熱度分數（A 層）
A = pd.read_csv(os.path.join(OUT, "c_scoreA.csv")).drop_duplicates("sc")
A = A[A.sc.isin(["0", "1", "2", "3", "4", "5+"])]
fig, ax = plt.subplots(1, 2, figsize=(9.2, 3.0)); x = np.arange(len(A)); w = 0.38
b1 = ax[0].bar(x - w / 2, A.m_is, w, color=S1, label="樣本內 2015/6~2022"); b2 = ax[0].bar(x + w / 2, A.m_oos, w, color=S2, label="樣本外 2023~2026")
lab(ax[0], b1); lab(ax[0], b2); ax[0].set_xticks(x, A.sc); ax[0].set_xlabel("前一天熱度分數"); ax[0].set_title("隔天高點→收盤 平均跌幅（%）", fontsize=10); ax[0].legend(frameon=False, fontsize=8)
b1 = ax[1].bar(x - w / 2, A.big_is, w, color=S1); b2 = ax[1].bar(x + w / 2, A.big_oos, w, color=S2)
lab(ax[1], b1, "{:.0f}", 0.3); lab(ax[1], b2, "{:.0f}", 0.3); ax[1].set_xticks(x, A.sc); ax[1].set_xlabel("前一天熱度分數"); ax[1].set_title("跌 ≥5% 的比例（%）", fontsize=10)
save(fig, "f1_score.png")

# f2 每年
Y = pd.read_csv(os.path.join(OUT, "c_scoreA_year.csv")).set_index("yr")
fig, ax = plt.subplots(figsize=(9.2, 2.8))
for i, c in enumerate(["0", "1", "2", "3"]):
    ax.plot(Y.index.astype(str), Y[c], color=SEQ[i], lw=2, marker="o", ms=4)
    ax.text(len(Y) - 0.8, Y[c].iloc[-1], ["分數 0", "分數 1", "分數 2", "分數 ≥3"][i], va="center", fontsize=8, color="#333")
ax.set_xlim(-0.5, len(Y) + 0.5); ax.set_title("每一年都一樣：分數越高、隔天高點後跌越多（%）", fontsize=10)
save(fig, "f2_year.png")

# f3 進場時間（B 層）
f = pd.read_pickle(os.path.join(HERE, "cache", "bscore.pkl"))
t = f[f.g1_99.notna()].copy()
bins = [0, 15, 30, 60, 90, 120, 180, 241]; labs = ["09:01-15", "09:15-30", "09:30-10:00", "10:00-30", "10:30-11:00", "11:00-12:00", "12:00-13:00"]
t["tb"] = pd.cut(t.e_t, bins, labels=labs, right=False)
G = t.groupby("tb", observed=True).agg(n=("g1_99", "size"), mfe=("e_mfe", "mean"), g99=("g1_99", "mean"), hot=("g1_99", lambda s: s[t.loc[s.index, "sc"] >= 2].mean()))
fig, ax = plt.subplots(1, 2, figsize=(9.2, 3.0)); x = np.arange(len(G))
b = ax[0].bar(x, G.mfe, 0.6, color=S1); lab(ax[0], b); ax[0].set_xticks(x, labs, rotation=30, fontsize=7.5); ax[0].set_title("進場後到收盤 最大跌幅（%）", fontsize=10)
b1 = ax[1].bar(x - 0.2, G.g99, 0.38, color=GR, label="全部"); b2 = ax[1].bar(x + 0.2, G.hot, 0.38, color=S2, label="前一天熱度 ≥2")
lab(ax[1], b1); lab(ax[1], b2); ax[1].set_xticks(x, labs, rotation=30, fontsize=7.5); ax[1].axhline(0, color="#888", lw=0.8)
ax[1].set_title("模擬竭盡空 抱到收盤 平均（%，未扣成本）", fontsize=10); ax[1].legend(frameon=False, fontsize=8)
save(fig, "f3_time.png")
G.to_csv(os.path.join(OUT, "f3_time.csv"), encoding="utf-8-sig")

# f4 出場方式（R4 vs 基準）
D = pd.read_csv(os.path.join(OUT, "d_rules.csv")).set_index("rule")
K = ["g1_0.5", "g1_1", "g1_2", "g1_lim", "g1_99"]; KL = ["停損\n高點+0.5%", "停損\n高點+1%", "停損\n高點+2%", "碰漲停\n才停損", "不停損\n抱到收盤"]
fig, ax = plt.subplots(1, 2, figsize=(9.2, 3.0)); x = np.arange(len(K))
for i, (r, c, l) in enumerate([("R0 全部（基準）", GR, "基準"), ("R3 熱度分數 ≥3", S1, "R3 熱度≥3"), ("R4 熱度分數 ≥2＋今天開高 1~3%", S2, "R4 熱度≥2＋開高1~3%")]):
    b = ax[0].bar(x + (i - 1) * 0.27, [D.loc[r, k] for k in K], 0.26, color=c, label=l); lab(ax[0], b)
    b = ax[1].bar(x + (i - 1) * 0.27, [D.loc[r, k + "_l5"] for k in K], 0.26, color=c); lab(ax[1], b, "{:.1f}", 0.15)
for a in ax: a.set_xticks(x, KL, fontsize=7.5)
ax[0].set_title("每筆平均（%，未扣 0.3% 成本）", fontsize=10); ax[1].set_title("單筆虧 ≥5% 的比例（%）", fontsize=10); ax[0].legend(frameon=False, fontsize=7.5)
save(fig, "f4_exit.png")

# f5 每月
M = pd.read_csv(os.path.join(OUT, "d_month.csv"))
P = M.pivot_table(index="date", columns="rule", values="g1_99")
fig, ax = plt.subplots(figsize=(9.2, 2.8)); x = np.arange(len(P))
b1 = ax.bar(x - 0.2, P["R0 全部（基準）"], 0.38, color=GR, label="基準（全部）"); b2 = ax.bar(x + 0.2, P["R4 熱度分數 ≥2＋今天開高 1~3%"], 0.38, color=S2, label="R4 熱度≥2＋開高1~3%")
lab(ax, b1); lab(ax, b2); ax.axhline(0, color="#888", lw=0.8); ax.axhline(0.3, color="#ec4647", lw=0.8, ls="--"); ax.text(len(P) - 0.5, 0.33, "成本 0.3%", fontsize=7, color="#ec4647")
ax.set_xticks(x, P.index); ax.legend(frameon=False, fontsize=8); ax.set_title("每月平均（模擬竭盡空、抱到收盤，%）", fontsize=10)
save(fig, "f5_month.png")

# f6 籌碼增量
I = pd.read_csv(os.path.join(OUT, "c_incr.csv"))
I = I[I.band == "分數≥2"].pivot_table(index="cond", columns="has", values="g99")
I = I.assign(d=I["有"] - I["沒有"]).sort_values("d")
fig, ax = plt.subplots(figsize=(9.2, 4.6)); y = np.arange(len(I))
ax.barh(y, I.d, color=[S2 if v > 0 else S1 for v in I.d], height=0.6)
for i, (v, a, b) in enumerate(zip(I.d, I["有"], I["沒有"])):
    ax.text(v + (0.02 if v >= 0 else -0.02), i, f"{v:+.2f}（有 {a:.2f} / 沒有 {b:.2f}）", va="center", ha="left" if v >= 0 else "right", fontsize=7.5, color="#333")
ax.set_yticks(y, I.index, fontsize=8); ax.axvline(0, color="#888", lw=0.8); ax.set_xlim(I.d.min() - 0.6, I.d.max() + 0.6)
ax.set_title("前一天熱度 ≥2 的股票裡，「有這個條件」比「沒有」多賺/少賺幾 %（抱到收盤）", fontsize=10)
save(fig, "f6_chip.png")

# f7 真實訊號
E = pd.read_csv(os.path.join(OUT, "e_summary.csv"))
fig, ax = plt.subplots(figsize=(9.2, 2.8)); x = np.arange(len(E))
b1 = ax.bar(x - 0.2, E.hold, 0.38, color=S1, label="翻轉價空、抱到收盤"); b2 = ax.bar(x + 0.2, E.maxdrop, 0.38, color=S3, label="翻轉後最大跌幅")
lab(ax, b1); lab(ax, b2); ax.axhline(0, color="#888", lw=0.8)
ax.set_xticks(x, [f"{a.replace(' 且 ', chr(10))}\n(n={n})" for a, n in zip(E.tag, E.n)], fontsize=7.2); ax.legend(frameon=False, fontsize=8)
ax.set_title("當沖神器真實訊號（錄影 15 天）：買盤段創當日新高後被打斷（%）", fontsize=10)
save(fig, "f7_events.png")

# f8 範例
con = sqlite3.connect(os.path.join(ROOT, "data", "stocks.db"))
NM = dict(con.execute("select code,name from prices where date='2026-12-11'").fetchall())
G = os.path.join(HERE, "..", "intraday_ls", "cache", "grid")
def day(code, date):
    for p in ("HOT", "AI"):
        fn = os.path.join(G, f"{p}_{code}.npz")
        if os.path.exists(fn):
            z = np.load(fn, allow_pickle=True); w = np.where(z["dates"] == date)[0]
            if len(w): return z["g"][w[0]], z["meta"][w[0]]
    return None, None
R4 = (f.sc >= 2) & (f.e_gap > 1) & (f.e_gap <= 3) & f.g1_99.notna()
CO = ((f.close < f.ma20) & (f.ma20 < f.ma60)) & f.g1_99.notna() & (f.sc == 0)
ex = []
rng = np.random.default_rng(3)
for sel, kind in ((R4 & (f.g1_99 >= 4), "熱"), (R4 & (f.g1_99 < -2), "熱(失敗)"), (CO & (f.g1_99.between(0.5, 1.5)), "冷")):
    c = f[sel].sort_values("date")
    c = c[c.code.isin(NM)]
    pick = c.iloc[rng.choice(len(c), size=min(2, len(c)), replace=False)] if len(c) else c
    for r in pick.itertuples(): ex.append((kind, r))
fig, axs = plt.subplots(3, 2, figsize=(9.2, 8.2)); axs = axs.ravel()
rows = []
for a, (kind, r) in zip(axs, ex):
    g, mt = day(r.code, r.date)
    if g is None: continue
    pc = r.pc_D; c = (g[3] / pc - 1) * 100
    a.plot(np.arange(270), c, color=S1 if kind == "熱" else (S2 if kind.startswith("熱") else GR), lw=1.3)
    a.axhline(0, color="#aaa", lw=0.7)
    et = int(r.e_t); a.scatter([et], [(r.e_p / pc - 1) * 100], color="#ec4647", s=30, zorder=5)
    a.annotate("模擬空", (et, (r.e_p / pc - 1) * 100), xytext=(8, 6), textcoords="offset points", fontsize=7.5, color="#ec4647")
    a.set_xticks([0, 60, 120, 180, 240, 269], ["9:00", "10:00", "11:00", "12:00", "13:00", "13:30"], fontsize=7)
    a.set_title(f"{NM.get(r.code, '')}（{r.code}）{r.date}　熱度 {int(r.sc)}｜抱到收盤 {r.g1_99:+.1f}%", fontsize=8.5)
    a.set_ylabel("對昨收 %", fontsize=7.5)
    rows.append(dict(kind=kind, code=r.code, name=NM.get(r.code, ""), date=r.date, sc=r.sc, ret=r.ret, gap=r.e_gap, g99=r.g1_99, g1=r.g1_1, nlimup=r.nlimup, ret6=r.ret6, bias20=r.bias20))
fig.tight_layout(); save(fig, "f8_examples.png")
pd.DataFrame(rows).to_csv(os.path.join(OUT, "f8_examples.csv"), index=False, encoding="utf-8-sig")
print(pd.DataFrame(rows).round(2).to_string())
