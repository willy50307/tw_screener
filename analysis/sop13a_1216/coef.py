import os, sys, numpy as np, pandas as pd
class Fit:
    pass
def ols(sub, xcols, w=None):
    X = np.column_stack([np.ones(len(sub))] + [sub[c].values.astype(float) for c in xcols]); y = sub.y.values
    w = np.ones(len(y)) if w is None else np.asarray(w, float); W = np.sqrt(w)
    Xw, yw = X * W[:, None], y * W; b = np.linalg.lstsq(Xw, yw, rcond=None)[0]; e = yw - Xw @ b
    B = np.linalg.pinv(Xw.T @ Xw); M = np.zeros_like(B)
    for d in np.unique(sub.d):
        m = (sub.d == d).values; s_ = Xw[m].T @ e[m]; M += np.outer(s_, s_)
    G = len(np.unique(sub.d)); V = B @ M @ B * G / max(G - 1, 1); f = Fit()
    names = ["截距"] + xcols; f.params = pd.Series(b, names); f.tvalues = pd.Series(b / np.sqrt(np.diag(V)), names)
    f.rsquared = 1 - (e ** 2).sum() / ((yw - np.average(y, weights=w) * W) ** 2).sum()
    f.summary = lambda: pd.DataFrame(dict(係數=f.params, t=f.tvalues)).round(3).to_string(); return f
sys.stdout.reconfigure(encoding="utf-8"); pd.set_option("display.width", 250)
HERE = os.path.dirname(os.path.abspath(__file__)); O = os.path.join(HERE, "out")
T = pd.read_pickle(os.path.join(HERE, "cache", "trades.pkl")); T["y"] = T["net3.0"]; T["first"] = ~T.sort_values("t").duplicated("key")
T["sop"] = pd.Categorical(T.sop, ["趨勢空", "拉高回落", "趨勢多", "破底翻"])
res = []
for nm, sub in [("全部燈", T), ("不含12/16", T[T.d != "20261216"])]:
    w = 1 / sub.groupby("d").y.transform("size")   # 每天權重一樣（避免 12/16 761 筆壓過一切）
    sub = sub.copy()
    for c in ["拉高回落", "趨勢多", "破底翻"]: sub[c] = (sub.sop == c).astype(float)
    cs = [c for c in ["拉高回落", "趨勢多", "破底翻"] if sub[c].sum() > 0]
    m = ols(sub, cs, w); m2 = ols(sub, ["oc"], w); m3 = ols(sub, ["tx_hold"]); m4 = ols(sub, ["tx_rest"])
    for mm, lab in [(m, "SOP（基準＝趨勢空，每天權重相同）"), (m2, "台指日盤漲跌%（每天權重相同）"), (m3, "持有期間台指漲跌%"), (m4, "燈後到收盤台指漲跌%")]:
        print(f"\n=== {nm} {lab}  R2={mm.rsquared:.3f}\n" + mm.summary())
    for mm, lab in [(m, "SOP"), (m2, "台指日盤漲跌%"), (m3, "持有期間台指漲跌%"), (m4, "燈後到收盤台指漲跌%")]:
        for p in mm.params.index: res.append(dict(樣本=nm, 模型=lab, 變數=p, 係數=mm.params[p], t=mm.tvalues[p], R2=mm.rsquared))
pd.DataFrame(res).round(3).to_csv(os.path.join(O, "coef.csv"), index=False, encoding="utf-8-sig")
# 盤中可知：燈亮當下台指期狀態
def g(sub, col, bins, labels):
    x = sub.assign(b=pd.cut(sub[col], bins, labels=labels)).groupby("b", observed=True).apply(lambda g: pd.Series(dict(
        天數=g.d.nunique(), 筆=len(g), 勝率=(g.y > 0).mean() * 100, 平均=g.y.mean(), PF=g.y[g.y > 0].sum() / -g.y[g.y < 0].sum(), 每日平均=g.groupby("d").y.mean().mean())))
    return x
R = []
for nm, sub in [("全部", T), ("不含12/16", T[T.d != "20261216"])]:
    for col, bins, lab in [("tx_from_lo", [-1, 0.3, 0.7, 1.2, 2, 99], ["離低<0.3%", "0.3–0.7%", "0.7–1.2%", "1.2–2%", "≥2%"]),
                           ("tx_vs_open", [-99, -1.5, -0.5, 0, 0.5, 99], ["<-1.5%", "-1.5~-0.5%", "-0.5~0%", "0~0.5%", "≥0.5%"]),
                           ("tx_30", [-99, -0.5, -0.1, 0.1, 0.5, 99], ["30分跌>0.5%", "-0.5~-0.1", "平", "0.1~0.5", "30分漲>0.5%"])]:
        x = g(sub, col, bins, lab); print(f"\n-- {nm} {col}\n", x.round(2).to_string()); x["樣本"] = nm; x["欄"] = col; R.append(x.reset_index())
pd.concat(R).round(3).to_csv(os.path.join(O, "realtime.csv"), index=False, encoding="utf-8-sig")
t = T[T.d == "20261216"].assign(h=lambda x: x.hm.str[:4] + "0")
print(t.assign(h=pd.cut(t.t % 86400 / 3600, [9, 9.5, 9.84, 10.25, 11, 13.1])).groupby("h", observed=True).y.agg(["size", "mean", lambda v: (v > 0).mean() * 100]).round(2))
