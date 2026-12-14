"""漏掉的真拉升頂：頂 ±5 分、0.6% 內有沒有平衡基本燈？有的話最接近頂那顆卡在哪個條件"""
from evalc import *
R = pd.read_pickle("cache/push.pkl"); B = R[R["mode"] == "bal"]
rows = []
for i, ra in RLr.iterrows():
    D = DAYS[ra.key]; rr = D.ref / 100
    g = B[(B.key == ra.key) & (abs(B.t - ra.t1) <= 300) & (abs(B.p - ra.p1) <= 0.6 * rr)]
    if not len(g): rows.append(dict(part=ra.part, 有燈=False)); continue
    x = g.iloc[(g.t - ra.t1).abs().argsort()].iloc[0]
    rows.append(dict(part=ra.part, 有燈=True, leg=x.leg, k=x.k, eff_r=x.eff_r, vol_r=x.vol_r, newhi=x.newhi, mv_last=x.mv_last,
                     燈在頂前=x.t <= ra.t1, 頂是否雙頂=None))
M = pd.DataFrame(rows)
print("真拉升頂", len(M), "頂附近有平衡基本燈", M.有燈.mean().round(2))
H = M[M.有燈]
conds = {"波段<2.5": H.leg < 2.5, "第1推": H.k < 2, "效率>0.7": H.eff_r.fillna(99) > 0.7, "量<0.5": H.vol_r.fillna(0) < 0.5, "沒創新高": H.newhi <= 0.05, "推幅>上一推": H.mv_last.fillna(99) > 1}
for k, v in conds.items(): print(f"{k}: {v.mean():.0%}")
fail = pd.DataFrame(conds); print("只卡一條的：", {k: int(((fail.sum(axis=1) == 1) & fail[k]).sum()) for k in conds}, "全過", int((fail.sum(axis=1) == 0).sum()))
print(H.describe().round(2).T[["mean", "25%", "50%", "75%"]])
