"""五檔掛單研究：轉折點前後五檔長什麼樣；「委賣掛超大單」之後到底漲還是跌。
每檔每天做一條 5 秒格的時間線（09:00:30~13:25），價格 = 最後成交價（往前補），五檔 = 那 5 秒最後一筆快照。
掛單大小都除以「這檔今天每一檔位掛單量的中位數」→ 大量股小量股可以比。
"""
import os, sys, pickle
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "daytrade_exhaust"))
from dt_engine import slots5
from lab import tick
book = pickle.load(open(os.path.join(HERE, "cache", "book.pkl"), "rb"))
data = pickle.load(open(os.path.join(HERE, "..", "daytrade_exhaust", "cache", "ticks.pkl"), "rb"))
E, T, I = pickle.load(open(os.path.join(HERE, "cache", "lab.pkl"), "rb"))
rows = []
for _, inf in I.iterrows():
    k = (inf.day, inf.code)
    if k not in book: continue
    bt, bp, bq, ap, aq = book[k]
    tk = [t for t in data[k]["ticks"] if t[0] % 86400 <= 13 * 3600 + 30 * 60 + 5]
    sl = slots5(tk)
    d0 = sl[0][0] - sl[0][0] % 86400
    grid = np.arange(d0 + 9 * 3600 + 30, d0 + 13 * 3600 + 25 * 60, 5)
    sts = np.array([s[0] for s in sl]); spx = np.array([s[4] for s in sl], float)
    so = np.array([s[1] for s in sl], float); si = np.array([s[2] for s in sl], float)
    j = np.searchsorted(sts, grid, side="right") - 1
    ok = j >= 0
    grid, j = grid[ok], j[ok]
    px = spx[j]
    jb = np.searchsorted(bt, grid + 5, side="left") - 1   # 這 5 秒內最後一筆快照
    okb = jb >= 0
    grid, px, jb = grid[okb], px[okb], jb[okb]
    BQ, AQ, BP, AP = bq[jb], aq[jb], bp[jb], ap[jb]
    valid = (BP[:, 0] > 0) & (AP[:, 0] > 0) & (AP[:, 0] > BP[:, 0])
    med = np.median(np.concatenate([BQ[valid].ravel(), AQ[valid].ravel()]))
    med = max(med, 1)
    bs, as_ = BQ.sum(1), AQ.sum(1)
    df = pd.DataFrame(dict(t=grid, px=px, bsum=bs / med, asum=as_ / med, imb=(bs - as_) / np.maximum(bs + as_, 1),
                           amax=AQ.max(1) / med, bmax=BQ.max(1) / med, alev=AQ.argmax(1), blev=BQ.argmax(1),
                           a1=AQ[:, 0] / med, b1=BQ[:, 0] / med, valid=valid,
                           apx_wall=AP[np.arange(len(AP)), AQ.argmax(1)], bpx_wall=BP[np.arange(len(BP)), BQ.argmax(1)],
                           spread_t=(AP[:, 0] - BP[:, 0]) / np.array([tick(p) for p in px])))
    df["day"], df["code"], df["name"], df["key"] = inf.day, inf.code, inf.name, inf.key
    df["med"] = med
    # 事後：之後 h 分鐘報酬、先漲 1% 還是先跌 1%
    for h in (1, 3, 5, 10):
        kk = np.searchsorted(df.t.values, df.t.values + h * 60, side="right") - 1
        df[f"f{h}"] = (df.px.values[kk] - df.px.values) / df.px.values * 100
    P = df.px.values; first = np.zeros(len(P), int)
    up = P * 1.01; dn = P * 0.99
    for a in range(len(P)):
        seg = P[a + 1:a + 1 + 360]
        iu = np.argmax(seg >= up[a]) if (seg >= up[a]).any() else 99999
        idn = np.argmax(seg <= dn[a]) if (seg <= dn[a]).any() else 99999
        first[a] = 1 if iu < idn else -1 if idn < iu else 0
    df["first1"] = first
    # 牆是否被吃掉：那個價位之後 3 分鐘內有沒有成交到（價格 ≥ 委賣牆價 / ≤ 委買牆價）
    kk3 = np.searchsorted(df.t.values, df.t.values + 180, side="right") - 1
    mx = np.array([P[a:b + 1].max() for a, b in zip(range(len(P)), kk3)]); mn = np.array([P[a:b + 1].min() for a, b in zip(range(len(P)), kk3)])
    df["awall_hit3"] = (mx >= df.apx_wall.values).astype(int); df["bwall_hit3"] = (mn <= df.bpx_wall.values).astype(int)
    rows.append(df[df.valid])
    print(inf.day, inf.code, inf.name, len(df), round(med, 1), flush=True)
B = pd.concat(rows, ignore_index=True)
pickle.dump(B, open(os.path.join(HERE, "cache", "bookgrid.pkl"), "wb"))
print(len(B))
