"""Q1：分級系列第一次跳買盤轉弱，多常不是真正的轉折點？
每顆買盤燈歸到它所在的「上漲波」（zigzag 1% 的低點→高點），算它是這波第幾顆、在不在大頂附近。"""
from base import *
rows = []
for k, D in DAYS.items():
    for m, kinds in (("balt", ("weak", "exh")), ("strictt", ("weak", "exh")), ("bals", ("exh",)), ("bal", ("exh",)), ("strict", ("exh",))):
        for kind in kinds:
            ev = [e for e in D.ev[m] if e["side"] == "o" and e["kind"] == kind]
            for e in ev:
                o = D.outcome(e["t"])
                # 所在上漲波：之後第一個頂（t ≥ 燈 −5 分）
                tp = next((x for x in D.tops if x["t"] >= e["t"] - 300), None)
                rows.append(dict(key=k, part=part(k), mode=m, kind=kind, t=e["t"], wave=(tp["t"] if tp else -1), wave_big=bool(tp and tp["big"]), **o))
R = pd.DataFrame(rows)
R["order"] = R.groupby(["key", "mode", "kind", "wave"]).t.rank(method="first").astype(int)
R.to_pickle("cache/q1.pkl")
def summ(g):
    return pd.Series(dict(n=len(g), 在大頂=g.top.mean(), 再創高=g.cont.mean(), 漲不動=g.stall.mean(), 勝=(g.win == 1).mean(), 輸=(g.win == -1).mean(), r15=g.r15.mean()))
NM = {"balt": "平衡・分級", "strictt": "嚴格・分級", "bals": "平衡・強", "bal": "平衡(基本燈)", "strict": "嚴格(基本燈)"}
R["模式"] = R["mode"].map(NM) + "／" + R.kind.map({"weak": "轉弱", "exh": "竭盡"})
R["第幾顆"] = np.where(R.order == 1, "第1顆", "第2顆以後")
T = R.groupby(["模式", "第幾顆"]).apply(summ).round(3)
T2 = R.groupby(["模式", "part"]).apply(summ).round(3)
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
print(T); print(T2)
T.to_csv("out/q1_order.csv", encoding="utf-8-sig"); T2.to_csv("out/q1_part.csv", encoding="utf-8-sig")
nb = sum(len(D.bigtops) for D in DAYS.values())
print("大頂數", nb, "／檔日", len(DAYS))
# 大頂被各模式抓到的比例（大頂 ±5 分、0.6% 內有燈）
for mk, g in R.groupby("模式"):
    caught = set(zip(g[g.top].key, g[g.top].top_t)); print(mk, "抓到大頂", round(len(caught) / nb, 3))
