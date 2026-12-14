"""評分一批 gridjs 的結果：每組 竭盡／轉弱 分段成績（同 evalc 定義），另加上銀(2049) 12/14 09:20~09:35 有沒有竭盡"""
import json, sys, numpy as np, pandas as pd
from base import DAYS, part
RL = pd.read_pickle("cache/rallies.pkl"); RLr = RL[RL.real]
ND = {"前段": 0, "後段": 0, "12/14": 0}
for k in DAYS: ND[part(k)] += 1
NR = RLr.groupby("part").size().to_dict()
OC = {}
def oc(key, t):
    if (key, t) not in OC:
        D = DAYS[key]; o = D.outcome(t); rr = D.ref / 100
        h = RLr[(RLr.key == key) & (abs(RLr.t1 - t) <= 300) & (abs(RLr.p1 - o["p"]) <= 0.6 * rr)]
        g = RLr[(RLr.key == key) & (RLr.t0 <= t) & (RLr.t1 + 300 >= t)]
        H = D.hw.max(); tH = D.ts[int(np.argmax(D.hw))]
        o.update(dtop=bool(abs(tH - t) <= 300 and H - o["p"] <= 0.6 * rr), rid=h.index[0] if len(h) else -1, gap=(g.p1.iloc[0] - o["p"]) / rr if len(g) else np.nan, part=part(key))
        OC[(key, t)] = o
    return OC[(key, t)]
def score_events(ev):
    rows = []
    for kind in ("exh", "weak"):
        E = [dict(oc(k, t), key=k) for k, kd, t, *_ in ev if kd == kind]
        df = pd.DataFrame(E) if E else pd.DataFrame(columns=["part"])
        d = {}
        for p in ("前段", "後段", "12/14", "全"):
            x = df if p == "全" else df[df.part == p]
            nd = sum(ND.values()) if p == "全" else ND[p]; nr = len(RLr) if p == "全" else NR[p]
            pre = ("竭" if kind == "exh" else "弱") + p
            d.update({pre + "n": len(x), pre + "每天": len(x) / nd, pre + "頂": (x.rid >= 0).mean() if len(x) else np.nan,
                      pre + "抓到": x[x.rid >= 0].rid.nunique() / nr if len(x) else 0,
                      pre + "日頂": x.dtop.mean() if len(x) else np.nan, pre + "抓日頂": x[x.dtop].key.nunique() / nd if len(x) else 0, pre + "再創高": x.cont.mean() if len(x) else np.nan,
                      pre + "勝": (x.win == 1).mean() if len(x) else np.nan, pre + "r15": x.r15.mean() if len(x) else np.nan,
                      pre + "漲不動": x.stall.mean() if len(x) else np.nan, pre + "離頂": x.gap.median() if len(x) else np.nan})
        rows.append(d)
    out = {**rows[0], **rows[1]}
    out["上銀0920"] = any(k == "20261214_2049" and kd == "exh" and 9 * 3600 + 1200 <= t % 86400 <= 9 * 3600 + 2100 for k, kd, t, *_ in ev)
    return out
if __name__ == "__main__":
    res = json.load(open(sys.argv[1], encoding="utf-8")); cf = json.load(open(sys.argv[2], encoding="utf-8"))
    R = pd.DataFrame([{"id": i, "desc": cf[i].get("desc", ""), **score_events(ev)} for i, ev in res.items()])
    R.to_pickle(sys.argv[3]); R.to_csv(sys.argv[3].replace(".pkl", ".csv"), index=False, encoding="utf-8-sig")
    pd.set_option("display.width", 320); pd.set_option("display.max_rows", 300); pd.set_option("display.max_colwidth", 60)
    print(R[["id", "desc", "竭前段頂", "竭後段頂", "竭12/14頂", "竭全頂", "竭全抓到", "竭全每天", "竭全再創高", "竭全勝", "弱全頂", "弱全每天", "上銀0920"]].round(2).to_string(index=False))
