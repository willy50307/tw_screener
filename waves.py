"""
波浪理論（艾略特）自動數浪：台指期 全盤日K、60 分K
  1. 用 ZigZag 找轉折點（日K 6%、60分K 1.5% / 1%）
  2. 窮舉「起點＋5 個轉折」的組合，套鐵律過濾：
       第 2 浪不跌破第 1 浪起點、第 3 浪不是最短、第 4 浪不跟第 1 浪重疊、每一浪的高低點是該段的極值
  3. 用費波南希比例打分數（第 2 浪回檔 0.382~0.618、第 3 浪 1.618 倍、第 4 浪回檔 0.236~0.5、第 5 浪≈第 1 浪…）
  4. 主要劇本＝分數最高；備選劇本＝結構不同的第二名；另外檢查「擴張平台（A-B-C）」
數浪本來就有主觀成分，這裡是規則化的結果，一定要搭配價位驗證（失效價）
"""
import math
import sqlite3

import numpy as np
import pandas as pd

import engine
from data import connect

FIB_R = [0.236, 0.382, 0.5, 0.618, 0.786]


def zigzag(df, pct):
    """回傳 [(type, index, price)]，type = 'H' / 'L'；最後一段未完成的極值也附上（標 open=True）"""
    piv, trend, hi, lo = [], 0, 0, 0
    H, L = df["high"].values, df["low"].values
    for i in range(len(df)):
        if H[i] >= H[hi]:
            hi = i
        if L[i] <= L[lo]:
            lo = i
        if trend >= 0 and L[i] <= H[hi] * (1 - pct) and hi < i:
            piv.append(["H", hi, float(H[hi])]); trend = -1; lo = i
        elif trend <= 0 and H[i] >= L[lo] * (1 + pct) and lo < i:
            piv.append(["L", lo, float(L[lo])]); trend = 1; hi = i
    # 最後還在走的那一段
    if trend == 1:
        piv.append(["H", hi, float(H[hi]), True])
    elif trend == -1:
        piv.append(["L", lo, float(L[lo]), True])
    return piv


def _near(x, targets, tol):
    return max(0.0, 1 - min(abs(math.log(x / t)) for t in targets) / tol) if x > 0 else 0.0


def score_impulse(p, up=True):
    """p：6 個價位 [起點, 1, 2, 3, 4, 5]；回傳 (分數, 說明) 或 None（違反鐵律）"""
    s = 1 if up else -1
    w1, w2, w3, w4, w5 = (s * (p[i + 1] - p[i]) for i in range(5))
    if min(w1, w3, w5) <= 0 or min(-w2, -w4) <= 0:
        return None
    if s * (p[2] - p[0]) <= 0:                 # 第 2 浪跌破起點
        return None
    if w3 < w1 and w3 < w5:                    # 第 3 浪最短
        return None
    if s * (p[4] - p[1]) <= 0:                 # 第 4 浪與第 1 浪重疊
        return None
    r2, r3, r4, r5 = -w2 / w1, w3 / w1, -w4 / w3, w5 / w1
    sc = (_near(r2, [0.382, 0.5, 0.618], 0.6) + _near(r3, [1.618, 2.0, 2.618], 0.5) * 1.3 + _near(r4, [0.236, 0.382, 0.5], 0.6)
          + _near(r5, [0.618, 1.0, 1.618], 0.5) + (0.4 if abs(r2 - r4) >= 0.12 else 0))       # 交替原則
    return sc, {"r2": r2, "r3": r3, "r4": r4, "r5": r5}


