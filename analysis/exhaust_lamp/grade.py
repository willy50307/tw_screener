"""強/弱分級：對模式已經亮的燈再分級（後置篩選，跟 JS 一樣）。
強 = 波段幅 legW ≥ a%、波段內推了 ≥ b 小段、推幅 ≥ c，
     且「連發抑制」：同檔同方向上一個強燈之後，價格要再往前推 ≥ e% 才能再亮強（中間若先反向走 ≥ 1% 就重置）"""
import pickle, itertools, sys, numpy as np, pandas as pd
from strong_lab import T2
L = pickle.load(open("cache/legvol.pkl", "rb"))
T2["big"] = (T2.amp_in >= 2) & (T2.amp_out >= 2)
def grade(A, w, a, b, c, e):
    A = A.sort_values("t"); m0 = (A[f"leg{w}"] >= a) & (A[f"push{w}"] >= b) & (A.move >= c)
    keep = np.zeros(len(A), bool); last = {}
    for j, (k, s, p, ok, ext) in enumerate(zip(A.key, A.side, A.p, m0, A[f"leg{w}"])):
        if not ok: continue
        q = last.get((k, s))
        if q is not None:
            fwd = (p - q) / q * 100 * (1 if s == "o" else -1)
            if fwd < e: continue
        keep[j] = True; last[(k, s)] = p
    return A[keep]
def ev(S, A, side, part):
    S = S[(S.side == side) & (S.train == part)]; X = A[(A.side == side) & (A.train == part)]
    TT = T2[(T2.kind == ("H" if side == "o" else "L")) & T2.big & (T2.train == part)]
    sd = A[A.train == part].key.nunique()
    h = S[S.hit2 >= 0]
    return dict(n=len(S), pd=len(S) / sd, prec=len(h) / max(len(S), 1), rec=TT.tid.isin(h.hit2).mean(),
                r5=S.r5.mean(), win=(S.win == 1).mean())
if __name__ == "__main__":
    rows = []
    for mode in ("bal", "strict", "xg"):
        A = L[mode]
        for w, a, b, c, e in itertools.product([30, 45], [0, 2, 2.5, 3, 4], [1, 2, 3], [0, 0.8, 1.2], [0, 1, 1.5, 2]):
            S = grade(A, w, a, b, c, e)
            for side in "oi":
                r = dict(mode=mode, side=side, w=w, a=a, b=b, c=c, e=e)
                for part, pre in ((True, "tr_"), (False, "te_")):
                    r.update({pre + k: v for k, v in ev(S, A, side, part).items()})
                rows.append(r)
        print(mode, flush=True)
    R = pd.DataFrame(rows)
    R.to_csv("out/grade_grid.csv", index=False, encoding="utf-8-sig")
