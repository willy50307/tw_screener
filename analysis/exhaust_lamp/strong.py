"""強訊號：大波段背景（willy 12/14：連拉好幾段、最後拉不動才亮；富喬 1815 11/12 09:40~09:50）。
每個事件（反方向格）多算，只用那一刻以前的價格：
  leg   = 這段的極值 跟 過去 W 分鐘最低（連內：最高）的距離 %（以昨收算）＝ 整個波段推了多少
  top   = 這段的極值就是過去 W 分鐘的最高（連內：最低）＝ 這次推上去有創波段新高
  push  = 從那個波段低點到現在，用 0.5% 來回算，往上推了幾段（連內：往下殺幾段）
真正轉折改用 2% 的 zigzag（前後各 ≥2%）。"""
import os, sys, pickle
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "daytrade_exhaust"))
from dt_engine import slots5
from prep import zigzag
from lab import tick, add_feats, TRAIN_END
data = pickle.load(open(os.path.join(HERE, "..", "daytrade_exhaust", "cache", "ticks.pkl"), "rb"))
WS = (20, 30, 45)
ZZ2 = float(os.environ.get("ZZ2", 2.0))


def legs_count(px, sign, step=0.5):
    """px 從波段起點到現在；sign=1 算往上推幾段（每段之間回檔 ≥ step%）"""
    if len(px) < 2: return 1
    q = px * sign
    n = 1; ext = q[0]; low_after = None
    for v in q[1:]:
        if v > ext:
            if low_after is not None and ext - low_after >= abs(ext) * step / 100:
                n += 1
            ext = v; low_after = None
        else:
            low_after = v if low_after is None else min(low_after, v)
    return n


out_ev, out_turn = [], []
for suf in ("", "_b0"):
    E, T, I = pickle.load(open(os.path.join(HERE, "cache", f"lab{suf}.pkl"), "rb"))
    E = add_feats(E, I)
    feats = {f"leg{w}": np.full(len(E), np.nan) for w in WS}
    feats.update({f"top{w}": np.zeros(len(E)) for w in WS}); feats.update({f"push{w}": np.zeros(len(E)) for w in WS})
    big = np.full(len(E), -1); bmaj = np.zeros(len(E))
    for key, idx in E.groupby("key").indices.items():
        r = I[I.key == key].iloc[0]
        tk = [t for t in data[(r.day, r.code)]["ticks"] if t[0] % 86400 <= 13 * 3600 + 30 * 60 + 5]
        sl = slots5(tk)
        ts = np.array([s[0] for s in sl]); px = np.array([s[4] for s in sl], float)
        hi = np.array([s[7] for s in sl], float); lo = np.array([s[8] for s in sl], float)
        ref = r.ref
        # 2% 轉折
        if suf == "":
            piv = zigzag(px, ZZ2)
            for k, (ix, kind) in enumerate(piv):
                prv = piv[k - 1][0] if k else 0
                nxt = piv[k + 1][0] if k + 1 < len(piv) else None
                amp_out = abs(px[nxt] - px[ix]) / px[ix] * 100 if nxt is not None else ((px[ix] - px[ix:].min()) if kind == "H" else (px[ix:].max() - px[ix])) / px[ix] * 100
                out_turn.append(dict(key=key, day=r.day, code=r.code, name=r["name"], kind=kind, t=int(ts[ix]), p=px[ix], amp_in=abs(px[ix] - px[prv]) / px[prv] * 100, amp_out=amp_out))
        e = E.iloc[idx]
        for a, (t, side, ext) in enumerate(zip(e.t.values, e.side.values, e.ext.values)):
            j = np.searchsorted(ts, t - 5, side="right")   # 到這一格（含）
            for w in WS:
                j0 = np.searchsorted(ts, t - 5 - w * 60, side="left")
                if side == "o":
                    m = lo[j0:j].min(); k0 = j0 + int(np.argmin(lo[j0:j]))
                    feats[f"leg{w}"][idx[a]] = (ext - m) / ref * 100
                    feats[f"top{w}"][idx[a]] = ext >= hi[j0:j].max() - 1e-9
                    feats[f"push{w}"][idx[a]] = legs_count(np.concatenate([[m], hi[k0:j]]), 1)
                else:
                    m = hi[j0:j].max(); k0 = j0 + int(np.argmax(hi[j0:j]))
                    feats[f"leg{w}"][idx[a]] = (m - ext) / ref * 100
                    feats[f"top{w}"][idx[a]] = ext <= lo[j0:j].min() + 1e-9
                    feats[f"push{w}"][idx[a]] = legs_count(np.concatenate([[m], lo[k0:j]]), -1)
    for k, v in feats.items(): E[k] = v
    out_ev.append((suf, E))
    print(suf, "done", flush=True)
T2 = pd.DataFrame(out_turn); T2["tid"] = T2.index; T2["train"] = T2.day <= TRAIN_END
# 事件對到 2% 轉折
res = {}
for suf, E in out_ev:
    hit = np.full(len(E), -1)
    for key, idx in E.groupby("key").indices.items():
        g = T2[T2.key == key]
        e = E.iloc[idx]
        for side, kind in (("o", "H"), ("i", "L")):
            gg = g[g.kind == kind]
            if not len(gg): continue
            m = e.side.values == side
            dt = e.t.values[m][:, None] - gg.t.values[None, :]
            tol = np.maximum(gg.p.values * 0.006, 2 * np.array([tick(q) for q in gg.p.values]))[None, :]
            ep = e.p.values[m][:, None]
            ok = (np.abs(dt) <= 180) & ((ep >= gg.p.values[None, :] - tol) if kind == "H" else (ep <= gg.p.values[None, :] + tol))
            hit[idx[m]] = np.where(ok.any(1), gg.tid.values[np.argmax(ok, 1)], -1)
    E["hit2"] = hit
    res[suf] = E
pickle.dump((res, T2), open(os.path.join(HERE, "cache", "strong.pkl"), "wb"))
print(len(T2), "2% 轉折", T2.groupby("kind").size().to_dict())
