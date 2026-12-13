"""第六輪「小哥式」：一格就翻號；連次夠長 + 反向那一格爆量（÷ 今天平均每格量），不一定要求推幅。用富喬 1815 12/10 09:07、華邦電 2344 12/11 09:08 校正"""
import itertools, pickle, sys
import numpy as np, pandas as pd
from lab import score2, add_feats, HERE
E, T, I = pickle.load(open(HERE + "/cache/lab_b0.pkl", "rb"))
E = add_feats(E, I); E["pu"] = E.pu.fillna(0)
rows = []
for side in "oi":
    for nn, pu, ps, vp, mv in itertools.product([5, 8, 10, 12, 15, 20], [0, 1, 1.5, 2, 3, 4], [0, 1, 2], [0, 1, 3], [0, 0.3, 0.6]):
        m = (E.n >= nn) & (E.pu >= pu) & (E.pstr >= ps) & (E.vpct_ex >= vp) & (E.move >= mv)
        a = score2(E, T, m, side, True, True); b = score2(E, T, m, side, False, True)
        ref = E[m & (((E.code == "1815") & (E.day == "20261210") & (E.side == "o")) | ((E.code == "2344") & (E.day == "20261211") & (E.side == "i")))]
        tod = ref.t % 86400
        ok = int(((tod >= 9 * 3600 + 6 * 60 + 50) & (tod <= 9 * 3600 + 7 * 60 + 30) & (ref.side == "o")).any()) + int(((tod >= 9 * 3600 + 8 * 60 + 20) & (tod <= 9 * 3600 + 9 * 60) & (ref.side == "i")).any())
        r = dict(side=side, n=nn, pu=pu, ps=ps, vp=vp, mv=mv, ref_ok=ok)
        r.update({"tr_" + k: v for k, v in a.items()}); r.update({"te_" + k: v for k, v in b.items()})
        rows.append(r)
R = pd.DataFrame(rows)
for p in ("tr", "te"):
    R[p + "_f1"] = 2 * R[p + "_prec"] * R[p + "_rec_major"] / (R[p + "_prec"] + R[p + "_rec_major"])
R.to_csv(f"{HERE}/out/grid6_xg.csv", index=False, encoding="utf-8-sig")
