"""新訊號燈 × 情境（離今日高、今日漲幅、時段、波段）→ 準度，看哪些過濾有用"""
import json, numpy as np, pandas as pd, sys
from score import oc, DAYS
R = {**json.load(open("cache/res_sig.json")), **json.load(open("cache/res_sig2.json"))}
pick = sys.argv[1:]
rows = []
for cid in pick:
    for k, kd, t, *_ in R[cid]:
        D = DAYS[k]; j = max(np.searchsorted(D.ts, t, side="right") - 1, 0); o = oc(k, t); rr = D.ref / 100
        dh = D.hw[:j + 1].max(); op = D.px[0]
        rows.append(dict(cid=cid, kd=kd, top=o["rid"] >= 0, dtop=o["dtop"], cont=o["cont"], gdh=(dh - o["p"]) / rr, chg=(o["p"] - D.ref) / rr, fo=(o["p"] - op) / rr,
                         mins=(t % 86400 - 9 * 3600) / 60))
X = pd.DataFrame(rows); X = X[X.kd == "exh"]
for f, bins in [("gdh", [-1, 0.2, 0.5, 1, 2, 99]), ("chg", [-20, 0, 2, 4, 6, 20]), ("fo", [-20, 0, 1, 2, 4, 20]), ("mins", [0, 15, 30, 60, 120, 300])]:
    t = X.groupby(["cid", pd.cut(X[f], bins)], observed=True).agg(n=("top", "size"), 頂=("top", "mean"), 日頂=("dtop", "mean"), 再高=("cont", "mean")).round(2)
    print("==", f); print(t.unstack(0).to_string())
