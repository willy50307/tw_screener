import os, pickle, numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
for f in ("Microsoft JhengHei", "Microsoft YaHei"):
    if any(f in x.name for x in font_manager.fontManager.ttflist): plt.rcParams["font.sans-serif"] = [f]; break
plt.rcParams.update({"axes.unicode_minus": False, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#c2c2c2",
                     "axes.labelcolor": "#666666", "xtick.color": "#666666", "ytick.color": "#666666", "axes.grid": True, "grid.color": "#e7e7e7", "grid.linewidth": 0.6})
HERE = os.path.dirname(os.path.abspath(__file__)); FIG = os.path.join(HERE, "fig")
C1, C2, GR = "#257de0", "#f47230", "#9c9c9c"
# 1 轉折前後五檔輪廓
Z = pd.read_pickle(os.path.join(HERE, "cache", "prof.pkl"))
fig, axs = plt.subplots(2, 3, figsize=(11, 5.6), sharex=True)
items = [("imb5", "委買委賣厚薄（委買多為正）"), ("bsum", "委買五檔總量"), ("asum", "委賣五檔總量"), ("flow30", "近30秒 外盤-內盤（主動買為正）"), ("bmax", "委買最大單"), ("amax", "委賣最大單")]
for ax, (c, nm) in zip(axs.ravel(), items):
    for kind, col, lab in (("L", C1, "拉升起點（之後漲>=2%）"), ("H", C2, "下殺起點（之後跌>=2%）")):
        s = Z[Z.kind == kind].groupby("rel")[c].mean().rolling(3, center=True, min_periods=1).mean()
        ax.plot(s.index, s.values, color=col, lw=2, label=lab)
    ax.axhline(0, color="#c2c2c2", lw=1); ax.axvline(0, color="#666", lw=0.8, ls=":")
    ax.set_title(nm, fontsize=10, color="#191919")
for ax in axs[1]: ax.set_xlabel("離轉折幾秒（0 = 波段起點）", fontsize=9)
for ax in axs[:, 0]: ax.set_ylabel("比平常多幾個標準差", fontsize=9)
axs[0, 0].legend(fontsize=8, frameon=False, loc="lower left")
fig.tight_layout(); fig.savefig(os.path.join(FIG, "f1_profile.png"), dpi=170); plt.close()
# 2 imb5 z → 之後 3 分中價報酬（前段／後段）
F = pd.read_pickle(os.path.join(HERE, "cache", "featm.pkl")); F = F[F.valid & F.m180.notna() & (F.tod >= 2)]
bins = [-99, -2, -1, -0.3, 0.3, 1, 2, 99]; labs = ["<=-2", "-2~-1", "-1~-0.3", "-0.3~0.3", "0.3~1", "1~2", ">=2"]
fig, ax = plt.subplots(figsize=(8, 3.6)); x = np.arange(len(labs)); wd = 0.38
for k, (part, col, lab) in enumerate(((True, C1, "前段 10/29~11/13"), (False, C2, "後段 11/16~12/11"))):
    m = F[F.train == part].groupby(pd.cut(F[F.train == part].z_imb5, bins), observed=True).m180.mean().values
    ax.bar(x + (k - 0.5) * wd, m, wd - 0.04, color=col, label=lab)
ax.axhline(F.m180.mean(), color=GR, lw=1, ls="--"); ax.text(len(labs) - 0.5, F.m180.mean(), " 平均", color="#666", fontsize=8, va="center")
ax.axhline(0, color="#c2c2c2", lw=1)
ax.set_xticks(x); ax.set_xticklabels(labs); ax.set_xlabel("委買委賣厚薄 imb5（跟這檔這天平常比，標準差；負 = 委賣特別厚）", fontsize=9)
ax.set_ylabel("之後 3 分鐘中價報酬 %", fontsize=9); ax.legend(fontsize=8, frameon=False)
fig.tight_layout(); fig.savefig(os.path.join(FIG, "f2_imb.png"), dpi=170); plt.close()
# 3 突破那一刻：先 +1% 的比例
R = pd.read_pickle(os.path.join(HERE, "cache", "breakout.pkl"))
R["g"] = np.where(R.kind == "一般創5分新高", "一般創5分新高", np.where(R.kind == "牆突破", pd.cut(R.dip, [-0.1, 0.6, 1.6, 99], labels=["委賣大單被吃過\n沒先跌", "委賣大單被吃過\n先跌1檔", "委賣大單被吃過\n先跌>=2檔"]).astype(str), None))
R = R[R.g.notna() & (R.g != "nan")]
order = ["一般創5分新高", "委賣大單被吃過\n沒先跌", "委賣大單被吃過\n先跌1檔", "委賣大單被吃過\n先跌>=2檔"]
fig, ax = plt.subplots(figsize=(8, 3.6)); x = np.arange(len(order))
for k, (part, col, lab) in enumerate(((True, C1, "前段"), (False, C2, "後段"))):
    d = R[R.train == part]; v = [(d[d.g == o].fh == 1).mean() * 100 for o in order]; n = [len(d[d.g == o]) for o in order]
    bars = ax.bar(x + (k - 0.5) * 0.38, v, 0.34, color=col, label=lab)
    for b, nn in zip(bars, n): ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.8, f"{b.get_height():.0f}%\n({nn})", ha="center", fontsize=7.5, color="#191919")
