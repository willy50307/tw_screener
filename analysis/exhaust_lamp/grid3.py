"""第三輪：最有效的結構（連量正規化 + 連次 + 推幅 + 離極值）細調，加「同段再創新高可再亮」、波數、連量創今日最大"""
import itertools, pickle, sys
import numpy as np, pandas as pd
from lab import score2, add_feats, HERE
E, T, I = pickle.load(open(HERE + "/cache/lab.pkl", "rb"))
E = add_feats(E, I)
side = sys.argv[1] if len(sys.argv) > 1 else "o"
VM = {"vpct_ex": [0.3, 0.5, 0.7, 1.0], "u10": [4, 6, 8, 12], "units": [4, 6, 8, 12]}
VN = {"vpct_ex": "占今日%", "u10": "量格數10分", "units": "量格數全日"}
rows = []
for vm, ths in VM.items():
    for th, nn, mv, fx, extra, tr, ra in itertools.product(ths, [3, 5, 8], [0.6, 0.8, 1.0, 1.3], [0.3, 0.5, 9], ["", "波≥2", "連量創今日同向最大"],
                                                            ["任一", "30%"], [False, True]):
        m = (E[vm] >= th) & (E.n >= nn) & (E.move >= mv) & (E.from_ext <= fx)
        if extra == "波≥2": m &= E.wave >= 2
        if extra == "連量創今日同向最大": m &= E.vmaxs >= 1
        if tr == "30%": m &= E.pfrac >= 0.3
        a = score2(E, T, m, side, True, ra); b = score2(E, T, m, side, False, ra)
        r = dict(vm=VN[vm], vcol=vm, vth=th, n=nn, mv=mv, fx=fx, extra=extra, trig=tr, rearm=ra)
        r.update({"tr_" + k: v for k, v in a.items()}); r.update({"te_" + k: v for k, v in b.items()})
        rows.append(r)
R = pd.DataFrame(rows)
for p in ("tr", "te"):
    R[p + "_f1"] = 2 * R[p + "_prec"] * R[p + "_rec_major"] / (R[p + "_prec"] + R[p + "_rec_major"])
R.to_csv(f"{HERE}/out/grid3_{side}.csv", index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250)
show = ["vm", "vth", "n", "mv", "fx", "extra", "trig", "rearm", "tr_per_day", "tr_prec", "tr_rec_major", "tr_f1", "te_per_day", "te_prec", "te_rec_major", "te_f1", "te_win", "te_r5", "te_lag"]
print(R.sort_values("tr_f1", ascending=False)[show].head(25).round(3).to_string(index=False))
