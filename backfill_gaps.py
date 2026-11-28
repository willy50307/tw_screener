"""
補日K缺口：拿 taiex_k（加權指數）的交易日當基準，找出 prices 裡某個市場整天沒資料的日子再補抓。
  python backfill_gaps.py          ← 只列出缺哪些日子
  python backfill_gaps.py --fetch  ← 實際補抓
主要補到的：週六補班交易日（舊 backfill 只抓週一到週五）、上櫃 2007 下半年。
"""
import datetime as dt
import sys
import time

from data import _lock, connect, fetch_tpex, fetch_twse

START = {"上市": "2004-02-11", "上櫃": "2007-04-02"}
FETCH = {"上市": fetch_twse, "上櫃": fetch_tpex}


def gaps(con):
    tdays = [r[0] for r in con.execute("SELECT date FROM taiex_k ORDER BY date")]
    out = {}
    for m, start in START.items():
        have = {r[0] for r in con.execute("SELECT DISTINCT date FROM prices WHERE market=?", (m,))}
        out[m] = [d for d in tdays if d >= start and d not in have]
    return out


def main():
    con = connect()
    g = gaps(con)
    for m, ds in g.items():
        print(f"[{m}] 缺 {len(ds)} 個交易日：{ds[:5]}{' ...' if len(ds) > 5 else ''}", flush=True)
    if "--fetch" not in sys.argv:
        return
    for m, ds in g.items():
        for d in ds:
            day = dt.date.fromisoformat(d)
            for attempt in range(4):
                rows = FETCH[m](day)
                if rows is not None:
                    break
                time.sleep(30 * (attempt + 1))
            if rows is None:
                print(f"[{m}] {d} 抓取失敗", flush=True)
                continue
            rows = [r for r in rows if r[5] is not None]
            with _lock:
                con.executemany("INSERT OR REPLACE INTO prices VALUES(?,?,?,?,?,?,?,?,?)",
                                [(r[0], d, m, r[1], r[2] or r[5], r[3] or r[5], r[4] or r[5], r[5], r[6] or 0)
                                 for r in rows])
                con.execute("INSERT OR REPLACE INTO fetched VALUES(?,?,?)", (m, d, len(rows)))
                con.commit()
            print(f"[{m}] {d} {len(rows)} 檔", flush=True)
            time.sleep(3)


if __name__ == "__main__":
    main()
