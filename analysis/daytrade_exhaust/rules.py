"""從 events_all.csv 找候選規則：單一條件、兩個條件組合；前半段日子（<= TRAIN_END）挑，後半段日子驗證。
評分用 x5（扣掉同檔同日亂進場漂移的 5 分鐘報酬），同時列原始報酬 r1/r3/r5/r15 跟命中率。"""
import os, itertools
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
TRAIN_END = "20261110"
MIN_N = 40

# 特徵 → 候選門檻（>= 或 <=）
FEATS = {
    "n": [8, 12, 20, 30], "vol_pct_day": [0.6, 1, 2, 4], "ratio": [0.6, 1, 1.5, 2.5], "maxRatio": [1, 1.5, 2.5, 4],
    "share": [0.65, 0.7, 0.8, 0.9], "shrink": [0.3, 0.5, 0.8, 1.2], "wave": [2, 3], "vsPrev": [0.5, 0.8, 1.2, 2],
    "ins_pct": [5, 10, 20, 30], "move_pct": [0.3, 0.6, 1, 2], "giveback_pct": [0.1, 0.3, 0.6, 1], "day_ext": [1],
    "pos_in_range": [0.2, 0.4, 0.6, 0.8], "tod": [15, 30, 60, 120, 200], "vs_opp": [0.5, 1, 2, 4], "dur_min": [1, 2, 4],
}
LABEL = {"n": "連次", "vol_pct_day": "連量占全日%", "ratio": "均量比", "maxRatio": "段內最大均量比", "share": "占比", "shrink": "量縮比",
         "wave": "第幾波", "vsPrev": "量比上波", "ins_pct": "插單%", "move_pct": "這段推了%", "giveback_pct": "翻轉時已從極值回%",
         "day_ext": "段極值=日高(低)", "pos_in_range": "在今日區間位置", "tod": "開盤後分鐘", "vs_opp": "量÷前一段反向量", "dur_min": "段長(分)"}


def conds():
    for f, ths in FEATS.items():
        for t in ths:
            yield (f, ">=", t)
            if f != "day_ext":
                yield (f, "<", t)


def mask(d, c):
    f, op, t = c
    v = d[f]
    return (v >= t) if op == ">=" else (v < t)


def desc(cs):
    return " 且 ".join(f"{LABEL[f]}{'≥' if op == '>=' else '<'}{t}" for f, op, t in cs)


def stats(d):
    if not len(d):
        return {}
    r = {"N": len(d), "日數": d.day.nunique(), "檔日": d.groupby(["day", "code"]).ngroups}
    for h in (1, 3, 5, 15):
        r[f"r{h}"] = d[f"r{h}"].mean()
        r[f"x{h}"] = d[f"x{h}"].mean()
    r["命中5分"] = (d.r5 > 0).mean(); r["命中15分"] = (d.r15 > 0).mean()
    r["mfe15"] = d.mfe15.mean(); r["mae15"] = d.mae15.mean()
    r["轉折率"] = (d.label == "轉折").mean()
    return r


def search(df, side):
    d = df[df.side == side].dropna(subset=["r5", "x5"])
    tr, te = d[d.day <= TRAIN_END], d[d.day > TRAIN_END]
    C = list(conds())
    out = []
    singles = [((c,), mask(tr, c), mask(te, c)) for c in C]
    combos = singles + [((a[0][0], b[0][0]), a[1] & b[1], a[2] & b[2])
                        for a, b in itertools.combinations(singles, 2) if a[0][0][0] != b[0][0][0]]
    for cs, mtr, mte in combos:
        if mtr.sum() < MIN_N:
            continue
        s1 = stats(tr[mtr]); s2 = stats(te[mte])
        if not s2 or s2["N"] < 20:
            continue
        out.append({"規則": desc(cs), "條件數": len(cs), **{"訓練" + k: v for k, v in s1.items()}, **{"驗證" + k: v for k, v in s2.items()}})
    res = pd.DataFrame(out)
    res["訓練分"] = res["訓練x5"] * np.sqrt(res["訓練N"])   # 平均 × √N，避免挑到樣本超小的
    return res.sort_values("訓練分", ascending=False), stats(tr), stats(te)


if __name__ == "__main__":
    df = pd.read_csv(os.path.join(OUT, "events_all.csv"), dtype={"day": str, "code": str})
    for side, nm in (("外", "short_after_buy_exhaust"), ("內", "long_after_sell_exhaust")):
        res, btr, bte = search(df, side)
        res.round(3).to_csv(os.path.join(OUT, f"rules_{nm}.csv"), index=False, encoding="utf-8-sig")
        print("\n=====", side, "基準 訓練", {k: round(v, 3) for k, v in btr.items()})
        print("      基準 驗證", {k: round(v, 3) for k, v in bte.items()})
        cols = ["規則", "訓練N", "訓練x5", "訓練r5", "訓練命中5分", "驗證N", "驗證x5", "驗證r5", "驗證命中5分", "驗證r15", "驗證x15"]
        print(res[cols].head(25).round(3).to_string())
        top = res.head(100)
        print("前 100 條規則在驗證期 x5>0 的比例：", round((top["驗證x5"] > 0).mean(), 2), "驗證期平均 x5", round(top["驗證x5"].mean(), 3))
