"""五檔當燈號的加條件：燈亮那一刻的五檔（買賣比、委賣/委買總量、最大一檔、最近 1 分鐘有沒有牆被吃掉/撤掉）"""
import pickle, numpy as np, pandas as pd
from lab import HERE
R, alerts, tier = pickle.load(open(HERE + "/cache/final.pkl", "rb"))
B = pickle.load(open(HERE + "/cache/bookgrid.pkl", "rb"))
PE = pd.read_csv(HERE + "/out/book_pull_eat.csv", dtype={"day": str, "code": str})
PE["key"] = PE.day + PE.code
g = {k: v for k, v in B.groupby("key")}
gp = {k: v for k, v in PE.groupby("key")}
out = []
for (name, side), A in alerts.items():
    if not name.startswith("★"): continue
    feats = []
    for _, a in A.iterrows():
        df = g.get(a.key)
        if df is None: feats.append({}); continue
        j = np.searchsorted(df.t.values, a.t - 5, side="right") - 1
        j0 = np.searchsorted(df.t.values, a.t - 65, side="right") - 1
        if j < 0: feats.append({}); continue
        r = df.iloc[j]; r0 = df.iloc[max(j0, 0)]
        pe = gp.get(a.key)
        rec = dict(imb=r.imb, asum=r.asum, bsum=r.bsum, amax=r.amax, bmax=r.bmax, d_imb=r.imb - r0.imb, d_asum=r.asum - r0.asum, d_bsum=r.bsum - r0.bsum)
        for sd in ("ask", "bid"):
            for kd in ("吃掉", "撤掉"):
                rec[f"{sd}{kd}"] = int(pe is not None and ((pe.side == sd) & (pe.kind == kd) & (pe.t <= a.t) & (pe.t > a.t - 90)).any())
        feats.append(rec)
    F = pd.concat([A.reset_index(drop=True), pd.DataFrame(feats)], axis=1)
    F["y"] = (F.hit >= 0).astype(int)
    print("==", name, len(F), "精準", F.y.mean().round(3))
    for c in ["imb", "d_imb", "asum", "bsum", "d_asum", "d_bsum", "amax", "bmax"]:
        qs = pd.qcut(F[c], 4, duplicates="drop")
        gg = F.groupby(qs, observed=True).agg(n=("y", "size"), prec=("y", "mean"), prec_tr=("y", lambda s: F.loc[s.index][F.loc[s.index].train].y.mean()), prec_te=("y", lambda s: F.loc[s.index][~F.loc[s.index].train].y.mean()), r5=("r5", "mean"))
        print(c, " | ".join(f"{i.left:.2f}~{i.right:.2f}: {x.prec:.2f}({x.prec_tr:.2f}/{x.prec_te:.2f}) r5 {x.r5:+.2f}" for i, x in gg.iterrows()))
    for c in ["ask吃掉", "ask撤掉", "bid吃掉", "bid撤掉"]:
        gg = F.groupby(c).agg(n=("y", "size"), prec=("y", "mean"), r5=("r5", "mean"))
        print(c, gg.round(3).to_dict("index"))
    out.append(F.assign(rule=name))
pickle.dump(pd.concat(out), open(HERE + "/cache/alerts_book.pkl", "wb"))
