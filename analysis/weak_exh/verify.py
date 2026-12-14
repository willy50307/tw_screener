"""JS（daytrade.js 新模式）算出來的燈 vs Python 研究版的集合，逐顆對；再用 JS 的燈出最後成績表"""
from evalc import *
from cand2 import B, S
def core(X, L, K, E, V): return (X.leg >= L) & (X.k >= K) & (X.eff_r.fillna(99) <= E) & (X.vol_r.fillna(0) >= V) & (X.newhi > 0.05)
def js(m, kind):
    df = cur(m, kind); return df
PY = {("balp", "exh"): B[core(B, 2.5, 2, 0.7, 0.5) & (B.mv_last <= 1)],
      ("balpw", "exh"): B[core(B, 2.5, 2, 0.7, 0.5)],
      ("strictp", "exh"): S[core(S, 2, 3, 0.7, 0)]}
from grid import dedupe
for (m, kind), g in PY.items():
    a = set(zip(dedupe(g).key, dedupe(g).t)); j = js(m, kind); b = set(zip(j.key, j.t))
    print(m, kind, "Python", len(a), "JS", len(b), "相同", len(a & b), "只Py", sorted(a - b)[:3], "只JS", sorted(b - a)[:3])
