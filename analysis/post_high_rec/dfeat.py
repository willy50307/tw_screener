"""日線／籌碼特徵（全部轉成「前一天」）：build(codes) → DataFrame(code, date, <特徵>_1, disp_t)"""
import os, sys, json, sqlite3, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, ROOT)
def build(codes):
    con = sqlite3.connect(os.path.join(ROOT, "data", "stocks.db"))
    q = ",".join(f"'{c}'" for c in codes)
    # ---------- 2. 日線特徵（前一天以前） ----------
    px = pd.read_sql(f"select code,date,open,high,low,close,volume from prices where date>='2025-03-01' and code in ({q}) order by code,date", con)
    px = px[px.volume > 0]
    px["vol"] = px.volume / 1000
    mg = pd.read_sql(f"select code,date,m_prev,m_bal,s_prev,s_bal from margin where code in ({q})", con)
    ins = pd.read_sql(f"select code,date,fi,it,dp,dh from inst where date>='2025-03-01' and code in ({q})", con)
    att = pd.read_sql(f"select code,date,clauses,text from attention where code in ({q})", con)
    att["a_up"] = att.text.str.contains("漲幅|漲跌幅|價差").astype(int)
    att["a_turn"] = att.text.str.contains("週轉").astype(int)
    att["a_dt"] = att.text.str.contains("當日沖銷").astype(int)
    att["a_vol"] = att.text.str.contains("成交量").astype(int)
    att = att.groupby(["code", "date"])[["a_up", "a_turn", "a_dt", "a_vol"]].max().reset_index(); att["att"] = 1
    disp = pd.read_sql(f"select code,start,end from disposal where code in ({q})", con)
    sbl = pd.read_sql(f"select code,date,sold from sbl where code in ({q})", con)
    px = (px.merge(mg, on=["code", "date"], how="left").merge(ins, on=["code", "date"], how="left")
            .merge(att, on=["code", "date"], how="left").merge(sbl, on=["code", "date"], how="left"))
    meta = json.load(open(os.path.join(ROOT, "data", "meta.json"), encoding="utf-8"))["company"]
    px["shares"] = px.code.map(lambda c: (meta.get(c) or {}).get("shares", np.nan))

    # 隔日沖分點（chips.DT_BRANCHES）、券商總公司買超第一
    import chips
    dtset = set(chips._dt_list()); dthq = set(chips.DT_HQ)
    br = pd.read_sql(f"select code,date,side,rank,branch,buy,sell from broker where code in ({q})", con)
    br["nm"] = br.branch.map(chips.norm); br["net"] = br.buy - br.sell
    br["isdt"] = br.nm.isin(dtset) | ((br["rank"] == 1) & br.nm.isin(dthq))
    bb = br.groupby(["code", "date"]).apply(lambda x: pd.Series(dict(
        br_ok=1, dt_net=x[x.isdt].net.sum(), top1_net=x[x.side == "B"].net.max() if (x.side == "B").any() else 0,
        top15b=x[x.net > 0].net.sum(), top15s=x[x.net < 0].net.sum())), include_groups=False).reset_index()
    px = px.merge(bb, on=["code", "date"], how="left")
    # 主力買賣超（MoneyDJ 6 年，到 10/27）
    mfl = []
    for c in codes:
        p = os.path.join(ROOT, "research", "out", "mf", f"{c}.csv")
        if os.path.exists(p):
            t = pd.read_csv(p); t["code"] = c; mfl.append(t)
    mf = pd.concat(mfl); px = px.merge(mf, on=["code", "date"], how="left")
    print("日線", px.shape, flush=True)

    def feat(g):
        g = g.copy(); pc = g.close.shift()
        g["ret"] = (g.close / pc - 1) * 100; g["oc"] = (g.close / g.open - 1) * 100
        g["upsh"] = (g.high - g[["open", "close"]].max(axis=1)) / pc * 100
        g["losh"] = (g[["open", "close"]].min(axis=1) - g.low) / pc * 100
        g["body"] = (g.close - g.open) / pc * 100; g["rng"] = (g.high - g.low) / pc * 100
        lim = (pc * 1.1)
        g["lu"] = (g.close >= lim * 0.993) & (g.ret > 9.0)
        g["touch"] = (g.high >= lim * 0.993) & (g.ret.abs() < 10.6)
        b = g.lu.astype(int); grp = (b != b.shift()).cumsum(); g["nlu"] = b.groupby(grp).cumsum() * b
        for nm, cnd in [("nred", g.close > g.open), ("nup", g.ret > 0), ("ndn", g.ret < 0)]:
            b = cnd.astype(int); grp = (b != b.shift()).cumsum(); g[nm] = b.groupby(grp).cumsum() * b
        g["lu10"] = g.lu.astype(float).rolling(10).sum()
        for n in (3, 5, 10, 20, 60): g[f"ret{n}"] = (g.close / g.close.shift(n) - 1) * 100
        for n in (5, 10, 20, 60): g[f"ma{n}"] = g.close.rolling(n).mean()
        g["bias5"] = (g.close / g.ma5 - 1) * 100; g["bias20"] = (g.close / g.ma20 - 1) * 100; g["bias60"] = (g.close / g.ma60 - 1) * 100
        g["v5"] = g.vol.rolling(5).mean().shift(); g["v20"] = g.vol.rolling(20).mean().shift()
        g["vr5"] = g.vol / g.v5; g["vr20"] = g.vol / g.v20
        g["turn"] = g.volume / g.shares * 100
        g["atr20"] = g.rng.rolling(20, min_periods=15).mean()
        g["nh20"] = g.close >= g.close.shift().rolling(20).max(); g["nh60"] = g.close >= g.close.shift().rolling(60).max()
        g["hh20"] = g.high >= g.high.shift().rolling(20).max()
        # MACD 3,7,3
        mp = (g.high + g.low + 2 * g.close) / 4          # willy 的 MACD 價格定義
        dif = mp.ewm(span=3, adjust=False).mean() - mp.ewm(span=7, adjust=False).mean()
        dea = dif.ewm(span=3, adjust=False).mean(); h = dif - dea
        g["dif"], g["dea"], g["mh"] = dif, dea, h
        pk, out = 0.0, []
        for x in h.values:
            pk = max(pk, x) if x > 0 else 0.0; out.append(pk)
        g["hpk"] = out; g["hshr"] = np.where(g.hpk > 0, 1 - g.mh / g.hpk, np.nan)      # 紅柱從波峰縮了幾成
        tr, out2 = 0.0, []
        for x in h.values:
            tr = min(tr, x) if x < 0 else 0.0; out2.append(tr)
        g["gtr"] = out2; g["gshr"] = np.where(g.gtr < 0, 1 - g.mh / g.gtr, np.nan)    # 綠柱從谷底縮了幾成
        g["m_red_dn"] = (h > 0) & (h < h.shift())                                        # 紅柱縮
        g["m_red_dn2"] = g.m_red_dn & g.m_red_dn.shift().fillna(False)                    # 連 2 天縮
        g["m_dead"] = (dif < dea) & (dif.shift() >= dea.shift())                         # 死叉
        g["m_gold"] = (dif > dea) & (dif.shift() <= dea.shift())
        g["m_green"] = h < 0
        g["m_dif_dn"] = (dif < dif.shift()) & (dif > 0)                                    # DIF 在 0 上開始下彎
        hi20 = g.close.shift().rolling(20).max()
        g["m_topdiv"] = (g.close >= hi20) & (h < h.shift().rolling(20).max() * 0.8) & (h > 0)  # 價創 20 日新高、柱沒創
        # 籌碼
        g["fi_p"] = g.fi / g.vol * 100; g["it_p"] = g.it / g.vol * 100; g["dl_p"] = (g.dp.fillna(0) + g.dh.fillna(0)) / g.vol * 100
        g["mchg"] = (g.m_bal - g.m_prev); g["mchg_p"] = g.mchg / g.m_prev * 100; g["mchg_v"] = g.mchg / g.vol * 100
        g["mchg3_v"] = g.mchg.rolling(3).sum() / g.vol.rolling(3).sum() * 100
        g["sbl_p"] = g.sold / g.vol * 100
        g["dt_p"] = g.dt_net / g.vol * 100; g["t1_p"] = g.top1_net / g.vol * 100
        g["conc"] = (g.top15b + g.top15s) / g.vol * 100
        g["mf_p"] = g.mf / g.vol * 100
        g["att10"] = g.att.fillna(0).rolling(10).sum(); g["att"] = g.att.fillna(0)
        for k in ("a_up", "a_turn", "a_dt", "a_vol"): g[k] = g[k].fillna(0)
        return g
    px = pd.concat([feat(g) for _, g in px.groupby("code")], ignore_index=True)
    # 處置中（前一天是否在處置期間；處置期間的今天也算）
    px["disp_t"] = False
    for r in disp.itertuples():
        m = (px.code == r.code) & (px.date >= r.start) & (px.date <= r.end); px.loc[m, "disp_t"] = True
    F = ["ret", "oc", "upsh", "losh", "body", "rng", "lu", "touch", "nlu", "nred", "nup", "ndn", "lu10", "ret3", "ret5", "ret10", "ret20", "ret60",
         "bias5", "bias20", "bias60", "vr5", "vr20", "turn", "atr20", "nh20", "nh60", "hh20", "mh", "hshr", "m_red_dn", "m_red_dn2", "m_dead", "m_gold",
         "m_green", "m_dif_dn", "m_topdiv", "gshr", "dif", "fi_p", "it_p", "dl_p", "fi", "it", "mchg_p", "mchg_v", "mchg3_v", "sbl_p", "br_ok", "dt_p", "t1_p", "conc", "mf", "mf_p",
         "att", "att10", "a_up", "a_turn", "a_dt", "a_vol", "close", "vol", "v20"]
    P = px[["code", "date"] + F].copy()
    P[F] = P.groupby("code")[F].shift()          # 全部變成「前一天」
    P.columns = ["code", "date"] + [f + "_1" for f in F]
    P = P.merge(px[["code", "date", "disp_t"]], on=["code", "date"])

    return P
