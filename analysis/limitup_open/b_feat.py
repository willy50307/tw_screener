"""B 部分（錄影，逐筆＋五檔）：每個檔日 開盤後前 3 分、前 5 分 的特徵。
外盤＝成交價>=當時賣價，內盤＝成交價<=買價；開盤第一筆是集合競價。掛單量都用「這個視窗內五檔每一檔掛單的中位數」當單位（不偷看之後）。"""
import os, sys, pickle, sqlite3, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "exhaust_lamp"))
from lab import tick
T = pickle.load(open(os.path.join(HERE, "cache", "ticks.pkl"), "rb")); BK = pickle.load(open(os.path.join(HERE, "cache", "book.pkl"), "rb"))
D = pd.read_pickle(os.path.join(HERE, "cache", "days.pkl"))
con = sqlite3.connect(os.path.join(HERE, "..", "..", "data", "stocks.db"))
P = pd.read_sql("select code, date, close, volume from prices where date >= '2026-09-01'", con).sort_values(["code", "date"])
P["pv5"] = P.groupby("code").volume.transform(lambda s: s.shift(1).rolling(5).mean()) / 1000   # 張
P["pr"] = P.groupby("code").close.transform(lambda s: s.pct_change()) * 100; P["prev_r"] = P.groupby("code").pr.shift(1)
P["day"] = P.date.str.replace("-", ""); P = P.set_index(["day", "code"])
rows = []
for r in D.itertuples():
    if r.n < 500 or r.first != r.first or r.first - 9 * 3600 > 60: continue
    tk = np.array([t[:5] for t in T[(r.day, r.code)]["ticks"]], float)
    s = tk[:, 0] - r.d0; p, q, b, a = tk[:, 1], tk[:, 2], tk[:, 3], tk[:, 4]
    m = s >= 9 * 3600; s, p, q, b, a = s[m], p[m], q[m], b[m], a[m]
    o = p[0]; o_q = q[0]
    pv5 = P.loc[(r.day, r.code)].pv5 if (r.day, r.code) in P.index else np.nan
    prev_r = P.loc[(r.day, r.code)].prev_r if (r.day, r.code) in P.index else np.nan
    bk = BK.get((r.day, r.code))
    x = dict(day=r.day, code=r.code, name=r.name, gap=r.gap, hi=r.hi, close=r.close, touch=r.touch, close_lim=r.close_lim,
             t_touch=(r.t_touch - 9 * 3600) / 60 if r.touch else np.nan, lim=r.lim, ref=r.ref, open=o, prev_r=prev_r,
             auc_x=o_q / pv5 * 100 if pv5 == pv5 else np.nan, book0=r.book0)
    for w in (3, 5, 10):
        e = 9 * 3600 + 60 * w; mm = (s < e)
        pp, qq, bb, aa = p[mm], q[mm], b[mm], a[mm]
        ov = qq[(aa > 0) & (pp >= aa)].sum(); iv = qq[(bb > 0) & (pp <= bb)].sum()
        x[f"r{w}"] = (pp[-1] / o - 1) * 100; x[f"hi{w}"] = (pp.max() / o - 1) * 100; x[f"lo{w}"] = (pp.min() / o - 1) * 100
        x[f"of{w}"] = ov / max(ov + iv, 1); x[f"v{w}"] = qq[1:].sum() / pv5 * 100 if pv5 == pv5 else np.nan
        x[f"vwap{w}"] = ((pp[-1] / ((pp * qq).sum() / qq.sum())) - 1) * 100
        x[f"nt{w}"] = len(pp) / (60 * w)
        if bk is None: continue
        bt = bk[0] - r.d0; mb = (bt >= 9 * 3600) & (bt < e)
        BP, BQ, AP, AQ = bk[1][mb], bk[2][mb], bk[3][mb], bk[4][mb]
        ok = (BP[:, 0] > 0) & (AP[:, 0] > BP[:, 0])
        x[f"bk_n{w}"] = int(ok.sum())
        if ok.sum() < 5: continue
        BP, BQ, AP, AQ = BP[ok], BQ[ok], AP[ok], AQ[ok]
        med = max(np.median(np.concatenate([BQ.ravel(), AQ.ravel()])), 1)
        sb, sa = BQ.sum(1), AQ.sum(1)
        x[f"imb{w}"] = np.mean((sb - sa) / (sb + sa))
        x[f"sb{w}"] = np.mean(sb) / med; x[f"sa{w}"] = np.mean(sa) / med
        x[f"b1{w}"] = np.mean(BQ[:, 0]) / med; x[f"a1{w}"] = np.mean(AQ[:, 0]) / med
        n3 = max(len(sb) // 3, 1)
        x[f"sa_tr{w}"] = np.mean(sa[-n3:]) / max(np.mean(sa[:n3]), 1); x[f"sb_tr{w}"] = np.mean(sb[-n3:]) / max(np.mean(sb[:n3]), 1)
        x[f"awall{w}"] = np.mean(AQ.max(1) >= 5 * med); x[f"bwall{w}"] = np.mean(BQ.max(1) >= 5 * med)
        # 委賣大單被吃過：曾出現 ≥5 倍 的委賣價位，之後成交價 >= 該價
        eaten = 0; walls = 0; seen = set()
        for i in range(len(AQ)):
            for k in range(5):
                if AQ[i, k] >= 5 * med and AP[i, k] not in seen:
                    seen.add(AP[i, k]); walls += 1
                    if (pp[(s[mm] >= bk[0][mb][ok][i] - r.d0)] >= AP[i, k]).any(): eaten += 1
        x[f"awall_n{w}"] = walls; x[f"awall_eat{w}"] = eaten
        # 委買大單
        x[f"bwall_n{w}"] = len({BP[i, k] for i in range(len(BQ)) for k in range(5) if BQ[i, k] >= 5 * med})
        x[f"spread{w}"] = np.median(np.round((AP[:, 0] - BP[:, 0]) / np.vectorize(lambda v: tick(v))(AP[:, 0])))
        # 大筆成交（>= 5 倍掛單中位數）外盤 vs 內盤
        big = qq[1:] >= 5 * med; obig = big & ((aa[1:] > 0) & (pp[1:] >= aa[1:])); ibig = big & ((bb[1:] > 0) & (pp[1:] <= bb[1:]))
        x[f"bigo{w}"] = int(obig.sum()); x[f"bigi{w}"] = int(ibig.sum())
    rows.append(x)
X = pd.DataFrame(rows); X.to_pickle(os.path.join(HERE, "cache", "b_feat.pkl"))
print(len(X), X.touch.sum(), (X.gap >= 9.4).sum())
