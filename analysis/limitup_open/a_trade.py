"""如果 09:05 用第一根收盤價買進：碰漲停機率、收盤報酬、收盤低於買價的比例（大樣本，不算手續費）"""
import os, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
A = pd.read_pickle(os.path.join(HERE, "cache", "a_prob.pkl"))
A["entry"] = (1 + A.gap / 100) * (1 + A.b1_ret / 100)
A["ret_close"] = ((1 + A.close / 100) / A.entry - 1) * 100
A["ret_hi"] = ((1 + A.hi / 100) / A.entry - 1) * 100
A["ret_lo"] = ((1 + A.low / 100) / A.entry - 1) * 100
A["room"] = ((A.lim / A.ref) / A.entry - 1) * 100
pd.set_option("display.width", 250)
def summ(x): return pd.Series(dict(n=len(x), 碰漲停=x.touch.mean(), 收盤鎖=x.close_lim.mean(), 離漲停空間=x.room.median(), 收盤報酬平均=x.ret_close.mean(), 收盤報酬中位=x.ret_close.median(),
                                    收低於買價=(x.ret_close < 0).mean(), 盤中最低中位=x.ret_lo.median()))
print("開高>=2%（未漲停）基準", A[A.gap >= 2].groupby("half").apply(summ).round(3).T)
for nm, c in (("開高2~9.4 & 第一根>=1%", (A.gap >= 2) & (A.b1_ret >= 1)), ("開高2~9.4 & 第一根>=2%", (A.gap >= 2) & (A.b1_ret >= 2)),
              ("開高2~9.4 & 第一根>=3%", (A.gap >= 2) & (A.b1_ret >= 3)), ("開平0~2 & 第一根>=3%", (A.gap >= 0) & (A.gap < 2) & (A.b1_ret >= 3)),
              ("開高2~9.4 & 第一根<0", (A.gap >= 2) & (A.b1_ret < 0))):
    print("==", nm); print(A[c].groupby("half").apply(summ).round(3).T)
