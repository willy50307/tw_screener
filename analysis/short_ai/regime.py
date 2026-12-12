"""盤勢濾網（前一天收盤已知）：加權 vs MA20/MA60、MA20 斜率 → HOT 開盤空，2023~2026 逐年"""
import sqlite3, numpy as np, pandas as pd
from common import *
from report_lib import full_stats, line
D = pd.read_pickle(os.path.join(BASE, "cache", "oos_daily.pkl"))
con = sqlite3.connect(os.path.join(BASE, "..", "..", "data", "stocks.db"))
tx = pd.read_sql("select date, close from taiex_k where date>='2022-01-01' order by date", con).set_index("date").close
R = pd.DataFrame({"c": tx, "ma20": tx.rolling(20).mean(), "ma60": tx.rolling(60).mean()})
R["slope20"] = R.ma20 / R.ma20.shift(5) - 1
R["txret5"] = tx / tx.shift(5) - 1
R["below20"] = R.c < R.ma20; R["below60"] = R.c < R.ma60; R["down20"] = R.slope20 < 0
D = D.join(R[["below20", "below60", "down20", "txret5"]], on="date")   # date = 訊號日（前一天）
D["year"] = D.date_t.str[:4]
D.loc[D.date_t >= "2026-08-31", "year"] = "2026研究期"
D.loc[(D.date_t >= "2026-01-01") & (D.date_t < "2026-08-31"), "year"] = "2026/1~8"
H = D[D.HOT & (D.val >= 3)]
for lab, m in [("無濾網", H.index == H.index), ("加權<MA20", H.below20), ("加權>MA20", ~H.below20), ("加權<MA60", H.below60),
               ("MA20下彎", H.down20), ("加權<MA20且MA20下彎", H.below20 & H.down20), ("MA20上彎", ~H.down20),
               ("MA20下彎+族群昨漲≥1%", H.down20 & (H.gret >= 1)), ("加權<MA20+族群昨漲≥1%", H.below20 & (H.gret >= 1))]:
    print(f"===== HOT 開盤空：{lab}")
    for y, g in H[m].groupby("year"):
        print(line(f"  {y}", full_stats(g)))
    print(line("  合計2023~2026/8", full_stats(H[m & (H.date_t < "2026-08-31")])))
D.to_pickle(os.path.join(BASE, "cache", "oos_daily.pkl"))
