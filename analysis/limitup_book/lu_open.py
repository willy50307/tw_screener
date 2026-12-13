"""開盤前 5 分鐘（09:00~09:05）的五檔與成交：之後碰到漲停的 vs 沒碰到的"""
from common import *
rows = []
for key, df in G.items():
    d = D.loc[key]; f = feats(df); t0 = d.d0 + 9 * 3600; ref = d.ref
    r = dict(key=key, day=d.day, code=d.code, name=d["name"], gap=d.gap, touch=d.touch, hi=d.hi,
             t_touch=(d.t_touch - t0) / 60 if d.touch else np.nan)
    for w in (1, 3, 5):
        x = f[(f.t >= t0) & (f.t < t0 + 60 * w)]
        r[f"of{w}"] = x.ov.sum() / max(x.ov.sum() + x.iv.sum(), 1)
        px = df.px.values[(df.t.values < t0 + 60 * w)]
        r[f"r{w}"] = (px[-1] / d.open - 1) * 100 if len(px) else np.nan
        for c in ("imb", "sb", "sa", "b1", "a1", "agap", "bgap", "spread"): r[f"{c}{w}"] = x[c].mean()
        r[f"awall{w}"] = (x.amax >= 5).mean(); r[f"bwall{w}"] = (x.bmax >= 5).mean()
        r[f"nt{w}"] = x.nt.sum() / (60 * w); r[f"qmax{w}"] = x.qmax.max()
        r[f"okn{w}"] = x.ok.sum()
    rows.append(r)
O = pd.DataFrame(rows); O.to_pickle(os.path.join(HERE, "cache", "open.pkl"))
O["grp"] = np.where(O.gap >= 9.5, "開盤就漲停", np.where(O.touch, "之後碰漲停", np.where(O.hi >= 5, "漲>=5%沒碰", "其他")))
pd.set_option("display.width", 250)
cols = ["gap", "r1", "r3", "r5", "of1", "of3", "of5", "imb1", "imb3", "imb5", "a15", "b15", "sa5", "sb5", "agap1", "agap5", "bgap5", "spread5", "awall5", "bwall5", "nt5", "qmax5"]
print(O.groupby("grp")[cols].median().round(2).T.to_string())
print(O.groupby("grp").size())
L = O[O.grp == "之後碰漲停"].sort_values("t_touch")
print(L[["day", "code", "name", "gap", "t_touch", "r5", "of5", "imb5", "agap5", "a15", "b15"]].round(2).to_string())
