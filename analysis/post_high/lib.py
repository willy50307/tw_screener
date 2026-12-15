import os, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
IS_END = "2022-12-31"          # 樣本內 2015-06 ~ 2022；樣本外 2023 ~ 2026


def load_universe(min_hi=3.0):
    d = pd.read_pickle(os.path.join(HERE, "cache", "daily.pkl"))
    # 股性：這檔最近 20 次「有拉 ≥3%」的日子平均 dHC、回吐比例（不含今天）
    r = d[(d.hi >= 3) & ~d.abn.astype(bool)][["code", "date", "dHC", "hi"]].copy()
    r["gr"] = r.dHC / r.hi.clip(lower=0.1)
    gg = r.groupby("code", sort=False)
    r["fade20"] = gg.dHC.transform(lambda s: s.rolling(20, min_periods=8).mean())
    r["give20"] = gg.gr.transform(lambda s: s.rolling(20, min_periods=8).mean())
    r["big20"] = gg.dHC.transform(lambda s: (s >= 5).astype(float).rolling(20, min_periods=8).mean())
    d = d.merge(r[["code", "date", "fade20", "give20", "big20"]], on=["code", "date"], how="left")
    for k in ("fade20", "give20", "big20"):
        d[k] = d.groupby("code", sort=False)[k].ffill()          # 到第 t 天為止最新的值（含 t）
    u = d[(d.date_n >= "2015-06-01") & (d.hi_n >= min_hi) & (~d.abn_n.astype(bool)) & (d.val >= 1) & (d.close >= 10)].copy()
    u["oos"] = u.date_n > IS_END
    u["big"] = u.dHC_n >= 5
    u["small"] = u.dHC_n < 2.5
    u["atrd"] = u.groupby(u.date_n.str[:4]).atr20.transform(lambda s: pd.qcut(s, 10, labels=False, duplicates="drop"))
    u["yr"] = u.date_n.str[:4]
    exp = u.groupby(["yr", "atrd"]).dHC_n.transform("mean")
    u["exc"] = u.dHC_n - exp                           # 扣掉「同一年、同波動度」的平均跌幅
    u["expbig"] = u.groupby(["yr", "atrd"]).big.transform("mean")
    return u


def stat(x, base=None):
    o = dict(n=len(x), m=x.dHC_n.mean(), med=x.dHC_n.median(), big=x.big.mean() * 100, small=x.small.mean() * 100,
             lu=x.limup_n.mean() * 100, exc=x.exc.mean(), xbig=(x.big.mean() - x.expbig.mean()) * 100)
    a, b = x[~x.oos], x[x.oos]
    o.update(n_is=len(a), m_is=a.dHC_n.mean(), big_is=a.big.mean() * 100, exc_is=a.exc.mean(),
             n_oos=len(b), m_oos=b.dHC_n.mean(), big_oos=b.big.mean() * 100, exc_oos=b.exc.mean())
    if base is not None and len(x):
        yy = x.groupby("yr").exc.agg(["mean", "size"])
        yy = yy[yy["size"] >= 20]
        o["yrs_pos"] = f"{(yy['mean'] > 0).sum()}/{len(yy)}"
    return o


def table(u, conds, base=True):
    rows = []
    for cat, name, m in conds:
        x = u[m.fillna(False).astype(bool)] if hasattr(m, "fillna") else u[m]
        if len(x) < 30:
            rows.append(dict(cat=cat, name=name, n=len(x))); continue
        o = stat(x, base); o.update(cat=cat, name=name); rows.append(o)
    return pd.DataFrame(rows)


