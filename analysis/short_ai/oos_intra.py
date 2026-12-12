"""盤中策略樣本外：2026/2/2~8/28（群益 1 分K → 5 分K），跟研究期（8/31~12/11）同一套規則"""
import glob, pickle, numpy as np, pandas as pd
from common import *
from engine import *
from report_lib import full_stats, line
d = pd.read_pickle(os.path.join(BASE, "cache", "daily_old.pkl"))
dl = d.set_index(["code", "date"])
def load1(c, folder):
    f = os.path.join(BASE, "cache", folder, f"{c}.csv")
    if not os.path.exists(f) or os.path.getsize(f) < 100: return None
    df = pd.read_csv(f, header=None, names=["dt", "open", "high", "low", "close", "volume"], skipinitialspace=True)
    df.index = pd.to_datetime(df.dt, format="%Y/%m/%d %H:%M") - pd.Timedelta(minutes=1)
    return df.drop(columns="dt").astype(float)
def build(folder, codes, dmin, dmax):
    D = {}
    for c in codes:
        m1 = load1(c, folder)
        if m1 is None: continue
        m5 = m1.groupby(m1.index.floor("5min")).agg(open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last"), volume=("volume", "sum"))
        for day, g in m5.groupby(m5.index.normalize()):
            k = (c, day.strftime("%Y-%m-%d"))
            if k[1] < dmin or k[1] > dmax or k not in dl.index or len(g) < 40: continue
            r = dl.loc[k]
            if r.pc != r.pc: continue
            g = g.copy()
            g.iloc[0, 0] = r.open
            g.iloc[0, 1] = max(min(g.high.iloc[0], r.high), r.open, g.close.iloc[0]); g.iloc[0, 2] = min(max(g.low.iloc[0], r.low), r.open, g.close.iloc[0])
            tp = (g.high + g.low + g.close) / 3; v = g.volume.clip(lower=0); cv = v.cumsum()
            g["vwap"] = ((tp * v).cumsum() / cv.replace(0, np.nan)).fillna(tp)
            D[k] = dict(bars=g, pc=r.pc, open=r.open, high=r.high, low=r.low, close=r.close)
    return D
RULES = {"O_close": lambda x: sim(x, e_open(x)), "O_sl5": lambda x: sim(x, e_open(x, 5)), "B1black": lambda x: sim(x, e_bar1_black(x)),
         "BrkB1": lambda x: sim(x, e_break_bar1_low(x)), "ORB15": lambda x: sim(x, e_orb(x, 3)), "VWAPlose": lambda x: sim(x, e_vwap_lose(x)),
         "LowerHigh": lambda x: sim(x, e_lower_high(x)), "PCfail": lambda x: sim(x, e_back_to_pc_fail(x)), "GapFailOpen": lambda x: sim(x, e_gap_fail_open(x)),
         "LosePC": lambda x: sim(x, e_lose_pc(x))}
def trades(D):
    rows = []
    for (c, dt_), x in D.items():
        g = x["bars"]
        for k, f in RULES.items():
            o = f(x)
            if o is None: continue
            rows.append(dict(code=c, date_t=dt_, rule=k, r=o[0], why=o[1], et=g.index[o[3]].strftime("%H:%M"), epx=o[4], stop=o[5], xpx=o[6]))
    T = pd.DataFrame(rows); T["rday"] = T.groupby(["rule", "date_t"]).r.transform("mean")
    sig = d[d.date_n1.notna()].rename(columns={"date_n1": "date_t", "date": "date_s"}).set_index(["code", "date_t"])
    return T.join(sig, on=["code", "date_t"], how="inner", rsuffix="_s")
if __name__ == "__main__":
    from universe import CODES
    D = build("k1old", CODES, "2026-02-02", "2026-08-28")
    print("檔日", len(D))
    T = trades(D); T.to_pickle(os.path.join(BASE, "cache", "trades_oos.pkl"))
    print(len(T))
