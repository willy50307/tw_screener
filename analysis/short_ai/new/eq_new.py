import os, sys, json, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); SA = os.path.dirname(HERE); sys.path.insert(0, SA); os.chdir(SA)
import charts as CH
import matplotlib.pyplot as plt
from feat import pools
C = json.load(open("cache/new_cards.json", encoding="utf-8"))["cards"]
ND = pd.read_pickle("cache/new_daily.pkl"); ai, hot = pools()
z = ND[(ND.date >= "2026-02-02") & ND.code.isin(hot) & (ND.val_p >= 1) & (ND.gap >= 1)]
base = ((z.open / z.close - 1) * 100 - 0.25).groupby(z.date).mean().sort_index().cumsum()
def draw(keys, labels, fn, title, src="eq"):
    fig, ax = plt.subplots(figsize=(10, 4.2))
    for k, lb, col in zip(keys, labels, [CH.S1, CH.S2, CH.S3, CH.S4]):
        s = pd.Series(C[k][src if k != "G5" else "eq_ai"]); s.index = pd.to_datetime(s.index)
        ax.plot(s.index, s.values, color=col, linewidth=2, label=lb)
        ax.annotate(f"{s.iloc[-1]:+.0f}%", (s.index[-1], s.iloc[-1]), xytext=(4, 0), textcoords="offset points", fontsize=9, va="center")
    ax.axvline(pd.Timestamp("2026-08-31"), color="#bbbbbb", linewidth=1); ax.text(pd.Timestamp("2026-08-31"), ax.get_ylim()[1], " ←多頭 2~8 月｜空頭 9~12 月→", fontsize=8.5, color="#666", va="top", ha="center")
    ax.set_title(title, loc="left"); ax.set_ylabel("累積報酬 %（每天訊號平均、已扣成本）")
    ax.legend(loc="upper left", fontsize=8.5, frameon=True, framealpha=0.9, edgecolor="#dddddd")
    CH.save(fig, fn)
draw(["G1", "G3r", "G4"], ["G1 費半大跌、個股卻開高", "G3 反覆注意股又開高", "G4 創高但法人連賣、開高"], "new_eq_A.png", "A 級策略累積報酬（熱門池，2026/2/2~12/11）")
draw(["G2", "G5", "G6"], ["G2 早盤爆量、開高走低", "G5 族群弱、個股強跌破均價（AI 池）", "G6 融資暴增、開高破 5 分低"], "new_eq_B.png", "B 級策略累積報酬（熱門池；G5 為 AI 池）")
print("ok")