def daily_conds(u):
    ALL = u.index == u.index
    blk, red = u.close < u.open, u.close > u.open
    C = []
    def add(cat, name, m): C.append((cat, name, m))
    add("0 基準", "全部（隔天有拉 ≥3%）", ALL)
    add("0 基準", "隔天拉 ≥5%", u.hi_n >= 5)
    add("0 基準", "隔天拉 ≥5% 但沒碰漲停", (u.hi_n >= 5) & ~u.touch_n.astype(bool))
    # 5 紅黑
    for lo, hi, nm in [(-11, -7, "大跌 ≤-7%"), (-7, -4, "跌 4~7%"), (-4, -2, "跌 2~4%"), (-2, 0, "小跌 0~2%"), (0, 2, "小漲 0~2%"),
                       (2, 4, "漲 2~4%"), (4, 7, "漲 4~7%"), (7, 11, "大漲 ≥7%（含漲停）")]:
        add("5 紅黑K", f"前天漲跌 {nm}", (u.ret > lo) & (u.ret <= hi))
    add("5 紅黑K", "紅K（收>開）", red)
    add("5 紅黑K", "大紅K（收>開 且 漲≥5%）", red & (u.ret >= 5))
    add("5 紅黑K", "大紅K 非漲停", red & (u.ret >= 5) & ~u.limup)
    add("5 紅黑K", "黑K（收<開）", blk)
    add("5 紅黑K", "大黑K（實體≥4%）", blk & (u.body >= 4))
    add("5 紅黑K", "大黑K 但收漲（開高走低）", blk & (u.body >= 4) & (u.ret > 0))
    add("5 紅黑K", "黑K 跌 ≥5%", blk & (u.ret <= -5))
    add("5 紅黑K", "連 3 紅K 以上", u.nred >= 3)
    add("5 紅黑K", "連 3 黑K 以上", u.nblk >= 3)
    add("5 紅黑K", "連 2 天大漲（≥5%）", u.nbigred >= 2)
    add("5 紅黑K", "連 4 天以上收漲", u.nup >= 4)
    add("5 紅黑K", "連 4 天以上收跌", u.ndn >= 4)
    # 1 型態
    add("1 型態", "長上影 ≥3%", u.upsh >= 3)
    add("1 型態", "長上影 ≥5%", u.upsh >= 5)
    add("1 型態", "長上影 ≥3% 收黑", (u.upsh >= 3) & blk)
    add("1 型態", "長上影 ≥3% 收紅", (u.upsh >= 3) & red)
    add("1 型態", "摸漲停沒鎖（炸板）", u.touch & ~u.limup)
    add("1 型態", "長下影 ≥3%", u.losh >= 3)
    add("1 型態", "長下影 ≥3% 且收紅", (u.losh >= 3) & red)
    add("1 型態", "十字線（實體<0.5% 振幅≥4%）", (u.body < 0.5) & (u.rng >= 4))
    add("1 型態", "振幅 ≥8%", u.rng >= 8)
    add("1 型態", "振幅 <3%（窄）", u.rng < 3)
    add("1 型態", "跳空 ≥3% 開高", u.gap >= 3)
    add("1 型態", "跳空 ≥3% 開高收黑", (u.gap >= 3) & blk)
    add("1 型態", "創 60 日新高（收盤）", u.close > u.hh60p)
    add("1 型態", "創 250 日新高（收盤）", u.close > u.hh250p)
    add("1 型態", "碰 60 日高收不上", (u.high >= u.hh60p) & (u.close < u.hh60p))
    add("1 型態", "收在布林上軌外", u.close > u.bbu)
    add("1 型態", "乖離 MA20 ≥15%", u.bias20 >= 15)
    add("1 型態", "乖離 MA20 ≥25%", u.bias20 >= 25)
    add("1 型態", "乖離 MA20 ≤-10%（跌深）", u.bias20 <= -10)
    add("1 型態", "5 日漲 ≥20%", u.ret5 >= 20)
    add("1 型態", "20 日漲 ≥40%", u.ret20 >= 40)
    add("1 型態", "60 日漲 ≥100%", u.ret60 >= 100)
    add("1 型態", "站上 MA20 第一天", (u.close > u.ma20) & (u.pc < u.ma20))
    add("1 型態", "跌破 MA20", (u.close < u.ma20) & (u.pc > u.ma20))
    add("1 型態", "在 MA60 下方（空頭排列）", (u.close < u.ma20) & (u.ma20 < u.ma60))
    add("1 型態", "量比(5日) ≥3", u.vr5 >= 3)
    add("1 型態", "量比 ≥3 且長上影 ≥2%", (u.vr5 >= 3) & (u.upsh >= 2))
    add("1 型態", "量比 ≥3 且收黑", (u.vr5 >= 3) & blk)
    add("1 型態", "量比 <0.6（量縮）", u.vr5 < 0.6)
    add("1 型態", "週轉率 ≥10%", u.turn >= 10)
    add("1 型態", "週轉率 ≥20%", u.turn >= 20)
    # 3 MACD 373
    add("3 MACD373", "紅柱（mh>0）", u.mh > 0)
    add("3 MACD373", "綠柱（mh<0）", u.mh < 0)
    add("3 MACD373", "紅柱縮 ≥40%", (u.mh > 0) & (u.hshrink >= 0.4))
    add("3 MACD373", "紅柱縮 ≥40% 第一天", (u.mh > 0) & (u.hshrink >= 0.4) & ~(u.hshrink_p >= 0.4))
    add("3 MACD373", "紅柱縮 ≥40% 且乖離 ≥10%", (u.mh > 0) & (u.hshrink >= 0.4) & (u.bias20 >= 10))
    add("3 MACD373", "紅柱縮 ≥70%", (u.mh > 0) & (u.hshrink >= 0.7))
    add("3 MACD373", "紅柱翻綠（死叉）當天", (u.mh < 0) & (u.mh_p > 0))
    add("3 MACD373", "綠柱翻紅（金叉）當天", (u.mh > 0) & (u.mh_p < 0))
    add("3 MACD373", "紅柱創這波新高（還在放大）", (u.mh > 0) & (u.hshrink <= 0.001) & (u.mh_p > 0))
    add("3 MACD373", "DIF>0 且紅柱縮 ≥40%（高檔鈍化轉弱）", (u.dif > 0) & (u.mh > 0) & (u.hshrink >= 0.4))
    add("3 MACD373", "DIF<0 綠柱縮短（跌勢減緩）", (u.mh < 0) & (u.mh > u.mh_p) & (u.dif < 0))
    # 8 連板
    for k in (1, 2, 3, 4):
        add("8 連續漲停", f"剛好 {k} 根漲停（前天收漲停）", u.nlimup == k)
    add("8 連續漲停", "≥5 根連續漲停", u.nlimup >= 5)
    add("8 連續漲停", "≥2 根漲停", u.nlimup >= 2)
    add("8 連續漲停", "漲停 且 量比 ≥2（換手板）", u.limup & (u.vr5 >= 2))
    add("8 連續漲停", "漲停 且 量比 <1（量縮鎖死）", u.limup & (u.vr5 < 1))
    add("8 連續漲停", "≥2 板 隔天開 <漲停（沒開在漲停）", (u.nlimup >= 2) & (u.gap_n < 9))
    add("8 連續漲停", "≥2 板 隔天開高 3~9%", (u.nlimup >= 2) & (u.gap_n >= 3) & (u.gap_n < 9))
    add("8 連續漲停", "≥2 板 隔天開 0~3%", (u.nlimup >= 2) & (u.gap_n >= 0) & (u.gap_n < 3))
    add("8 連續漲停", "≥2 板 隔天開低", (u.nlimup >= 2) & (u.gap_n < 0))
    add("8 連續漲停", "1 板 隔天開高 3~9%", (u.nlimup == 1) & (u.gap_n >= 3) & (u.gap_n < 9))
    add("8 連續漲停", "近 10 天 ≥3 根漲停", u.limup10 >= 3)
    add("8 連續漲停", "斷板隔天（前天沒漲停、大前天漲停）", ~u.limup & (u.nlimup_p >= 2))
    # 2 注意股（用價量估第一款：6 日漲 ≥25/32%）
    add("2 注意股(估)", "6 日漲 ≥25%（接近注意第一款）", u.ret6 >= 25)
    add("2 注意股(估)", "6 日漲 ≥32%", u.ret6 >= 32)
    add("2 注意股(估)", "6 日漲 ≥25% 且週轉 ≥10%", (u.ret6 >= 25) & (u.turn >= 10))
    # 創意：隔天開盤知道的
    for lo, hi, nm in [(-11, -2, "開低 ≤-2%"), (-2, 0, "開低 0~2%"), (0, 1, "開平 0~1%"), (1, 3, "開高 1~3%"), (3, 5, "開高 3~5%"), (5, 9, "開高 5~9%"), (9, 11, "開漲停附近 ≥9%")]:
        add("9 隔天開盤", f"隔天{nm}", (u.gap_n > lo) & (u.gap_n <= hi))
    add("9 隔天開盤", "大盤隔天開低 ≤-0.5%", u.tx_gap_n <= -0.5)
    add("9 隔天開盤", "大盤隔天開高 ≥0.5%", u.tx_gap_n >= 0.5)
    add("9 隔天開盤", "個股開高 ≥3% 但大盤開低", (u.gap_n >= 3) & (u.tx_gap_n < 0))
    # 創意：股性 / 大盤 / 價位
    add("10 股性", "股性：近 20 次拉高平均回 ≥3.5%", u.fade20 >= 3.5)
    add("10 股性", "股性：近 20 次拉高平均回 <2%", u.fade20 < 2)
    add("10 股性", "股性：近 20 次大跌（≥5%）比率 ≥30%", u.big20 >= 0.3)
    add("10 股性", "股性：回吐比例 ≥0.7（拉多少吐多少）", u.give20 >= 0.7)
    add("10 股性", "ATR20 ≥7%（高波動）", u.atr20 >= 7)
    add("10 股性", "ATR20 <3%（低波動）", u.atr20 < 3)
    add("10 股性", "股價 ≥200", u.close >= 200)
    add("10 股性", "股價 10~30", u.close < 30)
    add("10 股性", "成交值 ≥20 億（大型熱門）", u.val >= 20)
    add("10 股性", "成交值 1~3 億（小）", u.val < 3)
    add("11 大盤", "大盤前天跌 ≥1.5%", u.tx_ret <= -1.5)
    add("11 大盤", "大盤前天漲 ≥1.5%", u.tx_ret >= 1.5)
    add("11 大盤", "大盤在月線上 ≥3%", u.tx_ma20b >= 3)
    add("11 大盤", "大盤在月線下 ≥3%", u.tx_ma20b <= -3)
    add("11 大盤", "隔天大盤收黑（事後）", u.tx_oc_n < 0)
    add("11 大盤", "隔天大盤跌 ≥1%（事後）", u.tx_ret_n <= -1)
    return C


FL = {"h1 前天紅K漲≥4%": lambda u: (u.ret >= 4) & (u.close > u.open),
      "h2 6日漲≥25%": lambda u: u.ret6 >= 25,
      "h3 乖離MA20≥15%": lambda u: u.bias20 >= 15,
      "h4 週轉率≥10%": lambda u: u.turn >= 10,
      "h5 前天漲停": lambda u: u.nlimup >= 1,
      "h6 量比≥3": lambda u: u.vr5 >= 3,
      "h7 創60日新高": lambda u: u.close > u.hh60p}


def score(u):
    s = 0
    for k, fn in FL.items(): s = s + fn(u).fillna(False).astype(int)
    return s
