"""新放空點子：1 分K 逐日模擬（AI 池 2026/2/2~12/11 用 k1old+k1；熱門池用 k1lu）"""
import os, sys, numpy as np, pandas as pd
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__)); SA = os.path.dirname(HERE)
sys.path.insert(0, SA); sys.path.insert(0, HERE)
from engine import sim, tick
from feat import pools
D0, D1 = "2026-02-02", "2026-12-11"
_DL = None
def dl():
    global _DL
    if _DL is None:
        d = pd.read_pickle(os.path.join(SA, "cache", "new_daily.pkl")); _DL = {k: g.set_index("date") for k, g in d.groupby("code")}
    return _DL

def read1(path):
    if not os.path.exists(path) or os.path.getsize(path) < 100: return None
    df = pd.read_csv(path, header=None, names=["dt", "open", "high", "low", "close", "volume"], skipinitialspace=True)
    df.index = pd.to_datetime(df.dt, format="%Y/%m/%d %H:%M") - pd.Timedelta(minutes=1)
    return df.drop(columns="dt").astype(float)
def load(pool, c):
    if pool == "AI":
        a = [read1(os.path.join(SA, "cache", f, f"{c}.csv")) for f in ("k1old", "k1")]
        a = [x for x in a if x is not None]
        if not a: return None
        m = pd.concat(a)
    else:
        m = read1(os.path.join(SA, "cache", "k1lu", f"{c}.csv"))
        if m is None: return None
    return m[~m.index.duplicated(keep="last")].sort_index()

def brk(level, j, O):
    lv = level - tick(level); return min(lv, O[j])

