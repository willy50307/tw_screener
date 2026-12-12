"""日K特徵表：股票池每檔每天，含技術面、法人、處置、隔天結果 → cache/daily.pkl"""
import os, sys, sqlite3
import numpy as np, pandas as pd
BASE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, BASE)
from universe import CODES, CODE2G
con = sqlite3.connect(os.path.join(BASE, "..", "..", "data", "stocks.db"))
START = os.environ.get("START", "2026-02-01"); OUT = os.environ.get("OUT", "daily.pkl")
q = ",".join("?" * len(CODES))
px = pd.read_sql(f"select code,date,name,open,high,low,close,volume from prices where code in ({q}) and date>=? order by code,date", con, params=CODES+[START])
inst = pd.read_sql(f"select * from inst where code in ({q}) and date>=?", con, params=CODES+[START])
tx = pd.read_sql("select date,open,high,low,close from taiex_k where date>=? order by date", con, params=[START])
tx["tx_ret"] = tx.close.pct_change() * 100
tx["tx_oc"] = (tx.close / tx.open - 1) * 100
tx["tx_gap"] = (tx.open / tx.close.shift() - 1) * 100
tx["tx_ret_n1"] = tx.tx_ret.shift(-1); tx["tx_oc_n1"] = tx.tx_oc.shift(-1); tx["tx_gap_n1"] = tx.tx_gap.shift(-1)
disp = pd.read_sql(f"select code,start,end,measure from disposal where code in ({q})", con, params=CODES)
days = list(tx.date)
didx = {d: i for i, d in enumerate(days)}

def ema(s, n): return s.ewm(span=n, adjust=False).mean()

out = []
for c, g in px.groupby("code"):
    g = g[g.volume > 0].copy().reset_index(drop=True)
    pc = g.close.shift()
    g["pc"] = pc
    g["ret"] = (g.close / pc - 1) * 100
    g["gap"] = (g.open / pc - 1) * 100
    g["oc"] = (g.close / g.open - 1) * 100
    g["upsh"] = (g.high - g[["open", "close"]].max(axis=1)) / pc * 100
    g["losh"] = (g[["open", "close"]].min(axis=1) - g.low) / pc * 100
    g["rng"] = (g.high - g.low) / pc * 100
    g["hi_ret"] = (g.high / pc - 1) * 100
    g["vol_k"] = g.volume / 1000
    g["val_e"] = g.volume * g.close / 1e8          # 成交值（億）
    g["v5"] = g.vol_k.rolling(5).mean().shift()
    g["vr5"] = g.vol_k / g.v5
    lim = (pc * 1.1)
    g["limup"] = (g.close >= lim * 0.995) & (g.close == g.high)
    g["limdn"] = (g.close <= pc * 0.9 * 1.005) & (g.close == g.low)
    g["touch_lim"] = g.high >= lim * 0.995
    for n in (5, 10, 20, 60):
        g[f"ma{n}"] = g.close.rolling(n).mean()
    sd = g.close.rolling(20).std()
    g["bbu"] = g.ma20 + 2 * sd; g["bbl"] = g.ma20 - 2 * sd
    g["hh20p"] = g.high.rolling(20).max().shift()   # 前 20 日最高（不含今天）
    g["hh60p"] = g.high.rolling(60).max().shift()
    g["ll20p"] = g.low.rolling(20).min().shift()
    g["ret5"] = (g.close / g.close.shift(5) - 1) * 100
    g["ret10"] = (g.close / g.close.shift(10) - 1) * 100
    g["bias20"] = (g.close / g.ma20 - 1) * 100
    dif = ema(g.close, 3) - ema(g.close, 7); dea = ema(dif, 3)
    g["mh"] = dif - dea
    # 紅柱從這波高點縮短的比例
    peak, pk = [], 0.0
    for h in g["mh"]:
        pk = max(pk, h) if h > 0 else 0.0
        peak.append(pk)
    g["hpeak"] = peak
    g["hshrink"] = np.where(g.hpeak > 0, 1 - g["mh"] / g.hpeak, np.nan)
    # 連續紅K、連續漲
    red = (g.close > g.open).astype(int); up = (g.ret > 0).astype(int)
    g["nred"] = red.groupby((red != red.shift()).cumsum()).cumsum() * red
    g["nup"] = up.groupby((up != up.shift()).cumsum()).cumsum() * up
    bigred = ((g.ret >= 5) & (g.close > g.open)).astype(int)
    g["nbigred"] = bigred.groupby((bigred != bigred.shift()).cumsum()).cumsum() * bigred
    g["nlimup"] = g.limup.astype(int).groupby((g.limup != g.limup.shift()).cumsum()).cumsum() * g.limup.astype(int)
    # 隔天
    for k in ["open", "high", "low", "close", "gap", "oc", "ret", "upsh", "hi_ret", "rng"]:
        g[f"{k}_n1"] = g[k].shift(-1)
    g["date_n1"] = g.date.shift(-1)
    g["code"] = c; g["grp"] = CODE2G[c]
    out.append(g)
d = pd.concat(out, ignore_index=True)
d = d.merge(inst, on=["code", "date"], how="left")
for k in ["fi", "it", "dp", "dh"]:
    d[k + "_pct"] = d[k] / d.vol_k * 100
d = d.merge(tx[["date", "tx_ret", "tx_oc", "tx_gap", "tx_ret_n1", "tx_oc_n1", "tx_gap_n1"]], on="date", how="left")
# 族群平均
d["grp_ret"] = d.groupby(["grp", "date"]).ret.transform("mean")
d["grp_ret_n1"] = d.groupby(["grp", "date"]).ret_n1.transform("mean")
d["univ_oc_n1"] = d.groupby("date").oc_n1.transform("mean")
# 處置：今天是 進處置前一天 / 處置中 / 處置最後一天 / 出關日
d["disp"] = ""
for r in disp.itertuples():
    if r.start not in didx: continue
    i0 = didx[r.start]; i1 = didx.get(r.end)
    if i1 is None:
        i1 = max([i for dd, i in didx.items() if dd <= r.end] or [i0])
    lab = {days[i0 - 1]: "pre", days[i1]: "last"}
    if i1 + 1 < len(days): lab[days[i1 + 1]] = "out"
    for i in range(i0, i1): lab.setdefault(days[i], "in")
    m = d.code == r.code
    for dd, l in lab.items():
        mm = m & (d.date == dd)
        d.loc[mm, "disp"] = np.where(d.loc[mm, "disp"] == "", l, d.loc[mm, "disp"] + "," + l)
d.to_pickle(os.path.join(BASE, "cache", OUT))
s = d[d.date_n1.notna()]
print(len(d), "rows; study rows", len(s), "days", s.date.nunique(), s.date.min(), s.date.max())
print(d.disp.value_counts())
