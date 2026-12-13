"""波段量：只對三種模式的候選燈號算（快）。
leg_vpct = 從波段起點（過去 45 分鐘最低／最高那一格）到現在的總量 ÷ 今天到現在總量 %
leg_dir  = 這段波段裡主動方量占比（外盤 ÷ 外+內，連內用內盤）
waves    = 波段裡同方向、連次≥5 的段有幾段（照引擎切段，推了幾波）
lastw_rel = 這一波連量 ÷ 波段裡前面各波連量的最大值（最後一波是不是最大量 = 爆量竭盡／還是越推越沒量）
"""
import os, sys, pickle, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "daytrade_exhaust"))
from dt_engine import slots5, dt_calc
from strong_lab import res, MODES, base_mask
from lab import pick
data = pickle.load(open(os.path.join(HERE, "..", "daytrade_exhaust", "cache", "ticks.pkl"), "rb"))
I = pickle.load(open(os.path.join(HERE, "cache", "lab.pkl"), "rb"))[2]
out = {}
for mode, (suf, _) in MODES.items():
    E = res[suf]
    C = pd.concat([pick(E, base_mask(E, mode, s), True) for s in "oi"])
    rows = {}
    for key, g in C.groupby("key"):
        r = I[I.key == key].iloc[0]
        tk = [t for t in data[(r.day, r.code)]["ticks"] if t[0] % 86400 <= 13 * 3600 + 30 * 60 + 5]
        sl = slots5(tk)
        ts = np.array([s[0] for s in sl]); hi = np.array([s[7] for s in sl], float); lo = np.array([s[8] for s in sl], float)
        o = np.array([s[1] for s in sl], float); i_ = np.array([s[2] for s in sl], float); v = np.array([s[3] for s in sl], float)
        cv = np.concatenate([[0], np.cumsum(v)]); co = np.concatenate([[0], np.cumsum(o)]); ci = np.concatenate([[0], np.cumsum(i_)])
        runs = dt_calc(sl, dict(brk=50 if suf == "" else 0, win=30, m=3, n=10, bigQ=50, bigX=1, stall=6))
        rr = [(x.side, x.start, x.t, x.n, x.vol) for x in runs if x.n >= 5]
        for ix, t, side, vol in zip(g.index, g.t.values, g.side.values, g.vol.values):
            j = np.searchsorted(ts, t - 5, side="right")
            j0 = np.searchsorted(ts, t - 5 - 45 * 60, side="left")
            k0 = j0 + int(np.argmin(lo[j0:j]) if side == "o" else np.argmax(hi[j0:j]))
            lv = cv[j] - cv[k0]; tot = cv[j] - (v[0] if ts[0] % 86400 <= 9 * 3600 + 5 else 0)
            act = (co[j] - co[k0]) if side == "o" else (ci[j] - ci[k0])
            pas = (ci[j] - ci[k0]) if side == "o" else (co[j] - co[k0])
            ws = [x for x in rr if x[0] == side and x[1] >= ts[k0] - 5 and x[2] is not None and x[2] < t - 5]
            prevmax = max([x[4] for x in ws if x[2] < t - 5 - 5] or [0])
            rows[ix] = dict(leg_vpct=lv / max(tot, 1) * 100, leg_dir=act / max(act + pas, 1), waves=len(ws),
                            lastw_rel=vol / prevmax if prevmax else np.nan, leg_min=(t - ts[k0]) / 60)
    F = pd.DataFrame.from_dict(rows, orient="index")
    out[mode] = C.join(F)
    print(mode, len(F), flush=True)
pickle.dump(out, open(os.path.join(HERE, "cache", "legvol.pkl"), "wb"))