def run_code(args):
    pool, c = args
    m = load(pool, c); D = dl().get(c)
    if m is None or D is None: return [], []
    T, F = [], []; prev_tail = np.nan; prev_vw = np.nan
    for day, b in m.groupby(m.index.normalize()):
        ds = day.strftime("%Y-%m-%d")
        if ds not in D.index: prev_tail = np.nan; prev_vw = np.nan; continue
        r = D.loc[ds]
        if len(b) < 200 or r.pc != r.pc:
            prev_tail = np.nan; prev_vw = np.nan; continue
        b = b.copy()
        b.iloc[0, 0] = r.open; b.iloc[0, 1] = max(min(b.high.iloc[0], r.high), r.open, b.close.iloc[0]); b.iloc[0, 2] = min(max(b.low.iloc[0], r.low), r.open, b.close.iloc[0])
        O, H, L, C, V = (b[k].values for k in ("open", "high", "low", "close", "volume"))
        tp = (H + L + C) / 3; cv = np.cumsum(np.clip(V, 0, None)); VW = np.where(cv > 0, np.cumsum(tp * np.clip(V, 0, None)) / np.where(cv > 0, cv, 1), tp)
        b["vwap"] = VW
        mm = b.index.hour.values * 60 + b.index.minute.values - 540
        x = dict(bars=b, close=r.close)
        pc, lim = r.pc, r.lim; HODc = np.maximum.accumulate(H)
        def idx(minute):
            w = np.where(mm >= minute)[0]; return w[0] if len(w) else None
        i10, i13, i1130 = idx(60), idx(240), idx(150)
        tail = (r.close / C[i13 - 1] - 1) * 100 if i13 else np.nan
        r10 = (C[i10 - 1] / pc - 1) * 100 if i10 else np.nan
        ok = D0 <= ds <= D1
        if ok:
            F.append(dict(pool=pool, code=c, date=ds, r10=r10, abv10=bool(i10 and C[i10 - 1] > VW[i10 - 1]), tail=tail, oc=(r.open / r.close - 1) * 100))
        def add(rule, ent, **kw):
            tex = kw.pop("tex", None); tp_ = kw.pop("tp", None)
            o = sim(x, ent, tex=tex, tp=tp_)
            if o is None: return
            T.append(dict(pool=pool, code=c, date=ds, rule=rule, r=o[0], why=o[1], et=b.index[o[3]].strftime("%H:%M"), epx=o[4], stop=o[5], xpx=o[6],
                          xt=b.index[min(o[2], len(b) - 1)].strftime("%H:%M"), gap=r.gap, ret5p=r.ret5p, nlu_p=r.nlu_p, pc=pc, val_p=r.val_p, **kw))
        if ok:
            # N1 前日高假突破
            if r.ph == r.ph and r.open <= r.ph * 1.01:
                w = np.where((H >= r.ph * 1.005) & (mm <= 90))[0]
                if len(w):
                    j = w[0]; w2 = np.where((C < r.ph) & (np.arange(len(C)) > j) & (mm <= 150))[0]
                    if len(w2) and w2[0] + 1 < len(C):
                        k = w2[0]; hod = H[:k + 1].max()
                        add("N1", (k + 1, O[k + 1], hod + tick(hod)), mag=(hod / r.ph - 1) * 100, dayret=(C[k] / pc - 1) * 100)
            # N2 午後破早盤低
            if i1130 and i1130 < len(C) - 5:
                ML, MH = L[:i1130].min(), H[:i1130].max()
                w = np.where((L < ML - 1e-9) & (np.arange(len(C)) >= i1130) & (mm <= 255))[0]
                if len(w):
                    k = w[0]; px = brk(ML, k, O); hi = H[max(0, k - 30):k + 1].max()
                    add("N2", (k, px, hi + tick(hi)), rng=(MH / ML - 1) * 100, r1130=(C[i1130 - 1] / pc - 1) * 100, abv=bool(C[i1130 - 1] > VW[i1130 - 1]))
            # N3 漲停打開
            if r.high >= lim - 1e-9:
                j = np.where(H >= lim - 1e-9)[0][0]
                lock = 0
                for lvl, nm in ((0.98, "N3a"), (0.97, "N3b")):
                    w = np.where((L <= lim * lvl) & (np.arange(len(C)) > j) & (mm <= 260))[0]
                    if len(w):
                        k = w[0]; t_ = tick(lim * lvl); px = min(np.floor(lim * lvl / t_) * t_, O[k])
                        add(nm, (k, px, lim - tick(lim)), touch_m=int(mm[j]), locked=int(((C[j:k] >= lim - 1e-9)).sum()))
            # N4 VWAP 乖離回歸
            for k in range(30, min(len(C) - 1, 181)):
                if C[k - 1] >= VW[k - 1] * 1.04 and C[k - 1] >= pc * 1.05 and C[k - 1] < lim * 0.99 and H[k] < H[k - 1] and C[k] < L[k - 1]:
                    px = O[k + 1]; hod = H[:k + 1].max(); tgt = (px / VW[k] - 1) * 100
                    add("N4", (k + 1, px, hod + tick(hod)), stretch=(C[k - 1] / VW[k - 1] - 1) * 100)
                    add("N4t", (k + 1, px, hod + tick(hod)), tp=max(tgt, 0.3), stretch=(C[k - 1] / VW[k - 1] - 1) * 100)
                    break
            # N5 13:00 尾盤調節
            if i13 and i13 < len(C) - 3:
                k = i13
                if C[k - 1] >= pc * 1.05 and C[k - 1] <= lim * 0.985 and C[k - 1] <= HODc[k - 1] * 0.985:
                    hod = HODc[k - 1]; add("N5", (k, O[k], hod + tick(hod)), r13=(C[k - 1] / pc - 1) * 100, abv=bool(C[k - 1] > VW[k - 1]))
            # N6 早盤爆量開高走低
            if r.v20 == r.v20 and r.v20 > 0:
                v15 = V[:15].sum() / r.v20
                if v15 >= 0.3 and r.gap >= 1 and C[14] < r.open:
                    hi = H[:15].max(); add("N6", (15, O[15], hi + tick(hi)), v15=v15)
            # N7 強勢股首破昨低
            if r.ret5p >= 10 and r.open > r.pl:
                w = np.where((L < r.pl) & (mm <= 200))[0]
                if len(w):
                    k = w[0]; px = brk(r.pl, k, O); hod = H[:k + 1].max()
                    add("N7", (k, px, hod + tick(hod)), dist=(hod / px - 1) * 100)
                    add("N7b", (k, px, px * 1.025))
            # N8 弱勢日的強勢股跌破 VWAP（之後用族群/全池中位數篩）
            if i10 and C[i10 - 1] >= pc and C[i10 - 1] > VW[i10 - 1]:
                w = np.where((C < VW) & (np.arange(len(C)) >= i10) & (mm <= 210))[0]
                if len(w) and w[0] + 1 < len(C):
                    k = w[0]; hod = H[:k + 1].max(); add("N8", (k + 1, O[k + 1], hod + tick(hod)), r10=r10)
            # N10 跌破昨日均價
            if prev_vw == prev_vw and r.open > prev_vw * 1.01:
                w = np.where((C < prev_vw) & (mm <= 180))[0]
                if len(w) and w[0] + 1 < len(C):
                    k = w[0]; hod = H[:k + 1].max(); add("N10", (k + 1, O[k + 1], hod + tick(hod)), above=(r.open / prev_vw - 1) * 100)
            # N11 開高後到 10:30 都沒再創高、在均價下
            i1030 = idx(90)
            if r.gap >= 2 and r.open < lim * 0.99 and i1030 and i1030 + 1 < len(C):
                h5 = H[:5].max()
                if H[5:i1030].max() <= h5 and C[i1030 - 1] < VW[i1030 - 1]:
                    add("N11", (i1030, O[i1030], h5 + tick(h5)), drop=(C[i1030 - 1] / h5 - 1) * 100)
            # N9~N14：前一天就知道的條件 → 開盤空(停損5%) / 破開盤5分低
            flags = dict(f_sox=bool(r.sox <= -1.5 and r.gap >= 0), f_marg=bool(r.mchg_p >= 5 and r.mbal_p >= 500 and r.ret_p > 0),
                         f_sbl=bool(r.sblr_p >= 3), f_att=bool(r.att_p == 1), f_tail=bool(prev_tail >= 1.5 and r.ret_p > 0),
                         f_divg=bool(r.inst3neg_p and r.pc >= r.chh20p), f_txn=bool(r.txn <= -1 and r.gap >= 0),
                         f_doji=bool(r.doji_p), f_pvdiv=bool(r.pvdiv_p and r.gap > 0))
            raw = dict(sox=r.sox, mchg=r.mchg_p, mbal=r.mbal_p, ret_p=r.ret_p, sblr=r.sblr_p, attn=r.att_cnt10, tail_p=prev_tail, inst3=r.inst3_p, txn=r.txn)
            if any(flags.values()):
                add("E_open", (0, r.open, r.open * 1.05), **flags, **raw)
                lv = L[:5].min(); w = np.where((L < lv) & (np.arange(len(C)) >= 5) & (mm <= 120))[0]
                if len(w):
                    k = w[0]; hi = H[:k + 1].max(); add("E_brk5", (k, brk(lv, k, O), hi + tick(hi)), **flags, **raw)
        prev_tail = tail; prev_vw = VW[-1]
    return T, F

if __name__ == "__main__":
    ai, hot = pools()
    jobs = [("AI", c) for c in ai] + [("HOT", c) for c in hot]
    if len(sys.argv) > 1: jobs = jobs[:int(sys.argv[1])]
    T, F = [], []
    with Pool(4) as p:
        for n, (t, f) in enumerate(p.imap_unordered(run_code, jobs, chunksize=4)):
            T += t; F += f
            if n % 100 == 0: print(n, len(T), flush=True)
    T = pd.DataFrame(T); F = pd.DataFrame(F)
    T.to_pickle(os.path.join(SA, "cache", "new_trades.pkl")); F.to_pickle(os.path.join(SA, "cache", "new_dayfeat.pkl"))
    print(T.groupby(["pool", "rule"]).size())
