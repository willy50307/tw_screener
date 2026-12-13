"""即時看得到的兩個時刻：(1) 牆被吃掉那一刻 (2) 牆被撤掉那一刻（價格還沒到、那價位掛單掉到原本 30% 以下）。從那一刻起算之後走勢。"""
import os, pickle
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
B = pickle.load(open(os.path.join(HERE, "cache", "bookgrid.pkl"), "rb"))
book = pickle.load(open(os.path.join(HERE, "cache", "book.pkl"), "rb"))
W = pickle.load(open(os.path.join(HERE, "cache", "walls.pkl"), "rb"))
g = {k: v for k, v in B.groupby("key")}
base = dict(f5=B.f5.mean(), f10=B.f10.mean(), up1=(B.first1 == 1).mean(), dn1=(B.first1 == -1).mean())
rows = []
for _, w in W.iterrows():
    df = g[w.key]; t = df.t.values; P = df.px.values; med = df.med.iloc[0]
    bt, bp, bq, ap, aq = book[(w.day, w.code)]
    QP, QQ = (ap, aq) if w.side == "ask" else (bp, bq)
    a = np.searchsorted(t, w.t)
    jb = np.searchsorted(bt, t + 5, side="left") - 1
    ev = None
    for b in range(a + 1, min(a + 121, len(t))):   # 10 分鐘內
        if (w.side == "ask" and P[b] >= w.wp) or (w.side == "bid" and P[b] <= w.wp):
            ev = ("吃掉", b); break
        q = 0.0
        for l in range(5):
            if QP[jb[b]][l] == w.wp: q = QQ[jb[b]][l] / med
        if q < w.x * 0.3:
            ev = ("撤掉", b); break
    if ev is None: continue
    kind, b = ev
    def fw(sec):
        k = np.searchsorted(t, t[b] + sec, side="right") - 1
        return (P[k] - P[b]) / P[b] * 100
    seg = P[b + 1:b + 361]
    iu = np.argmax(seg >= P[b] * 1.01) if (seg >= P[b] * 1.01).any() else 9999
    idn = np.argmax(seg <= P[b] * 0.99) if (seg <= P[b] * 0.99).any() else 9999
    rows.append(dict(side=w.side, x=w.x, kind=kind, wait=(t[b] - w.t), f3=fw(180), f5=fw(300), f10=fw(600),
                     first1=1 if iu < idn else -1 if idn < iu else 0, train=w.train, day=w.day, code=w.code, t=t[b]))
R = pd.DataFrame(rows)
R.to_csv(os.path.join(HERE, "out", "book_pull_eat.csv"), index=False, encoding="utf-8-sig")
print("基準", {k: round(v, 3) for k, v in base.items()})
agg = lambda g: pd.Series(dict(n=len(g), f3=g.f3.mean(), f5=g.f5.mean(), f10=g.f10.mean(), up1=(g.first1 == 1).mean(), dn1=(g.first1 == -1).mean(),
                                f5_tr=g[g.train].f5.mean(), f5_te=g[~g.train].f5.mean(), up1_te=(g[~g.train].first1 == 1).mean(), dn1_te=(g[~g.train].first1 == -1).mean()))
pd.set_option("display.width", 250)
R["xb"] = pd.cut(R.x, [5, 10, 1e9])
print(R.groupby(["side", "kind"]).apply(agg).round(3).to_string())
print(R.groupby(["side", "kind", "xb"], observed=True).apply(agg).round(3).to_string())
