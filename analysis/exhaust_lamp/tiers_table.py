"""把 daytrade.js 的分級模式燈號（runtier.js 輸出）對上 tiers2.pkl 的結果，印表、存 out/tiers_modes.csv"""
import json, pickle, sys, pandas as pd
E, T, I = pickle.load(open("cache/lab.pkl", "rb"))
nd = {True: I[I.day <= "20261113"].key.nunique(), False: I[I.day > "20261113"].key.nunique()}
J = pd.DataFrame(json.load(open(sys.argv[1])), columns=["key", "mode", "kind", "side", "t", "p"])
R = pd.read_pickle("cache/tiers2.pkl"); R = R[(R.base != "eff") & ((R.W == 10) | (R.W == 0))]
R2 = R.drop_duplicates(["key", "base", "side", "t"])
J["base"] = J["mode"].map({"balt": "bal", "strictt": "strict", "xgt": "xg"})
J["tier"] = J.kind.map({"rest": "休息", "weak": "轉弱", "exh": "竭盡"})
chk = J[J.kind == "exh"].merge(R[R.tier == "竭盡"][["key", "base", "side", "t"]], on=["key", "base", "side", "t"], how="outer", indicator=True)
print("竭盡 JS/Python 對照", chk._merge.value_counts().to_dict())
M = J.merge(R2[["key", "base", "side", "t", "train", "win", "r15", "cont", "hit2"]], on=["key", "base", "side", "t"])
print("對上", len(M), "/", len(J))
NM = {"bal": "平衡・分級", "strict": "嚴格・分級", "xg": "小哥式・分級"}
rows = []
for (b, s, k, tr), g in M.groupby(["base", "side", "tier", "train"]):
    rows.append(dict(模式=NM[b], 方向="買盤" if s == "o" else "賣盤", 級=k, 段="前段" if tr else "後段", 每檔每天=len(g) / nd[tr], 勝=(g.win == 1).mean(),
                     之後繼續推=g.cont.mean(), 報酬15分=g.r15.mean(), 大轉折=(g.hit2 >= 0).mean(), n=len(g)))
O = pd.DataFrame(rows); O["ko"] = O.級.map({"休息": 0, "轉弱": 1, "竭盡": 2})
O = O.sort_values(["方向", "模式", "ko", "段"]).drop(columns="ko"); O.to_csv("out/tiers_modes.csv", index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250); print(O.round(2).to_string(index=False))