def find_impulses(df, piv, up=True, min_size=0.0, end_must_be_extreme=True):
    """在轉折點裡找 5 浪；每一浪的高低點必須是該段的極值。
    一邊選點一邊檢查（每段極值、鐵律裡只看前幾浪就能判斷的部分），不合的組合提早剪掉；
    結果跟逐一窮舉 6 個點完全一樣，但跌深轉折點變多時不會卡住"""
    H, L = df["high"].values, df["low"].values
    lows = [q for q in piv if q[0] == ("L" if up else "H")]
    highs = [q for q in piv if q[0] == ("H" if up else "L")]
    s = 1 if up else -1
    res = []

    def leg_ok(k, i0, i1, p0, p1):
        if up:
            if k % 2 == 0:
                return H[i0:i1 + 1].max() <= p1 + 1e-6 and L[i0:i1 + 1].min() >= p0 - 1e-6
            return L[i0:i1 + 1].min() >= p1 - 1e-6
        if k % 2 == 0:
            return L[i0:i1 + 1].min() >= p1 - 1e-6 and H[i0:i1 + 1].max() <= p0 + 1e-6
        return H[i0:i1 + 1].max() <= p1 + 1e-6

    def partial_ok(pr):
        """鐵律裡只靠前 n 個點就能判斷的：各浪方向、第 2 浪不破起點、第 4 浪不跟第 1 浪重疊"""
        n = len(pr)
        k = n - 2                                   # 剛加上的這一浪
        w = s * (pr[k + 1] - pr[k])
        if (k % 2 == 0 and w <= 0) or (k % 2 == 1 and w >= 0):
            return False
        if n == 3 and s * (pr[2] - pr[0]) <= 0:
            return False
        if n == 5 and s * (pr[4] - pr[1]) <= 0:
            return False
        return True

    seqs = [lows, highs, lows, highs, lows, highs]
    ix, pr = [], []

    def rec(depth):
        for q in seqs[depth]:
            if depth and q[1] <= ix[-1]:
                continue
            ix.append(q[1]); pr.append(q[2])
            try:
                if depth and not partial_ok(pr):
                    continue
                if depth and not leg_ok(depth - 1, ix[-2], ix[-1], pr[-2], pr[-1]):
                    continue
                if depth < 5:
                    rec(depth + 1)
                    continue
                sc = score_impulse(pr, up)
                if not sc:
                    continue
                size = abs(pr[5] / pr[0] - 1)
                if size < min_size:
                    continue
                # 第 5 浪要是起點之後到現在的最高（最低）點 → 這組 5 浪「已完成、目前在修正」
                if end_must_be_extreme:
                    if up and H[ix[5]:].max() > pr[5] + 1e-6: continue
                    if not up and L[ix[5]:].min() < pr[5] - 1e-6: continue
                total = sc[0] + 1.2 * math.log1p(size * 5)
                res.append({"score": total, "fit": sc[0], "idx": list(ix), "price": list(pr), "ratios": sc[1], "size": size, "up": up})
            finally:
                ix.pop(); pr.pop()

    rec(0)
    return sorted(res, key=lambda x: -x["score"])


def fib_levels(a, b):
    """a→b 這段的回檔價位"""
    return [{"r": r, "price": b - (b - a) * r} for r in FIB_R]


def _date(df, i, intraday=False):
    v = df["date"].iloc[i]
    return int(v) if intraday else v


def _wave_marks(df, imp, labels, intraday=False):
    out = []
    for k, (i, p) in enumerate(zip(imp["idx"], imp["price"])):
        if k == 0:
            continue
        top = (k % 2 == 1) == imp["up"]
        out.append({"time": _date(df, i, intraday), "price": p, "text": labels[k - 1], "pos": "aboveBar" if top else "belowBar"})
    return out


CORR_PCT = 0.08      # 高點之後的修正段：日K 波動大，用 8% 的 ZigZag 分段（A、B、C 這一級）
SWING_PCT = 0.03     # 「現在走勢」：3% 的小轉折看高低點有沒有越來越低／越來越高


def _pt(d, i, p):
    return {"date": d["date"].iloc[i], "price": float(p)}


def _fmt(x):
    return f"{x:,.0f}"


