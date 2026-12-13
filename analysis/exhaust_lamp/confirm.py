"""量縮確認型竭盡（使用者思路：拉了好幾段／跌了一大段之後，量縮、推不動／跌不動才亮）
每分鐘檢查：
  波段：過去 45 分鐘的高點 H（賣盤竭盡）→ 之後的最低 L，跌幅 leg = (H-L)/昨收 ≥ A%
  跌不動：L 之後已經 M 分鐘沒破低
  量縮：這 M 分鐘每分鐘量 ÷ 波段（H→L）每分鐘量 ≤ R
  還在低檔：現價離 L ≤ 1%（不是已經彈完才亮）
  推了幾波：H→L 之間 0.5% 一階的下推次數 ≥ P
每個波段低點只亮一次。買盤竭盡鏡像。"""
import os, sys, pickle, itertools, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "daytrade_exhaust"))
from dt_engine import slots5
from strong_lab import T2
T2["big"] = (T2.amp_in >= 2) & (T2.amp_out >= 2)
data = pickle.load(open(os.path.join(HERE, "..", "daytrade_exhaust", "cache", "ticks.pkl"), "rb"))
I = pickle.load(open(os.path.join(HERE, "cache", "lab.pkl"), "rb"))[2]

def bars(day, code):
    tk = [t for t in data[(day, code)]["ticks"] if 9 * 3600 + 5 <= t[0] % 86400 <= 13 * 3600 + 25 * 60]
    df = pd.DataFrame([(t[0], t[1], t[2]) for t in tk], columns=["t", "p", "v"])
    df["m"] = df.t // 60
    g = df.groupby("m").agg(h=("p", "max"), l=("p", "min"), c=("p", "last"), v=("v", "sum"))
    full = pd.RangeIndex(g.index.min(), g.index.max() + 1)
    g = g.reindex(full); g["c"] = g.c.ffill(); g["h"] = g.h.fillna(g.c); g["l"] = g.l.fillna(g.c); g["v"] = g.v.fillna(0)
    return g

def pushes(x, step):  # 單調推進的階數：每創新極值超過上一階 step 就 +1
    n, lv = 0, x[0]
    for v in x[1:]:
        if v >= lv + step: n += int((v - lv) // step); lv += (v - lv) // step * step
    return n

def detect(g, ref, side, A, M, R, P, W=45):
    h, l, c, v, idx = g.h.values, g.l.values, g.c.values, g.v.values, g.index.values
    out, used = [], set()
    for m in range(W // 3, len(g)):
        j0 = max(0, m - W)
        if side == "i":
            kH = j0 + int(np.argmax(h[j0:m + 1])); kL = kH + int(np.argmin(l[kH:m + 1]))
            leg = (h[kH] - l[kL]) / ref * 100; ext = l[kL]; near = (c[m] - ext) / ref * 100
            pp = pushes(-l[kH:kL + 1], ref * 0.005)
        else:
            kL = j0 + int(np.argmin(l[j0:m + 1])); kH = kL + int(np.argmax(h[kL:m + 1]))
            leg = (h[kH] - l[kL]) / ref * 100; ext = h[kH]; near = (ext - c[m]) / ref * 100
            pp = pushes(h[kL:kH + 1], ref * 0.005)
        a, b = (kH, kL) if side == "i" else (kL, kH)
        if leg < A or m - b < M or m - b > M + 15 or b - a < 3 or near > 1.5 or pp < P: continue
        legv = v[a:b + 1].mean(); recv = v[b + 1:m + 1].mean()
        if legv <= 0 or recv / legv > R: continue
        if (side, idx[b]) in used: continue
        used.add((side, idx[b]))
        out.append(dict(side=side, t=int(idx[m] * 60 + 59), ext_t=int(idx[b] * 60), ext=ext, p=c[m], leg=leg, push=pp, vr=recv / legv))
    return out

def outcome(g, ref, r):
    t0 = (r["t"] + 1) // 60; s = 1 if r["side"] == "i" else -1
    fut = g.loc[g.index > t0 - 1]
    win = 0
    for hh, ll in zip(fut.h.values, fut.l.values):
        up = (hh - r["p"]) / ref * 100 * s if s == 1 else (r["p"] - ll) / ref * 100
        dn = (r["p"] - ll) / ref * 100 if s == 1 else (hh - r["p"]) / ref * 100
        if dn >= 0.5: win = -1; break
        if up >= 1: win = 1; break
    def ret(k):
        x = g.c.get(t0 + k - 1, g.c.values[-1]); return (x - r["p"]) / ref * 100 * s
    return dict(win=win, r5=ret(5), r15=ret(15), r30=ret(30))

if __name__ == "__main__":
    B = {}
    for r in I.itertuples():
        if (r.day, r.code) in data: B[r.key] = (bars(r.day, r.code), r.ref, r.day <= "20261113")
    rows = []
    for A, M, R, P in itertools.product([2, 3, 4], [3, 5, 8, 12], [0.3, 0.5, 0.7, 1.0], [1, 2, 3]):
        al = []
        for key, (g, ref, tr) in B.items():
            for side in "oi":
                for x in detect(g, ref, side, A, M, R, P):
                    x.update(outcome(g, ref, x)); x.update(key=key, train=tr)
                    tt = T2[(T2.key == key) & (T2.kind == ("L" if side == "i" else "H"))]
                    hit = tt[(abs(tt.t - x["ext_t"]) <= 120) & (abs(tt.p - x["ext"]) <= max(ref * 0.003, 0.01))]
                    x["hit2"] = int(hit.tid.iloc[0]) if len(hit) and hit.big.iloc[0] else -1
                    al.append(x)
        D = pd.DataFrame(al)
        for side in "oi":
            for tr in (True, False):
                d = D[(D.side == side) & (D.train == tr)] if len(D) else D
                TT = T2[(T2.kind == ("L" if side == "i" else "H")) & T2.big & (T2.train == tr)]
                nd = sum(1 for k, v in B.items() if v[2] == tr)
                rows.append(dict(A=A, M=M, R=R, P=P, side=side, train=tr, n=len(d), pd=len(d) / nd,
                                 prec=(d.hit2 >= 0).mean() if len(d) else np.nan, rec=TT.tid.isin(d.hit2).mean() if len(d) else 0,
                                 win=(d.win == 1).mean() if len(d) else np.nan, lose=(d.win == -1).mean() if len(d) else np.nan,
                                 r15=d.r15.mean() if len(d) else np.nan, r30=d.r30.mean() if len(d) else np.nan))
        print(A, M, R, P, flush=True)
    pd.DataFrame(rows).to_csv(os.path.join(HERE, "out", "confirm_grid.csv"), index=False, encoding="utf-8-sig")
