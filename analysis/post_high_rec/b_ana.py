"""B 層：錄影實際燈號（8 個較準模式合併、同檔 10 分內只算第一顆）× 過熱分數 → out/b_hot.csv"""
import sys, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
X = pd.read_pickle("cache/bsig.pkl")
B = lambda s: s.fillna(False).astype(bool)
def hot(U):
    H = [U.att_1 == 1, U.turn_1 >= 10, U.ret5_1 >= 20, U.bias20_1 >= 15, U.vr5_1 >= 3, B(U.nh20_1), U.rng_1 >= 10, U.mchg_p_1 >= 10,
         U.dt_p_1 >= 5, U.nlu_1 >= 1, B(U.touch_1) & ~B(U.lu_1)]
    return sum(B(pd.Series(h, index=U.index)).astype(int) for h in H)
X["hot"] = hot(X)
X["big"] = X.mfe >= 3; X["small"] = X.mfe < 1.5
X["exc_rc"] = X.rc - X.groupby("day").rc.transform("mean"); X["exc_mfe"] = X.mfe - X.groupby("day").mfe.transform("mean")
X["early"] = X.tod < 10 * 3600
def st(x):
    return dict(n=len(x), 檔日=x.key.nunique(), 天=x.day.nunique(), 最深=x.mfe.mean(), 中位=x.mfe.median(), 深3=x.big.mean() * 100, 淺15=x.small.mean() * 100,
                收盤補=x.rc.mean(), 勝=(x.rc > 0).mean() * 100, 十五分=x.r15.mean(), 反向=x.mae.median(), 扣同日收盤=x.exc_rc.mean(), 扣同日最深=x.exc_mfe.mean(),
                非1215=x[x.day != "20261215"].rc.mean(), n非1215=(x.day != "20261215").sum())
rows = []
for nm, m in [("全部燈", X.mfe > -99), ("過熱 0", X.hot == 0), ("過熱 1~2", X.hot.between(1, 2)), ("過熱 ≥3", X.hot >= 3),
              ("10:00 前亮", X.early), ("10:00 後亮", ~X.early), ("過熱 ≥1 且 10:00 前", (X.hot >= 1) & X.early), ("過熱 0 且 10:00 後", (X.hot == 0) & ~X.early),
              ("離均價 ≥2.5%", X.vwd >= 2.5), ("離均價 <1%", X.vwd < 1), ("燈離頂 ≤0.5%", X.offtop <= 0.5), ("燈離頂 >1.5%", X.offtop > 1.5),
              ("當天漲幅（燈）≥5%", X.chg >= 5), ("當天漲幅（燈）<2%", X.chg < 2), ("0050 成分（RIDGE 天）", X.day.isin(["20261209", "20261211"]))]:
    o = st(X[m]); o["組"] = nm; rows.append(o)
R = pd.DataFrame(rows); R = R[["組"] + [c for c in R if c != "組"]]
R.to_csv("out/b_hot.csv", index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250); print(R.round(2).to_string(index=False))
# 分佈
print(pd.cut(X.mfe, [-1, 0.5, 1, 1.5, 2.5, 3, 4, 6, 99]).value_counts(normalize=True).sort_index().round(3))
X.to_pickle("cache/bsig2.pkl")
