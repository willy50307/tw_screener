"""共用：讀 lamps.json、找轉折、每顆燈的事後結果。
轉折（以昨收 %）：5 秒價 zigzag 1%；大頂 = 前面從低點漲 ≥2%、之後跌 ≥1.5%（跌到下一個低點或收盤）。
燈的結果：
  頂 = 燈在大頂 ±5 分內、價差 ≤0.6%（算「真正轉折點附近」）
  再創高 = 之後 15 分內比亮燈時的波段最高再高 0.5%
  漲不動 = 之後 10 分最高 ≤ 亮燈價 +0.3%
  勝 = 之後 30 分內先跌 1% 才漲 0.5%（輸 = 反過來）；r15 = 15 分後報酬（往下為正）"""
import json, os, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
L = json.load(open(os.path.join(HERE, "cache", "lamps.json"), encoding="utf-8"))
SPLIT = "20261113"      # ≤ 前段（調參）、11/16~12/11 後段、12/14 另外看
def part(key):
    d = key[:8]
    return "前段" if d <= SPLIT else ("12/14" if d == "20261214" else "後段")
def hm(t):
    s = int(t) % 86400; return "%02d:%02d:%02d" % (s // 3600, s % 3600 // 60, s % 60)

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
    # 最後一段沒確認的端點也放進去（收盤前的頂/底要算得到「之後跌幾%」）
    if tr == 1: piv.append((hi, "H*"))
    elif tr == -1: piv.append((lo, "L*"))
    return piv

class Day:
    def __init__(s, key):
        o = L[key]; s.key = key; s.ref = o["ref"]; s.name = o["name"]; s.ev = o["ev"]
        S = np.array(o["slots"], float); s.ts = S[:, 0] + 5; s.px = S[:, 1]; s.hw = S[:, 2]; s.lw = S[:, 3]   # ts = 這格走完的時間
        s.runs = {m: o.get("runs_" + m) for m in ("bal", "strict")}
        th = s.ref * 0.01
        piv = zigzag(s.px, th); s.piv = piv
        s.tops = []     # (t, p, 前漲%, 後跌%, 起漲 t)
        for j, (i, k) in enumerate(piv):
            if k[0] != "H": continue
            lo = piv[j - 1][0] if j > 0 else 0
            nx = piv[j + 1][0] if j + 1 < len(piv) else len(s.px) - 1
            up = (s.px[i] - s.px[lo:i + 1].min()) / s.ref * 100; dn = (s.px[i] - s.px[i:nx + 1].min()) / s.ref * 100
            s.tops.append(dict(t=s.ts[i], p=s.px[i], up=up, dn=dn, t0=s.ts[lo], big=up >= 2 and dn >= 1.5))
        s.bigtops = [x for x in s.tops if x["big"]]
    def price_at(s, t):
        j = np.searchsorted(s.ts, t, side="right") - 1; return s.px[max(j, 0)], j
    def outcome(s, t, p=None):
        p0, j = s.price_at(t); j = max(j, 0)
        p = p0
        r = s.ref / 100
        j15 = np.searchsorted(s.ts, t + 900, side="right"); j10 = np.searchsorted(s.ts, t + 600, side="right"); j30 = np.searchsorted(s.ts, t + 1800, side="right")
        hi_before = s.hw[max(0, np.searchsorted(s.ts, t - 2700)):j + 1].max()
        seg = s.px[j + 1:j30]
        up = seg - p; iu = np.argmax(up >= 0.5 * r) if (up >= 0.5 * r).any() else 10**9; idn = np.argmax(-up >= 1 * r) if (-up >= r).any() else 10**9
        near = [x for x in s.bigtops if abs(x["t"] - t) <= 300 and abs(x["p"] - p) <= 0.6 * r]
        nxt = [x for x in s.tops if x["t"] >= t - 300]          # 這顆燈之後（含 5 分前）第一個轉折頂
        return dict(p=p, top=len(near) > 0, top_t=near[0]["t"] if near else None,
                    cont=bool(j + 1 < j15 and s.hw[j + 1:j15].max() >= hi_before + 0.5 * r),
                    stall=bool(j + 1 >= j10 or s.hw[j + 1:j10].max() <= p + 0.3 * r),
                    win=1 if idn < iu else (-1 if iu < idn else 0),
                    r15=(p - s.px[min(j15, len(s.px)) - 1]) / s.ref * 100,
                    after_hi=(s.hw[j + 1:j30].max() - p) / s.ref * 100 if j + 1 < j30 else 0)
DAYS = {k: Day(k) for k in L}

def rallies(D, th=1.5):
    """一段拉升 = zigzag th% 的低點→高點（中間回檔 < th% 都算同一段），只留漲 ≥2% 的"""
    piv = zigzag(D.px, D.ref * th / 100); out = []
    for j, (i, k) in enumerate(piv):
        if k[0] != "H" or j == 0: continue
        lo = piv[j - 1][0]; up = (D.px[i] - D.px[lo]) / D.ref * 100
        nx = piv[j + 1][0] if j + 1 < len(piv) else len(D.px) - 1
        dn = (D.px[i] - D.px[i:nx + 1].min()) / D.ref * 100
        if up >= 2: out.append(dict(t0=D.ts[lo], p0=D.px[lo], t1=D.ts[i], p1=D.px[i], up=up, dn=dn, real=dn >= 1.5))
    return out
def baseline(D, step=60):
    """每分鐘亂空一次的基準"""
    return [D.outcome(t) for t in D.ts[60:-60:12]]
