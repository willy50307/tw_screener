"""市場代理：熱門池（前日成交值 ≥1 億）每分鐘「離昨收漲跌%」的中位數 ＋ 加權日K"""
import numpy as np, pandas as pd, os
from multiprocessing import Pool
from lib import *
def one(f):
    dates, g, m = load(f); out = []
    for k in range(len(dates)):
        if m[k, MI["val_p"]] < 1: continue
        out.append((dates[k], (g[k, 3] / m[k, 0] - 1) * 100))
    return out
if __name__ == "__main__":
    acc = {}
    with Pool(4) as p:
        for res in p.imap_unordered(one, files("HOT"), chunksize=8):
            for d, a in res: acc.setdefault(d, []).append(a)
    M = {d: np.median(np.stack(v), 0) for d, v in acc.items() if len(v) >= 50}
    pd.to_pickle(M, os.path.join(HERE, "cache", "mkt.pkl"))
    print(len(M), min(M), max(M))
    s = pd.DataFrame({d: [v[0], v[59], v[149], v[239], v[269]] for d, v in M.items()}, index=["09:00", "10:00", "11:30", "13:00", "close"]).T
    print(s.describe().round(2))
