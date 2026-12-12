"""PDF 用圖表（PNG）：放 fig/"""
import sqlite3, json, numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from common import *
from oos_intra import load1

font_manager.fontManager.addfont("C:/Windows/Fonts/msjh.ttc")
plt.rcParams.update({"font.family": "Microsoft JhengHei", "axes.unicode_minus": False, "font.size": 10,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#999999",
                     "axes.grid": True, "grid.color": "#e6e6e6", "grid.linewidth": 0.6, "axes.axisbelow": True,
                     "xtick.color": "#666666", "ytick.color": "#666666", "axes.labelcolor": "#333333",
                     "axes.titlesize": 12, "axes.titleweight": "bold", "figure.dpi": 100})
FIG = os.path.join(BASE, "fig"); os.makedirs(FIG, exist_ok=True)
S1, S2, S3, S4, S5 = "#257de0", "#f47230", "#00b894", "#6a4ce2", "#999999"   # 類別色（固定順序）
UP, DN = "#e0393e", "#14995a"   # 台股慣例：紅漲綠跌
con = sqlite3.connect(os.path.join(BASE, "..", "..", "data", "stocks.db"))
NAMES = dict(con.execute("select code,name from prices where date=(select max(date) from prices)").fetchall())

def save(fig, name):
    fig.savefig(os.path.join(FIG, name), dpi=200, bbox_inches="tight", facecolor="white"); plt.close(fig)

def get_m1(code, date):
    """先找研究期 c1_、再找 k1old / k1lu"""
    f = os.path.join(BASE, "cache", f"c1_{code}.pkl")
    if os.path.exists(f):
        m = pd.read_pickle(f)
        g = m[m.index.normalize() == pd.Timestamp(date)]
        if len(g) > 100: return g
    for folder in ("k1old", "k1lu"):
        m = load1(code, folder)
        if m is None: continue
        m = m[~m.index.duplicated()]
        g = m[m.index.normalize() == pd.Timestamp(date)]
        if len(g) > 100: return g
    return None

