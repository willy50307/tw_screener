"""畫案例圖：價格（5 秒）＋ 轉折點 ＋ 燈號；下方外/內盤量"""
import os, sys, pickle
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "daytrade_exhaust"))
from dt_engine import slots5
for f in ["Microsoft JhengHei", "Microsoft YaHei", "SimHei"]:
    if any(f in x.name for x in font_manager.fontManager.ttflist):
        plt.rcParams["font.sans-serif"] = [f]; break
plt.rcParams["axes.unicode_minus"] = False
FIG = os.path.join(HERE, "fig"); os.makedirs(FIG, exist_ok=True)
_data = None


def ticks(day, code):
    global _data
    if _data is None:
        _data = pickle.load(open(os.path.join(HERE, "..", "daytrade_exhaust", "cache", "ticks.pkl"), "rb"))
    return _data[(day, code)]


def case(day, code, t0, t1, alerts, turns, fn, title, marks=()):
    """alerts: DataFrame(t, p, side)；turns: DataFrame(t, p, kind, major)；marks: [(秒, 文字)] 參考時間"""
    v = ticks(day, code)
    sl = slots5([t for t in v["ticks"]])
    d0 = sl[0][0] - sl[0][0] % 86400
    S = pd.DataFrame([s[:5] for s in sl], columns=["t", "o", "i", "v", "p"])
    S = S[(S.t >= d0 + t0) & (S.t <= d0 + t1)]
    x = (S.t - d0) / 3600
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 5.2), sharex=True, gridspec_kw=dict(height_ratios=[3, 1.2], hspace=0.05))
    a1.plot(x, S.p, color="#333", lw=1)
    tt = turns[(turns.t >= d0 + t0) & (turns.t <= d0 + t1)]
    for _, r in tt.iterrows():
        a1.scatter((r.t - d0) / 3600, r.p, s=90 if r.major else 40, facecolors="none", edgecolors="#c00" if r.kind == "H" else "#080", lw=1.5, zorder=4)
    aa = alerts[(alerts.t >= d0 + t0) & (alerts.t <= d0 + t1)]
    for _, r in aa.iterrows():
        if r.side == "o":
            a1.scatter((r.t - d0) / 3600, r.p, marker="v", s=70, color="#e03030", zorder=5)
        else:
            a1.scatter((r.t - d0) / 3600, r.p, marker="^", s=70, color="#109040", zorder=5)
    for s, txt in marks:
        a1.axvline(s / 3600, color="#7a4fd0", ls="--", lw=1); a1.text(s / 3600, a1.get_ylim()[1], txt, color="#7a4fd0", fontsize=8, va="top")
    a2.bar(x, S.o, width=4.5 / 3600, color="#e05050"); a2.bar(x, -S.i, width=4.5 / 3600, color="#30a050")
    a2.axhline(0, color="#999", lw=0.5)
    ticks_ = np.arange(np.ceil(t0 / 300) * 300, t1 + 1, 300 if t1 - t0 <= 3600 else 900) / 3600
    a2.set_xticks(ticks_); a2.set_xticklabels(["%d:%02d" % (int(h), round(h % 1 * 60)) for h in ticks_], fontsize=8)
    a1.set_title(title, fontsize=11); a1.grid(alpha=0.25); a2.grid(alpha=0.25)
    a2.set_ylabel("外盤↑ 內盤↓", fontsize=8)
    a1.text(0.01, 0.02, "▼紅=買盤竭盡燈  ▲綠=賣盤竭盡燈  空心紅圈=事後高點  空心綠圈=事後低點（大圈=大轉折）", transform=a1.transAxes, fontsize=8, color="#555")
    fig.savefig(os.path.join(FIG, fn), dpi=110, bbox_inches="tight"); plt.close(fig)
    return fn
