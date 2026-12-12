import numpy as np, pandas as pd
from common import *
d = load_daily()
dl = d.set_index(["code", "date"])

def day1(code, date):
    g = day_bars(code, date, tf=1)
    if g is None or len(g) < 200: return None
    r = dl.loc[(code, date)]
    g = g.copy()
    g.iloc[0, g.columns.get_loc("open")] = r.open
    g.iloc[0, g.columns.get_loc("high")] = max(min(g.high.iloc[0], r.high), r.open, g.close.iloc[0])
    g.iloc[0, g.columns.get_loc("low")] = min(max(g.low.iloc[0], r.low), r.open, g.close.iloc[0])
    tp = (g.high + g.low + g.close) / 3; v = g.volume.clip(lower=0); cv = v.cumsum()
    g["vwap"] = ((tp * v).cumsum() / cv.replace(0, np.nan)).fillna(tp)
    return dict(bars=g, pc=r.pc, open=r.open, high=r.high, low=r.low, close=r.close)

