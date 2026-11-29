"""專看「開盤往上拉、盤中 A 轉下來」（跟反過來的 V 轉）：拉上去的過程每一波外盤連次／連量怎麼變，頂部附近當沖神器出現什麼。
A 轉定義：日高 ≥ 開盤價 +2%，日高出現在 09:03 以後，之後跌到 日高 -2.5% 以下（V 轉反過來）。"""
import os, pickle
import numpy as np, pandas as pd
from dt_engine import slots5, dt_calc

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
CLOSE = 13 * 3600 + 30 * 60 + 5
hm = lambda s: "%02d:%02d:%02d" % (s % 86400 // 3600, s % 3600 // 60, s % 60)
data = pickle.load(open(os.path.join(HERE, "cache", "ticks.pkl"), "rb"))
names = {c: v["name"] for (d, c), v in data.items() if v["name"]}
cases, waves = [], []
for (day, code), v in sorted(data.items()):
    tk = [t for t in v["ticks"] if t[0] % 86400 <= CLOSE]
    if len(tk) < 1500 or tk[0][0] % 86400 > 9 * 3600 + 300 or tk[-1][0] % 86400 < 10.5 * 3600:
        continue
    sl = slots5(tk); ts = np.array([s[0] for s in sl]); px = np.array([s[4] for s in sl], float)
    runs = dt_calc(sl); op = px[0]
    for kind in ("A", "V"):
        sg = 1 if kind == "A" else -1
        k = int(np.argmax(px * sg)); ext = px[k]
        after = px[k:]
        rev = (ext - after.min()) / ext * 100 if kind == "A" else (after.max() - ext) / ext * 100
        push = (ext - op) / op * 100 * sg
        if push < 2 or rev < 2.5 or ts[k] % 86400 < 9 * 3600 + 180:
            continue
        tpk = ts[k]
        # 反轉到 -1% 的時間（A 轉確認）
        j1 = k + int(np.argmax((after <= ext * 0.99) if kind == "A" else (after >= ext * 1.01)))
        push_side, opp = ("o", "i") if kind == "A" else ("i", "o")
        pre = [r for r in runs if r.start < tpk and r.n >= 5]
        pw = [r for r in pre if r.side == push_side]
        last = [r for r in runs if r.side == push_side and r.start <= tpk and r.n >= 5]
        top_run = last[-1] if last else None
        post = [r for r in runs if r.start >= tpk - 60 and r.side == opp and r.n >= 5][:1]
        fo = post[0] if post else None
        c = dict(型=kind, day=day, code=code, name=names.get(code, ""), 開盤=op, 極值=ext, 極值時間=hm(tpk), 拉幅=round(push, 2), 回幅=round(rev, 2),
                 回1pct時間=hm(ts[j1]), 推升波數=len(pw))
        if top_run:
            c.update(頂段開始=hm(top_run.start), 頂段連次=top_run.n, 頂段連量=top_run.vol, 頂段第幾波=top_run.wave,
                     頂段量比上波=round(top_run.vsPrev, 2) if top_run.vsPrev else None, 頂段均量比=round(top_run.ratio or 0, 2),
                     頂段最大均量比=round(top_run.maxRatio or 0, 2), 頂段占比=round(top_run.share or 0, 2),
                     頂段量縮=round(top_run.shrink, 2) if top_run.shrink is not None else None,
                     頂段翻轉=hm(top_run.flip_t) if top_run.flip_t else "", 翻轉價=top_run.flip_p,
                     翻轉離極值pct=round(abs(top_run.flip_p - ext) / ext * 100, 2) if top_run.flip_p else None,
                     推升中最大連量=max(r.vol for r in pw) if pw else None,
                     頂段是最大量波=int(bool(pw) and top_run.vol >= max(r.vol for r in pw)))
        if fo:
            c.update(反向首段開始=hm(fo.start), 反向首段連次=fo.n, 反向首段連量=fo.vol,
                     反向量比頂段=round(fo.vol / top_run.vol, 2) if top_run and top_run.vol else None, 反向首段占比=round(fo.share or 0, 2))
        cases.append(c)
        for r in pw:
            waves.append(dict(型=kind, day=day, code=code, name=names.get(code, ""), 開始=hm(r.start), 結束=hm(r.t), 連次=r.n, 連量=r.vol,
                              第幾波=r.wave, 量比上波=round(r.vsPrev, 2) if r.vsPrev else None, 均量比=round(r.ratio or 0, 2),
                              占比=round(r.share or 0, 2), 價=f"{r.p0}→{r.p}", 是頂段=int(r is top_run)))
cs = pd.DataFrame(cases); wv = pd.DataFrame(waves)
cs.to_csv(os.path.join(OUT, "aturn_cases.csv"), index=False, encoding="utf-8-sig")
wv.to_csv(os.path.join(OUT, "aturn_push_waves.csv"), index=False, encoding="utf-8-sig")
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 40)
for k in ("A", "V"):
    d = cs[cs.型 == k]
    print("\n=====", k, len(d))
    print(d.drop(columns=["型"]).to_string())
    print(d[["頂段連次", "頂段連量", "頂段第幾波", "頂段量比上波", "頂段均量比", "頂段最大均量比", "頂段占比", "頂段量縮", "翻轉離極值pct", "反向首段連次", "反向量比頂段", "反向首段占比", "推升波數"]].describe().round(2).T[["count", "25%", "50%", "75%"]])
    print("頂段是推升中最大量那波：", d.頂段是最大量波.mean().round(2))
