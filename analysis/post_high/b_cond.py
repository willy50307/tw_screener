"""B 層：1 分K 精確「高點後跌幅」＋ 模擬竭盡空 的條件比較。兩段：多頭 2/2~8/28、空頭 8/31~12/11。
輸出 out/b_cond.csv"""
import os, sys, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
from lib import *
f = pd.read_pickle(os.path.join(HERE, "cache", "bfeat.pkl"))
# bday（當天 D）與日K（前一天 t）同名欄位：當天的改名 _D，前一天的換回原名給 daily_conds 用
f = f.rename(columns={"touch": "touch_D", "hi": "hi_D", "pc": "pc_D", "dHC": "dHC_D"}).rename(columns={"touch_d": "touch", "hi_d": "hi", "pc_d": "pc", "dHC_d": "dHC_t"})
f["dHC"] = f.dHC_D
f = f[(f.val >= 1) & (f.close >= 10) & f.ret.notna()].copy()
f["dHC_n"] = f.dHC                       # 給 daily_conds 用（基準欄位名）
f["vol_k"] = f.volume / 1000
f["atrd"] = pd.qcut(f.atr20, 10, labels=False, duplicates="drop")
R = f[f.hi_D >= 3].copy()                                    # 理想：有拉 ≥3% 的日子
R["exc"] = R.dHL - R.groupby("atrd").dHL.transform("mean")
T = f[f.e_ret.notna()].copy()                              # 模擬竭盡空
T["exc"] = T.e_ret - T.groupby("atrd").e_ret.transform("mean")
COST = 0.3


def st(maskR, maskT):
    r, t = R[maskR.reindex(R.index).fillna(False).astype(bool)], T[maskT.reindex(T.index).fillna(False).astype(bool)]
    o = dict(nR=len(r), dHC=r.dHC.mean(), dHL=r.dHL.mean(), bigL=(r.dHL >= 5).mean() * 100, smallL=(r.dHL < 2.5).mean() * 100,
             lock=r.lock.mean() * 100, excR=r.exc.mean(),
             nT=len(t), ret=t.e_ret.mean(), win=(t.e_ret > 0).mean() * 100, big3=(t.e_ret >= 3).mean() * 100,
             stop=(t.e_kind == "stop").mean() * 100, mfe=t.e_mfe.mean(), excT=t.exc.mean())
    for nm, sel in (("bu", lambda x: x[~x.bear]), ("be", lambda x: x[x.bear])):
        rr, tt = sel(r), sel(t)
        o.update({f"nT_{nm}": len(tt), f"ret_{nm}": tt.e_ret.mean(), f"dHL_{nm}": rr.dHL.mean(), f"bigL_{nm}": (rr.dHL >= 5).mean() * 100})
    for k in [f"g{pb}_{sp}" for pb in (1, 2) for sp in (0.5, 1, 2, 99)]:
        tt = r if False else f.loc[t.index.union(r.index).intersection(f.index)] if False else None
        x = f.loc[maskT.reindex(f.index).fillna(False).astype(bool), k].dropna()
        o[k] = x.mean(); o[k + "_n"] = len(x)
        xb = f.loc[maskT.reindex(f.index).fillna(False).astype(bool) & f.bear, k].dropna(); o[k + "_be"] = xb.mean()
        xu = f.loc[maskT.reindex(f.index).fillna(False).astype(bool) & ~f.bear, k].dropna(); o[k + "_bu"] = xu.mean()
    # 獲利因子（扣成本）
    net = t.e_ret - COST
    o["pf"] = net[net > 0].sum() / max(-net[net < 0].sum(), 1e-9)
    return o


def run(conds):
    rows = []
    for cat, name, m in conds:
        m = pd.Series(np.asarray(m, dtype=object), index=f.index) if not isinstance(m, pd.Series) else m
        o = st(m, m) if (m.fillna(False).astype(bool).sum() >= 20) else dict(nT=int(m.fillna(False).astype(bool).sum()))
        o.update(cat=cat, name=name); rows.append(o)
    return pd.DataFrame(rows)


