"""第四輪：在「推幅 + 連次 + 連量占今日%」上加 連量對今日同向最大、反向格力道、波數、時段，找平衡版與嚴格版"""
import itertools, pickle, sys
import numpy as np, pandas as pd
from lab import score2, add_feats, HERE
E, T, I = pickle.load(open(HERE + "/cache/lab.pkl", "rb"))
E = add_feats(E, I)
side = sys.argv[1] if len(sys.argv) > 1 else "o"
rows = []
for vp, vx, mv, ps, w, tc, nn, ra in itertools.product([0.5, 1.0, 1.5, 2.0], [0, 0.2, 0.3, 0.5], [0.6, 0.8, 1.0, 1.2], [0, 0.2, 0.5], [1, 2],
                                                        [999, 180], [5, 10], [True, False]):
    m = (E.vpct_ex >= vp) & (E.vmaxs >= vx) & (E.move >= mv) & (E.from_ext <= 0.5) & (E.pstr >= ps) & (E.wave >= w) & (E.el <= tc) & (E.n >= nn)
    a = score2(E, T, m, side, True, ra); b = score2(E, T, m, side, False, ra)
    r = dict(vp=vp, vx=vx, mv=mv, ps=ps, w=w, tc=tc, n=nn, rearm=ra)
    r.update({"tr_" + k: v for k, v in a.items()}); r.update({"te_" + k: v for k, v in b.items()})
    rows.append(r)
R = pd.DataFrame(rows)
for p in ("tr", "te"):
    R[p + "_f1"] = 2 * R[p + "_prec"] * R[p + "_rec_major"] / (R[p + "_prec"] + R[p + "_rec_major"])
R.to_csv(f"{HERE}/out/grid4_{side}.csv", index=False, encoding="utf-8-sig")
