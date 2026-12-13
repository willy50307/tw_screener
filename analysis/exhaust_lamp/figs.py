"""報告用的圖"""
import pickle, json, numpy as np, pandas as pd
import matplotlib.pyplot as plt
from charts import case, FIG, plt
from lab import HERE
R, alerts, tier = pickle.load(open(HERE + "/cache/final.pkl", "rb"))
_, T, I = pickle.load(open(HERE + "/cache/lab.pkl", "rb"))
BAL = pd.concat([alerts[("★平衡版 買盤竭盡", "o")], alerts[("★平衡版 賣盤竭盡", "i")]])
STR = pd.concat([alerts[("★嚴格版 買盤竭盡（一格翻號）", "o")], alerts[("★嚴格版 賣盤竭盡（一格翻號）", "i")]])
H9 = 9 * 3600
out = []
def two(day, code, name, t0, t1, marks, tag):
    tt = T[(T.day == day) & (T.code == code)]
    for lab, A in (("平衡版", BAL), ("嚴格版", STR)):
        a = A[(A.day == day) & (A.code == code)]
        fn = case(day, code, t0, t1, a, tt, f"case_{tag}_{lab}.png", f"{name}（{code}） {day[4:6]}/{day[6:]}  {lab}燈號", marks)
        out.append(dict(tag=tag, lab=lab, fn=fn))
two("20261210", "1815", "富喬", H9, H9 + 3600, [(H9 + 7 * 60, "小哥 買盤竭盡 9:07")], "1815")
two("20261211", "2344", "華邦電", H9, H9 + 3600, [(H9 + 8 * 60 + 40, "小哥 賣盤竭盡 9:08")], "2344")
# 大量股／小量股各挑一個後段（樣本外）例子：平衡版買盤竭盡大轉折抓得最多的
A = alerts[("★平衡版 買盤竭盡", "o")]
A = A[~A.train]
gg = A[A.hit_major == 1].groupby("key").size()
info = I.set_index("key")
for tn in ("大量", "小量"):
    ks = [k for k in gg.sort_values(ascending=False).index if tier[k] == tn]
    for k in ks[:2]:
        r = info.loc[k]
        hh = T[(T.key == k) & T.major]
        t_c = int(hh.t.iloc[0] % 86400)
        t0 = max(H9, t_c - 1800); t1 = t0 + 5400
        two(r.day, r.code, (r["name"] or r.code), t0, t1, [], f"{tn}_{r.code}_{r.day}")
json.dump(out, open(HERE + "/cache/figs.json", "w", encoding="utf-8"), ensure_ascii=False)
# 方案比較圖
fig, axs = plt.subplots(1, 2, figsize=(11, 4.2))
for ax, side, tl in ((axs[0], "o", "買盤竭盡（之後跌）"), (axs[1], "i", "賣盤竭盡（之後漲）")):
    q = R[R.side == side]
    y = np.arange(len(q))
    ax.barh(y - 0.2, q.te_prec * 100, 0.4, color="#d05050", label="精準度（燈亮後真的在轉折附近）")
    ax.barh(y + 0.2, q.te_rec_major * 100, 0.4, color="#5080d0", label="抓到率（大轉折有亮燈）")
    ax.set_yticks(y); ax.set_yticklabels([n.replace("（量打斷50%翻號才亮）", "") for n in q.name], fontsize=7.5); ax.invert_yaxis()
    ax.set_xlim(0, 100); ax.set_title(tl + "：後段（樣本外）", fontsize=10); ax.grid(axis="x", alpha=0.3)
axs[0].legend(fontsize=7.5, loc="lower right")
fig.tight_layout(); fig.savefig(FIG + "/compare.png", dpi=110); plt.close(fig)
# 五檔：轉折點前後
O = pickle.load(open(HERE + "/cache/book_pivots.pkl", "rb"))
fig, axs = plt.subplots(1, 3, figsize=(11, 3.4))
for ax, c, tl in ((axs[0], "imb", "委買委賣比 (買-賣)/(買+賣)"), (axs[1], "asum", "委賣五檔總量（倍數）"), (axs[2], "bsum", "委買五檔總量（倍數）")):
    for kind, col, lb in (("H", "#d05050", "高點（之後跌）"), ("L", "#30a050", "低點（之後漲）")):
        m = O[(O.kind == kind)].groupby("off")[c].median()
        ax.plot(m.index, m.values, "-o", color=col, ms=3, label=lb)
    ax.axvline(0, color="#999", ls="--"); ax.set_title(tl, fontsize=9); ax.set_xlabel("離轉折點秒數", fontsize=8); ax.grid(alpha=0.3)
axs[0].legend(fontsize=7.5)
fig.tight_layout(); fig.savefig(FIG + "/book_pivots.png", dpi=110); plt.close(fig)
print("ok", len(out))
