"""第二輪：各種「連量正規化」× 連次/持續時間 × 推幅 × 離高點 × 觸發方式"""
import itertools, pickle, sys
import numpy as np, pandas as pd
from lab import score, HERE
E, T, I = pickle.load(open(HERE + "/cache/lab.pkl", "rb"))
slots_el = np.clip(E.el * 12, 1, None)
E["vpct_ex"] = E.vol / E.cum_ex.clip(lower=1) * 100
E["u10"] = E.vol / (E.v10m / np.minimum(slots_el, 120))
E["u30"] = E.vol / (E.v30m / np.minimum(slots_el, 360))
E["r10"] = E.vol / E.v10m * 100
E = E.fillna({"units": 0})
side = sys.argv[1] if len(sys.argv) > 1 else "o"
VM = {"units": [8, 12, 16, 24], "vpct": [0.7, 1, 1.5, 2.5], "vpct_ex": [0.7, 1, 1.5, 2.5], "u10": [8, 12, 16, 24], "u30": [8, 12, 16, 24], "r10": [10, 15, 20, 30]}
VN = {"units": "量格數(全日均)", "vpct": "占今日累計%", "vpct_ex": "占今日累計%(扣開盤)", "u10": "量格數(近10分均)", "u30": "量格數(近30分均)", "r10": "占近10分鐘量%"}
LEN = [("n", 0), ("n", 5), ("n", 8), ("n", 12), ("dur", 0.5), ("dur", 1)]
TRIG = {"任一反向格": E.n >= 0, "反向量≥30%": E.pfrac >= 0.3}
rows = []
for vm, ths in VM.items():
    for th, (lk, lv), mv, fx, (tn, tm) in itertools.product(ths, LEN, [0, 0.5, 0.8, 1.0], [9, 0.3, 0.5], TRIG.items()):
        m = (E[vm] >= th) & (E[lk] >= lv) & (E.move >= mv) & (E.from_ext <= fx) & tm
        a = score(E, T, m, side, True); b = score(E, T, m, side, False)
        r = dict(vm=VN[vm], rule=f"{VN[vm]}≥{th} {'連次' if lk == 'n' else '持續分'}≥{lv} 推幅≥{mv}% 離極值≤{fx}%", trig=tn,
                 vcol=vm, vth=th, lk=lk, lv=lv, mv=mv, fx=fx)
        r.update({"tr_" + k: v for k, v in a.items()}); r.update({"te_" + k: v for k, v in b.items()})
        rows.append(r)
R = pd.DataFrame(rows)
for p in ("tr", "te"):
    R[p + "_f1"] = 2 * R[p + "_prec"] * R[p + "_rec_major"] / (R[p + "_prec"] + R[p + "_rec_major"])
R.to_csv(f"{HERE}/out/grid2_{side}.csv", index=False, encoding="utf-8-sig")
show = ["rule", "trig", "tr_per_day", "tr_prec", "tr_rec_major", "tr_f1", "te_per_day", "te_prec", "te_rec_major", "te_f1", "te_win", "te_r5", "te_lag"]
pd.set_option("display.width", 250)
for vm, g in R.groupby("vm"):
    print(g.sort_values("tr_f1", ascending=False)[show].head(3).round(3).to_string(index=False))
