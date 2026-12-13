"""漲停研究用的 1 秒格（09:00:00~13:25:00）：跟 book_rally/grid1s.py 一樣，但掛單量用「張」原值，
而且保留漲停鎖住（委賣空掉）的秒數。另外存每天的基本資料：參考價、漲停價、有沒有碰到、第一次碰到時間。"""
import os, sys, math, pickle, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
EX = os.path.join(HERE, "..", "exhaust_lamp"); sys.path.insert(0, EX)
from lab import tick
book = pickle.load(open(os.path.join(EX, "cache", "book.pkl"), "rb"))
data = pickle.load(open(os.path.join(HERE, "..", "daytrade_exhaust", "cache", "ticks.pkl"), "rb"))
def limit_up(ref):
    x = ref * 1.1; t = tick(x); v = math.floor(round(x / t, 6)) * t
    if tick(v) != t: t = tick(v); v = math.floor(round(x / t, 6)) * t
    return round(v, 2)
G, D = {}, []
for (day, code), (bt, bp, bq, ap, aq) in book.items():
    if (day, code) not in data: continue
    d = data[(day, code)]
    tk = np.array([t[:5] for t in d["ticks"]], float)
    if len(tk) < 500 or not d["ref"]: continue
    ref = float(d["ref"]); lim = limit_up(ref)
    d0 = int(tk[0, 0]) - int(tk[0, 0]) % 86400
    grid = np.arange(d0 + 9 * 3600, d0 + 13 * 3600 + 25 * 60)
    sec = tk[:, 0].astype(np.int64); p, q, b, a = tk[:, 1], tk[:, 2], tk[:, 3], tk[:, 4]
    outv = np.where((a > 0) & (p >= a), q, 0); inv = np.where((b > 0) & (p <= b), q, 0)
    m = (sec >= grid[0]) & (sec <= grid[-1]); ix = sec[m] - grid[0]
    OV = np.bincount(ix, outv[m], len(grid)); IV = np.bincount(ix, inv[m], len(grid)); V = np.bincount(ix, q[m], len(grid))
    NT = np.bincount(ix, None, len(grid)); QM = np.zeros(len(grid)); np.maximum.at(QM, ix, q[m])
    LOWP = np.full(len(grid), np.inf); np.minimum.at(LOWP, ix, p[m])
    j = np.searchsorted(sec, grid, side="right") - 1
    px = np.where(j >= 0, p[np.clip(j, 0, None)], np.nan)
    jb = np.searchsorted(bt, grid + 1, side="left") - 1; okb = jb >= 0; jb = np.clip(jb, 0, None)
    df = pd.DataFrame({"t": grid, "px": px, "ov": OV, "iv": IV, "v": V, "nt": NT, "qmax": QM, "lowp": LOWP, "okb": okb})
    for k in range(5):
        df[f"bp{k+1}"] = np.where(okb, bp[jb, k], np.nan); df[f"ap{k+1}"] = np.where(okb, ap[jb, k], np.nan)
        df[f"b{k+1}"] = np.where(okb, bq[jb, k], np.nan); df[f"a{k+1}"] = np.where(okb, aq[jb, k], np.nan)
    df = df[df.px.notna()].reset_index(drop=True)
    vb = df[(df.bp1 > 0) & (df.ap1 > df.bp1)]
    med = max(float(np.median(np.concatenate([vb[[f"b{k}" for k in range(1, 6)]].values.ravel(), vb[[f"a{k}" for k in range(1, 6)]].values.ravel()]))), 1)
    df["locked"] = (df.bp1 >= lim - 1e-6) & ((df.ap1.fillna(0) <= 0) | (df.a1.fillna(0) <= 0))
    hit = p >= lim - 1e-6
    t_touch = int(sec[hit][0]) if hit.any() else None
    o = p[0]
    D.append(dict(key=day + code, day=day, code=code, name=d.get("name", ""), ref=ref, lim=lim, med=med, open=o, gap=(o / ref - 1) * 100,
                  hi=(p.max() / ref - 1) * 100, close=(p[sec <= grid[-1]][-1] / ref - 1) * 100, touch=t_touch is not None, t_touch=t_touch,
                  vol=float(q.sum()), d0=d0, book0=int(bt[0] - d0)))
    df.attrs = dict(ref=ref, lim=lim, med=med, day=day, code=code, name=d.get("name", ""), tick=tick(ref))
    G[day + code] = df
    print(day, code, d.get("name", ""), lim, t_touch is not None, flush=True)
pickle.dump(G, open(os.path.join(HERE, "cache", "g.pkl"), "wb"))
pd.DataFrame(D).to_pickle(os.path.join(HERE, "cache", "days.pkl"))
print(len(D), sum(x["touch"] for x in D))
