"""主動成交方向 vs 掛單厚薄 背離：賣壓很重（flow30 很負）但委買厚、委賣薄 → 吸收 → 之後漲？
特徵都先在每檔每天內標準化（z）。報酬用中價。"""
import os, pickle, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
F = pickle.load(open(os.path.join(HERE, "cache", "feat.pkl"), "rb"))
G = pickle.load(open(os.path.join(HERE, "cache", "g1s.pkl"), "rb"))
parts = []
for key, f in F.groupby("key"):
    g = G[key]; v = g.valid.values
    mid = pd.Series(np.where(v, (g.bp1.values + g.ap1.values) / 2, np.nan)).ffill().bfill().values
    ix = np.searchsorted(g.t.values, f.t.values)
    n = len(mid); f = f.copy()
    for w in (60, 180, 300):
        f[f"m{w}"] = (mid[np.minimum(ix + w, n - 1)] / mid[ix] - 1) * 100
        f.loc[ix + w >= n, f"m{w}"] = np.nan
    # 先 +0.5% 還是先 -0.5%（中價，5 分內）
    fx = np.zeros(len(f), int)
    for a, i in enumerate(ix):
        seg = mid[i + 1:i + 301]
        if not len(seg): continue
        u = seg >= mid[i] * 1.005; d = seg <= mid[i] * 0.995
        iu = np.argmax(u) if u.any() else 9999; idn = np.argmax(d) if d.any() else 9999
        fx[a] = 1 if iu < idn else -1 if idn < iu else 0
    f["mx05"] = fx
    for c in ["imb5", "flow30", "flow60", "bsum", "asum", "bmax", "amax", "apull30", "bpull30", "ret120"]:
        s = f[c][f.valid]; f["z_" + c] = (f[c] - s.mean()) / (s.std() or 1)
    parts.append(f)
F = pd.concat(parts)
F.to_pickle(os.path.join(HERE, "cache", "featm.pkl"))
F = F[F.valid & F.m180.notna() & (F.tod >= 2)]
print("基準 m180 %.3f 先漲0.5%% %.3f 先跌 %.3f" % (F.m180.mean(), (F.mx05 == 1).mean(), (F.mx05 == -1).mean()))
fq = pd.cut(F.z_flow30, [-99, -2, -1, -0.3, 0.3, 1, 2, 99])
iq = pd.cut(F.z_imb5, [-99, -1, -0.3, 0.3, 1, 99])
for part in (True, False):
    x = F[F.train == part]
    print("== 前段" if part else "== 後段", "m180 平均 %（列=主動成交 flow30 z，欄=委買委賣厚薄 imb5 z）")
    print(x.groupby([fq[x.index] if False else pd.cut(x.z_flow30, [-99, -2, -1, -0.3, 0.3, 1, 2, 99]), pd.cut(x.z_imb5, [-99, -1, -0.3, 0.3, 1, 99])], observed=True).m180.mean().unstack().round(3).to_string())
    print("先漲0.5% − 先跌0.5%")
    print(x.groupby([pd.cut(x.z_flow30, [-99, -2, -1, -0.3, 0.3, 1, 2, 99]), pd.cut(x.z_imb5, [-99, -1, -0.3, 0.3, 1, 99])], observed=True).mx05.mean().unstack().round(3).to_string())
    print("樣本數")
    print(x.groupby([pd.cut(x.z_flow30, [-99, -2, -1, -0.3, 0.3, 1, 2, 99]), pd.cut(x.z_imb5, [-99, -1, -0.3, 0.3, 1, 99])], observed=True).size().unstack().to_string())
