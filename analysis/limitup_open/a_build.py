"""A 部分（大樣本）：資料庫 5 分K（Yahoo，2026-07-22～10-16，約 790 檔／天）→ 每個檔日的開盤型態特徵。
參考價 = 前一天收盤（prices 表）；碰漲停 = 當天最高 >= 漲停價（日K）；碰的時間 = 第一根 5 分K 最高 >= 漲停價。
Yahoo 第一根 5 分K 的量是 0（沒含開盤集合競價），量只用第二根以後。"""
import os, sys, math, sqlite3, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "exhaust_lamp"))
from lab import tick
con = sqlite3.connect(os.path.join(HERE, "..", "..", "data", "stocks.db"))
def limit_up(ref):
    x = ref * 1.1; t = tick(x); v = math.floor(round(x / t, 6)) * t
    if tick(v) != t: t = tick(v); v = math.floor(round(x / t, 6)) * t
    return round(v, 2)
K = pd.read_sql("select code, ts, open, high, low, close, volume from intraday where tf='5' and length(code)=4 order by code, ts", con)
K["day"] = pd.to_datetime(K.ts, unit="s").dt.strftime("%Y-%m-%d"); K["hm"] = (K.ts % 86400) // 60
cnt = K.groupby("day").code.nunique(); good = cnt[cnt > 700].index; K = K[K.day.isin(good)]
P = pd.read_sql("select code, date, market, name, open, high, low, close, volume from prices where date >= '2026-06-20' and length(code)=4", con)
P = P.sort_values(["code", "date"]); g = P.groupby("code")
P["pc"] = g.close.shift(1); P["pv5"] = g.volume.transform(lambda s: s.shift(1).rolling(5).mean())
P["pr1"] = P.close / P.pc - 1; P["prev_r"] = g.pr1.shift(1) * 100; P["prev_r5"] = (g.close.shift(1) / g.close.shift(6) - 1) * 100
P["nd"] = g.cumcount()
P = P.set_index(["code", "date"])
rows = []
for (code, day), k in K.groupby(["code", "day"]):
    if (code, day) not in P.index: continue
    p = P.loc[(code, day)]
    if not p.pc or p.pc != p.pc or p.nd < 6 or p.volume <= 0: continue
    k = k[(k.hm >= 540) & (k.hm < 810)]
    if len(k) < 40 or k.hm.iloc[0] != 540: continue
    ref = p.pc; lim = limit_up(ref); tol = tick(lim) * 0.3
    o = p.open; hi, lo, cl, hm = k.high.values, k.low.values, k.close.values, k.hm.values
    touch = p.high >= lim - 1e-6
    jt = int(np.argmax(hi >= lim - tol)) if (hi >= lim - tol).any() else None
    pc = lambda x: (x / ref - 1) * 100
    r = dict(code=code, day=day, name=p["name"], mkt=p.market, ref=ref, lim=lim, gap=pc(o), hi=pc(p.high), close=pc(p.close), low=pc(p.low),
             touch=bool(touch), close_lim=bool(p.close >= lim - 1e-6), t_touch=(hm[jt] if jt is not None else np.nan),
             vol_x5=p.volume / p.pv5 if p.pv5 else np.nan, prev_r=p.prev_r, prev_r5=p.prev_r5, prev_lu=p.prev_r >= 9.4)
    # 前 5 分（第一根）
    r["b1_ret"] = (cl[0] / o - 1) * 100; r["b1_hi"] = (hi[0] / o - 1) * 100; r["b1_lo"] = (lo[0] / o - 1) * 100
    r["b1_pos"] = (cl[0] - lo[0]) / (hi[0] - lo[0]) if hi[0] > lo[0] else 0.5
    for m, n in ((10, 2), (15, 3), (30, 6), (60, 12)):
        r[f"r{m}"] = (cl[n - 1] / o - 1) * 100; r[f"hi{m}"] = (hi[:n].max() / o - 1) * 100; r[f"lo{m}"] = (lo[:n].min() / o - 1) * 100
    # 第 2 根的量 / 前 5 日均量
    r["v2_x"] = k.volume.values[1] / p.pv5 * 100 if p.pv5 else np.nan
    r["v30_x"] = k.volume.values[1:6].sum() / p.pv5 * 100 if p.pv5 else np.nan
    if jt is not None:
        pre_lo = lo[:jt + 1].min(); r["pre_lo"] = (pre_lo / o - 1) * 100; r["pre_lo_ref"] = pc(pre_lo)
        r["pre_lo_t"] = hm[int(np.argmin(lo[:jt + 1]))]
        # 碰之前從前高回檔最大幅度（每根用 收/低 對 累積高）
        runhi = np.maximum.accumulate(hi[:jt + 1]); r["pre_dd"] = ((lo[:jt + 1] - runhi) / ref * 100).min()
        r["after_lo"] = pc(lo[jt:].min())
    rows.append(r)
A = pd.DataFrame(rows); A.to_pickle(os.path.join(HERE, "cache", "a_days.pkl"))
print(len(A), A.day.nunique(), A.code.nunique(), A.touch.sum(), A.close_lim.sum(), (A.touch & A.t_touch.isna()).sum())
