"""推13a 放空 × 跳空 SOP：win（09:30 時窗）、fin（收盤最終）、now（燈亮當下已知狀態）＋H2 個股跌破自己開盤價 → out/gap_*.csv"""
import os, sys, json, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8"); pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
from gap_sop import table, state_at
HERE = os.path.dirname(os.path.abspath(__file__)); O = os.path.join(HERE, "out")
T = pd.read_pickle(os.path.join(HERE, "cache", "trades.pkl")).sort_values("t"); T["first"] = ~T.duplicated("key")
SL = json.load(open(os.path.join(HERE, "cache", "slots.json"), encoding="utf-8"))
T["s_open"] = T.key.map(lambda k: SL[k]["slots"][0][1]); T["below_open"] = T.e < T.s_open
res = {}
for G in (0.3, 0.5):
    D, B = table(G)
    T[f"win{G}"] = T.d.map(D.win); T[f"fin{G}"] = T.d.map(D.fin)
    T[f"now{G}"] = [state_at(B, D, d, t, G) for d, t in zip(T.d, T.t)]
T.to_pickle(os.path.join(HERE, "cache", "trades_gap.pkl"))
def mdd(x): c = np.cumsum(x); return (np.maximum.accumulate(np.r_[0, c])[1:] - c).max()
def st(g, tp=3.0):
    x = g[f"net{tp}"].values; w, l = x[x > 0].sum(), -x[x < 0].sum(); dm = g.groupby("d")[f"net{tp}"].mean()
    return pd.Series(dict(天=g.d.nunique(), 賺天=(dm > 0).sum(), 筆=len(g), 勝率=(x > 0).mean() * 100, 平均=x.mean(), PF=w / l if l else np.inf,
                          累計=x.sum(), MDD=mdd(x), 停損=(g[f"how{tp}"] == "停損").mean() * 100, 每日平均=dm.mean()))
out = []
for col in ("win0.3", "fin0.3", "now0.3", "win0.5", "fin0.5"):
    for nm, sub in [("全部", T), ("不含12/16", T[T.d != "20261216"]), ("第一顆", T[T["first"]])]:
        for tp in (2.5, 3.0, 3.5):
            A = sub.groupby(col).apply(st, tp=tp); A["分類"] = col; A["樣本"] = nm; A["停利"] = tp; out.append(A.reset_index().rename(columns={col: "SOP"}))
            if tp == 3.0 and nm != "第一顆": print(f"\n== {col} {nm} 停利3"); print(A.drop(columns=["分類", "樣本", "停利"]).round(2).to_string())
pd.concat(out).round(3).to_csv(os.path.join(O, "gap_stats.csv"), index=False, encoding="utf-8-sig")
# H2
print("\n== H2 個股跌破自己開盤價")
for nm, sub in [("全部", T), ("不含12/16", T[T.d != "20261216"])]:
    print(nm); print(sub.groupby("below_open").apply(st).round(2).to_string())
    print(sub.groupby(["now0.3", "below_open"]).apply(st)[["天", "筆", "勝率", "平均", "PF"]].round(2).to_string())
