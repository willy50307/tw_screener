"""定案的幾個方案：整體／前後段／大中小量股／五檔加條件；輸出 cache/final.pkl 給報告用"""
import pickle, numpy as np, pandas as pd
from lab import score2, add_feats, pick, HERE
L = {}
for suf in ("", "_b0"):
    E, T, I = pickle.load(open(HERE + f"/cache/lab{suf}.pkl", "rb"))
    E = add_feats(E, I); E["pu"] = E.pu.fillna(0); E["maxr"] = E.maxr.fillna(0)
    L[suf] = (E, T, I)
I = L[""][2]
q = I.vol.quantile([1 / 3, 2 / 3]).values
tier = dict(zip(I.key, np.where(I.vol <= q[0], "小量", np.where(I.vol <= q[1], "中量", "大量"))))
# 方案：(名稱, 模式, 方向, 條件函式, 同段再亮)
P = [
    ("現行預設：連次≥10 且 均量比≥3（量打斷50%翻號才亮）", "", "o", lambda E: (E.n >= 10) & (E.maxr >= 3) & (E.flip == 1), False),
    ("原始數字：連次≥5 連量≥500張", "", "o", lambda E: (E.n >= 5) & (E.vol >= 500), True),
    ("原始數字：連次≥5 連量≥1000張", "", "o", lambda E: (E.n >= 5) & (E.vol >= 1000), True),
    ("小哥式：一格翻號 連次≥5 連量占今日≥1%", "_b0", "o", lambda E: (E.n >= 5) & (E.vpct_ex >= 1), True),
    ("★平衡版 買盤竭盡", "", "o", lambda E: (E.n >= 5) & (E.vpct_ex >= 0.5) & (E.move >= 0.6) & (E.pstr >= 0.5), True),
    ("★嚴格版 買盤竭盡（一格翻號）", "_b0", "o", lambda E: (E.n >= 5) & (E.vpct_ex >= 0.5) & (E.move >= 0.8) & (E.pstr >= 0.5), True),
    ("現行預設：連次≥10 且 均量比≥3（量打斷50%翻號才亮）", "", "i", lambda E: (E.n >= 10) & (E.maxr >= 3) & (E.flip == 1), False),
    ("原始數字：連次≥5 連量≥500張", "", "i", lambda E: (E.n >= 5) & (E.vol >= 500), True),
    ("小哥式：一格翻號 連次≥5 連量占今日≥1%", "_b0", "i", lambda E: (E.n >= 5) & (E.vpct_ex >= 1), True),
    ("★平衡版 賣盤竭盡", "", "i", lambda E: (E.n >= 3) & (E.move >= 1.0), True),
    ("★嚴格版 賣盤竭盡（一格翻號）", "_b0", "i", lambda E: (E.n >= 5) & (E.vpct_ex >= 1) & (E.move >= 0.6), True),
]
rows, alerts = [], {}
for name, suf, side, f, ra in P:
    E, T, _ = L[suf]
    m = f(E)
    r = dict(name=name, side=side, mode="一格翻號" if suf else "量打斷50%")
    for part, lab in ((True, "tr"), (False, "te"), (None, "all")):
        s = score2(E, T, m, side, part, ra)
        r.update({f"{lab}_{k}": v for k, v in s.items()})
    for t in ("小量", "中量", "大量"):
        kk = E.key.map(tier) == t; tt = T.key.map(tier) == t
        s = score2(E[kk], T[tt], m[kk], side, None, ra)
        r[t + "_prec"] = s["prec"]; r[t + "_rec"] = s["rec_major"]; r[t + "_pd"] = s["per_day"]
    rows.append(r)
    alerts[(name, side)] = pick(E, m & (E.side == side), ra)
R = pd.DataFrame(rows)
pd.set_option("display.width", 300)
print(R[["name", "side", "tr_per_day", "tr_prec", "tr_rec_major", "te_per_day", "te_prec", "te_rec_major", "all_win", "all_r5", "all_lag", "小量_prec", "小量_rec", "大量_prec", "大量_rec", "小量_pd", "大量_pd"]].round(3).to_string(index=False))
pickle.dump((R, alerts, tier), open(HERE + "/cache/final.pkl", "wb"))