u = f
for k in ("fade20", "give20", "big20"): f[k] = np.nan     # 股性在 A 層已證實沒有超過波動度的資訊
C = daily_conds(u)
C = [c for c in C if not c[1].startswith("隔天拉") and "事後" not in c[1] and not c[1].startswith("股性")]
def add(cat, name, m): C.append((cat, name, m))
# 2 注意 / 處置
add("2 注意股", "前一天被公告注意", u.att == 1)
add("2 注意股", "前一天被注意（價格類 第1~5款）", (u.att == 1) & u.c_px.fillna(False).astype(bool))
add("2 注意股", "前一天被注意（週轉/量類 第10/11款）", (u.att == 1) & u.c_turn.fillna(False).astype(bool))
add("2 注意股", "前一天被注意 且 收紅", (u.att == 1) & (u.close > u.open))
add("2 注意股", "前一天被注意 且 收黑", (u.att == 1) & (u.close < u.open))
add("2 注意股", "前一天被注意 且 漲停", (u.att == 1) & u.limup)
add("2 注意股", "第一次被注意（近10天只這次）", (u.att == 1) & (u.att10 == 1))
add("2 注意股", "近 10 天被注意 ≥3 次", u.att10 >= 3)
add("2 注意股", "連續兩天被注意", (u.att == 1) & (u.att_p == 1))
add("2 注意股", "沒被注意（對照）", u.att != 1)
add("2 注意股", "處置中（分盤撮合）", u.disp.str.contains("in"))
add("2 注意股", "處置第一天", u.disp.str.contains("in1"))
add("2 注意股", "進處置前一天", u.disp.str.contains("pre"))
add("2 注意股", "出關當天", u.disp.str.contains("out"))
# 6 融資
add("6 融資", "融資增 ≥5%（餘額）", u.m_pct >= 5)
add("6 融資", "融資增 ≥10%", u.m_pct >= 10)
add("6 融資", "融資增 ≥ 成交量 5%", u.m_vol >= 5)
add("6 融資", "融資增 ≥ 成交量 10%", u.m_vol >= 10)
add("6 融資", "融資增 ≥5% 且 前天漲 ≥5%", (u.m_pct >= 5) & (u.ret >= 5))
add("6 融資", "融資減 ≥5%", u.m_pct <= -5)
add("6 融資", "5 日融資增 ≥15%", u.m_pct5 >= 15)
add("6 融資", "20 日融資增 ≥30%", u.m_pct20 >= 30)
add("6 融資", "融資使用率(餘額/股本) ≥10%", u.m_use >= 10)
add("6 融資", "融券增 ≥ 成交量 3%", u.s_vol >= 3)
add("6 融資", "券資比 ≥20%", u.ms_ratio >= 20)
add("6 融資", "資增券減（融資增≥3% 且 融券減）", (u.m_pct >= 3) & (u.s_chg < 0))
# 4 法人
add("4 法人", "外資大買 ≥10% 量", u.fi_pct >= 10)
add("4 法人", "外資大賣 ≥10% 量", u.fi_pct <= -10)
add("4 法人", "外資大買 ≥10% 且漲 ≥5%", (u.fi_pct >= 10) & (u.ret >= 5))
add("4 法人", "外資大賣 ≥10% 且漲 ≥3%（拉高出貨）", (u.fi_pct <= -10) & (u.ret >= 3))
add("4 法人", "投信大買 ≥5% 量", u.it_pct >= 5)
add("4 法人", "投信大賣 ≥5% 量", u.it_pct <= -5)
add("4 法人", "土洋都賣（外資、投信都賣超）", (u.fi < 0) & (u.it < 0))
add("4 法人", "土洋都賣 各 ≥3% 量", (u.fi_pct <= -3) & (u.it_pct <= -3))
add("4 法人", "土洋都買 各 ≥3% 量", (u.fi_pct >= 3) & (u.it_pct >= 3))
add("4 法人", "土洋對作（外資買投信賣）", (u.fi_pct >= 3) & (u.it_pct <= -3))
add("4 法人", "外資連賣 ≥3 天", u.fi_sell_n >= 3)
add("4 法人", "外資連買 ≥3 天", u.fi_buy_n >= 3)
add("4 法人", "自營避險大買 ≥5% 量", u.dh_pct >= 5)
add("4 法人", "自營自行大買 ≥3% 量", u.dp_pct >= 3)
add("4 法人", "法人都沒什麼動（|外|,|投|<1%）", (u.fi_pct.abs() < 1) & (u.it_pct.abs() < 1))
# 7 主力
add("7 主力", "主力買超 ≥10% 量", u.mf_pct >= 10)
add("7 主力", "主力買超 ≥20% 量", u.mf_pct >= 20)
add("7 主力", "主力賣超 ≥10% 量", u.mf_pct <= -10)
add("7 主力", "主力買超 ≥10% 且漲 ≥5%", (u.mf_pct >= 10) & (u.ret >= 5))
add("7 主力", "主力賣超 ≥5% 但收漲 ≥3%（漲著出貨）", (u.mf_pct <= -5) & (u.ret >= 3))
add("7 主力", "主力連買 ≥3 天", u.mf_buy_n >= 3)
add("7 主力", "主力連賣 ≥3 天", u.mf_sell_n >= 3)
add("7 主力", "5 日主力買超 ≥10% 量", u.mf5_pct >= 10)
add("7 主力", "有主力資料（對照）", u.mf_pct.notna())
# 4b 分點
HB = u.br_has == 1
add("4 分點", "有分點資料（對照）", HB)
add("4 分點", "隔日沖分點買超 ≥5% 量", HB & (u.br_dt_pct >= 5))
add("4 分點", "隔日沖分點買超 ≥10% 量", HB & (u.br_dt_pct >= 10))
add("4 分點", "隔日沖買超 ≥5% 且漲停", HB & (u.br_dt_pct >= 5) & u.limup)
add("4 分點", "漲停 但隔日沖 <1%（對照）", HB & (u.br_dt_pct < 1) & u.limup)
add("4 分點", "隔日沖 ≥5% 且隔天開高 ≥2%", HB & (u.br_dt_pct >= 5) & (u.gap_n >= 2))
add("4 分點", "單一分點買超 ≥10% 量", HB & (u.br_top1_pct >= 10))
add("4 分點", "外資券商合計買超 ≥10%", HB & (u.br_fx_pct >= 10))
add("4 分點", "外資券商合計賣超 ≥10%", HB & (u.br_fx_pct <= -10))
add("4 分點", "分點主力買超 ≥15%", HB & (u.br_mf_pct >= 15))
# 12 盤中（進場那一刻看得到的；只對模擬空有意義）
add("12 盤中", "進場 09:30 前", u.e_t < 30)
add("12 盤中", "進場 09:30~10:30", (u.e_t >= 30) & (u.e_t < 90))
add("12 盤中", "進場 10:30~12:00", (u.e_t >= 90) & (u.e_t < 180))
add("12 盤中", "進場 12:00 後", u.e_t >= 180)
add("12 盤中", "高點時漲 3~5%", (u.e_rally >= 3) & (u.e_rally < 5))
add("12 盤中", "高點時漲 5~7%", (u.e_rally >= 5) & (u.e_rally < 7))
add("12 盤中", "高點時漲 ≥7%（沒碰漲停）", (u.e_rally >= 7) & ~u.e_touch.fillna(False).astype(bool))
add("12 盤中", "高點碰過漲停（打開後回 1%）", u.e_touch.fillna(False).astype(bool))
add("12 盤中", "進場價在均價線上 ≥2%", u.e_vwap >= 2)
add("12 盤中", "進場價在均價線上 0~2%", (u.e_vwap >= 0) & (u.e_vwap < 2))
add("12 盤中", "進場價已在均價線下", u.e_vwap < 0)
add("12 盤中", "進場時累積量 ≥ 20日均量（爆量）", u.e_volr >= 1)
add("12 盤中", "進場時累積量 < 20日均量 30%", u.e_volr < 0.3)
add("12 盤中", "開高 ≥3% 後拉高", u.e_gap >= 3)
add("12 盤中", "開平/開低 後拉上來（開 ≤0）", u.e_gap <= 0)
res = run(C)
res.to_csv(os.path.join(HERE, "out", "b_cond.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 260); pd.set_option("display.max_rows", 400)
print(res[["cat", "name", "nR", "dHL", "bigL", "lock", "excR", "nT", "ret", "win", "big3", "stop", "pf", "excT", "ret_bu", "ret_be", "nT_bu", "nT_be"]].round(2).to_string())
