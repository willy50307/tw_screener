"""五檔 1 秒格：每檔每天 09:01~13:24 每秒一列（那一秒最後的五檔快照、最後成交價、這秒外盤/內盤量）。
掛單量都除以「這檔今天每檔位掛單量中位數 med」→ 大小量股可以比。存 cache/g1s.pkl：{key: DataFrame}"""
import os, sys, pickle, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
EX = os.path.join(HERE, "..", "exhaust_lamp")
sys.path.insert(0, EX); sys.path.insert(0, os.path.join(HERE, "..", "daytrade_exhaust"))
from lab import tick
book = pickle.load(open(os.path.join(EX, "cache", "book.pkl"), "rb"))
data = pickle.load(open(os.path.join(HERE, "..", "daytrade_exhaust", "cache", "ticks.pkl"), "rb"))
out = {}
for (day, code), (bt, bp, bq, ap, aq) in book.items():
    if (day, code) not in data: continue
    d = data[(day, code)]; ref = d["ref"]
    tk = np.array([t[:5] for t in d["ticks"]], float)
    ref = float(ref) if ref else float(tk[0, 1])
    if len(tk) < 500: continue
    d0 = int(tk[0, 0]) - int(tk[0, 0]) % 86400
    grid = np.arange(d0 + 9 * 3600 + 60, d0 + 13 * 3600 + 24 * 60)
    # 成交：每秒外盤/內盤量、最後價
    sec = tk[:, 0].astype(np.int64); p, q, b, a = tk[:, 1], tk[:, 2], tk[:, 3], tk[:, 4]
    outv = np.where((a > 0) & (p >= a), q, 0); inv = np.where((b > 0) & (p <= b), q, 0)
    m = (sec >= grid[0]) & (sec <= grid[-1])
    ix = sec[m] - grid[0]
    OV = np.bincount(ix, outv[m], len(grid)); IV = np.bincount(ix, inv[m], len(grid)); V = np.bincount(ix, q[m], len(grid))
    j = np.searchsorted(sec, grid, side="right") - 1
    ok = j >= 0
    px = np.where(ok, p[np.clip(j, 0, None)], np.nan)
    hi = pd.Series(np.where(V > 0, 0, np.nan))  # 佔位
    # 五檔：那一秒最後一筆快照
    jb = np.searchsorted(bt, grid + 1, side="left") - 1
    okb = jb >= 0; jb = np.clip(jb, 0, None)
    BQ, AQ, BP, AP = bq[jb], aq[jb], bp[jb], ap[jb]
    valid = okb & (BP[:, 0] > 0) & (AP[:, 0] > 0) & (AP[:, 0] > BP[:, 0])
    med = max(np.median(np.concatenate([BQ[valid].ravel(), AQ[valid].ravel()])), 1)
    df = pd.DataFrame({"t": grid, "px": px, "ov": OV, "iv": IV, "v": V, "valid": valid,
                       "bp1": BP[:, 0], "ap1": AP[:, 0]})
    for k in range(5):
        df[f"b{k+1}"] = (BQ[:, k] / med).astype(np.float32); df[f"a{k+1}"] = (AQ[:, k] / med).astype(np.float32)
    for k in range(1, 5): df[f"bp{k+1}"] = BP[:, k]; df[f"ap{k+1}"] = AP[:, k]
    df["tk"] = [tick(x) for x in np.nan_to_num(px, nan=ref)]
    df.attrs = dict(med=med, ref=ref, day=day, code=code, name=d.get("name", ""))
    df = df[df.px.notna()].reset_index(drop=True)
    out[day + code] = df
    print(day, code, len(df), round(med), flush=True)
pickle.dump(out, open(os.path.join(HERE, "cache", "g1s.pkl"), "wb"))
print(len(out))
