"""台指期日盤：日 K（fut_tx 近月一般盤）＋ 5 分 K（intraday TX，7/20 起）"""
import os, sqlite3, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); DB = os.path.join(HERE, "..", "..", "data", "stocks.db")
def daily():
    c = sqlite3.connect(DB)
    f = pd.read_sql("select date,contract,open,high,low,close,volume from fut_tx where session='一般' and contract not like '%/%' and date>='2026-03-01'", c)
    f = f.sort_values("volume").groupby("date").tail(1).sort_values("date"); f["d"] = f.date.str.replace("-", "")
    f["prevC"] = np.where(f.contract == f.contract.shift(1), f.close.shift(1), np.nan)
    # 換月：用前一天同合約收盤
    g = pd.read_sql("select date,contract,close from fut_tx where session='一般' and contract not like '%/%' and date>='2026-03-01'", c)
    g["d"] = g.date.str.replace("-", ""); gi = g.set_index(["d", "contract"]).close
    dl = list(f.d)
    for i, r in f.reset_index(drop=True).iterrows():
        if np.isnan(r.prevC) and i > 0:
            try: f.loc[f.d == r.d, "prevC"] = gi.loc[(dl[i - 1], r.contract)]
            except KeyError: pass
    f = f.set_index("d")
    f["oc"] = (f.close - f.open) / f.open * 100; f["cc"] = (f.close - f.prevC) / f.prevC * 100
    f["gap"] = (f.open - f.prevC) / f.prevC * 100; f["rng"] = (f.high - f.low) / f.open * 100
    f["up_o"] = (f.high - f.open) / f.open * 100; f["dn_o"] = (f.open - f.low) / f.open * 100
    return f[["open", "high", "low", "close", "prevC", "oc", "cc", "gap", "rng", "up_o", "dn_o"]]
def bars5():
    c = sqlite3.connect(DB)
    b = pd.read_sql("select ts,open,high,low,close from intraday where code='TX' and tf='5'", c)
    dt = pd.to_datetime(b.ts, unit="s"); b["d"] = dt.dt.strftime("%Y%m%d"); hm = dt.dt.hour * 100 + dt.dt.minute
    return b[(hm >= 845) & (hm < 1345)].sort_values("ts")
if __name__ == "__main__":
    import sys; sys.stdout.reconfigure(encoding="utf-8")
    D = daily(); print(D.loc["20260501":"20260525"].round(2).to_string()); B = bars5(); print(B.d.min(), B.groupby("d").size().describe())
