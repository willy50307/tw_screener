import os, sys, pickle, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "exhaust_lamp"))
from lab import tick
G = pickle.load(open(os.path.join(HERE, "cache", "g.pkl"), "rb"))
D = pd.read_pickle(os.path.join(HERE, "cache", "days.pkl")).set_index("key")
vtick = np.vectorize(lambda x: float(tick(x)) if x > 0 else np.nan, otypes=[float])
def feats(df):
    """每秒的五檔特徵（鎖漲停、沒有五檔的秒數為 NaN）"""
    med = df.attrs["med"]
    B = df[[f"b{k}" for k in range(1, 6)]].values; A = df[[f"a{k}" for k in range(1, 6)]].values
    BP = df[[f"bp{k}" for k in range(1, 6)]].values; AP = df[[f"ap{k}" for k in range(1, 6)]].values
    ok = df.okb.values & (BP[:, 0] > 0) & (AP[:, 0] > BP[:, 0])
    sb, sa = np.nansum(B, 1), np.nansum(A, 1)
    tk = vtick(np.where(ok, AP[:, 0], 0))
    f = pd.DataFrame({"t": df.t.values, "ok": ok})
    f["imb"] = np.where(ok, (sb - sa) / np.maximum(sb + sa, 1), np.nan)
    f["sb"] = np.where(ok, sb / med, np.nan); f["sa"] = np.where(ok, sa / med, np.nan)
    f["b1"] = np.where(ok, B[:, 0] / med, np.nan); f["a1"] = np.where(ok, A[:, 0] / med, np.nan)
    f["amax"] = np.where(ok, np.nanmax(A, 1) / med, np.nan); f["bmax"] = np.where(ok, np.nanmax(B, 1) / med, np.nan)
    # 委賣／委買 五檔之間空了幾檔（斷層）
    ag = np.nansum(np.clip(np.round(np.diff(AP, axis=1) / tk[:, None]) - 1, 0, None), 1)
    bg = np.nansum(np.clip(np.round(-np.diff(BP, axis=1) / tk[:, None]) - 1, 0, None), 1)
    f["agap"] = np.where(ok, ag, np.nan); f["bgap"] = np.where(ok, bg, np.nan)
    f["spread"] = np.where(ok, np.round((AP[:, 0] - BP[:, 0]) / tk) , np.nan)
    f["ov"], f["iv"], f["v"], f["nt"] = df.ov.values, df.iv.values, df.v.values, df.nt.values
    f["qmax"] = df.qmax.values / med
    f["px"] = df.px.values; f["locked"] = df.locked.values
    return f
# 鎖漲停：委賣空掉、委買第一檔是漲停價或「市價」（-21474836.47）。qL = 漲停價＋市價的委買張數（排隊買漲停的量）
for _k, _df in G.items():
    _lim = _df.attrs["lim"]
    _BP = _df[[f"bp{k}" for k in range(1, 6)]].values; _B = _df[[f"b{k}" for k in range(1, 6)]].values
    _atl = (_BP < 0) | (np.abs(_BP - _lim) < 1e-6)
    _df["qL"] = np.nansum(np.where(_atl, _B, 0), 1)
    _df["locked"] = _df.okb.values & _atl[:, 0] & (np.nan_to_num(_df.ap1.values) <= 0)
