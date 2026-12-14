"""分級轉弱／竭盡重新設計（12/14 willy）— 第一步：讀全部錄影（含 12/14）→ cache/ticks.json（給 node 跑 daytrade.js）
只留：有昨收、09:05 前有成交、13:00 後還有成交的檔日；13:30:05 以後的逐筆切掉。"""
import os, sys, json, pickle
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "daytrade_exhaust"))
from dt_engine import load_recordings
d = load_recordings()
out, skip = {}, []
for (day, code), v in sorted(d.items()):
    tk = [t for t in v["ticks"] if t[0] % 86400 <= 13 * 3600 + 30 * 60 + 5]
    if not tk or not v["ref"]: skip.append((day, code, "noref")); continue
    a, b = tk[0][0] % 86400, tk[-1][0] % 86400
    if a > 9 * 3600 + 300 or b < 13 * 3600 or len(tk) < 300: skip.append((day, code, len(tk))); continue
    out[f"{day}_{code}"] = {"name": v["name"], "ref": v["ref"], "ticks": [t[:5] for t in tk]}
json.dump(out, open(os.path.join(HERE, "cache", "ticks.json"), "w"))
pickle.dump(out, open(os.path.join(HERE, "cache", "ticks.pkl"), "wb"))
import collections
print(len(out), "檔日", dict(collections.Counter(k[:8] for k in out)))
print("略過", len(skip), skip[:10])
