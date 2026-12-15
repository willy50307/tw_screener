"""score.csv → 比較表、家族分析、排名、圖（out/*.csv、fig/*.png）"""
import os, sys, json, hashlib, numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out"); FIG = os.path.join(HERE, "fig")
plt.rcParams["font.sans-serif"] = ["Microsoft JhengHei", "DejaVu Sans"]; plt.rcParams["axes.unicode_minus"] = False; plt.rcParams["font.family"] = "sans-serif"
R = pd.read_csv(os.path.join(OUT, "score.csv"))
LM = json.load(open(os.path.join(HERE, "cache", "lamps.json"), encoding="utf-8"))
TIPS = json.load(open(os.path.join(HERE, "cache", "tips.json"), encoding="utf-8"))
ORDER = list(TIPS)

# 扣基準（同一段、同一邊的亂猜）
b = R[R["mode"] == "base"].set_index(["side", "seg"])
for c in ("r5", "r15", "r30", "win", "wash", "top"):
    R[c + "x"] = R[c] - R.apply(lambda r: b.loc[(r.side, r.seg), c], axis=1)

def fam(m):
    if m in ("now", "bal", "strict", "xg"): return "基本四種"
    if m in ("bals", "xgs", "eff", "conf"): return "強／背離／量縮"
    if m in ("balt", "strictt", "xgt", "balp", "balpw", "strictp"): return "分級／推比"
    n = int(m[1:])
    return "推01~20" if n <= 20 else ("推21~30" if n <= 30 else "推31~45 新訊號")
