"""錄影例子：燈亮後跌很深 vs 只跌一點 → fig/ex_*.png、out/examples.json"""
import os, sys, json, numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
sys.stdout.reconfigure(encoding="utf-8")
plt.rcParams["font.family"] = ["Microsoft JhengHei", "DejaVu Sans"]; plt.rcParams["axes.unicode_minus"] = False
HERE = os.path.dirname(os.path.abspath(__file__)); FIG = os.path.join(HERE, "fig")
L = json.load(open(os.path.join(HERE, "cache", "lamps.json"), encoding="utf-8"))
X = pd.read_pickle(os.path.join(HERE, "cache", "bsig2.pkl"))
MN = {"strict": "嚴格", "bals": "平衡・強", "p12": "推12", "p13": "推13", "p14": "推14", "p21": "推21", "p22": "推22", "p23": "推23"}
def flags(r):
    f = []
    if r.att_1 == 1: f.append("注意股")
    if r.turn_1 >= 10: f.append(f"週轉{r.turn_1:.0f}%")
    if r.ret5_1 >= 20: f.append(f"5日+{r.ret5_1:.0f}%")
    if r.bias20_1 >= 15: f.append(f"乖離{r.bias20_1:.0f}%")
    if r.vr5_1 >= 3: f.append("前日爆量")
    if r.nh20_1 == True: f.append("創20日高")
    if r.rng_1 >= 10: f.append("前日振幅大")
    if r.mchg_p_1 >= 10: f.append("融資大增")
    if r.dt_p_1 >= 5: f.append("隔日沖大買")
    if r.nlu_1 >= 1: f.append(f"{int(r.nlu_1)}板後")
    return "、".join(f) or "無過熱旗標"
first = X.sort_values("t").groupby("key").head(1)
big = first[(first.mfe >= 5)].sort_values("mfe", ascending=False)
small = first[(first.mfe < 1.2) & (first.rc < 0.5)]
pick = []
seen = set()
for df, tag, k in [(big, "big", 3), (small, "small", 3)]:
    for r in df.itertuples():
        if r.code in seen: continue
        seen.add(r.code); pick.append((tag, r))
        if sum(1 for t, _ in pick if t == tag) >= k: break
out = []
for i, (tag, r) in enumerate(pick):
    o = L[r.key]; S = np.array(o["slots"], float); t = (S[:, 0] % 86400) / 3600; c = S[:, 1]; ref = o["ref"]
    fig, ax = plt.subplots(figsize=(7.2, 2.6))
    for s in ("top", "right"): ax.spines[s].set_visible(False)
    ax.plot(t, (c / ref - 1) * 100, color="#333", lw=1)
    vw = np.cumsum(c * S[:, 4]) / np.maximum(np.cumsum(S[:, 4]), 1); ax.plot(t, (vw / ref - 1) * 100, color="#f2b134", lw=1, label="均價線")
    for e in X[X.key == r.key].itertuples():
        ax.scatter((e.t % 86400) / 3600, (e.p / ref - 1) * 100, s=28, color="#d6453d", zorder=5, marker="v")
    ax.axhline(0, color="#ccc", lw=.8)
    ax.set_xticks([9, 10, 11, 12, 13]); ax.set_xticklabels(["9:00", "10:00", "11:00", "12:00", "13:00"], fontsize=8)
    ax.set_ylabel("對昨收 %", fontsize=8); ax.tick_params(labelsize=8)
    hh = int(r.tod // 3600); mm = int(r.tod % 3600 // 60)
    ttl = f"{o['name']}（{r.code}）{r.day[4:6]}/{r.day[6:]}　第一顆燈 {hh}:{mm:02d}（{MN.get(r.mode, r.mode)}）→ 之後最深 −{r.mfe:.1f}%、收盤 {'−' if r.rc >= 0 else '+'}{abs(r.rc):.1f}%"
    ax.set_title(ttl, fontsize=8.8, loc="left"); ax.legend(fontsize=7, frameon=False, loc="lower left")
    fig.tight_layout(); fn = f"ex_{i}.png"; fig.savefig(os.path.join(FIG, fn), dpi=160); plt.close(fig)
    out.append(dict(tag=tag, fn=fn, name=o["name"], code=r.code, day=r.day, mfe=r.mfe, rc=r.rc, hot=int(r.hot), flags=flags(r), tod=f"{hh}:{mm:02d}", chg=r.chg, vwd=r.vwd))
json.dump(out, open(os.path.join(HERE, "out", "examples.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for o in out: print(o)
