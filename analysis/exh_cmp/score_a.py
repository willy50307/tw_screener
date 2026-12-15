"""a 版評分＋挑選：每個基底模式 13 種變化，只用調參段挑（反彈頂抓得多、但在頂／勝率／15分跌不能掉太多），驗證段報告。
→ out/score_a.csv（全部變化）、out/pick_a.csv（每個基底挑到的 a 版）"""
import json, os, sys, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
import score as S                       # Day、sub、META
LA = json.load(open(os.path.join(HERE, "cache", "lamps_a.json"), encoding="utf-8"))["ev"]
for _f in ("lamps_a2.json", "lamps_a3.json"):
    _p2 = os.path.join(HERE, "cache", _f)
    if os.path.exists(_p2):
        for k, o in json.load(open(_p2, encoding="utf-8"))["ev"].items(): LA[k].update(o)
TT = pd.read_pickle(os.path.join(HERE, "cache", "tops_typed.pkl"))
VARS = {v["id"]: v for v in json.load(open(os.path.join(HERE, "cache", "vars_a.json")))}
B = pd.read_csv(os.path.join(HERE, "out", "base.csv")).query("side == 'o'").set_index("seg")
KEYS = list(LA); META = S.META
D = {k: S.Day(k, "o") for k in KEYS}
rows = []
for k in KEYS:
    for m, evs in LA[k].items():
        for kind, s, t, p, _ in evs:
            if kind == "exh":
                d = D[k]; j = max(np.searchsorted(d.ts, t, side="right") - 1, 1)
                rows.append(dict(mode=m, key=k, t=t, rebL=(d.hw[:j].max() - d.px[j]) / d.ref * 100 >= 1.5, **d.out(t)))
O = pd.DataFrame(rows); O["seg"] = O.key.map(lambda k: META[k]["seg"]); O["sub"] = O.key.map(S.sub)
O = O.merge(TT[["key", "t", "typ", "vwt"]].rename(columns={"t": "top_id"}), on=["key", "top_id"], how="left")
O.to_pickle(os.path.join(HERE, "cache", "lamp_out_a.pkl"))
ND = {"調參": sum(1 for k in KEYS if META[k]["seg"] == "調參")}; ND["驗證"] = len(KEYS) - ND["調參"]
res = []
for m, g in O.groupby("mode"):
    for seg in ("調參", "驗證"):
        x = g[g.seg == seg]; T = TT[TT.seg == seg]; c = set(zip(x[x.top].key, x[x.top].top_id))
        cat = lambda typ: np.mean([(a, b) in c for a, b in zip(T[T.typ == typ].key, T[T.typ == typ].t)]) * 100
        res.append(dict(mode=m, base=m.split("a_")[0], var=m.split("a_")[1] if "a_" in m else "原版", seg=seg, n=len(x), perday=len(x) / ND[seg],
                        top=x.top.mean() * 100, catch=len(c) / len(T) * 100, c_main=cat("主峰"), c_reb=cat("反彈頂"),
                        reb_n=x.rebL.sum() / ND[seg], reb_top=x[x.rebL].top.mean() * 100, main_top=x[~x.rebL].top.mean() * 100, gap=x.gap.median(), r15=x.r15.mean(), r15x=x.r15.mean() - B.loc[seg, "r15"],
                        win=x.win.mean() * 100, wash=x.wash.mean() * 100, cont=x.cont.mean() * 100))
A = pd.DataFrame(res); A.to_csv(os.path.join(HERE, "out", "score_a.csv"), index=False, encoding="utf-8-sig")
# 挑選（只看調參段）
t = A[A.seg == "調參"].set_index("mode"); picks = []
for b in ["p15", "p10", "p19", "p28", "p03", "p13", "p09", "p25"]:
    o = t.loc[b]; c = t[(t.base == b) & (t["var"] != "原版")]
    ok = c[(c.top >= o.top - 8) & (c.win >= o.win - 6) & (c.r15x >= o.r15x - 0.3)]
    pick = (ok if len(ok) else c).sort_values(["c_reb", "top"], ascending=False).index[0]
    picks.append(dict(base=b, pick=pick, var=t.loc[pick, "var"], ok=len(ok) > 0, **{k: VARS[t.loc[pick, "var"]].get(k) for k in ("rs", "a2", "vpf", "rearm", "vwg", "rx", "armx")}))
P = pd.DataFrame(picks); P.to_csv(os.path.join(HERE, "out", "pick_a.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250)
print(P.to_string())
sel = A[A["mode"].isin(list(P.base) + list(P.pick))]
print(sel.pivot_table(index="mode", columns="seg", values=["n", "top", "catch", "c_main", "c_reb", "reb_top", "win", "r15x"]).round(1).to_string())
