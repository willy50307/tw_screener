import pickle, numpy as np, pandas as pd
from lab import pick, HERE
(res, T2) = pickle.load(open(HERE + "/cache/strong.pkl", "rb"))
T2["big"] = (T2.amp_in >= 2) & (T2.amp_out >= 2)
MODES = {"bal": ("", {"o": dict(n=5, vp=0.5, mv=0.6, ps=0.5), "i": dict(n=3, vp=0, mv=1.0, ps=0)}),
         "strict": ("_b0", {"o": dict(n=5, vp=0.5, mv=0.8, ps=0.5), "i": dict(n=5, vp=1, mv=0.6, ps=0)}),
         "xg": ("_b0", {"o": dict(n=5, vp=1, mv=0, ps=0), "i": dict(n=5, vp=1, mv=0, ps=0)})}
for suf, E in res.items():
    E["shr"] = E.v5m / (E.v30m / np.minimum(np.clip(E.el, 5, None), 30) * 5)   # 近 5 分量 ÷ 近 30 分每 5 分平均量
def base_mask(E, mode, side):
    c = MODES[mode][1][side]
    return (E.side == side) & (E.n >= c["n"]) & (E.vpct_ex >= c["vp"]) & (E.move >= c["mv"]) & (E.pstr >= c["ps"])
def score(E, m, side, part=None, cool=0):
    A = pick(E, m, True)
    if part is not None: A = A[A.train == part]
    if cool:   # 同方向冷卻：亮過之後 cool 秒內同檔同方向不再亮
        keep, last = [], {}
        for ix, k, t in zip(A.index, A.key, A.t):
            if k in last and t - last[k] < cool: continue
            keep.append(ix); last[k] = t
        A = A.loc[keep]
    TT = T2[(T2.kind == ("H" if side == "o" else "L")) & T2.big]
    sd = E.key.nunique() if part is None else E[E.train == part].key.nunique()
    if part is not None: TT = TT[TT.train == part]
    h = A[A.hit2 >= 0]
    return dict(n=len(A), pd=len(A) / sd, prec=len(h) / max(len(A), 1), rec=TT.tid.isin(h.hit2).mean(), r5=A.r5.mean(), win=(A.win == 1).mean())
