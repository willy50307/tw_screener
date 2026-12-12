"""連板後的放空：前一天是第 N 根連續漲停，今天開盤沒鎖在漲停價 → 開盤空、收盤補（日K，全市場 2023~2026）"""
import sqlite3, numpy as np, pandas as pd
from common import *
from report_lib import full_stats, line
from universe import CODES
con = sqlite3.connect(os.path.join(BASE, "..", "..", "data", "stocks.db"))
px = pd.read_sql("select code,date,open,high,low,close,volume from prices where date>='2022-12-01' and length(code)=4 and substr(code,1,1)!='0' order by code,date", con)
out = []
for c, g in px.groupby("code"):
    g = g[g.volume > 0].reset_index(drop=True)
    pc = g.close.shift(); lim = pc * 1.1
    g["lu"] = (g.close >= lim * 0.995) & (g.close == g.high)
    g["nlu"] = g.lu.astype(int).groupby((g.lu != g.lu.shift()).cumsum()).cumsum() * g.lu.astype(int)
    g["n_prev"] = g.nlu.shift(); g["pc"] = pc
    g["gap"] = (g.open / pc - 1) * 100
    g["open_at_lim"] = g.open >= lim * 0.995
    g["r"] = (g.open / g.close - 1) * 100
    g["r_sl5"] = np.where(g.high >= g.open * 1.05, -5.1, g.r)
    g["r_sllim"] = np.where(g.high >= lim * 0.995, (g.open / (lim * 0.995) - 1) * 100 - 0.1, g.r)   # 停損：回到漲停價
    g["val"] = g.volume * g.close / 1e8
    g["code"] = c; out.append(g)
D = pd.concat(out)
D = D[(D.date >= "2023-01-01") & (D.n_prev >= 1)]
D["date_t"] = D.date; D["et"] = "09:00"; D["rday"] = 0.0
D["year"] = D.date.str[:4]
D["ai"] = D.code.isin(CODES)
for nmin, lab in [(1, "前日1板"), (2, "前日≥2板"), (3, "前日≥3板")]:
    x = D[(D.n_prev >= nmin) & ~D.open_at_lim & (D.val >= 1)]
    if nmin == 1: x = x[x.n_prev == 1]
    print(f"===== {lab}，今天開盤沒鎖漲停 → 開盤空")
    for y, g in x.groupby("year"):
        print(line(f"  {y}", full_stats(g)))
    print(line("  全部", full_stats(x)))
    for k in ["r_sl5", "r_sllim"]:
        print(line(f"  全部 停損{'5%' if k=='r_sl5' else '回漲停價'}", full_stats(x.assign(r=x[k]))))
    for gl, gm in [("開高≥3%", x.gap >= 3), ("開高0~3%", (x.gap >= 0) & (x.gap < 3)), ("開低", x.gap < 0)]:
        print(line(f"  {gl}", full_stats(x[gm])))
    print(line("  AI族群", full_stats(x[x.ai])))
print("===== 分年：開高≥3% 沒鎖漲停")
for nmin in [1, 2]:
    x = D[(D.n_prev >= nmin) & ~D.open_at_lim & (D.val >= 1) & (D.gap >= 3)]
    if nmin == 1: x = x[x.n_prev == 1]
    for y, g in x.groupby("year"): print(line(f"  {nmin}板 {y}", full_stats(g)))
    print(line(f"  {nmin}板 AI族群", full_stats(x[x.ai])))
    print(line(f"  {nmin}板 成交值≥5億", full_stats(x[x.val >= 5])))
    for gl, gm in [("開高3~6%", x.gap < 6), ("開高6~9.5%", x.gap >= 6)]: print(line(f"  {nmin}板 {gl}", full_stats(x[gm])))
