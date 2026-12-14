"""濾網變化：多頭定義（開盤價／均價線／兩者／任一）、只擋逆勢賣盤（不擋買盤）、換邊門檻 2~3%"""
from gate import *
def run2(mode, bull_def, block, X=None):
    rows = []
    for key in L:
        D = DAYS[key]; ev = sorted([e for e in L[key]["ev"][mode] if e["kind"] in ("weak", "exh")], key=lambda e: e["t"])
        lastside = prevkept = None
        for e in ev:
            d = info(key, e["side"], e["t"]); keep = True; j = np.searchsorted(D.ts, e["t"] + 5, side="right") - 1
            up = {"open": d["p"] > d["open"], "vwap": d["p"] > d["vwap"], "both": d["p"] > d["open"] and d["p"] > d["vwap"], "none": False}[bull_def]
            dn = {"open": d["p"] < d["open"], "vwap": d["p"] < d["vwap"], "both": d["p"] < d["open"] and d["p"] < d["vwap"], "none": False}[bull_def]
            if up and e["side"] == "i": keep = False
            if dn and e["side"] == "o" and block == "both": keep = False
            if keep and X and lastside and e["side"] != lastside:
                j0 = np.searchsorted(D.ts, prevkept + 5, side="right") - 1
                moved = (D.hw[j0:j + 1].max() - d["p"]) / D.ref * 100 if e["side"] == "i" else (d["p"] - D.lw[j0:j + 1].min()) / D.ref * 100
                if moved < X: keep = False
            if keep: lastside = e["side"]; prevkept = e["t"]
            rows.append(dict(key=key, side=e["side"], keep=keep, **d))
    return pd.DataFrame(rows)
out = []
for mode in ("balt", "bals", "balpw", "strictt"):
    for bd, blk, X in [("none", "both", None), ("open", "both", None), ("open", "sell", None), ("vwap", "both", None), ("vwap", "sell", None), ("both", "sell", None),
                       ("none", "both", 2.0), ("none", "both", 3.0), ("open", "sell", 2.0)]:
        R = run2(mode, bd, blk, X); K = R[R.keep]
        sw = K.groupby("key").side.apply(lambda s: (s != s.shift()).sum() - 1).mean()
        d = dict(模式=mode, 多頭=bd, 擋=blk, 換邊門檻=X, 換邊每檔日=sw)
        for s, nm in (("o", "買"), ("i", "賣")):
            k = K[K.side == s]; dr = R[(R.side == s) & ~R.keep]
            d.update({nm + "每檔日": len(k) / len(L), nm + "準": k.hit.mean(), nm + "勝": k.win.mean(), nm + "擋n": len(dr), nm + "擋掉準": dr.hit.mean() if len(dr) else np.nan, nm + "擋掉勝": dr.win.mean() if len(dr) else np.nan})
        out.append(d)
T = pd.DataFrame(out); T.to_csv("out/gate2.csv", index=False, encoding="utf-8-sig")
pd.set_option("display.width", 300); print(T.round(2).to_string(index=False))
