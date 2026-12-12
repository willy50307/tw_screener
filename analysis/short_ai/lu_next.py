"""8：前一天漲停，隔天的盤中放空（開低 / 開平 / 開高 分開看）"""
import pickle, numpy as np, pandas as pd
from common import *
from engine import *
D, IDX, TXI = pickle.load(open(os.path.join(BASE, "cache", "days.pkl"), "rb"))
d = load_daily()
s = d[(d.date >= "2026-08-31") & d.date_n1.notna() & d.limup].copy()
print("前日漲停樣本", len(s))
rows = []; desc = []
for r in s.itertuples():
    x = D.get((r.code, r.date_n1))
    if x is None: continue
    g = x["bars"]; pc = x["pc"]; gap = (x["open"] / pc - 1) * 100
    typ = "開低" if gap < -0.3 else ("開平" if gap <= 1.5 else ("開高1.5~5%" if gap <= 5 else "開高>5%"))
    # 開低時：先拉回昨收再跌？
    touched_pc = (g.high >= pc * 0.995).any() if gap < -0.3 else np.nan
    first30_hi = (g.high.iloc[:6].max() / x["open"] - 1) * 100
    desc.append(dict(code=r.code, date=r.date_n1, typ=typ, gap=gap, oc=(x["close"] / x["open"] - 1) * 100,
                     touched_pc=touched_pc, first30_hi=first30_hi, hod_min=mins(g.index[int(np.argmax(g.high.values))])))
    for en, ent in [("開盤空 無停損", e_open(x)), ("開盤空 停損昨收+1%", (0, x["open"], max(pc * 1.01, x["open"] * 1.01))),
                    ("首根收黑09:05空", e_bar1_black(x)), ("跌破首根低", e_break_bar1_low(x)),
                    ("ORB15跌破", e_orb(x, 3)), ("拉回昨收失敗再空", e_back_to_pc_fail(x)),
                    ("VWAP跌破", e_vwap_lose(x)), ("二次不過高", e_lower_high(x))]:
        o = sim(x, ent)
        if o: rows.append(dict(date_t=r.date_n1, code=r.code, typ=typ, entry=en, r=o[0], why=o[1]))
DS = pd.DataFrame(desc)
print(DS.groupby("typ").agg(n=("oc", "size"), oc中位=("oc", "median"), 收黑率=("oc", lambda v: (v < 0).mean() * 100),
                            開盤30分再漲中位=("first30_hi", "median"), 開低後碰昨收率=("touched_pc", "mean"), 高點分鐘中位=("hod_min", "median")).round(2))
R = pd.DataFrame(rows)
out = []
for (t, e), g in R.groupby(["typ", "entry"]):
    st = split_stats(g); st.update(typ=t, entry=e); out.append(st)
    print(f"{t:10s} {e:16s} {fmt(st)}")
for e, g in R.groupby("entry"):
    st = split_stats(g); print(f"{'全部':10s} {e:16s} {fmt(st)}")
pd.DataFrame(out).to_csv("out_lu.csv", index=False, encoding="utf-8-sig")
R.to_csv("out_lu_trades.csv", index=False, encoding="utf-8-sig")
