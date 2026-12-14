"""讀全部錄影（含 12/14）→ cache/ticks.pkl、cache/book.pkl。邏輯同 daytrade_exhaust/build_cache.py 與 exhaust_lamp/book_cache.py，只是存到這個資料夾。"""
import os, sys, glob, json, pickle, collections, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "daytrade_exhaust"))
from dt_engine import load_recordings, REC_DIR
d = load_recordings(); pickle.dump(d, open(os.path.join(HERE, "cache", "ticks.pkl"), "wb")); print("ticks", len(d), flush=True)
acc = collections.defaultdict(list)
for fn in sorted(glob.glob(os.path.join(REC_DIR, "*.jsonl"))):
    day = os.path.basename(fn)[:8]
    with open(fn, encoding="utf-8") as f:
        for line in f:
            if not (line.startswith('{"k":"b"') or line.startswith('{"k": "b"')): continue
            try: x = json.loads(line)
            except ValueError: continue
            b, a = (x.get("bid") or []), (x.get("ask") or [])
            b = (b + [[0, 0]] * 5)[:5]; a = (a + [[0, 0]] * 5)[:5]
            acc[(day, x["c"])].append((x["t"], [y[0] for y in b], [y[1] for y in b], [y[0] for y in a], [y[1] for y in a]))
out = {}
for k, v in acc.items():
    v.sort(key=lambda r: r[0])
    out[k] = tuple(np.array([r[i] for r in v], float) for i in range(5))
pickle.dump(out, open(os.path.join(HERE, "cache", "book.pkl"), "wb")); print("book", len(out))
