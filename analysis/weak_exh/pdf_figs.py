"""成績說明 PDF 用的圖 → fig/*.png"""
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import score_all as S
plt.rcParams.update({"font.family": "Microsoft JhengHei", "axes.unicode_minus": False, "font.size": 9})
L = S.L; NAMES = {}
import json, re
src = open("../../static/daytrade.js", encoding="utf-8").read()
for k, n in re.findall(r'\n  (\w+)\s*:\s*\{name: "([^"]+)"', src): NAMES[k] = n
def tod(t): return (np.asarray(t) % 86400) / 3600
def fmt_ax(ax, t0, t1):
    ticks = np.arange(np.ceil(t0 * 4) / 4, t1 + 1e-9, 0.25 if t1 - t0 < 2 else 0.5)
    ax.set_xticks(ticks); ax.set_xticklabels([f"{int(h):02d}:{int(round((h % 1) * 60)):02d}" for h in ticks]); ax.set_xlim(t0, t1)
def price(key):
    s = np.array(L[key]["slots"], float); return s[:, 0] + 5, s[:, 1]
def lamps(key, m, side="o"):
    return [(e["t"], e["kind"], S.oc(side, key, e["t"])) for e in L[key]["ev"][m] if e.get("side") == side and e.get("kind") in ("exh", "weak")]
def draw_rallies(ax, key, side="o", t0=9, t1=13.5, label=True):
    R = S.RLr[side]; ref = L[key]["ref"]
    for _, r in R[R.key == key].iterrows():
        a, b = tod(r.t0), tod(r.t1)
        if b < t0 or a > t1: continue
        p1 = r.p1 if side == "o" else 2 * ref - r.p1
        ax.axvspan(a, b, color="#e74c3c" if side == "o" else "#27ae60", alpha=0.07, lw=0)
        ax.add_patch(Rectangle((b - 5 / 60, p1 - 0.006 * ref), 10 / 60, 0.012 * ref, fc="#f1c40f", ec="#d4a017", alpha=0.35, lw=1, zorder=1))
        if label: ax.text(b + 5.5 / 60, p1, (f"頂\n漲{r.up:.1f}%\n→跌{r.dn:.1f}%" if side == "o" else f"底\n跌{r.up:.1f}%\n→彈{r.dn:.1f}%"),
                          ha="left", va="center", fontsize=7, color="#8a6d00", zorder=7)

# 圖1：穩懋 12/14 指標圖解
key = "20261214_3105"; ts, px = price(key); ref = L[key]["ref"]
fig, ax = plt.subplots(figsize=(10.5, 4.6))
m = (tod(ts) >= 9) & (tod(ts) <= 10.5); ax.plot(tod(ts)[m], px[m], color="#333", lw=1)
draw_rallies(ax, key, t0=9, t1=10.5)
for ii, (t, kd, o) in enumerate(lamps(key, "p09")):
    if tod(t) > 10.5: continue
    ok = o["rid"] >= 0; mk = "v" if kd == "exh" else "v"
    ax.scatter(tod(t), o["p"], marker="v", s=70 if kd == "exh" else 45, color=("#c0392b" if kd == "exh" else "#f39c12"), ec="k", lw=0.5, zorder=5)
    ax.text(tod(t) + (-0.04 if kd == "weak" else 0.04), o["p"] + (0.010 if kd == "exh" else -0.008) * ref, S.base.hm(t)[:5] + ("竭盡" if kd == "exh" else "轉弱") + ("○" if ok else "×"), ha="center", fontsize=7.5, color="#1e8449" if ok else "#922b21", zorder=6)
fmt_ax(ax, 9, 10.5); ax.set_ylabel("股價"); ax.grid(alpha=0.25)
ax.set_title("穩懋(3105) 12/14 9:00~10:30　推09 平衡・轉弱後確認 的買盤燈", loc="left", fontsize=10.5)
ax.text(0.01, 0.03, "淡紅底 = 一段「真拉升」（從低點漲 2% 以上，之後又跌 1.5% 以上）　黃框 = 這段的「頂」區（最高點前後 5 分鐘、上下 0.6%）\n▼紅 = 買盤竭盡、▼橘 = 買盤轉弱；○ = 燈落在黃框裡（算「在頂」），× = 沒落在黃框裡",
        transform=ax.transAxes, fontsize=8, va="bottom", bbox=dict(fc="white", ec="#ccc", alpha=0.9))
fig.tight_layout(); fig.savefig("fig/f1_concept.png", dpi=170); plt.close(fig)

