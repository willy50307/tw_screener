"""頂分兩型：主峰（離當時今日最高 <1.5%）vs 反彈頂（比當時今日最高低 ≥1.5%）；再看離均價線。
各模式抓到幾成（在頂的燈）→ out/q1_types.csv；也給 a 版用（import tops_typed）"""
import json, os, sys, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.stdout.reconfigure(encoding="utf-8")


def vwap_series(key, TK):
    tk = np.array([x[:3] for x in TK[key]["ticks"]], float)
    return tk[:, 0], np.cumsum(tk[:, 1] * tk[:, 2]) / np.maximum(np.cumsum(tk[:, 2]), 1)


def tops_typed():
    SL = json.load(open(os.path.join(HERE, "cache", "slots.json"), encoding="utf-8"))
    TK = json.load(open(os.path.join(HERE, "cache", "ticks.json")))
    T = pd.read_pickle(os.path.join(HERE, "cache", "tops.pkl")); T = T[T.side == "o"].copy()
    rows = []
    for key, g in T.groupby("key"):
        s = np.array(SL[key]["slots"], float); ts = s[:, 0] + 5; hw = s[:, 2]; ref = SL[key]["ref"]
        vt, vw = vwap_series(key, TK)
        for t in g.t:
            j = np.searchsorted(ts, t, side="right") - 1; p = s[j, 1]
            hi_before = hw[:max(j - 1, 1)].max() if j > 1 else p
            k = max(np.searchsorted(vt, t, side="right") - 1, 0)
            rows.append(dict(key=key, t=t, p=p, gap_day=(hi_before - p) / ref * 100, vw=(p - vw[k]) / ref * 100, tmin=(int(t) % 86400 - 32400) / 60))
    X = pd.DataFrame(rows).merge(T[["key", "t", "seg", "sub"]], on=["key", "t"])
    X["typ"] = np.where(X.gap_day >= 1.5, "反彈頂", "主峰")
    X["vwt"] = np.where(X.vw.abs() <= 0.7, "均線附近", np.where(X.vw > 0, "均線上", "均線下"))
    return X


if __name__ == "__main__":
    X = tops_typed(); X.to_pickle(os.path.join(HERE, "cache", "tops_typed.pkl"))
    print(X.groupby(["seg", "typ"]).size().unstack(), "\n", X[X.typ == "反彈頂"].groupby(["seg", "vwt"]).size().unstack())
    L = pd.read_pickle(os.path.join(HERE, "cache", "lamp_out.pkl")); L = L[(L.side == "o") & (L.kind == "exh") & L.top]
    M = ["p15", "p10", "p19", "p28", "p03", "p13", "p09", "p25"]
    rows = []
    for m in M:
        c = set(zip(L[L["mode"] == m].key, L[L["mode"] == m].top_id))
        for seg in ("調參", "驗證"):
            for typ in ("主峰", "反彈頂"):
                x = X[(X.seg == seg) & (X.typ == typ)]
                rows.append(dict(mode=m, seg=seg, typ=typ, n=len(x), catch=np.mean([(k, t) in c for k, t in zip(x.key, x.t)]) * 100))
    Q = pd.DataFrame(rows).pivot_table(index="mode", columns=["seg", "typ"], values="catch").reindex(M)
    Q.to_csv(os.path.join(HERE, "out", "q1_types.csv"), encoding="utf-8-sig"); print(Q.round(1))
