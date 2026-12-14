import os, sqlite3, pickle, numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.rcParams["font.family"] = "Microsoft JhengHei"; plt.rcParams["axes.unicode_minus"] = False
HERE = os.path.dirname(os.path.abspath(__file__)); FIG = os.path.join(HERE, "fig")
BLUE, ORG, GRAY, INK = "#257de0", "#f47230", "#9a9a9a", "#333333"
def style(ax):
    for s in ("top", "right"): ax.spines[s].set_visible(False)
    ax.grid(axis="y", color="#eeeeee", lw=0.8); ax.tick_params(colors=INK, labelsize=8)
# F1 大樣本：開高 2~9.4%，三組的中位數路徑（相對開盤）
A = pd.read_pickle(os.path.join(HERE, "cache", "a_prob.pkl")); A = A[A.gap >= 2]
con = sqlite3.connect(os.path.join(HERE, "..", "..", "data", "stocks.db"))
K = pd.read_sql("select code, ts, close from intraday where tf='5' and length(code)=4", con)
K["day"] = pd.to_datetime(K.ts, unit="s").dt.strftime("%Y-%m-%d"); K["hm"] = (K.ts % 86400) // 60
K = K[(K.hm >= 540) & (K.hm < 810)].set_index(["code", "day"])
grp = {"10:30 前碰漲停": (A.touch & (A.t_touch <= 630)), "10:30 後才碰": (A.touch & (A.t_touch > 630)), "沒碰漲停": ~A.touch}
col = {"10:30 前碰漲停": BLUE, "10:30 後才碰": ORG, "沒碰漲停": GRAY}
fig, ax = plt.subplots(figsize=(8, 3.8)); style(ax)
for nm, m in grp.items():
    M = []
    for r in A[m].itertuples():
        try: k = K.loc[(r.code, r.day)]
        except KeyError: continue
        s = pd.Series(((1 + r.gap / 100) ** -1 * (k.close.values / r.ref) - 1) * 100, index=k.hm.values)
        s = s.clip(upper=((r.lim / r.ref) / (1 + r.gap / 100) - 1) * 100)
        M.append(s.reindex(range(540, 810, 5)))
    M = pd.concat(M, axis=1); med = M.median(1); q1, q3 = M.quantile(.25, 1), M.quantile(.75, 1)
    x = (med.index - 540) / 60 + 9
    ax.plot(x, med.values, color=col[nm], lw=2, label=f"{nm}（{M.shape[1]}）"); ax.fill_between(x, q1, q3, color=col[nm], alpha=.12, lw=0)
ax.axhline(0, color="#cccccc", lw=1); ax.axvspan(9, 9 + 5 / 60, color="#f3f7fd")
ax.set_xticks([9, 9.5, 10, 10.5, 11, 12, 13]); ax.set_xticklabels(["9:00", "9:30", "10:00", "10:30", "11:00", "12:00", "13:00"])
ax.set_ylabel("相對開盤價 %", color=INK); ax.legend(frameon=False, fontsize=8, loc="upper left")
ax.set_title("開高 2~9.4% 的檔日：5 分K 收盤相對開盤（中位數，色帶＝中間一半）", fontsize=10, color=INK, loc="left")
fig.tight_layout(); fig.savefig(os.path.join(FIG, "f1_path.png"), dpi=170); plt.close(fig)
# F2 錄影：碰漲停的檔日，開盤到 10:30 的走勢
T = pickle.load(open(os.path.join(HERE, "cache", "ticks.pkl"), "rb")); D = pd.read_pickle(os.path.join(HERE, "cache", "days.pkl"))
X = pd.read_pickle(os.path.join(HERE, "cache", "b_feat.pkl")).set_index(["day", "code"])
L = D[D.touch & (D.n >= 500)].sort_values("t_touch")
n = len(L); cols = 5; rows_ = int(np.ceil(n / cols))
fig, axs = plt.subplots(rows_, cols, figsize=(11, 2.0 * rows_), sharey=True)
for ax, r in zip(axs.ravel(), L.itertuples()):
    tk = np.array([t[:3] for t in T[(r.day, r.code)]["ticks"]], float); s = (tk[:, 0] - r.d0) / 3600; p = (tk[:, 1] / r.ref - 1) * 100
    m = (s >= 9) & (s <= max(10.5, (r.t_touch / 3600) + 0.25)); style(ax)
    ax.plot(s[m], p[m], color=BLUE, lw=0.9); ax.axhline(r.gap, color=GRAY, lw=0.7, ls="--"); ax.axhline(0, color="#dddddd", lw=0.7)
    ax.axvspan(9, 9 + 5 / 60, color="#fde9dc"); ax.axvline(r.t_touch / 3600, color=ORG, lw=0.8)
    tt = "%d:%02d" % (r.t_touch // 3600, r.t_touch % 3600 // 60)
    ax.set_title(f"{r.day[4:6]}/{r.day[6:]} {r.name}({r.code}) 碰 {tt}", fontsize=8, color=INK)
    lo, hi = s[m].min(), s[m].max(); ax.set_xticks([9, 10] + ([12, 13] if hi > 11.5 else [])); ax.set_xticklabels([f"{int(v)}:00" for v in ax.get_xticks()], fontsize=7)
for ax in axs.ravel()[n:]: ax.axis("off")
fig.suptitle("錄影裡碰到漲停的檔日（藍＝成交價 %、虛線＝開盤、淡橘＝開盤 5 分鐘、橘線＝第一次碰漲停）", fontsize=10, color=INK)
fig.tight_layout(); fig.savefig(os.path.join(FIG, "f2_small.png"), dpi=160); plt.close(fig)
# F3 錄影：開高>=1% 的檔日，前 5 分 漲幅 vs 外盤比
Y = X.reset_index(); Y = Y[(Y.gap >= 1) & (Y.gap < 9.4) & ~(Y.t_touch < 5)]
fig, axs = plt.subplots(1, 2, figsize=(9.5, 3.8))
for ax, (xc, yc, xl, yl) in zip(axs, (("r5", "of5", "開盤後 5 分漲跌 %（對開盤）", "前 5 分外盤比"), ("r5", "imb5", "開盤後 5 分漲跌 %（對開盤）", "前 5 分委買委賣厚薄（+ 委買厚）"))):
    style(ax); ax.grid(axis="x", color="#eeeeee", lw=0.8)
    for t, c, lab in ((False, GRAY, "沒碰漲停"), (True, BLUE, "之後碰漲停")):
        z = Y[Y.touch == t]; ax.scatter(z[xc], z[yc], s=36, color=c, edgecolor="white", lw=1, label=f"{lab}（{len(z)}）", zorder=3)
    ax.axvline(1, color=ORG, lw=0.8, ls="--"); ax.axhline(0.55 if yc == "of5" else 0.1, color=ORG, lw=0.8, ls="--")
    ax.set_xlabel(xl, fontsize=8.5, color=INK); ax.set_ylabel(yl, fontsize=8.5, color=INK)
axs[0].legend(frameon=False, fontsize=8, loc="upper left")
fig.tight_layout(); fig.savefig(os.path.join(FIG, "f3_scatter.png"), dpi=170); plt.close(fig)
print("ok")
