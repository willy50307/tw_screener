"""每個檔日的 5 分K 加工：VWAP、累計高低、AI 族群等權指數 → cache/days.pkl"""
import pickle, numpy as np, pandas as pd
from common import *
from universe import CODES
d = load_daily()
d = d[d.date >= "2026-08-31"]
D = {}
for r in d.itertuples():
    g = day_bars(r.code, r.date)
    if g is None or len(g) < 40 or r.pc != r.pc: continue
    g = g.copy()
    g.iloc[0, g.columns.get_loc("open")] = r.open        # 開盤價用日K（群益第一根偶爾開盤價怪）
    g.iloc[0, g.columns.get_loc("high")] = max(min(g.high.iloc[0], r.high), r.open, g.close.iloc[0])
    g.iloc[0, g.columns.get_loc("low")] = min(max(g.low.iloc[0], r.low), r.open, g.close.iloc[0])
    tp = (g.high + g.low + g.close) / 3
    v = g.volume.where(g.volume > 0, 0)
    cv = v.cumsum()
    g["vwap"] = np.where(cv > 0, (tp * v).cumsum() / cv.replace(0, np.nan), tp.expanding().mean())
    g["vwap"] = g.vwap.fillna(tp.expanding().mean())
    g["hod"] = g.high.cummax(); g["lod"] = g.low.cummin()
    g["pct"] = (g.close / r.pc - 1) * 100
    D[(r.code, r.date)] = dict(bars=g, pc=r.pc, open=r.open, high=r.high, low=r.low, close=r.close, vol=r.vol_k)
# AI 族群等權指數（每天：各檔相對前收 % 的平均，用 5 分K 時點對齊）
idx = {}
for (c, dt_), x in D.items():
    idx.setdefault(dt_, []).append(x["bars"]["pct"].rename(c))
IDX = {k: pd.concat(v, axis=1).ffill().mean(axis=1) for k, v in idx.items()}
# 加權指數 5 分K（群益 TSEA）：相對前一天收盤 %
tx = pd.read_pickle(os.path.join(BASE, "cache", "c5_TSEA.pkl"))
TXI = {}
days_ = sorted(IDX)
prev = None
for day, gg in tx.groupby(tx.index.normalize()):
    k = day.strftime("%Y-%m-%d")
    if prev is not None: TXI[k] = (gg.close / prev - 1) * 100
    prev = gg.close.iloc[-1]
pickle.dump((D, IDX, TXI), open(os.path.join(BASE, "cache", "days.pkl"), "wb"))
print(len(D), len(IDX))
