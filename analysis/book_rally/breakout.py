"""突破那一刻當訊號：委賣大單（牆）被吃過去 vs 一般創 5 分鐘新高（沒有牆）。
之後 10 分鐘（中價）先 +1% 還是先 -0.5%、3/5 分報酬。委買牆被殺破鏡像（往下）。"""
import os, pickle, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
G = pickle.load(open(os.path.join(HERE, "cache", "g1s.pkl"), "rb"))
W = pd.read_pickle(os.path.join(HERE, "cache", "walls.pkl"))
def fwd(mid, i, sg):
    n = len(mid); seg = mid[i + 1:min(n, i + 601)] * sg; m0 = mid[i] * sg
    up = seg >= m0 + abs(m0) * 0.01; dn = seg <= m0 - abs(m0) * 0.005
    iu = np.argmax(up) if up.any() else 9999; idn = np.argmax(dn) if dn.any() else 9999
    r = dict(fh=1 if iu < idn else -1 if idn < iu else 0)
    for w in (60, 180, 300): r[f"r{w}"] = (mid[min(n - 1, i + w)] / mid[i] - 1) * 100 * sg
    return r
rows = []
for key, g in G.items():
    a = g.attrs; v = g.valid.values; t = g.t.values
    mid = pd.Series(np.where(v, (g.bp1.values + g.ap1.values) / 2, np.nan)).ffill().bfill().values
    px = g.px.values.astype(float)
    tr = a["day"] <= "20261113"
    # 牆被突破那一刻
    w = W[(W.key == key) & (W.fate == "突破")]
    for r in w.itertuples():
        i = int(np.searchsorted(t, r.t)) + int(r.wait)
        sg = 1 if r.side == "ask" else -1
        d = dict(key=key, kind="牆突破" if r.side == "ask" else "委買牆殺破", dip=r.pre_dip, train=tr, t=t[i]); d.update(fwd(mid, i, sg)); rows.append(d)
    # 一般創 5 分鐘新高／新低（成交價）：每 2 分鐘最多一次
    hi5 = pd.Series(px).rolling(300, 300).max().shift(1).values; lo5 = pd.Series(px).rolling(300, 300).min().shift(1).values
    lastu = lastd = -999
    for i in range(300, len(px) - 1):
        if (t[i] % 86400) < 9 * 3600 + 300 or (t[i] % 86400) > 13 * 3600 + 10 * 60: continue
        if px[i] > hi5[i] and i - lastu >= 120:
            lastu = i; d = dict(key=key, kind="一般創5分新高", dip=np.nan, train=tr, t=t[i]); d.update(fwd(mid, i, 1)); rows.append(d)
        if px[i] < lo5[i] and i - lastd >= 120:
            lastd = i; d = dict(key=key, kind="一般破5分新低", dip=np.nan, train=tr, t=t[i]); d.update(fwd(mid, i, -1)); rows.append(d)
R = pd.DataFrame(rows); R.to_pickle(os.path.join(HERE, "cache", "breakout.pkl"))
R["dipc"] = pd.cut(R.dip, [-0.1, 0.6, 1.6, 99], labels=["沒先反向", "先反向1檔", "先反向≥2檔"])
f = lambda d: pd.Series(dict(n=len(d), 先1趴=(d.fh == 1).mean(), 先跌半趴=(d.fh == -1).mean(), r60=d.r60.mean(), r180=d.r180.mean(), r300=d.r300.mean()))
print(R.groupby(["kind", "train"]).apply(f).round(3).to_string())
print(R[R.kind.str.contains("牆")].groupby(["kind", "dipc", "train"], observed=True).apply(f).round(3).to_string())
