"""A 層：特定分點前一天大買 → 今天高點後跌幅（熱門池 1 分K，分點資料 2026-04-23 起）→ out/a_branch.csv
每個分點：前一天在「買超前 15」且買超 ≥ 當天成交量 3% 的事件。前段 04/23~08/31、後段 09/01~。
同時算：這分點今天在賣超前 15 的比例（倒貨率）。"""
import os, sys, sqlite3, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
import lib
sys.path.insert(0, os.path.join(lib.HERE, "..", ".."))
import chips
U = pd.read_pickle("cache/u.pkl") if os.path.exists("cache/u.pkl") else lib.universe()
con = sqlite3.connect(os.path.join(lib.HERE, "..", "..", "data", "stocks.db"))
codes = ",".join(f"'{c}'" for c in U.code.unique())
br = pd.read_sql(f"select code,date,side,branch,buy,sell from broker where code in ({codes})", con)
br["net"] = br.buy - br.sell; br["nm"] = br.branch.map(chips.norm)
px = pd.read_sql(f"select code,date,volume from prices where date>='2026-04-01' and code in ({codes})", con); px["vol"] = px.volume / 1000
dates = sorted(px.date.unique()); nxt = dict(zip(dates[:-1], dates[1:]))
br = br.merge(px[["code", "date", "vol"]], on=["code", "date"])
br["pct"] = br.net / br.vol * 100
buy = br[(br.side == "B") & (br.pct >= 3)].copy(); buy["date_n"] = buy.date.map(nxt)
sell_n = br[br.side == "S"][["code", "date", "nm"]].assign(dump=1)
buy = buy.merge(sell_n.rename(columns={"date": "date_n"}), on=["code", "date_n", "nm"], how="left")
buy["dump"] = buy.dump.fillna(0)
E = buy.merge(U[["code", "date", "DD", "exc", "big", "small", "P2", "t1", "s1r"]].rename(columns={"date": "date_n"}), on=["code", "date_n"])
dtset = set(chips._dt_list())
rows = []
for nm, x in E.groupby("nm"):
    if len(x) < 25: continue
    a, b = x[~x.P2], x[x.P2]
    rows.append(dict(分點=nm, 隔日沖名單=nm in dtset, n=len(x), 前n=len(a), 後n=len(b), DD=x.DD.mean(), 大=x.big.mean() * 100, 小=x.small.mean() * 100,
                     扣基準=x.exc.mean(), 前扣=a.exc.mean(), 後扣=b.exc.mean(), 隔天倒貨率=x.dump.mean() * 100, 空收盤=x[x.t1].s1r.mean()))
R = pd.DataFrame(rows).sort_values("扣基準", ascending=False)
R["穩定"] = R.apply(lib.stable, axis=1)
R.to_csv("out/a_branch.csv", index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250); print(len(E), "事件", len(R), "個分點（≥25 次）")
print(R.round(2).head(25).to_string(index=False)); print(R.round(2).tail(10).to_string(index=False))
# 倒貨率高的分點合起來
for thr in (30, 50):
    good = set(R[R.隔天倒貨率 >= thr].分點)
    x = E[E.nm.isin(good)]
    print(f"倒貨率≥{thr}% 的分點 {len(good)} 個：n={len(x)} DD={x.DD.mean():.2f} 扣={x.exc.mean():+.2f} 前{x[~x.P2].exc.mean():+.2f} 後{x[x.P2].exc.mean():+.2f}")
x = E[E.nm.isin(dtset)]; print(f"隔日沖名單：n={len(x)} DD={x.DD.mean():.2f} 扣={x.exc.mean():+.2f}")
x = E[~E.nm.isin(dtset)]; print(f"非名單：n={len(x)} DD={x.DD.mean():.2f} 扣={x.exc.mean():+.2f}")
# 用前段挑分點、後段驗（避免事後挑）：前段 ≥15 次、扣基準 ≥ 前段「有分點資料」平均 +0.5
base1 = E[~E.P2].exc.mean(); base2 = E[E.P2].exc.mean()
p1 = E[~E.P2].groupby("nm").agg(n=("exc", "size"), exc=("exc", "mean"), dump=("dump", "mean"))
sel = p1[(p1.n >= 15) & (p1.exc >= base1 + 0.5)].index
x2 = E[E.P2 & E.nm.isin(sel)]; o2 = E[E.P2 & ~E.nm.isin(sel)]
print(f"分點事件平均扣基準 前段 {base1:+.2f} 後段 {base2:+.2f}")
print(f"前段挑出 {len(sel)} 個分點 → 後段 n={len(x2)} 扣={x2.exc.mean():+.2f} 大={x2.big.mean()*100:.1f}%；其他分點 n={len(o2)} 扣={o2.exc.mean():+.2f} 大={o2.big.mean()*100:.1f}%")
sel2 = p1[(p1.n >= 15) & (p1.dump >= 0.6)].index
x2 = E[E.P2 & E.nm.isin(sel2)]; o2 = E[E.P2 & ~E.nm.isin(sel2)]
print(f"前段隔天倒貨率≥60% 的 {len(sel2)} 個 → 後段 n={len(x2)} 扣={x2.exc.mean():+.2f}；其他 n={len(o2)} 扣={o2.exc.mean():+.2f}")
pd.Series(sorted(sel)).to_csv("out/a_branch_sel.csv", index=False, encoding="utf-8-sig")
