"""台指期日盤每天歸類 → out/tx_days.csv。資料：stocks.db intraday code=TX tf=5（ts 為台北時間當 UTC 存）、fut_tx 一般盤近月收盤當昨收。
路徑版四種 SOP（日盤 08:45–13:45）：
  破底翻＝先低後高、開盤後先殺 ≥0.5% 且占全日振幅 ≥30%，再拉上來；不到門檻＝趨勢多
  拉高回落＝先高後低、開盤後先拉 ≥0.5% 且占全日振幅 ≥30%，再殺下來；不到門檻＝趨勢空
跳空版四種：開高/開低（開盤 vs 昨日日盤收）× 走高/走低（收盤 vs 開盤）"""
import os, sqlite3, pandas as pd, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); DB = os.path.join(HERE, "..", "..", "data", "stocks.db")
X = 0.5
def load():
    c = sqlite3.connect(DB)
    b = pd.read_sql("select ts,open,high,low,close from intraday where code='TX' and tf='5'", c)
    b["dt"] = pd.to_datetime(b.ts, unit="s"); b["d"] = b.dt.dt.strftime("%Y%m%d")
    hm = b.dt.dt.hour * 100 + b.dt.dt.minute; b = b[(hm >= 845) & (hm < 1345)].sort_values("ts")
    rows = []
    for d, g in b.groupby("d"):
        if len(g) < 40: continue
        O, C = g.open.iloc[0], g.close.iloc[-1]; H, L = g.high.max(), g.low.min()
        th, tl = g.ts[g.high.idxmax()], g.ts[g.low.idxmin()]
        dn, up = (O - L) / O * 100, (H - O) / O * 100
        rng = (H - L) / O * 100
        if tl < th: sop = "破底翻" if dn >= X and dn >= rng * 0.3 else "趨勢多"
        else: sop = "拉高回落" if up >= X and up >= rng * 0.3 else "趨勢空"
        rows.append(dict(d=d, O=O, H=H, L=L, C=C, oc=(C - O) / O * 100, rng=(H - L) / O * 100, dn=dn, up=up,
                         t_hi=pd.to_datetime(th, unit="s").strftime("%H:%M"), t_lo=pd.to_datetime(tl, unit="s").strftime("%H:%M"), sop=sop))
    D = pd.DataFrame(rows).set_index("d")
    # 昨收：前一個交易日日盤最後一根
    f = pd.read_sql("select date,contract,open,close,volume from fut_tx where session='一般' and contract not like '%/%'", c)
    f = f.sort_values("volume").groupby("date").tail(1).sort_values("date"); f["d"] = f.date.str.replace("-", "")
    f["gapF"] = (f.open - f.close.shift(1)) / f.close.shift(1) * 100   # 同一近月可能換月：換月那天不準
    f["same"] = f.contract == f.contract.shift(1)
    D = D.join(f.set_index("d")[["gapF", "same"]])
    D["prevC"] = D.C.shift(1)
    D["gap"] = np.where(D.same == True, D.gapF, (D.O - D.prevC) / D.prevC * 100)   # 換月那天改用 5 分 K 前一天收
    D["sop2"] = np.where(D.gap >= 0, "開高", "開低") + np.where(D.oc >= 0, "走高", "走低")
    return D, b
if __name__ == "__main__":
    D, _ = load(); D.round(2).to_csv(os.path.join(HERE, "out", "tx_days.csv"), encoding="utf-8-sig")
    print(D.loc["20261101":].round(2).to_string())
