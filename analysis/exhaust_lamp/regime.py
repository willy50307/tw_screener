"""買盤竭盡在不同盤勢下準不準（11 個模式，燈號用 daytrade.js 算）：
A 開盤價以上且均價線以上 / B 開盤價以下 / C 均價線以下 / D 這檔開盤 15 分內先跌 >=1% 的日子 / E 弱勢開盤日（錄影裡多數股票 09:30 低於開盤）
評分跟 cmp_modes.py 一樣；另外算「之後 15 分再創高 0.5%（繼續拉）」。基準 = 同情境隨便挑時間放空。"""
import json, pickle, numpy as np, pandas as pd
from lab import tick
from strong_lab import T2
SP = "C:/Users/willy/AppData/Local/Temp/claude/s/760221986407/scratchpad"
E, T, I = pickle.load(open("cache/lab.pkl", "rb"))
data = pickle.load(open("../daytrade_exhaust/cache/ticks.pkl", "rb"))
A = pd.DataFrame(json.load(open(SP + "/allalerts.json")) + json.load(open(SP + "/tieralerts.json")), columns=["key", "mode", "kind", "side", "t", "p"])
A = A[(A.kind == "exh") & (A.side == "o")]
T2b = T2[T2.big & T2.key.isin(I.key)]
info, rows, base = {}, [], []
for r in I.itertuples():
    tk = np.array([x[:3] for x in data[(r.day, r.code)]["ticks"]], float); ts, px, q = tk[:, 0], tk[:, 1], tk[:, 2]
    d0 = ts[0] - ts[0] % 86400; op = px[0]
    vw = np.cumsum(px * q) / np.maximum(np.cumsum(q), 1)
    lo15 = px[ts <= d0 + 9 * 3600 + 900].min(); p930 = px[np.searchsorted(ts, d0 + 9 * 3600 + 1800, side="right") - 1]
    info[r.key] = dict(day=r.day, down15=(lo15 / op - 1) * 100 <= -1, r930=(p930 / op - 1) * 100)
    T1 = T[T.key == r.key]; TB = T2b[T2b.key == r.key]
    def ev(t, p0=None):
        j = np.searchsorted(ts, t, side="right") - 1
        if j < 0: return None
        p0 = px[j]; ref = r.ref
        seg = px[j + 1:np.searchsorted(ts, t + 1800, side="right")]
        dn = (p0 - seg) / ref * 100; up = (seg - p0) / ref * 100
        iu = np.argmax(dn >= 1) if (dn >= 1).any() else 10**9; idn = np.argmax(up >= 0.5) if (up >= 0.5).any() else 10**9
        k15 = np.searchsorted(ts, t + 900, side="right") - 1
        hi10 = px[min(j, np.searchsorted(ts, t - 600)):j + 1].max(); s15 = px[j + 1:k15 + 1]
        return dict(p0=p0, above_open=p0 >= op, above_vw=p0 >= vw[j], win=1 if iu < idn else -1 if idn < iu else 0,
                    r15=-(px[k15] / p0 - 1) * 100, cont=bool(len(s15) and s15.max() >= hi10 + ref * 0.005), j=j)
    for x in A[A.key == r.key].itertuples():
        e = ev(x.t)
        if e is None: continue
        tol = max(e["p0"] * 0.005, 2 * tick(e["p0"])); tol2 = max(e["p0"] * 0.006, 2 * tick(e["p0"]))
        e["hitA"] = bool(((T1.kind == "H") & (abs(T1.t - x.t) <= 180) & (abs(T1.p - e["p0"]) <= tol)).any())
        e["hitB"] = bool(((TB.kind == "H") & (abs(TB.t - x.t) <= 300) & (abs(TB.p - e["p0"]) <= tol2)).any())
        e.update(key=r.key, mode=x.mode, t=x.t); rows.append(e)
    for t in np.arange(d0 + 9 * 3600 + 300, d0 + 13 * 3600, 120):
        e = ev(t); e.update(key=r.key, mode="基準：隨便放空", t=t, hitA=np.nan, hitB=np.nan); base.append(e)
R = pd.DataFrame(rows + base)
IN = pd.DataFrame(info).T
dayweak = IN.groupby("day").r930.median(); print("每天錄影股票 09:30 相對開盤 中位數 %"); print(dayweak.round(2).to_string())
IN["weakday"] = IN.day.map(dayweak < -0.5)
R = R.join(IN[["day", "down15", "weakday"]], on="key")
R["train"] = R.day <= "20261113"
R.to_pickle("cache/regime.pkl")
NM = dict(now="現行", bal="平衡", strict="嚴格", xg="小哥式", bals="平衡・強", xgs="小哥式・強", eff="量價背離", conf="量縮確認",
          balt="平衡・分級", strictt="嚴格・分級", xgt="小哥式・分級")
NM["基準：隨便放空"] = "基準：隨便放空"
SIT = {"A 開盤上＋均價上": R.above_open & R.above_vw, "B 開盤價以下": ~R.above_open, "C 均價線以下": ~R.above_vw,
       "D 開盤15分先跌1%的股": R.down15, "E 弱勢開盤日": R.weakday, "12/11 那天": R.day == "20261211", "全部": R.day.notna()}
nd = len(I)
out = []
for sn, m in SIT.items():
    for mode, g in R[m].groupby("mode"):
        out.append(dict(情境=sn, 模式=NM[mode], n=len(g), 精準A=g.hitA.mean(), 精準B=g.hitB.mean(), 勝=(g.win == 1).mean(), 輸=(g.win == -1).mean(),
                        繼續拉=g.cont.mean(), 報酬15=g.r15.mean(), 前段勝=(g[g.train].win == 1).mean(), 後段勝=(g[~g.train].win == 1).mean(),
                        前段r15=g[g.train].r15.mean(), 後段r15=g[~g.train].r15.mean()))
O = pd.DataFrame(out); O["k"] = O.模式.map({v: i for i, v in enumerate(NM.values())}); O = O.sort_values(["情境", "k"]).drop(columns="k")
O.to_csv("out/regime_modes.csv", index=False, encoding="utf-8-sig")
pd.set_option("display.width", 260); print(O.round(2).to_string(index=False))
