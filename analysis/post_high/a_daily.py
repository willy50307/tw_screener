"""A 層：全市場日K特徵（第 t 天）＋ 隔天（t+1）結果 → cache/daily.pkl
結果：隔天盤中高點之後到收盤的跌幅 dHC = (H-C)/H。只在「隔天有拉上去」(H ≥ 昨收 +3%) 的日子算。"""
import os, sys, json, sqlite3
import numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..", "..")
con = sqlite3.connect(os.path.join(ROOT, "data", "stocks.db"))
px = pd.read_sql("select code,date,market,name,open,high,low,close,volume from prices where date>='2014-01-01' "
                 "and length(code)=4 and substr(code,1,1)!='0' order by code,date", con)
px = px[(px.volume > 0) & (px.open > 0) & (px.high > 0)].reset_index(drop=True)
print("prices", px.shape, flush=True)
meta = json.load(open(os.path.join(ROOT, "data", "meta.json"), encoding="utf-8"))["company"]
px["shares"] = px.code.map(lambda c: (meta.get(c) or {}).get("shares", np.nan))

g = px.groupby("code", sort=False)
S = lambda col, k=1: g[col].shift(k)
px["pc"] = S("close")
d = px
d["ret"] = (d.close / d.pc - 1) * 100
d["gap"] = (d.open / d.pc - 1) * 100
d["oc"] = (d.close / d.open - 1) * 100
d["upsh"] = (d.high - d[["open", "close"]].max(axis=1)) / d.pc * 100
d["losh"] = (d[["open", "close"]].min(axis=1) - d.low) / d.pc * 100
d["body"] = (d.close - d.open).abs() / d.pc * 100
d["rng"] = (d.high - d.low) / d.pc * 100
d["hi"] = (d.high / d.pc - 1) * 100
d["dHC"] = (d.high - d.close) / d.high * 100           # 高點到收盤跌幅（% of 高）
d["val"] = d.volume * d.close / 1e8                    # 成交值（億）
d["turn"] = d.volume / d.shares * 100                  # 週轉率（用目前股本，舊年份只是近似）
d["abn"] = (d.gap.abs() > 10.6) | (d.ret.abs() > 10.6) | d.pc.isna()   # 減資/除權/新上市等異常
lim = d.pc * 1.1
d["limup"] = (d.close >= lim * 0.993) & (d.close >= d.high * 0.999) & ~d.abn
d["limdn"] = (d.close <= d.pc * 0.9 * 1.007) & (d.close <= d.low * 1.001) & ~d.abn
d["touch"] = (d.high >= lim * 0.993) & ~d.abn
g = d.groupby("code", sort=False)
R = lambda col, n, f: g[col].transform(lambda s: getattr(s.rolling(n, min_periods=n), f)())
d["v5"] = g.volume.transform(lambda s: s.rolling(5).mean().shift())
d["v20"] = g.volume.transform(lambda s: s.rolling(20).mean().shift())
d["vr5"] = d.volume / d.v5; d["vr20"] = d.volume / d.v20
d["atr20"] = g.rng.transform(lambda s: s.rolling(20, min_periods=15).mean())     # 含今天
for n in (5, 10, 20, 60):
    d[f"ma{n}"] = R("close", n, "mean")
d["bias20"] = (d.close / d.ma20 - 1) * 100; d["bias60"] = (d.close / d.ma60 - 1) * 100
d["bias5"] = (d.close / d.ma5 - 1) * 100
sd = g.close.transform(lambda s: s.rolling(20).std())
d["bbu"] = d.ma20 + 2 * sd
d["hh20p"] = g.high.transform(lambda s: s.rolling(20).max().shift())
d["hh60p"] = g.high.transform(lambda s: s.rolling(60).max().shift())
d["hh250p"] = g.high.transform(lambda s: s.rolling(250, min_periods=120).max().shift())
d["ll60p"] = g.low.transform(lambda s: s.rolling(60).min().shift())
for n in (3, 5, 6, 10, 20, 60):
    d[f"ret{n}"] = (d.close / S("close", n) - 1) * 100
