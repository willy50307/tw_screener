"""前日漲停（全市場）、今天開高沒鎖漲停 → 用 1 分K 研究進場與停損細節（2026/2/2~12/11，群益 1 分K cache/k1lu）
進場：開盤空 / 第一根 5 分K 收黑 / 跌破開盤價 / 跌破前 5 分低 / 拉高 ≥2% 後跌回 VWAP
停損：無 / 回到漲停價 / 開盤+3% / 當日高+1檔；出場：收盤 / 10:00 / 10:30 / 11:00 / 移動停利"""
import sqlite3, glob, numpy as np, pandas as pd
from common import *
from engine import tick, sim, mins
from report_lib import full_stats, line
from oos_intra import load1

con = sqlite3.connect(os.path.join(BASE, "..", "..", "data", "stocks.db"))
px = pd.read_sql("select code,date,open,high,low,close,volume from prices where date>='2025-12-01' and length(code)=4 and substr(code,1,1)!='0' order by code,date", con)
ev = []
for c, g in px.groupby("code"):
    g = g[g.volume > 0].reset_index(drop=True)
    pc = g.close.shift(); lim = pc * 1.1
    lu = (g.close >= lim * 0.995) & (g.close == g.high)
    nlu = lu.astype(int).groupby((lu != lu.shift()).cumsum()).cumsum() * lu.astype(int)
    g["n_prev"] = nlu.shift(); g["pc"] = pc; g["lim"] = lim
    g["gap"] = (g.open / pc - 1) * 100; g["val"] = g.volume * g.close / 1e8
    g["vr"] = g.volume / g.volume.shift().rolling(5).mean()
    g["code"] = c
    ev.append(g[(g.n_prev >= 1) & (g.open < lim * 0.995) & (g.date >= "2026-02-02") & (g.date <= "2026-12-11")])
E = pd.concat(ev)
E = E[E.val.shift(0) >= 0]   # 成交值條件下面再篩（用前一天成交值較合理，這裡用當天也只當參考）
have = {os.path.basename(f)[:-4] for f in glob.glob(os.path.join(BASE, "cache", "k1lu", "*.csv")) if os.path.getsize(f) > 100}
E = E[E.code.isin(have)]
print("事件", len(E), "檔數", E.code.nunique())

# 先備好 1 分K
DAYS = {}
for c, g in E.groupby("code"):
    m1 = load1(c, "k1lu")
    if m1 is None: continue
    m1 = m1[~m1.index.duplicated()].sort_index()
    byday = {k.strftime("%Y-%m-%d"): v for k, v in m1.groupby(m1.index.normalize())}
    for _, r in g.iterrows():
        b = byday.get(r.date)
        if b is None or len(b) < 200: continue
        b = b.copy()
        b.iloc[0, 0] = r.open
        b.iloc[0, 1] = max(min(b.high.iloc[0], r.high), r.open, b.close.iloc[0])
        b.iloc[0, 2] = min(max(b.low.iloc[0], r.low), r.open, b.close.iloc[0])
        tp = (b.high + b.low + b.close) / 3; v = b.volume.clip(lower=0)
        b["vwap"] = ((tp * v).cumsum() / v.cumsum().replace(0, np.nan)).fillna(tp)
        DAYS[(c, r.date)] = dict(bars=b, pc=r.pc, open=r.open, high=r.high, low=r.low, close=r.close, lim=r.lim,
                                 n_prev=r.n_prev, gap=r.gap, val=r.val)
print("有 1 分K 的事件", len(DAYS))

def limstop(x): return x["lim"] - tick(x["lim"])   # 漲停價前一檔就停損（假設停在漲停價買得到）

def e_open(x, st):
    return (0, x["open"], st(x, 0, x["open"]))
def e_b5black(x, st):
    g = x["bars"]
    if g.close.iloc[4] < x["open"]:
        return (5, g.open.iloc[5], st(x, 5, g.open.iloc[5]))
def e_brk_open(x, st, until=60):
    """先有任何一根在開盤價之上，之後跌破開盤價一檔 → 觸價空"""
    g = x["bars"]; o = x["open"]; t = o - tick(o)
    for j in range(1, len(g)):
        if mins(g.index[j]) > until: return None
        if g.low.iloc[j] <= t:
            p = min(g.open.iloc[j], t); return (j, p, st(x, j, p))
def e_orb5(x, st, until=90):
    g = x["bars"]; lo = g.low.iloc[:5].min()
    for j in range(5, len(g)):
        if mins(g.index[j]) > until: return None
        if g.low.iloc[j] < lo:
            p = min(g.open.iloc[j], lo - tick(lo)); return (j, p, st(x, j, p))
