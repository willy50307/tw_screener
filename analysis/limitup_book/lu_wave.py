"""拉漲停那一波：起點（碰漲停前 30 分內最低點）→ 第一次碰漲停。
對照：同樣漲 >=3% 但沒碰漲停就回頭的波段（book_rally 的 2% zigzag 高點，前一個低點到它漲 >=3%）。
兩種都對齊「波段頂（碰漲停那一秒／失敗波段的高點）」和「波段起點」，每 10 秒平均。"""
from common import *
P = pd.read_pickle(os.path.join(HERE, "..", "book_rally", "cache", "piv.pkl")).sort_values(["key", "t"])
FE = ["imb", "sb", "sa", "b1", "a1", "amax", "bmax", "agap", "spread"]
ev = []
for key, df in G.items():
    d = D.loc[key]
    if d.gap >= 9.5: continue
    f = feats(df); ref, lim = d.ref, d.lim
    px = df.px.values; t = df.t.values
    if d.touch:
        j = np.searchsorted(t, d.t_touch); j0 = max(0, j - 1800)
        a = j0 + int(np.argmin(px[j0:j + 1]))
        ev.append(dict(key=key, kind="LU", ts=t[a], te=d.t_touch, rise=(lim - px[a]) / ref * 100))
    p = P[P.key == key].reset_index(drop=True)
    for i in range(1, len(p)):
        if p.kind[i] != "H" or p.kind[i - 1] != "L": continue
        rise = (p.p[i] - p.p[i - 1]) / ref * 100
        if rise < 3 or p.p[i] >= lim - 1e-6: continue
        if d.touch and p.t[i] > d.t_touch - 60: continue      # 漲停之後的不算
        ev.append(dict(key=key, kind="FAIL", ts=p.t[i - 1], te=p.t[i], rise=rise))
E = pd.DataFrame(ev); print(E.groupby("kind").rise.describe().round(2))
rows = []
for e in E.itertuples():
    df = G[e.key]; f = feats(df); f["of"] = f.ov.rolling(30, min_periods=1).sum() / (f.ov.rolling(30, min_periods=1).sum() + f.iv.rolling(30, min_periods=1).sum()).replace(0, np.nan)
    f["ntr"] = f.nt.rolling(30, min_periods=1).mean(); f["vr"] = f.v.rolling(30, min_periods=1).sum() / df.attrs["med"]
    f["pxr"] = (f.px / D.loc[e.key].ref - 1) * 100
    for anc, t0, lo, hi in (("top", e.te, -900, 0), ("start", e.ts, -300, 600)):
        x = f[(f.t >= t0 + lo) & (f.t <= t0 + hi)].copy(); x["rel"] = ((x.t - t0) // 10 * 10).astype(int)
        x["kind"] = e.kind; x["anc"] = anc; x["eid"] = e.Index
        x["pxr"] = x.pxr - (f.pxr[f.t <= t0].iloc[-1] if (f.t <= t0).any() else 0)
        rows.append(x[["rel", "kind", "anc", "eid", "pxr", "of", "ntr", "vr", "qmax"] + FE])
Z = pd.concat(rows); Z.to_pickle(os.path.join(HERE, "cache", "wave.pkl")); E.to_pickle(os.path.join(HERE, "cache", "wave_ev.pkl"))
pd.set_option("display.width", 250)
C = ["pxr", "of", "ntr", "vr", "qmax"] + FE
for anc, bins, labs in (("top", [-901, -600, -300, -120, -60, -20, 1], ["-15~-10分", "-10~-5分", "-5~-2分", "-2~-1分", "-60~-20秒", "最後20秒"]),
                        ("start", [-301, -1, 120, 300, 601], ["起點前5分", "起點~2分", "2~5分", "5~10分"])):
    z = Z[Z.anc == anc]; w = pd.cut(z.rel, bins, labels=labs)
    # 每個事件先平均再取中位數
    g = z.groupby(["kind", w, "eid"], observed=True)[C].mean().groupby(["kind", "rel"], observed=True).median()
    print("====", anc); print(g.round(2).T.to_string())
