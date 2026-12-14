"""竭盡候選規則：基本燈（平衡／嚴格）＋這一推跟前面推比較。前段（≤11/13）挑、後段＋12/14 驗。
同一檔 5 分鐘內只算第一顆。指標：拉升頂 = 在真拉升（漲≥2%後跌≥1.5%）的頂 ±5 分、0.6% 內；勝 = 先跌1%；再創高 = 15 分內再高 0.5%"""
import itertools, pandas as pd, numpy as np
from base import DAYS
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300)
R = pd.read_pickle("cache/push.pkl")
RL = pd.read_pickle("cache/rallies.pkl")
ND = R.groupby("part").key.nunique().to_dict()
NR = RL[RL.real].groupby("part").size().to_dict()
def dedupe(g, gap=300):
    keep, last = [], {}
    for i, r in g.sort_values(["key", "t"]).iterrows():
        if r.key in last and r.t - last[r.key] <= gap: continue
        keep.append(i); last[r.key] = r.t
    return g.loc[keep]
def score(g):
    out = {}
    for p in ("前段", "後段", "12/14"):
        x = g[g.part == p]
        caught = set(zip(x[x.rtop].key, x[x.rtop].t // 600))
        out[p] = dict(n=len(x), 每天=len(x) / ND[p], 頂=x.rtop.mean(), 再創高=x.cont.mean(), 漲不動=x.stall.mean(), 勝=(x.win == 1).mean(), r15=x.r15.mean())
    return out
if __name__ == "__main__":
    res = []
    for m in ("bal", "strict"):
        B = R[R["mode"] == m]
        for L, K, E, V, N, M in itertools.product((2, 2.5, 3), (2, 3), (0.4, 0.5, 0.7, 1.0, 9), (0, 0.5, 0.8, 1.0), (-9, 0.05, 0.3), (0.6, 1.0)):
            g = B[(B.leg >= L) & (B.k >= K) & (B.eff_r.fillna(99) <= E) & (B.vol_r.fillna(0) >= V) & (B.newhi > N) & (B.mv >= M)]
            g = dedupe(g)
            if len(g) < 15: continue
            s = score(g)
            res.append(dict(mode=m, leg=L, k=K, eff_r=E, vol_r=V, newhi=N, mv=M, **{f"{p}{c}": v for p, d in s.items() for c, v in d.items()}))
    G = pd.DataFrame(res); G.to_csv("out/grid_exh.csv", index=False, encoding="utf-8-sig")
    cols = ["mode", "leg", "k", "eff_r", "vol_r", "newhi", "mv", "前段n", "前段頂", "前段勝", "前段r15", "後段n", "後段頂", "後段勝", "後段r15", "後段再創高", "12/14n", "12/14頂", "12/14勝", "後段每天"]
    for m in ("bal", "strict"):
        x = G[(G["mode"] == m) & (G.前段n >= 25)].sort_values("前段頂", ascending=False)
        print(x[cols].head(25).round(2).to_string(index=False))
