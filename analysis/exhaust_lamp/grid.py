"""各種連次連量設計的網格搜尋：前段（≤11/13）找參數、後段（11/16~12/11）驗證"""
import itertools, pickle, sys
import numpy as np, pandas as pd
from lab import score, HERE
E, T, I = pickle.load(open(HERE + "/cache/lab.pkl", "rb"))
E["nrel"] = E.n / E.n_p80; E["vrel"] = E.vol / E.v_p80; E["vmaxs"] = E.vol / E.v_max_same
E = E.fillna({"nrel": 0, "vrel": 0, "vmaxs": 9, "units": 0, "maxr": 0})
side = sys.argv[1] if len(sys.argv) > 1 else "o"
TRIG = {"任一反向格": E.n >= 0, "反向量≥30%": E.pfrac >= 0.3, "翻號(50%)": E.flip == 1}
fams = []
# A 現行：連次 + 均量比
for N, M in itertools.product([5, 8, 10, 12, 15, 20], [0, 1.2, 1.5, 2, 2.5, 3]):
    fams.append(("A 連次+均量比", f"n≥{N} 均量比≥{M}", (E.n >= N) & (E.maxr >= M)))
# B 原始數字：連次 + 連量張數
for N, V in itertools.product([5, 10, 15, 20, 30], [100, 300, 500, 1000, 2000, 5000]):
    fams.append(("B 連次+連量(張)", f"n≥{N} 連量≥{V}", (E.n >= N) & (E.vol >= V)))
# C 連量換算成「平均幾格的量」（量格數 = 連量 ÷ 今天平均每 5 秒量）
for N, U in itertools.product([0, 5, 8, 10, 15], [8, 12, 16, 20, 25, 30, 40, 60]):
    fams.append(("C 連次+量格數", f"n≥{N} 量格數≥{U}", (E.n >= N) & (E.units >= U)))
# D 跟今天已走完的段比（P80）
for a, b in itertools.product([0, 0.5, 0.8, 1, 1.5], [0.5, 0.8, 1, 1.5, 2, 3]):
    fams.append(("D 相對今天段(P80)", f"連次≥{a}×P80 連量≥{b}×P80", (E.nrel >= a) & (E.vrel >= b) & (E.nruns >= 10)))
# E 占今天累計量 %
for N, P in itertools.product([0, 5, 10], [1, 1.5, 2, 3, 4, 6]):
    fams.append(("E 連量占今日%", f"n≥{N} 占今日≥{P}%", (E.n >= N) & (E.vpct >= P)))
# F 量格數 + 推幅 + 離高點
for U, mv, fx, w in itertools.product([8, 12, 16, 20, 30], [0, 0.5, 0.8, 1.2], [9, 0.3, 0.6], [1, 2]):
    fams.append(("F 量格數+推幅+離高", f"量格數≥{U} 推幅≥{mv}% 離高≤{fx}% 波≥{w}", (E.units >= U) & (E.move >= mv) & (E.from_ext <= fx) & (E.wave >= w)))
rows = []
for fam, name, m in fams:
    for tn, tm in TRIG.items():
        mm = m & tm
        a = score(E, T, mm, side, True); b = score(E, T, mm, side, False)
        r = dict(fam=fam, rule=name, trig=tn)
        r.update({"tr_" + k: v for k, v in a.items()}); r.update({"te_" + k: v for k, v in b.items()})
        rows.append(r)
R = pd.DataFrame(rows)
for p in ("tr", "te"):
    R[p + "_f1"] = 2 * R[p + "_prec"] * R[p + "_rec_major"] / (R[p + "_prec"] + R[p + "_rec_major"])
R.to_csv(f"{HERE}/out/grid_{side}.csv", index=False, encoding="utf-8-sig")
show = ["fam", "rule", "trig", "tr_alerts", "tr_per_day", "tr_prec", "tr_rec_major", "tr_f1", "te_per_day", "te_prec", "te_rec_major", "te_f1", "te_win", "te_r5", "te_lag"]
pd.set_option("display.width", 250)
for fam, g in R.groupby("fam"):
    print(g.sort_values("tr_f1", ascending=False)[show].head(4).round(3).to_string(index=False))
