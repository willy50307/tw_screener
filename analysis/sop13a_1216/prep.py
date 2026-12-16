"""12/16 推13a × 台指期日盤 SOP：讀全部錄影 → cache/ticks.json（篩選同 exh_cmp/prep.py）"""
import os, sys, json, collections
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "daytrade_exhaust"))
from dt_engine import load_recordings
d = load_recordings(); out = {}; skip = collections.Counter()
for (day, code), v in sorted(d.items()):
    tk = [t for t in v["ticks"] if t[0] % 86400 <= 13 * 3600 + 30 * 60 + 5]
    if not tk or not v["ref"]: skip["noref"] += 1; continue
    a, b = tk[0][0] % 86400, tk[-1][0] % 86400
    if a > 9 * 3600 + 300 or b < 13 * 3600 or len(tk) < 300: skip["short"] += 1; continue
    out[f"{day}_{code}"] = {"name": v["name"], "ref": v["ref"], "ticks": [t[:5] for t in tk]}
json.dump(out, open(os.path.join(HERE, "cache", "ticks.json"), "w"))
print(len(out), sorted(collections.Counter(k[:8] for k in out).items()), dict(skip))
