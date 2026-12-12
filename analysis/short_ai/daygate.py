"""日開關：前一天 AI 族群（股票池）平均漲幅 / 費半 → 今天放空"""
import sqlite3, numpy as np, pandas as pd
from common import *
from report_lib import *
T = pd.read_pickle(os.path.join(BASE, "cache", "trades_f.pkl"))
d = load_daily()
u = d.groupby("date").ret.mean()
prev_u = u.shift(1)   # date_t 的前一天
mp = dict(zip(u.index[1:], u.values[:-1]))
T["gprev"] = T.date_t.map(mp)
con = sqlite3.connect(os.path.join(BASE, "..", "..", "data", "stocks.db"))
sox = pd.read_sql("select date, close from us_idx where sym='^SOX' order by date", con).set_index("date").close.pct_change() * 100
T["sox"] = T.date_t.map(lambda dd: sox[sox.index < dd].iloc[-1])
t = T
print("前一天族群漲幅分位：", t.groupby("date_t").gprev.first().quantile([.33, .5, .67, .8]).round(2).to_dict())
HOT = (t.ret5 >= 20) | ((t.gap_s >= 3) & (t.close < t.open)) | (t.touch_lim & ~t.limup) | ((t.mh > 0) & (t.hshrink >= 0.4) & (t.bias20 >= 10))
for thr in [0, 1, 2]:
    for rl in ["O_close", "O_sl5", "B1black", "BrkB1", "LosePC", "LowerHigh", "VWAPlose", "PCfail"]:
        r = t.rule == rl
        g = t.gprev >= thr
        print(line(f"族群昨漲≥{thr}% {rl} 全部", full_stats(t[r & g])))
        print(line(f"族群昨漲≥{thr}% {rl} HOT", full_stats(t[r & g & HOT])))
    print()
for rl in ["O_close"]:
    r = t.rule == rl
    print(line("族群昨漲<0 O_close HOT", full_stats(t[r & (t.gprev < 0) & HOT])))
    print(line("費半昨≥+1% O_close 全部", full_stats(t[r & (t.sox >= 1)])))
    print(line("費半昨≥+1% O_close HOT", full_stats(t[r & (t.sox >= 1) & HOT])))
    print(line("費半昨≤-1% O_close HOT", full_stats(t[r & (t.sox <= -1) & HOT])))
T.to_pickle(os.path.join(BASE, "cache", "trades_f.pkl"))