# 圖2：一顆燈之後怎麼算 再創高／勝／15 分後
fig, axs = plt.subplots(1, 2, figsize=(10.5, 3.9))
def outcome_panel(ax, key, t, title):
    ts, px = price(key); ref = L[key]["ref"]; o = S.oc("o", key, t); p = o["p"]; T = tod(t)
    m = (tod(ts) >= T - 0.35) & (tod(ts) <= T + 0.55); ax.plot(tod(ts)[m], px[m], color="#333", lw=1)
    D = S.SIDE["o"][key]; j = np.searchsorted(D.ts, t, side="right") - 1; hi = D.hw[max(0, np.searchsorted(D.ts, t - 2700)):j + 1].max()
    ax.scatter(T, p, marker="v", s=80, color="#c0392b", ec="k", zorder=5); ax.annotate("亮燈 " + S.base.hm(t)[:5], (T, p), (T - 0.3, p - 0.004 * ref), fontsize=8, arrowprops=dict(arrowstyle="->", lw=0.7))
    ax.axvspan(T, T + 0.25, color="#3498db", alpha=0.06); ax.axvspan(T, T + 0.5, color="#3498db", alpha=0.04)
    ax.hlines(hi + 0.005 * ref, T, T + 0.25, color="#8e44ad", ls="--", lw=1.1); ax.text(T + 0.25, hi + 0.005 * ref, " 再創高線\n（波段高 +0.5%）", fontsize=7.5, color="#8e44ad", va="center")
    ax.hlines(p - 0.01 * ref, T, T + 0.5, color="#1e8449", ls=":", lw=1.3); ax.text(T + 0.5, p - 0.01 * ref, " 跌 1%\n（勝）", fontsize=7.5, color="#1e8449", va="center")
    ax.hlines(p + 0.005 * ref, T, T + 0.5, color="#c0392b", ls=":", lw=1.3); ax.text(T + 0.5, p + 0.005 * ref, " 漲 0.5%（輸）", fontsize=7.5, color="#c0392b", va="center")
    j15 = np.searchsorted(ts, t + 900); ax.scatter(tod(ts[j15]), px[j15], s=25, color="#2980b9", zorder=5)
    ax.annotate((lambda d: f"15 分後跌 {d:.2f}%" if d >= 0 else f"15 分後漲 {-d:.2f}%")((p - px[j15]) / ref * 100), (tod(ts[j15]), px[j15]), (tod(ts[j15]) + 0.03, px[j15] - 0.008 * ref), fontsize=7.5, color="#2980b9", arrowprops=dict(arrowstyle="->", lw=0.6, color="#2980b9"))
    res = f"在頂 {'○' if o['rid'] >= 0 else '×'}　再創高 {'是' if o['cont'] else '否'}　勝負 {'勝' if o['win'] == 1 else '輸' if o['win'] == -1 else '平'}"
    ax.set_title(title + "\n" + res, loc="left", fontsize=9.5); fmt_ax(ax, T - 0.35, T + 0.7); ax.grid(alpha=0.25)
    ax.text(T + 0.125, ax.get_ylim()[0], "15 分", ha="center", va="bottom", fontsize=7, color="#2471a3"); ax.text(T + 0.375, ax.get_ylim()[0], "30 分", ha="center", va="bottom", fontsize=7, color="#2471a3")
ev = {round(tod(t), 4): (t, kd) for t, kd, o in lamps(key, "p09")}
tA = [t for t, kd, o in lamps(key, "p09") if kd == "exh" and o["rid"] >= 0][-1]
tB = [t for t, kd, o in lamps(key, "p09") if kd == "exh" and o["rid"] < 0][0]
outcome_panel(axs[0], key, tB, f"例 A：穩懋 {S.base.hm(tB)[:5]} 竭盡（太早）"); outcome_panel(axs[1], key, tA, f"例 B：穩懋 {S.base.hm(tA)[:5]} 竭盡（真頂）")
fig.tight_layout(); fig.savefig("fig/f2_outcome.png", dpi=170); plt.close(fig)

