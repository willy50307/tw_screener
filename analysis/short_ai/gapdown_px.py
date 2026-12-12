"""大盤/個股開低的放空：開盤直接空 vs 等反彈（VWAP、反彈幅度）再空 vs 追空，用 1 分K；出場：收盤/時間/停利/移動停利"""
import numpy as np, pandas as pd
from common import *
from engine import *
from report_lib import *
from oos_intra import load1
_c = {}
dl0 = load_daily().set_index(["code", "date"])
def day1(code, date):
    if code not in _c:
        m = load1(code, "k1old")
        f1 = os.path.join(BASE, "cache", f"c1_{code}.pkl")
        if os.path.exists(f1):
            m2 = pd.read_pickle(f1); m = m2 if m is None else pd.concat([m[m.index < "2026-08-29"], m2[m2.index >= "2026-08-29"]])
        _c[code] = {} if m is None else {k.strftime("%Y-%m-%d"): v for k, v in m[~m.index.duplicated()].groupby(m[~m.index.duplicated()].index.normalize())}
    g = _c[code].get(date)
    if g is None or len(g) < 200 or (code, date) not in dl0.index: return None
    r = dl0.loc[(code, date)]; g = g.copy()
    g.iloc[0, 0] = r.open
    g.iloc[0, 1] = max(min(g.high.iloc[0], r.high), r.open, g.close.iloc[0]); g.iloc[0, 2] = min(max(g.low.iloc[0], r.low), r.open, g.close.iloc[0])
    tp = (g.high + g.low + g.close) / 3; v = g.volume.clip(lower=0)
    g["vwap"] = ((tp * v).cumsum() / v.cumsum().replace(0, np.nan)).fillna(tp)
    return dict(bars=g, pc=r.pc, open=r.open, high=r.high, low=r.low, close=r.close)
d = load_daily()
sig = d[d.date_n1.notna() & (d.date_n1 >= "2026-02-03") & (d.date_n1 <= "2026-12-11")].copy()
sig = sig[sig.gap_n1 <= -2]
import sqlite3
_tk = pd.read_sql("select date,open,close from taiex_k where date>='2026-01-20' order by date", sqlite3.connect(os.path.join(BASE, "..", "..", "data", "stocks.db"))).set_index("date")
_gap = (_tk.open / _tk.close.shift() - 1) * 100       # 替代定義：加權日K 開盤跳空（沒有 2~8 月加權 1 分K）
sig["txgap"] = sig.date_n1.map(_gap)
sig["mkt"] = np.where(sig.txgap <= -0.3, "大盤開低", "大盤沒開低")
sig["per"] = np.where(sig.date_n1 <= "2026-08-28", "樣本外", "研究期")
sig["prev_lu"] = sig.limup
print(len(sig), sig.mkt.value_counts().to_dict())

def g_vwap_touch(x, start=3, until=90, sl=1.2):
    g = x["bars"]
    for j in range(start, len(g)):
        if mins(g.index[j]) > until: return None
        v = g.vwap.iloc[j - 1]
        if g.high.iloc[j] >= v and g.open.iloc[j] < v:
            return (j, v, v * (1 + sl / 100))
def g_rebound_fail(x, frac=0.4, until=90):
    """開盤後先殺、反彈到 (開盤→最低) 跌幅的 frac 以上，之後 1 分K 收破前一根低 → 下一根空，停損反彈高點+1檔"""
    g = x["bars"]; o = x["open"]; lo = g.low.iloc[0]; reb = False; rh = 0
    for j in range(1, len(g) - 1):
        if mins(g.index[j]) > until: return None
        if not reb:
            lo = min(lo, g.low.iloc[j])
            if o - lo > 0 and (g.high.iloc[j] - lo) >= frac * (o - lo) and (o / lo - 1) * 100 >= 1:
                reb = True; rh = g.high.iloc[j]
            continue
        rh = max(rh, g.high.iloc[j])
        if g.close.iloc[j] < g.low.iloc[j - 1]:
            return (j + 1, g.open.iloc[j + 1], rh + tick(rh))
