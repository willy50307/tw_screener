"""09:05 時看得到的資訊 → 之後（09:05 以後）碰到漲停的機率。排除開盤就漲停、前 5 分已碰到的。"""
import os, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
A = pd.read_pickle(os.path.join(HERE, "cache", "a_days.pkl")); A = A[~(A.touch & A.t_touch.isna())]
A = A[(A.gap < 9.4) & ~(A.t_touch < 545)].copy()
A = A[(A.b1_ret.abs() < 15)]
A["y"] = A.touch; A["half"] = np.where(A.day <= "2026-08-31", "前", "後")
A["gb"] = pd.cut(A.gap, [-11, -2, 0, 2, 4, 6, 9.4], labels=["<-2", "-2~0", "0~2", "2~4", "4~6", "6~9.4"])
A["rb"] = pd.cut(A.b1_ret, [-20, -1, 0, 1, 2, 3, 20], labels=["<-1", "-1~0", "0~1", "1~2", "2~3", ">3"])
pd.set_option("display.width", 250)
print("全部", len(A), A.y.mean().round(3))
for h in ("前", "後"):
    x = A[A.half == h]
    print("====", h, len(x), x.y.mean().round(3))
    print(x.pivot_table(index="gb", columns="rb", values="y", aggfunc="mean", observed=True).round(2))
    print(x.pivot_table(index="gb", columns="rb", values="y", aggfunc="size", observed=True))
# 第一根收在高點附近？
A["pos"] = pd.cut(A.b1_pos, [-0.01, 0.33, 0.67, 0.9, 1.01], labels=["低1/3", "中", "高", "收最高"])
A["dip"] = pd.cut(A.b1_lo, [-20, -1, -0.3, 0.01], labels=["先跌>1%", "小跌", "沒跌破開盤"])
x = A[(A.gap >= 2) & (A.b1_ret >= 1)]
print("開高>=2% 且 第一根再漲>=1%：", len(x), x.y.mean().round(3))
for c in ("pos", "dip"):
    print(x.groupby([c, "half"], observed=True).y.agg(["mean", "size"]).unstack().round(2))
# 前日條件
A["prev"] = pd.cut(A.prev_r, [-20, -3, 0, 3, 7, 9.4, 11], labels=["<-3", "-3~0", "0~3", "3~7", "7~9.4", "昨漲停"])
print(A[A.gap >= 2].groupby(["prev", "half"], observed=True).y.agg(["mean", "size"]).unstack().round(2))
x = A[(A.gap >= 2) & (A.b1_ret >= 1)]
print("開高再漲 by 前日", x.groupby(["prev", "half"], observed=True).y.agg(["mean", "size"]).unstack().round(2))
# 第2根量 (09:05-09:10) / 5日均量
A["vb"] = pd.qcut(A.v2_x, 5)
print(A[A.gap >= 2].groupby(["vb", "half"], observed=True).y.agg(["mean", "size"]).unstack().round(2))
A.to_pickle(os.path.join(HERE, "cache", "a_prob.pkl"))
