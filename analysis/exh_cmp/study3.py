"""12/16 研究：15a／13a／09a（＋原版）vs 其他好模式：①各日期成績 ②燈後等幾秒再空（先往上刷多少、模擬放空損益）③開盤 3 分內判斷多空
→ out/s3_*.csv"""
import json, os, sys, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__)); C = os.path.join(HERE, "cache"); O = os.path.join(HERE, "out")
SL = json.load(open(os.path.join(C, "slots.json"), encoding="utf-8"))
META = json.load(open(os.path.join(C, "meta.json"), encoding="utf-8"))
LM = json.load(open(os.path.join(C, "lamps.json"), encoding="utf-8"))["ev"]
LA = {}
for f in ("lamps_a.json", "lamps_a2.json"):
    for k, o in json.load(open(os.path.join(C, f), encoding="utf-8"))["ev"].items(): LA.setdefault(k, {}).update(o)
AM = {"p15a": "p15a_5", "p13a": "p13a_21", "p09a": "p09a_20"}
MODES = ["p15a", "p15", "p13a", "p13", "p09a", "p09", "p28", "p03", "p25", "p10"]
COST = 0.25   # 當沖來回成本 %（證交稅 0.15% ＋ 手續費約 3 折）
def lamps(m):
    for k in SL:
        src = LA[k][AM[m]] if m in AM else LM[k].get(m, [])
        for e in src:
            if e[0] == "exh" and e[1] == "o": yield k, e[2], e[3]
D = {}
def day(k):
    if k not in D:
        S = np.array(SL[k]["slots"], float); D[k] = (S[:, 0] + 5, S[:, 1], S[:, 2], S[:, 3], SL[k]["ref"])
    return D[k]
def date(k):
    d = k[:8]; return {"20261209": "12/09", "20261211": "12/11" if META[k]["seg"] == "驗證" else "調參", "20261215": "12/15", "20261214": "12/14"}.get(d, "調參") if META[k]["seg"] == "驗證" or d == "20261214" else "調參"
# ── ② 進場規則
def entry(k, t, p, rule):
    ts, px, hw, lw, ref = day(k); t0 = t + 5; j0 = np.searchsorted(ts, t0, side="right") - 1
    if rule[0] == "delay":
        j = np.searchsorted(ts, t0 + rule[1], side="right") - 1; return j if j >= j0 else None
    if rule[0] == "drop":   # 燈後 2 分內跌破燈價 x%
        for j in range(j0, len(ts)):
            if ts[j] > t0 + 120: return None
            if px[j] <= p * (1 - rule[1] / 100): return j
        return None
    if rule[0] == "nohi":   # 等到 N 秒沒創新高（最多等 10 分）
        a = np.searchsorted(ts, t - 60); H = hw[a:j0 + 1].max(); last = t0
        for j in range(j0 + 1, len(ts)):
            if ts[j] > t0 + 600: return None
            if hw[j] > H: H = hw[j]; last = ts[j]
            elif ts[j] - last >= rule[1]: return j
        return None
def trade(k, j, S=1.0, T=1.5):
    ts, px, hw, lw, ref = day(k); e = px[j]; end = min(ts[j] + 1800, ts[j] - ts[j] % 86400 + 13 * 3600 + 25 * 60)
    up5 = (hw[j + 1:np.searchsorted(ts, ts[j] + 300, side="right")].max(initial=e) - e) / e * 100
    for i in range(j + 1, len(ts)):
        if hw[i] >= e * (1 + S / 100): return up5, -S, "停損"
        if lw[i] <= e * (1 - T / 100): return up5, T, "停利"
        if ts[i] >= end: return up5, (e - px[i]) / e * 100, "時間到"
    return up5, (e - px[-1]) / e * 100, "時間到"
RULES = [("立刻", ("delay", 0)), ("等10秒", ("delay", 10)), ("等30秒", ("delay", 30)), ("等60秒", ("delay", 60)), ("等2分", ("delay", 120)),
         ("跌破燈價0.2%", ("drop", 0.2)), ("跌破燈價0.4%", ("drop", 0.4)), ("30秒沒創新高", ("nohi", 30)), ("60秒沒創新高", ("nohi", 60))]
rows = []
for m in MODES:
    for k, t, p in lamps(m):
        ts, px, hw, lw, ref = day(k)
        if (int(t) % 86400) > 13 * 3600: continue
        j0 = np.searchsorted(ts, t + 5, side="right") - 1
        for rn, r in RULES:
            j = entry(k, t, p, r)
            if j is None: rows.append(dict(mode=m, key=k, t=t, seg=META[k]["seg"], rule=rn, took=False)); continue
            up5, g, how = trade(k, j); up5b, g2, _ = trade(k, j, 0.6, 1.0)
            rows.append(dict(mode=m, key=k, t=t, seg=META[k]["seg"], rule=rn, took=True, slip=(px[j] - px[j0]) / px[j0] * 100, up5=up5,
                             net=g - COST, how=how, net2=g2 - COST, wait=ts[j] - (t + 5)))
E = pd.DataFrame(rows); E.to_pickle(os.path.join(C, "s3_entry.pkl"))
def agg(g):
    x = g[g.took]
    return pd.Series(dict(n=len(g), take=len(x) / len(g) * 100, wait=x.wait.median(), slip=x.slip.mean(), up5=x.up5.median(), up5_75=x.up5.quantile(.75),
                          up05=(x.up5 >= 0.5).mean() * 100, stop=(x.how == "停損").mean() * 100, tp=(x.how == "停利").mean() * 100,
                          net=x.net.mean(), winr=(x.net > 0).mean() * 100, net2=x.net2.mean(), tot=x.net.sum() / g.key.nunique()))
A = E.groupby(["seg", "mode", "rule"], sort=False).apply(agg).reset_index(); A.to_csv(os.path.join(O, "s3_entry.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500)
print(A[A.seg == "驗證"].round(2).to_string())
