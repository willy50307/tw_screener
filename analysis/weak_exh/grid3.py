"""三種頂型的規則網格（平衡／嚴格基本燈）：
  不過高：前高後回檔 ≥pb%，這推拉回到離前高 ≤g% 但沒過（gap_hi 0~g）
  高潮：這推推幅 ≥mv%、而且是波段最大推（或速度快）、波段 ≥L、離均價線 ≥vw%
  背離：已有（推比寬核心）"""
import itertools, numpy as np, pandas as pd
from evalc import table
X = pd.read_pickle("cache/push2.pkl")
res = []
def add(name, m, sel, **p):
    if len(sel) < 12: return
    T = table({name: sel})
    d = {"規則": name, "mode": m, **p}
    for r in T.itertuples(): d.update({f"{r.段}{c}": getattr(r, c) for c in ("n", "每檔每天", "頂", "再創高", "勝", "r15", "抓到")})
    res.append(d)
for m in ("bal", "strict"):
    B = X[X["mode"] == m]
    for pb, g, mv, L in itertools.product((0.5, 0.8, 1.2), (0.3, 0.6, 1.0), (0.6, 1.0, 1.5), (0, 2)):
        add("不過高", m, B[(B.pb >= pb) & (B.gap_hi >= -0.05) & (B.gap_hi <= g) & (B.mv >= mv) & (B.leg >= L)], pb=pb, g=g, mv=mv, L=L)
    for mv, L, vw, big, sp in itertools.product((1.0, 1.5, 2.0), (2.5, 3.5), (-99, 1, 2), (0, 1), (0, 0.8)):
        c = (B.mv >= mv) & (B.leg >= L) & (B.vwap >= vw) & (B.speed >= sp) & (B.dayhi <= 0.05)
        if big: c &= B.bigK.astype(bool)
        add("高潮(今日新高)", m, B[c], mv=mv, L=L, vw=vw, big=big, sp=sp)
G = pd.DataFrame(res); G.to_csv("out/grid3_types.csv", index=False, encoding="utf-8-sig")
pd.set_option("display.width", 300); pd.set_option("display.max_rows", 300)
cols = [c for c in G.columns if c not in ("前段r15", "後段r15", "12/14r15", "12/14再創高", "前段再創高")]
for (rn, m), x in G.groupby(["規則", "mode"]):
    x = x[(x.前段n >= 15) & (x.後段n >= 10)]
    x = x.assign(min頂=x[["前段頂", "後段頂"]].min(axis=1)).sort_values("min頂", ascending=False)
    print(f"== {rn} {m}"); print(x[cols + ["min頂"]].head(8).round(2).to_string(index=False))
