"""12/16 非強漲多方時推13a 放空：在 sop13a_1216/cache/trades.pkl（每顆燈的停損1%/停利2.5~3.5%結果）上加個股特徵 → cache/feat.pkl"""
import os, sys, json, sqlite3, collections, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__)); BASE = os.path.join(HERE, "..", "..")
SC = os.path.join(HERE, "..", "sop13a_1216"); sys.path.insert(0, SC)
from tx_sop import load
T = pd.read_pickle(os.path.join(SC, "cache", "trades.pkl"))
TK = json.load(open(os.path.join(SC, "cache", "ticks.json"), encoding="utf-8"))
SL = json.load(open(os.path.join(SC, "cache", "slots.json"), encoding="utf-8"))
D, B = load(); B = B.set_index("ts")
# 族群：bf_groups 第一個 + 早期錄影手動族群
st = json.load(open(os.path.join(BASE, "data", "settings.json"), encoding="utf-8"))
GRP = {}
for line in st.get("bf_groups", "").splitlines():
    if "=" in line:
        g, cs = line.split("=", 1)
        for c in cs.split(","): GRP.setdefault(c.strip(), g.strip())
meta = json.load(open(os.path.join(BASE, "data", "meta.json"), encoding="utf-8"))["company"]
IND = {"24": "半導體", "28": "電子零組件", "27": "通信網路", "26": "光電", "25": "電腦週邊", "29": "電子通路", "30": "資訊服務", "31": "其他電子",
       "03": "塑膠", "05": "電機", "20": "其他", "21": "化工", "14": "建材", "15": "航運", "17": "金融", "22": "生技"}
con = sqlite3.connect(os.path.join(BASE, "data", "stocks.db"))
P = pd.read_sql("select code,date,open,high,low,close,volume from prices where date>='2026-08-01'", con)
P["d"] = P.date.str.replace("-", ""); P = P.sort_values(["code", "d"])
ATT = pd.read_sql("select code,date from attention where date>='2026-09-01'", con); ATT["d"] = ATT.date.str.replace("-", "")
INST = pd.read_sql("select date,code,fi,it,dh from inst where date>='2026-10-01'", con); INST["d"] = INST.date.str.replace("-", "")
INST = INST.sort_values(["code", "d"])
def hist(code, d):
    g = P[(P.code == code)]; prev = g[g.d < d]; today = g[g.d == d]
    if len(prev) < 21: return {}
    c = prev.close.values; v = prev.volume.values
    o = dict(r1=(c[-1] / c[-2] - 1) * 100, r5=(c[-1] / c[-6] - 1) * 100, r20=(c[-1] / c[-21] - 1) * 100,
             v5=v[-5:].mean(), hi20=(c[-1] / prev.high.values[-20:].max() - 1) * 100,
             ma20=(c[-1] / c[-20:].mean() - 1) * 100)
    if len(today): o.update(dayvol=today.volume.iloc[0], dayC=today.close.iloc[0], dayH=today.high.iloc[0])
    a = ATT[(ATT.code == code) & (ATT.d < d)].d
    o["att10"] = int(len(set(a) & set(prev.d.values[-10:])))
    ig = INST[(INST.code == code) & (INST.d < d)].tail(5)
    vol5 = v[-5:].sum() / 1000
    o["fi5"] = ig.fi.sum() / 1000 / max(vol5, 1) * 100 if len(ig) else np.nan   # 外資5日買賣超占5日量%
    o["it5"] = ig.it.sum() / 1000 / max(vol5, 1) * 100 if len(ig) else np.nan
    return o
HC = {}
def txnow(d, t):
    b = B[B.d == d]; i = b.index.searchsorted(t, side="right") - 1
    if i < 0: return b.open.iloc[0]
    return b.close.iloc[i] if b.index[i] + 300 <= t else b.open.iloc[i]
# 每檔每 60 秒的漲幅（算族群平均）
CHG = {}
for k, v in SL.items():
    s = np.array(v["slots"], float); CHG[k] = (s[:, 0], (s[:, 1] - v["ref"]) / v["ref"] * 100)
def chg_at(k, t):
    ts, c = CHG[k]; i = np.searchsorted(ts, t, side="right") - 1
    return c[max(i, 0)]
rows = []
for idx, r in T.iterrows():
    k, d, t = r.key, r.d, r.t
    tk = np.array(TK[k]["ticks"], float); ref = TK[k]["ref"]
    m = tk[:, 0] <= t + 5
    sub = tk[m]; px, q = sub[:, 1], sub[:, 2]
    O = tk[0, 1]; hi, lo = px.max(), px.min()
    vwap = (px * q).sum() / q.sum()
    # 內外盤：b=買價 a=賣價，價>=a 外盤
    ob = q[(sub[:, 4] > 0) & (px >= sub[:, 4])].sum(); ib = q[(sub[:, 3] > 0) & (px <= sub[:, 3])].sum()
    ago = tk[tk[:, 0] <= t - 1800]; p30 = ago[-1, 1] if len(ago) else O
    if (r.code, d) not in HC: HC[(r.code, d)] = hist(r.code, d)
    h = HC[(r.code, d)]
    txO = D.loc[d, "O"]; prevC = txO / (1 + D.loc[d, "gap"] / 100); now = txnow(d, t)
    tx_day = (now - prevC) / prevC * 100
    g = GRP.get(r.code, "其他"); peers = [kk for kk in SL if kk[:8] == d and kk != k and GRP.get(kk[9:]) == g]
    gchg = np.mean([chg_at(kk, t) for kk in peers]) if len(peers) >= 2 else np.nan
    allp = [kk for kk in SL if kk[:8] == d and kk != k]
    mchg = np.mean([chg_at(kk, t) for kk in allp]) if len(allp) >= 5 else np.nan
    o = dict(idx=idx, gapO=(O - ref) / ref * 100, pos_open=(r.e - O) / O * 100, from_hi=(r.e - hi) / hi * 100,
             from_lo=(r.e - lo) / lo * 100, vwap_dev=(r.e - vwap) / vwap * 100, amp=(hi - lo) / ref * 100,
             cumvol=q.sum(), volr=q.sum() * 1000 / h["v5"] * 100 if h.get("v5") else np.nan,  # 量:張 vs 股
             turnover=q.sum() * r.e / 1e5,  # 百萬元
             obr=ob / max(ob + ib, 1) * 100, mom30=(r.e - p30) / p30 * 100,
             tx_day=tx_day, rs=r.chg - tx_day, rs30=(r.e - p30) / p30 * 100 - r.tx_30,
             grp=g, ind=IND.get(meta.get(r.code, {}).get("ind", ""), meta.get(r.code, {}).get("ind", "?")),
             cap=meta.get(r.code, {}).get("cap", np.nan) / 1e8, gchg=gchg, rgrp=r.chg - gchg if gchg == gchg else np.nan,
             mchg=mchg, rmkt=r.chg - mchg if mchg == mchg else np.nan, npeer=len(peers), **h)
    rows.append(o)
F = pd.DataFrame(rows).set_index("idx")
X = T.join(F)
X["nth"] = X.sort_values("t").groupby("key").cumcount() + 1
X["dayvol_chk"] = X.cumvol  # 留著比對單位
X.to_pickle(os.path.join(HERE, "cache", "feat.pkl"))
print(len(X)); print(X[["chg", "tx_day", "rs", "volr", "gapO", "vwap_dev", "obr", "cap", "r5", "att10"]].describe().round(2).to_string())
print(X.grp.value_counts().head(25).to_dict())
