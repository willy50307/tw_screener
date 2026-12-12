"""新放空點子：整理成策略卡（數據、敏感度、例子、權益曲線）→ cache/new_cards.json"""
import os, sys, json, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__)); SA = os.path.dirname(HERE); sys.path.insert(0, SA)
from st import S, COST
from universe import CODE2G
T = pd.read_pickle(os.path.join(SA, "cache", "new_trades.pkl")); T = T[(T.pool == "AI") | (T.val_p >= 1)].copy()
F = pd.read_pickle(os.path.join(SA, "cache", "new_dayfeat.pkl"))
DL = pd.read_pickle(os.path.join(SA, "cache", "new_daily_long.pkl"))
ND = pd.read_pickle(os.path.join(SA, "cache", "new_daily.pkl"))
T["per"] = np.where(T.date <= "2026-08-28", "多頭2~8月", "空頭9~12月")
# N8 用的族群中位數
fa = F[F.pool == "AI"].copy(); fa["grp"] = fa.code.map(CODE2G); gmed = fa.groupby(["date", "grp"]).r10.median()
n8 = T.rule == "N8"; T.loc[n8, "gm"] = [gmed.get((d, CODE2G.get(c)), np.nan) for d, c in zip(T.loc[n8, "date"], T.loc[n8, "code"])]
E = lambda rule: T.rule == rule
f = lambda c: T[c].fillna(False).astype(bool) if c in T else False
def gt(c, v): return (T[c] >= v).fillna(False)
def le(c, v): return (T[c] <= v).fillna(False)
SEL = {
 # ---- 好的 ----
 "G1": ("費半前晚大跌、個股卻開高 ≥1% → 開盤空", E("E_open") & le("sox", -2.5) & gt("gap", 1)),
 "G1b": ("（同上，改成跌破開盤 5 分鐘低點才空）", E("E_brk5") & le("sox", -2.5) & gt("gap", 1)),
 "G2": ("早盤 15 分鐘爆量、開高走低 → 09:15 空", E("N6")),
 "G3": ("前日被列注意股、今天又開高 → 跌破開盤 5 分低點空", E("E_brk5") & f("f_att") & gt("gap", 0.01)),
 "G3o": ("（同上，改成開盤直接空）", E("E_open") & f("f_att") & gt("gap", 0.01)),
 "G3r": ("近 10 日被列注意 ≥2 次（前日也是）、今天開高 → 開盤空", E("E_open") & f("f_att") & gt("attn", 2) & gt("gap", 0.01)),
 "G4": ("創 20 日收盤新高但法人連 3 天賣、今天開高 → 開盤空", E("E_open") & f("f_divg") & gt("gap", 0.01)),
 "G4b": ("（同上，改成跌破開盤 5 分鐘低點才空）", E("E_brk5") & f("f_divg") & gt("gap", 0.01)),
 "G5": ("族群 10:00 中位數 ≤-1.5%、個股卻紅在均價上 → 跌破 VWAP 空", E("N8") & le("gm", -1.5)),
 "G6": ("前日融資暴增 ≥10%（且收紅）、今天開高 → 跌破開盤 5 分低點空", E("E_brk5") & gt("mchg", 10) & gt("mbal", 500) & (T.ret_p > 0) & gt("gap", 0.01)),
 # ---- 普通 ----
 "M1": ("前日高點假突破：突破昨高 0.5% 後收回昨高下 → 空", E("N1")),
 "M2": ("強勢股（5 日漲 ≥10%）第一次跌破昨低 → 空", E("N7")),
 "M3": ("開在昨日均價之上、盤中跌破昨日均價 → 空", E("N10")),
 "M4": ("前日尾盤 13:00 後拉 ≥1.5% → 隔天跌破開盤 5 分低點空", E("E_brk5") & f("f_tail")),
 "M5": ("價創 20 日新高但量縮、今天開高 → 開盤空", E("E_open") & f("f_pvdiv")),
 "M6": ("前日高檔爆量十字、今天開高 → 開盤空", E("E_open") & f("f_doji") & gt("gap", 0.01)),
 "M7": ("盤中乖離 VWAP ≥4% 後出現吞噬黑K → 空", E("N4")),
 "M8": ("前日借券賣出 ≥3% 成交量 → 跌破開盤 5 分低點空", E("E_brk5") & f("f_sbl")),
 # ---- 不好 ----
 "X1": ("漲停打開、跌到漲停價 -2% → 空（停損漲停價）", E("N3a")),
 "X2": ("漲停打開、跌到漲停價 -3% → 空", E("N3b")),
 "X3": ("午後跌破早盤低點（11:30 後）→ 空", E("N2")),
 "X4": ("13:00 還漲 ≥5% 但離高點 1.5% → 尾盤空", E("N5")),
 "X5": ("開高 ≥2%、到 10:30 都沒再創高且在均價下 → 空", E("N11")),
 "X6": ("台指期夜盤跌 ≥1.5%、個股卻開高 ≥1% → 開盤空", E("E_open") & le("txn", -1.5) & gt("gap", 1)),
 "X7": ("融資暴增 ≥15% 且前日大漲 ≥5% → 開盤空", E("E_open") & gt("mchg", 15) & gt("mbal", 500) & gt("ret_p", 5)),
}
def card(x):
    out = {}
    for pool in ["AI", "HOT"]:
        for per in ["全部", "多頭2~8月", "空頭9~12月"]:
            g = x[x.pool == pool] if per == "全部" else x[(x.pool == pool) & (x.per == per)]
            s = S(g) if len(g) else {"n": 0}
            out[f"{pool}|{per}"] = {k: (float(v) if isinstance(v, (int, float, np.floating, np.integer)) else v) for k, v in s.items()}
    return out