def _correction(d, top_i):
    """日K 從大頭部之後的走勢：8% ZigZag 分段，認出 A／B／C 以及 C 之後的新一段；回傳轉折點、階段、兩個劇本"""
    seg = d.iloc[top_i:].reset_index(drop=True)
    top_p = float(d.high.iloc[top_i])
    pv = [["H", 0, top_p]] + [q for q in zigzag(seg, CORR_PCT) if q[1] > 0]
    # zigzag 第一段一定是往下（從最高點開始），保險起見去掉連續同向的點
    pts = []
    for q in pv:
        if pts and pts[-1][0] == q[0]:
            better = (q[2] > pts[-1][2]) if q[0] == "H" else (q[2] < pts[-1][2])
            if better:
                pts[-1] = q
            continue
        pts.append(q)
    P = [{"i": top_i + q[1], "date": d["date"].iloc[top_i + q[1]], "price": float(q[2]), "t": q[0], "open": len(q) > 3 and bool(q[3])} for q in pts]
    last = float(d.close.iloc[-1])
    lows = [k for k, p in enumerate(P) if p["t"] == "L"]
    if not lows:
        return {"points": P, "phase": "高點剛形成", "labels": [], "scen": []}
    kmin = min(lows, key=lambda k: P[k]["price"])
    Pm = P[kmin]
    out = {"points": P, "labels": [], "scen": []}
    A0 = P[0]

    def lbl(k, t):
        out["labels"].append({"date": P[k]["date"], "price": P[k]["price"], "text": t, "pos": "aboveBar" if P[k]["t"] == "H" else "belowBar"})

    if kmin == 1:
        A = A0["price"] - Pm["price"]
        lbl(1, "A")
        if len(P) == 2:                                      # 只有一段往下：A 浪還在跌
            out["phase"] = "A 浪下跌中"
            out["scen"] = [
                {"name": "A 浪繼續跌", "lines": [f"從 {_fmt(A0['price'])} 跌到現在 {_fmt(Pm['price'])}（{A:,.0f} 點），還沒出現 8% 以上的反彈，A 浪還沒走完",
                                                f"跌完會有 B 浪反彈（常見反彈 A 浪的 38.2%~61.8%），之後還有 C 浪"],
                 "levels": [{"price": Pm["price"], "title": "目前低點", "color": "#ab47bc"}]}]
            return out
        B_hi = max(P[k]["price"] for k in range(2, len(P)) if P[k]["t"] == "H") if any(P[k]["t"] == "H" for k in range(2, len(P))) else last
        bt = [(r, Pm["price"] + A * r) for r in (0.382, 0.5, 0.618)]
        out["phase"] = "B 浪反彈中"
        out["scen"] = [
            {"name": "B 浪反彈後還有 C 浪", "lines": [f"A 浪：{_fmt(A0['price'])} → {_fmt(Pm['price'])}（跌 {A:,.0f} 點）",
                                                    f"目前是 B 浪反彈，最高到 {_fmt(B_hi)}（A 浪的 {(B_hi - Pm['price']) / A:.0%}）；常見反彈目標 " + "／".join(f"{_fmt(p)}（{r:.1%}）" for r, p in bt),
                                                    f"B 浪結束後的 C 浪目標（C＝A）約 {_fmt(B_hi - A)}"],
             "levels": [{"price": p, "title": f"B {r:.1%}", "color": "#26a69a"} for r, p in bt] + [{"price": Pm["price"], "title": "A浪低點", "color": "#ab47bc"}]},
            {"name": "修正已經結束", "lines": [f"如果直接站回 {_fmt(A0['price'])} 之上，代表 A 浪只是上升途中的回檔，大頭部的說法不成立"],
             "levels": [{"price": A0["price"], "title": "失效價", "color": "#f23645"}]}]
        return out

    # 最低點是第 3 個以後的低點：A＝第一段下跌，B＝A 低點到最低點之間的最高點，C＝B 高點到最低點
    kb = max((k for k in range(1, kmin) if P[k]["t"] == "H"), key=lambda k: P[k]["price"])
    ka = min((k for k in range(1, kb) if P[k]["t"] == "L"), key=lambda k: P[k]["price"])
    A = A0["price"] - P[ka]["price"]
    C = P[kb]["price"] - Pm["price"]
    lbl(ka, "A"); lbl(kb, "B")
    if kmin == len(P) - 1:                                   # 最低點就是最後一個點：C 浪還在跌
        lbl(kmin, "C?")
        out["phase"] = "C 浪下跌中"
        ct = [(r, P[kb]["price"] - A * r) for r in (0.618, 1.0, 1.618)]
        out["scen"] = [
            {"name": "C 浪還在跌", "lines": [f"A 浪 {_fmt(A0['price'])}→{_fmt(P[ka]['price'])}（{A:,.0f} 點）、B 浪反彈到 {_fmt(P[kb]['price'])}，現在 C 浪跌到 {_fmt(Pm['price'])}（已是 A 浪的 {C / A:.2f} 倍）",
                                             "C 浪常見目標：" + "／".join(f"{_fmt(p)}（C＝{r:g}A）" for r, p in ct)],
             "levels": [{"price": p, "title": f"C={r:g}A", "color": "#f23645"} for r, p in ct]},
            {"name": "C 浪已經見底", "lines": [f"C 浪已經是 A 浪的 {C / A:.2f} 倍，若出現 8% 以上的反彈並站上 {_fmt(P[kb]['price'])}，A-B-C 修正就算走完"],
             "levels": [{"price": P[kb]["price"], "title": "B浪高點", "color": "#26a69a"}]}]
        return out

    # A-B-C 已經走完（最低點之後有 8% 以上的反彈），看之後的新一段
    lbl(kmin, "C")
    post = P[kmin + 1:]
    H1 = max((p for p in post if p["t"] == "H"), key=lambda p: p["price"])
    up1 = H1["price"] - Pm["price"]
    k1 = P.index(H1)
    lbl(k1, "(1)/B")
    cur_down = P[-1]["t"] == "L"
    cur = P[-1]["price"] if P[-1]["open"] else last
    if cur_down:
        lo_now = min(P[-1]["price"], last)
        retr = (H1["price"] - lo_now) / up1 if up1 else 0
    big_A = A0["price"] - Pm["price"]
    r2 = [(r, H1["price"] - up1 * r) for r in (0.5, 0.618, 0.786)]
    c_big = [(r, H1["price"] - big_A * r) for r in (0.618, 0.786, 1.0)]
    w3 = Pm["price"] + up1 * 1.618
    s1 = {"name": "A-B-C 修正完成、新一輪上漲",
          "lines": [f"{_fmt(A0['price'])}→{_fmt(P[ka]['price'])}（A）→{_fmt(P[kb]['price'])}（B）→{_fmt(Pm['price'])}（C），C 浪是 A 浪的 {C / A:.2f} 倍，修正已走完",
                    f"{_fmt(Pm['price'])}→{_fmt(H1['price'])} 是新一輪的第 (1) 浪（漲 {up1:,.0f} 點）" + (f"，現在是第 (2) 浪回檔，已回檔 {retr:.0%}" if cur_down else "，現在在往上"),
                    "第 (2) 浪常見回檔到 " + "／".join(f"{_fmt(p)}（{r:.1%}）" for r, p in r2) + f"；不能跌破 {_fmt(Pm['price'])}",
                    f"守住後第 (3) 浪目標約 {_fmt(w3)}（第 (1) 浪的 1.618 倍，從 C 浪低點算）"],
          "levels": [{"price": p, "title": f"(2) {r:.1%}", "color": "#26a69a"} for r, p in r2] + [{"price": Pm["price"], "title": "失效價", "color": "#f23645"}]}
    s2 = {"name": "更大一級的 A-B-C（還沒跌完）",
          "lines": [f"{_fmt(A0['price'])}→{_fmt(Pm['price'])} 整段只是大 A 浪（跌 {big_A:,.0f} 點）",
                    f"{_fmt(Pm['price'])}→{_fmt(H1['price'])} 是大 B 浪反彈（反彈大 A 浪的 {up1 / big_A:.0%}）",
                    "現在走大 C 浪，目標 " + "／".join(f"{_fmt(p)}（C＝{r:g}A）" for r, p in c_big),
                    f"跌破 {_fmt(Pm['price'])} 確認；站回 {_fmt(H1['price'])} 之上就不成立"],
          "levels": [{"price": p, "title": f"大C={r:g}A", "color": "#f23645"} for r, p in c_big] + [{"price": H1["price"], "title": "B浪高點", "color": "#26a69a"}]}
    if cur_down:
        # 回檔超過 61.8% → 偏向「還沒跌完」；沒超過 → 偏向「修正完成」
        out["scen"] = [s2, s1] if retr > 0.618 else [s1, s2]
        out["phase"] = f"A-B-C 走完後的反彈已回檔 {retr:.0%}"
        out["retr"] = retr
    else:
        out["scen"] = [s1, s2]
        out["phase"] = "A-B-C 走完後的反彈中"
    out["post_high"] = H1["price"]
    out["c_low"] = Pm["price"]
    return out


