"""Q1（一段拉升版）：拉升 = zigzag 1.5% 的低→高、漲 ≥2%；高點之後跌 ≥1.5% = 真頂。
每段拉升裡（起漲到頂 +5 分）的買盤燈按順序編號，看第 1 顆是不是在頂、離頂還差幾 %。"""
from base import *
NM = {"balt/weak": "平衡・分級 轉弱", "balt/exh": "平衡・分級 竭盡", "strictt/weak": "嚴格・分級 轉弱", "strictt/exh": "嚴格・分級 竭盡", "bals/exh": "平衡・強 竭盡"}
rows, RL = [], []
for k, D in DAYS.items():
    RA = rallies(D)
    for ri, ra in enumerate(RA):
        RL.append(dict(key=k, part=part(k), **ra))
        for mk in NM:
            m, kind = mk.split("/")
            ev = [e for e in D.ev[m] if e["side"] == "o" and e["kind"] == kind and ra["t0"] <= e["t"] <= ra["t1"] + 300]
            for j, e in enumerate(ev):
                o = D.outcome(e["t"])
                rows.append(dict(key=k, part=part(k), 模式=NM[mk], rally=ri, real=ra["real"], order=j + 1, nlamps=len(ev),
                                 到頂還差=(ra["p1"] - o["p"]) / D.ref * 100, 已漲=(o["p"] - ra["p0"]) / D.ref * 100,
                                 在頂=abs(e["t"] - ra["t1"]) <= 300 and abs(o["p"] - ra["p1"]) <= 0.6 * D.ref / 100, **o))
R = pd.DataFrame(rows); RL = pd.DataFrame(RL); R.to_pickle("cache/q1b.pkl"); RL.to_pickle("cache/rallies.pkl")
print("拉升段數", len(RL), "真頂（之後跌≥1.5%）", RL.real.sum(), "平均漲幅", RL.up.mean().round(2))
R["第幾顆"] = np.where(R.order == 1, "1", np.where(R.order == 2, "2", "3+"))
def summ(g):
    return pd.Series(dict(n=len(g), 在頂=g.在頂.mean(), 到頂還差中位=g.到頂還差.median(), 已漲中位=g.已漲.median(), 再創高=g.cont.mean(), 勝=(g.win == 1).mean(), r15=g.r15.mean()))
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
T = R[R.real].groupby(["模式", "第幾顆"]).apply(summ, include_groups=False).round(2); print(T); T.to_csv("out/q1_rally_order.csv", encoding="utf-8-sig")
# 每段真拉升：有亮的段中，第 1 顆是頂的比例；頂上有沒有任何一顆燈
for mn, g in R[R.real].groupby("模式"):
    f = g[g.order == 1]; anytop = g.groupby(["key", "rally"]).在頂.any()
    print(f"{mn}: 真拉升有亮 {f.shape[0]}/{RL.real.sum()} 段；第1顆就在頂 {f.在頂.mean():.0%}；不在頂的第1顆離頂中位 {f[~f.在頂].到頂還差.median():.2f}%；該段頂上有燈 {anytop.mean():.0%}")
B = pd.DataFrame([o for D in DAYS.values() for o in baseline(D)])
print("基準（每分鐘亂空）勝", round((B.win == 1).mean(), 3), "r15", round(B.r15.mean(), 3), "再創高", round(B.cont.mean(), 3))
