"""C 層：當沖神器真實訊號（錄影跑出來的買盤段，創當日新高後被打斷 = 高點竭盡候選）
用 1 分K grid 看：翻轉後到收盤、翻轉後最低；依前一天熱度分數分組。輸出 out/e_events.csv"""
import os, sys, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
from lib import *
G = os.path.join(HERE, "..", "intraday_ls", "cache", "grid")
e = pd.read_csv(os.path.join(HERE, "..", "daytrade_exhaust", "out", "events_all.csv"))
e["date"] = pd.to_datetime(e.day.astype(str)).dt.strftime("%Y-%m-%d"); e["code"] = e.code.astype(str)
e = e[(e.side == "外") & (e.day_ext == 1)].copy()
f = pd.read_pickle(os.path.join(HERE, "cache", "bscore.pkl"))
f = f[["code", "date", "sc", "att", "fi_pct", "mf_pct", "nlimup", "ret", "hi_D", "lock", "pc_D", "lim"]]
cache = {}
def grid(c):
    if c not in cache:
        fs = [x for x in (f"HOT_{c}.npz", f"AI_{c}.npz") if os.path.exists(os.path.join(G, x))]
        cache[c] = np.load(os.path.join(G, fs[0]), allow_pickle=True) if fs else None
    return cache[c]
rows = []
for r in e.itertuples():
    z = grid(r.code)
    if z is None: continue
    w = np.where(z["dates"] == r.date)[0]
    if not len(w): continue
    g = z["g"][w[0]]; H, L, C = g[1], g[2], g[3]
    hh, mm, ss = map(int, r.flip.split(":")); m = min(max(hh * 60 + mm - 540, 0), 268)
    ep = r.entry; close = C[269]
    lo = np.nanmin(L[m + 1:]) if m < 268 else close
    stop = r.hi * 1.01
    hit = np.where(H[m + 1:] >= stop)[0]
    s1 = (ep - stop) / ep * 100 if len(hit) else (ep - close) / ep * 100
    rows.append(dict(date=r.date, code=r.code, name=r.name, flip=r.flip, lit=r.lit, wave=r.wave, entry=ep, seg_hi=r.hi,
                     hold=(ep - close) / ep * 100, maxdrop=(ep - lo) / ep * 100, stop1=s1, r15=r.r15, label=r.label))
x = pd.DataFrame(rows).merge(f, on=["code", "date"], how="left")
x["early"] = x.flip < "10:00:00"
x.to_csv(os.path.join(HERE, "out", "e_events.csv"), index=False, encoding="utf-8-sig")
print(len(x), x.date.nunique(), x.code.nunique())
def summ(d, tag):
    return dict(tag=tag, n=len(d), days=d.date.nunique(), hold=d.hold.mean(), med=d.hold.median(), maxdrop=d.maxdrop.mean(),
                big=(d.maxdrop >= 3).mean() * 100, stop1=d.stop1.mean(), win=(d.hold > 0).mean() * 100)
S = [summ(x, "全部（創高後翻轉）"), summ(x[x.lit == 1], "其中亮燈的"),
     summ(x[x.sc >= 2], "前一天熱度 ≥2"), summ(x[x.sc <= 1], "前一天熱度 0~1"),
     summ(x[x.early], "10:00 前翻轉"), summ(x[~x.early], "10:00 後翻轉"),
     summ(x[(x.sc >= 2) & x.early], "熱度 ≥2 且 10:00 前"), summ(x[(x.sc <= 1) & ~x.early], "熱度 0~1 且 10:00 後")]
S = pd.DataFrame(S)
S.to_csv(os.path.join(HERE, "out", "e_summary.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 200)
print(S.round(2).to_string())
print(x.groupby("date").agg(n=("hold", "size"), hold=("hold", "mean")).round(2).T.to_string())