def _trend(d):
    """現在走勢：均線位置、近期漲跌、3% 小轉折的高低點是不是一次比一次低／高"""
    c = d.close
    last = float(c.iloc[-1])
    ma = {n: float(c.rolling(n).mean().iloc[-1]) for n in (5, 20, 60)}
    ch5 = (last / float(c.iloc[-6]) - 1) * 100 if len(c) > 6 else 0
    ch20 = (last / float(c.iloc[-21]) - 1) * 100 if len(c) > 21 else 0
    seg = d.iloc[-90:].reset_index(drop=True)
    pv = zigzag(seg, SWING_PCT)          # 含最後還在走的那段
    hs = [q[2] for q in pv if q[0] == "H"][-3:]
    ls = [q[2] for q in pv if q[0] == "L"][-3:]
    lower_hi = len(hs) >= 2 and all(hs[i] > hs[i + 1] for i in range(len(hs) - 1))
    lower_lo = len(ls) >= 2 and all(ls[i] > ls[i + 1] for i in range(len(ls) - 1))
    higher_hi = len(hs) >= 2 and all(hs[i] < hs[i + 1] for i in range(len(hs) - 1))
    higher_lo = len(ls) >= 2 and all(ls[i] < ls[i + 1] for i in range(len(ls) - 1))
    above = sum(last > ma[n] for n in ma)
    if lower_hi and lower_lo:
        kind = "空頭（高點、低點都一次比一次低）"
    elif higher_hi and higher_lo:
        kind = "多頭（高點、低點都一次比一次高）"
    elif above == 3:
        kind = "偏多（站在 5／20／60 日均線之上）"
    elif above == 0:
        kind = "偏空（在 5／20／60 日均線之下）"
    else:
        kind = "盤整（均線糾結、高低點沒有一致方向）"
    return {"kind": kind, "ma": ma, "ch5": ch5, "ch20": ch20, "highs": hs, "lows": ls, "last": last, "above": above}


