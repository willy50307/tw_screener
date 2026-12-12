"""全市場：前日漲停、今天開高沒鎖 → 開盤空收盤補（日K 2023~2026/12/11），輸出 PDF 用 JSON + 實例"""
import sqlite3, json, numpy as np, pandas as pd
from common import *
from report_lib import full_stats
from final import card_stats
con = sqlite3.connect(os.path.join(BASE, "..", "..", "data", "stocks.db"))
NAMES = dict(con.execute("select code,name from prices where date=(select max(date) from prices)").fetchall())
px = pd.read_sql("select code,date,open,high,low,close,volume from prices where date>='2022-12-01' and length(code)=4 and substr(code,1,1)!='0' order by code,date", con)
out = []
for c, g in px.groupby("code"):
    g = g[g.volume > 0].reset_index(drop=True)
    pc = g.close.shift(); lim = pc * 1.1
    lu = (g.close >= lim * 0.995) & (g.close == g.high)
    g["n_prev"] = (lu.astype(int).groupby((lu != lu.shift()).cumsum()).cumsum() * lu.astype(int)).shift()
    g["pc"] = pc; g["lim"] = lim; g["gap"] = (g.open / pc - 1) * 100
    g["val_prev"] = (g.volume * g.close / 1e8).shift()
    g["r"] = (g.open / g.close - 1) * 100
    g["hit_lim"] = g.high >= lim * 0.995; g["close_lim"] = g.close >= lim * 0.995
    g["code"] = c; out.append(g)
D = pd.concat(out)
D = D[(D.date >= "2023-01-01") & (D.n_prev >= 1) & (D.open < D.lim * 0.995) & (D.val_prev >= 1)].copy()
D["date_t"] = D.date; D["et"] = "09:00"; D["rday"] = 0.0; D["year"] = D.date.str[:4]
D["板"] = np.where(D.n_prev >= 2, "≥2板", "1板")
R = {}
for b in ["1板", "≥2板"]:
    for gl, m in [("開高≥3%", D.gap >= 3), ("開高6~9.5%", D.gap >= 6), ("開高0~3%", (D.gap >= 0) & (D.gap < 3)), ("開低", D.gap < 0)]:
        x = D[(D["板"] == b) & m]
        k = f"{b}|{gl}"
        R[k] = {"全部": card_stats(x), **{y: card_stats(g) for y, g in x.groupby("year")}}
        R[k]["hit_lim"] = float(x.hit_lim.mean() * 100); R[k]["close_lim"] = float(x.close_lim.mean() * 100)
        s = R[k]["全部"]
        print(k, s["n"], round(s["win"], 1), round(s["avg"], 2), round(s["rr"], 2), round(s["pf"], 2), round(s["dmdd"], 1), s["maxlose"],
              "摸漲停", round(R[k]["hit_lim"]), "收漲停", round(R[k]["close_lim"]), {y: round(v["avg"], 2) for y, v in R[k].items() if isinstance(v, dict) and y != "全部"})
x = D[(D["板"] == "≥2板") & (D.gap >= 3) & (D.date >= "2026-11-01")].copy()
x["name"] = x.code.map(NAMES)
print(x[["code", "name", "date", "n_prev", "gap", "open", "high", "close", "lim", "r"]].sort_values("date").to_string())
R["examples_2b"] = x[["code", "name", "date", "n_prev", "gap", "open", "high", "low", "close", "lim", "r"]].sort_values("date").to_dict("records")
eq = D[(D.gap >= 3)].assign(net=lambda z: z.r - COST).groupby(["板", "date"]).net.mean()
R["eq"] = {b: {d: float(v) for d, v in eq[b].items()} for b in ["1板", "≥2板"]}
json.dump(R, open(os.path.join(BASE, "cache", "lu_daily.json"), "w", encoding="utf-8"), ensure_ascii=False, default=str)
