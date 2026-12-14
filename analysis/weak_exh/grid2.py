"""在 C2 竭盡（平衡）上再加一個條件，看前後段是否都變好"""
from evalc import *
B = R[R["mode"] == "bal"]
base = (B.leg >= 2.5) & (B.k >= 2) & (B.eff_r.fillna(99) <= 0.7) & (B.vol_r.fillna(0) >= 0.5) & (B.newhi > 0.05)
adds = {"無": base, "開盤15分後": base & (B.minute >= 15), "開盤5分後": base & (B.minute >= 5), "量≥上一推": base & (B.vol_last >= 1),
        "推幅≥0.8": base & (B.mv >= 0.8), "推幅≤上一推": base & (B.mv_last <= 1), "竭盡強度≥1": base & (B.str >= 1), "占今日≥2%": base & (B.vp >= 2),
        "新高≥0.3": base & (B.newhi >= 0.3), "效率≤0.5": base & (B.eff_r <= 0.5), "漲幅≤6%": base & (B.chg <= 6), "第≥3推": base & (B.k >= 3)}
T = table({k: B[v] for k, v in adds.items()})
print(T[["組", "段", "n", "每檔每天", "頂", "小頭", "再創高", "勝", "r15", "抓到"]].round(2).to_string(index=False))
T.to_csv("out/grid2_exh_bal.csv", index=False, encoding="utf-8-sig")