# 圖3：例子日，多個模式並排
MODES = ["bals", "balpw", "p03", "p09", "p10", "p12", "p13", "p14"]
def day_fig(key, fn, t0=9, t1=13.5, title=""):
    ts, px = price(key); ref = L[key]["ref"]
    fig = plt.figure(figsize=(10.5, 5.6)); gs = fig.add_gridspec(2, 1, height_ratios=[2.2, 1.6], hspace=0.05)
    ax = fig.add_subplot(gs[0]); bx = fig.add_subplot(gs[1], sharex=ax)
    m = (tod(ts) >= t0) & (tod(ts) <= t1); ax.plot(tod(ts)[m], px[m], color="#333", lw=0.9); draw_rallies(ax, key, t0=t0, t1=t1)
    ax.axhline(ref, color="#999", lw=0.6, ls="--"); ax.grid(alpha=0.25); ax.set_ylabel("股價"); plt.setp(ax.get_xticklabels(), visible=False)
    ax.set_title(title, loc="left", fontsize=10.5)
    R = S.RLr["o"]
    for _, r in R[R.key == key].iterrows():
        if t0 <= tod(r.t1) <= t1: bx.axvspan(tod(r.t1) - 5 / 60, tod(r.t1) + 5 / 60, color="#f1c40f", alpha=0.3, lw=0)
    for i, mo in enumerate(MODES):
        y = len(MODES) - 1 - i
        for t, kd, o in lamps(key, mo):
            if not t0 <= tod(t) <= t1: continue
            if kd == "weak": bx.scatter(tod(t), y, marker="|", s=60, color="#f39c12", lw=1.5)
            else: bx.scatter(tod(t), y, marker="v", s=48, color="#1e8449" if o["rid"] >= 0 else "#c0392b", ec="k", lw=0.4, zorder=4)
    bx.set_yticks(range(len(MODES))); bx.set_yticklabels([NAMES.get(m, m) for m in MODES[::-1]], fontsize=7.5); bx.set_ylim(-0.6, len(MODES) - 0.4); bx.grid(axis="x", alpha=0.25)
    fmt_ax(bx, t0, t1)
    bx.text(1.0, -0.2, "▼綠 = 竭盡在頂　▼紅 = 竭盡不在頂　｜橘 = 轉弱　黃直條 = 頂區", transform=bx.transAxes, ha="right", fontsize=7.5)
    fig.subplots_adjust(left=0.17, right=0.98, top=0.93, bottom=0.11); fig.savefig(f"fig/{fn}.png", dpi=170); plt.close(fig)
day_fig("20261214_3105", "d1_wms", 9, 11, "穩懋(3105) 12/14：開高拉兩段，09:30 535 是頂")
day_fig("20261214_2049", "d2_hiwin", 9, 11, "上銀(2049) 12/14：09:08 300 第一頂，09:29 299 不過高的第二頂")
day_fig("20261117_2408", "d3_nanya", 9, 13.5, "南亞科(2408) 11/17：一天多段拉升，燈大多落在頂")
day_fig("20261102_8996", "d4_gaoli", 9, 13.5, "高力(8996) 11/02：一路漲的強勢日，竭盡一直亮、頂一直被突破")

# 圖4：準 vs 抓到
T = pd.read_pickle("cache/score_all.pkl"); B = T[T.燈 == "買盤竭盡"].copy()
fig, ax = plt.subplots(figsize=(10.5, 5.6))
grp = lambda n: "#7f8c8d" if not (n.startswith("推") or "推比" in n or "分級" in n) else "#2980b9" if "分級" in n or "推比" in n else "#c0392b"
for _, r in B.iterrows():
    ax.scatter(r.全抓到 * 100, r.全準 * 100, s=40 + r.全每天 * 60, color=grp(r.模式), alpha=0.6, ec="k", lw=0.4)
    nm = r.模式.split(" ")[0] if r.模式.startswith("推") else r.模式
    ax.annotate(nm, (r.全抓到 * 100, r.全準 * 100), (4, 3), textcoords="offset points", fontsize=7.5)
bl = T[T.燈 == "買盤亂猜"].iloc[0]; ax.axhline(bl.全準 * 100, color="#999", ls="--", lw=0.8); ax.text(60, bl.全準 * 100 + 1, "亂猜 4%", fontsize=8, color="#777")
ax.set_xlabel("抓到的頂 %（242 段真拉升，有幾成的頂附近有亮竭盡）→ 越右邊越少漏掉"); ax.set_ylabel("在頂 %（亮的竭盡有幾成真的在頂）→ 越上面越準")
ax.set_title("買盤竭盡：準度 vs 抓到多少　（圓越大 = 每檔每天亮越多顆；紅 = 推01~20、藍 = 分級／推比、灰 = 舊模式）", loc="left", fontsize=10)
ax.grid(alpha=0.25); fig.tight_layout(); fig.savefig("fig/f4_scatter.png", dpi=170); plt.close(fig)

# 圖5：賣盤例子（平衡・強）
key = "20261104_1815"; ts, px = price(key); ref = L[key]["ref"]
fig, ax = plt.subplots(figsize=(10.5, 4.0)); ax.plot(tod(ts), px, color="#333", lw=0.9); draw_rallies(ax, key, side="i")
for t, kd, o in lamps(key, "bals", "i") + lamps(key, "balt", "i"):
    pr = 2 * ref - o["p"]; ok = o["rid"] >= 0
    ax.scatter(tod(t), pr, marker="^", s=55, color="#1e8449" if ok else "#c0392b", ec="k", lw=0.4, zorder=5)
fmt_ax(ax, 9, 13.5); ax.grid(alpha=0.25)
ax.set_title("富喬(1815) 11/04：平衡・強／平衡・分級 的賣盤燈（▲綠 = 在底、▲紅 = 不在底；淡綠底 = 真下殺，黃框 = 底區）", loc="left", fontsize=10)
fig.tight_layout(); fig.savefig("fig/f5_sell.png", dpi=170); plt.close(fig)
print("ok")
