"""熱度分數：把兩層都穩定的「前一天過熱」條件加起來（每個 1 分），看分數越高、高點後跌幅/模擬空成績。
輸出 out/c_scoreA.csv、out/c_scoreB.csv、out/c_combo.csv"""
import os, sys, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
from lib import *
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
FL = {"h1 前天紅K漲≥4%": lambda u: (u.ret >= 4) & (u.close > u.open),
      "h2 6日漲≥25%": lambda u: u.ret6 >= 25,
      "h3 乖離MA20≥15%": lambda u: u.bias20 >= 15,
      "h4 週轉率≥10%": lambda u: u.turn >= 10,
      "h5 前天漲停": lambda u: u.nlimup >= 1,
      "h6 量比≥3": lambda u: u.vr5 >= 3,
      "h7 創60日新高": lambda u: u.close > u.hh60p}
def score(u):
    s = 0
    for k, f in FL.items(): s = s + f(u).fillna(False).astype(int)
    return s
# ---------- A
u = pd.read_pickle(os.path.join(HERE, "cache", "univ.pkl"))
u["sc"] = score(u)
u["cold"] = ((u.close < u.ma20) & (u.ma20 < u.ma60)) | (u.nblk >= 3) | (u.bias20 <= -10)
rows = []
for s in range(0, 7):
    for cold in (None,):
        x = u[(u.sc == s) if s < 5 else (u.sc >= 5)]
        o = stat(x, True); o["sc"] = f"{s}" if s < 5 else "5+"; rows.append(o)
x = u[(u.sc == 0) & u.cold]; o = stat(x, True); o["sc"] = "0 且偏弱"; rows.append(o)
A = pd.DataFrame(rows)
A.to_csv(os.path.join(HERE, "out", "c_scoreA.csv"), index=False, encoding="utf-8-sig")
print(A[["sc", "n", "m", "big", "small", "lu", "exc", "m_is", "m_oos", "big_is", "big_oos", "exc_is", "exc_oos", "yrs_pos"]].round(2).to_string())
# 年別：分數 ≥3 vs 0
yy = u.groupby(["yr", u.sc.clip(upper=3)]).dHC_n.mean().unstack().round(2)
print(yy)
yy.to_csv(os.path.join(HERE, "out", "c_scoreA_year.csv"), encoding="utf-8-sig")

# ---------- B
f = pd.read_pickle(os.path.join(HERE, "cache", "bfeat.pkl"))
f = f.rename(columns={"touch": "touch_D", "hi": "hi_D", "pc": "pc_D", "dHC": "dHC_D"}).rename(columns={"touch_d": "touch", "hi_d": "hi", "pc_d": "pc"})
f = f[(f.val >= 1) & (f.close >= 10) & f.ret.notna()].copy()
f["sc"] = score(f)
f["sc8"] = f.sc + (f.att == 1).astype(int)
f["early"] = f.e_t < 60
f["notlu"] = ~f.e_touch.fillna(False).astype(bool)
f["below"] = f.e_vwap < 0
K = ["g1_0.5", "g1_1", "g1_2", "g1_3", "g1_lim", "g1_be", "g1_99", "g2_99", "g2_1", "g2_2"]


def bstat(x, tag):
    r = x[x.hi_D >= 3]; t = x[x.g1_99.notna()]
    o = dict(tag=tag, nR=len(r), dHL=r.dHL.mean(), bigL=(r.dHL >= 5).mean() * 100, lock=r.lock.mean() * 100, nT=len(t))
    for k in K:
        z = t[k].dropna(); o[k] = z.mean()
        o[k + "_bu"] = t[~t.bear][k].mean(); o[k + "_be"] = t[t.bear][k].mean()
        o[k + "_l5"] = (z <= -5).mean() * 100; o[k + "_win"] = (z > 0).mean() * 100; o[k + "_b3"] = (z >= 3).mean() * 100
    z = t.g1_99
    o.update(win99=(z > 0).mean() * 100, big99=(z >= 3).mean() * 100, l3=(z <= -3).mean() * 100, l5=(z <= -5).mean() * 100,
             q05=z.quantile(0.05) if len(z) else np.nan, n_bu=(~t.bear).sum(), n_be=t.bear.sum(),
             win05=(t["g1_0.5"] > 0).mean() * 100, big05=(t["g1_0.5"] >= 3).mean() * 100)
    # 月份穩定度（g1_99 扣 0.3% 成本後為正的月份）
    mm = t.groupby(t.date.str[:7]).g1_99.agg(["mean", "size"]); mm = mm[mm["size"] >= 10]
    o["mon_pos"] = f"{((mm['mean'] - 0.3) > 0).sum()}/{len(mm)}"
    return o


rows = []
for s in range(0, 6):
    x = f[(f.sc == s) if s < 5 else (f.sc >= 5)]; rows.append(bstat(x, f"分數 {s if s < 5 else '5+'}"))
for s in (2, 3):
    x = f[f.sc >= s]
    rows.append(bstat(x, f"分數 ≥{s}"))
    rows.append(bstat(x[x.early], f"分數 ≥{s} ＋ 10:00 前進場"))
    rows.append(bstat(x[x.early & x.notlu], f"分數 ≥{s} ＋ 10:00 前 ＋ 高點沒碰漲停"))
    rows.append(bstat(x[x.early & x.notlu & x.below], f"分數 ≥{s} ＋ 10:00 前 ＋ 沒碰漲停 ＋ 已在均價下"))
rows.append(bstat(f[f.early & f.notlu], "全部 ＋ 10:00 前 ＋ 沒碰漲停（只用盤中濾網）"))
rows.append(bstat(f[(f.sc == 0)], "分數 0（對照）"))
rows.append(bstat(f[(f.sc8 >= 3)], "8 項分數（含前日被注意）≥3"))
B = pd.DataFrame(rows)
B.to_csv(os.path.join(HERE, "out", "c_scoreB.csv"), index=False, encoding="utf-8-sig")
print(B[["tag", "nR", "dHL", "bigL", "lock", "nT", "g1_0.5", "g1_99", "g1_99_bu", "g1_99_be", "g2_99", "win99", "big99", "l3", "l5", "q05", "mon_pos"]].round(2).to_string())
f.to_pickle(os.path.join(HERE, "cache", "bscore.pkl"))

E = B[["tag"] + [k + sfx for k in K for sfx in ("", "_win", "_b3", "_l5", "_bu", "_be")]]
E.to_csv(os.path.join(HERE, "out", "c_exits.csv"), index=False, encoding="utf-8-sig")
for k in K:
    print(k, E.loc[[0, 3, 11, 12, 14], ["tag", k, k + "_win", k + "_b3", k + "_l5", k + "_bu", k + "_be"]].round(2).to_string(header=False))
