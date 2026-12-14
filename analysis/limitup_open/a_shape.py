import os, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
A = pd.read_pickle(os.path.join(HERE, "cache", "a_days.pkl"))
A = A[~(A.touch & A.t_touch.isna())]
A["half"] = np.where(A.day <= "2026-08-31", "前段7/22-8/31", "後段9/1-10/16")
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
print("每天碰漲停檔數", A[A.touch].groupby("day").size().describe().round(1).to_dict())
L = A[A.touch].copy()
L["open_lim"] = L.gap >= 9.4
L["tb"] = pd.cut(L.t_touch, [539, 544, 569, 599, 629, 659, 719, 809], labels=["09:00-05", "09:05-30", "09:30-10:00", "10:00-30", "10:30-11:00", "11:00-12:00", "12:00後"])
print(pd.crosstab(L.tb, L.open_lim, margins=True))
print("收盤鎖住比例 by 碰的時間"); print(L[~L.open_lim].groupby("tb", observed=True).close_lim.agg(["mean", "size"]).round(2))
L["gb"] = pd.cut(L.gap, [-11, -0.01, 2, 4, 6, 8, 9.4, 11], labels=["開低", "平~2%", "2~4%", "4~6%", "6~8%", "8~9.4%", "開漲停"])
print("碰漲停的開盤分布"); print(L.gb.value_counts().sort_index())
# 型態
N = L[~L.open_lim].copy()
def shape(r):
    if r.t_touch < 545: return "1 前5分就碰"
    if r.t_touch <= 630:
        return "2 開盤一路上(回不到開盤-1%)" if r.pre_lo > -1 else "3 先回測開盤下再攻"
    return "4 10:30後才碰"
N["typ"] = N.apply(shape, axis=1)
print(N.groupby("typ").agg(n=("code", "size"), 收盤鎖=("close_lim", "mean"), 開盤=("gap", "median"), 碰前最低對開=("pre_lo", "median"),
     最低時間=("pre_lo_t", "median"), 碰後最低=("after_lo", "median"), 收=("close", "median"), 量比=("vol_x5", "median")).round(2))
print(pd.crosstab(N.typ, N.half, normalize="columns").round(3))
N.to_pickle(os.path.join(HERE, "cache", "a_lu.pkl"))
# 4 型的細分：上午有沒有跌破平盤
x = N[N.typ.str.startswith("4")]
print("10:30後才碰的：上午最低相對參考價", x.pre_lo_ref.describe().round(2).to_dict())
print("開盤-第一根收盤", N.groupby("typ").b1_ret.describe().round(2))
