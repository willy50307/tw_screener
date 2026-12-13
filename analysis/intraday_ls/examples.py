"""每個主要方案挑 1 賺 1 賠 畫 1 分K"""
import json
from figs import *
import lib
EX = [("SB2", "close"), ("SA2", "close"), ("SA1", "close"), ("SB1", "close"), ("SA3", "hod"), ("LA3", "tp25"), ("LA1", "tp25"), ("LB2", "tp25"), ("LB4", "tp25")]
out = []
for k, e in EX:
    x = sel(CD[k]); x = x[(x.exit == e) & (x.date >= "2026-06-01")]
    wins = x[x.net > 0.5].sort_values("net"); loss = x[x.net < 0].sort_values("net")
    picks = []
    if len(wins): picks.append(wins.iloc[int(len(wins) * 0.6)])
    if len(loss): picks.append(loss.iloc[int(len(loss) * 0.5)])
    for r in picks:
        z = np.load(os.path.join(lib.GRID, f"{r.pool}_{r.code}.npz")); dl = list(z["dates"]); kk = dl.index(r.date)
        d = lib.Day(z["g"][kk].astype(float), z["meta"][kk]); side = int(r.side); i = int(r.et); px = d.O[i]
        stp = None if np.isnan(r.stp) else px * (1 + side * -1 * r.stp / 100)
        tp = {"tp25": 2.5, "tp18": 1.8, "tp30": 3.0}.get(e)
        o = lib.sim(d, side, i, px, stp, tp)
        xt = lib.hm(o[2]); xp = px * (1 + side * o[0] / 100)
        marks = [(lib.hm(i), px, f"{'空' if side < 0 else '買'} {px:g}", "short" if side < 0 else "cover")]
        if stp: marks.append((lib.hm(i), stp, f"停損 {stp:.2f}", "stop"))
        marks.append((xt if o[1] != "close" else "13:30", xp, f"{'補' if side < 0 else '賣'} {xp:.2f}（{o[1].replace('close','收盤').replace('stop','停損').replace('tp','停利')}）", "cover" if side < 0 else "short"))
        nm = CH.NAMES.get(r.code, ""); fn = f"ex_{k}_{r.code}_{r.date}.png"
        CH.plot_day(str(r.code), str(r.date), marks=marks, fname=fn, pc=float(d.pc), lim=float(d.lim) if side > 0 else None,
                    title=f"{k}｜{nm}（{r.code}）{r.date} 1 分K", note=f"{CD[k][1]}：{'賺' if r.net > 0 else '賠'} {r.net:+.2f}%（已扣成本）".replace("≥", "≧"))
        out.append(dict(k=k, code=r.code, name=nm, date=r.date, net=round(r.net, 2), fn=fn))
json.dump(out, open(os.path.join(HERE, "cache", "examples.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(pd.DataFrame(out))
