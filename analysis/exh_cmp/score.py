"""全部竭盡模式統一評分 → out/score.csv、cache/lamp_out.pkl
買盤燈（side o）看是不是拉升的頂；賣盤燈（side i）把價格上下翻過來，用同一套看是不是下殺的底。
價差、報酬一律用「昨收的 %」。
  真拉升     = 5 秒價 zigzag 1.5%：低點→高點漲 ≥2%、之後跌 ≥1.5%
  在頂       = 燈在某個真拉升的頂 ±5 分內、價差 ≤0.6%
  抓頂率     = 真拉升的頂，有幾成被這個模式至少一顆燈「在頂」抓到
  在日頂     = 燈在當天最高點 ±5 分、0.6% 內
  離頂       = 燈的價格比「前後 30 分內最高價」低幾 %（中位數；0 = 剛好在最高）
  r5/r15/r30 = 亮燈後 5/15/30 分，價格往反轉方向走了幾 %（買盤燈 = 跌幾 %）
  勝率       = 30 分內先往反轉方向走 1%，才往原方向走 0.5%
  被洗       = 30 分內又往原方向走到亮燈價 +1%（停損 1% 會被打到）
  再創高     = 15 分內比亮燈前 45 分的波段最高再高 0.5%
  基準       = 每分鐘亂亮一顆（同一段、同一邊）"""
import json, os, sys, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.stdout.reconfigure(encoding="utf-8")
LM = json.load(open(os.path.join(HERE, "cache", "lamps.json"), encoding="utf-8"))
SL = json.load(open(os.path.join(HERE, "cache", "slots.json"), encoding="utf-8"))
META = json.load(open(os.path.join(HERE, "cache", "meta.json"), encoding="utf-8"))
NAMES = LM["names"]; EV = LM["ev"]
KN = {"exh": "竭盡", "weak": "轉弱", "lit": "點燈", "stall": "漲不動", "big": "大單", "warn5": "警告"}


def zigzag(px, th):
    piv = []; tr = 0; hi = lo = 0
    for i in range(1, len(px)):
        p = px[i]
        if tr == 0:
            if p > px[hi]: hi = i
            if p < px[lo]: lo = i
            if p - px[lo] >= th and lo < i: piv.append((lo, "L")); tr = 1; hi = i
            elif px[hi] - p >= th and hi < i: piv.append((hi, "H")); tr = -1; lo = i
        elif tr == 1:
            if p > px[hi]: hi = i
            elif px[hi] - p >= th: piv.append((hi, "H")); tr = -1; lo = i
        else:
            if p < px[lo]: lo = i
            elif p - px[lo] >= th: piv.append((lo, "L")); tr = 1; hi = i
    if tr == 1: piv.append((hi, "H*"))
    elif tr == -1: piv.append((lo, "L*"))
    return piv


class Day:
    def __init__(s, key, side):
        o = SL[key]; S = np.array(o["slots"], float); s.ref = o["ref"]; r = s.ref / 100
        s.ts = S[:, 0] + 5
        if side == "o": s.px, s.hw, s.lw = S[:, 1], S[:, 2], S[:, 3]
        else: s.px, s.hw, s.lw = 2 * s.ref - S[:, 1], 2 * s.ref - S[:, 3], 2 * s.ref - S[:, 2]
        piv = zigzag(s.px, 1.5 * r); s.tops = []
        for j, (i, k) in enumerate(piv):
            if k[0] != "H" or j == 0: continue
            lo = piv[j - 1][0]; up = (s.px[i] - s.px[lo]) / r
            nx = piv[j + 1][0] if j + 1 < len(piv) else len(s.px) - 1
            dn = (s.px[i] - s.px[i:nx + 1].min()) / r
            if up >= 2 and dn >= 1.5: s.tops.append((s.ts[i], s.px[i]))
        s.H = s.hw.max(); s.tH = s.ts[int(np.argmax(s.hw))]
        s.up_day = (s.px[-1] - s.ref) / r

    def out(s, t):
        r = s.ref / 100; ts = s.ts
        j = max(np.searchsorted(ts, t, side="right") - 1, 0); p = s.px[j]
        jj = lambda dt: min(np.searchsorted(ts, t + dt, side="right"), len(ts))
        j5, j15, j30 = jj(300), jj(900), jj(1800)
        seg_h = s.hw[j + 1:j30]; seg_l = s.lw[j + 1:j30]
        iu = np.argmax(seg_h >= p + 0.5 * r) if (seg_h >= p + 0.5 * r).any() else 10**9
        idn = np.argmax(seg_l <= p - 1 * r) if (seg_l <= p - r).any() else 10**9
        hb = s.hw[max(0, np.searchsorted(ts, t - 2700)):j + 1].max()
        a, b = np.searchsorted(ts, t - 1800), jj(1800)
        near = [x for x in s.tops if abs(x[0] - t) <= 300 and abs(x[1] - p) <= 0.6 * r]
        return dict(p=p, top=len(near) > 0, top_id=(near[0][0] if near else None),
                    dtop=bool(abs(s.tH - t) <= 300 and s.H - p <= 0.6 * r),
                    gap=(s.hw[a:b].max() - p) / r,
                    r5=(p - s.px[j5 - 1]) / r, r15=(p - s.px[j15 - 1]) / r, r30=(p - s.px[j30 - 1]) / r,
                    win=idn < iu, wash=bool(len(seg_h) and seg_h.max() >= p + 1 * r),
                    cont=bool(j + 1 < j15 and s.hw[j + 1:j15].max() >= hb + 0.5 * r),
                    tmin=(int(t) % 86400 - 9 * 3600) / 60)


