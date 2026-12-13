"""8 種竭盡模式用同一套評分比較（燈號直接用 static/daytrade.js 算，跟畫面一樣）。
精準A = 燈在 1% 轉折 ±3 分內、價差 ≤ max(0.5%, 2 檔)（第一份 PDF 的算法）
精準B = 燈在 2% 大轉折（前後都 ≥2%）±5 分內、價差 ≤ max(0.6%, 2 檔)（第二批用的；K 棒模式收盤才亮，所以放寬到 5 分）
抓到 = 2% 大轉折有幾成被燈抓到；勝 = 亮燈後 30 分內先往燈的方向走 1%（先反向 0.5% 算輸），亂走約 33%
報酬 = 亮燈後 5／15 分往燈的方向走幾 %（買盤竭盡 = 往下為正）"""
import json, pickle, sys, numpy as np, pandas as pd
from lab import tick
from strong_lab import T2
SP = "C:/Users/willy/AppData/Local/Temp/claude/s/760221986407/scratchpad"
E, T, I = pickle.load(open("cache/lab.pkl", "rb"))
data = pickle.load(open("../daytrade_exhaust/cache/ticks.pkl", "rb"))
A = pd.DataFrame(json.load(open(SP + "/allalerts.json")), columns=["key", "mode", "kind", "side", "t", "p"])
T2b = T2[T2.big & T2.key.isin(I.key)]
rows = []
for r in I.itertuples():
    tk = np.array([x[:2] for x in data[(r.day, r.code)]["ticks"]], float); ts, px = tk[:, 0], tk[:, 1]
    a = A[A.key == r.key]
    T1 = T[T.key == r.key]; TB = T2b[T2b.key == r.key]
    for x in a.itertuples():
        j = np.searchsorted(ts, x.t, side="right") - 1
        if j < 0: continue
        p0 = px[j]; sg = -1 if x.side == "o" else 1   # 買盤竭盡 → 往下
        tol = max(p0 * 0.005, 2 * tick(p0)); tol2 = max(p0 * 0.006, 2 * tick(p0))
        k1 = T1[(T1.kind == ("H" if x.side == "o" else "L")) & (abs(T1.t - x.t) <= 180) & (abs(T1.p - p0) <= tol)]
        k2 = TB[(TB.kind == ("H" if x.side == "o" else "L")) & (abs(TB.t - x.t) <= 300) & (abs(TB.p - p0) <= tol2)]
        seg = px[j + 1:np.searchsorted(ts, x.t + 1800, side="right")] * sg; base = p0 * sg
        u = seg >= base + p0 * 0.01; d = seg <= base - p0 * 0.005
        iu = np.argmax(u) if u.any() else 10**9; idn = np.argmax(d) if d.any() else 10**9
        def ret(w):
            k = np.searchsorted(ts, x.t + w, side="right") - 1; return (px[k] / p0 - 1) * 100 * sg
        rows.append(dict(key=r.key, train=r.day <= "20261113", mode=x.mode, kind=x.kind, side=x.side, hitA=len(k1) > 0,
                         hitB=int(k2.tid.iloc[0]) if len(k2) else -1, win=1 if iu < idn else -1 if idn < iu else 0, r5=ret(300), r15=ret(900)))
R = pd.DataFrame(rows); R.to_pickle("cache/cmp_modes.pkl")
nd = {True: I[I.day <= "20261113"].key.nunique(), False: I[I.day > "20261113"].key.nunique()}
NM = dict(now="現行", bal="平衡", strict="嚴格", xg="小哥式", bals="平衡・強", xgs="小哥式・強", eff="量價背離", conf="量縮確認")
out = []
for (mode, side, part), g in R[R.kind == "exh"].groupby(["mode", "side", "train"]):
    TT = T2b[(T2b.kind == ("H" if side == "o" else "L")) & (T2b.train == part)]
    out.append(dict(模式=NM[mode], 方向="買盤竭盡" if side == "o" else "賣盤竭盡", 段="前段" if part else "後段",
                    每檔每天=len(g) / nd[part], 精準A=g.hitA.mean(), 精準B=(g.hitB >= 0).mean(), 抓到大轉折=TT.tid.isin(g.hitB).mean(),
                    勝=(g.win == 1).mean(), 輸=(g.win == -1).mean(), 報酬5分=g.r5.mean(), 報酬15分=g.r15.mean(), n=len(g)))
O = pd.DataFrame(out); O["k"] = O.模式.map({v: i for i, v in enumerate(NM.values())})
O = O.sort_values(["方向", "段", "k"]).drop(columns="k")
O.to_csv("out/cmp_modes.csv", index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250)
print(O.round(3).to_string(index=False))
print("大轉折數", T2b.groupby(["kind", "train"]).size().to_dict(), "檔日", nd)
