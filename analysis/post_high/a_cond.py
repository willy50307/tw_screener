"""A 層：日K條件（前一天 t）→ 隔天盤中高點後跌幅。輸出 out/a_cond.csv"""
import os, sys, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
from lib import *
u = load_universe()
u.to_pickle(os.path.join(HERE, "cache", "univ.pkl"))
C = daily_conds(u)
T = table(u, C)
os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
T.to_csv(os.path.join(HERE, "out", "a_cond.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300)
print(T[["cat", "name", "n", "m", "big", "small", "lu", "exc", "xbig", "m_is", "m_oos", "exc_is", "exc_oos", "big_is", "big_oos", "yrs_pos"]].round(2).to_string())
