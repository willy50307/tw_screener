import os, sys, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8"); pd.set_option("display.width", 250)
HERE = os.path.dirname(os.path.abspath(__file__)); O = os.path.join(HERE, "out")
T = pd.read_pickle(os.path.join(HERE, "cache", "trades.pkl")).sort_values("t")
T["first"] = ~T.duplicated("key")
def mdd(x):
    c = np.cumsum(x); return (np.maximum.accumulate(np.r_[0, c])[1:] - c).max()
def st(g, T_):
    x = g[f"net{T_}"].values; w, l = x[x > 0].sum(), -x[x < 0].sum()
    dm = g.groupby("d")[f"net{T_}"].mean()
    return pd.Series(dict(天數=g.d.nunique(), 筆數=len(g), 勝率=(x > 0).mean() * 100, 平均=x.mean(), 獲利因子=w / l if l else np.inf,
                          累計=x.sum(), 最大回撤=mdd(x), 停利率=(g[f"how{T_}"] == "停利").mean() * 100, 停損率=(g[f"how{T_}"] == "停損").mean() * 100,
                          每日平均=dm.mean(), 賺錢天=(dm > 0).sum()))
out = {}
for nm, sub in [("全部燈", T), ("每檔每天第一顆", T[T["first"]])]:
    for col in ("sop", "sop2"):
        for T_ in (2.5, 3.0, 3.5):
            A = sub.groupby(col).apply(st, T_=T_); A.loc["全部"] = st(sub, T_)
            out[(nm, col, T_)] = A
            if col == "sop" or T_ == 3.0: print(f"\n== {nm} / {col} / 停利 {T_}%"); print(A.round(2).to_string())
    print(f"\n== {nm} 不含 12/16 / sop / 3.0"); A = sub[sub.d != "20261216"].groupby("sop").apply(st, T_=3.0); print(A.round(2).to_string())
pd.concat({f"{a}|{b}|{c}": v for (a, b, c), v in out.items()}).round(3).to_csv(os.path.join(O, "sop_stats.csv"), encoding="utf-8-sig")
# 每天
Dd = T.groupby(["d", "sop", "sop2"]).apply(lambda g: pd.Series(dict(檔=g.key.nunique(), 筆=len(g), 勝率=(g["net3.0"] > 0).mean() * 100, 平均=g["net3.0"].mean(),
      第一顆平均=g[g["first"]]["net3.0"].mean(), 台指日盤=g.oc.iloc[0]))).reset_index()
Dd.round(2).to_csv(os.path.join(O, "by_day.csv"), index=False, encoding="utf-8-sig"); print(Dd.round(2).to_string())
