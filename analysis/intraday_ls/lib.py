import os, sys, glob, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__)); GRID = os.path.join(HERE, "cache", "grid")
META = ["pc", "lim", "open", "high", "low", "close", "vol", "val_p", "ret_p", "nlu_p", "ret5p", "ph", "pl", "po", "v20", "hh20p", "gap"]
MI = {k: i for i, k in enumerate(META)}
COST = 0.25
BULL_END = "2026-08-28"
def tick(p):
    return 0.01 if p < 10 else 0.05 if p < 50 else 0.1 if p < 100 else 0.5 if p < 500 else 1 if p < 1000 else 5
def lim_dn(pc):
    x = pc * 0.9; t = tick(x); return np.ceil(x / t - 1e-9) * t
def files(pool="HOT"):
    return sorted(glob.glob(os.path.join(GRID, f"{pool}_*.npz")))
def load(f):
    z = np.load(f); return z["dates"], z["g"].astype(np.float64), z["meta"]
def hm(i):
    m = 540 + int(i); return f"{m // 60:02d}:{m % 60:02d}" if i < 269 else "13:30"

class Day:
    """一天的 1 分K（270 格）＋ 5 分K（54 根）"""
    __slots__ = ("O", "H", "L", "C", "V", "VW", "o5", "h5", "l5", "c5", "v5", "vw5", "m", "pc", "lim", "ldn")
    def __init__(s, g, m):
        s.O, s.H, s.L, s.C, s.V = g
        s.m = m; s.pc = m[0]; s.lim = m[1]; s.ldn = lim_dn(m[0])
        tp = (s.H + s.L + s.C) / 3; cv = np.cumsum(s.V)
        s.VW = np.where(cv > 0, np.cumsum(tp * s.V) / np.where(cv > 0, cv, 1), s.O[0])
        s.o5 = s.O[0::5]; s.c5 = s.C[4::5]
        s.h5 = s.H.reshape(54, 5).max(1); s.l5 = s.L.reshape(54, 5).min(1); s.v5 = s.V.reshape(54, 5).sum(1)
        s.vw5 = s.VW[4::5]

def sim(d, side, i, px, stop=None, tp=None, tex=None):
    """side=+1 做多 / -1 放空；i：進場分鐘格（以該分鐘開盤價±1 檔成交，px 給 None 時）
    停損：觸價以停損價 ±1 檔出（跳空穿越用開盤）；停利：觸價以停利價出（限價）；同一分鐘兩者都碰：算停損。
    tex：時間出場分鐘格（該分鐘開盤出）；預設收盤（13:30 收盤價）。回傳 (報酬%, 原因, 出場格)"""
    if i is None or i >= 269: return None
    O, H, L = d.O, d.H, d.L
    if px is None:
        px = O[i] + side * tick(O[i])
    if side > 0 and px >= d.lim - 1e-9: return None          # 鎖漲停買不到
    end = 269 if tex is None else min(tex, 269)
    seg = slice(i, end)
    hs, ls, os_ = H[seg], L[seg], O[seg]
    js = jt = 10 ** 6
    if stop is not None:
        hit = (ls <= stop) if side > 0 else (hs >= stop)
        if hit.any(): js = int(np.argmax(hit))
    if tp is not None:
        tgt = px * (1 + side * tp / 100)
        if side > 0: tgt = min(tgt, d.lim)
        hit = (hs >= tgt - 1e-9) if side > 0 else (ls <= tgt + 1e-9)
        if hit.any(): jt = int(np.argmax(hit))
    if js < 10 ** 6 and js <= jt:
        o = os_[js]
        if side > 0: ex = min(o, stop) - tick(stop)
        else: ex = max(o, stop) + tick(stop)
        ex = max(min(ex, d.lim), d.ldn)
        return (ex / px - 1) * 100 * side, "stop", i + js, px
    if jt < 10 ** 6:
        return (tgt / px - 1) * 100 * side, "tp", i + jt, px
    ex = d.C[269] if tex is None else O[end]
    return (ex / px - 1) * 100 * side, "time" if tex else "close", end, px

def mkt():
    return pd.read_pickle(os.path.join(HERE, "cache", "mkt.pkl"))
