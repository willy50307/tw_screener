"""12/15 補資料後：
(1) 主力買賣超（MoneyDJ 6 年，739 檔）放進 A 層日K：2020/11~2022 樣本內、2023~2026 樣本外
(2) 分點（熱度 ≥2 的檔日，2025/7~）放進 A 層：隔日沖/外資券商/主力分點條件、各分點個別成績（前後兩半驗證）
輸出 out/f_mf.csv、out/f_br.csv、out/f_branch.csv"""
import os, sys, glob, re, sqlite3, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
from lib import *
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300)
u = pd.read_pickle(os.path.join(HERE, "cache", "univ.pkl")); u["sc"] = score(u); u["vol_k"] = u.volume / 1000

# ---------------- (1) 主力
mfs = []
for f in glob.glob(os.path.join(ROOT, "research", "out", "mf", "*.csv")):
    x = pd.read_csv(f); x["code"] = os.path.basename(f)[:-4]; mfs.append(x)
mf = pd.concat(mfs).drop_duplicates(["code", "date"])
mf = mf.sort_values(["code", "date"])
def streak(s):
    s = s.fillna(False).astype(int); return s.groupby((s != s.shift()).cumsum()).cumsum() * s
mf["mf_buy_n"] = mf.groupby("code").mf.transform(lambda s: streak(s > 0))
mf["mf_sell_n"] = mf.groupby("code").mf.transform(lambda s: streak(s < 0))
mf["mf5"] = mf.groupby("code").mf.transform(lambda s: s.rolling(5).sum())
m = u.merge(mf, on=["code", "date"], how="inner")
m["mf_pct"] = m.mf / m.vol_k * 100
m["mf5_pct"] = m.mf5 / (m.vol_k * 5) * 100        # 近似：用今天量×5 當分母
m["oos"] = m.date_n > "2022-12-31"
m = m[m.date_n >= "2020-12-01"]
print("主力 A 層：", len(m), m.code.nunique(), m.date_n.min(), m.date_n.max())
C = {"全部（有主力資料）": pd.Series(True, index=m.index),
     "主力買超 ≥10% 量": m.mf_pct >= 10, "主力買超 ≥20% 量": m.mf_pct >= 20, "主力賣超 ≥10% 量": m.mf_pct <= -10,
     "主力買超 ≥10% 且漲 ≥5%": (m.mf_pct >= 10) & (m.ret >= 5),
     "主力賣超 ≥5% 但收漲 ≥3%（漲著出貨）": (m.mf_pct <= -5) & (m.ret >= 3),
     "主力賣超 ≥10% 但收漲 ≥3%": (m.mf_pct <= -10) & (m.ret >= 3),
     "主力連買 ≥3 天": m.mf_buy_n >= 3, "主力連賣 ≥3 天": m.mf_sell_n >= 3,
     "漲停 且 主力買超 ≥10%": m.limup & (m.mf_pct >= 10), "漲停 且 主力賣超（隔日沖?）": m.limup & (m.mf_pct < 0)}
rows = []
for band, bm in (("全部", m.sc >= 0), ("熱度0~1", m.sc <= 1), ("熱度≥2", m.sc >= 2)):
    for k, c in C.items():
        x = m[bm & c.fillna(False).astype(bool)]
        if len(x) < 30: continue
        a, b = x[~x.oos], x[x.oos]
        rows.append(dict(band=band, cond=k, n=len(x), m=x.dHC_n.mean(), big=x.big.mean() * 100, lu=x.limup_n.mean() * 100, exc=x.exc.mean(),
                         n_is=len(a), exc_is=a.exc.mean(), m_is=a.dHC_n.mean(), n_oos=len(b), exc_oos=b.exc.mean(), m_oos=b.dHC_n.mean()))
MF = pd.DataFrame(rows)
# 同熱度下「有 vs 沒有」的差
for band in ("熱度0~1", "熱度≥2"):
    base_ = MF[(MF.band == band) & (MF.cond == "全部（有主力資料）")].iloc[0]
    MF.loc[MF.band == band, "d_m"] = MF.loc[MF.band == band, "m"] - base_.m
MF.to_csv(os.path.join(OUT := os.path.join(HERE, "out"), "f_mf.csv"), index=False, encoding="utf-8-sig")
print(MF.round(2).to_string())

