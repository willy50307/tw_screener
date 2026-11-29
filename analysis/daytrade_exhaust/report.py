"""整理成報告用的表跟圖：
1. 轉折 vs 續行：推了 ≥0.5% 的段，翻轉當下各數字的四分位（compare_turn_vs_cont.csv）
2. 大轉折點（zigzag ≥2%）的高點／低點，是哪一段推上去的、那段的數字（swing_points.csv）
3. 挑出的候選規則（結構上說得通、前後兩段日子都對），1/3/5/15 分報酬、命中率（candidate_rules.csv）+ 每條規則的案例（rule_examples.csv）
4. 圖：規則比較、個股範例走勢（charts/*.png）
"""
import os, pickle
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out"); CH = os.path.join(OUT, "charts")
os.makedirs(CH, exist_ok=True)
TRAIN_END = "20261110"
for f in ("Microsoft JhengHei", "Microsoft YaHei", "SimHei"):
    if any(f == x.name for x in font_manager.fontManager.ttflist):
        plt.rcParams["font.sans-serif"] = [f]; break
plt.rcParams["axes.unicode_minus"] = False

df = pd.read_csv(os.path.join(OUT, "events_all.csv"), dtype={"day": str, "code": str})
df["期"] = np.where(df.day <= TRAIN_END, "前段", "後段")


def S(d):
    r = {"N": len(d), "檔日": d[["day", "code"]].drop_duplicates().shape[0]}
    for h in (1, 3, 5, 15):
        r[f"{h}分平均%"] = d[f"r{h}"].mean()
    for h in (5, 15):
        r[f"{h}分扣漂移%"] = d[f"x{h}"].mean()
    for h in (1, 5, 15):
        r[f"{h}分命中"] = (d[f"r{h}"] > 0).mean()
    r["15分內最大順向%"] = d.mfe15.mean(); r["15分內最大逆向%"] = d.mae15.mean()
    return r


# ---------- 1. 轉折 vs 續行 ----------
F = ["n", "vol_pct_day", "ratio", "maxRatio", "share", "shrink", "wave", "vsPrev", "ins_pct", "dur_min", "move_pct", "giveback_pct", "tod"]
NM = {"n": "連次", "vol_pct_day": "連量占全日%", "ratio": "均量比(結束時)", "maxRatio": "段內最大均量比", "share": "占比", "shrink": "量縮比",
      "wave": "第幾波", "vsPrev": "量比上波", "ins_pct": "插單%", "dur_min": "段長(分)", "move_pct": "這段推了%", "giveback_pct": "翻轉時已從極值回%", "tod": "開盤後分鐘"}
big = df[(df.move_pct >= 0.5) & df.label.isin(["轉折", "續行"])]
rows = []
for side in ("外", "內"):
    for lab in ("轉折", "續行"):
        d = big[(big.side == side) & (big.label == lab)]
        for f in F:
            q = d[f].quantile([.25, .5, .75])
            rows.append({"方向": side, "結果": lab, "N": len(d), "數字": NM[f], "25%": q[.25], "中位數": q[.5], "75%": q[.75]})
cmp_ = pd.DataFrame(rows)
cmp_.round(3).to_csv(os.path.join(OUT, "compare_turn_vs_cont.csv"), index=False, encoding="utf-8-sig")
piv = cmp_.pivot_table(index=["方向", "數字"], columns="結果", values="中位數").round(2)
print(piv)

# ---------- 2. zigzag 大轉折點 ----------
series = pickle.load(open(os.path.join(HERE, "cache", "series.pkl"), "rb"))
names = df.drop_duplicates("code").set_index("code").name.to_dict()


def zigzag(px, pct):
    piv, d, ext_i = [], 0, 0
    for i in range(1, len(px)):
        if d >= 0 and px[i] > px[ext_i] or d <= 0 and px[i] < px[ext_i]:
            if d == 0:
                d = 1 if px[i] > px[ext_i] else -1
            ext_i = i
        elif d > 0 and px[i] <= px[ext_i] * (1 - pct / 100):
            piv.append((ext_i, "高")); d = -1; ext_i = i
        elif d < 0 and px[i] >= px[ext_i] * (1 + pct / 100):
            piv.append((ext_i, "低")); d = 1; ext_i = i
        elif d == 0 and abs(px[i] / px[0] - 1) * 100 >= pct:
            d = 1 if px[i] > px[0] else -1; ext_i = i
    return piv


