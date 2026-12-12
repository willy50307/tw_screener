"""分點特徵：隔日沖（名單 + 資料算出的翻轉率）、主力買超、單一分點連買天數、外資券商"""
import glob, re, numpy as np, pandas as pd
from common import *
FOREIGN = ["摩根士丹利", "高盛", "摩根大通", "瑞銀", "美林", "野村", "花旗", "麥格理", "匯豐", "德意志", "法銀", "巴克萊", "大和", "瑞士信貸"]
DT_LIST = ["凱基台北", "凱基站前", "凱基城中", "統一城中", "國票安和", "國票敦北法人", "元大土城永寧", "富邦建國", "群益金鼎大安", "凱基松山", "康和永和", "凱基復興", "富邦仁愛"]
norm = lambda s: re.sub(r"[-\s]|證券", "", s or "")
b = pd.concat([pd.read_pickle(f).assign(code=f.split("br_")[1][:-4]) for f in glob.glob(os.path.join(BASE, "cache", "br_*.pkl"))])
b = b[b.side != "X"].copy()
b["net"] = b.buy - b.sell
b["bn"] = b.branch.map(norm)
d = load_daily()[["code", "date", "vol_k"]]
b = b.merge(d, on=["code", "date"], how="left")
b["netp"] = b.net / b.vol_k * 100
days = sorted(b.date.unique()); nxt = dict(zip(days[:-1], days[1:]))
# 資料算的隔日沖翻轉率：某分點某檔買超（≥0.5%量）→ 隔天出現在該檔賣超名單的比例（只用 10/31 以前算，避免偷看）
bb = b[(b.side == "B") & (b.netp >= 0.5)][["code", "date", "bn"]]
ss = b[b.side == "S"][["code", "date", "bn"]].assign(sold=1)
bb["dn"] = bb.date.map(nxt)
m = bb.merge(ss.rename(columns={"date": "dn"}), on=["code", "dn", "bn"], how="left")
m = m[m.date <= SPLIT]
m["sold"] = m.sold.fillna(0)
flip = m.groupby("bn").sold.agg(["size", "mean"]); flip.columns = ["n", "flip"]
flip = flip[[not any(k in i for k in FOREIGN) for i in flip.index]]
DT_DATA = flip[(flip.n >= 15) & (flip.flip >= 0.45)].sort_values("flip", ascending=False)
print("資料算出的隔日沖分點（10/31 前、買超後隔天賣超 ≥45%、≥15 次）：", len(DT_DATA))
print(DT_DATA.head(25))
DT_DATA.to_csv("out_dt_branches.csv", encoding="utf-8-sig")
dtset = set(DT_DATA.index) | set(DT_LIST)
b["is_dt"] = b.bn.isin(dtset)
b["is_fx"] = b.bn.apply(lambda s: any(k in s for k in FOREIGN))
g = b.groupby(["code", "date"])
F = pd.DataFrame({
    "mf_pct": g.apply(lambda x: x[x.side == "B"].net.sum() + x[x.side == "S"].net.sum()) ,   # 買超前15 淨 + 賣超前15 淨（負）
    "dt_pct": g.apply(lambda x: x[(x.side == "B") & x.is_dt].net.sum()),
    "fx_pct": g.apply(lambda x: x[x.is_fx].net.sum()),
    "top1_pct": g.apply(lambda x: x[x.side == "B"].netp.max()),
    "vol_k": g.vol_k.first(),
}).reset_index()
for k in ["mf_pct", "dt_pct", "fx_pct"]:
    F[k] = F[k] / F.vol_k * 100
F = F.sort_values(["code", "date"])
def streak(s):
    s = s.astype(int); return s.groupby((s != s.shift()).cumsum()).cumsum() * s
F["dt_days"] = F.groupby("code").dt_pct.transform(lambda s: streak(s >= 2))
F["mf_days"] = F.groupby("code").mf_pct.transform(lambda s: streak(s > 0))
# 單一分點連買：同一分點每天都在買超前15、淨買 ≥0.5% 量、且沒出現在賣超前15
bb2 = b[(b.side == "B") & (b.netp >= 0.5)][["code", "date", "bn", "netp"]]
sold = set(map(tuple, b[b.side == "S"][["code", "date", "bn"]].values))
rows = []
for (c, bn), x in bb2.groupby(["code", "bn"]):
    x = x.sort_values("date"); run = 0; cum = 0; last = None
    for r in x.itertuples():
        run = run + 1 if (last is not None and nxt.get(last) == r.date) else 1
        cum = cum + r.netp if run > 1 else r.netp
        rows.append((c, r.date, bn, run, cum)); last = r.date
S = pd.DataFrame(rows, columns=["code", "date", "bn", "run", "cum"])
S = S.sort_values("run").groupby(["code", "date"]).last().reset_index().rename(columns={"run": "big_run", "cum": "big_cum", "bn": "big_bn"})
F = F.merge(S, on=["code", "date"], how="left")
F["big_run"] = F.big_run.fillna(0)
F.to_pickle(os.path.join(BASE, "cache", "brfeat.pkl"))
print(F.describe().round(2).T)
