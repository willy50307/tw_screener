"""量價背離（5 分 K，使用者思路）：前面幾根推升 K 用 X 量推了好幾 %，現在這根用 ≥ 同樣的量卻推不動 → 買盤竭盡。
每根 5 分 K 收盤檢查（09:00 起每 5 分一根）：
  波段：過去 LB 分鐘最低點到現在最高 ≥ A%，且這根的高點碰到（或接近）波段高
  前面推升 K：波段裡漲幅 ≥ 0.5%（對昨收）的紅 K 至少 P 根，取它們的平均量 PV、平均漲幅 PC
  費力：這根量 ≥ V × PV
  沒結果：這根漲幅 ≤ RR × PC（含收黑）
  警告版：推升 ≥P 根之後第一根收黑 K（量不限）
賣盤竭盡鏡像。"""
import itertools, numpy as np, pandas as pd
from confirm import bars, outcome, data, I, T2

def k5(g):
    s = g.copy(); s["k"] = (s.index - s.index[0] // 1440 * 1440 - 9 * 60) // 5
    b = s.groupby("k").agg(o=("c", "first"), h=("h", "max"), l=("l", "min"), c=("c", "last"), v=("v", "sum"), m0=("v", lambda x: x.index[0]))
    o1 = s.groupby("k").apply(lambda d: d.c.iloc[0])  # 近似開盤
    b["m1"] = b.m0 + 5
    return b

def detect(b, ref, side, A, P, V, RR, LB=12, warn=False):
    h, l, c, v = b.h.values, b.l.values, b.c.values, b.v.values
    pc = np.r_[np.nan, c[:-1]]; pc[0] = ref
    chg = (c - pc) / ref * 100 * (1 if side == "o" else -1)
    out = []; used = set()
    for k in range(2, len(b)):
        j0 = max(0, k - LB)
        if side == "o":
            a = j0 + int(np.argmin(l[j0:k + 1])); top = h[a:k + 1].max(); leg = (top - l[a]) / ref * 100; atx = h[k] >= top - ref * 0.003
        else:
            a = j0 + int(np.argmax(h[j0:k + 1])); top = l[a:k + 1].min(); leg = (h[a] - top) / ref * 100; atx = l[k] <= top + ref * 0.003
        if leg < A or not atx or k - a < 2: continue
        pb = [j for j in range(a + 1 if a < k else a, k) if chg[j] >= 0.5]
        if len(pb) < P: continue
        if (side, a) in used: continue
        if warn:
            if chg[k] >= 0: continue
        else:
            PV = v[pb].mean(); PC = chg[pb].mean()
            if v[k] < V * PV or chg[k] > RR * PC: continue
        used.add((side, a))
        out.append(dict(side=side, k=k, t=int(b.m1.values[k] * 60 - 1), ext=top, ext_t=int(b.m0.values[k] * 60), p=c[k], leg=leg, npb=len(pb),
                        vr=v[k] / v[pb].mean(), cr=chg[k] / chg[pb].mean()))
    return out

if __name__ == "__main__":
    B = {}
    for r in I.itertuples():
        if (r.day, r.code) in data:
            g = bars(r.day, r.code); B[r.key] = (g, k5(g), r.ref, r.day <= "20261113")
    keys = list(B); nd = {tr: sum(1 for k in keys if B[k][3] == tr) for tr in (True, False)}
    rows = []
    grid = [(A, P, V, RR, False) for A, P, V, RR in itertools.product([1.5, 2, 3], [1, 2, 3], [0.7, 1.0, 1.3, 1.6], [0.25, 0.5, 0.0])] + \
           [(A, P, 0, 0, True) for A, P in itertools.product([1.5, 2, 3], [1, 2, 3])]
    for A, P, V, RR, W in grid:
        al = []
        for key, (g, b, ref, tr) in B.items():
            for side in "oi":
                for x in detect(b, ref, side, A, P, V, RR, warn=W):
                    x.update(outcome(g, ref, x)); x.update(key=key, train=tr)
                    tt = T2[(T2.key == key) & (T2.kind == ("H" if side == "o" else "L"))]
                    hit = tt[(tt.t >= x["ext_t"] - 600) & (tt.t <= x["t"] + 180) & (abs(tt.p - x["ext"]) <= max(ref * .003, .01))]
                    x["hit2"] = int(hit.tid.iloc[0]) if len(hit) and hit.big.iloc[0] else -1
                    al.append(x)
        D = pd.DataFrame(al)
        for side in "oi":
            for tr in (True, False):
                d = D[(D.side == side) & (D.train == tr)]
                TT = T2[(T2.kind == ("H" if side == "o" else "L")) & T2.big & (T2.train == tr) & T2.key.isin(keys)]
                rows.append(dict(A=A, P=P, V=V, RR=RR, warn=W, side=side, train=tr, n=len(d), pd=len(d) / nd[tr], prec=(d.hit2 >= 0).mean(),
                                 rec=TT.tid.isin(d.hit2).mean(), win=(d.win == 1).mean(), lose=(d.win == -1).mean(), r15=d.r15.mean(), r30=d.r30.mean()))
        print(A, P, V, RR, W, flush=True)
    pd.DataFrame(rows).to_csv("out/effort_grid.csv", index=False, encoding="utf-8-sig")
