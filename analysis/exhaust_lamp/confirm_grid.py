import itertools, numpy as np, pandas as pd, pickle
from confirm import *
rows = []
for key, r in zip(I.key, I.itertuples()):
    if (r.day, r.code) not in data: continue
    g = bars(r.day, r.code); h, l, c, v, idx = g.h.values, g.l.values, g.c.values, g.v.values, g.index.values; ref = r.ref
    tt = T2[T2.key == key]
    for side in "oi":
        T = tt[tt.kind == ("L" if side == "i" else "H")]
        for m in range(15, len(g)):
            j0 = max(0, m - 45)
            if side == "i":
                a = j0 + int(np.argmax(h[j0:m + 1])); b = a + int(np.argmin(l[a:m + 1])); ext = l[b]; near = (c[m] - ext) / ref * 100; pp = pushes(-l[a:b + 1], ref * .005)
            else:
                a = j0 + int(np.argmin(l[j0:m + 1])); b = a + int(np.argmax(h[a:m + 1])); ext = h[b]; near = (ext - c[m]) / ref * 100; pp = pushes(h[a:b + 1], ref * .005)
            if m - b < 3 or b - a < 3: continue
            legv = v[a:b + 1].mean(); recv = v[b + 1:m + 1].mean()
            x = dict(key=key, train=r.day <= "20261113", side=side, m=m, b=b, t=int(idx[m] * 60 + 59), ext_t=int(idx[b] * 60), ext=ext, p=c[m],
                     leg=(h[a] - l[b] if side == "i" else h[b] - l[a]) / ref * 100, near=near, push=pp, vr=recv / legv if legv > 0 else 9, dm=m - b)
            x.update(outcome(g, ref, x))
            hit = T[(abs(T.t - x["ext_t"]) <= 120) & (abs(T.p - ext) <= max(ref * .003, .01))]
            x["hit2"] = int(hit.tid.iloc[0]) if len(hit) and hit.big.iloc[0] else -1
            rows.append(x)
C = pd.DataFrame(rows); C.to_pickle("cache/confirm_cand.pkl"); print(len(C))
nd = {tr: I[I.key.isin(C.key.unique())].assign(tr=lambda d: d.day <= "20261113").tr.eq(tr).sum() for tr in (True, False)}
out = []
for A, M, R, P, N in itertools.product([2, 2.5, 3, 4], [3, 5, 8, 12], [0.3, 0.4, 0.5, 0.7, 1.0], [1, 2, 3, 4], [0.8, 1.5]):
    D = C[(C.leg >= A) & (C.dm >= M) & (C.dm <= M + 15) & (C.vr <= R) & (C.push >= P) & (C.near <= N)]
    D = D.sort_values("t").drop_duplicates(["key", "side", "b"])
    for side in "oi":
        for tr in (True, False):
            d = D[(D.side == side) & (D.train == tr)]
            TT = T2[(T2.kind == ("L" if side == "i" else "H")) & T2.big & (T2.train == tr) & T2.key.isin(C.key.unique())]
            out.append(dict(A=A, M=M, R=R, P=P, N=N, side=side, train=tr, n=len(d), pd=len(d) / nd[tr], prec=(d.hit2 >= 0).mean(),
                            rec=TT.tid.isin(d.hit2).mean(), win=(d.win == 1).mean(), lose=(d.win == -1).mean(), r15=d.r15.mean(), r30=d.r30.mean()))
pd.DataFrame(out).to_csv("out/confirm_grid.csv", index=False, encoding="utf-8-sig")