# MACD(3,7,3)
ema = lambda col, n: g[col].transform(lambda s: s.ewm(span=n, adjust=False).mean())
d["dif"] = ema("close", 3) - ema("close", 7)
d["dea"] = d.groupby("code", sort=False).dif.transform(lambda s: s.ewm(span=3, adjust=False).mean())
d["mh"] = d.dif - d.dea
def peak_shrink(s):
    pk, out = 0.0, []
    for h in s.values:
        pk = max(pk, h) if h > 0 else 0.0
        out.append(pk)
    return pd.Series(out, index=s.index)
d["hpeak"] = d.groupby("code", sort=False).mh.transform(peak_shrink)
d["hshrink"] = np.where(d.hpeak > 0, 1 - d.mh / d.hpeak, np.nan)
g = d.groupby("code", sort=False)
d["mh_p"] = g.mh.shift(); d["mh_p2"] = g.mh.shift(2); d["hshrink_p"] = g.hshrink.shift()
d["dif_p"] = g.dif.shift(); d["dea_p"] = g.dea.shift()
# 連續
for nm, cond in [("nlimup", d.limup), ("nred", d.close > d.open), ("nup", d.ret > 0), ("nblk", d.close < d.open),
                 ("nbigred", (d.ret >= 5)), ("ndn", d.ret < 0)]:
    b = cond.fillna(False).astype(int); b.name = nm
    grp = (b != b.groupby(d.code).shift()).cumsum()
    d[nm] = b.groupby([d.code, grp]).cumsum() * b
d["nlimup_p"] = d.groupby("code", sort=False).nlimup.shift()       # 前一天為止的連板數
d["limup10"] = d.groupby("code", sort=False).limup.transform(lambda s: s.astype(float).rolling(10).sum())
d["limup60"] = d.groupby("code", sort=False).limup.transform(lambda s: s.astype(float).rolling(60).sum())
# 股性：過去 120 天「有拉 ≥3% 的日子」平均 dHC（不含今天）
rally = (d.hi >= 3) & ~d.abn
d["_x"] = np.where(rally, d.dHC, np.nan)
d["fade_hist"] = d.groupby("code", sort=False)._x.transform(lambda s: s.shift().rolling(120, min_periods=60).mean())
d["fade_n"] = d.groupby("code", sort=False)._x.transform(lambda s: s.shift().rolling(120, min_periods=60).count())
d["_y"] = np.where(rally, d.dHC / d.hi.clip(lower=0.1), np.nan)    # 回吐比例：從高點跌掉的 ÷ 漲上去的
d["give_hist"] = d.groupby("code", sort=False)._y.transform(lambda s: s.shift().rolling(120, min_periods=60).mean())
d = d.drop(columns=["_x", "_y"])
# 大盤
tx = pd.read_sql("select date,open,high,low,close from taiex_k order by date", con)
tx["tx_ret"] = tx.close.pct_change() * 100; tx["tx_gap"] = (tx.open / tx.close.shift() - 1) * 100
tx["tx_oc"] = (tx.close / tx.open - 1) * 100
tx["tx_ma20b"] = (tx.close / tx.close.rolling(20).mean() - 1) * 100
tx["tx_ret5"] = (tx.close / tx.close.shift(5) - 1) * 100
d = d.merge(tx[["date", "tx_ret", "tx_ma20b", "tx_ret5"]], on="date", how="left")
tx_n = tx[["date", "tx_gap", "tx_ret", "tx_oc"]].rename(columns={"tx_gap": "tx_gap_n", "tx_ret": "tx_ret_n", "tx_oc": "tx_oc_n"})
# 隔天
g = d.groupby("code", sort=False)
for k in ["date", "open", "high", "low", "close", "gap", "hi", "dHC", "ret", "oc", "upsh", "rng", "abn", "limup", "touch", "val", "volume"]:
    d[k + "_n"] = g[k].shift(-1)
d = d.merge(tx_n, left_on="date_n", right_on="date", how="left", suffixes=("", "_y")).drop(columns=["date_y"])
d["lc_n"] = (d.close_n - d.low_n) / d.high_n * 100     # 收盤離最低（收在低點附近 = 跌到收）
d["vr_n"] = d.volume_n / d.v20.shift(0)
d = d[d.date >= "2015-01-01"].reset_index(drop=True)
d.to_pickle(os.path.join(HERE, "cache", "daily.pkl"))
print(d.shape, d.date.min(), d.date.max())