def g_vwap_fail(x, until=90):
    """反彈碰 VWAP（或站上）後，1 分K 收回 VWAP 下且破前一根低 → 下一根空，停損反彈高點"""
    g = x["bars"]; touched = False; rh = 0
    for j in range(3, len(g) - 1):
        if mins(g.index[j]) > until: return None
        if g.high.iloc[j] >= g.vwap.iloc[j]: touched = True
        if touched:
            rh = max(rh, g.high.iloc[j])
            if g.close.iloc[j] < g.vwap.iloc[j] and g.close.iloc[j] < g.low.iloc[j - 1]:
                return (j + 1, g.open.iloc[j + 1], rh + tick(rh))
def g_chase5(x, until=60):
    """追空：跌破開盤前 5 分鐘低點，停損前 5 分鐘高點"""
    g = x["bars"]; lo = g.low.iloc[:5].min(); h = g.high.iloc[:5].max()
    for j in range(5, len(g)):
        if mins(g.index[j]) > until: return None
        h = max(h, g.high.iloc[j]) if g.low.iloc[j] >= lo else h
        if g.low.iloc[j] < lo: return (j, min(g.open.iloc[j], lo - tick(lo)), h + tick(h))
def g_volspike(x, until=120, k=4):
    """追空：1 分K 量 ≥ 前 20 根平均 k 倍、收黑且收在低檔（下殺大單）→ 下一根空，停損該根高點"""
    g = x["bars"]; V = g.volume.values
    for j in range(21, len(g) - 1):
        if mins(g.index[j]) > until: return None
        av = V[j - 20:j].mean()
        rng = g.high.iloc[j] - g.low.iloc[j]
        if av > 0 and V[j] >= k * av and g.close.iloc[j] < g.open.iloc[j] and rng > 0 and (g.close.iloc[j] - g.low.iloc[j]) <= 0.25 * rng \
                and g.close.iloc[j] < g.vwap.iloc[j]:
            return (j + 1, g.open.iloc[j + 1], g.high.iloc[j] + tick(g.high.iloc[j]))
ENT = {"開盤直接空(停損5%)": lambda x: e_open(x, 5), "反彈碰VWAP掛空(停損1.2%)": g_vwap_touch, "反彈40%後轉弱空": g_rebound_fail,
       "反彈碰VWAP後跌回空": g_vwap_fail, "追空:破前5分低": g_chase5, "追空:爆量下殺K": g_volspike}
EXIT = {"收盤": {}, "10:30出": {"tex": 90}, "11:00出": {"tex": 120}, "停利3%": {"tp": 3}, "移動停利1.5%": {"trail": 1.5}, "獲利2%保本": {"be": 2}}
rows = []
for r in sig.itertuples():
    x = day1(r.code, r.date_n1)
    if x is None: continue
    g = x["bars"]
    for en, ef in ENT.items():
        ent = ef(x)
        if ent is None: continue
        for xn, kw in EXIT.items():
            o = sim(x, ent, **kw)
            rows.append(dict(code=r.code, date_t=r.date_n1, mkt=r.mkt, per=r.per, lu=r.prev_lu, gap=r.gap_n1, ent=en, ex=xn, r=o[0], why=o[1],
                             et=g.index[o[3]].strftime("%H:%M"), epx=o[4], stop=o[5], xpx=o[6], rday=0.0))
R = pd.DataFrame(rows)
R.to_pickle("cache/trades_gapdown_px.pkl")
for mk in ["大盤開低", "大盤沒開低", "全部"]:
    print(f"===== {mk}")
    for en in ENT:
        for xn in EXIT:
            x = R[(R.ent == en) & (R.ex == xn) & ((R.mkt == mk) if mk != "全部" else True)]
            if len(x) >= 10: print(line(f"{en}/{xn}", full_stats(x)), " || " + " ".join(f"{p} n{len(g)} {full_stats(g)['avg']:+.2f}/{full_stats(g)['win']:.0f}% {g.date_t.nunique()}天" for p, g in x.groupby("per")))
print("===== 前日漲停且開低≤-2%")
for en in ENT:
    for xn in EXIT:
        x = R[(R.ent == en) & (R.ex == xn) & R.lu]
        if len(x) >= 10: print(line(f"{en}/{xn}", full_stats(x)), " || " + " ".join(f"{p} n{len(g)} {full_stats(g)['avg']:+.2f}/{full_stats(g)['win']:.0f}% {g.date_t.nunique()}天" for p, g in x.groupby("per")))
