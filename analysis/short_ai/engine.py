"""盤中放空模擬：進場規則 → (進場 bar 序, 進場價, 停損價)，然後逐根檢查停損、收盤回補"""
import numpy as np, pandas as pd

def tick(p):
    return 0.01 if p < 10 else 0.05 if p < 50 else 0.1 if p < 100 else 0.5 if p < 500 else 1 if p < 1000 else 5

def sim(x, ent, be=None, tp=None, trail=None, slip_tick=1, tex=None):
    """x：day dict；ent=(i, px, stop)。be：獲利達 be% 後停損移到成本；tp：達 tp% 停利；trail：最低點反彈 trail% 出場
    回傳 (報酬%, 出場原因, 出場 bar)"""
    if ent is None: return None
    i, px, stop = ent
    g = x["bars"]; H = g.high.values; L = g.low.values; C = g.close.values
    lo = px
    for j in range(i, len(g)):
        if tex is not None and mins(g.index[j]) >= tex:
            ex = g.open.values[j]; return (px / ex - 1) * 100, "time", j, i, px, ent[2], ex
        if stop is not None and H[j] >= stop:
            ex = stop + slip_tick * tick(stop)
            return (px / ex - 1) * 100, "stop", j, i, px, ent[2], ex
        if tp is not None and L[j] <= px * (1 - tp / 100):
            return tp, "tp", j, i, px, ent[2], px * (1 - tp / 100)
        lo = min(lo, L[j])
        if be is not None and (px / lo - 1) * 100 >= be:
            stop = min(stop, px) if stop is not None else px
        if trail is not None and (px / lo - 1) * 100 >= trail * 1.5:
            ts = lo * (1 + trail / 100)
            stop = min(stop, ts) if stop is not None else ts
    return (px / x["close"] - 1) * 100, "close", len(g), i, px, ent[2], x["close"]

def mins(ts): return ts.hour * 60 + ts.minute - 540

# ---------- 進場規則 ----------
def e_open(x, stop_pct=None):
    p = x["open"]; return (0, p, p * (1 + stop_pct / 100) if stop_pct else None)

def e_bar1_black(x, buf=1):
    """第一根 5 分K 收黑 → 09:05 開盤空，停損第一根高點 + buf tick"""
    g = x["bars"]
    if g.close.iloc[0] < g.open.iloc[0]:
        h = g.high.iloc[0]; return (1, g.open.iloc[1], h + buf * tick(h))
    return None

def e_break_bar1_low(x, buf=1, until=60):
    """跌破第一根 5 分K 低點（觸價進場），停損第一根高點"""
    g = x["bars"]; lo = g.low.iloc[0]; h = g.high.iloc[0]
    for j in range(1, len(g)):
        if mins(g.index[j]) > until: return None
        if g.high.iloc[j] > h: h = g.high.iloc[j]   # 先創高再跌破也算，停損用當時最高
        if g.low.iloc[j] < lo:
            p = min(g.open.iloc[j], lo - tick(lo)); return (j, p, h + buf * tick(h))
    return None

def e_orb(x, n=3, until=120):
    """跌破開盤 n 根(5分)區間低點，停損區間高點(到進場時的當日高)"""
    g = x["bars"]; lo = g.low.iloc[:n].min()
    for j in range(n, len(g)):
        if mins(g.index[j]) > until: return None
        if g.low.iloc[j] < lo:
            h = g.high.iloc[:j + 1].max(); p = min(g.open.iloc[j], lo - tick(lo)); return (j, p, h + tick(h))
    return None

def e_vwap_lose(x, after=15, until=150, need_above=2):
    """先在 VWAP 上站穩 need_above 根，之後 5 分K 收破 VWAP → 下一根開盤空，停損當日高"""
    g = x["bars"]; C = g.close.values; V = g.vwap.values; above = 0
    for j in range(len(g) - 1):
        m = mins(g.index[j])
        if m > until: return None
        if C[j] > V[j]: above += 1
        elif above >= need_above and m >= after:
            h = g.high.iloc[:j + 1].max(); return (j + 1, g.open.iloc[j + 1], h + tick(h))
    return None

def e_vwap_reject(x, after=20, until=200):
    """價在 VWAP 下，反彈 K 棒高點碰到 VWAP 但收在 VWAP 下且收黑 → 下一根開盤空，停損該根高點+1檔"""
    g = x["bars"]; O, H, C, V = g.open.values, g.high.values, g.close.values, g.vwap.values
    for j in range(2, len(g) - 1):
        m = mins(g.index[j])
        if m < after: continue
        if m > until: return None
        if C[j - 1] < V[j - 1] and H[j] >= V[j] and C[j] < V[j] and C[j] < O[j]:
            return (j + 1, O[j + 1], max(H[j], V[j]) + tick(H[j]))
    return None

