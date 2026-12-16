"""每檔第一根 1 分 K（09:00:00–09:00:59，開盤價=第一筆）紅黑 → cache/k1.pkl"""
import os, json, glob, pandas as pd
rows = []
for f in sorted(glob.glob("cache/tk/*.json")):
    for k, v in json.load(open(f, encoding="utf-8")).items():
        tk = [t for t in v["ticks"] if 9 * 3600 <= t[0] % 86400 < 9 * 3600 + 60]
        if not tk: continue
        o, c = tk[0][1], tk[-1][1]; hi = max(t[1] for t in tk); lo = min(t[1] for t in tk)
        rows.append(dict(key=k, k1o=o, k1c=c, k1=(c - o) / o * 100, k1gap=(o - v["ref"]) / v["ref"] * 100, k1rng=(hi - lo) / o * 100))
pd.DataFrame(rows).to_pickle("cache/k1.pkl"); print(len(rows))