def hm(s):
    return "%02d:%02d:%02d" % (s % 86400 // 3600, s % 3600 // 60, s % 60)


sw = []
ev = df.set_index(["day", "code", "start", "side"])
for (day, code), (ts, px, runs) in series.items():
    for i, kind in zigzag(px, 2.0):
        t = ts[i]
        side = "o" if kind == "高" else "i"
        # 推到這個極值的那一段：同方向、時間包含 t（含打斷前的插單格）
        cand = [r for r in runs if r[0] == side and r[1] <= t and (r[3] or 10**12) > t]
        rec = {"day": day, "code": code, "name": names.get(code, ""), "轉折": kind, "時間": hm(t), "價": px[i]}
        if cand:
            r = cand[-1]
            key = (day, code, hm(r[1]), "外" if side == "o" else "內")
            rec.update(段開始=hm(r[1]), 段連次=r[4], 段連量=r[5], 翻轉確認=hm(r[3]) if r[3] else "")
            if key in ev.index:
                e = ev.loc[key]
                e = e.iloc[0] if isinstance(e, pd.DataFrame) else e
                for f in F + ["giveback_pct", "r5", "r15"]:
                    rec[NM.get(f, f)] = e[f]
                rec["確認時離極值%"] = abs(e["entry"] - px[i]) / px[i] * 100
        sw.append(rec)
sw = pd.DataFrame(sw)
sw.round(3).to_csv(os.path.join(OUT, "swing_points.csv"), index=False, encoding="utf-8-sig")
print("\n大轉折點（≥2%）", len(sw), "個；有對到 n≥5 的段：", sw["連次"].notna().sum() if "連次" in sw else 0)
for kind in ("高", "低"):
    d = sw[sw["轉折"] == kind]
    print(kind, len(d), d[["段連次", "連次", "第幾波", "量比上波", "占比", "量縮比", "均量比(結束時)", "段內最大均量比", "確認時離極值%"]].median(numeric_only=True).round(2).to_dict())

# ---------- 3. 候選規則 ----------
R = [
    ("基準：所有外盤段結束（放空）", "外", lambda d: d.n >= 5),
    ("現行點燈竭盡（連次≥10 均量比≥3）→ 放空", "外", lambda d: d.lit == 1),
    ("空1：外盤第≥2波（過前高）且 量比上波≥1.2", "外", lambda d: (d.wave >= 2) & (d.vsPrev >= 1.2)),
    ("空2：外盤第≥2波 且 開盤 2 小時內", "外", lambda d: (d.wave >= 2) & (d.tod < 120)),
    ("空3：翻轉時離段高 <0.3% 且 開盤 30 分後", "外", lambda d: (d.giveback_pct < 0.3) & (d.tod >= 30)),
    ("空4：空1 + 翻轉時離段高 <0.3%", "外", lambda d: (d.wave >= 2) & (d.vsPrev >= 1.2) & (d.giveback_pct < 0.3)),
    ("對照：外盤第≥2波 但量比上波<0.8（量縮背離）", "外", lambda d: (d.wave >= 2) & (d.vsPrev < 0.8)),
    ("基準：所有內盤段結束（做多）", "內", lambda d: d.n >= 5),
    ("現行點燈竭盡（連次≥10 均量比≥3）→ 做多", "內", lambda d: d.lit == 1),
    ("多1：內盤第≥2波（破前低）且 量比上波<0.8（越殺量越小）", "內", lambda d: (d.wave >= 2) & (d.vsPrev < 0.8)),
    ("多2：多1 且 開盤 30 分後", "內", lambda d: (d.wave >= 2) & (d.vsPrev < 0.8) & (d.tod >= 30)),
    ("對照：內盤第≥2波 且 量比上波≥1.2（越殺量越大）", "內", lambda d: (d.wave >= 2) & (d.vsPrev >= 1.2)),
    ("對照：開盤 15 分內的內盤段結束（搶開盤反彈）", "內", lambda d: d.tod < 15),
]
out, exs = [], []
for nm, side, f in R:
    d = df[df.side == side]
    d = d[f(d).fillna(False)]
    for per, dd in [("全部", d), ("前段", d[d.期 == "前段"]), ("後段", d[d.期 == "後段"])]:
        out.append({"規則": nm, "期間": per, **S(dd)})
    if not nm.startswith("基準"):
        top = d.sort_values("r15", ascending=False)
        pick = pd.concat([top.head(4), top.tail(2)])
        for _, e in pick.iterrows():
            exs.append({"規則": nm, "日期": e.day, "個股": f"{e['name']}({e.code})", "段": f"{e.start}~{e.end}", "翻轉確認": e.flip,
                        "連次": e.n, "連量": e.vol, "第幾波": e.wave, "量比上波": round(e.vsPrev, 2) if pd.notna(e.vsPrev) else None,
                        "占比": round(e.share, 2), "量縮比": round(e.shrink, 2) if pd.notna(e.shrink) else None,
                        "進場價": e.entry, "5分%": round(e.r5, 2) if pd.notna(e.r5) else None, "15分%": round(e.r15, 2) if pd.notna(e.r15) else None})
cr = pd.DataFrame(out)
cr.round(3).to_csv(os.path.join(OUT, "candidate_rules.csv"), index=False, encoding="utf-8-sig")
pd.DataFrame(exs).to_csv(os.path.join(OUT, "rule_examples.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(cr.round(3).to_string())

# 每檔拆開看空1、多1（避免全部靠一檔）
for nm, side, f in (R[2], R[9]):
    d = df[df.side == side]; d = d[f(d).fillna(False)]
    g = d.groupby("code").agg(N=("r5", "size"), r5=("r5", "mean"), x5=("x5", "mean"), r15=("r15", "mean"), hit5=("r5", lambda x: (x > 0).mean())).round(3)
    g["名稱"] = g.index.map(names)
    print("\n", nm); print(g.sort_values("N", ascending=False).to_string())

# ---------- 4. 圖 ----------
fig, ax = plt.subplots(figsize=(11, 6))
sel = cr[cr.期間 != "全部"]
labs = list(dict.fromkeys(sel.規則))
y = np.arange(len(labs))
for k, (per, col) in enumerate((("前段", "#7b8794"), ("後段", "#2f6fdb"))):
    v = [sel[(sel.規則 == l) & (sel.期間 == per)]["5分扣漂移%"].values[0] for l in labs]
    ax.barh(y + (k - .5) * .38, v, .38, color=col, label=f"{per}（{'10/29~11/10' if per == '前段' else '11/12~11/19'}）")
ax.set_yticks(y); ax.set_yticklabels([l.replace("≥", "≧") for l in labs], fontsize=9); ax.invert_yaxis(); ax.axvline(0, color="#333", lw=.8)
ax.set_xlabel("5 分鐘後報酬（%，照訊號方向，已扣同檔同日亂進場漂移）")
ax.set_title("竭盡候選規則：前段找、後段驗證"); ax.legend(loc="lower right")
plt.tight_layout(); plt.savefig(os.path.join(CH, "rules_x5.png"), dpi=130); plt.close()


def example_chart(day, code, t_from, t_to, fn):
    ts, px, runs = series[(day, code)]
    m = (ts % 86400 >= t_from) & (ts % 86400 <= t_to)
    fig, ax = plt.subplots(figsize=(12, 5))
    x = (ts[m] % 86400) / 3600
    ax.plot(x, px[m], color="#222", lw=1)
    d = df[(df.day == day) & (df.code == code)]
    for _, e in d.iterrows():
        a = int(e.start[:2]) + int(e.start[3:5]) / 60 + int(e.start[6:]) / 3600
        b = int(e.flip[:2]) + int(e.flip[3:5]) / 60 + int(e.flip[6:]) / 3600
        if b * 3600 < t_from or a * 3600 > t_to:
            continue
        ax.axvspan(a, b, color="#e03131" if e.side == "外" else "#2b8a3e", alpha=.10 + min(.3, e.n / 150))
        if e.n >= 20:
            ax.annotate(f"{e.side}{e.n}次/{int(e.vol)}\n波{e.wave}" + (f" ×{e.vsPrev:.1f}" if pd.notna(e.vsPrev) else ""),
                        (b, e.entry), fontsize=7, color="#e03131" if e.side == "外" else "#2b8a3e", ha="left")
    ax.set_title(f"{names.get(code, '')}({code}) {day}：紅底 = 外盤連續段、綠底 = 內盤連續段（越深連次越多），標籤 = 連次/連量 波數 ×量比上波")
    ax.set_xlabel("時"); plt.tight_layout(); plt.savefig(os.path.join(CH, fn), dpi=130); plt.close()


example_chart("20261103", "8358", 9 * 3600, 10 * 3600 + 30 * 60, "example_8358_1103.png")
# 其他範例：空1、多1 15 分最大的那筆
for nm, side, f in (R[2], R[9]):
    d = df[df.side == side]; d = d[f(d).fillna(False)].dropna(subset=["r15"]).sort_values("r15", ascending=False)
    e = d.iloc[0]
    h = int(e.flip[:2]) * 3600 + int(e.flip[3:5]) * 60
    example_chart(e.day, e.code, max(9 * 3600, h - 3600), min(13.5 * 3600, h + 1800), f"example_{'short' if side == '外' else 'long'}_{e.code}_{e.day[4:]}.png")
print("ok")
