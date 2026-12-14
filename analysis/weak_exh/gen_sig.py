"""新訊號 15 種的網格 → cache/cfg_sig.json"""
import json, itertools
G = {
 "vdiv": dict(L=[2, 3], Rw=[0.8], Re=[0.3, 0.4, 0.5]),
 "climax": dict(L=[2, 3], X=[3, 5, 8], W=[0.4, 0.55]),
 "vwap": dict(L=[2], D1=[2, 3], D2=[2.5, 3.5, 5], G=[0.6, 1.0]),
 "rsi": dict(L=[2], N=[6, 9], Hi=[85, 92], Lo=[60, 70], K=[6]),
 "boll": dict(K=[2, 2.5], L=[1.5, 2.5]),
 "macd": dict(R=[0.5, 0.7, 0.85], L=[2, 3]),
 "ratio": dict(A=[0.7, 0.8], Bo=[0.25, 0.35], G=[0.4, 0.8], L=[2, 3]),
 "bigsell": dict(L=[2], Q=[10, 20, 40], M=[20, 50], G=[0.3, 0.6], F=[0.3, 0.5]),
 "speed": dict(X=[3, 5], R=[0.3, 0.5], L=[2, 3]),
 "fake": dict(PB=[0.5, 1.0], T=[120, 300], L=[2, 3]),
 "engulf": dict(L=[2, 3]),
 "box": dict(N=[3, 5], R=[0.4, 0.7], L=[2, 3]),
 "maxvol": dict(K=[2, 3, 5], L=[2, 3]),
 "wicks": dict(C=[3, 4], L=[2, 3]),
 "limit": dict(K=[2, 4], L=[0]),
}
out = {}
for fn, g in G.items():
    ks = list(g)
    for vals in itertools.product(*[g[k] for k in ks]):
        p = dict(zip(ks, vals)); cid = fn + "_" + "_".join(f"{k}{v}" for k, v in p.items())
        out[cid] = dict(base="bal", sig={"fn": fn, "reHi": 0.3, **p}, desc=f"{fn} " + " ".join(f"{k}={v}" for k, v in p.items()))
json.dump(out, open("cache/cfg_sig.json", "w", encoding="utf-8"), ensure_ascii=False); print(len(out))
