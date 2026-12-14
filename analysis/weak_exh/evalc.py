"""現行模式 vs 候選做法，同一套評分（同檔 5 分內只算第一顆）。
頂 = 真拉升頂 ±5 分 0.6% 內；小頭 = 任何 1% 轉折頂 ±3 分 0.4% 內（休息點也算）；
漲不動 = 之後 10 分最高 ≤ +0.3%；再創高 = 15 分內比波段高再高 0.5%；勝 = 30 分內先跌 1%；
抓到 = 真拉升頂裡有幾成被這組燈抓到；離頂 = 亮燈價離這段拉升最後的頂還差幾 %（中位數，只算真拉升裡的燈）"""
import pandas as pd, numpy as np, sys
from base import DAYS, part
from grid import dedupe
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300)
R = pd.read_pickle("cache/push.pkl"); RL = pd.read_pickle("cache/rallies.pkl"); RLr = RL[RL.real]
ND = R.groupby("part").key.nunique().to_dict()
def mark(df):
    """加 小頭、真拉升離頂、抓到哪個頂"""
    mt, gap, rid = [], [], []
    for r in df.itertuples():
        D = DAYS[r.key]; rr = D.ref / 100
        mt.append(any(abs(x["t"] - r.t) <= 180 and abs(x["p"] - r.p) <= 0.4 * rr for x in D.tops))
        g = RLr[(RLr.key == r.key) & (RLr.t0 <= r.t) & (RLr.t1 + 300 >= r.t)]
        gap.append((g.p1.iloc[0] - r.p) / rr if len(g) else np.nan)
        h = RLr[(RLr.key == r.key) & (abs(RLr.t1 - r.t) <= 300) & (abs(RLr.p1 - r.p) <= 0.6 * rr)]
        rid.append(h.index[0] if len(h) else -1)
    df = df.copy(); df["mtop"] = mt; df["gap"] = gap; df["rid"] = rid; return df
def table(sets):
    rows = []
    for name, g in sets.items():
        g = mark(dedupe(g))
        for p in ("前段", "後段", "12/14"):
            x = g[g.part == p]; nr = (RLr.part == p).sum()
            rows.append(dict(組=name, 段=p, n=len(x), 每檔每天=len(x) / ND[p], 頂=x.rtop.mean(), 小頭=x.mtop.mean(), 漲不動=x.stall.mean(), 再創高=x.cont.mean(),
                             勝=(x.win == 1).mean(), r15=x.r15.mean(), 抓到=x[x.rid >= 0].rid.nunique() / nr, 離頂中位=x.gap.median()))
    return pd.DataFrame(rows)
def cur(m, kind):
    rows = []
    for k, D in DAYS.items():
        for e in D.ev[m]:
            if e["side"] == "o" and e["kind"] == kind:
                o = D.outcome(e["t"]); rows.append(dict(key=k, part=part(k), t=e["t"], **o))
    df = pd.DataFrame(rows)
    df["rtop"] = [bool(((RLr.key == r.key) & (abs(RLr.t1 - r.t) <= 300) & (abs(RLr.p1 - r.p) <= 0.6 * DAYS[r.key].ref / 100)).any()) for r in df.itertuples()]
    return df
