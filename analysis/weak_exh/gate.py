"""買賣燈不要一直交叉：兩種濾網回推
  順勢：亮燈時 價 ≥ 開盤價 且 ≥ 均價線 = 多頭 → 擋賣盤燈；價 ≤ 開盤 且 ≤ 均價線 = 空頭 → 擋買盤燈
  換邊門檻 X%：上一顆是買盤燈 → 要從那之後的最高跌 ≥X% 才放賣盤燈（反過來同理）
評分：買盤燈 = 頂（真拉升頂 ±5 分 0.6%）、勝（先跌1%）；賣盤燈 = 底（真下跌段底 ±5 分 0.6%）、勝（先漲1%）
交叉 = 同一檔同一天 燈的方向換邊次數"""
import json, numpy as np, pandas as pd
from base import DAYS, part, zigzag
L = json.load(open("cache/lamps_new.json", encoding="utf-8"))
def drops(D, th=1.5):
    piv = zigzag(D.px, D.ref * th / 100); out = []
    for j, (i, k) in enumerate(piv):
        if k[0] != "L" or j == 0: continue
        hi = piv[j - 1][0]; dn = (D.px[hi] - D.px[i]) / D.ref * 100
        nx = piv[j + 1][0] if j + 1 < len(piv) else len(D.px) - 1; up = (D.px[i:nx + 1].max() - D.px[i]) / D.ref * 100
        if dn >= 2 and up >= 1.5: out.append((D.ts[i], D.px[i]))
    return out
RL = pd.read_pickle("cache/rallies.pkl"); RLr = RL[RL.real]
TOPS = {k: list(zip(g.t1, g.p1)) for k, g in RLr.groupby("key")}
BOTS = {k: drops(D) for k, D in DAYS.items()}
def info(key, side, t):
    D = DAYS[key]; r = D.ref / 100; j = np.searchsorted(D.ts, t + 5, side="right") - 1; p = D.px[j]
    vol = np.array([s[4] for s in L[key]["slots"][:j + 1]], float); vw = (vol * D.px[:j + 1]).sum() / max(vol.sum(), 1)
    j30 = np.searchsorted(D.ts, t + 1800, side="right"); seg = D.px[j + 1:j30] - p; sg = -1 if side == "o" else 1
    a = np.argmax(sg * seg >= r) if (sg * seg >= r).any() else 10**9; b = np.argmax(-sg * seg >= 0.5 * r) if (-sg * seg >= 0.5 * r).any() else 10**9
    ref_pts = TOPS.get(key, []) if side == "o" else BOTS[key]
    hit = any(abs(tt - t) <= 300 and abs(pp - p) <= 0.6 * r for tt, pp in ref_pts)
    j15 = min(np.searchsorted(D.ts, t + 900, side="right"), len(D.px)) - 1
    return dict(p=p, open=D.px[0], vwap=vw, hit=hit, win=a < b, r15=sg * (D.px[j15] - p) / D.ref * 100)
def run(mode, gate, X=1.0):
    rows = []
    for key in L:
        D = DAYS[key]; ev = sorted([e for e in L[key]["ev"][mode] if e["kind"] in ("weak", "exh")], key=lambda e: e["t"])
        lastside, ext = None, None; prevkept = None
        for e in ev:
            d = info(key, e["side"], e["t"]); keep = True; j = np.searchsorted(D.ts, e["t"] + 5, side="right") - 1
            if gate in ("trend", "both"):
                bull = d["p"] >= d["open"] and d["p"] >= d["vwap"]; bear = d["p"] <= d["open"] and d["p"] <= d["vwap"]
                if (bull and e["side"] == "i") or (bear and e["side"] == "o"): keep = False
            if keep and gate in ("hyst", "both") and lastside and e["side"] != lastside:
                # 上一顆保留的燈之後，價格往新方向走了 X% 才換邊
                j0 = np.searchsorted(D.ts, prevkept + 5, side="right") - 1
                if e["side"] == "i": moved = (D.hw[j0:j + 1].max() - d["p"]) / D.ref * 100   # 上一顆買盤燈後的高 → 現在跌了幾%
                else: moved = (d["p"] - D.lw[j0:j + 1].min()) / D.ref * 100
                if moved < X: keep = False
            if keep: lastside = e["side"]; prevkept = e["t"]
            rows.append(dict(key=key, part=part(key), side=e["side"], kind=e["kind"], t=e["t"], keep=keep, **d))
    return pd.DataFrame(rows)
if __name__ == "__main__":
    out = []
    for mode in ("balt", "bals", "strictt", "balpw"):
        for gate, X in (("none", 0), ("trend", 0), ("hyst", 1.0), ("hyst", 1.5), ("both", 1.0)):
            R = run(mode, gate, X); K = R[R.keep]
            sw = K.groupby("key").side.apply(lambda s: (s != s.shift()).sum() - 1).mean()
            d = dict(模式=mode, 濾網=gate + (f"{X}%" if gate in ("hyst", "both") else ""), 換邊次數每檔日=sw)
            for s, nm in (("o", "買"), ("i", "賣")):
                k = K[K.side == s]; dr = R[(R.side == s) & ~R.keep]
                d.update({nm + "每檔日": len(k) / len(L), nm + "準": k.hit.mean(), nm + "勝": k.win.mean(), nm + "r15": k.r15.mean(),
                          nm + "擋掉n": len(dr), nm + "擋掉準": dr.hit.mean() if len(dr) else np.nan, nm + "擋掉勝": dr.win.mean() if len(dr) else np.nan})
            out.append(d)
    T = pd.DataFrame(out); T.to_csv("out/gate.csv", index=False, encoding="utf-8-sig")
    pd.set_option("display.width", 300); print(T.round(2).to_string(index=False))