FAMS = ["基本四種", "強／背離／量縮", "分級／推比", "推01~20", "推21~30", "推31~45 新訊號"]
COL = dict(zip(FAMS, ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#6a4ce2"]))
R["fam"] = R["mode"].map(lambda m: "基準" if m == "base" else fam(m))

# 燈號完全一樣的模式（同一邊、同一種燈）歸成一組
sig = {}
for m in ORDER:
    for s in ("o", "i"):
        for kd in ("exh", "weak"):
            h = hashlib.md5(json.dumps([[k, [e[2] for e in LM["ev"][k][m] if e[1] == s and e[0] == kd]] for k in sorted(LM["ev"])]).encode()).hexdigest()
            sig[(m, s, kd)] = h
R["sig"] = [sig.get((m, s, k), m) for m, s, k in zip(R["mode"], R.side, R.kind)]


def wide(side, kind):
    x = R[(R.side == side) & (R.kind == kind) & (R["mode"] != "base")]
    P = x.pivot_table(index="mode", columns="seg", values=["n", "perday", "top", "catch", "dtop", "gap", "r5x", "r15x", "r30x", "r15", "win", "winx", "wash", "cont", "early"])
    P.columns = [f"{a}_{b}" for a, b in P.columns]
    P["name"] = [TIPS[m]["name"] for m in P.index]; P["fam"] = [fam(m) for m in P.index]
    P["sig"] = [sig[(m, side, kind)] for m in P.index]
    return P


def rank(P, seg, nmin):
    v = P[P[f"n_{seg}"] >= nmin]
    rk = pd.concat([v[f"top_{seg}"].rank(ascending=False), v[f"win_{seg}"].rank(ascending=False),
                    v[f"r15x_{seg}"].rank(ascending=False), v[f"wash_{seg}"].rank()], axis=1)
    return rk.mean(axis=1)


res = {}
for side in ("o", "i"):
    P = wide(side, "exh")
    P["score_v"] = rank(P, "驗證", 60); P["score_t"] = rank(P, "調參", 20)
    P["rk_v"] = P.score_v.rank(method="min"); P["rk_t"] = P.score_t.rank(method="min")
    P = P.sort_values(["score_v", "top_驗證"], ascending=[True, False])
    P.to_csv(os.path.join(OUT, f"modes_{side}.csv"), encoding="utf-8-sig")
    res[side] = P
    print("=====", side); print(P[["name", "n_驗證", "perday_驗證", "top_驗證", "catch_驗證", "win_驗證", "wash_驗證", "r15x_驗證", "gap_驗證", "score_v", "rk_v", "top_調參", "rk_t"]].head(25).round(2).to_string())

# 轉弱燈
W = wide("o", "weak"); W.to_csv(os.path.join(OUT, "weak_o.csv"), encoding="utf-8-sig")
# 家族
o = res["o"]; F = o[o["n_驗證"] >= 40].groupby("fam").agg(模式數=("name", "size"), 在頂=("top_驗證", "median"), 抓頂=("catch_驗證", "median"), 勝率=("win_驗證", "median"),
                                                     被洗=("wash_驗證", "median"), r15x=("r15x_驗證", "median"), 每天=("perday_驗證", "median"),
                                                     在頂_調參=("top_調參", "median")).reindex(FAMS)
F.to_csv(os.path.join(OUT, "fam_o.csv"), encoding="utf-8-sig"); print(F.round(2))
# 確認型 vs 沒確認（推01~30）
pp = o[o.fam.isin(["推01~20", "推21~30"])].copy()
pp["conf"] = pp.name.str.contains("確認")
C = pp.groupby("conf")[["top_驗證", "catch_驗證", "win_驗證", "wash_驗證", "r15x_驗證", "gap_驗證", "perday_驗證", "top_調參"]].median()
C.to_csv(os.path.join(OUT, "conf_o.csv"), encoding="utf-8-sig"); print(C.round(2))
# 基準
B = R[R["mode"] == "base"][["side", "seg", "n", "perday", "top", "catch", "dtop", "gap", "r5", "r15", "r30", "win", "wash", "cont"]]
B.to_csv(os.path.join(OUT, "base.csv"), index=False, encoding="utf-8-sig"); print(B.round(2).to_string())

# ---------- 圖
def scatter(P, fn, title):
    fig, ax = plt.subplots(figsize=(9.5, 5.6), dpi=150)
    v = P[P["n_驗證"] >= 20]
    for f in FAMS:
        x = v[v.fam == f]
        ax.scatter(x["perday_驗證"], x["top_驗證"], s=46, color=COL[f], label=f, edgecolor="white", linewidth=1.2, zorder=3)
    bb = R[(R["mode"] == "base") & (R.side == P.index.name if False else (R["mode"] == "base")) & (R.seg == "驗證")]
    for _, r in v[v.rk_v <= 5].iterrows():
        ax.annotate(r["name"].split(" ")[0] if r["name"].startswith("推") else r["name"], (r["perday_驗證"], r["top_驗證"]), xytext=(5, 4), textcoords="offset points", fontsize=8.5, color="#191919")
    for m in ("bal", "strict", "xg", "now", "bals"):
        if m in v.index:
            r = v.loc[m]; ax.annotate(r["name"], (r["perday_驗證"], r["top_驗證"]), xytext=(5, -10), textcoords="offset points", fontsize=8, color="#666666")
    ax.set_xscale("log"); ax.set_xlabel("每檔每天亮幾顆（對數刻度）"); ax.set_ylabel("在頂比例 %（驗證段）"); ax.set_title(title, fontsize=11, loc="left")
    ax.grid(color="#eeeeee", zorder=0); [ax.spines[s].set_visible(False) for s in ("top", "right")]
    ax.legend(fontsize=8, frameon=False, loc="upper right"); fig.tight_layout(); fig.savefig(os.path.join(FIG, fn)); plt.close(fig)
scatter(res["o"], "f1_freq_top_o.png", "買盤竭盡：亮得越少越準（驗證段，至少 20 顆的模式）")

def stab(P, fn, title):
    fig, ax = plt.subplots(figsize=(7.2, 5.6), dpi=150)
    v = P[(P["n_驗證"] >= 20) & (P["n_調參"] >= 15)]
    for f in FAMS:
        x = v[v.fam == f]; ax.scatter(x["top_調參"], x["top_驗證"], s=42, color=COL[f], label=f, edgecolor="white", linewidth=1.2, zorder=3)
    lim = [0, 80]; ax.plot(lim, lim, color="#bbbbbb", lw=1, ls="--", zorder=1); ax.text(62, 66, "一樣準", color="#999999", fontsize=8)
    ax.set_xlim(lim); ax.set_ylim(lim); ax.set_xlabel("調參段 在頂 %"); ax.set_ylabel("驗證段 在頂 %"); ax.set_title(title, fontsize=11, loc="left")
    ax.grid(color="#eeeeee", zorder=0); [ax.spines[s].set_visible(False) for s in ("top", "right")]
    ax.legend(fontsize=8, frameon=False, loc="upper left"); fig.tight_layout(); fig.savefig(os.path.join(FIG, fn)); plt.close(fig)
stab(res["o"], "f2_stab_o.png", "買盤竭盡：調參段 vs 驗證段的在頂比例（線下面 = 變差）")

def bars(P, fn):
    v = P[P["n_驗證"] >= 60].head(15).iloc[::-1]
    fig, axs = plt.subplots(1, 3, figsize=(11, 5.4), dpi=150, sharey=True)
    for ax, (c, t) in zip(axs, [("top_驗證", "在頂 %"), ("win_驗證", "勝率 %"), ("r15x_驗證", "15 分跌幅 扣基準 %")]):
        ax.barh(range(len(v)), v[c], color=[COL[f] for f in v.fam], height=0.62)
        for i, x in enumerate(v[c]): ax.text(x, i, f" {x:.1f}" if "r15" not in c else f" {x:.2f}", va="center", fontsize=7.5)
        ax.set_title(t, fontsize=10, loc="left"); ax.grid(axis="x", color="#eeeeee"); [ax.spines[s].set_visible(False) for s in ("top", "right")]
    axs[0].set_yticks(range(len(v))); axs[0].set_yticklabels(v["name"], fontsize=8)
    fig.suptitle("買盤竭盡 綜合排名前 15（驗證段，至少 60 顆）", fontsize=11, x=0.01, ha="left"); fig.tight_layout(); fig.savefig(os.path.join(FIG, fn)); plt.close(fig)
bars(res["o"], "f3_top15_o.png")
scatter(res["i"], "f4_freq_top_i.png", "賣盤竭盡：所有模式都在 25% 以下（驗證段）")
print("ok")