def e_pop_vwap(x, st, pop=2.0, until=120):
    """開盤後再拉 ≥pop%（沒鎖漲停），之後 1 分K 收在 VWAP 下 → 下一根空"""
    g = x["bars"]; o = x["open"]; popped = False
    for j in range(1, len(g) - 1):
        if mins(g.index[j]) > until: return None
        if g.high.iloc[j] >= o * (1 + pop / 100): popped = True
        if popped and g.close.iloc[j] < g.vwap.iloc[j]:
            return (j + 1, g.open.iloc[j + 1], st(x, j + 1, g.open.iloc[j + 1]))

STOPS = {"無停損": lambda x, j, p: None,
         "回漲停停損": lambda x, j, p: limstop(x),
         "+3%停損": lambda x, j, p: min(p * 1.03, limstop(x)),
         "當日高停損": lambda x, j, p: min(x["bars"].high.iloc[:j + 1].max() + tick(x["bars"].high.iloc[:j + 1].max()), limstop(x))}
ENTS = {"開盤空": e_open, "首5分收黑空": e_b5black, "跌破開盤價": e_brk_open, "破前5分低": e_orb5, "拉高2%跌回VWAP": e_pop_vwap}
EXITS = {"收盤": {}, "10:00": dict(tex=60), "10:30": dict(tex=90), "11:00": dict(tex=120), "移動停利2%": dict(trail=2)}

rows = []
for (c, dt_), x in DAYS.items():
    g = x["bars"]
    hod_t = mins(g.high.idxmax()); locked = x["close"] >= x["lim"] * 0.995; touch = x["high"] >= x["lim"] * 0.995
    for en, ef in ENTS.items():
        for sn, sf in STOPS.items():
            ent = ef(x, sf)
            if ent is None: continue
            for xn, kw in EXITS.items():
                o = sim(x, ent, slip_tick=1, **kw)
                rows.append(dict(code=c, date_t=dt_, ent=en, stp=sn, ex=xn, r=o[0], why=o[1], et=g.index[o[3]].strftime("%H:%M"),
                                 epx=o[4], stop=o[5], xpx=o[6], n_prev=x["n_prev"], gap=x["gap"], val=x["val"],
                                 hod_t=hod_t, locked=locked, touch=touch))
T = pd.DataFrame(rows); T["rday"] = 0.0
T["per"] = np.where(T.date_t <= "2026-08-28", "2~8月多頭", "9~12月空頭")
T.to_pickle(os.path.join(BASE, "cache", "trades_lu1m.pkl"))

base = T[(T.ent == "開盤空") & (T.stp == "無停損") & (T.ex == "收盤")]
print("\n==== 事件結構（開盤空那份）")
for lab, m in [("開高≥3%", base.gap >= 3), ("開高0~3%", (base.gap >= 0) & (base.gap < 3)), ("開低", base.gap < 0)]:
    b = base[m]
    print(f"{lab}: n={len(b)} 盤中摸漲停 {b.touch.mean()*100:.0f}%  收在漲停 {b.locked.mean()*100:.0f}%  "
          f"最高點在 09:00~09:02 {(b.hod_t<=2).mean()*100:.0f}%  09:30 前 {(b.hod_t<30).mean()*100:.0f}%")

def show(sub, title):
    print(f"\n==== {title}")
    for en in ENTS:
        for sn in STOPS:
            for xn in EXITS:
                x = sub[(sub.ent == en) & (sub.stp == sn) & (sub.ex == xn)]
                if len(x) < 20: continue
                s = full_stats(x)
                p = {k: full_stats(v) for k, v in x.groupby("per")}
                pp = " | ".join(f"{k} n{v['n']} {v['avg']:+.2f}%/{v['win']:.0f}%" for k, v in p.items() if v.get("n"))
                print(f"{en:10s} {sn:6s} {xn:7s} n={s['n']:4d} 勝{s['win']:4.1f}% 均{s['avg']:+.2f}% RR{s['rr']:.2f} PF{s['pf']:.2f} "
                      f"日MDD{s['dmdd']:6.1f}% 連虧{s['maxlose']:2d} || {pp}")

V = T[T.val >= 1]
show(V[(V.gap >= 3) & (V.n_prev == 1)], "前日1板、今開高≥3%未鎖、成交值≥1億")
show(V[(V.gap >= 3) & (V.n_prev >= 2)], "前日≥2板、今開高≥3%未鎖、成交值≥1億")
show(V[(V.gap >= 0) & (V.gap < 3)], "前日漲停、今開高0~3%")
