from common import *
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams.update({"font.sans-serif": ["Microsoft JhengHei"], "axes.unicode_minus": False, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#c2c2c2",
                     "axes.labelcolor": "#666666", "xtick.color": "#666666", "ytick.color": "#666666", "axes.grid": True, "grid.color": "#e7e7e7", "grid.linewidth": 0.6})
FIG = os.path.join(HERE, "fig"); C1, C2, GR = "#257de0", "#f47230", "#9c9c9c"
# f1 開盤 5 分：開高 2~9.5% 的股票，之後碰漲停的比例
O = pd.read_pickle(os.path.join(HERE, "cache", "open.pkl")); x = O[(O.gap >= 2) & (O.gap < 9.5)]
fig, axs = plt.subplots(1, 2, figsize=(10, 3.4))
for ax, (c, b, lab, xl) in zip(axs, (("r5", [-99, 0, 1, 2, 99], ["<=0%", "0~1%", "1~2%", ">2%"], "開盤後 5 分鐘漲跌（跟開盤價比）"),
                                     ("of5", [0, .45, .55, .6, 1], ["<45%", "45~55%", "55~60%", ">60%"], "開盤後 5 分鐘外盤比"))):
    g = x.groupby(pd.cut(x[c], b), observed=True).touch.agg(["mean", "size"])
    bars = ax.bar(range(len(g)), g["mean"] * 100, 0.6, color=C1)
    for i, (m, n) in enumerate(zip(g["mean"], g["size"])): ax.text(i, m * 100 + 2, f"{m*100:.0f}%\n({n}檔日)", ha="center", fontsize=8, color="#191919")
    ax.set_xticks(range(len(g))); ax.set_xticklabels(lab); ax.set_xlabel(xl, fontsize=9); ax.set_ylim(0, 110)
    ax.axhline(x.touch.mean() * 100, color=GR, ls="--", lw=1); ax.text(len(g) - 0.5, x.touch.mean() * 100 + 2, "全部平均", fontsize=8, color="#666", ha="right")
axs[0].set_ylabel("之後碰到漲停的比例 %", fontsize=9)
fig.tight_layout(); fig.savefig(os.path.join(FIG, "f1_open.png"), dpi=170); plt.close()
# f2 拉漲停那一波 vs 失敗波段：對齊頂點
Z = pd.read_pickle(os.path.join(HERE, "cache", "wave.pkl")); Z = Z[Z.anc == "top"]
W = pd.read_pickle(os.path.join(HERE, "cache", "limq_w.pkl")); W["rel10"] = (W.rel // 10 * 10).astype(int)
fig, axs = plt.subplots(1, 3, figsize=(11, 3.4))
def med(z, c): return z.groupby(["rel", "eid"])[c].mean().groupby("rel").median().rolling(3, center=True, min_periods=1).mean()
for kind, col, lab in (("LU", C1, "拉到漲停的那一波（18 次）"), ("FAIL", C2, "漲>=3% 沒到漲停就回頭（106 次）")):
    z = Z[Z.kind == kind]
    for ax, c in zip(axs, ("sa", "imb", "of")):
        s = med(z, c); ax.plot(s.index / 60, s.values, color=col, lw=2, label=lab)
w = W[(W.rel10 <= 0) & (W.rel10 >= -900)]
s = w.groupby(["rel10", "key"]).othsum.mean().groupby("rel10").median().rolling(3, center=True, min_periods=1).mean()
axs[0].plot(s.index / 60, s.values, color=C1, lw=1.5, ls="--", label="拉漲停：扣掉漲停價那一檔")
for ax, t in zip(axs, ("委賣五檔總量（平常一檔的幾倍）", "委買委賣厚薄 imb（委賣厚為負）", "最近 30 秒外盤比")):
    ax.set_title(t, fontsize=10, color="#191919"); ax.set_xlabel("離波段頂點幾分鐘（0 = 碰漲停／失敗波段高點）", fontsize=8.5)
axs[0].legend(fontsize=7.5, frameon=False, loc="upper left")
fig.tight_layout(); fig.savefig(os.path.join(FIG, "f2_wave.png"), dpi=170); plt.close()
# f3 鎖漲停：排隊量 → 60 秒內打開
X = pd.read_pickle(os.path.join(HERE, "cache", "lock_samp.pkl"))
fig, axs = plt.subplots(1, 2, figsize=(10, 3.3))
for ax, (c, b, lab, xl) in zip(axs, (("q_vs_max", [0, .3, .5, .7, .9, 1.01], ["<30%", "30~50%", "50~70%", "70~90%", ">90%"], "排隊買漲停的量 ÷ 這次鎖住以來最多的時候"),
                                     ("sellv60", [-1, .05, .2, .5, 1, 999], ["<5%", "5~20%", "20~50%", "50~100%", ">100%"], "最近 60 秒成交量 ÷ 現在排隊量"))):
    g = X.groupby(pd.cut(X[c], b), observed=True).open60.agg(["mean", "size"])
    ax.bar(range(len(g)), g["mean"] * 100, 0.6, color=C2)
    for i, (m, n) in enumerate(zip(g["mean"], g["size"])): ax.text(i, m * 100 + 1.5, f"{m*100:.1f}%", ha="center", fontsize=8, color="#191919")
    ax.set_xticks(range(len(g))); ax.set_xticklabels(lab, fontsize=8.5); ax.set_xlabel(xl, fontsize=9); ax.set_ylim(0, 70)
axs[0].set_ylabel("之後 60 秒內打開漲停的比例 %", fontsize=9)
fig.tight_layout(); fig.savefig(os.path.join(FIG, "f3_lock.png"), dpi=170); plt.close()
# f4 例子：燿華(2367) 11/30、台玻(1802) 11/12
for key, fn in (("202611302367", "f4a"), ("202611121802", "f4b"), ("202611091802", "f4c")):
    df = G[key]; d = D.loc[key]; t0 = d.t_touch
    lim = d.lim; AP = df[[f"ap{k}" for k in range(1, 6)]].values; A = df[[f"a{k}" for k in range(1, 6)]].values
    atL = np.nansum(np.where(np.abs(AP - lim) < 1e-6, A, 0), 1)
    m = (df.t >= t0 - 900) & (df.t <= t0 + 1500); x = df[m]; xs = (x.t - t0) / 60
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 4.6), sharex=True, gridspec_kw={"height_ratios": [1.3, 1]})
    a1.plot(xs, x.px, color="#191919", lw=1.2); a1.axhline(lim, color=C2, ls="--", lw=1); a1.text(xs.iloc[0], lim, " 漲停價", color=C2, fontsize=8, va="bottom")
    a1.set_ylabel("成交價", fontsize=9); a1.set_title(f"{d['name']}({d.code}) {d.day[4:6]}/{d.day[6:]}　0 = 第一次碰漲停", fontsize=10, color="#191919")
    a2.fill_between(xs, atL[m.values], color=C2, alpha=0.5, lw=0, label="委賣掛在漲停價的張數")
    a2.plot(xs, x.qL, color=C1, lw=1.3, label="委買排隊買漲停的張數（含市價）")
    a2.set_ylabel("張", fontsize=9); a2.set_xlabel("分鐘", fontsize=9); a2.legend(fontsize=8, frameon=False, loc="upper left")
    for a in (a1, a2): a.axvline(0, color="#666", lw=0.8, ls=":")
    fig.tight_layout(); fig.savefig(os.path.join(FIG, fn + ".png"), dpi=170); plt.close()
print("ok")
