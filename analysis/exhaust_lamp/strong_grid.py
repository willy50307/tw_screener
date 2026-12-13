import itertools, sys, pickle, numpy as np, pandas as pd
from strong_lab import *
mode, side = sys.argv[1], sys.argv[2]
suf = MODES[mode][0]; E = res[suf]; B = base_mask(E, mode, side)
rows = []
for w, lg, pu, tp, sh, cool in itertools.product([20, 30, 45], [0, 1.5, 2, 3, 4], [1, 2, 3, 4], [0, 1], [9, 1.2, 0.9, 0.7], [0, 300, 600]):
    m = B & (E[f"leg{w}"] >= lg) & (E[f"push{w}"] >= pu) & (E.shr <= sh)
    if tp: m &= E[f"top{w}"] == 1
    a = score(E, m, side, True, cool); b = score(E, m, side, False, cool)
    r = dict(mode=mode, side=side, w=w, leg=lg, push=pu, top=tp, shr=sh, cool=cool)
    r.update({"tr_" + k: v for k, v in a.items()}); r.update({"te_" + k: v for k, v in b.items()})
    rows.append(r)
R = pd.DataFrame(rows)
for p in ("tr", "te"): R[p + "_f1"] = 2 * R[p + "_prec"] * R[p + "_rec"] / (R[p + "_prec"] + R[p + "_rec"])
R.to_csv(f"{HERE}/out/strong_{mode}_{side}.csv", index=False, encoding="utf-8-sig")
