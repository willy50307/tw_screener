"""B 層特徵：bday（1 分K 每天結果）＋ 前一天日K特徵 ＋ 注意/處置 ＋ 融資券 ＋ 三大法人 ＋ 主力買賣超 ＋ 分點（隔日沖）
→ cache/bfeat.pkl"""
import os, sys, glob, re, sqlite3, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..", "..")
con = sqlite3.connect(os.path.join(ROOT, "data", "stocks.db"))
b = pd.read_pickle(os.path.join(HERE, "cache", "bday.pkl"))
d = pd.read_pickle(os.path.join(HERE, "cache", "daily.pkl"))
d = d[d.date >= "2025-09-01"].copy()
d["vol_k"] = d.volume / 1000
codes = set(b.code)
d = d[d.code.isin(codes)]
days = sorted(pd.read_sql("select distinct date from prices where code='2330' and date>='2025-09-01'", con).date)
nxt = dict(zip(days[:-1], days[1:])); prv = {v: k for k, v in nxt.items()}

# ---- 注意股（公告日 = t，影響 t+1）
att = pd.read_sql("select code,date,clauses from attention", con).drop_duplicates(["code", "date"])
att["c_px"] = att.clauses.str.contains(r"(^|,)(1|2|3|4|5)(,|$)")         # 價格類（第一~五款）
att["c_turn"] = att.clauses.str.contains(r"(^|,)(10|11)(,|$)")          # 週轉/成交量類
att["att"] = 1
att = att.sort_values(["code", "date"])
d = d.merge(att[["code", "date", "att", "c_px", "c_turn", "clauses"]], on=["code", "date"], how="left")
d["att"] = d.att.fillna(0)
d["att10"] = d.groupby("code").att.transform(lambda s: s.rolling(10, min_periods=1).sum())   # 近 10 天被注意幾次（含 t）
d["att_p"] = d.groupby("code").att.shift().fillna(0)
# ---- 處置
disp = pd.read_sql("select code,start,end,measure from disposal", con)
def disp_state(code, D):
    x = DSP.get(code)
    if x is None: return ""
    st = []
    for s, e in x:
        if s <= D <= e: st.append("in" + ("1" if D == s else ""))
        if nxt.get(e) == D: st.append("out")
        if nxt.get(D) == s: st.append("pre")
    return ",".join(st)
DSP = {c: list(zip(g.start, g.end)) for c, g in disp.groupby("code")}

# ---- 融資券（t）
mg = pd.read_sql("select * from margin where date>='2025-09-01'", con)
mg["m_chg"] = mg.m_bal - mg.m_prev; mg["s_chg"] = mg.s_bal - mg.s_prev
mg = mg.sort_values(["code", "date"])
mg["m_chg5"] = mg.groupby("code").m_chg.transform(lambda s: s.rolling(5).sum())
mg["m_bal20"] = mg.groupby("code").m_bal.shift(20)
d = d.merge(mg[["code", "date", "m_bal", "m_prev", "m_chg", "s_chg", "s_bal", "m_chg5", "m_bal20"]], on=["code", "date"], how="left")
d["m_pct"] = d.m_chg / d.m_prev.replace(0, np.nan) * 100           # 融資餘額增幅 %
d["m_vol"] = d.m_chg / d.vol_k * 100                                # 融資增加 ÷ 成交量 %
d["m_pct5"] = d.m_chg5 / (d.m_bal - d.m_chg5).replace(0, np.nan) * 100
d["m_pct20"] = (d.m_bal / d.m_bal20.replace(0, np.nan) - 1) * 100
d["s_vol"] = d.s_chg / d.vol_k * 100
d["ms_ratio"] = d.s_bal / d.m_bal.replace(0, np.nan) * 100          # 券資比
d["m_use"] = d.m_bal * 1000 / d.shares * 100                        # 融資餘額 ÷ 股本（近似使用率）

# ---- 三大法人（t）
inst = pd.read_sql("select * from inst where date>='2025-09-01'", con)
d = d.merge(inst, on=["code", "date"], how="left")
for k in ["fi", "it", "dp", "dh"]:
    d[k + "_pct"] = d[k] / d.vol_k * 100
d = d.sort_values(["code", "date"])
def streak(s):
    s = s.fillna(False).astype(int); return s.groupby((s != s.shift()).cumsum()).cumsum() * s
d["fi_buy_n"] = d.groupby("code").fi.transform(lambda s: streak(s > 0))
d["fi_sell_n"] = d.groupby("code").fi.transform(lambda s: streak(s < 0))
d["it_buy_n"] = d.groupby("code").it.transform(lambda s: streak(s > 0))
d["fi5_pct"] = d.groupby("code").fi.transform(lambda s: s.rolling(5).sum()) / d.groupby("code").vol_k.transform(lambda s: s.rolling(5).sum()) * 100

