"""A 層：代用放空（S1：漲 ≥3% 後從最高回 1% 空、收盤補）在不同「進場當下狀態」× 過熱分數 → out/a_entry.csv"""
import sys, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
import lib
U = pd.read_pickle("cache/u.pkl")
def st(x, tag):
    t = x[x[tag] == 1]; a, b = t[~t.P2], t[t.P2]
    return dict(n=len(t), 收盤補=t[tag + "r"].mean(), 勝=(t[tag + "r"] > 0).mean() * 100, 最深=t[tag + "mfe"].mean(), 深3=(t[tag + "mfe"] >= 3).mean() * 100,
                再創高=t[tag + "newhi"].mean() * 100, 反向=t[tag + "mae"].median(), 一小時=t[tag + "r60"].mean(),
                前n=len(a), 前=a[tag + "r"].mean(), 後n=len(b), 後=b[tag + "r"].mean())
rows = []
def add(grp, nm, m, tag="s1"):
    o = st(U[m.fillna(False)], tag); o.update(類=grp, 條件=nm, 版本=tag); rows.append(o)
T = lambda tag: U[tag + "m"]
for tag in ("s1", "s2", "s3"):
    add("0 基準", "全部", U.hi > 0, tag)
    add("1 過熱", "過熱 0", U.hot == 0, tag); add("1 過熱", "過熱 1~2", U.hot.between(1, 2), tag)
    add("1 過熱", "過熱 3~4", U.hot.between(3, 4), tag); add("1 過熱", "過熱 ≥5", U.hot >= 5, tag)
tag = "s1"
for a, b, nm in [(0, 15, "09:10~09:15"), (15, 30, "09:15~09:30"), (30, 60, "09:30~10:00"), (60, 120, "10:00~11:00"), (120, 240, "11:00~13:00")]:
    add("2 進場時間", nm, T(tag).between(a, b - 1))
for a, b, nm in [(3, 5, "3~5%"), (5, 7, "5~7%"), (7, 11, "≥7%（沒碰漲停）")]:
    add("3 已漲多少（最高）", nm, U.s1run.between(a, b - 1e-9))
for a, b, nm in [(-99, 1, "<1%"), (1, 2.5, "1~2.5%"), (2.5, 4, "2.5~4%"), (4, 99, "≥4%")]:
    add("4 最高離均價線", nm, U.s1vwd.between(a, b - 1e-9))
for a, b, nm in [(0, 4, "<4%"), (4, 7, "4~7%"), (7, 99, "≥7%")]:
    add("5 從低點推多少", nm, U.s1push.between(a, b - 1e-9))
vv = U.s1vol / U.v20_1
for a, b, nm in [(0, 0.2, "<0.2 倍"), (0.2, 0.5, "0.2~0.5 倍"), (0.5, 1, "0.5~1 倍"), (1, 99, "≥1 倍")]:
    add("6 進場前量 ÷ 20日均量", nm, vv.between(a, b - 1e-9))
add("7 開盤", "開高 ≥3%", U.gap >= 3); add("7 開盤", "開平 ±1%", U.gap.abs() < 1); add("7 開盤", "開低", U.gap <= -1)
# 組合
early = T("s1") < 60
add("8 組合", "過熱 ≥3 且 10:00 前", (U.hot >= 3) & early)
add("8 組合", "過熱 ≥3 且 10:00 前 且 離均價 ≥2.5%", (U.hot >= 3) & early & (U.s1vwd >= 2.5))
add("8 組合", "過熱 ≥3 且 10:00 前 且 已漲 5% 以上", (U.hot >= 3) & early & (U.s1run >= 5))
add("8 組合", "過熱 ≥3 且 10:00 前 且 量 ≥0.5 倍", (U.hot >= 3) & early & (vv >= 0.5))
add("8 組合", "過熱 ≥5 且 10:00 前", (U.hot >= 5) & early)
add("8 組合", "過熱 0 且 10:00 後", (U.hot == 0) & ~early)
add("8 組合", "過熱 0 且 10:00 前", (U.hot == 0) & early)
add("8 組合", "冷 ≥2 且 10:00 後", (U.cold >= 2) & ~early)
R = pd.DataFrame(rows); R = R[["類", "條件", "版本"] + [c for c in R if c not in ("類", "條件", "版本")]]
R.to_csv("out/a_entry.csv", index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250); print(R.round(2).to_string(index=False))
