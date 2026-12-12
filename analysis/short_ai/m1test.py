"""1 分K：大黑K 高點出現的分鐘數；1 分K 進場 vs 5 分K 進場（強勢股 HOT 與全部）"""
import pickle, numpy as np, pandas as pd
from common import *
from engine import *
from report_lib import *
d = load_daily()
sig = d[d.date_n1.notna() & (d.date >= "2026-08-28")].copy()
sig["HOT"] = (sig.ret5 >= 20) | ((sig.gap >= 3) & (sig.close < sig.open)) | (sig.touch_lim & ~sig.limup) | ((sig.mh > 0) & (sig.hshrink >= 0.4) & (sig.bias20 >= 10))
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

def m_b1black(x):
    g = x["bars"]
    if g.close.iloc[0] < g.open.iloc[0]:
        h = g.high.iloc[0]; return (1, g.open.iloc[1], h + tick(h))
def m_b3low(x, until=60):
    g = x["bars"]; lo = g.low.iloc[:3].min(); h = g.high.iloc[:3].max()
    for j in range(3, len(g)):
        if mins(g.index[j]) > until: return None
        h = max(h, g.high.iloc[j]) if g.low.iloc[j] >= lo else h
        if g.low.iloc[j] < lo:
            return (j, min(g.open.iloc[j], lo - tick(lo)), h + tick(h))
def m_openfail(x, until=30):
    """開盤後 5 分鐘內先漲過開盤價，再跌破開盤價 → 觸價空，停損當時最高"""
    g = x["bars"]; o = x["open"]; h = g.high.iloc[0]
    for j in range(1, len(g)):
        if mins(g.index[j]) > until: return None
        if g.low.iloc[j] < o - tick(o) and h > o:
            return (j, min(g.open.iloc[j], o - tick(o)), max(h, g.high.iloc[j]) + tick(h))
        h = max(h, g.high.iloc[j])
def m_vwap(x, after=5, until=150, need=5):
    g = x["bars"]; C, V = g.close.values, g.vwap.values; a = 0
    for j in range(len(g) - 1):
        m = mins(g.index[j])
        if m > until: return None
        if C[j] > V[j]: a += 1
        elif a >= need and m >= after:
            h = g.high.iloc[:j + 1].max(); return (j + 1, g.open.iloc[j + 1], h + tick(h))
R1 = {"1m首根黑09:01空": m_b1black, "1m跌破前3分低": m_b3low, "1m先過開盤再破開盤": m_openfail, "1m跌破VWAP": m_vwap}
rows, hod = [], []
for r in sig.itertuples():
    x = day1(r.code, r.date_n1)
    if x is None: continue
    g = x["bars"]; ih = int(np.argmax(g.high.values))
    oc = (x["close"] / x["open"] - 1) * 100
    hod.append(dict(hot=r.HOT, oc=oc, hod_min=mins(g.index[ih]), hod_vs_open=(g.high.max() / x["open"] - 1) * 100))
    for k, f in R1.items():
        o = sim(x, f(x))
        if o: rows.append(dict(code=r.code, date_t=r.date_n1, hot=r.HOT, rule=k, r=o[0], why=o[1], et=g.index[o[3]].strftime("%H:%M"),
                               epx=o[4], stop=o[5], xpx=o[6]))
H = pd.DataFrame(hod)
big = H[H.oc <= -3]
print("大黑K（開→收 ≤-3%）n=", len(big))
print("高點出現在開盤第幾分鐘（1 分K）：", big.hod_min.describe(percentiles=[.25, .5, .75, .9]).round(1).to_dict())
print(pd.cut(big.hod_min, [-1, 0, 1, 2, 4, 9, 14, 29, 59, 270]).value_counts(sort=False, normalize=True).round(3) * 100)
print("大黑K 高點離開盤價中位", big.hod_vs_open.median())
T1 = pd.DataFrame(rows)
T1["rday"] = T1.groupby(["rule", "date_t"]).r.transform("mean")
T1.to_pickle("cache/trades_m1.pkl")
for k in R1:
    for hot in [False, True]:
        x = T1[(T1.rule == k) & ((T1.hot) if hot else (T1.hot | ~T1.hot))]
        x = x.assign(stoppct=(x.stop / x.epx - 1) * 100)
        print(line(("HOT " if hot else "全部 ") + k, full_stats(x)), f"停損距離中位{x.stoppct.median():.2f}%")
