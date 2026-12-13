from ana import *
FEATS = dict(gap=[-11, -3, -1, 0, 1, 2, 3, 5, 7, 11], r_op=[-20, -4, -2, -1, 0, 1, 2, 4, 20], r_pc=[-11, -5, -2, 0, 2, 4, 6, 8, 11],
             dhod=[-1, 0.5, 1, 2, 3, 5, 30], dlod=[-1, 0.5, 1, 2, 3, 5, 30], mk_op=[-20, -1.5, -0.5, 0, 0.5, 1.5, 20], mk_pc=[-20, -2, -0.5, 0, 0.5, 2, 20],
             ret_p=[-11, -5, -2, 0, 2, 5, 9.3, 11], val_p=[0, 3, 10, 30, 1e9], et=[0, 30, 60, 90, 120, 150, 180, 210, 240, 270])
def scan(pool, side, exits, minn=150):
    X = T[(T.pool == pool) & (T.side == side) & T.exit.isin(exits) & ~T.rule.str.startswith("S0_")].copy()
    X["rs"] = X.r_pc - X.mk_pc; FE = dict(FEATS, rs=[-30, -4, -2, 0, 2, 4, 6, 30])
    out = []
    for (r, e), g in X.groupby(["rule", "exit"]):
        for f, bins in FE.items():
            b = pd.cut(g[f], bins)
            for k, h in g.groupby(b, observed=True):
                B = h[h.per == "B"].net; S = h[h.per == "S"].net
                if len(B) >= minn and len(S) >= minn * 0.4 and B.mean() > 0 and S.mean() > 0:
                    out.append(dict(rule=r, exit=e, feat=f, bin=str(k), n=len(h), avg=h.net.mean(), win=(h.net > 0).mean() * 100, B_n=len(B), B=B.mean(), S_n=len(S), S=S.mean()))
    return pd.DataFrame(out)
if __name__ == "__main__":
    pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500)
    a = scan("HOT", -1, ["close", "st", "s15", "st_tp2"])
    print("== 放空：兩段都正的單一條件切片"); print(a.sort_values("avg", ascending=False).round(2).to_string() if len(a) else "none")
    b = scan("HOT", 1, ["tp18", "tp25", "tp30", "sl1_cl", "st_tp25"])
    print("== 做多"); print(b.sort_values("avg", ascending=False).round(2).to_string() if len(b) else "none")
