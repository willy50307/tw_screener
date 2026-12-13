"""第五輪（看了富喬 1815 12/10、華邦電 2344 12/11 小哥的竭盡之後）：
加「反向爆量格」（反向那一格量 ÷ 段平均每格量 = 竭盡強度；或 ÷ 今天平均每格量）、小哥原版一格就翻號 vs 量打斷 50%、離極值用跳動檔數"""
import itertools, pickle, sys
import numpy as np, pandas as pd
from lab import score2, add_feats, HERE
side = sys.argv[1]; mode = sys.argv[2]
E, T, I = pickle.load(open(HERE + f"/cache/lab{'' if mode == 'brk50' else '_b0'}.pkl", "rb"))
E = add_feats(E, I); E["pu"] = E.pu.fillna(0)
rows = []
for vp, nn, mv, fx, ps, pu in itertools.product([0, 0.5, 1.0, 2.0], [3, 5, 10], [0.4, 0.6, 0.8, 1.0], [1, 2, 99], [0, 0.5, 1, 1.5, 2.5], [0, 2, 4]):
    m = (E.vpct_ex >= vp) & (E.n >= nn) & (E.move >= mv) & (E.fx_t <= fx) & (E.pstr >= ps) & (E.pu >= pu)
    a = score2(E, T, m, side, True, True); b = score2(E, T, m, side, False, True)
    r = dict(mode=mode, vp=vp, n=nn, mv=mv, fx=fx, ps=ps, pu=pu)
    r.update({"tr_" + k: v for k, v in a.items()}); r.update({"te_" + k: v for k, v in b.items()})
    rows.append(r)
R = pd.DataFrame(rows)
for p in ("tr", "te"):
    R[p + "_f1"] = 2 * R[p + "_prec"] * R[p + "_rec_major"] / (R[p + "_prec"] + R[p + "_rec_major"])
R.to_csv(f"{HERE}/out/grid5_{side}_{mode}.csv", index=False, encoding="utf-8-sig")
