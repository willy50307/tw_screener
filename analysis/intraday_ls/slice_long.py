from scan2 import *
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 2000)
def tab(X, f):
    X = X.assign(b=pd.cut(X[f], FE[f]))
    a = X.groupby(["rule", "b"], observed=True).net.agg(n="count", avg="mean", win=lambda s: (s > 0).mean() * 100)
    q = X.groupby(["rule", "b", "q"], observed=True).net.mean().unstack("q")
    g = a.join(q); return g[g.n >= 150]
if __name__ == "__main__":
    ex = sys.argv[1] if len(sys.argv) > 1 else "tp25"
    X = T[(T.side == 1) & (T.exit == ex)]
    for f in ["gap", "plu", "ret_p", "ret5p", "cvr", "rs", "r_pc", "et", "mk_op", "rng"]:
        g = tab(X, f); g = g[g.avg > -0.15]
        print("=====", f); print(g.round(2).to_string())
