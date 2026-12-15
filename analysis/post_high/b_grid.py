"""B 層：1 分K（intraday_ls 的 grid npz，2026-02~12，熱門池 + AI 池）→ 每檔每天：
- 高點時間、高點後最低、高點→收盤（理想：剛好空在最高）
- 模擬竭盡空 E：拉到 ≥ 昨收+3% 之後，從「到目前為止的最高」回落 1%（收盤價）→ 下一分鐘開盤空；
  停損 = 價格再超過那個高點 0.5%（漲停價封頂）；13:25 前沒停損就抱到收盤。每天只做一次，進場最晚 13:00。
輸出 cache/bday.pkl"""
import os, sys, glob, numpy as np, pandas as pd
from multiprocessing import Pool
sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
GRID = os.path.join(HERE, "..", "intraday_ls", "cache", "grid")
META = ["pc", "lim", "open", "high", "low", "close", "vol", "val_p", "ret_p", "nlu_p", "ret5p", "ph", "pl", "po", "v20", "hh20p", "gap"]
RALLY, PB, STOP = 3.0, 1.0, 0.5


def one(f):
    z = np.load(f, allow_pickle=True)
    pool, code = os.path.basename(f)[:-4].split("_")
    rows = []
    for di, ds in enumerate(z["dates"]):
        g = z["g"][di]; mt = dict(zip(META, z["meta"][di]))
        O, H, L, C, V = g
        pc, lim = mt["pc"], mt["lim"]
        if not (pc > 0): continue
        hmax = np.nanmax(H); ih = int(np.nanargmax(H))
        post_low = np.nanmin(L[ih:]); pre_low = np.nanmin(L[:ih + 1])
        close = C[269]
        cv = np.cumsum(V); vw = np.cumsum(V * (H + L + C) / 3) / np.maximum(cv, 1)
        r = dict(code=code, pool=pool, date=ds, pc=pc, lim=lim, o=O[0], h=hmax, c=close, l=np.nanmin(L),
                 hi=(hmax / pc - 1) * 100, t_hi=ih, dHC=(hmax - close) / hmax * 100, dHL=(hmax - post_low) / hmax * 100,
                 pre=(hmax - pre_low) / pc * 100, touch=hmax >= lim - 1e-6, lock=close >= lim - 1e-6)
        # 模擬竭盡空
        rh = np.maximum.accumulate(H)
        e = None
        for m in range(3, 241):
            if rh[m] >= pc * (1 + RALLY / 100) and C[m] <= rh[m] * (1 - PB / 100):
                e = m; break
        if e is not None:
            ep = O[e + 1]; ref_h = rh[e]
            stop = min(ref_h * (1 + STOP / 100), lim)
            hit = np.where(H[e + 1:] >= stop - 1e-9)[0]
            if len(hit):
                xm = e + 1 + hit[0]
                xp = O[xm] if (O[xm] > stop and xm > e + 1) else (max(ep, stop) if xm == e + 1 else stop)
                kind = "stop"
            else:
                xm, xp, kind = 269, close, "close"
            mlow = np.nanmin(L[e + 1:xm + 1]) if xm > e else ep
            r.update(e_t=e + 1, e_p=ep, e_ref=ref_h, e_rally=(ref_h / pc - 1) * 100, e_ret=(ep - xp) / ep * 100,
                     e_kind=kind, e_xt=xm, e_mfe=(ep - mlow) / ep * 100, e_vwap=(ep / vw[e] - 1) * 100,
                     e_volr=cv[e] / mt["v20"] if mt["v20"] > 0 else np.nan, e_touch=bool(rh[e] >= lim - 1e-6),
                     e_gap=(O[0] / pc - 1) * 100)
        # 參數格：回落 PB% 進場 × 停損 ST%（99 = 不停損抱到收盤）
        for pb in (1, 2):
            e2 = None
            for m in range(3, 241):
                if rh[m] >= pc * (1 + RALLY / 100) and C[m] <= rh[m] * (1 - pb / 100):
                    e2 = m; break
            for stp in (0.5, 1, 2, 3, 99, "lim", "be"):
                k = f"g{pb}_{stp}"
                if e2 is None: r[k] = np.nan; continue
                ep = O[e2 + 1]
                if stp == "be":          # 停損高點+2%；賺到 3% 後停損移到進場價
                    st_arr = np.full(270, min(rh[e2] * 1.02, lim))
                    lowrun = np.minimum.accumulate(L[e2 + 1:])
                    st_arr[e2 + 1:] = np.where(np.concatenate([[False], (ep - lowrun[:-1]) / ep >= 0.03]), ep, st_arr[e2 + 1:])
                    hit = np.where(H[e2 + 1:] >= st_arr[e2 + 1:] - 1e-9)[0]
                    stop = st_arr[e2 + 1 + hit[0]] if len(hit) else 0
                elif stp == "lim":       # 只有碰漲停才停損
                    stop = lim; hit = np.where(H[e2 + 1:] >= lim - 1e-9)[0]
                else:
                    stop = min(rh[e2] * (1 + stp / 100), lim)
                    hit = np.where(H[e2 + 1:] >= stop - 1e-9)[0] if stp < 99 else []
                if len(hit):
                    xm = e2 + 1 + hit[0]
                    xp = O[xm] if (O[xm] > stop and xm > e2 + 1) else (max(ep, stop) if xm == e2 + 1 else stop)
                else:
                    xp = close
                r[k] = (ep - xp) / ep * 100
        rows.append(r)
    return rows


if __name__ == "__main__":
    fs = sorted(glob.glob(os.path.join(GRID, "*.npz")))
    out = []
    with Pool(4) as p:
        for i, rr in enumerate(p.imap_unordered(one, fs, chunksize=8)):
            out += rr
            if i % 100 == 0: print(i, len(out), flush=True)
    b = pd.DataFrame(out)
    # AI 池跟熱門池重疊：留 HOT
    b = b.sort_values("pool", ascending=False).drop_duplicates(["code", "date"], keep="last")
    b.to_pickle(os.path.join(HERE, "cache", "bday.pkl"))
    print(b.shape, b.date.min(), b.date.max(), b.code.nunique())
    print(b[b.hi >= 3][["dHC", "dHL"]].describe())
    e = b[b.e_ret.notna()]
    print("trades", len(e), e.e_ret.mean(), (e.e_ret > 0).mean(), e.e_kind.value_counts(normalize=True).to_dict())