def plot_day(code, date, marks=(), title=None, tf=1, fname=None, pc=None, lim=None, note=None):
    """marks：[(時間'HH:MM', 價格, 文字, 'short'|'cover'|'stop')]"""
    g = get_m1(code, date)
    if g is None: print("no data", code, date); return
    px = pd.read_sql("select date,open,high,low,close from prices where code=? and date<=? order by date desc limit 2", con, params=(code, date))
    d0 = px.iloc[0]; pc = pc or px.iloc[1].close
    g = g.copy(); g.iloc[0, 0] = d0.open
    g.iloc[0, 1] = max(min(g.high.iloc[0], d0.high), d0.open, g.close.iloc[0]); g.iloc[0, 2] = min(max(g.low.iloc[0], d0.low), d0.open, g.close.iloc[0])
    if tf > 1:
        g = g.groupby(g.index.floor(f"{tf}min")).agg(open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last"), volume=("volume", "sum"))
    tp = (g.high + g.low + g.close) / 3; v = g.volume.clip(lower=0); vw = (tp * v).cumsum() / v.cumsum().replace(0, np.nan)
    x = np.arange(len(g))
    fig, (ax, axv) = plt.subplots(2, 1, figsize=(10, 5.6), gridspec_kw={"height_ratios": [3.2, 1]}, sharex=True)
    col = np.where(g.close >= g.open, UP, DN)
    ax.vlines(x, g.low, g.high, color=col, linewidth=0.8)
    ax.bar(x, (g.close - g.open).abs().clip(lower=(g.high.max() - g.low.min()) * 0.002), bottom=np.minimum(g.open, g.close), color=col, width=0.7, linewidth=0)
    ax.plot(x, vw.values, color=S4, linewidth=1.6, label="當日均價線 VWAP")
    ax.axhline(pc, color="#888888", linestyle="--", linewidth=1); ax.text(len(g) + 1, pc, f"昨收 {pc:g}", va="center", fontsize=8.5, color="#555555")
    if lim:
        ax.axhline(lim, color=UP, linestyle=":", linewidth=1); ax.text(len(g) + 1, lim, f"漲停 {lim:g}", va="center", fontsize=8.5, color=UP)
    idx = {t.strftime("%H:%M"): i for i, t in enumerate(g.index)}
    for t, p, txt, kind in marks:
        i = idx.get(t)
        if i is None:
            cand = [k for k in idx if k >= t]; i = idx[cand[0]] if cand else len(g) - 1
        if kind == "stop":
            ax.hlines(p, i, len(g) - 1, color="#d4a000", linestyle="--", linewidth=1.2); ax.text(len(g) - 1, p, f"{txt} ", fontsize=8.5, va="bottom", ha="right", color="#8a6a00")
            continue
        m = "v" if kind == "short" else "^"; c = "#1f1f1f" if kind == "short" else S1
        ax.scatter([i], [p], marker=m, s=90, color=c, zorder=5, edgecolor="white", linewidth=1.5)
        ax.annotate(txt, (i, p), xytext=(8, 14 if kind == "short" else -18), textcoords="offset points", fontsize=8.5,
                    bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#cccccc", lw=0.6))
    axv.bar(x, g.volume, color=col, width=0.7, linewidth=0)
    ticks = [i for i, t in enumerate(g.index) if t.minute % 30 == 0]
    axv.set_xticks(ticks); axv.set_xticklabels([g.index[i].strftime("%H:%M") for i in ticks])
    axv.set_ylabel("量(張)"); ax.set_ylabel("價格")
    ax.set_title(title or f"{NAMES.get(code, '')}（{code}）{date} {tf} 分K", loc="left", pad=22 if note else 6)
    ax.legend(loc="lower right", fontsize=8.5, frameon=True, framealpha=0.9, edgecolor="#dddddd")
    if note: ax.text(0, 1.015, note, transform=ax.transAxes, fontsize=8.8, color="#444444", va="bottom")
    lo_, hi_ = min(g.low.min(), pc), max(g.high.max(), pc, lim or 0); pad_ = (hi_ - lo_) * 0.06
    ax.set_ylim(lo_ - pad_ * 2.2, hi_ + pad_)
    ax.set_xlim(-2, len(g) + 12)
    save(fig, fname or f"day_{code}_{date}.png")

def taiex_chart():
    t = pd.read_sql("select date,close from taiex_k where date>='2026-01-20' order by date", con)
    t["d"] = pd.to_datetime(t.date)
    fig, ax = plt.subplots(figsize=(10, 3.2))
    ax.plot(t.d, t.close, color=S1, linewidth=1.8)
    ax.axvspan(pd.Timestamp("2026-02-02"), pd.Timestamp("2026-08-28"), color=S3, alpha=0.08)
    ax.axvspan(pd.Timestamp("2026-08-31"), pd.Timestamp("2026-12-11"), color=S2, alpha=0.10)
    ymax = t.close.max()
    ax.text(pd.Timestamp("2026-05-01"), ymax * 0.99, "樣本外 2/2~8/28（多頭）", ha="center", va="top", fontsize=9.5, color="#00775f")
    ax.text(pd.Timestamp("2026-10-20"), ymax * 0.99, "研究期 8/31~12/11（空頭）", ha="center", va="top", fontsize=9.5, color="#b44d12")
    last = t.iloc[-1]; ax.annotate(f"{last.close:,.0f}", (last.d, last.close), xytext=(4, 0), textcoords="offset points", fontsize=9, va="center")
    ax.set_title("加權指數：兩段回測期間的盤勢", loc="left"); ax.set_ylabel("加權指數")
    save(fig, "taiex.png")

def hod_chart():
    d = load_daily(); d = d[(d.date >= "2026-08-31") & (d.date <= "2026-12-11")]
    d["oc_"] = (d.close / d.open - 1) * 100
    big = d[d.oc_ <= -3]
    mins = []
    for r in big.itertuples():
        f = os.path.join(BASE, "cache", f"c1_{r.code}.pkl")
        if not os.path.exists(f): continue
        m = pd.read_pickle(f); g = m[m.index.normalize() == pd.Timestamp(r.date)]
        if len(g) < 200: continue
        hi = max(g.high.max(), r.high); hh = g.high.copy(); hh.iloc[0] = max(hh.iloc[0], r.open)
        j = int(np.argmax(hh.values >= hi * 0.999)); mins.append(j)
    mins = np.array(mins)
    bins = [0, 1, 2, 3, 5, 10, 15, 30, 60, 120, 271]
    lab = ["09:00", "09:01", "09:02", "09:03~04", "09:05~09", "09:10~14", "09:15~29", "09:30~59", "10:00~10:59", "11:00 後"]
    cnt = np.histogram(mins, bins=bins)[0] / len(mins) * 100
    fig, ax = plt.subplots(figsize=(10, 3.4))
    b = ax.bar(range(len(cnt)), cnt, color=S1, width=0.72)
    for i, v in enumerate(cnt): ax.text(i, v + 0.8, f"{v:.0f}%", ha="center", fontsize=9)
    ax.set_xticks(range(len(cnt))); ax.set_xticklabels(lab, fontsize=8.5)
    ax.set_ylabel("占比 %"); ax.set_title(f"大黑K（開→收跌 3% 以上）當天最高點出現在幾點？  樣本 {len(mins)} 根，AI 族群 8/31~12/11，1 分K", loc="left")
    save(fig, "hod.png")
    return len(mins), float((mins == 0).mean() * 100), float((mins <= 1).mean() * 100), float((mins < 5).mean() * 100)

def equity_chart(R, keys, labels, fname, title):
    fig, ax = plt.subplots(figsize=(10, 3.6))
    cols = [S1, S2, S3, S4, S5]
    for k, lb, c in zip(keys, labels, cols):
        e = pd.Series(R[k]["daily_eq"]); e.index = pd.to_datetime(e.index); e = e.sort_index().cumsum()
        ax.plot(e.index, e.values, color=c, linewidth=2 if c != S5 else 1.4, label=lb)
        ax.annotate(f"{e.iloc[-1]:+.0f}%", (e.index[-1], e.iloc[-1]), xytext=(4, 0), textcoords="offset points", fontsize=8.5, color="#333333", va="center")
    ax.axvline(pd.Timestamp("2026-08-30"), color="#999999", linestyle=":", linewidth=1)
    ax.text(pd.Timestamp("2026-08-30"), ax.get_ylim()[1], " 研究期→", fontsize=8.5, va="top", color="#666666")
    ax.text(pd.Timestamp("2026-08-30"), ax.get_ylim()[1], "←樣本外 ", fontsize=8.5, va="top", ha="right", color="#666666")
    ax.set_ylabel("累積 %（每天資金平均分給當天訊號、已扣成本）"); ax.legend(loc="upper left", fontsize=8.5, frameon=False)
    ax.set_title(title, loc="left"); save(fig, fname)

def gap_bucket_chart(R):
    keys = ["gap_0_2", "gap_2_4", "gap_4_7", "gap_7_10"]; lab = ["開高 0~2%", "2~4%", "4~7%", "7~10%"]
    pers = [("樣本外(2~8月多頭)", S3, "樣本外 2~8 月"), ("研究期(9~12月空頭)", S2, "研究期 9~12 月")]
    fig, ax = plt.subplots(figsize=(8, 3.2)); w = 0.36
    for j, (p, c, pl) in enumerate(pers):
        v = [R[k]["stats"].get(p, {}).get("avg", np.nan) for k in keys]
        n = [int(R[k]["stats"].get(p, {}).get("n", 0)) for k in keys]
        xs = np.arange(len(keys)) + (j - 0.5) * w
        ax.bar(xs, v, width=w - 0.04, color=c, label=pl)
        for xx, vv, nn in zip(xs, v, n): ax.text(xx, vv + (0.05 if vv >= 0 else -0.05), f"{vv:+.2f}\nn={nn}", ha="center", va="bottom" if vv >= 0 else "top", fontsize=8)
    ax.axhline(0, color="#666666", linewidth=0.8)
    ax.set_xticks(range(len(keys))); ax.set_xticklabels(lab); ax.set_ylabel("每筆平均淨報酬 %")
    ax.legend(frameon=False, fontsize=8.5); ax.set_title("過熱股開盤空：今天開高幅度 vs 報酬（扣成本後）", loc="left")
    ax.set_ylim(min(-0.6, ax.get_ylim()[0]), ax.get_ylim()[1] * 1.25)
    save(fig, "gap_bucket.png")

def limitup_black_chart():
    x = pd.read_csv(os.path.join(BASE, "out_limitup_run.csv"))
    x["nb"] = x.n_lu.clip(upper=6)
    gp = x.groupby("nb").agg(n=("k_to_black", "size"), k=("k_to_black", "mean"), first=("first_after_lu", "mean"), oc=("black_oc", "median"))
    fig, ax = plt.subplots(figsize=(8, 3.2))
    lab = [f"{int(i)} 板" if i < 6 else "6 板以上" for i in gp.index]
    ax.bar(range(len(gp)), gp["first"] * 100, color=S1, width=0.6)
    for i, (f, n, k) in enumerate(zip(gp["first"], gp.n, gp.k)): ax.text(i, f * 100 + 1.5, f"{f*100:.0f}%\n平均第{k:.1f}根\nn={n}", ha="center", fontsize=8)
    ax.set_xticks(range(len(gp))); ax.set_xticklabels(lab); ax.set_ylim(0, 110)
    ax.set_ylabel("斷板當天就收黑K 的比例 %"); ax.set_title("連續鎖漲停後，第一根黑K 出現在哪？（全市場 2023~2026/12）", loc="left")
    save(fig, "limitup_black.png")
    return gp

if __name__ == "__main__":
    R = json.load(open(os.path.join(BASE, "cache", "final_cards.json"), encoding="utf-8"))
    taiex_chart(); print("hod", hod_chart())
    equity_chart(R, ["A", "A1", "B", "BASE"], ["策略A：過熱/爆量股開高 0~4% 開盤空", "策略A1：前日爆量紅K 開盤空", "策略B：開高後跌破平盤空", "基準：AI 股全部開盤空"],
                 "eq_main.png", "AI 族群策略累積報酬（2026/2/2~12/11）")
    equity_chart(R, ["S7", "S1"], ["過熱股開低也空", "過熱股開高才空"], "eq_s7.png", "開低也空 vs 只空開高：空頭時漂亮、多頭時虧")
    gap_bucket_chart(R); print(limitup_black_chart())
