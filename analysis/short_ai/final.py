"""PDF 用：AI 族群策略卡（研究期 9~12 月 + 樣本外 2~8 月）的統計與實例"""
import sqlite3, json, numpy as np, pandas as pd
from common import *
from report_lib import full_stats

con = sqlite3.connect(os.path.join(BASE, "..", "..", "data", "stocks.db"))
NAMES = dict(con.execute("select code,name from prices where date=(select max(date) from prices)").fetchall())

def trade_mdd(x, cost=COST):
    x = x.sort_values(["date_t", "et"]); eq = (x.r - cost).cumsum()
    return float((eq - eq.cummax().clip(lower=0)).min())

cost_ = COST
def card_stats(x):
    s = full_stats(x)
    if not s.get("n"): return {}
    s["tmdd"] = trade_mdd(x)
    s["worst"] = float((x.r - cost_).min()); s["best"] = float((x.r - cost_).max())
    s["wday"] = float((x.r - cost_).groupby(x.date_t).mean().min())
    return {k: (float(v) if isinstance(v, (np.floating, np.integer, float, int)) else v) for k, v in s.items()}

def by_period(x, per_col="per"):
    out = {"全部": card_stats(x)}
    for p, g in x.groupby(per_col): out[p] = card_stats(g)
    return out

