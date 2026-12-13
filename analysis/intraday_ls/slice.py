import sys
from ana import *
def sl(X, col, bins, label=None):
    X = X.assign(b=pd.cut(X[col], bins))
    g = X.groupby(["b", "per"], observed=True).net.agg(["count", "mean"]).unstack("per")
    g2 = X.groupby("b", observed=True).net.agg(["count", "mean", lambda s: (s > 0).mean() * 100])
    g2.columns = ["n", "avg", "win"]
    return pd.concat([g2, g], axis=1).round(2)
if __name__ == "__main__":
    pd.set_option("display.width", 250)
    H = T[(T.pool == "HOT")]
    for t in ("S0_11:00", "S0_12:00", "S0_13:00"):
        X = H[(H.rule == t) & (H.exit == "close")].copy(); X["rs"] = X.r_pc - X.mk_pc
        print("=====", t)
        print("--個股離昨收 r_pc"); print(sl(X, "r_pc", [-11, -5, -2, 0, 2, 5, 8, 11]))
        print("--相對大盤代理 rs"); print(sl(X, "rs", [-30, -4, -2, 0, 2, 4, 6, 30]))
        print("--離當日高 dhod"); print(sl(X, "dhod", [-1, 0.3, 1, 2, 4, 30]))
        W_ = X[(X.mk_pc <= -0.5)]
        print("--大盤代理弱(≤-0.5%)時，個股 r_pc"); print(sl(W_, "r_pc", [-11, -2, 0, 2, 5, 11]))
        print("--大盤代理弱 且個股≥0 且均價上，dhod"); print(sl(W_[(W_.r_pc >= 0) & (W_.abv == 1)], "dhod", [-1, 0.5, 1.5, 3, 30]))