ax.axhline(100 / 3, color=GR, ls="--", lw=1); ax.text(3.55, 100 / 3, "亂走\n33%", fontsize=7.5, color="#666", va="center")
ax.set_xticks(x); ax.set_xticklabels(order, fontsize=8.5); ax.set_ylabel("10 分內先漲 1%（先跌 0.5% 算輸）", fontsize=9); ax.set_ylim(0, 65)
ax.legend(fontsize=8, frameon=False, loc="upper left")
fig.tight_layout(); fig.savefig(os.path.join(FIG, "f3_break.png"), dpi=170); plt.close()
# 4 範例
G = pickle.load(open(os.path.join(HERE, "cache", "g1s.pkl"), "rb")); W = pd.read_pickle(os.path.join(HERE, "cache", "walls.pkl"))
def case(key, t0, fn, title):
    g = G[key]; w = W[(W.key == key) & (W.side == "ask") & (W.t == t0)].iloc[0]
    i0 = int(np.searchsorted(g.t.values, t0)); a = max(0, i0 - 180); b = min(len(g), i0 + 900)
    s = g.iloc[a:b]; tt = (s.t.values - t0) / 60
    mid = pd.Series(np.where(s.valid, (s.bp1 + s.ap1) / 2, np.nan)).ffill().values
    # 牆價那一檔的委賣量
    qa = np.full(len(s), np.nan)
    for k in range(1, 6): qa = np.where(s[f"ap{k}"].values == w.wp, s[f"a{k}"].values, qa)
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(8.5, 4.4), sharex=True, gridspec_kw=dict(height_ratios=[3, 1.3]))
    a1.plot(tt, s.px.values, color="#191919", lw=1, label="成交價"); a1.plot(tt, mid, color=C1, lw=1.6, label="中價")
    end = w.wait / 60 if w.wait == w.wait else 15
    a1.hlines(w.wp, 0, end, color=C2, lw=2.2, ls="--", label=f"委賣大單 {w.wp:g}（{w.q:.0f}倍）")
    a1.axvline(0, color=C2, lw=0.8, ls=":")
    if w.fate == "突破": a1.axvline(w.wait / 60, color="#666", lw=0.8, ls=":"); a1.text(w.wait / 60, a1.get_ylim()[1], " 吃過去", fontsize=8, va="top", color="#666")
    a1.text(0, a1.get_ylim()[0], " 大單出現", fontsize=8, va="bottom", color=C2)
    a1.legend(fontsize=8, frameon=True, framealpha=0.9, edgecolor="none", loc="best"); a1.set_title(title, fontsize=10.5, color="#191919")
    a2.plot(tt, qa, color=C2, lw=1.5); a2.set_ylabel("牆價那檔\n委賣量(倍)", fontsize=8); a2.set_xlabel("分鐘（0 = 大單出現）", fontsize=9)
    fig.tight_layout(); fig.savefig(os.path.join(FIG, fn), dpi=170); plt.close()
cases = [("202610296418", "f4a.png", "詠昇(6418) 10/29：委賣 52.6 掛大單 → 先跌 3 檔 → 79 秒後吃過去，10 分內再漲 7%"),
         ("202611121802", "f4b.png", "台玻(1802) 11/12：委賣 79.4 大單 → 先跌 6 檔 → 吃過去後再漲約 4%"),
         ("202610293167", "f4c.png", "大量(3167) 10/29：委賣 1005 大單 → 先跌 6.5 檔 → 吃過去就是最高（失敗例）")]
for (key, fn, ttl), t0 in zip(cases, [W[(W.key == "202610296418") & (W.side == "ask") & (W.fate == "突破") & (W.pre_dip >= 2)].sort_values("t").t.iloc[0],
                                       W[(W.key == "202611121802") & (W.side == "ask") & (W.fate == "突破") & (W.wp == 79.4)].t.iloc[0],
                                       W[(W.key == "202610293167") & (W.side == "ask") & (W.fate == "突破") & (W.pre_dip >= 2)].t.iloc[0]]):
    case(key, t0, fn, ttl)
print("ok")
