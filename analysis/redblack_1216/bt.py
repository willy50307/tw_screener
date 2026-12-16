"""每顆推13a 燈：停損1%、停利2.5/3/3.5%，13:25 平倉，成本0.25%，燈後5秒進場，13:00後不做 + 個股/台指盤中特徵 → cache/trades.pkl"""
import os, sys, json, glob, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
from mkt import daily, bars5
HERE = os.path.dirname(os.path.abspath(__file__)); C = os.path.join(HERE, "cache")
D = daily(); B = bars5(); COST = 0.25; S = 1.0; TPS = [2.5, 3.0, 3.5]; K = 0.1; G = 0.3
BB = {d: g.reset_index(drop=True) for d, g in B.groupby("d")}
def sop_state(O, gap, closes):
    if not np.isfinite(gap) or abs(gap) < G: return "無跳空"
    up = gap > 0; st = "SOPX"; crossed = False
    for c in closes:
        below, above = c <= O * (1 - K / 100), c >= O * (1 + K / 100)
        if up:
            if below: st = "SOP1"; crossed = True
            elif above and crossed: st = "SOP2"
        else:
            if above: st = "SOP1"; crossed = True
            elif below and crossed: st = "SOP2"
    return ("開高" if up else "開低") + st
def txfeat(d, t):
    b = BB.get(d)
    if b is None: return {}
    O = b.open.iloc[0]; done = b[b.ts + 300 <= t]; cur = b[(b.ts <= t) & (b.ts + 300 > t)]
    now = cur.open.iloc[0] if len(cur) else (done.close.iloc[-1] if len(done) else O)
    if len(done) == 0: return dict(tx_vs_open=(now - O) / O * 100)
    hi, lo = max(done.high.max(), now), min(done.low.min(), now); cl = done.close.values
    path = np.abs(np.diff(np.r_[O, cl])).sum()
    side = np.sign(np.where(np.abs(cl - O) / O * 100 >= K, cl - O, 0)); s = side[side != 0]
    crosses = int((np.diff(s) != 0).sum()) if len(s) > 1 else 0
    def at(sec):
        x = b[b.ts + 300 <= sec]; return x.close.iloc[-1] if len(x) else O
    prevC = D.loc[d, "prevC"]; gap = (O - prevC) / prevC * 100 if np.isfinite(prevC) else np.nan
    return dict(tx_vs_open=(now - O) / O * 100, tx_day=(now - prevC) / prevC * 100, tx_30=(now - at(t - 1800)) / now * 100,
                tx_from_lo=(now - lo) / lo * 100, tx_from_hi=(now - hi) / hi * 100, tx_rng=(hi - lo) / O * 100,
                tx_pos=(now - lo) / (hi - lo) if hi > lo else 0.5, tx_er=abs(cl[-1] - O) / path if path else 0, tx_cross=crosses,
                sop_now=sop_state(O, gap, cl), tx_gap=gap)
rows = []
for f in sorted(glob.glob(os.path.join(C, "lp", "*.json"))):
    day = os.path.basename(f)[:8]; L = json.load(open(f, encoding="utf-8"))
    if day not in D.index: print("no D", day); continue
    for k, v in L.items():
        if not v["lamps"]: continue
        s = np.array(v["slots"], float); ts, px, hw, lw, ov, iv, vol = s[:, 0] + 5, s[:, 1], s[:, 2], s[:, 3], s[:, 4], s[:, 5], s[:, 6]
        ref = v["ref"]; O = s[0, 1]; cumpv = np.cumsum(px * vol); cumv = np.cumsum(vol); cho = np.maximum.accumulate(hw); clo = np.minimum.accumulate(lw)
        co, ci = np.cumsum(ov), np.cumsum(iv)
        for n, (t, p) in enumerate(v["lamps"]):
            if t % 86400 > 13 * 3600: continue
            j = np.searchsorted(ts, t + 5, side="right") - 1; e = px[j]; end = t - t % 86400 + 13 * 3600 + 25 * 60
            r = dict(key=k, d=day, code=k[9:], name=v["name"], t=t, nth=n + 1, hm=pd.to_datetime(t, unit="s").strftime("%H:%M"), e=e,
                     chg=(e - ref) / ref * 100, gapO=(O - ref) / ref * 100, pos_open=(e - O) / O * 100, from_hi=(e - cho[j]) / cho[j] * 100,
                     from_lo=(e - clo[j]) / clo[j] * 100, vwap_dev=(e / (cumpv[j] / cumv[j]) - 1) * 100 if cumv[j] else np.nan,
                     obr=co[j] / max(co[j] + ci[j], 1) * 100)
            for T in TPS:
                res = None
                for i in range(j + 1, len(ts)):
                    if hw[i] >= e * (1 + S / 100): res = (-S, "停損"); break
                    if lw[i] <= e * (1 - T / 100): res = (T, "停利"); break
                    if ts[i] >= end: res = ((e - px[i]) / e * 100, "收盤"); break
                if res is None: res = ((e - px[-1]) / e * 100, "收盤")
                r[f"net{T}"] = res[0] - COST; r[f"how{T}"] = res[1]
            r.update(txfeat(day, t)); rows.append(r)
    print(day, len(rows), flush=True)
T = pd.DataFrame(rows).join(D[["oc", "cc", "gap", "rng", "up_o", "dn_o"]], on="d")
T["rs"] = T.chg - T.tx_day
T.to_pickle(os.path.join(C, "trades.pkl")); print(len(T))
