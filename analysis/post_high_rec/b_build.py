"""B 層：錄影＋當沖神器實際燈號（cache/lamps.json）→ 每顆買盤竭盡燈空下去之後的結果＋特徵 → cache/b.pkl
結果：mfe = 燈價到之後最低（到收盤）跌幅 %；rc = 燈價到收盤；mae = 之後最高高出燈價 %；r15/r30。
當天：日高、日高後最大跌幅 DD（跟 A 層同定義）。"""
import os, sys, json, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
import dfeat
L = json.load(open(os.path.join(HERE, "cache", "lamps.json"), encoding="utf-8"))
MODES = ["now", "bal", "strict", "xg", "bals", "strictp", "balp", "balpw", "p03", "p12", "p13", "p14", "p21", "p22", "p23", "p24", "p25", "p26", "p27", "p41", "p39", "p32"]
NAMES = {}
rows, days = [], []
for key, o in L.items():
    day, code = key.split("_"); ref = o["ref"]
    S = np.array(o["slots"], float)       # t, close, hi, lo, vol, ov, iv
    t, c, hi, lo, v = S[:, 0], S[:, 1], S[:, 2], S[:, 3], S[:, 4]
    tod = t % 86400
    H = hi.max(); iH = int(np.argmax(hi)); lowA = lo[iH:].min()
    cv = np.cumsum(v); vw = np.cumsum(c * v)
    O = c[0]
    days.append(dict(key=key, day=day, code=code, ref=ref, O=O, H=H, C=c[-1], hi=(H / ref - 1) * 100, gap=(O / ref - 1) * 100,
                     DD=(H - lowA) / H * 100, HC=(H - c[-1]) / H * 100, tH=tod[iH], vday=cv[-1], name=o["name"]))
    for m in MODES:
        for side, kind, te, p, muted in o["ev"].get(m, []):
            if side != "o" or kind != "exh": continue
            j = int(np.searchsorted(t, te, side="right"))      # 燈亮之後的格子
            if j >= len(t) - 2: continue
            run = hi[:j].max(); low0 = lo[:j].min()
            ta = t[j:]
            def at(sec):
                k = int(np.searchsorted(ta, te + sec)); k = min(k, len(ta) - 1); return c[j + k]
            mx = hi[j:].max(); mn = lo[j:].min()
            iMn = j + int(np.argmin(lo[j:]))
            rows.append(dict(key=key, day=day, code=code, mode=m, muted=muted, t=te, tod=te % 86400, p=p, ref=ref,
                             mfe=(p - mn) / p * 100, rc=(p - c[-1]) / p * 100, mae=(mx - p) / p * 100,
                             r15=(p - at(900)) / p * 100, r30=(p - at(1800)) / p * 100, r60=(p - at(3600)) / p * 100,
                             tmin=(t[iMn] - te) / 60, offtop=(run - p) / run * 100, dtop=(H - p) / H * 100,
                             attop=float(H - p <= 0.006 * ref and abs(t[iH] - te) <= 300) if True else 0,
                             chg=(p / ref - 1) * 100, push=(run / low0 - 1) * 100, gapS=(O / ref - 1) * 100,
                             vwd=(p / (vw[j - 1] / cv[j - 1]) - 1) * 100 if cv[j - 1] > 0 else np.nan,
                             vfrac=cv[j - 1] / cv[-1], newhi_after=float(mx > run)))
B = pd.DataFrame(rows); D = pd.DataFrame(days)
D["date"] = pd.to_datetime(D.day).dt.strftime("%Y-%m-%d"); B["date"] = pd.to_datetime(B.day).dt.strftime("%Y-%m-%d")
P = dfeat.build(sorted(D.code.unique()))
D = D.merge(P, on=["code", "date"], how="left"); B = B.merge(P, on=["code", "date"], how="left")
D.to_pickle(os.path.join(HERE, "cache", "bday.pkl")); B.to_pickle(os.path.join(HERE, "cache", "b.pkl"))
print(len(D), "檔日", len(B), "顆燈"); print(B.groupby("mode").agg(n=("mfe", "size"), mfe=("mfe", "mean"), rc=("rc", "mean"), big=("mfe", lambda s: (s >= 3).mean())).round(2).to_string())
