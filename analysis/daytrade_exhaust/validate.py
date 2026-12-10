"""12/11 重新驗證：之前找到的規則放到新錄影（11/30、12/10）上看還靈不靈；加 12/04 版引擎的新數字（反向大單、漲不動格數、竭盡強度）。
期間：前段 10/29~11/10（找規則）、後段 11/12~11/19（第一次驗證）、新資料 11/30 以後（第二次驗證，完全沒看過）。"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
SUF = sys.argv[1] if len(sys.argv) > 1 else ""
df = pd.read_csv(os.path.join(OUT, f"events_all{SUF}.csv"), dtype={"day": str, "code": str})
df["期"] = np.select([df.day <= "20261110", df.day <= "20261119"], ["1前段", "2後段"], "3新資料")
# 均量比創今日新高（只跟今天前面同方向段比）
df = df.sort_values(["day", "code", "flip"])
df["ratio_rec"] = df.ratio > df.groupby(["day", "code", "side"]).ratio.transform(lambda s: s.shift().cummax()).fillna(0)


def S(d):
    r = {"N": len(d), "檔日": d[["day", "code"]].drop_duplicates().shape[0]}
    for h in (1, 3, 5, 15):
        r[f"{h}分%"] = d[f"r{h}"].mean()
    r["5分扣漂移"] = d.x5.mean(); r["15分扣漂移"] = d.x15.mean()
    r["5分命中"] = (d.r5 > 0).mean(); r["15分命中"] = (d.r15 > 0).mean()
    r["15分最大順向"] = d.mfe15.mean(); r["15分最大逆向"] = d.mae15.mean()
    return pd.Series(r)


R = [
    ("基準：所有外盤段結束→空", "外", lambda d: d.n >= 5),
    ("點燈竭盡(≥10次 均量比≥3)→空", "外", lambda d: d.lit == 1),
    ("空1 第≥2波 且 量比上波≥1.2", "外", lambda d: (d.wave >= 2) & (d.vsPrev >= 1.2)),
    ("空2 第≥2波 且 開盤2小時內", "外", lambda d: (d.wave >= 2) & (d.tod < 120)),
    ("空3 翻轉時離段高<0.3% 且 開盤30分後", "外", lambda d: (d.giveback_pct < 0.3) & (d.tod >= 30)),
    ("空4 空1+離段高<0.3%", "外", lambda d: (d.wave >= 2) & (d.vsPrev >= 1.2) & (d.giveback_pct < 0.3)),
    ("空5 第≥2波 且 均量比創今日新高", "外", lambda d: (d.wave >= 2) & d.ratio_rec),
    ("基準：所有內盤段結束→多", "內", lambda d: d.n >= 5),
    ("點燈竭盡→多", "內", lambda d: d.lit == 1),
    ("多1 第≥2波 且 量比上波<0.8", "內", lambda d: (d.wave >= 2) & (d.vsPrev < 0.8)),
    ("多2 多1 且 開盤30分後", "內", lambda d: (d.wave >= 2) & (d.vsPrev < 0.8) & (d.tod >= 30)),
    ("多5 第≥2波 且 均量比創今日新高", "內", lambda d: (d.wave >= 2) & d.ratio_rec),
]
rows = []
for nm, side, f in R:
    d = df[df.side == side]; d = d[f(d).fillna(False)]
    for per, dd in d.groupby("期"):
        rows.append({"規則": nm, "期間": per, **S(dd)})
    rows.append({"規則": nm, "期間": "全部", **S(d)})
res = pd.DataFrame(rows)
res.round(3).to_csv(os.path.join(OUT, f"validate_rules{SUF}.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 260); pd.set_option("display.max_columns", 30)
print(res.round(3).to_string())

# 新數字：反向大單、漲不動、竭盡強度
def tab(d, col, bins):
    g = d.groupby(pd.cut(d[col], bins), observed=True)
    return g.apply(lambda x: S(x)[["N", "1分%", "5分%", "15分%", "5分扣漂移", "15分扣漂移", "5分命中"]], include_groups=False).round(3)
B = {"big": [-1, 0, 1, 3, 100], "big_rel": [-1, 0.5, 1, 2, 4, 1000], "stall_end": [-1, 0, 2, 5, 10, 1000], "stall_max": [-1, 2, 5, 10, 20, 1000],
     "flipStr": [0, 0.5, 1, 2, 4, 1000]}
for side in ("外", "內"):
    d = df[df.side == side]
    for c, b in B.items():
        print("\n", side, c); print(tab(d, c, b).to_string())
    for per, dd in d.groupby("期"):
        print(side, per, "強竭盡(≥2倍) N", (dd.flipStr >= 2).sum(), tab(dd, "flipStr", [0, 2, 1000]).to_string())
