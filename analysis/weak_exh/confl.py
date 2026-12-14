"""兩種新訊號共振：A（任何燈）出現後 W 秒內 B 亮竭盡 → 準度"""
import json, numpy as np, pandas as pd, itertools
from score import oc
R = {**json.load(open("cache/res_sig.json")), **json.load(open("cache/res_sig2.json"))}
P = {"vdiv": "vdiv_L2_Rw0.8_Re0.4", "climax": "climax_L2_X3_W0.4", "bigsell": "bigsell_L2_Q10_M50_G0.6_F0.3", "speed": "speed_X2_R0.45_L2",
     "fake": "fake_PB0.5_T300_L2", "engulf": "engulf_L2", "box": "box_N3_R0.7_L2", "maxvol": "maxvol_K2_L2", "wicks": "wicks_C3_L2", "macd": "macd_R0.85_L2",
     "ratio": "ratio_A0.7_Bo0.35_G0.4_L2", "rsi": "rsi_L2_N6_Hi85_Lo70_K6", "boll": "boll_K2_L1.5", "vwap": "vwap_L2_D1=2_D2=2.5_G=1.0", "limit": "limit_K2_L0"}
P["vwap"] = [k for k in R if k.startswith("vwap_L2_D12_D22.5_G1.0")][0]
E = {f: pd.DataFrame(R[c], columns=["key", "kd", "t", "c"]) for f, c in P.items()}
rows = []
for W in (180, 300):
    for a, b in itertools.permutations(P, 2):
        A = E[a]; Bx = E[b][E[b].kd == "exh"]
        if not len(Bx): continue
        hit = []
        for r in Bx.itertuples():
            x = A[(A.key == r.key) & (A.t <= r.t) & (A.t >= r.t - W)]
            if len(x): hit.append((r.key, r.t))
        hit = sorted(set(hit))
        if len(hit) < 15: continue
        o = [oc(k, t) for k, t in hit]
        rows.append(dict(A=a, B=b, W=W, n=len(hit), 頂=np.mean([x["rid"] >= 0 for x in o]), 日頂=np.mean([x["dtop"] for x in o]), 再高=np.mean([x["cont"] for x in o]), 勝=np.mean([x["win"] == 1 for x in o])))
T = pd.DataFrame(rows).sort_values("頂", ascending=False); T.to_csv("out/sig_confluence.csv", index=False, encoding="utf-8-sig")
pd.set_option("display.width", 200); print(T.head(30).round(2).to_string(index=False))
