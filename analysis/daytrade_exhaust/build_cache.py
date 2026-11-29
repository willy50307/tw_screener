"""讀全部錄影 → cache.pkl（{(日,代號): {name, ref, ticks}}），之後分析不用再讀 600MB"""
import pickle, time, os
from dt_engine import load_recordings
t0 = time.time()
d = load_recordings()
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache", "ticks.pkl")
os.makedirs(os.path.dirname(out), exist_ok=True)
pickle.dump(d, open(out, "wb"))
print(len(d), "stock-days", round(time.time() - t0), "s")
for k, v in sorted(d.items()):
    tk = v["ticks"]
    print(k, v["name"], len(tk), "%02d:%02d" % divmod(tk[0][0] % 86400 // 60, 60), "%02d:%02d" % divmod(tk[-1][0] % 86400 // 60, 60))
