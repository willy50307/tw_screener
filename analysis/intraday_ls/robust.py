from cand import *
PICK = [("SA1", "close"), ("SA2", "close"), ("SA3", "hod"), ("SA4", "hod"), ("SA5", "hod"), ("SA6", "close"), ("SB1", "close"), ("SB2", "close"), ("SB3", "hod"),
        ("LA1", "tp25"), ("LA2", "tp25"), ("LA3", "tp25"), ("LA4", "tp25"), ("LB1", "tp25"), ("LB2", "tp25"), ("LB4", "tp25")]
CD = {c[0]: c for c in CANDS}
if __name__ == "__main__":
    pd.set_option("display.width", 300)
    rows = []; mon = {}
    for k, e in PICK:
        x = sel(CD[k]); x = x[x.exit == e]
        x = x.assign(mo=x.date.str[5:7])
        m = x.groupby("mo").net.mean(); mon[f"{k}_{e}"] = m
        cs = x.groupby("code").net.sum().sort_values(ascending=False)
        trim = x.net[x.net < x.net.quantile(0.95)].mean()
        dm = x.groupby("date").net.mean()
        rows.append(dict(k=k, e=e, n=len(x), codes=x.code.nunique(), top5share=cs.head(5).sum() / x.net.sum() * 100 if x.net.sum() > 0 else np.nan,
                         trim95=trim, worst=x.net.min(), best=x.net.max(), mpos=(m > 0).sum(), mtot=len(m), dayavg=dm.mean(), topday_share=dm.sort_values().tail(5).sum() / dm.sum() * 100 if dm.sum() > 0 else np.nan))
    print(pd.DataFrame(rows).round(2).to_string())
    print(pd.DataFrame(mon).round(2).to_string())
