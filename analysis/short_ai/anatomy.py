"""一：大黑K / 長上影 當天的盤中解剖（大盤拖累 vs 個股自己弱）"""
import pickle, numpy as np, pandas as pd
from common import *
D, IDX, TXI = pickle.load(open(os.path.join(BASE, "cache", "days.pkl"), "rb"))
dl = load_daily().set_index(["code", "date"])
rows = []
for (c, dt_), x in D.items():
    g = x["bars"]; r = dl.loc[(c, dt_)]
    t = g.index.time
    ih = int(np.argmax(g.high.values)); il = int(np.argmin(g.low.values))
    hod_t = g.index[ih]; mins_h = (hod_t.hour * 60 + hod_t.minute) - 540
    # 第一次 5 分K 收在 VWAP 下且之後沒再收回 VWAP 上超過 2 根
    below = (g.close < g.vwap).values
    first_below = next((i for i in range(len(g)) if below[i:].mean() >= 0.8), None)
    ix = IDX[dt_]
    rows.append(dict(code=c, date=dt_, grp=r.grp, oc=r.oc, ret=r.ret, gap=r.gap, upsh=r.upsh, hi_ret=r.hi_ret,
                     tx_oc=r.tx_oc, tx_ret=r.tx_ret, idx_oc=ix.iloc[-1] - ix.iloc[0],
                     hod_min=mins_h, lod_min=(g.index[il].hour * 60 + g.index[il].minute) - 540,
                     open_to_hod=(g.high.max() / x["open"] - 1) * 100,
                     hod_to_close=(x["close"] / g.high.max() - 1) * 100,
                     below_frac=below.mean(), fb_min=None if first_below is None else first_below * 5,
                     first15_up=(g.close.iloc[2] / x["open"] - 1) * 100, val=r.val_e))
A = pd.DataFrame(rows)
A.to_pickle("cache/anatomy.pkl")
A["kind"] = np.select([(A.oc <= -3) & (A.tx_oc <= -1), (A.oc <= -3) & (A.tx_oc > -0.3), A.oc <= -3, (A.upsh >= 3) & (A.oc > -3)],
                      ["大黑K-大盤拖累", "大黑K-個股自弱", "大黑K-大盤小跌", "長上影(非大黑)"], "其他")
pd.set_option("display.width", 250)
print(A.kind.value_counts())
def q(s): return pd.Series({"n": len(s), "高點分鐘中位": s.hod_min.median(), "高點在9:30前%": (s.hod_min <= 30).mean() * 100,
                            "高點在10點前%": (s.hod_min <= 60).mean() * 100, "開到高中位%": s.open_to_hod.median(),
                            "高到收中位%": s.hod_to_close.median(), "跳空中位": s.gap.median(), "低點在13點後%": (s.lod_min >= 240).mean() * 100,
                            "VWAP下比例": s.below_frac.median() * 100, "定型跌破VWAP分鐘中位": s.fb_min.median(),
                            "開盤15分漲幅中位": s.first15_up.median()})
print(A.groupby("kind").apply(q).round(1).T.to_string())
# 大黑K當天前一天狀態
print(A[A.oc <= -3].groupby(pd.cut(A.hod_min, [-1, 5, 15, 30, 60, 120, 270])).size())
