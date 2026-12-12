"""組合策略：選股 × 開盤盤勢 × 進場法"""
import numpy as np, pandas as pd
from common import *
from report_lib import *
T = pd.read_pickle(os.path.join(BASE, "cache", "trades_f.pkl"))
tx5 = pd.read_pickle(os.path.join(BASE, "cache", "c5_TSEA.pkl"))
txd = tx5.groupby(tx5.index.normalize()).agg(o=("open", "first"), c0=("close", "first"))
txd.index = txd.index.strftime("%Y-%m-%d")
T["tx_b1"] = T.date_t.map((txd.c0 / txd.o - 1) * 100)
t = T
late = t.et >= "09:15"             # 09:15 後進場才可以用 09:15 的盤勢
HOT = (t.ret5 >= 20) | ((t.gap_s >= 3) & (t.close < t.open)) | (t.touch_lim & ~t.limup) | ((t.mh > 0) & (t.hshrink >= 0.4) & (t.bias20 >= 10))
HOT2 = HOT | t.limup | (t.bias20 >= 15) | (t.dp_pct >= 3)
weak_tx = (t.tx15 < t.tx0) & late  # 加權 09:15 比 09:05 低（開盤後走弱），且 09:15 後才進場
weak_tx0 = t.tx0 < 0               # 加權 09:05 在平盤下
weak_g = (t.idx15 < t.idx0) & late
weak_b1 = t.tx_b1 < 0             # 加權第一根 5 分K 收黑（09:05 已知）
nodh = ~(t.dh_pct >= 5)
S = {}
for rl in ["O_close", "O_sl3", "O_sl5", "B1black", "BrkB1", "ORB15", "VWAPlose", "LowerHigh", "PCfail", "GapFailOpen", "LosePC"]:
    r = t.rule == rl
    S[f"{rl} 全部"] = r
    S[f"{rl} HOT"] = r & HOT
    S[f"{rl} HOT2"] = r & HOT2
    if rl not in ("O_close", "O_sl3", "O_sl5"):
        S[f"{rl} HOT+加權15分走弱"] = r & HOT & weak_tx
        S[f"{rl} HOT2+加權15分走弱"] = r & HOT2 & weak_tx
        S[f"{rl} 全部+加權15分走弱"] = r & weak_tx
        S[f"{rl} 全部+族群15分走弱"] = r & weak_g
    S[f"{rl} HOT+開高≥1"] = r & HOT & (t.gap >= 1)
    S[f"{rl} HOT+加權首根收黑"] = r & HOT & weak_b1
    S[f"{rl} HOT2+加權首根收黑"] = r & HOT2 & weak_b1
    S[f"{rl} 全部+加權首根收黑"] = r & weak_b1
for k, m in S.items():
    print(line(k, full_stats(t[m])))
