"""報告用圖表 → fig/"""
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "short_ai")) if False else None
from cand import *
sys.path.insert(0, os.path.join(HERE, "..", "short_ai"))
import charts as CH
plt = CH.plt; FIG = os.path.join(HERE, "fig"); os.makedirs(FIG, exist_ok=True)
CH.FIG = FIG
CD = {c[0]: c for c in CANDS}
def save(fig, n): fig.savefig(os.path.join(FIG, n), dpi=170, bbox_inches="tight", facecolor="white"); plt.close(fig)

# 1) 盤中分段漲跌
Dr = pd.read_pickle(os.path.join(HERE, "cache", "drift.pkl"))
cols = [c for c in Dr.columns if c not in ("date", "gap", "per", "gb")][1:]
fig, ax = plt.subplots(figsize=(10, 3.6))
x = np.arange(len(cols)); w = 0.38
for j, (p, c) in enumerate([("多頭2~8月", CH.S1), ("空頭9~12月", CH.S2)]):
    v = Dr[Dr.per == p][cols].mean().values
    ax.bar(x + (j - 0.5) * w, v, w, color=c, label=p)
ax.set_xticks(x); ax.set_xticklabels(["09:00-15", "-09:30", "-10:00", "-10:30", "-11:00", "-11:30", "-12:00", "-12:30", "-13:00", "-13:15", "-13:24", "收盤競價"], fontsize=8.5)
ax.axhline(0, color="#666", lw=0.8); ax.set_ylabel("平均漲跌 %（對數）"); ax.legend(frameon=False)
ax.set_title("熱門池 每一段時間的平均漲跌（每檔每天等權）", loc="left")
save(fig, "drift.png")

# 2) 均價線三種進場 × 時段：全部 vs 強勢股
rows = []
for typ, nm in (("S1F", "首破就空"), ("S1A", "碰均價收不上"), ("S1B", "站回後再破")):
    for w, wn in (("W1早盤", "早盤 09:30–11:00"), ("W2中盤", "中盤 11:00–12:30"), ("W3尾盤", "尾盤 12:30–13:20")):
        r = [x for x in T.rule.unique() if x.startswith(typ) and x.endswith(w)][0]
        x = T[(T.rule == r) & (T.exit == "close")]
        s = x[(x.rs >= 3) & (x.mk_pc <= 0)]
        rows.append(dict(typ=nm, win=wn, all_n=len(x), all_avg=x.net.mean(), all_win=(x.net > 0).mean() * 100, s_n=len(s), s_avg=s.net.mean(), s_win=(s.net > 0).mean() * 100,
                         all_B=x[x.per == "B"].net.mean(), all_S=x[x.per == "S"].net.mean(), s_B=s[s.per == "B"].net.mean(), s_S=s[s.per == "S"].net.mean()))
VW = pd.DataFrame(rows); VW.to_pickle(os.path.join(HERE, "cache", "vwap_tab.pkl"))
fig, axs = plt.subplots(1, 2, figsize=(10, 3.4), sharey=True)
for ax, col, ttl in ((axs[0], "all_avg", "全部股票"), (axs[1], "s_avg", "強勢股（比大盤代理強 ≧3%、大盤代理沒漲）")):
    for j, (t, c) in enumerate(zip(VW.typ.unique(), [CH.S1, CH.S2, CH.S3])):
        v = VW[VW.typ == t][col].values; ax.bar(np.arange(3) + (j - 1) * 0.27, v, 0.27, color=c, label=t)
    ax.set_xticks(range(3)); ax.set_xticklabels(["早盤", "中盤", "尾盤"]); ax.axhline(0, color="#666", lw=0.8); ax.set_title(ttl, loc="left", fontsize=10.5)
axs[0].set_ylabel("每筆淨報酬 %（扣成本，抱到收盤）"); axs[0].legend(frameon=False, fontsize=8.5)
save(fig, "vwap3.png")

# 3) 權益曲線（每天把資金平均分給當天訊號）
def eq(keys, fn, ttl):
    fig, ax = plt.subplots(figsize=(10, 3.6))
    pal = [CH.S1, CH.S2, CH.S3, CH.S4, CH.S5, "#c0392b", "#2c3e50"]
    for (k, e), c in zip(keys, pal):
        x = sel(CD[k]); x = x[x.exit == e]
        dm = x.groupby("date").net.mean().sort_index()
        ax.plot(pd.to_datetime(dm.index), dm.cumsum().values, color=c, lw=1.6, label=f"{k} {CD[k][1]}".replace("≥", "≧"))
    ax.axvline(pd.Timestamp("2026-08-31"), color="#999", ls="--", lw=1); ax.text(pd.Timestamp("2026-09-02"), ax.get_ylim()[1] * 0.92, "← 多頭｜空頭 →", fontsize=8.5, color="#666")
    ax.axhline(0, color="#666", lw=0.8); ax.set_ylabel("累積 %（每天訊號平均、已扣成本）"); ax.legend(frameon=False, fontsize=8, loc="upper left")
    ax.set_title(ttl, loc="left"); save(fig, fn)
eq([("SB2", "close"), ("SA2", "close"), ("SA1", "close"), ("SA3", "hod"), ("SB1", "close")], "eq_short.png", "放空方案累積曲線")
eq([("SC1", "close"), ("SC2", "close"), ("SC3", "close"), ("SC5", "close")], "eq_short_user.png", "你的均價線放空（全部股票、不挑股）累積曲線")
eq([("LA3", "tp25"), ("LA1", "tp25"), ("LA2", "tp25"), ("LB1", "tp25")], "eq_long.png", "做多方案累積曲線（停利 2.5%／停損 1%）")
eq([("LB2", "tp25"), ("LB4", "tp25"), ("LB7", "tp25"), ("LB9", "tp25"), ("L00", "tp25")], "eq_long_bad.png", "追強型做多（含你的兩個想法）累積曲線")
print("figs ok")