def analyze():
    d = engine.load_special("TX")          # 含期交所即時行情接上的今天／夜盤那根，每次打開都是最新
    d = d[d["date"] >= "2024-06-01"].reset_index(drop=True)
    piv = zigzag(d, 0.06)
    imps = find_impulses(d, piv, up=True, min_size=0.5)
    out = {"daily": None}   # 只數日K
    if not imps:
        out["text"] = _narrative(out)
        return out
    gmax = int(d.high.values.argmax())
    # 主要劇本：第 5 浪落在整段最高點的那組（分數最高的）；沒有才用分數最高的
    p1 = next((x for x in imps if x["idx"][5] == gmax), imps[0])
    alt = next((x for x in imps if x["idx"] != p1["idx"] and x["idx"][5] != p1["idx"][5]), None)
    last = d.iloc[-1]
    top_i, top_p = p1["idx"][5], p1["price"][5]
    w = [p1["price"][k + 1] - p1["price"][k] for k in range(5)]
    daily = {"bars": [[r.date, r.open, r.high, r.low, r.close] for r in d.itertuples()],
             "primary": {"marks": _wave_marks(d, p1, ["1", "2", "3", "4", "5"]), "ratios": p1["ratios"], "fit": p1["fit"],
                         "points": [_pt(d, i, p) for i, p in zip(p1["idx"], p1["price"])], "len": w},
             "fib_all": fib_levels(p1["price"][0], top_p),
             "top": _pt(d, top_i, top_p),
             "last": {"date": last.date, "close": float(last.close), "low": float(d.low.iloc[top_i:].min())},
             "drop": (last.close / top_p - 1) * 100,
             "corr": _correction(d, top_i), "trend": _trend(d)}
    if alt:
        daily["alt5"] = {"points": [_pt(d, i, p) for i, p in zip(alt["idx"], alt["price"])], "fit": alt["fit"]}
    out["daily"] = daily
    out["text"] = _narrative(out)
    return out


