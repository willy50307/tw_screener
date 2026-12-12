"""連續鎖漲停的強勢股：從第一根漲停起算，第幾根紅K後出現第一根黑K；連板數 → 第一根黑K 位置、黑K當天跌幅"""
import sqlite3, numpy as np, pandas as pd
from common import *
from universe import CODES
con = sqlite3.connect(os.path.join(BASE, "..", "..", "data", "stocks.db"))
px = pd.read_sql("select code,date,open,high,low,close,volume from prices where date>='2022-12-01' and length(code)=4 and substr(code,1,1)!='0' order by code,date", con)
rows = []
for c, g in px.groupby("code"):
    g = g[g.volume > 0].reset_index(drop=True)
    if len(g) < 30: continue
    pc = g.close.shift()
    lu = ((g.close >= pc * 1.1 * 0.995) & (g.close == g.high)).values
    red = (g.close > g.open).values; blk = (g.close < g.open).values
    upd = (g.close > pc).values
    O, C, P, D = g.open.values, g.close.values, pc.values, g.date.values
    i = 1
    while i < len(g) - 1:
        if lu[i] and not lu[i - 1] and D[i] >= "2023-01-01":
            n = 0
            while i + n < len(g) and lu[i + n]: n += 1
            # 從第一根漲停起，往後找第一根黑K（收<開）；漲停一字（開=收）不算黑也不算紅，記為「平」
            j = i; reds = 0; flats = 0
            while j < len(g) and not blk[j]:
                if red[j]: reds += 1
                else: flats += 1
                j += 1
            if j >= len(g): break
            rows.append(dict(code=c, start=D[i], n_lu=n, k_to_black=j - i, reds=reds, flats=flats,
                             black_date=D[j], black_ret=(C[j] / P[j] - 1) * 100, black_oc=(C[j] / O[j] - 1) * 100,
                             black_gap=(O[j] / P[j] - 1) * 100, run_gain=(P[j] / P[i] - 1) * 100,
                             first_after_lu=(j == i + n), ai=c in CODES))
            i = i + max(n, 1)
        else:
            i += 1
R = pd.DataFrame(rows)
R.to_csv("out_limitup_run.csv", index=False, encoding="utf-8-sig")
pd.set_option("display.width", 220)
for lab, x in [("全市場", R), ("AI族群股票池", R[R.ai])]:
    print(f"===== {lab}：連板事件 {len(x)}")
    x = x.assign(nb=pd.cut(x.n_lu, [0, 1, 2, 3, 4, 100], labels=["1板", "2板", "3板", "4板", "5板以上"]))
    t = x.groupby("nb", observed=True).agg(事件=("k_to_black", "size"), 第幾根出黑K_平均=("k_to_black", "mean"), 中位=("k_to_black", "median"),
        斷板當天就黑K比例=("first_after_lu", "mean"), 黑K當天開盤跳空中位=("black_gap", "median"), 黑K開到收中位=("black_oc", "median"),
        黑K當天漲跌中位=("black_ret", "median"), 出黑K前累計漲幅中位=("run_gain", "median"))
    print(t.round(2).to_string())
    # 斷板後第幾天出黑K 的分布
    x["after"] = x.k_to_black - x.n_lu + 1    # 1 = 斷板那天就是黑K
    print("斷板後第幾天出現第一根黑K（1=斷板當天）分布：")
    print(x[x.n_lu >= 2].groupby("nb", observed=True).after.apply(lambda s: s.clip(upper=6).value_counts(normalize=True).sort_index().round(3).to_dict()).to_string())
