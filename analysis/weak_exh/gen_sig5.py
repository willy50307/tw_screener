import json, itertools
B = {"vdiv": dict(L=2, Rw=0.8, Re=0.4), "speed": dict(L=2, X=2, R=0.45), "fake": dict(L=2, PB=0.5, T=300), "engulf": dict(L=2), "macd": dict(L=2, R=0.85),
     "boll": dict(L=1.5, K=2), "ratio": dict(L=2, A=0.7, Bo=0.35, G=0.4), "bigsell": dict(L=2, Q=10, M=50, G=0.6, F=0.3), "wicks": dict(L=2, C=3),
     "limit": dict(L=0, K=2), "climax": dict(L=2, X=3, W=0.4), "rsi": dict(L=2, N=6, Hi=85, Lo=70, K=6), "bigdry": dict(L=2, Q=10, M=10, N=2, G=0.8),
     "struct": dict(L=2, PB=0.4, K=1, G=1.0), "maxvol": dict(L=2, K=2), "box": dict(L=2, N=3, R=0.7), "vwap": dict(L=2, D1=1.5, D2=1.5, G=1.0)}
out = {}
def add(cid, sig, desc): out[cid] = dict(base="bal", sig={"reHi": 0.3, **sig}, desc=desc)
for fn, p in B.items():
    for DH in (0.3, 0.6):
        add(f"{fn}_DH{DH}", {"fn": fn, **p, "DH": DH}, f"{fn} 離今日高≤{DH}%")
for D2 in (1, 1.5, 2): add(f"vwap_D2{D2}", {"fn": "vwap", "L": 2, "D1": 1.5, "D2": D2, "G": 0.6}, f"vwap D2={D2}")
pairs = [("climax", "macd"), ("fake", "macd"), ("speed", "macd"), ("ratio", "boll"), ("engulf", "climax"), ("engulf", "bigsell"), ("maxvol", "vdiv"),
         ("bigsell", "vdiv"), ("vdiv", "engulf"), ("speed", "fake"), ("bigdry", "engulf"), ("speed", "engulf"), ("vdiv", "macd"), ("climax", "vdiv"),
         ("bigsell", "engulf"), ("ratio", "macd"), ("vdiv", "fake"), ("speed", "vdiv"), ("wicks", "engulf"), ("rsi", "engulf")]
for a, b in pairs:
    for W, DH in ((180, None), (300, None), (180, 0.5)):
        sig = {"parts": [{"fn": a, **B[a]}, {"fn": b, **B[b]}], "W": W, **({"DH": DH} if DH else {})}
        add(f"cmb_{a}_{b}_W{W}" + (f"_DH{DH}" if DH else ""), sig, f"{a}→{b} {W}秒" + (f" 離今日高≤{DH}%" if DH else ""))
json.dump(out, open("cache/cfg_sig5.json", "w", encoding="utf-8"), ensure_ascii=False); print(len(out))