def examples(x, n_win=2, n_lose=1, since="2026-11-01", seed=1):
    x = x[x.date_t >= since] if (x.date_t >= since).sum() >= 3 else x
    w = x[x.r > 0.25].sort_values("r", ascending=False); l = x[x.r <= 0.25].sort_values("r")
    pick = pd.concat([w.iloc[[0, len(w) // 3]] if len(w) >= 3 else w.head(n_win), l.iloc[[len(l) // 2]] if len(l) else l])
    pick = pick.copy(); pick["name"] = pick.code.map(NAMES)
    return pick

if __name__ == "__main__":
    t = pd.read_pickle(os.path.join(BASE, "cache", "trades_all.pkl"))
    t["gap_t"] = (t.open_n1 / t.close - 1) * 100
    t["per"] = t.per.map({"研究期9~12月": "研究期(9~12月空頭)", "樣本外2~8月": "樣本外(2~8月多頭)"})
    t["c_ret5"] = t.ret5 >= 20
    t["c_gapblk"] = (t.gap_s >= 3) & (t.close < t.open)
    t["c_shrink"] = (t.mh > 0) & (t.hshrink >= 0.4) & (t.bias20 >= 10)
    t["HOT2"] = t.c_ret5 | t.c_gapblk | t.c_shrink
    t["why_hot"] = np.select([t.c_ret5, t.c_gapblk, t.c_shrink], ["5日漲≥20%", "跳空≥3%收黑", "紅柱縮≥40%+乖離≥10%"], "")
    t["c_vol"] = t.vr5 >= 3
    t["why_hot"] = np.where(t.c_vol & (t.why_hot == ""), "量比≥3", np.where(t.c_vol, t.why_hot + "+量比≥3", t.why_hot))
    G04 = (t.gap_t > 0) & (t.gap_t <= 4)
    C = {
        "A": ("過熱或爆量股、今天開高 0~4% → 開盤空、收盤補", (t.c_ret5 | t.c_shrink | t.c_vol) & G04 & (t.rule == "O_close")),
        "A1": ("前日爆量紅K（量比≥3、收紅）→ 開盤空、收盤補", t.c_vol & (t.close > t.open) & (t.rule == "O_close")),
        "B": ("過熱股開高 0~4% 後跌破平盤 → 空，停損當日高", (t.c_ret5 | t.c_shrink) & G04 & (t.rule == "LosePC")),
        "S1": ("過熱股開高 → 開盤空、收盤補", t.HOT2 & (t.gap_t > 0) & (t.rule == "O_close")),
        "S1b": ("過熱股開高 → 開盤空、停損 5%", t.HOT2 & (t.gap_t > 0) & (t.rule == "O_sl5")),
        "S1s": ("精選：(5日漲≥20% 或 紅柱縮+乖離) 且開高 0~4% → 開盤空", (t.c_ret5 | t.c_shrink) & (t.gap_t > 0) & (t.gap_t <= 4) & (t.rule == "O_close")),
        "S2s": ("精選：(5日漲≥20% 或 紅柱縮+乖離) 開高後跌破平盤 → 空", (t.c_ret5 | t.c_shrink) & (t.rule == "LosePC")),
        "S2": ("過熱股開高後跌破平盤 → 空", t.HOT2 & (t.rule == "LosePC")),
        "S2v": ("過熱股開高後跌破 VWAP → 空", t.HOT2 & (t.gap_t > 0) & (t.rule == "VWAPlose")),
        "S2l": ("過熱股開高、二次不過高 → 空", t.HOT2 & (t.gap_t > 0) & (t.rule == "LowerHigh")),
        "S7": ("過熱股開低也空（空頭限定）", t.HOT2 & (t.gap_t < 0) & (t.rule == "O_close")),
        "AH": ("反指標：前日自營避險≥5% 開盤空", (t.dh_pct >= 5) & (t.rule == "O_close")),
        "AT": ("反指標：前日摸漲停沒鎖 開盤空", t.touch_lim & ~t.limup & (t.rule == "O_close")),
        "BASE": ("基準：AI 股全部開盤空", t.rule == "O_close"),
    }
    R = {}
    for k, (nm, m) in C.items():
        x = t[m]
        R[k] = dict(name=nm, stats=by_period(x))
        s = R[k]["stats"]
        print(k, nm, {p: (v.get("n"), round(v.get("win", 0), 1), round(v.get("avg", 0), 2), round(v.get("rr", 0), 2), round(v.get("pf", 0), 2),
                          round(v.get("tmdd", 0), 1), round(v.get("dmdd", 0), 1), v.get("maxlose")) for p, v in s.items()})
        if k in ("A", "A1", "B", "S7"):
            ex = examples(x)
            R[k]["examples"] = ex[["code", "name", "date_t", "date_s", "why_hot", "ret5", "gap_s", "bias20", "hshrink", "gap_t", "et", "epx", "stop", "xpx", "why", "r"]].to_dict("records")
            for e in R[k]["examples"]: print("   ", e)
        # 月度
        mm = x.assign(m=x.date_t.str[:7]).groupby("m").apply(lambda g: (g.r - COST).mean())
        R[k]["monthly"] = {a: float(b) for a, b in mm.items()}
        R[k]["daily_eq"] = {a: float(b) for a, b in x.assign(net=x.r - COST).groupby("date_t").net.mean().sort_index().items()}
    # 各觸發條件拆開
    for k, col in [("c_ret5", "5日漲≥20%"), ("c_gapblk", "跳空≥3%收黑"), ("c_shrink", "紅柱縮+乖離")]:
        x = t[t[k] & (t.gap_t > 0) & (t.rule == "O_close")]
        s = by_period(x); print("拆", col, {p: (v.get("n"), round(v.get("avg", 0), 2), round(v.get("win", 0), 1)) for p, v in s.items()})
        R["split_" + k] = dict(name=col, stats=s)
    # 開高幅度分段
    for lo, hi in [(0, 2), (2, 4), (4, 7), (7, 10)]:
        x = t[t.HOT2 & (t.gap_t > lo) & (t.gap_t <= hi) & (t.rule == "O_close")]
        s = by_period(x); print(f"開高{lo}~{hi}", {p: (v.get("n"), round(v.get("avg", 0), 2), round(v.get("win", 0), 1)) for p, v in s.items()})
        R[f"gap_{lo}_{hi}"] = dict(name=f"開高{lo}~{hi}%", stats=s)
    json.dump(R, open(os.path.join(BASE, "cache", "final_cards.json"), "w", encoding="utf-8"), ensure_ascii=False, default=str)
