"""五檔快照 → cache/book.pkl：{(日,代號): (t, bp[N,5], bq[N,5], ap[N,5], aq[N,5])}"""
import glob, os, json, pickle, collections
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
REC = os.path.join(HERE, "..", "..", "data", "recordings")
acc = collections.defaultdict(list)
for fn in sorted(glob.glob(os.path.join(REC, "*.jsonl"))):
    day = os.path.basename(fn)[:8]
    with open(fn, encoding="utf-8") as f:
        for line in f:
            if not (line.startswith('{"k":"b"') or line.startswith('{"k": "b"')):
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            b, a = d.get("bid") or [], d.get("ask") or []
            if len(b) < 5 or len(a) < 5:
                b = (b + [[0, 0]] * 5)[:5]; a = (a + [[0, 0]] * 5)[:5]
            acc[(day, d["c"])].append((d["t"], [x[0] for x in b], [x[1] for x in b], [x[0] for x in a], [x[1] for x in a]))
    print(fn, len(acc), flush=True)
out = {}
for k, v in acc.items():
    v.sort(key=lambda r: r[0])
    out[k] = (np.array([r[0] for r in v]), np.array([r[1] for r in v], float), np.array([r[2] for r in v], float),
              np.array([r[3] for r in v], float), np.array([r[4] for r in v], float))
pickle.dump(out, open(os.path.join(HERE, "cache", "book.pkl"), "wb"))
print(len(out))
