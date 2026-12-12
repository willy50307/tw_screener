"""樣本外驗證（只用日K）：2023-01 ~ 2026-08，同一個股票池
策略：前一天股票池平均漲幅 ≥ X（族群昨漲）＋ 個股 HOT → 今天開盤空、收盤回補；停損 5% 用日K高點近似（碰到就 -5%）"""
import sqlite3, numpy as np, pandas as pd
from common import *
from universe import CODES
con = sqlite3.connect(os.path.join(BASE, "..", "..", "data", "stocks.db"))
q = ",".join("?" * len(CODES))
px = pd.read_sql(f"select code,date,open,high,low,close,volume from prices where code in ({q}) and date>='2022-06-01' order by code,date", con, params=CODES)
out = []
for c, g in px.groupby("code"):
    g = g[g.volume > 0].reset_index(drop=True)
    pc = g.close.shift(); g["pc"] = pc
    g["ret"] = (g.close / pc - 1) * 100; g["gap"] = (g.open / pc - 1) * 100
    g["ret5"] = (g.close / g.close.shift(5) - 1) * 100
    g["ma20"] = g.close.rolling(20).mean(); g["bias20"] = (g.close / g.ma20 - 1) * 100
    g["touch_lim"] = g.high >= pc * 1.1 * 0.995; g["limup"] = (g.close >= pc * 1.1 * 0.995) & (g.close == g.high)
    dif = g.close.ewm(span=3, adjust=False).mean() - g.close.ewm(span=7, adjust=False).mean(); mh = dif - dif.ewm(span=3, adjust=False).mean()
    pk = []; p = 0
    for h in mh: p = max(p, h) if h > 0 else 0; pk.append(p)
    g["mh"] = mh; g["hshrink"] = np.where(np.array(pk) > 0, 1 - mh / np.array(pk), np.nan)
    g["val"] = g.volume * g.close / 1e8
    g["HOT"] = (g.ret5 >= 20) | ((g.gap >= 3) & (g.close < g.open)) | (g.touch_lim & ~g.limup) | ((g.mh > 0) & (g.hshrink >= 0.4) & (g.bias20 >= 10))
    # 隔天
    g["o1"] = g.open.shift(-1); g["h1"] = g.high.shift(-1); g["c1"] = g.close.shift(-1); g["d1"] = g.date.shift(-1)
    g["code"] = c; out.append(g)
D = pd.concat(out)
D["gret"] = D.groupby("date").ret.transform("mean")
D = D[D.d1.notna() & (D.date >= "2023-01-01")]
D["r"] = (D.o1 / D.c1 - 1) * 100
D["r_sl5"] = np.where(D.h1 >= D.o1 * 1.05, -5.0 - 0.1, D.r)
D["date_t"] = D.d1
D["et"] = "09:00"
D["rday"] = D.groupby("date_t").r.transform("mean")
from report_lib import full_stats, line
def per(x, lab):
    print(line(lab, full_stats(x)))
for per_lab, m in [("2023", D.date_t < "2024-01-01"), ("2024", (D.date_t >= "2024-01-01") & (D.date_t < "2025-01-01")),
                   ("2025", (D.date_t >= "2025-01-01") & (D.date_t < "2026-01-01")), ("2026/1~8", (D.date_t >= "2026-01-01") & (D.date_t < "2026-08-31")),
                   ("2026/9~12 研究期", D.date_t >= "2026-08-31")]:
    x = D[m]
    print(f"===== {per_lab}")
    per(x, "全部 開盤空")
    per(x[x.HOT & (x.val >= 3)], "HOT(成交值≥3億)")
    for thr in [1, 2]:
        y = x[(x.gret >= thr)]
        per(y, f"族群昨漲≥{thr}% 全部")
        per(y[y.HOT], f"族群昨漲≥{thr}% HOT")
        z = y[y.HOT].copy(); z["r"] = z.r_sl5; per(z, f"族群昨漲≥{thr}% HOT 停損5%")
    per(x[(x.gret < 0) & x.HOT], "族群昨跌 HOT（對照）")
D.to_pickle(os.path.join(BASE, "cache", "oos_daily.pkl"))
