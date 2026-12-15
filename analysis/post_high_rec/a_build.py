"""A 層：熱門池 1 分K（analysis/intraday_ls/cache/grid/HOT_*.npz）每個檔日
→ 盤中最高點之後最大跌幅（DD）、高點到收盤（HC）、代用放空交易（S1）＋ 前一天以前的日線/籌碼特徵 → cache/a.pkl"""
import os, sys, glob, json, sqlite3, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, ROOT)
GRID = os.path.join(ROOT, "analysis", "intraday_ls", "cache", "grid")
con = sqlite3.connect(os.path.join(ROOT, "data", "stocks.db"))

# ---------- 1. 盤中結果 ----------
rows = []
for f in sorted(glob.glob(os.path.join(GRID, "HOT_*.npz"))):
    code = os.path.basename(f)[4:-4]
    z = np.load(f, allow_pickle=True); G = z["g"]; M = z["meta"]
    for i, ds in enumerate(z["dates"]):
        o, h, l, c, v = G[i]; pc, lim = M[i, 0], M[i, 1]
        H = h.max(); mH = int(np.argmax(h))                          # 第一次到最高的那分鐘
        after = l[mH + 1:] if mH < 269 else l[269:]
        lowA = min(after.min(), c[-1]) if len(after) else c[-1]
        lb = l[:mH + 1].min()                                          # 高點前最低
        tp = (h + l + c) / 3; cv = np.cumsum(v); vw = np.cumsum(tp * v)
        vwH = vw[mH] / cv[mH] if cv[mH] > 0 else np.nan
        # 代用放空 S1：跑出來的最高 ≥ max(昨收,開盤)×1.03 後，收盤價回落到最高 −1% → 下一分開盤空，收盤補
        run = np.maximum.accumulate(h); base = max(pc, o[0])
        lowrun = np.minimum.accumulate(l)
        def sim(tag, back, need=1.03):
            # 跑出來的最高 ≥ max(昨收,開盤)×need 後，收盤價回落到最高 −back → 下一分開盤空，收盤補；碰過漲停的不做
            for m in range(10, 240):
                if run[m] >= base * need and c[m] <= run[m] * (1 - back) and run[m] < lim * 0.999:
                    e = o[m + 1]; lo2 = l[m + 1:].min(); hi2 = h[m + 1:].max()
                    lb2 = l[:int(np.argmax(h[:m + 1])) + 1].min()
                    return {tag: 1, tag + "m": m, tag + "e": e, tag + "r": (e - c[-1]) / e * 100, tag + "mfe": (e - lo2) / e * 100,
                            tag + "mae": (hi2 - e) / e * 100, tag + "newhi": float(hi2 > run[m]), tag + "run": (run[m] / pc - 1) * 100,
                            tag + "push": (run[m] / lb2 - 1) * 100, tag + "vwd": (run[m] / (vw[m] / cv[m]) - 1) * 100 if cv[m] > 0 else np.nan,
                            tag + "vol": cv[m], tag + "r60": (e - c[min(m + 61, 269)]) / e * 100}
            return {tag: 0}
        s1 = {**sim("s1", 0.01), **sim("s2", 0.02), **sim("s3", 0.01, 1.05)}
        rows.append(dict(code=code, date=ds, pc=pc, lim=lim, O=o[0], H=H, L=l.min(), C=c[-1], mH=mH,
                         hi=(H / pc - 1) * 100, gap=(o[0] / pc - 1) * 100, DD=(H - lowA) / H * 100, HC=(H - c[-1]) / H * 100,
                         push=(H / lb - 1) * 100, vwd=(H / vwH - 1) * 100 if vwH == vwH else np.nan,
                         vH=cv[mH], vday=cv[-1], luH=H >= lim * 0.999, luC=c[-1] >= lim * 0.999, **s1))
A = pd.DataFrame(rows)
print("檔日", len(A), A.date.min(), A.date.max(), flush=True)

# ---------- 2. 日線特徵（dfeat.py） ----------
import dfeat
P = dfeat.build(sorted(A.code.unique()))
A = A.merge(P, on=["code", "date"], how="left")
# 大盤
tx = pd.read_sql("select date,open,close from taiex_k order by date", con)
tx["tx_r1"] = (tx.close.pct_change() * 100).shift(); tx["tx_gap"] = (tx.open / tx.close.shift() - 1) * 100
tx["tx_oc"] = (tx.close / tx.open - 1) * 100; tx["tx_b20"] = (tx.close / tx.close.rolling(20).mean() - 1).shift() * 100
A = A.merge(tx[["date", "tx_r1", "tx_gap", "tx_oc", "tx_b20"]], on="date", how="left")
sox = pd.read_sql("select date,close from us_idx where sym='^SOX' order by date", con)
sox["sox"] = sox.close.pct_change() * 100; sox["dt"] = pd.to_datetime(sox.date)
A["dt"] = pd.to_datetime(A.date)
A = pd.merge_asof(A.sort_values("dt"), sox[["dt", "sox"]], on="dt", allow_exact_matches=False).sort_values(["code", "date"])
# 股性：這檔之前 60 天內「有拉 ≥3%」日子的平均 DD（不含今天）
A["rally"] = A.hi >= 3
A["_x"] = np.where(A.rally, A.DD, np.nan)
A["fade"] = A.groupby("code")._x.transform(lambda s: s.shift().rolling(60, min_periods=8).mean())
A["_b"] = np.where(A.rally, (A.DD >= 4).astype(float), np.nan)
A["fadebig"] = A.groupby("code")._b.transform(lambda s: s.shift().rolling(60, min_periods=8).mean())
A = A.drop(columns=["_x", "_b"])
A.to_pickle(os.path.join(HERE, "cache", "a.pkl"))
print(A.shape, A.rally.mean(), A[A.rally].DD.describe().round(2).to_dict())
