"""新放空點子：日K 特徵（前一天就知道的東西）"""
import os, sys, sqlite3, glob, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__)); SA = os.path.dirname(HERE)
sys.path.insert(0, SA)
from universe import CODE2G
DB = os.path.join(SA, "..", "..", "data", "stocks.db")

def tick(p):
    return 0.01 if p < 10 else 0.05 if p < 50 else 0.1 if p < 100 else 0.5 if p < 500 else 1 if p < 1000 else 5
def limit_up(pc):
    x = pc * 1.1; t = tick(x); v = np.floor(x / t + 1e-9) * t
    if v < x and tick(v) != t: v = np.floor(x / tick(v) + 1e-9) * tick(v)
    return round(v, 2)

def tx_night(con):
    f = pd.read_sql("select date,session,contract,close,volume from fut_tx where date>='2017-01-01' and close is not null", con)
    f = f.sort_values("volume").groupby(["date", "session"]).tail(1)
    day = f[f.session == "一般"].set_index("date"); nt = f[f.session == "盤後"].set_index("date")
    dates = sorted(day.index); prev = dict(zip(dates[1:], dates[:-1])); out = {}
    for d, r in nt.iterrows():
        p = prev.get(d)
        if p is None: continue
        pr = f[(f.date == p) & (f.session == "一般") & (f.contract == r.contract)]
        if len(pr): out[d] = (r.close / pr.close.iloc[0] - 1) * 100
    return pd.Series(out, name="txn")

def add_pattern(g):
    rng = (g.high - g.low).replace(0, np.nan)
    doji = ((g.close - g.open).abs() <= 0.25 * rng) & (rng / g.close.shift() >= 0.04) & (g.high >= g.high.shift().rolling(20).max()) & (g.vol >= 1.5 * g.vol.shift().rolling(5).mean())
    g["doji_p"] = doji.shift().fillna(False)
    pv = (g.close >= g.close.shift().rolling(20).max()) & (g.vol < 0.8 * g.vol.shift().rolling(5).mean())
    g["pvdiv_p"] = pv.shift().fillna(False)
    return g

def pools():
    ai = sorted({os.path.basename(f)[:-4] for f in glob.glob(os.path.join(SA, "cache", "k1old", "*.csv"))} & set(CODE2G))
    hot = sorted(os.path.basename(f)[:-4] for f in glob.glob(os.path.join(SA, "cache", "k1lu", "*.csv")) if os.path.getsize(f) > 100)
    return ai, hot

def build(codes, start="2025-10-01"):
    con = sqlite3.connect(DB)
    q = ",".join(f"'{c}'" for c in codes)
    px = pd.read_sql(f"select code,date,name,open,high,low,close,volume from prices where date>='{start}' and code in ({q}) order by code,date", con)
    px = px[px.volume > 0].copy(); px["vol"] = px.volume / 1000
    mg = pd.read_sql(f"select code,date,m_prev,m_bal from margin where code in ({q})", con)
    sb = pd.read_sql(f"select code,date,sold from sbl where code in ({q})", con)
    ins = pd.read_sql(f"select code,date,fi,it from inst where code in ({q})", con)
    att = pd.read_sql(f"select distinct code,date from attention where code in ({q})", con); att["att"] = 1
    sox = pd.read_sql("select date,close from us_idx where sym='^SOX' order by date", con)
    sox["sox"] = sox.close.pct_change() * 100; sox["sdate"] = pd.to_datetime(sox.date)
    px = px.merge(mg, on=["code", "date"], how="left").merge(sb, on=["code", "date"], how="left").merge(ins, on=["code", "date"], how="left").merge(att, on=["code", "date"], how="left")
    out = []
    for c, g in px.groupby("code"):
        g = g.reset_index(drop=True)
        g["pc"] = g.close.shift(); g["ph"] = g.high.shift(); g["pl"] = g.low.shift(); g["po"] = g.open.shift()
        g["lim"] = [limit_up(p) if p == p else np.nan for p in g.pc]
        g["is_lu"] = (g.close >= g.lim - 1e-9).astype(int)
        nlu = g.is_lu.groupby((g.is_lu != g.is_lu.shift()).cumsum()).cumsum() * g.is_lu
        g["nlu_p"] = nlu.shift()                                   # 前一天是連幾板
        g["ret_p"] = (g.close / g.pc - 1).shift() * 100           # 前一天漲跌
        g["ret5p"] = (g.close / g.close.shift(5) - 1).shift() * 100
        g["hh20p"] = g.high.shift().rolling(20).max().shift()     # 前一天之前的 20 日高（不含前一天）
        g["chh20p"] = g.close.shift(2).rolling(20).max()          # 前一天之前 20 日最高收盤
        g["v20"] = g.vol.shift().rolling(20).mean()
        g["vr_p"] = (g.vol / g.vol.shift().rolling(5).mean()).shift()
        g["val_p"] = (g.vol * g.close / 1e5).shift()              # 前一天成交值（億）
        g["mchg_p"] = ((g.m_bal / g.m_prev - 1) * 100).shift(); g["mbal_p"] = g.m_bal.shift()
        g["sblr_p"] = (g.sold / g.vol * 100).shift()              # 前一天借券賣出 / 成交量 %
        g["fiit"] = g.fi.fillna(0) + g.it.fillna(0)
        g["inst3neg_p"] = ((g.fiit < 0).rolling(3).sum() == 3).shift().fillna(False)
        g["inst3_p"] = (g.fiit.rolling(3).sum() / g.vol.rolling(3).sum() * 100).shift()
        g["att_p"] = g.att.shift().fillna(0); g["att_cnt10"] = g.att.fillna(0).shift().rolling(10).sum()
        g["gap"] = (g.open / g.pc - 1) * 100
        g = add_pattern(g)
        out.append(g)
    D = pd.concat(out)
    D["dt"] = pd.to_datetime(D.date)
    D = pd.merge_asof(D.sort_values("dt"), sox[["sdate", "sox"]].rename(columns={"sdate": "dt"}), on="dt", allow_exact_matches=False)
    D["grp"] = D.code.map(CODE2G); D["txn"] = D.date.map(tx_night(con))
    return D.drop(columns=["dt"]).sort_values(["code", "date"]).reset_index(drop=True)

if __name__ == "__main__":
    ai, hot = pools()
    print("AI 池", len(ai), "熱門池", len(hot))
    D = build(sorted(set(ai) | set(hot)))
    D.to_pickle(os.path.join(SA, "cache", "new_daily.pkl"))
    print(D.shape, D.date.min(), D.date.max())
    print(D[D.code == "2368"].tail(3)[["date", "pc", "lim", "nlu_p", "ret5p", "hh20p", "v20", "mchg_p", "sblr_p", "inst3neg_p", "att_p", "sox"]])
