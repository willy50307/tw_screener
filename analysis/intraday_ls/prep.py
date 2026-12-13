"""把 k1lu（熱門池 626 檔）＋ k1old/k1（AI 池）的 1 分K 轉成每檔一個 npz：(天數, 270 分鐘) 格點陣列
分鐘格：0=09:00 … 268=13:28，269=13:30 收盤集合競價。沒成交的分鐘：價沿用前一分、量 0。
第一分鐘 open 改用日K open（開盤集合競價），最後收盤價用日K close。"""
import os, sys, glob, numpy as np, pandas as pd
from multiprocessing import Pool
sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__)); SA = os.path.join(HERE, "..", "short_ai")
OUT = os.path.join(HERE, "cache", "grid"); NB = 270
DL = None
def dl():
    global DL
    if DL is None:
        d = pd.read_pickle(os.path.join(SA, "cache", "new_daily.pkl"))
        DL = {k: g.set_index("date") for k, g in d.groupby("code")}
    return DL
def read1(path):
    if not os.path.exists(path) or os.path.getsize(path) < 100: return None
    df = pd.read_csv(path, header=None, names=["dt", "open", "high", "low", "close", "volume"], skipinitialspace=True)
    df.index = pd.to_datetime(df.dt, format="%Y/%m/%d %H:%M") - pd.Timedelta(minutes=1)
    return df.drop(columns="dt").astype(float)

def run(args):
    pool, c = args
    if pool == "AI":
        a = [read1(os.path.join(SA, "cache", f, f"{c}.csv")) for f in ("k1old", "k1")]; a = [x for x in a if x is not None]
        if not a: return c, 0
        m = pd.concat(a)
    else:
        m = read1(os.path.join(SA, "cache", "k1lu", f"{c}.csv"))
        if m is None: return c, 0
    m = m[~m.index.duplicated(keep="last")].sort_index()
    D = dl().get(c)
    if D is None: return c, 0
    mm = (m.index.hour * 60 + m.index.minute - 540).values
    mm = np.where(mm >= 269, 269, mm)
    m["mm"] = mm; m["d"] = m.index.strftime("%Y-%m-%d")
    dates, arrs, meta = [], [], []
    for ds, b in m.groupby("d"):
        if ds not in D.index: continue
        r = D.loc[ds]
        if r.pc != r.pc or len(b) < 150 or not (r.open > 0): continue
        b = b[(b.mm >= 0)]
        b = b.groupby("mm").agg(open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last"), volume=("volume", "sum"))
        g = np.full((5, NB), np.nan, np.float32)
        idx = b.index.values
        g[0, idx] = b.open; g[1, idx] = b.high; g[2, idx] = b.low; g[3, idx] = b.close; g[4, idx] = b.volume
        # 開盤 / 收盤用日K校正
        if np.isnan(g[3, 0]): g[0, 0] = g[1, 0] = g[2, 0] = g[3, 0] = r.open; g[4, 0] = 0
        g[0, 0] = r.open; g[1, 0] = max(g[1, 0], r.open); g[2, 0] = min(g[2, 0], r.open)
        # 前向填補
        C = pd.Series(g[3]).ffill().values
        miss = np.isnan(g[0])
        g[0, miss] = C[miss]; g[1, miss] = C[miss]; g[2, miss] = C[miss]; g[3] = C; g[4, miss] = 0
        g[3, 269] = r.close; g[1, 269] = max(g[1, 269], r.close); g[2, 269] = min(g[2, 269], r.close)
        # 盤中高低不可超出日K高低太多（資料錯）
        if np.nanmax(g[1]) > r.high * 1.002 or np.nanmin(g[2]) < r.low * 0.998: continue
        dates.append(ds); arrs.append(g)
        meta.append([r.pc, r.lim, r.open, r.high, r.low, r.close, r.vol, r.val_p if r.val_p == r.val_p else 0,
                     r.ret_p if r.ret_p == r.ret_p else 0, r.nlu_p if r.nlu_p == r.nlu_p else 0, r.ret5p if r.ret5p == r.ret5p else 0,
                     r.ph if r.ph == r.ph else np.nan, r.pl if r.pl == r.pl else np.nan, r.po if r.po == r.po else np.nan,
                     r.v20 if r.v20 == r.v20 else np.nan, r.hh20p if r.hh20p == r.hh20p else np.nan, r.gap])
    if not dates: return c, 0
    np.savez_compressed(os.path.join(OUT, f"{pool}_{c}.npz"), dates=np.array(dates), g=np.stack(arrs), meta=np.array(meta, np.float64))
    return c, len(dates)
META = ["pc", "lim", "open", "high", "low", "close", "vol", "val_p", "ret_p", "nlu_p", "ret5p", "ph", "pl", "po", "v20", "hh20p", "gap"]

if __name__ == "__main__":
    hot = sorted(os.path.basename(f)[:-4] for f in glob.glob(os.path.join(SA, "cache", "k1lu", "*.csv")) if os.path.getsize(f) > 100)
    ai = sorted({os.path.basename(f)[:-4] for f in glob.glob(os.path.join(SA, "cache", "k1old", "*.csv"))})
    jobs = [("HOT", c) for c in hot] + [("AI", c) for c in ai]
    tot = 0
    with Pool(4) as p:
        for i, (c, n) in enumerate(p.imap_unordered(run, jobs, chunksize=4)):
            tot += n
            if i % 50 == 0: print(i, c, n, tot, flush=True)
    print("done", tot)