def _narrative(o):
    D = o.get("daily")
    T = {"summary": [], "daily": [], "corr": [], "trend": [], "scen": [], "forecast": [], "levels": [], "notes": []}
    if not D:
        return T
    f = _fmt
    pts, r = D["primary"]["points"], D["primary"]["ratios"]
    months = (pd.Timestamp(pts[5]["date"]) - pd.Timestamp(pts[0]["date"])).days / 30.4
    T["daily"] = [
        f"起點 {pts[0]['date']} 低點 <b>{f(pts[0]['price'])}</b>（整段上升 5 浪歷時約 {months:.0f} 個月，漲 {pts[5]['price'] / pts[0]['price'] - 1:.0%}）",
        f"第 1 浪 → {pts[1]['date']} {f(pts[1]['price'])}（漲 {f(pts[1]['price'] - pts[0]['price'])} 點）",
        f"第 2 浪 → {pts[2]['date']} {f(pts[2]['price'])}（回檔第 1 浪的 {r['r2']:.0%}）",
        f"第 3 浪 → {pts[3]['date']} {f(pts[3]['price'])}（是第 1 浪的 {r['r3']:.2f} 倍{'，延伸浪' if r['r3'] >= 1.6 else ''}）",
        f"第 4 浪 → {pts[4]['date']} {f(pts[4]['price'])}（回檔第 3 浪的 {r['r4']:.0%}，沒有跌進第 1 浪的範圍）",
        f"第 5 浪 → {pts[5]['date']} <b>{f(pts[5]['price'])}</b>（是第 1 浪的 {r['r5']:.2f} 倍）"]
    if D.get("alt5"):
        a = D["alt5"]["points"]
        T["daily"].append(f"<span class='k'>另一種數法：{a[0]['date']} {f(a[0]['price'])} 起、第 5 浪在 {a[5]['date']} {f(a[5]['price'])}</span>")
    C = D["corr"]
    P = C["points"]
    T["corr"] = [f"從 {P[0]['date']} 高點 {f(P[0]['price'])} 之後的轉折（8% 以上才算一段）："
                 + " → ".join(f"{p['date'][5:]} {f(p['price'])}{'（進行中）' if p['open'] else ''}" for p in P[1:]),
                 f"目前階段：<b>{C['phase']}</b>"]
    tr = D["trend"]
    ma = tr["ma"]
    T["trend"] = [f"最新 {D['last']['date']} 收 <b>{f(tr['last'])}</b>，近 5 日 {tr['ch5']:+.1f}%、近 20 日 {tr['ch20']:+.1f}%，離大頭部 {D['drop']:+.1f}%",
                  f"5 日線 {f(ma[5])}、20 日線 {f(ma[20])}、60 日線 {f(ma[60])}：" + ("全部站上" if tr["above"] == 3 else "全部跌破" if tr["above"] == 0 else f"站上 {tr['above']} 條"),
                  ("近期高點 " + "→".join(f(x) for x in tr["highs"]) + "；低點 " + "→".join(f(x) for x in tr["lows"])) if tr["highs"] else "近期沒有 3% 以上的轉折",
                  f"走勢判斷：<b>{tr['kind']}</b>"]
    sc = C.get("scen") or []
    for k, s in enumerate(sc):
        T["scen"].append({"name": ("主要劇本：" if k == 0 else "備選劇本：") + s["name"], "lines": s["lines"]})
    # 推測：主要劇本＋走勢方向＋兩個關鍵價
    if sc:
        main = sc[0]
        T["forecast"].append(f"<b>主要劇本是「{main['name']}」</b>；備選是「{sc[1]['name']}」" if len(sc) > 1 else f"<b>主要劇本是「{main['name']}」</b>")
    if "c_low" in C:
        cl, ph = C["c_low"], C["post_high"]
        if C.get("retr") is not None:
            T["forecast"].append(f"反彈 {f(cl)}→{f(ph)} 已經回檔 {C['retr']:.0%}，" + ("超過 61.8%，偏向還沒跌完、要提防跌破前低" if C["retr"] > 0.618 else "還在 61.8% 以內，偏向修正已完成、正在打第 (2) 浪的底"))
        T["forecast"].append(f"往下看 <b>{f(cl)}</b>：跌破＝大 C 浪確認，下一個目標 {f(sc[0 if sc[0]['name'].startswith('更大') else 1]['levels'][0]['price'])} 附近")
        T["forecast"].append(f"往上看 <b>{f(ph)}</b>：站回＝新一輪上漲確認；在這之前反彈都先當成空頭裡的反彈")
    if tr["kind"].startswith(("空頭", "偏空")):
        T["forecast"].append("短線方向向下，等出現「不再破低＋站回 5 日線」再看反彈")
    elif tr["kind"].startswith(("多頭", "偏多")):
        T["forecast"].append("短線方向向上，拉回不破前一個低點就還是多方格局")
    else:
        T["forecast"].append("短線方向不明，先看上面兩個關鍵價哪個先被突破")
    T["summary"] = [f"<b>大架構：</b>{pts[0]['date'][:7]} 的 {f(pts[0]['price'])} 到 {pts[5]['date']} 的 {f(pts[5]['price'])} 是完整的上升 5 浪，之後進入修正",
                    f"<b>現在：</b>{C['phase']}；走勢{tr['kind']}，最新 {f(tr['last'])}"] + T["forecast"][:1]
    fa = {x["r"]: x["price"] for x in D["fib_all"]}
    T["levels"] = [f"整段上升 5 浪（{f(pts[0]['price'])}→{f(pts[5]['price'])}）的回檔：38.2% {f(fa[0.382])}、50% {f(fa[0.5])}、61.8% {f(fa[0.618])}",
                   f"第 4 浪低點 {f(pts[4]['price'])}：大級數修正常見的目標區",
                   f"大頭部 {f(pts[5]['price'])}：突破代表第 5 浪還沒結束，頭部說法不成立"]
    T["notes"] = ["每次打開波浪頁都會重抓：資料庫的日K＋期交所即時行情接上今天（夜盤時是下一個交易日那根），重新數浪",
                  "波浪理論的數浪有主觀成分，這裡用固定規則（鐵律＋費波南希比例打分、8% 分段）選出主要和備選劇本，請用「關鍵價」管理",
                  "台指期是近月連續（換月時有價差），只數日K"]
    return T


if __name__ == "__main__":
    import json
    o = analyze()
    print(json.dumps(o["text"], ensure_ascii=False, indent=1))
    print(o["daily"]["primary"]["points"])
    print(o["daily"]["corr"]["phase"])