def monthly(x):
    m = x.assign(mo=x.date.str[:7], net=x.r - COST).groupby("mo").net.agg(["count", "mean"])
    return {k: [int(v["count"]), float(v["mean"])] for k, v in m.iterrows()}
def eq(x):
    d = x.assign(net=x.r - COST).groupby("date").net.mean().sort_index()
    return {k: float(v) for k, v in d.cumsum().items()}
R = {}
for k, (nm, m) in SEL.items():
    x = T[m]; R[k] = dict(name=nm, stats=card(x), monthly=monthly(x[x.pool == "HOT"]), monthly_ai=monthly(x[x.pool == "AI"]), eq=eq(x[x.pool == "HOT"]), eq_ai=eq(x[x.pool == "AI"]))
    x.to_pickle(os.path.join(SA, "cache", f"new_sel_{k}.pkl"))
# ---- 長期日K（全市場 2023~2026，開盤空收盤補）----
def yrs(x):
    o = {"全部": S(x)}
    for y in ["2023", "2024", "2025", "2026"]:
        g = x[x.yr == y]; o[y] = S(g) if len(g) else {"n": 0}
    return {k: {a: (float(b) if isinstance(b, (int, float, np.floating, np.integer)) else b) for a, b in v.items()} for k, v in o.items()}
LONG = {"基準：全部開盤空": DL, "基準：開高 ≥1% 就空": DL[DL.gap >= 1],
        "G1 費半 ≤-2.5% 且開高 ≥1%": DL[(DL.sox <= -2.5) & (DL.gap >= 1)], "G1 變體：費半 ≤-1.5% 且開高 ≥1%": DL[(DL.sox <= -1.5) & (DL.gap >= 1)],
        "G1 變體：費半 ≤-3.5% 且開高 ≥1%": DL[(DL.sox <= -3.5) & (DL.gap >= 1)], "對照：費半 ≥+2% 且開高 ≥1%": DL[(DL.sox >= 2) & (DL.gap >= 1)],
        "基準：創 20 日收盤高且開高": DL[(DL.pc >= DL.chh20p) & (DL.gap > 0)],
        "G4 …再加法人連 3 賣": DL[DL.inst3neg_p & (DL.pc >= DL.chh20p) & (DL.gap > 0)],
        "對照：…法人連 3 買": DL[(DL.pc >= DL.chh20p) & (DL.gap > 0) & (DL.inst3_p > 0)],
        "M5 價創高量縮且開高": DL[DL.pvdiv_p & (DL.gap > 0)], "M6 高檔爆量十字且開高": DL[DL.doji_p & (DL.gap > 0)],
        "X6 夜盤 ≤-1.5% 且開高 ≥1%": DL[(DL.txn <= -1.5) & (DL.gap >= 1)], "對照：夜盤 ≥+1% 且開高 ≥1%": DL[(DL.txn >= 1) & (DL.gap >= 1)]}
LR = {k: yrs(v) for k, v in LONG.items()}
# ---- 同池基準（開盤空收盤補）----
nd = ND[(ND.date >= "2026-02-02") & (ND.date <= "2026-12-11") & ND.pc.notna()].copy(); nd["r"] = (nd.open / nd.close - 1) * 100
from feat import pools
ai, hot = pools()
BASE = {}
for pool, codes in [("AI", ai), ("HOT", hot)]:
    z = nd[nd.code.isin(codes)]
    if pool == "HOT": z = z[z.val_p >= 1]
    z = z.assign(pool=pool, per=np.where(z.date <= "2026-08-28", "多頭2~8月", "空頭9~12月"))
    for nm, mm in [("開盤空（全部）", z.r == z.r), ("開高 >0 就開盤空", z.gap > 0), ("開高 ≥1% 就開盤空", z.gap >= 1)]:
        BASE[f"{pool}|{nm}"] = {p: {a: float(b) for a, b in S(g).items()} for p, g in [("全部", z[mm]), ("多頭2~8月", z[mm & (z.per == "多頭2~8月")]), ("空頭9~12月", z[mm & (z.per == "空頭9~12月")])]}
json.dump(dict(cards=R, long=LR, base=BASE), open(os.path.join(SA, "cache", "new_cards.json"), "w", encoding="utf-8"), ensure_ascii=False)
for k, v in R.items():
    a, h = v["stats"]["AI|全部"], v["stats"]["HOT|全部"]
    print(k, v["name"][:30], "AI", a.get("n"), round(a.get("avg", 0), 2), "| HOT", h.get("n"), round(h.get("avg", 0), 2))
for k, v in BASE.items(): print(k, round(v["全部"]["avg"], 2), round(v["多頭2~8月"]["avg"], 2), round(v["空頭9~12月"]["avg"], 2))
