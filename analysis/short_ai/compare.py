"""研究期 vs 樣本外（2026/2~8）同一套條件"""
import numpy as np, pandas as pd
from common import *
from report_lib import full_stats, line
A = pd.read_pickle(os.path.join(BASE, "cache", "trades_f.pkl")); A["per"] = "研究期9~12月"
B = pd.read_pickle(os.path.join(BASE, "cache", "trades_oos.pkl")).rename(columns={"gap": "gap_s"}); B["per"] = "樣本外2~8月"
cols = sorted(set(A.columns) & set(B.columns)); T = pd.concat([A[cols], B[cols]], ignore_index=True)
t = T
t["HOT"] = (t.ret5 >= 20) | ((t.gap_s >= 3) & (t.close < t.open)) | (t.touch_lim & ~t.limup) | ((t.mh > 0) & (t.hshrink >= 0.4) & (t.bias20 >= 10))
t["gap_t"] = (t.open_n1 / t.close - 1) * 100
C = {
 "全部": t.r == t.r,
 "HOT": t.HOT,
 "前日漲停": t.limup,
 "前日漲停+今開高≥3%未鎖": t.limup & (t.gap_t >= 3) & (t.gap_t < 9.5),
 "前日漲停+今開低": t.limup & (t.gap_t < -0.3),
 "前日5日漲≥20%": t.ret5 >= 20,
 "前日跳空≥3%收黑": (t.gap_s >= 3) & (t.close < t.open),
 "前日摸漲停沒鎖": t.touch_lim & ~t.limup,
 "前日自營自行≥3%": t.dp_pct >= 3,
 "前日自營避險≥5%(反指標?)": t.dh_pct >= 5,
 "前日紅柱縮≥40%+乖離≥10": (t.mh > 0) & (t.hshrink >= 0.4) & (t.bias20 >= 10),
 "前日碰20高上影≥2": (t.high >= t.hh20p) & (t.close < t.hh20p) & (t.upsh >= 2),
 "前日長上影≥3%收黑": (t.upsh >= 3) & (t.close < t.open),
 "今開高≥3%": t.gap_t >= 3,
}
for rl in ["O_close", "O_sl5", "B1black", "BrkB1", "ORB15", "LosePC", "VWAPlose", "LowerHigh", "PCfail", "GapFailOpen"]:
    print(f"########## {rl}")
    for k, m in C.items():
        for p in ["樣本外2~8月", "研究期9~12月"]:
            x = t[m & (t.rule == rl) & (t.per == p)]
            if len(x) >= 12: print(line(f"{k} [{p[:3]}]", full_stats(x)))
T.to_pickle(os.path.join(BASE, "cache", "trades_all.pkl"))