# ---- 主力買賣超（MoneyDJ 前15，research/out/mf，到 10/27）
mfs = []
for f in glob.glob(os.path.join(ROOT, "research", "out", "mf", "*.csv")):
    c = os.path.basename(f)[:-4]
    if c not in codes: continue
    x = pd.read_csv(f); x = x[x.date >= "2025-09-01"]; x["code"] = c; mfs.append(x)
mf = pd.concat(mfs)
d = d.merge(mf, on=["code", "date"], how="left")
d["mf_pct"] = d.mf / d.vol_k * 100
d["mf_buy_n"] = d.groupby("code").mf.transform(lambda s: streak(s > 0))
d["mf_sell_n"] = d.groupby("code").mf.transform(lambda s: streak(s < 0))
d["mf5_pct"] = d.groupby("code").mf.transform(lambda s: s.rolling(5).sum()) / d.groupby("code").vol_k.transform(lambda s: s.rolling(5).sum()) * 100

# ---- 分點（db broker 表 ＋ short_ai 88 檔快取）
FOREIGN = ["摩根士丹利", "高盛", "摩根大通", "瑞銀", "美林", "野村", "花旗", "麥格理", "匯豐", "德意志", "法銀", "巴克萊", "大和", "瑞士信貸"]
DT_LIST = ["凱基台北", "凱基站前", "凱基城中", "統一城中", "國票安和", "國票敦北法人", "元大土城永寧", "富邦建國", "群益金鼎大安", "凱基松山", "康和永和", "凱基復興", "富邦仁愛",
           "群益金鼎台北", "永豐金信義", "宏遠民生", "凱基宜蘭"]
norm = lambda s: re.sub(r"[-\s]|證券", "", s or "")
br = pd.read_sql("select date,code,side,rank,branch,buy,sell from broker where date>='2026-01-01'", con)
br2 = pd.concat([pd.read_pickle(f).assign(code=os.path.basename(f)[3:-4]) for f in glob.glob(os.path.join(ROOT, "analysis", "short_ai", "cache", "br_*.pkl"))])
br2 = br2[br2.side != "X"][["date", "code", "side", "rank", "branch", "buy", "sell"]]
have = set(zip(br.code, br.date))
br2 = br2[[(c, t) not in have for c, t in zip(br2.code, br2.date)]]
br = pd.concat([br, br2], ignore_index=True)
_hot = glob.glob(os.path.join(HERE, "cache", "br_hot*.pkl"))          # 12/15 補抓：熱度 ≥2 的檔日（2025/7~）
if _hot:
    br3 = pd.concat([pd.read_pickle(x) for x in _hot], ignore_index=True); br3 = br3[br3.side != "X"][["date", "code", "side", "rank", "branch", "buy", "sell"]]
    have = set(zip(br.code, br.date)); br3 = br3[[(c, t) not in have for c, t in zip(br3.code, br3.date)]]
    br = pd.concat([br, br3], ignore_index=True)
br = br[br.code.isin(codes)]
br["bn"] = br.branch.map(norm); br["net"] = br.buy - br.sell
br["is_dt"] = br.bn.isin(DT_LIST); br["is_fx"] = br.bn.apply(lambda s: any(k in s for k in FOREIGN))
g = br.groupby(["code", "date"])
B = pd.DataFrame({"br_mf": g.net.sum(),                                       # 買超前15淨 + 賣超前15淨 = 主力買賣超
                  "br_dt": br[(br.side == "B") & br.is_dt].groupby(["code", "date"]).net.sum(),
                  "br_dt_s": br[(br.side == "S") & br.is_dt].groupby(["code", "date"]).net.sum(),
                  "br_fx": br[br.is_fx].groupby(["code", "date"]).net.sum(),
                  "br_top1": br[br.side == "B"].groupby(["code", "date"]).net.max(),
                  "br_bot1": br[br.side == "S"].groupby(["code", "date"]).net.min()}).reset_index()
B["br_has"] = 1
d = d.merge(B, on=["code", "date"], how="left")
for k in ["br_mf", "br_dt", "br_dt_s", "br_fx", "br_top1", "br_bot1"]:
    d[k + "_pct"] = d[k].fillna(0) / d.vol_k * 100
# 隔日沖前一天買 → t 天賣：t-1 的 br_dt
d["br_dt_prev_pct"] = d.groupby("code").br_dt_pct.shift()

keep = [c for c in d.columns if c not in ("open_n", "high_n", "low_n", "close_n", "dHC_n", "lc_n")]
x = d[keep].rename(columns={"date": "date_t"}).rename(columns={"date_n": "date"})
f = b.merge(x, on=["code", "date"], how="left", suffixes=("", "_d"))
f["disp"] = [disp_state(c, D) for c, D in zip(f.code, f.date)]
f["bear"] = f.date >= "2026-08-31"            # 空頭研究期；2~8 月當樣本外（多頭）
f.to_pickle(os.path.join(HERE, "cache", "bfeat.pkl"))
print(f.shape, f.ret.notna().mean(), f.att.notna().mean(), f.m_pct.notna().mean(), f.fi_pct.notna().mean(), f.mf_pct.notna().mean(), f.br_has.notna().mean())