# ---------------- (2) 分點
con = sqlite3.connect(os.path.join(ROOT, "data", "stocks.db"))
br = pd.read_sql("select date,code,side,rank,branch,buy,sell from broker where date>='2025-07-01'", con)
br2 = pd.concat([pd.read_pickle(f).assign(code=os.path.basename(f)[3:-4]) for f in glob.glob(os.path.join(ROOT, "analysis", "short_ai", "cache", "br_*.pkl"))])
br3 = pd.concat([pd.read_pickle(f) for f in glob.glob(os.path.join(HERE, "cache", "br_hot*.pkl"))])
for x in (br2, br3):
    x.drop(x[x.side == "X"].index, inplace=True)
br = pd.concat([br, br2[["date", "code", "side", "rank", "branch", "buy", "sell"]], br3[["date", "code", "side", "rank", "branch", "buy", "sell"]]])
br = br.drop_duplicates(["code", "date", "side", "rank"])
norm = lambda s: re.sub(r"[-\s]|證券", "", s or "")
br["bn"] = br.branch.map(norm); br["net"] = br.buy - br.sell
FOREIGN = ["摩根士丹利", "高盛", "摩根大通", "瑞銀", "美林", "野村", "花旗", "麥格理", "匯豐", "德意志", "法銀", "巴克萊", "大和", "瑞士信貸"]
DT_LIST = ["凱基台北", "凱基站前", "凱基城中", "統一城中", "國票安和", "國票敦北法人", "元大土城永寧", "富邦建國", "群益金鼎大安", "凱基松山", "康和永和", "凱基復興", "富邦仁愛",
           "群益金鼎台北", "永豐金信義", "宏遠民生", "凱基宜蘭"]
br["is_dt"] = br.bn.isin(DT_LIST); br["is_fx"] = br.bn.apply(lambda s: any(k in s for k in FOREIGN))
h = u[(u.sc >= 2) & (u.date >= "2025-07-01")].copy()
hk = h[["code", "date", "vol_k"]]
b = br.merge(hk, on=["code", "date"], how="inner")
b["netp"] = b.net / b.vol_k * 100
g = b.groupby(["code", "date"])
F = pd.DataFrame({"br_mf": g.net.sum(), "br_dt": b[(b.side == "B") & b.is_dt].groupby(["code", "date"]).net.sum(),
                  "br_fx": b[b.is_fx].groupby(["code", "date"]).net.sum(), "br_top1": b[b.side == "B"].groupby(["code", "date"]).net.max(),
                  "n_dt_buy": b[(b.side == "B") & b.is_dt & (b.netp >= 1)].groupby(["code", "date"]).size()}).fillna(0).reset_index()
h = h.merge(F, on=["code", "date"], how="left")
h["has"] = h.br_mf.notna()
print("分點覆蓋（熱度≥2，2025/7~）：", h.has.mean().round(3), len(h))
h = h[h.has].copy()
for k in ("br_mf", "br_dt", "br_fx", "br_top1"):
    h[k + "_pct"] = h[k] / h.vol_k * 100
h["half2"] = h.date_n >= "2026-04-01"
Cb = {"全部（熱度≥2、有分點）": pd.Series(True, index=h.index),
      "隔日沖分點買超 ≥5% 量": h.br_dt_pct >= 5, "隔日沖分點買超 ≥10% 量": h.br_dt_pct >= 10, "隔日沖分點買超 <1%": h.br_dt_pct < 1,
      "≥2 家隔日沖各買超 ≥1%": h.n_dt_buy >= 2,
      "隔日沖 ≥5% 且前天漲停": (h.br_dt_pct >= 5) & h.limup, "漲停 但隔日沖 <1%": (h.br_dt_pct < 1) & h.limup,
      "隔日沖 ≥5% 且今天開高 1~3%": (h.br_dt_pct >= 5) & (h.gap_n > 1) & (h.gap_n <= 3),
      "外資券商合計買超 ≥10%": h.br_fx_pct >= 10, "外資券商合計賣超 ≥10%": h.br_fx_pct <= -10,
      "前15大主力買超 ≥15%": h.br_mf_pct >= 15, "前15大主力賣超 ≥5%": h.br_mf_pct <= -5,
      "單一分點買超 ≥10% 量": h.br_top1_pct >= 10, "單一分點買超 ≥20% 量": h.br_top1_pct >= 20}
