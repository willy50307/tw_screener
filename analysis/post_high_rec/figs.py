"""圖 → fig/*.png"""
import os, sys, json, numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
sys.stdout.reconfigure(encoding="utf-8")
plt.rcParams["font.family"] = ["Microsoft JhengHei", "DejaVu Sans"]; plt.rcParams["axes.unicode_minus"] = False
HERE = os.path.dirname(os.path.abspath(__file__)); FIG = os.path.join(HERE, "fig")
BLUE, ORG, GRAY, INK, GRN, RED = "#257de0", "#f47230", "#9a9a9a", "#333333", "#2a9d5c", "#d6453d"
def style(ax):
    for s in ("top", "right"): ax.spines[s].set_visible(False)
    ax.grid(axis="y", color="#eeeeee", lw=0.8); ax.tick_params(colors=INK, labelsize=8)
U = pd.read_pickle(os.path.join(HERE, "cache", "u.pkl"))
# F1 高點後跌幅分佈：過熱 0 vs ≥4
fig, ax = plt.subplots(figsize=(7.5, 3.2)); style(ax)
bins = np.arange(0, 14.5, 0.5)
for nm, m, c in [("過熱 0 個", U.hot == 0, GRAY), ("過熱 1~3 個", U.hot.between(1, 3), BLUE), ("過熱 ≥4 個", U.hot >= 4, ORG)]:
    v = U[m].DD.clip(upper=14)
    ax.hist(v, bins=bins, density=True, histtype="step", lw=2, color=c, label=f"{nm}（n={m.sum():,}，平均 {v.mean():.1f}%）")
ax.axvline(2.5, color="#bbbbbb", ls="--", lw=1); ax.axvline(4, color="#bbbbbb", ls="--", lw=1)
ax.text(1.2, ax.get_ylim()[1] * 0.92, "小跌區", color=GRAY, fontsize=8, ha="center"); ax.text(7, ax.get_ylim()[1] * 0.92, "大段（≥4%）", color=ORG, fontsize=8)
ax.set_xlabel("當天最高點之後最多跌了幾 %（到收盤為止）", fontsize=9); ax.set_ylabel("比例", fontsize=9); ax.legend(fontsize=8, frameon=False)
fig.tight_layout(); fig.savefig(os.path.join(FIG, "f1_dist.png"), dpi=160); plt.close(fig)
# F2 過熱計數 → 大段比例、代用放空，前後段
S = []
for k in range(0, 7):
    m = (U.hot == k) if k < 6 else (U.hot >= 6)
    for p in (False, True):
        x = U[m & (U.P2 == p)]; t = x[x.t1]
        S.append(dict(k=k, P2=p, big=x.big.mean() * 100, s1=t.s1r.mean(), n=len(x)))
S = pd.DataFrame(S)
fig, axs = plt.subplots(1, 2, figsize=(8, 3.0))
for ax, col, yl in [(axs[0], "big", "高點後跌 ≥4% 的比例 %"), (axs[1], "s1", "代用放空 收盤補 平均 %")]:
    style(ax); w = 0.38
    for i, (p, c, nm) in enumerate([(False, BLUE, "前段 2~8 月（多頭）"), (True, ORG, "後段 9~12 月（空頭）")]):
        s = S[S.P2 == p]; ax.bar(s.k + (i - 0.5) * w, s[col], w, color=c, label=nm)
    ax.set_xticks(range(7)); ax.set_xticklabels(["0", "1", "2", "3", "4", "5", "≥6"]); ax.set_xlabel("盤前過熱旗標個數", fontsize=9); ax.set_title(yl, fontsize=9.5)
axs[0].legend(fontsize=7.5, frameon=False)
fig.tight_layout(); fig.savefig(os.path.join(FIG, "f2_hot.png"), dpi=160); plt.close(fig)
# F3 條件穩定度散佈：前段扣基準 vs 後段扣基準
T = pd.read_csv(os.path.join(HERE, "out", "a_cond.csv"))
T = T[T.n >= 100]; T = T[~T.類.str.startswith("9 cc 盤中") & ~T.類.str.startswith("0")]
fig, ax = plt.subplots(figsize=(7.5, 5.2)); style(ax); ax.grid(axis="x", color="#eeeeee", lw=0.8)
cats = sorted(T.類.unique()); cmap = plt.get_cmap("tab10")
for i, c in enumerate(cats):
    x = T[T.類 == c]; ax.scatter(x.前扣, x.後扣, s=22, color=cmap(i), label=c, alpha=.85)
