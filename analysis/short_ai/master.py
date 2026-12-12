"""主交易表：每個檔日 × 每種進場法（含停損/出場變化）→ cache/trades.pkl
另外附上開盤時已知的特徵（跳空、首根K、族群指數）"""
import pickle, numpy as np, pandas as pd
from common import *
from engine import *
D, IDX, TXI = pickle.load(open(os.path.join(BASE, "cache", "days.pkl"), "rb"))
R = {
 "O_close":      lambda x: sim(x, e_open(x)),
 "O_sl2":        lambda x: sim(x, e_open(x, 2)),
 "O_sl3":        lambda x: sim(x, e_open(x, 3)),
 "O_sl5":        lambda x: sim(x, e_open(x, 5)),
 "O_sl3_be2":    lambda x: sim(x, e_open(x, 3), be=2),
 "O_sl3_tp4":    lambda x: sim(x, e_open(x, 3), tp=4),
 "O_sl3_tr15":   lambda x: sim(x, e_open(x, 3), trail=1.5),
 "B1black":      lambda x: sim(x, e_bar1_black(x)),
 "B1black_be2":  lambda x: sim(x, e_bar1_black(x), be=2),
 "B1shadow":     lambda x: sim(x, e_bar1_shadow(x)),
 "BrkB1":        lambda x: sim(x, e_break_bar1_low(x)),
 "BrkB1_be2":    lambda x: sim(x, e_break_bar1_low(x), be=2),
 "ORB15":        lambda x: sim(x, e_orb(x, 3)),
 "ORB30":        lambda x: sim(x, e_orb(x, 6)),
 "VWAPlose":     lambda x: sim(x, e_vwap_lose(x)),
 "VWAPlose_be2": lambda x: sim(x, e_vwap_lose(x), be=2),
 "VWAPrej":      lambda x: sim(x, e_vwap_reject(x)),
 "LowerHigh":    lambda x: sim(x, e_lower_high(x)),
 "PCfail":       lambda x: sim(x, e_back_to_pc_fail(x)),
 "GapFailOpen":  lambda x: sim(x, e_gap_fail_open(x)),
 "LosePC":       lambda x: sim(x, e_lose_pc(x)),
 "MACD5":        lambda x: sim(x, e_macd5(x)),
 "HodVolDiv":    lambda x: sim(x, e_hod_vol_div(x)),
}
rows = []
for (c, dt_), x in D.items():
    g = x["bars"]; ix = IDX[dt_]
    base = dict(code=c, date_t=dt_, gap=(x["open"] / x["pc"] - 1) * 100,
                b1=(g.close.iloc[0] / g.open.iloc[0] - 1) * 100, b1up=(g.high.iloc[0] - max(g.open.iloc[0], g.close.iloc[0])) / x["pc"] * 100,
                b1vol=g.volume.iloc[0] + g.volume.iloc[1], idx0=ix.iloc[0], idx15=ix.iloc[min(2, len(ix) - 1)])
    tx = TXI.get(dt_)
    if tx is not None and len(tx) > 3:
        base.update(tx0=tx.iloc[0], tx15=tx.iloc[2], tx30=tx.iloc[5])
    for k, f in R.items():
        o = f(x)
        if o is None: continue
        g_ = x["bars"]
        rows.append(dict(base, rule=k, r=o[0], why=o[1], xbar=o[2], et=g_.index[o[3]].strftime("%H:%M"),
                         epx=o[4], stop=o[5], xpx=o[6], xt=g_.index[o[2]].strftime("%H:%M") if o[2] < len(g_) else "13:30"))
T = pd.DataFrame(rows)
T["rday"] = T.groupby(["rule", "date_t"]).r.transform("mean")
T.to_pickle(os.path.join(BASE, "cache", "trades.pkl"))
print(len(T)); print(T.groupby("rule").r.agg(["size", "mean"]))
