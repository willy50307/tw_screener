"""連次連量竭盡燈號回推（2026-12-14）— 第一步：把每檔每天的「反方向格出現的時刻」全部列出來，附上當下狀態與事後標籤。

引擎：照 daytrade.js 的方式切段（5 秒格比外內盤、同方向連續、反方向累積量 ≥ 最近 6 格量 × brk% 才翻號）。
事件：一段在進行中，每出現一格反方向格（還沒翻號也算），記一筆 → 燈號規則 = 這段第一個符合條件的事件。
特徵只用那一刻以前知道的東西；標籤（轉折點、之後跌幾 %）是事後的。
輸出 cache/events.pkl, cache/turns.pkl
"""
import os, sys, pickle, math
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "daytrade_exhaust"))
from dt_engine import slots5

CLOSE = 13 * 3600 + 30 * 60 + 5
ZZ = 1.0          # 轉折：先漲（跌）≥1% 再回 ≥1%
BRK = float(os.environ.get("BRK", 50)) / 100
WIN = 6           # 最近 6 格（30 秒）


def hm(s):
    s %= 86400
    return "%02d:%02d:%02d" % (s // 3600, s % 3600 // 60, s % 60)


def zigzag(px, pct):
    """回傳 [(idx, 'H'/'L')]，相鄰轉折之間來回 ≥ pct%（標準 zigzag，最後一個沒確認的端點不算）"""
    piv = []; trend = 0; hi_i = lo_i = 0
    for i in range(1, len(px)):
        p = px[i]
        if trend == 0:
            if p > px[hi_i]: hi_i = i
            if p < px[lo_i]: lo_i = i
            if p >= px[lo_i] * (1 + pct / 100) and lo_i < i:
                piv.append((lo_i, "L")); trend = 1; hi_i = i
            elif p <= px[hi_i] * (1 - pct / 100) and hi_i < i:
                piv.append((hi_i, "H")); trend = -1; lo_i = i
        elif trend == 1:
            if p > px[hi_i]: hi_i = i
            elif p <= px[hi_i] * (1 - pct / 100):
                piv.append((hi_i, "H")); trend = -1; lo_i = i
        else:
            if p < px[lo_i]: lo_i = i
            elif p >= px[lo_i] * (1 + pct / 100):
                piv.append((lo_i, "L")); trend = 1; hi_i = i
    return piv


def tick(p):
    return 0.01 if p < 10 else 0.05 if p < 50 else 0.1 if p < 100 else 0.5 if p < 500 else 1 if p < 1000 else 5


def run_day(sl, ref):
    ts = np.array([s[0] for s in sl]); px = np.array([s[4] for s in sl], float)
    n_sl = len(sl)
    cum = 0.0
    runs = []          # 完成的段 (side, n, vol, hi, lo, wave)
    prev = {"o": None, "i": None}
    run = None; pend = []
    ev = []
    hi_cum = lo_cum = None
    day_hi_before = []  # 對照
    tsa = np.array([q[0] for q in sl]); va = np.array([q[3] for q in sl], float)
    cva = np.concatenate([[0], np.cumsum(va)])
    v_open = va[0] if sl[0][0] % 86400 <= 9 * 3600 + 5 else 0.0
    def trail(j, sec):   # j 那格以前（含）sec 秒內的量
        k = np.searchsorted(tsa, tsa[j] - sec + 5, side="left")
        return cva[j + 1] - cva[k]
    for j, x in enumerate(sl):
        s, o, i, v, p = x[:5]
        hw, lw = x[7], x[8]
        d9 = s - s % 86400 + 9 * 3600
        el = (min(s, d9 + 16500) - d9) // 5
        avg5 = cum / el if el >= 12 and cum > 0 else None
        cum += v
        hi_cum = hw if hi_cum is None else max(hi_cum, hw)
        lo_cum = lw if lo_cum is None else min(lo_cum, lw)
        side = "o" if o > i else "i" if i > o else None
        if side is None:
            if run: run["hi"] = max(run["hi"], hw); run["lo"] = min(run["lo"], lw)
            continue
        if run is None or side == run["side"]:
            if run is None:
                run = dict(side=side, n=0, vol=0.0, start=s, p0=p, hi=hw, lo=lw, cs=[], ext_t=s, maxr=0.0, dhi0=hi_cum if side == "o" else lo_cum,
                           prev=prev[side], npend=0, firstq=None)
            for y in pend:
                pass
            pend = []
            r = run
            newext = (hw > r["hi"]) if side == "o" else (lw < r["lo"])
            r["hi"] = max(r["hi"], hw); r["lo"] = min(r["lo"], lw)
            if newext or r["n"] == 0: r["ext_t"] = s
            r["n"] += 1; r["vol"] += v; r["cs"].append(v)
            if avg5: r["maxr"] = max(r["maxr"], r["vol"] / r["n"] / avg5)
            continue
        # 反方向格
        r = run
        pend.append(x)
        r["hi"] = max(r["hi"], hw); r["lo"] = min(r["lo"], lw)
        recent = sum(r["cs"][-WIN:])
        pv = sum(y[3] for y in pend)
        flip = pv >= BRK * recent
        r["npend"] += 1
        # ---- 記事件 ----
        done = [q for q in runs if q[1] >= 3]
        ns = np.array([q[1] for q in done]) if done else None
        vs = np.array([q[2] for q in done]) if done else None
        same = [q for q in done if q[0] == r["side"]]
        ext = r["hi"] if r["side"] == "o" else r["lo"]
        ps = r["prev"]
        wave = (ps["wave"] + 1) if ps and ((r["hi"] > ps["hi"]) if r["side"] == "o" else (r["lo"] < ps["lo"])) else 1
        dlo = lo_cum; dhi = hi_cum
        ev.append(dict(j=j, t=s + 5, p=p, side=r["side"], n=r["n"], vol=r["vol"], dur=(s - r["start"]) / 60,
                       avg5=avg5, ratio=(r["vol"] / r["n"] / avg5) if avg5 and r["n"] else None, maxr=r["maxr"],
                       units=(r["vol"] / avg5) if avg5 else None, cumvol=cum, vpct=r["vol"] / cum * 100,
                       nruns=len(done),
                       n_p80=float(np.percentile(ns, 80)) if done else None, n_max=float(ns.max()) if done else None,
                       v_p80=float(np.percentile(vs, 80)) if done else None, v_max=float(vs.max()) if done else None,
                       v_max_same=max([q[2] for q in same]) if same else None, n_max_same=max([q[1] for q in same]) if same else None,
                       wave=wave, vs_prev=(r["vol"] / ps["vol"]) if ps and ps["vol"] else None,
                       move=((r["hi"] - r["p0"]) / ref * 100) if r["side"] == "o" else ((r["p0"] - r["lo"]) / ref * 100),
                       from_ext=((ext - p) / ref * 100) if r["side"] == "o" else ((p - ext) / ref * 100),
                       day_ext=int(ext >= dhi) if r["side"] == "o" else int(ext <= dlo),
                       newext_run=int((r["hi"] > r["dhi0"]) if r["side"] == "o" else (r["lo"] < r["dhi0"])),
                       swing=((ext - dlo) / ref * 100) if r["side"] == "o" else ((dhi - ext) / ref * 100),
                       chg=(p - ref) / ref * 100,
                       stall=(s - r["ext_t"]) // 5, npend=r["npend"],
                       pfrac=pv / recent if recent else None, pstr=pv / (r["vol"] / r["n"]) if r["n"] else None,
                       pv=pv, flip=int(flip), rstart=r["start"],
                       cum_ex=cum - v_open, v5m=trail(j, 300), v10m=trail(j, 600), v30m=trail(j, 1800),
                       el=(s - d9) / 60, pu=(pv / avg5) if avg5 else None, po=x[1] if r["side"] == "i" else x[2],
                       fx_t=round(((ext - p) if r["side"] == "o" else (p - ext)) / tick(p), 2)))
        if flip:
            r["wave"] = wave
            runs.append((r["side"], r["n"], r["vol"], r["hi"], r["lo"], wave))
            if r["n"] >= 5:
                prev[r["side"]] = dict(hi=r["hi"], lo=r["lo"], vol=r["vol"], wave=wave)
            nr = dict(side=side, n=0, vol=0.0, start=pend[0][0], p0=pend[0][4], hi=pend[0][7], lo=pend[0][8], cs=[], ext_t=pend[0][0], maxr=0.0,
                      dhi0=hi_cum if side == "o" else lo_cum, prev=prev[side], npend=0, firstq=None)
            for y in pend:
                nr["n"] += 1; nr["vol"] += y[3]; nr["cs"].append(y[3]); nr["hi"] = max(nr["hi"], y[7]); nr["lo"] = min(nr["lo"], y[8])
            run = nr; pend = []
    return ts, px, ev


def main():
    data = pickle.load(open(os.path.join(HERE, "..", "daytrade_exhaust", "cache", "ticks.pkl"), "rb"))
    allev, turns, info = [], [], []
    for (day, code), v in sorted(data.items()):
        tk = [t for t in v["ticks"] if t[0] % 86400 <= CLOSE]
        if not tk: continue
        t0, t1 = tk[0][0] % 86400, tk[-1][0] % 86400
        if not (len(tk) >= 1500 and t0 <= 9 * 3600 + 300 and t1 >= 10 * 3600 + 30 * 60):
            continue
        sl = slots5(tk)
        ref = v["ref"] or sl[0][4]
        ts, px, ev = run_day(sl, ref)
        piv = zigzag(px, ZZ)
        tl = []
        for k, (ix, kind) in enumerate(piv):
            prv = piv[k - 1][0] if k > 0 else 0
            amp_in = abs(px[ix] - px[prv]) / px[prv] * 100
            nxt = piv[k + 1][0] if k + 1 < len(piv) else None
            if nxt is None:   # 最後一個轉折：看收盤前最遠走多少
                seg = px[ix:]; amp_out = ((px[ix] - seg.min()) if kind == "H" else (seg.max() - px[ix])) / px[ix] * 100
            else:
                amp_out = abs(px[nxt] - px[ix]) / px[ix] * 100
            tl.append(dict(day=day, code=code, name=v["name"], kind=kind, j=ix, t=int(ts[ix]), tt=hm(ts[ix]), p=px[ix],
                           amp_in=amp_in, amp_out=amp_out, prv_t=int(ts[prv])))
        turns += tl
        totv = sum(s[3] for s in sl)
        info.append(dict(day=day, code=code, name=v["name"], vol=totv, slots=len(sl), ref=ref, act=len(sl) / 3300))
        df = pd.DataFrame(ev)
        if len(df) == 0: continue
        df["day"] = day; df["code"] = code; df["name"] = v["name"]
        # 事後：之後 5 分鐘報酬、先跌 1% 還是先漲 0.5%
        jj = df.j.values
        sgn = np.where(df.side.values == "o", -1, 1)
        for h in (3, 5, 10):
            k2 = np.searchsorted(ts, ts[jj] + h * 60, side="right") - 1
            df[f"r{h}"] = sgn * (px[k2] - px[jj]) / px[jj] * 100
        win = []
        for a, sg in zip(jj, sgn):
            e = px[a]; res = 0
            for q in px[a + 1:]:
                g = sg * (q - e) / e * 100
                if g >= 1.0: res = 1; break
                if g <= -0.5: res = -1; break
            win.append(res)
        df["win"] = win
        allev.append(df)
        print(day, code, v["name"], len(sl), len(df), "轉折", sum(1 for x in tl if x["amp_in"] >= 1), flush=True)
    E = pd.concat(allev, ignore_index=True)
    T = pd.DataFrame(turns); I = pd.DataFrame(info)
    suf = "" if BRK == 0.5 else f"_b{int(BRK*100)}"
    pickle.dump((E, T, I), open(os.path.join(HERE, "cache", f"events{suf}.pkl"), "wb"))
    print(len(E), "events", len(T), "turns")


if __name__ == "__main__":
    os.makedirs(os.path.join(HERE, "cache"), exist_ok=True)
    main()
