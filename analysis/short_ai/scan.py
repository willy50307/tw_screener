"""條件 × 進場法 矩陣：淨報酬、勝率、超額（同天同進場法全池平均）、前後段"""
import pickle, numpy as np, pandas as pd
from common import *
T = pd.read_pickle(os.path.join(BASE, "cache", "trades.pkl"))
d = load_daily()
prev = d[["code", "date", "date_n1"]].rename(columns={"date": "date_s", "date_n1": "date_t"})
sig = d.copy(); sig = sig.rename(columns={"date": "date_s"})
sig = sig[sig.date_n1.notna()].rename(columns={"date_n1": "date_t"})
F = sig.set_index(["code", "date_t"])
T = T.join(F, on=["code", "date_t"], how="inner", rsuffix="_s")
T["ex"] = T.r - T.rday
T.to_pickle(os.path.join(BASE, "cache", "trades_f.pkl"))

def conds(t):
    return {
 "全部": t.r == t.r,
 "前日漲停": t.limup,
 "前日摸漲停沒鎖": t.touch_lim & ~t.limup,
 "前日5日漲≥20%": t.ret5 >= 20,
 "前日乖離≥15%": t.bias20 >= 15,
 "前日連兩大紅": t.nbigred >= 2,
 "前日跳空≥3%收黑": (t.gap_s >= 3) & (t.close < t.open),
 "前日自營自行≥3%": t.dp_pct >= 3,
 "前日自營避險≥5%": t.dh_pct >= 5,
 "前日外資≥10%": t.fi_pct >= 10,
 "前日投信≥5%": t.it_pct >= 5,
 "前日碰20高上影≥2": (t.high >= t.hh20p) & (t.close < t.hh20p) & (t.upsh >= 2),
 "前日上影≥3%": t.upsh >= 3,
 "前日紅柱縮≥40%": (t.mh > 0) & (t.hshrink >= 0.4),
 "前日紅柱縮≥40%+乖離≥10": (t.mh > 0) & (t.hshrink >= 0.4) & (t.bias20 >= 10),
 "前日收布林上軌外": t.close > t.bbu,
 "前日量比≥3": t.vr5 >= 3,
 "進處置前一天→隔天": t.disp.str.contains("pre"),
 "處置最後一天→出關日": t.disp.str.contains("last"),
 "出關日→隔天": t.disp.str.contains("out"),
 "今開高≥3%": t.gap >= 3,
 "今開高1~3%": (t.gap >= 1) & (t.gap < 3),
 "今開平±1%": t.gap.abs() < 1,
 "今開低≤-1%": t.gap <= -1,
 "今首根收黑": t.b1 < 0,
 "今族群15分走弱": t.idx15 < t.idx0,
}
if __name__ == "__main__":
    C = conds(T)
    rules = ["O_close", "O_sl3", "O_sl5", "B1black", "BrkB1", "ORB15", "ORB30", "VWAPlose", "LowerHigh", "PCfail", "GapFailOpen", "LosePC", "MACD5", "HodVolDiv", "VWAPrej", "B1shadow"]
    out = []
    for cn, cm in C.items():
        for rl in rules:
            x = T[cm & (T.rule == rl)]
            if len(x) < 15: continue
            st = split_stats(x); st["ex"] = x.ex.mean()
            st["ex1"] = x[x.date_t <= SPLIT].ex.mean(); st["ex2"] = x[x.date_t > SPLIT].ex.mean()
            st.update(cond=cn, rule=rl); out.append(st)
    O = pd.DataFrame(out)
    O.to_csv("out_scan.csv", index=False, encoding="utf-8-sig")
    pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500)
    cols = ["cond", "rule", "n", "win", "avg", "rr", "pf", "mdd", "ex", "avg1", "avg2", "ex1", "ex2"]
    print(O[cols].round(2).to_string())
