"""兩個條件交叉：四個子期間（2~4月、5~8月、9~10月、11~12月）都要正才列出"""
import itertools
from ana import *
T = T[T.pool == "HOT"].copy()
T["q"] = pd.cut(pd.to_datetime(T.date), pd.to_datetime(["2026-01-01", "2026-05-01", "2026-08-29", "2026-10-31", "2027-01-01"]), labels=["Q1", "Q2", "Q3", "Q4"]).astype(str)
T["rs"] = T.r_pc - T.mk_pc; T["plu"] = T.plu.clip(upper=2)
FE = dict(gap=[-11, -3, -1, 0, 1, 2, 3, 5, 11], r_op=[-20, -3, -1, 0, 1, 3, 20], r_pc=[-11, -4, -1, 1, 4, 7, 11],
          dhod=[-1, 0.5, 1.5, 3, 30], dlod=[-1, 0.5, 1.5, 3, 30], mk_op=[-20, -1, 0, 1, 20], mk_pc=[-20, -1, 0, 1, 20],
          ret_p=[-11, -3, 0, 3, 9.3, 11], ret5p=[-100, -5, 0, 5, 15, 30, 1000], cvr=[0, 0.3, 0.6, 1, 2, 100], rng=[0, 2, 4, 7, 30],
          rs=[-30, -3, 0, 3, 30], abv=[-1, 0.5, 2], plu=[-1, 0.5, 1.5, 3], et=[0, 15, 60, 120, 180, 270], val_p=[0, 3, 10, 1e9])
def run(side, exits, minq=40):
    X = T[(T.side == side) & T.exit.isin(exits) & ~T.rule.str.startswith("S0_")]
    out = []
    for (r, e), g in X.groupby(["rule", "exit"]):
        B = {f: pd.cut(g[f], b) for f, b in FE.items()}
        for f1, f2 in itertools.combinations(FE, 2):
            for (k1, k2), h in g.groupby([B[f1], B[f2]], observed=True):
                if len(h) < minq * 4: continue
                qm = h.groupby("q").net.agg(["count", "mean"])
                if len(qm) < 4 or (qm["count"] < minq).any() or (qm["mean"] <= 0).any(): continue
                out.append(dict(rule=r, exit=e, c1=f"{f1}{k1}", c2=f"{f2}{k2}", n=len(h), avg=h.net.mean(), win=(h.net > 0).mean() * 100,
                                qmin=qm["mean"].min(), **{q: round(v, 2) for q, v in qm["mean"].items()}, days=h.date.nunique()))
    return pd.DataFrame(out)
if __name__ == "__main__":
    pd.set_option("display.width", 300); pd.set_option("display.max_rows", 1000); pd.set_option("display.max_colwidth", 40)
    a = run(-1, ["close", "st", "st_tp2"])
    a.to_pickle(os.path.join(HERE, "cache", "scan2_short.pkl"))
    print("== 放空", len(a)); print(a.sort_values("qmin", ascending=False).head(80).round(2).to_string())
    b = run(1, ["tp18", "tp25", "tp30", "sl1_cl", "tp25_t11", "st_tp25"])
    b.to_pickle(os.path.join(HERE, "cache", "scan2_long.pkl"))
    print("== 做多", len(b)); print(b.sort_values("qmin", ascending=False).head(80).round(2).to_string())
