"""補分點前 15（MoneyDJ zco，單日）：熱度 ≥2 的檔日，2025/7~今天（清單 cache/br_need.csv，由研究腳本產生）
存 cache/br_hot.pkl（可中斷續抓）。不寫進 stocks.db。"""
import os, sys, time
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", ".."))
sys.stdout.reconfigure(encoding="utf-8")
import broker
SH, NS = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) > 2 else (0, 1)   # 分片：第 SH 片 / 共 NS 片
OUT = os.path.join(HERE, "cache", f"br_hot_{SH}.pkl" if NS > 1 else "br_hot.pkl")
need = pd.read_csv(os.path.join(HERE, "cache", "br_need.csv"), dtype={"code": str})
old = pd.read_pickle(OUT) if os.path.exists(OUT) else pd.DataFrame(columns=["code", "date"])
done = set(zip(old.code, old.date))
todo = [(c, d) for i, (c, d) in enumerate(zip(need.code, need.date)) if i % NS == SH and (c, d) not in done]
print("todo", len(todo), "done", len(done), flush=True)
rows, t0 = [], time.time()
def flush():
    global old, rows
    if rows:
        old = pd.concat([old, pd.DataFrame(rows)], ignore_index=True); old.to_pickle(OUT); rows = []
for i, (c, d) in enumerate(todo):
    h = broker._get("/z/zc/zco/zco.djhtm", {"a": c, "e": d, "f": d})
    _, rr = broker._parse_stock(h or "")
    for r in rr:
        rows.append(dict(code=c, date=d, side=r["side"], rank=r["rank"], bid=r["bid"], branch=r["branch"], buy=r["buy"], sell=r["sell"]))
    if not rr:
        rows.append(dict(code=c, date=d, side="X", rank=0, bid="", branch="", buy=0, sell=0))
    if i % 200 == 199:
        flush(); print(i + 1, len(todo), f"{(time.time() - t0) / (i + 1):.2f}s/筆", flush=True)
    time.sleep(0.15)
flush(); print("done", len(old))
