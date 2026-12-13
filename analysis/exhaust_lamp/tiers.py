"""買盤 休息／轉弱／竭盡 分級（willy 12/14）：
同一波裡第幾次跳燈（中間回檔 ≥ R% 或隔 60 分鐘就重算）、亮燈當下有沒有量價背離（最近 5 分鐘量比前面推升段大、漲幅卻比較小）、
附近有沒有量價背離燈。每個燈算特徵＋結果，存 cache/tiers.pkl。"""
import json, pickle, sys, numpy as np, pandas as pd
from lab import tick
from strong_lab import T2
from confirm import bars
SP = "C:/Users/willy/AppData/Local/Temp/claude/s/760221986407/scratchpad"
E, T, I = pickle.load(open("cache/lab.pkl", "rb"))
data = pickle.load(open("../daytrade_exhaust/cache/ticks.pkl", "rb"))
A = pd.DataFrame(json.load(open(SP + "/allalerts.json")), columns=["key", "mode", "kind", "side", "t", "p"])
A = A[A.kind == "exh"]
T2b = T2[T2.big & T2.key.isin(I.key)]
RS = (1.0, 1.5, 2.0)
rows = []
for r in I.itertuples():
    tk = np.array([x[:3] for x in data[(r.day, r.code)]["ticks"]], float); ts, px = tk[:, 0], tk[:, 1]
    g = bars(r.day, r.code); mi = g.index.values; h, l, c, v = g.h.values, g.l.values, g.c.values, g.v.values; ref = r.ref
    TB = T2b[T2b.key == r.key]
    eff = A[(A.key == r.key) & (A["mode"] == "eff")]
    for mode in ("bal", "strict", "xg", "bals", "xgs"):
        for side in "oi":
            a = A[(A.key == r.key) & (A["mode"] == mode) & (A.side == side)].sort_values("t")
            sg = 1 if side == "o" else -1          # 推的方向（買盤 = 往上）
            st = {R: dict(k=0, ext=None, tprev=None) for R in RS}
            for x in a.itertuples():
                m = int(x.t // 60) - 1               # 走完的最後一分鐘
                im = np.searchsorted(mi, m, side="right") - 1
                if im < 5: continue
                j = np.searchsorted(ts, x.t, side="right") - 1; p0 = px[j]
                d = dict(key=r.key, train=r.day <= "20261113", mode=mode, side=side, t=x.t, p=p0)
                # 第幾次（不同回檔門檻）
                for R in RS:
                    s = st[R]
                    if s["tprev"] is None or x.t - s["tprev"] > 3600: s["k"] = 0; s["ext"] = None
                    else:
                        a0 = np.searchsorted(mi, int(s["tprev"] // 60)); seg_h, seg_l = h[a0:im + 1], l[a0:im + 1]
                        if a0 > im: pull = 0
                        elif sg == 1: pull = (max(s["ext"], seg_h.max()) - seg_l.min()) / ref * 100
                        else: pull = (seg_h.max() - min(s["ext"], seg_l.min())) / ref * 100
                        if pull >= R: s["k"] = 0; s["ext"] = None
                    s["k"] += 1
                    cur_ext = h[max(0, im - 4):im + 1].max() if sg == 1 else l[max(0, im - 4):im + 1].min()
                    s["ext"] = cur_ext if s["ext"] is None else (max(s["ext"], cur_ext) if sg == 1 else min(s["ext"], cur_ext))
                    s["tprev"] = x.t
                    d[f"k{R}"] = s["k"]
                # 波段（過去 45 分）與推升段的量價效率
                j0 = max(0, im - 45)
                if sg == 1: a_ = j0 + int(np.argmin(l[j0:im + 1])); leg = (h[a_:im + 1].max() - l[a_]) / ref * 100
                else: a_ = j0 + int(np.argmax(h[j0:im + 1])); leg = (h[a_] - l[a_:im + 1].min()) / ref * 100
                d["leg"] = leg
                cs = pd.Series(c); vs = pd.Series(v)
                g5 = ((cs - cs.shift(5)) / ref * 100 * sg).values; v5 = vs.rolling(5).sum().values
                win = np.arange(max(a_ + 5, 5), im - 4)            # 波段裡、在最近 5 分鐘之前的 5 分鐘窗
                pw = win[g5[win] >= 0.5] if len(win) else win
                d["npw"] = len(pw)
                if len(pw):
                    PV, PC = v5[pw].mean(), g5[pw].mean()
                    d["vr"] = v5[im] / PV if PV > 0 else np.nan; d["cr"] = g5[im] / PC
                else: d["vr"] = d["cr"] = np.nan
                d["div"] = bool(len(pw) and d["vr"] >= 1.0 and d["cr"] <= 0.5)
                d["div_soft"] = bool(len(pw) and d["vr"] >= 0.7 and d["cr"] <= 0.5)
                e = eff[(eff.side == side)]
                d["eff_before"] = bool(((e.t <= x.t) & (e.t >= x.t - 600)).any())
                d["eff_after"] = bool(((e.t > x.t) & (e.t <= x.t + 300)).any())   # 之後 5 分內量價背離燈（升級用，事後才知道）
                # 結果
                seg = px[j + 1:np.searchsorted(ts, x.t + 1800, side="right")]
                dn = -sg * (seg - p0) / ref * 100; up = sg * (seg - p0) / ref * 100
                iu = np.argmax(dn >= 1) if (dn >= 1).any() else 10**9; idn = np.argmax(up >= 0.5) if (up >= 0.5).any() else 10**9
                d["win"] = 1 if iu < idn else -1 if idn < iu else 0
                k15 = np.searchsorted(ts, x.t + 900, side="right") - 1; d["r15"] = -sg * (px[k15] / p0 - 1) * 100
                seg15 = px[j + 1:k15 + 1]
                ext_now = h[max(0, im - 10):im + 1].max() if sg == 1 else l[max(0, im - 10):im + 1].min()
                d["cont"] = bool(len(seg15) and ((seg15.max() >= ext_now + ref * 0.005) if sg == 1 else (seg15.min() <= ext_now - ref * 0.005)))
                kk = TB[(TB.kind == ("H" if side == "o" else "L")) & (abs(TB.t - x.t) <= 300) & (abs(TB.p - p0) <= max(p0 * 0.006, 2 * tick(p0)))]
                d["hit2"] = int(kk.tid.iloc[0]) if len(kk) else -1
                rows.append(d)
    print(r.key, len(rows), flush=True)
pd.DataFrame(rows).to_pickle("cache/tiers.pkl")
