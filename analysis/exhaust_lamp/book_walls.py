"""異常大掛單（牆）事件：委賣/委買某一檔位 ≥ 今天每檔位中位數 × X 倍，第一次出現（同價位 5 分鐘內不重算）。
之後 3 分鐘：被吃掉（成交價打到牆價）／撤掉（價格沒到、牆不見）／還在。之後 5、10 分鐘報酬、先漲1%或先跌1%。
另外：牆被吃掉那一刻當進場點，看之後走勢（突破續漲？）"""
import os, pickle
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
B = pickle.load(open(os.path.join(HERE, "cache", "bookgrid.pkl"), "rb"))
book = pickle.load(open(os.path.join(HERE, "cache", "book.pkl"), "rb"))
rows = []
for key, df in B.groupby("key"):
    day, code = df.day.iloc[0], df.code.iloc[0]
    bt, bp, bq, ap, aq = book[(day, code)]
    t = df.t.values; P = df.px.values; med = df.med.iloc[0]
    jb = np.searchsorted(bt, t + 5, side="left") - 1
    for side in ("ask", "bid"):
        QP, QQ = (ap, aq) if side == "ask" else (bp, bq)
        last = {}
        for a in range(len(t)):
            if (t[a] % 86400) < 9 * 3600 + 180: continue
            q = QQ[jb[a]]; pp = QP[jb[a]]
            for lev in range(5):
                x = q[lev] / med
                for X in (5, 10, 20):
                    pass
                if x < 5: continue
                wp = pp[lev]
                if wp <= 0 or (wp in last and t[a] - last[wp] < 300):
                    last[wp] = t[a]; continue
                last[wp] = t[a]
                # 之後 3 分鐘
                b = np.searchsorted(t, t[a] + 180, side="right")
                seg = P[a + 1:b]
                eaten = (seg >= wp).any() if side == "ask" else (seg <= wp).any()
                # 牆還在不在（3 分鐘後那一格同價位掛單量）
                jb3 = jb[min(b - 1, len(t) - 1)]
                still = 0.0
                for l2 in range(5):
                    if QP[jb3][l2] == wp: still = QQ[jb3][l2] / med
                fate = "被吃掉" if eaten else ("還在" if still >= x * 0.5 else "撤掉/變小")
                k5 = np.searchsorted(t, t[a] + 300, side="right") - 1; k10 = np.searchsorted(t, t[a] + 600, side="right") - 1
                seg2 = P[a + 1:a + 361]
                iu = np.argmax(seg2 >= P[a] * 1.01) if (seg2 >= P[a] * 1.01).any() else 9999
                idn = np.argmax(seg2 <= P[a] * 0.99) if (seg2 <= P[a] * 0.99).any() else 9999
                r = dict(key=key, day=day, code=code, name=df.name.iloc[0], side=side, t=t[a], px=P[a], wp=wp, lev=lev, x=x,
                         dist_t=abs(wp - P[a]), fate=fate, f5=(P[k5] - P[a]) / P[a] * 100, f10=(P[k10] - P[a]) / P[a] * 100,
                         first1=1 if iu < idn else -1 if idn < iu else 0)
                if eaten:   # 被吃掉那一刻之後
                    e = a + 1 + int(np.argmax(seg >= wp) if side == "ask" else np.argmax(seg <= wp))
                    k5e = np.searchsorted(t, t[e] + 300, side="right") - 1
                    r["after_eat5"] = (P[k5e] - P[e]) / P[e] * 100
                    seg3 = P[e + 1:e + 361]
                    iu = np.argmax(seg3 >= P[e] * 1.01) if (seg3 >= P[e] * 1.01).any() else 9999
                    idn = np.argmax(seg3 <= P[e] * 0.99) if (seg3 <= P[e] * 0.99).any() else 9999
                    r["after_eat_first1"] = 1 if iu < idn else -1 if idn < iu else 0
                rows.append(r)
W = pd.DataFrame(rows)
W["train"] = W.day <= "20261113"
W.to_csv(os.path.join(HERE, "out", "book_walls.csv"), index=False, encoding="utf-8-sig")
pickle.dump(W, open(os.path.join(HERE, "cache", "walls.pkl"), "wb"))
pd.set_option("display.width", 250)
agg = lambda g: pd.Series(dict(n=len(g), f5=g.f5.mean(), f10=g.f10.mean(), up1=(g.first1 == 1).mean(), dn1=(g.first1 == -1).mean(),
                                f10_tr=g[g.train].f10.mean(), f10_te=g[~g.train].f10.mean(), eat5=g.after_eat5.mean() if "after_eat5" in g else np.nan,
                                eat_up1=(g.after_eat_first1 == 1).mean(), eat_dn1=(g.after_eat_first1 == -1).mean()))
W["xb"] = pd.cut(W.x, [5, 10, 20, 1e9])
print(W.groupby(["side", "xb", "fate"], observed=True).apply(agg).round(3).to_string())
print(W.groupby(["side", "xb"], observed=True).apply(agg).round(3).to_string())
