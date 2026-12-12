"""每檔每天主力進出前 15（MoneyDJ），2026-08-20 ~ 2026-12-11 → cache/br_<code>.pkl"""
import sys, os, sqlite3, time
import pandas as pd
BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BASE, "..", "..")); sys.path.insert(0, BASE)
import broker
from universe import CODES
con = sqlite3.connect(os.path.join(BASE, "..", "..", "data", "stocks.db"))
days = [r[0] for r in con.execute("select distinct date from prices where code='2330' and date between '2026-08-20' and '2026-12-11' order by date")]
for c in CODES:
    f = os.path.join(BASE, "cache", f"br_{c}.pkl")
    old = pd.read_pickle(f) if os.path.exists(f) else pd.DataFrame()
    have = set(old.date) if len(old) else set()
    rows = []
    for d in days:
        if d in have: continue
        h = broker._get("/z/zc/zco/zco.djhtm", {"a": c, "e": d, "f": d})
        _, rr = broker._parse_stock(h or "")
        for r in rr:
            rows.append(dict(date=d, side=r["side"], rank=r["rank"], bid=r["bid"], branch=r["branch"], buy=r["buy"], sell=r["sell"]))
        if not rr: rows.append(dict(date=d, side="X", rank=0, bid="", branch="", buy=0, sell=0))
    df = pd.concat([old, pd.DataFrame(rows)], ignore_index=True)
    df.to_pickle(f); print(c, len(df), flush=True)
