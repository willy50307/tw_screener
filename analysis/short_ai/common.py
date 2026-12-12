import sys; sys.stdout.reconfigure(encoding="utf-8")
import os, numpy as np, pandas as pd
BASE = os.path.dirname(os.path.abspath(__file__))
COST = 0.25          # 當沖來回成本 %（證交稅減半 0.15% + 手續費約 3 折 0.085%）
SPLIT = "2026-10-31"  # 前段（9~10 月）/ 後段（11~12 月）

def load_daily():
    d = pd.read_pickle(os.path.join(BASE, "cache", "daily.pkl"))
    return d

_m5 = {}
def m5(code):
    if code not in _m5:
        f = os.path.join(BASE, "cache", f"c5_{code}.pkl")          # 群益 1 分K 重組（優先）
        if not os.path.exists(f): f = os.path.join(BASE, "cache", f"m5_{code}.pkl")
        _m5[code] = pd.read_pickle(f) if os.path.exists(f) else pd.DataFrame()
    return _m5[code]

def day_bars(code, date, tf=5):
    m = m5(code) if tf == 5 else m1(code)
    if not len(m): return None
    try: g = m.loc[date]
    except KeyError: return None
    if not len(g): return None
    return g

_m1 = {}
def m1(code):
    if code not in _m1:
        f = os.path.join(BASE, "cache", f"c1_{code}.pkl")
        _m1[code] = pd.read_pickle(f) if os.path.exists(f) else pd.DataFrame()
    return _m1[code]

def stats(r, dates=None, cost=COST):
    """r：每筆放空報酬 %（未扣成本）。回傳統計 dict"""
    r = np.asarray(r, float); n = len(r)
    if n == 0: return dict(n=0)
    net = r - cost
    w = net[net > 0]; l = net[net <= 0]
    eq = np.cumsum(net)
    dd = (eq - np.maximum.accumulate(np.r_[0, eq])[1:]).min()
    out = dict(n=n, win=(net > 0).mean() * 100, avg=net.mean(), med=np.median(net),
               avgw=w.mean() if len(w) else 0, avgl=l.mean() if len(l) else 0,
               rr=(w.mean() / -l.mean()) if len(w) and len(l) and l.mean() < 0 else np.nan,
               pf=(w.sum() / -l.sum()) if len(l) and l.sum() < 0 else np.nan,
               tot=net.sum(), mdd=dd, worst=net.min(), best=net.max())
    return out

_BASE = None
def day_base():
    """每天股票池「開盤空、收盤補」的平均報酬（大盤/族群漂移）"""
    global _BASE
    if _BASE is None:
        d = load_daily(); _BASE = (-d.groupby("date").oc.mean()).to_dict()
    return _BASE

def split_stats(df, col="r", cost=COST):
    a = stats(df[col], cost=cost)
    b = day_base(); a["ex"] = (df[col] - df.date_t.map(b)).mean()
    p1 = stats(df[df.date_t <= SPLIT][col], cost=cost)
    p2 = stats(df[df.date_t > SPLIT][col], cost=cost)
    a["n1"], a["avg1"], a["win1"] = p1.get("n", 0), p1.get("avg", np.nan), p1.get("win", np.nan)
    a["n2"], a["avg2"], a["win2"] = p2.get("n", 0), p2.get("avg", np.nan), p2.get("win", np.nan)
    return a

def fmt(s):
    if not s.get("n"): return "n=0"
    return (f"n={s['n']:4d} 勝率{s['win']:5.1f}% 平均{s['avg']:+.2f}% 賺{s['avgw']:+.2f}/賠{s['avgl']:+.2f} "
            f"RR{s['rr']:.2f} 超額{s.get('ex',np.nan):+.2f} PF{s['pf']:.2f} 累計{s['tot']:+.1f}% MDD{s['mdd']:.1f}% | 前{s.get('n1',0)} {s.get('avg1',np.nan):+.2f}/{s.get('win1',np.nan):.0f}% 後{s.get('n2',0)} {s.get('avg2',np.nan):+.2f}/{s.get('win2',np.nan):.0f}%")
