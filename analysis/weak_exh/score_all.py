"""全部模式的成績（買盤、賣盤都算）。
買盤燈 → 看是不是真拉升的頂；賣盤燈 → 把價格上下翻過來，用同一套看是不是真下殺的底。
  頂/底 = 在真拉升（漲≥2% 後跌≥1.5%；賣盤反過來）的頂/底 ±5 分、0.6% 內
  抓到 = 真拉升頂（或真下殺底）被抓到幾成；每天 = 每檔每天幾顆
  再創高/再破底 = 之後 15 分又比波段高再高 0.5%（賣盤反過來）
  勝 = 之後 30 分內先反向 1% 才順向 0.5%；r15 = 15 分後反向走了幾 %（往反轉方向為正）
  離頂 = 燈的價格離那段最後高點（賣盤 = 離最低點）中位 %
  亂猜基準 = 每分鐘亂亮一顆
輸入 cache/lamps.json（dump.js 全部模式）→ out/score_all.csv、out/score_all.md"""
import json, copy, numpy as np, pandas as pd
import base
from base import Day, part, rallies
L = base.L
def mirror(key):
    o = copy.deepcopy(L[key]); r2 = 2 * o["ref"]
    o["slots"] = [[s[0], r2 - s[1], r2 - s[3], r2 - s[2], *s[4:]] for s in o["slots"]]
    base.L[key + "_m"] = o; return Day(key + "_m")
SIDE = {"o": {k: base.DAYS[k] for k in L}}
SIDE["i"] = {k: mirror(k) for k in list(L) if not k.endswith("_m")}
KEYS = [k for k in SIDE["o"]]
RL = {s: pd.DataFrame([dict(key=k, part=part(k), **r) for k in KEYS for r in rallies(SIDE[s][k])]) for s in SIDE}
RLr = {s: RL[s][RL[s].real].reset_index(drop=True) for s in SIDE}
ND = {"前段": 0, "後段": 0, "12/14": 0}
for k in KEYS: ND[part(k)] += 1
ND["全"] = len(KEYS)
OC = {}
def oc(s, key, t):
    if (s, key, t) not in OC:
        D = SIDE[s][key]; o = D.outcome(t); rr = D.ref / 100; R = RLr[s]
        h = R[(R.key == key) & (abs(R.t1 - t) <= 300) & (abs(R.p1 - o["p"]) <= 0.6 * rr)]
        g = R[(R.key == key) & (R.t0 <= t) & (R.t1 + 300 >= t)]
        H = D.hw.max(); tH = D.ts[int(np.argmax(D.hw))]
        o.update(dtop=bool(abs(tH - t) <= 300 and H - o["p"] <= 0.6 * rr), rid=h.index[0] if len(h) else -1, gap=(g.p1.iloc[0] - o["p"]) / rr if len(g) else np.nan, part=part(key))
        OC[(s, key, t)] = o
    return OC[(s, key, t)]
def stats(s, ts):
    df = pd.DataFrame([dict(oc(s, k, t), key=k) for k, t in ts]) if ts else pd.DataFrame(columns=["part", "rid", "dtop", "key"])
    d = {}
    for p in ("前段", "後段", "12/14", "全"):
        x = df if p == "全" else df[df.part == p]; nr = len(RLr[s]) if p == "全" else (RLr[s].part == p).sum()
        d[p] = dict(n=len(x), 每天=len(x) / ND[p], 準=(x.rid >= 0).mean() if len(x) else np.nan, 抓到=x[x.rid >= 0].rid.nunique() / nr if len(x) else 0,
                    日頂=x.dtop.mean() if len(x) else np.nan, 抓日頂=x[x.dtop == True].key.nunique() / ND[p] if len(x) else 0,
                    再創=x.cont.mean() if len(x) else np.nan, 勝=(x.win == 1).mean() if len(x) else np.nan, r15=x.r15.mean() if len(x) else np.nan,
                    不動=x.stall.mean() if len(x) else np.nan, 離頂=x.gap.median() if len(x) else np.nan)
    return d
KN = {"exh": "竭盡", "weak": "轉弱", "lit": "點燈", "stall": "不動", "big": "大單", "warn5": "警告"}
SN = {"o": "買盤", "i": "賣盤"}
if __name__ == "__main__":
    import sys
    names = json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}
    modes = list(L[KEYS[0]]["ev"])
    rows = []
    for s in ("o", "i"):          # 基準
        bl = [(k, t) for k in KEYS for t in SIDE[s][k].ts[60:-60:12]]
        st = stats(s, bl); rows.append(dict(模式="（亂猜基準：每分鐘一顆）", 代號="base", 燈=SN[s] + "亂猜", **{f"{p}{c}": v for p, d in st.items() for c, v in d.items()}))
    for m in modes:
        kinds = sorted({(e["side"], e["kind"]) for k in KEYS for e in L[k]["ev"][m] if e.get("side") in ("o", "i") and e.get("kind") in ("exh", "weak", "lit")})
        for s, kd in kinds:
            ts = [(k, e["t"]) for k in KEYS for e in L[k]["ev"][m] if e.get("side") == s and e.get("kind") == kd]
            st = stats(s, ts)
            rows.append(dict(模式=names.get(m, m), 代號=m, 燈=SN[s] + KN[kd], **{f"{p}{c}": v for p, d in st.items() for c, v in d.items()}))
    T = pd.DataFrame(rows); T.to_csv("out/score_all.csv", index=False, encoding="utf-8-sig"); T.to_pickle("cache/score_all.pkl")
    print(len(T), "rows;", {s: len(RLr[s]) for s in RLr}, "真拉升/真下殺")
