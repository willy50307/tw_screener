"""新策略實例圖 → fig/new_ex_*.png，說明 → cache/new_examples.json"""
import os, sys, json, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); SA = os.path.dirname(HERE); sys.path.insert(0, SA); os.chdir(SA)
import charts as CH
from feat import limit_up
def ld(k): return pd.read_pickle(os.path.join(SA, "cache", f"new_sel_{k}.pkl"))
PICK = {"G1": 2, "G2": 2, "G3o": 2, "G4": 1, "G5": 2, "G6": 1, "M1": 1, "X1": 1}
OUT = {}
for k, n in PICK.items():
    x = ld(k); x = x.assign(net=x.r - 0.25)
    if k == "G3o": x = x[x.attn >= 2]
    pool = x[(x.pool == "AI") & (x.date >= "2026-09-01")]
    if len(pool) < 4: pool = x[(x.pool == "AI")]
    if len(pool) < 4: pool = x[x.date >= "2026-09-01"]
    pool = pool.sort_values("date")
    w = pool[(pool.net > 0.5) & ~((pool.code == "5475") & (pool.date == "2026-11-16"))]; l = pool[pool.net < -0.5]
    if k.startswith("X"): w = l
    pick = [w.iloc[len(w) * 2 // 3]] if len(w) else []
    if n >= 2 and len(l): pick.append(l.iloc[len(l) // 2])
    OUT[k] = []
    for r in pick:
        name = CH.NAMES.get(r.code, r.code); lim = limit_up(r.pc)
        why = {"stop": "停損", "close": "收盤回補", "time": "時間出場", "tp": "停利"}[r.why]
        marks = [(r.et, r.epx, f"{r.et} 空 {r.epx:g}", "short"), (r.xt if r.why == "stop" else "13:29", r.xpx, f"{why} {r.xpx:g}", "cover")]
        if r.stop == r.stop: marks.append((r.et, r.stop, f"停損 {r.stop:g}", "stop"))
        fn = f"new_ex_{k}_{r.code}_{r.date}.png"
        CH.plot_day(r.code, r.date, marks=marks, fname=fn, pc=r.pc, lim=lim if r.stop >= lim * 0.97 else None,
                    title=f"{name}（{r.code}）{r.date} 1 分K", note=f"{k}：{'賺' if r.net > 0 else '賠'} {r.net:+.2f}%（已扣成本）")
        d = {c: (float(r[c]) if isinstance(r[c], (int, float, np.floating, np.integer)) and r[c] == r[c] else (r[c] if not isinstance(r[c], float) else None)) for c in r.index if c in
             ["code", "date", "et", "epx", "stop", "xpx", "xt", "why", "gap", "pc", "sox", "attn", "mchg", "ret_p", "inst3", "v15", "gm", "mag", "r10", "touch_m", "net", "pool"]}
        d["name"] = name; d["fig"] = fn; OUT[k].append(d)
        print(k, r.code, name, r.date, r.et, r.epx, r.xpx, r.why, round(r.net, 2))
json.dump(OUT, open(os.path.join(SA, "cache", "new_examples.json"), "w", encoding="utf-8"), ensure_ascii=False, default=str)
