"""各策略的敏感度切片 → 寫進 new_cards.json 的 slices"""
import os, sys, json, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__)); SA = os.path.dirname(HERE); sys.path.insert(0, SA)
from st import S
C = json.load(open(os.path.join(SA, "cache", "new_cards.json"), encoding="utf-8"))
T = pd.read_pickle(os.path.join(SA, "cache", "new_trades.pkl")); T = T[(T.pool == "AI") | (T.val_p >= 1)]
def ld(k): return pd.read_pickle(os.path.join(SA, "cache", f"new_sel_{k}.pkl"))
def row(lbl, x):
    o = [lbl]
    for pool in ["AI", "HOT"]:
        for per in [None, "多頭2~8月", "空頭9~12月"]:
            g = x[x.pool == pool] if per is None else x[(x.pool == pool) & (x.per == per)]
            s = S(g) if len(g) else {"n": 0}
            o.append([int(s["n"]), float(s.get("avg", np.nan)), float(s.get("win", np.nan))] if s["n"] else [0, None, None])
    return o
def cut(x, col, bins, labels):
    return [(f"{lb}", x[(x[col] >= a) & (x[col] < b)]) for (a, b), lb in zip(bins, labels)]
SL = {}
x = ld("G2"); SL["G2"] = [row("15 分量 / 20 日均量 " + l, g) for l, g in cut(x, "v15", [(0.3, 0.5), (0.5, 1), (1, 99)], ["0.3~0.5", "0.5~1", "≥1"])] + \
                         [row("開高 " + l, g) for l, g in cut(x, "gap", [(1, 3), (3, 6), (6, 11)], ["1~3%", "3~6%", "≥6%"])] + \
                         [row("進場時已跌離開盤 " + l, g) for l, g in [("<1%", x[x.epx / (x.pc * (1 + x.gap / 100)) > 0.99]), ("≥1%", x[x.epx / (x.pc * (1 + x.gap / 100)) <= 0.99])]]
E = T[T.rule == "E_open"].assign(per=lambda d: np.where(d.date <= "2026-08-28", "多頭2~8月", "空頭9~12月"))
SL["G1"] = [row(f"費半 ≤{a}%、開高 ≥{g}%", E[(E.sox <= a) & (E.gap >= g)]) for a in [-1.5, -2.5, -3.5] for g in [0.01, 1, 3]]
x = ld("G3o"); SL["G3o"] = [row("10 日內被列注意 " + l, g) for l, g in [("1 次", x[x.attn == 1]), ("2 次", x[x.attn == 2]), ("≥3 次", x[x.attn >= 3])]] + \
                           [row("開高 " + l, g) for l, g in cut(x, "gap", [(0.01, 2), (2, 5), (5, 11)], ["0~2%", "2~5%", "≥5%"])]
x = ld("G4"); SL["G4"] = [row("開高 " + l, g) for l, g in cut(x, "gap", [(0.01, 2), (2, 5), (5, 11)], ["0~2%", "2~5%", "≥5%"])] + \
                         [row("3 日法人賣超占量 " + l, g) for l, g in cut(x, "inst3", [(-999, -10), (-10, -3), (-3, 0.0001)], ["≥10%", "3~10%", "<3%"])]
x = T[T.rule == "N8"].assign(per=lambda d: np.where(d.date <= "2026-08-28", "多頭2~8月", "空頭9~12月"))
g5 = ld("G5"); allN8 = pd.concat([g5, x[x.pool == "HOT"]])  # HOT 沒有族群 → 不適用
SL["G5"] = [row(f"族群中位數 ≤{a}%", ld("G5")[ld("G5").gm <= a]) for a in [-1.5, -2, -3]]
gm_src = pd.read_pickle(os.path.join(SA, "cache", "new_sel_G5.pkl"))
x = ld("G6"); SL["G6"] = [row("融資增 " + l, g) for l, g in cut(x, "mchg", [(10, 15), (15, 25), (25, 999)], ["10~15%", "15~25%", "≥25%"])] + \
                         [row("前日漲 " + l, g) for l, g in cut(x, "ret_p", [(0, 3), (3, 7), (7, 11)], ["0~3%", "3~7%", "≥7%"])]
x = ld("M1"); SL["M1"] = [row("突破昨高幅度 " + l, g) for l, g in cut(x, "mag", [(0, 1), (1, 2), (2, 99)], ["0.5~1%", "1~2%", "≥2%"])] + \
                         [row("進場時間 " + l, g) for l, g in [("10:00 前", x[x.et < "10:00"]), ("10:00 後", x[x.et >= "10:00"])]] + \
                         [row("前 5 日漲 " + l, g) for l, g in cut(x, "ret5p", [(-99, 0), (0, 10), (10, 999)], ["<0", "0~10%", "≥10%"])]
x = ld("M2"); SL["M2"] = [row("今天開 " + l, g) for l, g in cut(x, "gap", [(-99, 0), (0, 2), (2, 99)], ["低", "高 0~2%", "高 ≥2%"])] + \
                         [row("停損距離 " + l, g) for l, g in cut(x, "dist", [(0, 3), (3, 6), (6, 99)], ["<3%", "3~6%", "≥6%"])]
x = ld("M3"); SL["M3"] = [row("開盤高於昨均價 " + l, g) for l, g in cut(x, "above", [(1, 3), (3, 6), (6, 99)], ["1~3%", "3~6%", "≥6%"])] + \
                         [row("進場時間 " + l, g) for l, g in [("10:00 前", x[x.et < "10:00"]), ("10:00 後", x[x.et >= "10:00"])]]
x = ld("M4"); SL["M4"] = [row("前日尾盤拉 " + l, g) for l, g in cut(x, "tail_p", [(1.5, 2.5), (2.5, 4), (4, 99)], ["1.5~2.5%", "2.5~4%", "≥4%"])]
x = ld("M7"); SL["M7"] = [row("乖離 " + l, g) for l, g in cut(x, "stretch", [(4, 6), (6, 9), (9, 99)], ["4~6%", "6~9%", "≥9%"])] + \
                         [row("出場 " + l, g) for l, g in [("收盤", x), ("碰到 VWAP 就出", ld("M7").iloc[:0])]]
SL["M7"][-1] = row("出場：碰到 VWAP 就出", T[T.rule == "N4t"].assign(per=lambda d: np.where(d.date <= "2026-08-28", "多頭2~8月", "空頭9~12月")))
x = ld("M8"); SL["M8"] = [row("借券賣出占量 " + l, g) for l, g in cut(x, "sblr", [(3, 8), (8, 15), (15, 999)], ["3~8%", "8~15%", "≥15%"])]
x = ld("X1"); SL["X1"] = [row("第一次碰漲停 " + l, g) for l, g in [("09:30 前", x[x.touch_m < 30]), ("09:30~11:00", x[(x.touch_m >= 30) & (x.touch_m < 120)]), ("11:00 後", x[x.touch_m >= 120])]] + \
                         [row("打開前鎖了 " + l, g) for l, g in [("0 分鐘", x[x.locked == 0]), ("1~10 分", x[(x.locked >= 1) & (x.locked <= 10)]), (">10 分", x[x.locked > 10])]]
C["slices"] = SL
json.dump(C, open(os.path.join(SA, "cache", "new_cards.json"), "w", encoding="utf-8"), ensure_ascii=False)
for k, v in SL.items():
    print("==", k)
    for r in v: print("  ", r[0], " | ".join(f"{a[0]} {a[1]:+.2f}" if a[0] else "0" for a in r[1:]))
