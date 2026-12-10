"""12/11 版：把三段期間（前段/後段/新資料）都對的訊號整理成表、圖、案例。"""
import os
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib import font_manager
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out"); CH = os.path.join(OUT, "charts")
for f in ("Microsoft JhengHei", "Microsoft YaHei"):
    if any(f == x.name for x in font_manager.fontManager.ttflist):
        plt.rcParams["font.sans-serif"] = [f]; break
plt.rcParams["axes.unicode_minus"] = False


def load(suf):
    df = pd.read_csv(os.path.join(OUT, f"events_all{suf}.csv"), dtype={"day": str, "code": str})
    df["期"] = np.select([df.day <= "20261110", df.day <= "20261119"], ["前段 10/29~11/10", "後段 11/12~11/19"], "新資料 11/30、12/10")
    df = df.sort_values(["day", "code", "flip"])
    df["rec"] = df.ratio > df.groupby(["day", "code", "side"]).ratio.transform(lambda s: s.shift().cummax()).fillna(0)
    return df


b, o = load(""), load("_orig")
R = [
    ("50%", "基準：外盤段結束就空", "外", lambda d: d.n >= 5),
    ("50%", "現行點燈竭盡（≥10次、均量比≥3）", "外", lambda d: d.lit == 1),
    ("50%", "空2 第≥2波 且 開盤2小時內", "外", lambda d: (d.wave >= 2) & (d.tod < 120)),
    ("50%", "空5 第≥2波 且 均量比創今日新高", "外", lambda d: (d.wave >= 2) & d.rec),
    ("50%", "空7 空5 且 翻轉前10秒內還在創新高", "外", lambda d: (d.wave >= 2) & d.rec & (d.stall_end <= 2)),
    ("50%", "空8 第≥2波 且 翻轉前5秒內還在創新高 且 開盤2小時內", "外", lambda d: (d.wave >= 2) & (d.stall_end <= 1) & (d.tod < 120)),
    ("50%", "空1 第≥2波 且 量比上波≥1.2（11/29 版）", "外", lambda d: (d.wave >= 2) & (d.vsPrev >= 1.2)),
    ("原版", "原版 空5 第≥2波 且 均量比創今日新高", "外", lambda d: (d.wave >= 2) & d.rec),
    ("原版", "原版 空 第≥2波 且 竭盡強度≥2", "外", lambda d: (d.wave >= 2) & (d.flipStr >= 2)),
    ("50%", "基準：內盤段結束就多", "內", lambda d: d.n >= 5),
    ("50%", "多1 第≥2波 且 量比上波<0.8", "內", lambda d: (d.wave >= 2) & (d.vsPrev < 0.8)),
    ("50%", "多V 第≥3波 且 連次≥25（V 轉底部樣子）", "內", lambda d: (d.wave >= 3) & (d.n >= 25)),
    ("原版", "原版 多 第≥2波 且 竭盡強度≥2", "內", lambda d: (d.wave >= 2) & (d.flipStr >= 2)),
]
rows, exs = [], []
for mode, nm, side, f in R:
    df = b if mode == "50%" else o
    d = df[df.side == side]; d = d[f(d).fillna(False)]
    for per, y in list(d.groupby("期")) + [("全部", d)]:
        rows.append({"引擎": mode, "規則": nm, "期間": per, "N": len(y), "檔日": y[["day", "code"]].drop_duplicates().shape[0],
                     "1分%": y.r1.mean(), "3分%": y.r3.mean(), "5分%": y.r5.mean(), "15分%": y.r15.mean(),
                     "5分扣漂移": y.x5.mean(), "15分扣漂移": y.x15.mean(), "5分命中": (y.r5 > 0).mean(), "15分命中": (y.r15 > 0).mean(),
                     "15分最大順向": y.mfe15.mean(), "15分最大逆向": y.mae15.mean()})
    if nm.startswith(("空5", "空7", "空8")) and mode == "50%":
        for _, e in d[d.day >= "20261130"].iterrows():
            exs.append({"規則": nm, "日期": e.day, "個股": f"{e['name']}({e.code})", "段": f"{e.start}~{e.end}", "翻轉確認": e.flip,
                        "連次": e.n, "連量": e.vol, "第幾波": e.wave, "量比上波": round(e.vsPrev, 2) if pd.notna(e.vsPrev) else None,
                        "均量比": round(e.ratio, 2) if pd.notna(e.ratio) else None, "占比": round(e.share, 2), "沒過高格數": e.stall_end,
                        "進場價": e.entry, "1分%": e.r1, "5分%": e.r5, "15分%": e.r15})
res = pd.DataFrame(rows)
res.round(3).to_csv(os.path.join(OUT, "signals_1211.csv"), index=False, encoding="utf-8-sig")
pd.DataFrame(exs).round(2).to_csv(os.path.join(OUT, "signals_1211_new_examples.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 260); pd.set_option("display.max_columns", 30)
print(res[res.期間 == "全部"].round(3).to_string())
print(pd.DataFrame(exs).round(2).to_string())

# 圖：三段期間 15 分扣漂移
sel = res[res.期間 != "全部"]
labs = list(dict.fromkeys(sel.規則)); y = np.arange(len(labs))
fig, ax = plt.subplots(figsize=(12, 7))
pers = ["前段 10/29~11/10", "後段 11/12~11/19", "新資料 11/30、12/10"]; cols = ["#9aa5b1", "#5b8def", "#e8590c"]
for k, (per, c) in enumerate(zip(pers, cols)):
    v = [sel[(sel.規則 == l) & (sel.期間 == per)]["5分扣漂移"].sum() for l in labs]
    ax.barh(y + (k - 1) * .27, v, .27, color=c, label=per)
ax.set_yticks(y); ax.set_yticklabels([l.replace("≥", "≧") for l in labs], fontsize=9); ax.invert_yaxis(); ax.axvline(0, color="#333", lw=.8)
ax.set_xlabel("5 分鐘後報酬 %（照訊號方向，已扣同檔同日亂進場漂移）"); ax.set_title("竭盡訊號三段期間驗證（灰=找規則、藍=第一次驗證、橘=新錄影）")
ax.legend(loc="lower right"); plt.tight_layout(); plt.savefig(os.path.join(CH, "signals_1211.png"), dpi=130); plt.close()