def sub(k):
    m = META[k]
    if m["seg"] == "調參": return "調參"
    return "驗證1209-11" if k[:8] < "20261215" else "驗證1215"


if __name__ == "__main__":
    KEYS = list(SL)
    D = {(k, s): Day(k, s) for k in KEYS for s in ("o", "i")}
    TOPS = pd.DataFrame([dict(key=k, side=s, t=t, seg=META[k]["seg"], sub=sub(k)) for (k, s), d in D.items() for t, _ in d.tops])
    rows = []
    for (k, s), d in D.items():          # 亂猜基準：每分鐘一顆
        for t in d.ts[60:-60:12]:
            rows.append(dict(mode="base", kind="base", side=s, key=k, t=t, **d.out(t)))
    for k in KEYS:
        for m, evs in EV[k].items():
            for kind, s, t, p, muted in evs:
                if kind in ("exh", "weak", "lit"):
                    rows.append(dict(mode=m, kind=kind, side=s, key=k, t=t, **D[(k, s)].out(t)))
    O = pd.DataFrame(rows); O["seg"] = O.key.map(lambda k: META[k]["seg"]); O["sub"] = O.key.map(sub)
    O.to_pickle(os.path.join(HERE, "cache", "lamp_out.pkl")); TOPS.to_pickle(os.path.join(HERE, "cache", "tops.pkl"))
    ND = pd.Series({k: sub(k) for k in KEYS}).value_counts().to_dict()
    ND["調參"] = sum(1 for k in KEYS if META[k]["seg"] == "調參"); ND["驗證"] = len(KEYS) - ND["調參"]
    print("檔日", ND, "真拉升頂", TOPS.groupby(["side", "seg"]).size().to_dict())
    res = []
    for (m, kind, s), g in O.groupby(["mode", "kind", "side"]):
        for segcol, seg in (("seg", "調參"), ("seg", "驗證"), ("sub", "驗證1209-11"), ("sub", "驗證1215")):
            x = g[g[segcol] == seg]; nt = ((TOPS.side == s) & (TOPS[segcol] == seg)).sum()
            if not len(x):
                res.append(dict(mode=m, name=NAMES.get(m, "亂猜基準"), kind=kind, side=s, seg=seg, n=0, perday=0)); continue
            res.append(dict(mode=m, name=NAMES.get(m, "亂猜基準"), kind=kind, side=s, seg=seg, n=len(x), perday=len(x) / ND[seg],
                            top=x.top.mean() * 100, catch=x[x.top].drop_duplicates(["key", "top_id"]).shape[0] / nt * 100,
                            dtop=x.dtop.mean() * 100, gap=x.gap.median(), r5=x.r5.mean(), r15=x.r15.mean(), r30=x.r30.mean(),
                            win=x.win.mean() * 100, wash=x.wash.mean() * 100, cont=x.cont.mean() * 100, early=(x.tmin < 60).mean() * 100))
    R = pd.DataFrame(res)
    R.to_csv(os.path.join(HERE, "out", "score.csv"), index=False, encoding="utf-8-sig")
    pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500)
    v = R[(R.seg == "驗證") & (R.kind.isin(["exh", "base"]))].sort_values(["side", "top"], ascending=[True, False])
    print(v.round(2).to_string())
