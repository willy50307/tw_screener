"""最後成績：燈號全部直接用 daytrade.js 算（dump.js），現行三種 vs 新三種推比模式，買盤。
另外：一段真拉升裡第 1 顆轉弱／竭盡在不在頂（Q1 同一題）"""
from evalc import *
NM = {("balt", "weak"): "平衡・分級 轉弱", ("balt", "exh"): "平衡・分級 竭盡", ("bals", "exh"): "平衡・強 竭盡",
      ("strictt", "weak"): "嚴格・分級 轉弱", ("strictt", "exh"): "嚴格・分級 竭盡",
      ("balp", "weak"): "新 平衡・推比 轉弱", ("balp", "exh"): "新 平衡・推比 竭盡",
      ("balpw", "weak"): "新 平衡・推比寬 轉弱", ("balpw", "exh"): "新 平衡・推比寬 竭盡",
      ("strictp", "weak"): "新 嚴格・推比 轉弱", ("strictp", "exh"): "新 嚴格・推比 竭盡"}
C = {v: cur(*k) for k, v in NM.items()}
T = table(C)
T.to_csv("out/final_compare.csv", index=False, encoding="utf-8-sig")
print(T.round(2).to_string(index=False))
# 全期合計
A = table({k: v.assign(part="前段") for k, v in C.items()})   # 偷用：全部當一段
rows = []
for name, g in C.items():
    g = mark(dedupe(g)); nr = len(RLr)
    rows.append(dict(組=name, n=len(g), 每檔每天=len(g) / len(DAYS), 頂=g.rtop.mean(), 小頭=g.mtop.mean(), 漲不動=g.stall.mean(), 再創高=g.cont.mean(), 勝=(g.win == 1).mean(), r15=g.r15.mean(), 抓到=g[g.rid >= 0].rid.nunique() / nr, 離頂中位=g.gap.median()))
TA = pd.DataFrame(rows); TA.to_csv("out/final_all.csv", index=False, encoding="utf-8-sig"); print(TA.round(2).to_string(index=False))
# Q1 同一題：真拉升裡第 1 顆
q = []
for name, g in C.items():
    g = mark(dedupe(g)); g = g[g.gap.notna()].sort_values("t")
    for (k, gp), x in g.groupby(["key", g.gap.round(6)]): pass
    for k, D in DAYS.items():
        for _, ra in RLr[RLr.key == k].iterrows():
            x = g[(g.key == k) & (g.t >= ra.t0) & (g.t <= ra.t1 + 300)]
            if len(x): f = x.iloc[0]; q.append(dict(組=name, 第1顆在頂=f.rtop, 第1顆離頂=f.gap, 這段燈數=len(x), 頂上有燈=x.rtop.any()))
Q = pd.DataFrame(q).groupby("組").agg(有亮的拉升段=("第1顆在頂", "size"), 第1顆在頂=("第1顆在頂", "mean"), 第1顆離頂中位=("第1顆離頂", "median"), 每段幾顆=("這段燈數", "mean"), 頂上有燈=("頂上有燈", "mean"))
Q = Q.reindex(list(NM.values())); Q.to_csv("out/final_first_in_rally.csv", encoding="utf-8-sig"); print("真拉升段", len(RLr)); print(Q.round(2).to_string())
