"""全部錄影（含永豐歷史明細）每天一檔 → cache/tk/<day>.json：{day_code: {name, ref, ticks[[t,p,q,b,a]]}}；篩選同 sop13a_1216/prep.py"""
import os, sys, json, glob, collections
HERE = os.path.dirname(os.path.abspath(__file__)); REC = os.path.join(HERE, "..", "..", "data", "recordings")
days = sorted({os.path.basename(f)[:8] for f in glob.glob(os.path.join(REC, "*.jsonl"))})
for day in days:
    fo = os.path.join(HERE, "cache", "tk", day + ".json")
    if os.path.exists(fo) and day < "20261216": continue
    out = {}; seen = collections.defaultdict(set)
    for fn in sorted(glob.glob(os.path.join(REC, day + "*.jsonl"))):
        with open(fn, encoding="utf-8") as f:
            meta = json.loads(f.readline())
            for c in meta.get("codes", []):
                d = out.setdefault(c, {"name": meta.get("names", {}).get(c, ""), "ref": None, "ticks": []})
                d["ref"] = d["ref"] or (meta.get("ref") or {}).get(c)
                d["name"] = d["name"] or meta.get("names", {}).get(c, "")
            for line in f:
                if line.startswith('{"k":"b"') or line.startswith('{"k": "b"'): continue
                try: d = json.loads(line)
                except ValueError: continue
                k = d.get("k")
                if k == "t": ticks = [[d["t"], d["p"], d["q"], d["b"], d["a"], d.get("ms", 0)]]
                elif k == "h": ticks = d["ticks"]
                else: continue
                c = d["c"]; o = out.setdefault(c, {"name": "", "ref": None, "ticks": []}); s = seen[c]
                for t in ticks:
                    sig = (t[0], t[5] if len(t) > 5 else 0, t[1], t[2])
                    if sig in s: continue
                    s.add(sig); o["ticks"].append(list(t))
    res = {}; skip = collections.Counter()
    for c, v in out.items():
        tk = sorted((t for t in v["ticks"] if t[0] % 86400 <= 13 * 3600 + 30 * 60 + 5), key=lambda t: (t[0], t[5] if len(t) > 5 else 0))
        if not tk or not v["ref"]: skip["noref"] += 1; continue
        a, b = tk[0][0] % 86400, tk[-1][0] % 86400
        if a > 9 * 3600 + 300 or b < 13 * 3600 or len(tk) < 300: skip["short"] += 1; continue
        res[f"{day}_{c}"] = {"name": v["name"], "ref": v["ref"], "ticks": [t[:5] for t in tk]}
    json.dump(res, open(fo, "w"))
    print(day, len(res), dict(skip), flush=True)
