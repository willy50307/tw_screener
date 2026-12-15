"""A 層：盤前評分模型（logistic，numpy IRLS）。前段 2026/2~8 學、後段 9~12 驗。目標：高點後跌 ≥4%（大段）。
比較：簡單過熱計數 vs 模型。另外輸出係數。→ out/a_model.csv、out/a_model_dec.csv"""
import sys, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
U = pd.read_pickle("cache/u.pkl")
B = lambda s: s.fillna(False).astype(float)
F = {
 "注意股": B(U.att_1 == 1), "10日注意次數": U.att10_1.fillna(0).clip(0, 6), "週轉率%": U.turn_1.clip(0, 40).fillna(0), "5日漲%": U.ret5_1.clip(-30, 60).fillna(0),
 "乖離20%": U.bias20_1.clip(-30, 60).fillna(0), "前日量比5日": np.log(U.vr5_1.clip(0.1, 10).fillna(1)), "創20日新高": B(U.nh20_1), "前日振幅%": U.rng_1.clip(0, 20).fillna(0),
 "前日漲跌%": U.ret_1.clip(-10, 10).fillna(0), "前日上影%": U.upsh_1.clip(0, 10).fillna(0), "前日下影%": U.losh_1.clip(0, 10).fillna(0),
 "融資增%": U.mchg_p_1.clip(-20, 40).fillna(0), "隔日沖買超%": U.dt_p_1.clip(-20, 40).fillna(0), "連板數": U.nlu_1.clip(0, 5).fillna(0),
 "觸漲停沒鎖": B(U.touch_1.astype(bool) & ~U.lu_1.astype(bool)), "處置中": B(U.disp_t), "借券賣%": U.sbl_p_1.clip(0, 30).fillna(0),
 "外資%": U.fi_p_1.clip(-40, 40).fillna(0), "投信%": U.it_p_1.clip(-20, 20).fillna(0), "20日平均振幅": U.atr20_1.clip(0, 15).fillna(4),
 "MACD紅柱縮40%": B(U.hshr_1 >= 0.4), "今天開盤%": U.gap.clip(-10, 10), "大盤開盤%": U.tx_gap.fillna(0).clip(-3, 3), "費半%": U.sox.fillna(0).clip(-6, 6),
}
X = pd.DataFrame(F); mu, sd = X[~U.P2].mean(), X[~U.P2].std().replace(0, 1)
Z = ((X - mu) / sd).values; Z = np.c_[np.ones(len(Z)), Z]; y = U.big.astype(float).values
tr = ~U.P2.values
w = np.zeros(Z.shape[1])
for _ in range(25):
    p = 1 / (1 + np.exp(-Z[tr] @ w)); W = p * (1 - p)
    H = Z[tr].T @ (Z[tr] * W[:, None]) + np.eye(len(w)) * 1.0
    w += np.linalg.solve(H, Z[tr].T @ (y[tr] - p) - w * 1.0)
U["score"] = 1 / (1 + np.exp(-Z @ w))
coef = pd.DataFrame(dict(特徵=list(F), 係數=w[1:])).sort_values("係數", ascending=False)
coef.to_csv("out/a_model.csv", index=False, encoding="utf-8-sig"); print(coef.round(3).to_string(index=False))
rows = []
for nm, col in [("模型分數", "score"), ("過熱計數", "hot")]:
    for per, m in [("前段(學)", ~U.P2), ("後段(驗)", U.P2)]:
        x = U[m].copy()
        x["dec"] = pd.qcut(x[col].rank(method="first"), 5, labels=False)
        for d, g in x.groupby("dec"):
            t = g[g.t1]
            rows.append(dict(方法=nm, 期間=per, 五分位=d + 1, n=len(g), DD=g.DD.mean(), 大=g.big.mean() * 100, 小=g.small.mean() * 100,
                             扣基準=g.exc.mean(), 空收盤=t.s1r.mean(), 空最深=t.s1mfe.mean()))
R = pd.DataFrame(rows); R.to_csv("out/a_model_dec.csv", index=False, encoding="utf-8-sig")
pd.set_option("display.width", 200); print(R.round(2).to_string(index=False))
U[["code", "date", "score"]].to_pickle("cache/score.pkl")
