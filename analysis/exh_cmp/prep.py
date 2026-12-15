"""當沖神器全部竭盡模式統一比較（12/15 willy）— 第一步：讀全部錄影 → cache/ticks.json
調參段 = 之前做模式時用的 99 檔日（analysis/weak_exh/cache/ticks.json 的 key）；驗證段 = 其他（模式都沒看過）。
篩選跟 weak_exh/prep.py 一樣：有昨收、09:05 前有成交、13:00 後還有成交、≥300 筆；13:30:05 以後切掉。"""
import os, sys, json, collections
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "daytrade_exhaust"))
from dt_engine import load_recordings
tune = set(json.load(open(os.path.join(HERE, "..", "weak_exh", "cache", "ticks.json"))))
d = load_recordings()
out, meta, skip = {}, {}, []
for (day, code), v in sorted(d.items()):
    tk = [t for t in v["ticks"] if t[0] % 86400 <= 13 * 3600 + 30 * 60 + 5]
    if not tk or not v["ref"]: skip.append((day, code, "noref")); continue
    a, b = tk[0][0] % 86400, tk[-1][0] % 86400
    if a > 9 * 3600 + 300 or b < 13 * 3600 or len(tk) < 300: skip.append((day, code, len(tk))); continue
    k = f"{day}_{code}"
    out[k] = {"name": v["name"], "ref": v["ref"], "ticks": [t[:5] for t in tk]}
    meta[k] = {"name": v["name"], "seg": "調參" if k in tune else "驗證", "n": len(tk)}
json.dump(out, open(os.path.join(HERE, "cache", "ticks.json"), "w"))
json.dump(meta, open(os.path.join(HERE, "cache", "meta.json"), "w", encoding="utf-8"), ensure_ascii=False)
c = collections.Counter((m["seg"], k[:8]) for k, m in meta.items())
print(len(out), "檔日"); print(sorted(c.items()))
print("調參段缺：", sorted(tune - set(out))[:10])
print("略過", len(skip), collections.Counter(s[0] for s in skip))