T["s"] = T.前扣 + T.後扣
lab = pd.concat([T.nlargest(7, "s"), T.nsmallest(3, "s")])
for k, r in enumerate(lab.itertuples()):
    ax.annotate(r.條件.strip("　└ "), (r.前扣, r.後扣), fontsize=7, color=INK, xytext=(-150 if r.s > 0 else 8, -10 * (k % 7) + (25 if r.s > 0 else -5)),
                textcoords="offset points", arrowprops=dict(arrowstyle="-", color="#bbbbbb", lw=0.6))
ax.axhline(0, color="#999", lw=0.8); ax.axvline(0, color="#999", lw=0.8)
ax.plot([-2, 2], [-2, 2], color="#dddddd", lw=1, ls="--")
ax.set_xlabel("前段（2~8 月）高點後跌幅 比基準多幾 %", fontsize=9); ax.set_ylabel("後段（9~12 月）比基準多幾 %", fontsize=9)
ax.legend(fontsize=7, frameon=False, loc="upper left", ncol=2)
fig.tight_layout(); fig.savefig(os.path.join(FIG, "f3_scatter.png"), dpi=160); plt.close(fig)
# F4 代用放空：過熱 × 進場時間 熱圖
tb = pd.cut(U.s1m, [-1, 14, 29, 59, 119, 240], labels=["9:10~15", "9:15~30", "9:30~10", "10~11", "11~13"])
hb = pd.cut(U.hot, [-1, 0, 2, 4, 99], labels=["0", "1~2", "3~4", "≥5"])
P = U[U.t1].groupby([hb[U.t1], tb[U.t1]], observed=True).s1r.agg(["mean", "size"])
M = P["mean"].unstack(); N = P["size"].unstack()
fig, ax = plt.subplots(figsize=(6.2, 2.8))
im = ax.imshow(M.values, cmap="RdYlGn", vmin=-1.5, vmax=1.5, aspect="auto")
for i in range(M.shape[0]):
    for j in range(M.shape[1]):
        ax.text(j, i, f"{M.values[i, j]:+.2f}\n({N.values[i, j]})", ha="center", va="center", fontsize=7.5)
ax.set_xticks(range(M.shape[1])); ax.set_xticklabels(M.columns, fontsize=8); ax.set_yticks(range(M.shape[0])); ax.set_yticklabels(M.index, fontsize=8)
ax.set_xlabel("進場時間（回落 1% 那分鐘）", fontsize=9); ax.set_ylabel("過熱旗標個數", fontsize=9)
ax.set_title("代用放空 收盤補 平均報酬 %（括號＝筆數，未扣成本）", fontsize=9.5)
fig.tight_layout(); fig.savefig(os.path.join(FIG, "f4_heat.png"), dpi=160); plt.close(fig)
# F5 錄影燈號：燈後最深跌幅分佈 10:00 前 vs 後
X = pd.read_pickle(os.path.join(HERE, "cache", "bsig2.pkl"))
fig, ax = plt.subplots(figsize=(7.5, 3.0)); style(ax)
bins = [-1, 0.5, 1, 1.5, 2.5, 3, 4, 6, 99]; lab = ["<0.5", "0.5~1", "1~1.5", "1.5~2.5", "2.5~3", "3~4", "4~6", "≥6"]
for i, (nm, m, c) in enumerate([("10:00 前亮", X.early, ORG), ("10:00 後亮", ~X.early, GRAY)]):
    v = pd.cut(X[m].mfe, bins, labels=lab).value_counts(normalize=True).reindex(lab) * 100
    ax.bar(np.arange(len(lab)) + (i - 0.5) * 0.4, v.values, 0.4, color=c, label=f"{nm}（{m.sum()} 顆，平均 {X[m].mfe.mean():.1f}%）")
ax.set_xticks(range(len(lab))); ax.set_xticklabels(lab, fontsize=8); ax.set_xlabel("燈亮後到收盤最多跌幾 %", fontsize=9); ax.set_ylabel("%", fontsize=9)
ax.legend(fontsize=8, frameon=False)
fig.tight_layout(); fig.savefig(os.path.join(FIG, "f5_lamp.png"), dpi=160); plt.close(fig)
print("ok")
