"""最後候選規則：A 層（2015~2026 日K，高點→收盤）＋ B 層（1 分K 模擬竭盡空，各種出場）。輸出 out/d_rules.csv"""
import os, sys, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
from lib import *
pd.set_option("display.width", 260); pd.set_option("display.max_rows", 200)
u = pd.read_pickle(os.path.join(HERE, "cache", "univ.pkl")); u["sc"] = score(u)
f = pd.read_pickle(os.path.join(HERE, "cache", "bscore.pkl"))
f["gap_D"] = f.e_gap.fillna((f.o / f.pc_D - 1) * 100)


def rules(x, isB):
    gap = x.gap_D if isB else x.gap_n
    R = {"R0 全部（基準）": pd.Series(True, index=x.index),
         "R1 前天漲停＋今天開高 1~3%": (x.nlimup >= 1) & (gap > 1) & (gap <= 3),
         "R2 ≥2 板＋今天開高 1~9%（沒開漲停）": (x.nlimup >= 2) & (gap > 1) & (gap < 9),
         "R3 熱度分數 ≥3": x.sc >= 3,
         "R4 熱度分數 ≥2＋今天開高 1~3%": (x.sc >= 2) & (gap > 1) & (gap <= 3),
         "R5 前天漲停＋大盤前天跌 ≥1%": (x.nlimup >= 1) & (x.tx_ret <= -1),
         "R6 創 60 日高＋今天開高 1~3%": (x.close > x.hh60p) & (gap > 1) & (gap <= 3),
         "R7 熱度 ≥2＋大盤前天跌 ≥1%": (x.sc >= 2) & (x.tx_ret <= -1),
         "X1 跌深（乖離 ≤-10%）": x.bias20 <= -10,
         "X2 空頭排列（MA20 下且 MA20<MA60）": (x.close < x.ma20) & (x.ma20 < x.ma60),
         "X3 連 3 黑": x.nblk >= 3}
    if isB:
        R.update({"R8 熱度 ≥2＋前一天被注意": (x.sc >= 2) & (x.att == 1),
                  "R9 熱度 ≥1＋外資或主力賣超≥5% 但收漲≥3%": (x.sc >= 1) & (x.ret >= 3) & ((x.fi_pct <= -5) | (x.mf_pct <= -5)),
                  "R10 熱度 ≥2＋外資、投信、主力都沒大買（<5%量）": (x.sc >= 2) & (x.fi_pct < 5) & (x.it_pct < 5) & ~(x.mf_pct >= 5),
                  "R11 熱度 ≥2＋外資或主力大買 ≥10%（對照）": (x.sc >= 2) & ((x.fi_pct >= 10) | (x.mf_pct >= 10)),
                  "X4 處置中": x.disp.str.contains("in"),
                  "X5 進場 12:00 後": x.e_t >= 180})
    return {k: v.fillna(False).astype(bool) for k, v in R.items()}


rows = []
RA, RB = rules(u, False), rules(f, True)
K = ["g1_0.5", "g1_1", "g1_2", "g1_lim", "g1_99"]
for name in list(RB.keys()):
    o = dict(rule=name)
    if name in RA:
        x = u[RA[name]]
        o.update(A_n=len(x), A_m=x.dHC_n.mean(), A_big=x.big.mean() * 100, A_lu=x.limup_n.mean() * 100, A_exc=x.exc.mean(),
                 A_m_is=x[~x.oos].dHC_n.mean(), A_m_oos=x[x.oos].dHC_n.mean(), A_big_is=x[~x.oos].big.mean() * 100, A_big_oos=x[x.oos].big.mean() * 100)
        yy = x.groupby("yr").exc.agg(["mean", "size"]); yy = yy[yy["size"] >= 20]
        o["A_yrs"] = f"{(yy['mean'] > 0).sum()}/{len(yy)}"
    x = f[RB[name]]; r = x[x.hi_D >= 3]; t = x[x.g1_99.notna()]
    o.update(B_nR=len(r), B_dHL=r.dHL.mean(), B_dHC=r.dHC_D.mean(), B_bigL=(r.dHL >= 5).mean() * 100, B_lock=r.lock.mean() * 100, B_nT=len(t),
             B_nbu=(~t.bear).sum(), B_nbe=t.bear.sum())
    for k in K:
        z = t[k]
        o[k] = z.mean(); o[k + "_bu"] = t[~t.bear][k].mean(); o[k + "_be"] = t[t.bear][k].mean()
        o[k + "_win"] = (z > 0).mean() * 100; o[k + "_b3"] = (z >= 3).mean() * 100; o[k + "_l5"] = (z <= -5).mean() * 100
        net = z - 0.3; o[k + "_pf"] = net[net > 0].sum() / max(-net[net < 0].sum(), 1e-9)
    mm = t.groupby(t.date.str[:7])["g1_1"].agg(["mean", "size"]); mm = mm[mm["size"] >= 8]
    o["mon_pos_g1_1"] = f"{((mm['mean'] - 0.3) > 0).sum()}/{len(mm)}"
    mm = t.groupby(t.date.str[:7])["g1_99"].agg(["mean", "size"]); mm = mm[mm["size"] >= 8]
    o["mon_pos_g1_99"] = f"{((mm['mean'] - 0.3) > 0).sum()}/{len(mm)}"
    rows.append(o)
D = pd.DataFrame(rows)
D.to_csv(os.path.join(HERE, "out", "d_rules.csv"), index=False, encoding="utf-8-sig")
print(D[["rule", "A_n", "A_m", "A_big", "A_lu", "A_m_is", "A_m_oos", "A_yrs"]].round(2).to_string())
print(D[["rule", "B_nT", "B_dHL", "B_bigL", "B_lock", "g1_0.5", "g1_1", "g1_1_bu", "g1_1_be", "g1_1_l5", "g1_99", "g1_99_bu", "g1_99_be", "g1_99_b3", "g1_99_l5", "mon_pos_g1_1", "mon_pos_g1_99"]].round(2).to_string())
# 每月（R3、R1、基準）
M = []
for name in ["R0 全部（基準）", "R1 前天漲停＋今天開高 1~3%", "R3 熱度分數 ≥3", "R4 熱度分數 ≥2＋今天開高 1~3%"]:
    t = f[RB[name] & f.g1_99.notna()]
    g = t.groupby(t.date.str[:7]).agg(n=("g1_99", "size"), g1_1=("g1_1", "mean"), g1_99=("g1_99", "mean"))
    g["rule"] = name; M.append(g.reset_index())
M = pd.concat(M); M.to_csv(os.path.join(HERE, "out", "d_month.csv"), index=False, encoding="utf-8-sig")
print(M.pivot_table(index="date", columns="rule", values="g1_99").round(2))
