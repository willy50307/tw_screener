"""特徵＋標籤 → cache/feat.pkl（每 5 秒取一列）、cache/piv.pkl（2% 波段起點）"""
import os, pickle, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
G = pickle.load(open(os.path.join(HERE, "cache", "g1s.pkl"), "rb"))
TRAIN_END = "20261113"

def zigzag(px, th):
    piv = []; mode = 0; ext_i = 0; lo_i = hi_i = 0
    for i in range(1, len(px)):
        if px[i] > px[hi_i]: hi_i = i
        if px[i] < px[lo_i]: lo_i = i
        if mode >= 0 and px[hi_i] >= px[lo_i] * (1 + th / 100) and hi_i > lo_i and mode != 1:
            piv.append((lo_i, "L")); mode = 1; lo_i = i if px[i] < px[hi_i] else hi_i
        elif mode <= 0 and px[lo_i] <= px[hi_i] * (1 - th / 100) and lo_i > hi_i and mode != -1:
            piv.append((hi_i, "H")); mode = -1; hi_i = i if px[i] > px[lo_i] else lo_i
        elif mode == 1:
            if px[i] < px[hi_i] * (1 - th / 100):
                piv.append((hi_i, "H")); mode = -1; lo_i = i
            elif px[i] >= px[hi_i]: pass
        elif mode == -1:
            if px[i] > px[lo_i] * (1 + th / 100):
                piv.append((lo_i, "L")); mode = 1; hi_i = i
    return piv

def zz(px, th):
    """標準 zigzag：回傳 [(index, 'H'/'L')]"""
    piv = []; d = 0; ei = 0
    for i in range(1, len(px)):
        if d == 0:
            if px[i] >= px[0] * (1 + th / 100): d = 1; piv.append((int(np.argmin(px[:i + 1])), "L")); ei = i
            elif px[i] <= px[0] * (1 - th / 100): d = -1; piv.append((int(np.argmax(px[:i + 1])), "H")); ei = i
        elif d == 1:
            if px[i] > px[ei]: ei = i
            elif px[i] <= px[ei] * (1 - th / 100): piv.append((ei, "H")); d = -1; ei = i
        else:
            if px[i] < px[ei]: ei = i
            elif px[i] >= px[ei] * (1 + th / 100): piv.append((ei, "L")); d = 1; ei = i
    return piv

rows, pivs = [], []
for key, df in G.items():
    a = df.attrs; px = df.px.values.astype(float); t = df.t.values; n = len(df)
    A = df[[f"a{k}" for k in range(1, 6)]].values.astype(float); B = df[[f"b{k}" for k in range(1, 6)]].values.astype(float)
    asum, bsum = A.sum(1), B.sum(1)
    f = pd.DataFrame({"t": t, "px": px, "valid": df.valid.values})
    f["imb5"] = (bsum - asum) / np.maximum(bsum + asum, 1e-9)
    f["imb1"] = (B[:, 0] - A[:, 0]) / np.maximum(B[:, 0] + A[:, 0], 1e-9)
    f["asum"], f["bsum"] = asum, bsum
    f["amax"], f["bmax"] = A.max(1), B.max(1)
    f["alev"], f["blev"] = A.argmax(1), B.argmax(1)
    oth_a = np.sort(A, 1)[:, :4].mean(1); oth_b = np.sort(B, 1)[:, :4].mean(1)
    f["astand"] = A.max(1) / np.maximum(oth_a, 0.05); f["bstand"] = B.max(1) / np.maximum(oth_b, 0.05)
    f["a1"], f["b1"] = A[:, 0], B[:, 0]
    tk = df.tk.values; f["spread"] = (df.ap1.values - df.bp1.values) / tk
    med = a["med"]; ov = df.ov.values / med; iv = df.iv.values / med
    for w in (10, 30, 60):
        f[f"flow{w}"] = pd.Series(ov - iv).rolling(w, 1).sum().values
        f[f"vol{w}"] = pd.Series(ov + iv).rolling(w, 1).sum().values
    for w in (10, 30, 60):
        f[f"dA{w}"] = asum - pd.Series(asum).shift(w).values
        f[f"dB{w}"] = bsum - pd.Series(bsum).shift(w).values
        f[f"dimb{w}"] = f.imb5.values - f.imb5.shift(w).values
    # 掛單變化扣掉成交：委賣減少的量超過這段外盤成交 = 有人抽委賣（不是被吃掉）
    f["apull30"] = -(f.dA30) - pd.Series(ov).rolling(30, 1).sum().values
    f["bpull30"] = -(f.dB30) - pd.Series(iv).rolling(30, 1).sum().values
    for w in (30, 120, 300):
        f[f"ret{w}"] = (px / pd.Series(px).shift(w).values - 1) * 100
    for w in (30, 60, 180, 300):
        f[f"f{w}"] = (pd.Series(px).shift(-w).values / px - 1) * 100
    # 5 分內先 +0.5% 還是先 -0.5%
    up = np.full(n, 0)
    hiF = px.copy()
    for th, nm in ((0.5, "fx05"), (1.0, "fx10")):
        r = np.zeros(n, int)
        for i in range(0, n, 5):
            seg = px[i + 1:i + 301]
            if not len(seg): continue
            u = np.argmax(seg >= px[i] * (1 + th / 100)) if (seg >= px[i] * (1 + th / 100)).any() else 9999
            d = np.argmax(seg <= px[i] * (1 - th / 100)) if (seg <= px[i] * (1 - th / 100)).any() else 9999
            r[i] = 1 if u < d else -1 if d < u else 0
        f[nm] = r
    f["tick_pct"] = tk / px * 100
    f["key"], f["day"], f["code"], f["name"] = key, a["day"], a["code"], a["name"]
    f["train"] = a["day"] <= TRAIN_END
    f["tod"] = (t % 86400 - 9 * 3600) / 60
    rows.append(f.iloc[::5])
    # 波段：2% zigzag
    for i, (ix, kind) in enumerate(zz(px, 2.0)):
        nx = zz_next = None
        pivs.append(dict(key=key, day=a["day"], code=a["code"], name=a["name"], kind=kind, i=ix, t=t[ix], p=px[ix], train=a["day"] <= TRAIN_END))
    print(key, flush=True)
F = pd.concat(rows, ignore_index=True)
P = pd.DataFrame(pivs)
# 波段幅度：到下一個轉折
P["amp"] = np.nan
for key, g in P.groupby("key"):
    idx = g.index.values
    for a_, b_ in zip(idx[:-1], idx[1:]): P.loc[a_, "amp"] = abs(P.p[b_] / P.p[a_] - 1) * 100
    P.loc[idx[-1], "amp"] = np.nan
pickle.dump(F, open(os.path.join(HERE, "cache", "feat.pkl"), "wb"))
pickle.dump(P, open(os.path.join(HERE, "cache", "piv.pkl"), "wb"))
print(F.shape, P.groupby("kind").size().to_dict())
