"""(1) 籌碼/注意條件「扣掉價格熱度」後還有沒有用：在同一個熱度分數區間裡比有/沒有。
(2) A 層兩兩組合搜尋：2015~2022 找、2023~2026 驗。"""
import os, sys, itertools, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
from lib import *
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
f = pd.read_pickle(os.path.join(HERE, "cache", "bscore.pkl"))
f["lo"] = f.sc <= 1
F = {"前一天被注意": f.att == 1,
     "前一天被注意且收紅": (f.att == 1) & (f.close > f.open),
     "隔日沖買超≥5%": (f.br_has == 1) & (f.br_dt_pct >= 5),
     "隔日沖買超≥10%": (f.br_has == 1) & (f.br_dt_pct >= 10),
     "外資大賣≥10%且漲≥3%": (f.fi_pct <= -10) & (f.ret >= 3),
     "外資大買≥10%": f.fi_pct >= 10,
     "外資大賣≥10%": f.fi_pct <= -10,
     "土洋都賣": (f.fi < 0) & (f.it < 0),
     "投信大買≥5%": f.it_pct >= 5,
     "融資增≥5%": f.m_pct >= 5,
     "融資增≥10%": f.m_pct >= 10,
     "券資比≥20%": f.ms_ratio >= 20,
     "主力買超≥10%": f.mf_pct >= 10,
     "主力賣超≥5%但漲≥3%": (f.mf_pct <= -5) & (f.ret >= 3),
     "分點主力買超≥15%": (f.br_has == 1) & (f.br_mf_pct >= 15),
     "MACD紅柱縮≥40%": (f.mh > 0) & (f.hshrink >= 0.4),
     "MACD死叉當天": (f.mh < 0) & (f.mh_p > 0),
     "長上影≥3%收紅": (f.upsh >= 3) & (f.close > f.open),
     "長下影≥3%收紅": (f.losh >= 3) & (f.close > f.open),
     "長上影≥3%收黑": (f.upsh >= 3) & (f.close < f.open),
     "出關當天": f.disp.str.contains("out"),
     "處置中": f.disp.str.contains("in")}
rows = []
for nm, m in F.items():
    m = m.fillna(False).astype(bool)
    for band, bm in (("分數0~1", f.sc <= 1), ("分數≥2", f.sc >= 2)):
        for has in (True, False):
            x = f[bm & (m == has)]
            t = x[x.g1_99.notna()]; r = x[x.hi_D >= 3]
            rows.append(dict(cond=nm, band=band, has="有" if has else "沒有", nR=len(r), dHL=r.dHL.mean(), bigL=(r.dHL >= 5).mean() * 100,
                             lock=r.lock.mean() * 100, nT=len(t), g05=t["g1_0.5"].mean(), g99=t.g1_99.mean(),
                             g99_bu=t[~t.bear].g1_99.mean(), g99_be=t[t.bear].g1_99.mean()))
I = pd.DataFrame(rows)
I.to_csv(os.path.join(HERE, "out", "c_incr.csv"), index=False, encoding="utf-8-sig")
W = I.pivot_table(index=["cond", "band"], columns="has", values=["nT", "dHL", "g99", "g05"]).round(2)
print(W.to_string())

# ---------- (2) A 層組合搜尋
u = pd.read_pickle(os.path.join(HERE, "cache", "univ.pkl"))
blk, red = u.close < u.open, u.close > u.open
BF = {"前天漲≥4%紅K": (u.ret >= 4) & red, "前天漲停": u.nlimup >= 1, "≥2板": u.nlimup >= 2, "6日漲≥25%": u.ret6 >= 25,
      "乖離20≥15%": u.bias20 >= 15, "週轉≥10%": u.turn >= 10, "量比≥3": u.vr5 >= 3, "創60日高": u.close > u.hh60p,
      "長上影≥3%": u.upsh >= 3, "長下影≥3%": u.losh >= 3, "收黑": blk, "炸板": u.touch & ~u.limup, "振幅≥8%": u.rng >= 8,
      "跳空≥3%": u.gap >= 3, "MACD紅柱縮≥40%": (u.mh > 0) & (u.hshrink >= 0.4), "MACD紅柱放大": (u.mh > 0) & (u.hshrink <= 0.001),
      "MACD死叉": (u.mh < 0) & (u.mh_p > 0), "連3紅": u.nred >= 3, "近10天≥3漲停": u.limup10 >= 3,
      "隔天開高1~3%": (u.gap_n > 1) & (u.gap_n <= 3), "隔天開高3~9%": (u.gap_n > 3) & (u.gap_n < 9), "隔天開低": u.gap_n < 0,
      "大盤前天跌≥1%": u.tx_ret <= -1, "大盤在月線下": u.tx_ma20b < 0, "股價<50": u.close < 50, "股價≥200": u.close >= 200,
      "ATR≥6%": u.atr20 >= 6, "斷板隔天": ~u.limup & (u.nlimup_p >= 2), "60日漲≥100%": u.ret60 >= 100}
BF = {k: v.fillna(False).astype(bool).values for k, v in BF.items()}
y = u.exc.values; dh = u.dHC_n.values; big = u.big.values; lu = u.limup_n.astype(float).values; oos = u.oos.values
rows = []
for (a, ma), (b, mb) in itertools.combinations(BF.items(), 2):
    m = ma & mb
    mi, mo = m & ~oos, m & oos
    if mi.sum() < 300 or mo.sum() < 150: continue
    rows.append(dict(a=a, b=b, n_is=mi.sum(), n_oos=mo.sum(), exc_is=np.nanmean(y[mi]), exc_oos=np.nanmean(y[mo]), m_is=dh[mi].mean(), m_oos=dh[mo].mean(),
                     big_is=big[mi].mean() * 100, big_oos=big[mo].mean() * 100, lu_is=lu[mi].mean() * 100, lu_oos=lu[mo].mean() * 100))
P = pd.DataFrame(rows).sort_values("exc_is", ascending=False)
P.to_csv(os.path.join(HERE, "out", "c_pairs.csv"), index=False, encoding="utf-8-sig")
print(P.head(30).round(2).to_string())
print("排名前 30 在樣本外的 exc 與樣本內相關：", np.corrcoef(P.exc_is, P.exc_oos)[0, 1].round(3))
# 找跌幅大但鎖漲停率低的
Q = P[(P.lu_is < 15) & (P.lu_oos < 15)].sort_values("exc_is", ascending=False)
print(Q.head(20).round(2).to_string())
Q.to_csv(os.path.join(HERE, "out", "c_pairs_lowlock.csv"), index=False, encoding="utf-8-sig")
