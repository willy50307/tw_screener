"""穩懋(3105) 12/14 09:20~09:40：逐 30 秒看 價、量、外內盤、大單、五檔委買委賣總量，標出燈號時間"""
import json, pickle, numpy as np, pandas as pd
fn = "../../data/recordings/20261214_085714.jsonl"; C = "3105"
bk = []
for line in open(fn, encoding="utf-8"):
    if line.startswith('{"k":"b"') and f'"c":"{C}"' in line[:30]:
        d = json.loads(line); b, a = d["bid"], d["ask"]
        bk.append((d["t"], b[0][0] if b else 0, a[0][0] if a else 0, sum(x[1] for x in b), sum(x[1] for x in a), a[0][1] if a else 0, b[0][1] if b else 0))
B = pd.DataFrame(bk, columns=["t", "bid1", "ask1", "bidQ", "askQ", "ask1Q", "bid1Q"])
tk = pickle.load(open("cache/ticks.pkl", "rb"))["20261214_3105"]["ticks"]
T = pd.DataFrame(tk, columns=["t", "p", "q", "b", "a"])
T["side"] = np.where((T.a > 0) & (T.p >= T.a), "o", np.where((T.b > 0) & (T.p <= T.b), "i", "-"))
hm = lambda t: "%02d:%02d:%02d" % (t % 86400 // 3600, t % 3600 // 60, t % 60)
t0, t1 = 9 * 3600 + 18 * 60, 9 * 3600 + 42 * 60
rows = []
for s in range(t0, t1, 30):
    x = T[(T.t % 86400 >= s) & (T.t % 86400 < s + 30)]; bb = B[(B.t % 86400 >= s) & (B.t % 86400 < s + 30)]
    if not len(x): continue
    rows.append(dict(時間=hm(s), 開=x.p.iloc[0], 高=x.p.max(), 低=x.p.min(), 收=x.p.iloc[-1], 量=x.q.sum(), 外=x[x.side == "o"].q.sum(), 內=x[x.side == "i"].q.sum(),
                     外大單=x[(x.side == "o") & (x.q >= 20)].q.sum(), 內大單=x[(x.side == "i") & (x.q >= 20)].q.sum(), 最大筆=x.q.max(),
                     委買5檔=int(bb.bidQ.mean()) if len(bb) else None, 委賣5檔=int(bb.askQ.mean()) if len(bb) else None, 賣1量=int(bb.ask1Q.mean()) if len(bb) else None))
R = pd.DataFrame(rows); pd.set_option("display.width", 250); pd.set_option("display.max_rows", 100)
print(R.to_string(index=False))
L = json.load(open("cache/lamps_new.json", encoding="utf-8"))["20261214_3105"]["ev"]
for m in ("balpw", "balp", "bals", "balt", "bal"):
    print(m, [(e["kind"], e["side"], hm(e["t"]), e["p"]) for e in L[m] if t0 - 600 <= e["t"] % 86400 <= t1 + 1800])
