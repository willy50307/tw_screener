"""每個檔日的基本資料：參考價、漲停價、開盤、最高、收、第一次碰漲停時間、收盤是否鎖漲停、資料是否完整"""
import os, sys, math, pickle, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "exhaust_lamp"))
from lab import tick
T = pickle.load(open(os.path.join(HERE, "cache", "ticks.pkl"), "rb")); B = pickle.load(open(os.path.join(HERE, "cache", "book.pkl"), "rb"))
def limit_up(ref):
    x = ref * 1.1; t = tick(x); v = math.floor(round(x / t, 6)) * t
    if tick(v) != t: t = tick(v); v = math.floor(round(x / t, 6)) * t
    return round(v, 2)
R = []
for (day, code), d in T.items():
    tk = np.array([t[:5] for t in d["ticks"]], float); ref = d["ref"]
    if not ref: continue
    ref = float(ref); lim = limit_up(ref); sec = tk[:, 0].astype(np.int64); p = tk[:, 1]
    d0 = int(sec[0]) - int(sec[0]) % 86400 + 0  # 時間戳是台灣時間當 UTC 存
    m = (sec - d0 >= 9 * 3600) & (sec - d0 <= 13 * 3600 + 30 * 60)
    hit = m & (p >= lim - 1e-6)
    bk = B.get((day, code)); b0 = int(bk[0][0] - d0) if bk is not None else None
    lastp = p[m][-1] if m.any() else np.nan
    R.append(dict(day=day, code=code, name=d["name"], ref=ref, lim=lim, n=int(m.sum()), first=int(sec[m][0] - d0) if m.any() else None,
                  last=int(sec[m][-1] - d0) if m.any() else None, open=p[m][0] if m.any() else np.nan,
                  gap=(p[m][0] / ref - 1) * 100 if m.any() else np.nan, hi=(p[m].max() / ref - 1) * 100 if m.any() else np.nan,
                  close=(lastp / ref - 1) * 100, touch=bool(hit.any()), t_touch=int(sec[hit][0] - d0) if hit.any() else None,
                  close_lim=bool(lastp >= lim - 1e-6), book0=b0, nbook=0 if bk is None else len(bk[0]), d0=d0))
D = pd.DataFrame(R); D.to_pickle(os.path.join(HERE, "cache", "days.pkl"))
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300)
f = lambda s: None if s is None or s != s else "%02d:%02d:%02d" % (s // 3600, s % 3600 // 60, s % 60)
X = D[D.touch | (D.hi >= 7)].copy()
for c in ("first", "last", "t_touch", "book0"): X[c] = X[c].map(f)
print(X.drop(columns=["d0"]).round(2).sort_values(["day", "code"]).to_string())
print(len(D), D.touch.sum(), D.close_lim.sum())
print("book 最早時間分布", D.book0.map(f).value_counts().head(10))
