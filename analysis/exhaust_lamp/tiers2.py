"""三級分類（從事件發生那一刻算結果）：
  竭盡 = 基本模式的燈 和 量價背離燈 在 W 分鐘內都亮過（在晚亮的那一刻跳）
  轉弱 = 其他基本燈裡，波段已推 ≥2% 且推 ≥2 段（= 平衡・強／小哥式・強 的條件）
  休息 = 其他基本燈"""
import json, pickle, numpy as np, pandas as pd
from lab import tick
from strong_lab import T2
from confirm import bars
SP = "C:/Users/willy/AppData/Local/Temp/claude/s/760221986407/scratchpad"
E, T, I = pickle.load(open("cache/lab.pkl", "rb"))
data = pickle.load(open("../daytrade_exhaust/cache/ticks.pkl", "rb"))
A = pd.DataFrame(json.load(open(SP + "/allalerts.json")), columns=["key", "mode", "kind", "side", "t", "p"])
A = A[A.kind == "exh"]
T2b = T2[T2.big & T2.key.isin(I.key)]
STRONG = {"bal": "bals", "xg": "xgs", "strict": None}
rows = []
for r in I.itertuples():
    tk = np.array([x[:2] for x in data[(r.day, r.code)]["ticks"]], float); ts, px = tk[:, 0], tk[:, 1]
    g = bars(r.day, r.code); mi = g.index.values; h, l = g.h.values, g.l.values; ref = r.ref
    TB = T2b[T2b.key == r.key]; a = A[A.key == r.key]
    def outcome(t, side):
        sg = 1 if side == "o" else -1
        j = np.searchsorted(ts, t, side="right") - 1; p0 = px[j]
        seg = px[j + 1:np.searchsorted(ts, t + 1800, side="right")]
        dn = -sg * (seg - p0) / ref * 100; up = sg * (seg - p0) / ref * 100
        iu = np.argmax(dn >= 1) if (dn >= 1).any() else 10**9; idn = np.argmax(up >= 0.5) if (up >= 0.5).any() else 10**9
        k15 = np.searchsorted(ts, t + 900, side="right") - 1
        im = max(0, np.searchsorted(mi, int(t // 60) - 1, side="right") - 1)
        ext = h[max(0, im - 10):im + 1].max() if sg == 1 else l[max(0, im - 10):im + 1].min()
        s15 = px[j + 1:k15 + 1]
        cont = bool(len(s15) and ((s15.max() >= ext + ref * .005) if sg == 1 else (s15.min() <= ext - ref * .005)))
        kk = TB[(TB.kind == ("H" if side == "o" else "L")) & (abs(TB.t - t) <= 300) & (abs(TB.p - p0) <= max(p0 * .006, 2 * tick(p0)))]
        return dict(win=1 if iu < idn else -1 if idn < iu else 0, r15=-sg * (px[k15] / p0 - 1) * 100, cont=cont, hit2=int(kk.tid.iloc[0]) if len(kk) else -1)
    for base in ("bal", "strict", "xg"):
        for side in "oi":
            B = a[(a["mode"] == base) & (a.side == side)].t.values
            F = a[(a["mode"] == "eff") & (a.side == side)].t.values
            S = set(a[(a["mode"] == STRONG[base]) & (a.side == side)].t.values) if STRONG[base] else set()
            for W in (5, 10, 15):
                ev = []
                for f in F:
                    bb = B[(B >= f - W * 60) & (B <= f)]
                    if len(bb): ev.append((f, bb[-1], f))
                for b in B:
                    ff = F[(F >= b - W * 60) & (F < b)]
                    if len(ff): ev.append((b, b, ff[-1]))
                ev = sorted(ev); keep = []; ub = set(); uf = set()   # 每個燈只用一次
                for t, b_, f_ in ev:
                    if (not keep or t - keep[-1] > 300) and b_ not in ub and f_ not in uf: keep.append(t); ub.add(b_); uf.add(f_)
                for t in keep:
                    d = dict(key=r.key, train=r.day <= "20261113", base=base, side=side, W=W, tier="竭盡", t=t); d.update(outcome(t, side)); rows.append(d)
                if W == 10:
                    for b in B:
                        if any(abs(b - k) <= 300 for k in keep): continue
                        tier = "轉弱" if b in S else "休息"
                        d = dict(key=r.key, train=r.day <= "20261113", base=base, side=side, W=0, tier=tier, t=b); d.update(outcome(b, side)); rows.append(d)
            if base == "bal":
                for f in F:
                    d = dict(key=r.key, train=r.day <= "20261113", base="eff", side=side, W=0, tier="量價背離單獨", t=f); d.update(outcome(f, side)); rows.append(d)
    print(r.key, flush=True)
R = pd.DataFrame(rows); R.to_pickle("cache/tiers2.pkl")
nd = {True: I[I.day <= "20261113"].key.nunique(), False: I[I.day > "20261113"].key.nunique()}
f = lambda g: pd.Series({"每檔每天": len(g) / nd[g.train.iloc[0]], "勝": (g.win == 1).mean(), "繼續拉": g.cont.mean(), "r15": g.r15.mean(), "大轉折": (g.hit2 >= 0).mean(), "n": len(g)})
pd.set_option("display.width", 250)
# 表格用 tiers_table.py 印