rows = []
for k, c in Cb.items():
    x = h[c.fillna(False).astype(bool)]
    if len(x) < 20: continue
    a, bb = x[~x.half2], x[x.half2]
    rows.append(dict(cond=k, n=len(x), m=x.dHC_n.mean(), big=x.big.mean() * 100, lu=x.limup_n.mean() * 100, exc=x.exc.mean(),
                     n1=len(a), m1=a.dHC_n.mean(), lu1=a.limup_n.mean() * 100, n2=len(bb), m2=bb.dHC_n.mean(), lu2=bb.limup_n.mean() * 100))
BR = pd.DataFrame(rows); BR["d_m"] = BR.m - BR.m.iloc[0]
BR.to_csv(os.path.join(OUT, "f_br.csv"), index=False, encoding="utf-8-sig")
print(BR.round(2).to_string())

# 各分點：在熱度 ≥2 的股票上當買超前 15 且淨買 ≥2% 量 → 隔天高點→收盤
bb = b[(b.side == "B") & (b.netp >= 2)].merge(h[["code", "date", "dHC_n", "big", "limup_n", "exc", "half2", "date_n"]], on=["code", "date"], how="inner")
base_m = h.dHC_n.mean()
P = bb.groupby("bn").agg(n=("dHC_n", "size"), m=("dHC_n", "mean"), big=("big", "mean"), lu=("limup_n", "mean"), exc=("exc", "mean"), dt=("bn", lambda s: s.iloc[0] in DT_LIST))
P1 = bb[~bb.half2].groupby("bn").dHC_n.agg(["size", "mean"]); P2 = bb[bb.half2].groupby("bn").dHC_n.agg(["size", "mean"])
P = P.join(P1.rename(columns={"size": "n1", "mean": "m1"})).join(P2.rename(columns={"size": "n2", "mean": "m2"}))
P = P[(P.n >= 40)].copy()
P["big"] *= 100; P["lu"] *= 100; P["d"] = P.m - base_m
P["both"] = ((P.m1 - base_m) * (P.m2 - base_m) > 0) & (P.n1 >= 15) & (P.n2 >= 15)
P = P.sort_values("m", ascending=False)
P.to_csv(os.path.join(OUT, "f_branch.csv"), encoding="utf-8-sig")
print("基準（熱度≥2 有分點）", round(base_m, 2), "分點數", len(P))
print(P.head(25).round(2).to_string()); print(P.tail(15).round(2).to_string())

# ---------------- (3) 用前半段（~2026/3）挑「好的隔日沖分點」，後半段驗
bb_all = b[(b.side == "B") & (b.netp >= 2)].merge(h[["code", "date", "dHC_n", "half2"]], on=["code", "date"])
m1 = bb_all[~bb_all.half2].groupby("bn").dHC_n.agg(["size", "mean"])
base1 = bb_all[~bb_all.half2].dHC_n.mean()
good = m1[(m1["size"] >= 30) & (m1["mean"] >= base1 + 0.3)].index.tolist()
bad = m1[(m1["size"] >= 30) & (m1["mean"] <= base1 - 0.3)].index.tolist()
print("前半挑出 好：", good); print("前半挑出 差：", bad)
pick = lambda L: b[(b.side == "B") & b.bn.isin(L)].groupby(["code", "date"]).netp.sum()
h["good_p"] = h.set_index(["code", "date"]).index.map(pick(good)).fillna(0)
h["bad_p"] = h.set_index(["code", "date"]).index.map(pick(bad)).fillna(0)
rows = []
for k, c in {"全部": pd.Series(True, index=h.index), "好分點買超 ≥5%": h.good_p >= 5, "好分點買超 ≥10%": h.good_p >= 10,
             "差分點買超 ≥5%": h.bad_p >= 5, "好 ≥5% 且 差 <1%": (h.good_p >= 5) & (h.bad_p < 1)}.items():
    for half in (False, True):
        x = h[c & (h.half2 == half)]
        rows.append(dict(cond=k, half="後半(驗證)" if half else "前半(挑選)", n=len(x), m=x.dHC_n.mean(), big=x.big.mean() * 100, lu=x.limup_n.mean() * 100))
G = pd.DataFrame(rows); G.to_csv(os.path.join(OUT, "f_goodbr.csv"), index=False, encoding="utf-8-sig")
pd.Series({"good": "、".join(good), "bad": "、".join(bad)}).to_csv(os.path.join(OUT, "f_goodbr_list.csv"), encoding="utf-8-sig")
print(G.round(2).to_string())
