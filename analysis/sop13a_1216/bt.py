"""推13a 燈放空：停損 1%、停利 2.5/3.0/3.5%，沒碰到就 13:25 平倉；成本 0.25%（證交稅 0.15%＋手續費）
進場＝燈後 5 秒那格價（同 exh_cmp/study3）。13:00 以後的燈不做。→ cache/trades.pkl"""
import os, sys, json, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
from tx_sop import load
HERE = os.path.dirname(os.path.abspath(__file__)); C = os.path.join(HERE, "cache")
SL = json.load(open(os.path.join(C, "slots.json"), encoding="utf-8")); LM = json.load(open(os.path.join(C, "lamps.json"), encoding="utf-8"))
D, TXB = load(); COST = 0.25; S = 1.0; TPS = [2.5, 3.0, 3.5]
TXB = TXB.set_index("ts")
def txpx(d, sec):   # 台指期在某時刻（台北秒）的價：那根 5 分 K 開盤＝前一根收
    b = TXB[TXB.d == d]; i = b.index.searchsorted(sec, side="right") - 1
    if i < 0: return b.open.iloc[0], b
    return b.close.iloc[i] if b.index[i] + 300 <= sec else b.open.iloc[i], b
rows = []
for k, ev in LM.items():
    d = k[:8]; s = np.array(SL[k]["slots"], float); ts, px, hw, lw = s[:, 0] + 5, s[:, 1], s[:, 2], s[:, 3]
    if d not in D.index: continue
    for t, p in ev:
        if t % 86400 > 13 * 3600: continue
        j = np.searchsorted(ts, t + 5, side="right") - 1; e = px[j]; end = t - t % 86400 + 13 * 3600 + 25 * 60
        r = dict(key=k, d=d, code=k[9:], name=SL[k]["name"], t=t, hm=pd.to_datetime(t, unit="s").strftime("%H:%M"), e=e,
                 chg=(e - SL[k]["ref"]) / SL[k]["ref"] * 100)
        for T in TPS:
            res = None
            for i in range(j + 1, len(ts)):
                if hw[i] >= e * (1 + S / 100): res = (-S, "停損", ts[i]); break
                if lw[i] <= e * (1 - T / 100): res = (T, "停利", ts[i]); break
                if ts[i] >= end: res = ((e - px[i]) / e * 100, "收盤", ts[i]); break
            if res is None: res = ((e - px[-1]) / e * 100, "收盤", ts[-1])
            r[f"net{T}"] = res[0] - COST; r[f"how{T}"] = res[1]; r[f"tx{T}"] = res[2]
        # 盤中可知的台指期狀態（燈亮當下）
        b = TXB[TXB.d == d]; bb = b[b.index + 300 <= t]
        now, _ = txpx(d, t); O = b.open.iloc[0]
        lo = bb.low.min() if len(bb) else O; hi = bb.high.max() if len(bb) else O
        r.update(tx_vs_open=(now - O) / O * 100, tx_from_lo=(now - lo) / lo * 100, tx_from_hi=(now - hi) / hi * 100,
                 tx_30=(now - txpx(d, t - 1800)[0]) / now * 100)
        x3 = txpx(d, r["tx3.0"])[0]; r["tx_hold"] = (x3 - now) / now * 100      # 持有期間台指期漲跌（事後）
        r["tx_rest"] = (D.loc[d, "C"] - now) / now * 100                      # 燈後到收盤台指期漲跌（事後）
        rows.append(r)
T = pd.DataFrame(rows).join(D[["sop", "sop2", "oc", "rng", "gap"]], on="d")
T.to_pickle(os.path.join(C, "trades.pkl")); print(len(T), T.groupby("d").size().to_dict())