def e_lower_high(x, until=180, near=1.0):
    """開盤後創高、回落 ≥1.5%，再反彈到高點 near% 內但沒過，出現收黑K → 下一根空，停損當日高"""
    g = x["bars"]; O, H, L, C = g.open.values, g.high.values, g.low.values, g.close.values
    hod = H[0]; lo_after = H[0]; pulled = False
    for j in range(1, len(g) - 1):
        if mins(g.index[j]) > until: return None
        if H[j] > hod:
            hod = H[j]; lo_after = L[j]; pulled = False; continue
        lo_after = min(lo_after, L[j])
        if (hod / lo_after - 1) * 100 >= 1.5: pulled = True
        if pulled and (hod / H[j] - 1) * 100 <= near and C[j] < O[j]:
            return (j + 1, O[j + 1], hod + tick(hod))
    return None

def e_back_to_pc_fail(x, until=90):
    """開低（開盤 < 昨收）後反彈到昨收附近（≥ 昨收 −0.5%）但收不上去、收黑 → 下一根空，停損 昨收+1%"""
    g = x["bars"]; pc = x["pc"]
    if x["open"] >= pc: return None
    O, H, C = g.open.values, g.high.values, g.close.values
    for j in range(0, len(g) - 1):
        if mins(g.index[j]) > until: return None
        if H[j] >= pc * 0.995 and C[j] < pc and C[j] < O[j]:
            return (j + 1, O[j + 1], max(pc * 1.01, H[j] + tick(H[j])))
    return None

def e_gap_fail_open(x, min_gap=2.0, until=120):
    """開高 ≥ min_gap%，盤中跌破開盤價 → 觸價空，停損當日高"""
    g = x["bars"]; o = x["open"]
    if (o / x["pc"] - 1) * 100 < min_gap: return None
    for j in range(1, len(g)):
        if mins(g.index[j]) > until: return None
        if g.low.iloc[j] < o - tick(o) and g.high.iloc[:j].max() > o:
            h = g.high.iloc[:j + 1].max(); p = min(g.open.iloc[j], o - tick(o)); return (j, p, h + tick(h))
    return None

def e_lose_pc(x, after=10, until=200):
    """開在昨收之上，之後跌破昨收（平盤）→ 觸價空，停損當日高"""
    g = x["bars"]; pc = x["pc"]
    if x["open"] <= pc: return None
    for j in range(1, len(g)):
        m = mins(g.index[j])
        if m > until: return None
        if m >= after and g.low.iloc[j] < pc - tick(pc):
            h = g.high.iloc[:j + 1].max(); p = min(g.open.iloc[j], pc - tick(pc)); return (j, p, h + tick(h))
    return None

def e_bar1_shadow(x, sh=1.5):
    """第一根 5 分K 上影 ≥ sh%（相對昨收）且收黑 → 09:05 空，停損首根高"""
    g = x["bars"]; o, h, c = g.open.iloc[0], g.high.iloc[0], g.close.iloc[0]
    if c < o and (h - o) / x["pc"] * 100 >= sh:
        return (1, g.open.iloc[1], h + tick(h))
    return None

def e_macd5(x, after=15, until=200, need_vwap=True):
    """5 分K MACD(3,7,3) 柱狀體由正翻負（死叉），價還在 VWAP 上 → 下一根空，停損當日高"""
    g = x["bars"]; c = g.close
    dif = c.ewm(span=3, adjust=False).mean() - c.ewm(span=7, adjust=False).mean()
    h = (dif - dif.ewm(span=3, adjust=False).mean()).values
    for j in range(3, len(g) - 1):
        m = mins(g.index[j])
        if m < after: continue
        if m > until: return None
        if h[j - 1] > 0 and h[j] <= 0 and (not need_vwap or c.iloc[j] > g.vwap.iloc[j]):
            hh = g.high.iloc[:j + 1].max(); return (j + 1, g.open.iloc[j + 1], hh + tick(hh))
    return None

def e_hod_vol_div(x, until=150):
    """開盤 30 分後再創當日新高、但那根量 < 前一個高點那根量的 60%（價量背離），下一根收黑才空，停損新高"""
    g = x["bars"]; H, V, C, O = g.high.values, g.volume.values, g.close.values, g.open.values
    hod, hv = H[0], max(V[0], V[1] if len(V) > 1 else 0)
    for j in range(1, len(g) - 2):
        if mins(g.index[j]) > until: return None
        if H[j] > hod:
            if mins(g.index[j]) >= 30 and V[j] < 0.6 * hv and C[j + 1] < O[j + 1]:
                return (j + 2, O[j + 2], max(H[j], H[j + 1]) + tick(H[j]))
            hod = H[j]; hv = V[j]
    return None
