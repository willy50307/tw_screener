"""日K 長期驗證（全市場、前日成交值≥1億、2023~2026）：只能測「開盤空、收盤補」"""
import os, sys, sqlite3, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__)); SA = os.path.dirname(HERE)
from feat import DB, limit_up, tx_night, add_pattern
con = sqlite3.connect(DB)
px = pd.read_sql("select code,date,open,high,low,close,volume from prices where date>='2022-11-01' and length(code)=4 and substr(code,1,1) between '1' and '9' order by code,date", con)
ins = pd.read_sql("select code,date,fi,it from inst", con)
sox = pd.read_sql("select date,close from us_idx where sym='^SOX' order by date", con); sox["sox"] = sox.close.pct_change() * 100; sox["dt"] = pd.to_datetime(sox.date)
px = px[px.volume > 0].merge(ins, on=["code", "date"], how="left")
out = []
for c, g in px.groupby("code"):
    g = g.reset_index(drop=True); g["vol"] = g.volume / 1000
    g["pc"] = g.close.shift(); g["gap"] = (g.open / g.pc - 1) * 100; g["r"] = (g.open / g.close - 1) * 100
    g["val_p"] = (g.vol * g.close / 1e5).shift(); g["ret_p"] = (g.close / g.pc - 1).shift() * 100
    g["ret5p"] = (g.close / g.close.shift(5) - 1).shift() * 100
    g["chh20p"] = g.close.shift(2).rolling(20).max()
    g["fiit"] = g.fi + g.it
    g["inst3neg_p"] = ((g.fiit < 0).rolling(3).sum() == 3).shift().astype(bool) & g.fi.shift(3).notna()
    g["inst3_p"] = (g.fiit.rolling(3).sum() / g.vol.rolling(3).sum() * 100).shift()
    g["lim"] = [limit_up(p) if p == p else np.nan for p in g.pc]
    g = add_pattern(g); g["code"] = c; out.append(g)
D = pd.concat(out); D = D[(D.date >= "2023-06-01") & (D.val_p >= 1) & (D.open < D.lim - 1e-9)]
D["dt"] = pd.to_datetime(D.date)
D = pd.merge_asof(D.sort_values("dt"), sox[["dt", "sox"]], on="dt", allow_exact_matches=False)
D["yr"] = D.date.str[:4]; D["txn"] = D.date.map(tx_night(con))
D.to_pickle(os.path.join(SA, "cache", "new_daily_long.pkl"))
print(len(D))
