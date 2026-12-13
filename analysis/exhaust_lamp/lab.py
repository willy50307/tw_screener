"""評分工具：把事件接上轉折標籤，給規則算 精準度／抓到率"""
import os, pickle
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
WIN_S = 180      # 燈號跟轉折點差 ±3 分鐘內
PX_TOL = 0.5     # 燈號價格離轉折價 0.5% 內
MAJ_IN, MAJ_OUT = 2.0, 1.5   # 大轉折：之前推 ≥2%、之後回 ≥1.5%
TRAIN_END = "20261113"


def tick(p):
    return 0.01 if p < 10 else 0.05 if p < 50 else 0.1 if p < 100 else 0.5 if p < 500 else 1 if p < 1000 else 5


def load(suf=""):
    E, T, I = pickle.load(open(os.path.join(HERE, "cache", f"events{suf}.pkl"), "rb"))
    T = T.reset_index(drop=True); T["tid"] = T.index
    T["major"] = (T.amp_in >= MAJ_IN) & (T.amp_out >= MAJ_OUT)
    T["mid"] = (T.amp_in >= 1.0) & (T.amp_out >= 1.0)
    E["hit"] = -1; E["hit_major"] = 0; E["lag"] = np.nan
    E["key"] = E.day + E.code
    T["key"] = T.day + T.code
    tg = {k: g for k, g in T.groupby("key")}
    hit = np.full(len(E), -1); hm = np.zeros(len(E), int); lag = np.full(len(E), np.nan)
    for k, idx in E.groupby("key").indices.items():
        g = tg.get(k)
        if g is None: continue
        e = E.iloc[idx]
        for side, kind in (("o", "H"), ("i", "L")):
            gg = g[(g.kind == kind) & g.mid]
            if not len(gg): continue
            m = (e.side.values == side)
            et = e.t.values[m][:, None]; ep = e.p.values[m][:, None]
            dt = et - gg.t.values[None, :]
            tol = np.maximum(gg.p.values * PX_TOL / 100, 2 * np.array([tick(q) for q in gg.p.values]) + 1e-9)[None, :]
            if kind == "H":
                ok = (np.abs(dt) <= WIN_S) & (ep >= gg.p.values[None, :] - tol)
            else:
                ok = (np.abs(dt) <= WIN_S) & (ep <= gg.p.values[None, :] + tol)
            any_ = ok.any(1)
            first = np.where(any_, np.argmax(ok, 1), -1)
            ii = idx[m]
            hit[ii] = np.where(any_, gg.tid.values[first], -1)
            hm[ii] = np.where(any_, gg.major.values[first], 0)
            lag[ii] = np.where(any_, dt[np.arange(len(first)), np.maximum(first, 0)], np.nan)
    E["hit"] = hit; E["hit_major"] = hm; E["lag"] = lag
    E["run"] = E.key + E.side + E.rstart.astype(str)
    E["train"] = E.day <= TRAIN_END
    T["train"] = T.day <= TRAIN_END
    I["key"] = I.day + I.code
    E = E.merge(I[["key", "vol", "act"]].rename(columns={"vol": "dayvol"}), on="key", how="left")
    return E, T, I


def score(E, T, mask, side="o", part=None):
    """mask：事件布林；每一段只取第一個符合的事件當燈號"""
    m = mask & (E.side == side)
    if part is not None:
        m &= (E.train == part)
    A = E[m].drop_duplicates("run")
    kind = "H" if side == "o" else "L"
    TT = T[(T.kind == kind)]
    if part is not None:
        TT = TT[TT.train == part]
    sd = E[E.train == part].key.nunique() if part is not None else E.key.nunique()
    hits = A[A.hit >= 0]
    maj = TT[TT.major]; mid = TT[TT.mid]
    return dict(alerts=len(A), per_day=len(A) / sd,
                prec=len(hits) / len(A) if len(A) else np.nan,
                rec_major=maj.tid.isin(hits.hit).mean() if len(maj) else np.nan,
                rec_mid=mid.tid.isin(hits.hit).mean() if len(mid) else np.nan,
                win=(A.win == 1).mean() if len(A) else np.nan, lose=(A.win == -1).mean() if len(A) else np.nan,
                r5=A.r5.mean() if len(A) else np.nan, lag=hits.lag.median() if len(hits) else np.nan,
                nmaj=len(maj), nmid=len(mid))


def add_feats(E, I):
    if "ref" not in E:
        E = E.merge(I[["key", "ref"]], on="key", how="left")
    sg = np.where(E.side == "o", 1, -1)
    E["ext"] = E.p + sg * E.from_ext * E.ref / 100
    E["vpct_ex"] = E.vol / E.cum_ex.clip(lower=1) * 100
    sl = np.clip(E.el * 12, 1, None)
    E["u10"] = (E.vol / (E.v10m / np.minimum(sl, 120))).fillna(0)
    E["r10"] = E.vol / E.v10m * 100
    E["vmaxs"] = (E.vol / E.v_max_same).fillna(9)
    E["units"] = E.units.fillna(0)
    return E


def pick(E, mask, rearm=False):
    """燈號：每一段第一個符合的事件；rearm=True 時，同一段再創新高（新極值）之後再符合可以再亮"""
    A = E[mask]
    if not rearm:
        return A.drop_duplicates("run")
    keep = []
    last_run, last_ext = None, None
    for idx, run, side, ext in zip(A.index.values, A.run.values, A.side.values, A.ext.values):
        if run != last_run:
            keep.append(idx); last_run, last_ext = run, ext; continue
        if (side == "o" and ext > last_ext + 1e-9) or (side == "i" and ext < last_ext - 1e-9):
            keep.append(idx); last_ext = ext
    return A.loc[keep]


def score2(E, T, mask, side="o", part=None, rearm=False):
    m = mask & (E.side == side)
    if part is not None:
        m &= (E.train == part)
    A = pick(E, m, rearm)
    kind = "H" if side == "o" else "L"
    TT = T[(T.kind == kind)]
    if part is not None:
        TT = TT[TT.train == part]
    sd = E[E.train == part].key.nunique() if part is not None else E.key.nunique()
    hits = A[A.hit >= 0]
    maj = TT[TT.major]; mid = TT[TT.mid]
    n = len(A)
    return dict(alerts=n, per_day=n / sd, prec=len(hits) / n if n else np.nan,
                rec_major=maj.tid.isin(hits.hit).mean() if len(maj) else np.nan,
                rec_mid=mid.tid.isin(hits.hit).mean() if len(mid) else np.nan,
                win=(A.win == 1).mean() if n else np.nan, lose=(A.win == -1).mean() if n else np.nan,
                r5=A.r5.mean() if n else np.nan, r10=A.r10.mean() if n else np.nan,
                lag=hits.lag.median() if len(hits) else np.nan)
