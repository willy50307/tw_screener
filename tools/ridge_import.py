"""朋友的 RIDGE 錄影檔（永豐 Shioaji 錄的 zip）→ 錄影重播檔。

用法：python tools/ridge_import.py RIDGE_股票_2026-12-11.zip [更多 zip…]
只轉 tw50/（0050 成分股，有逐筆＋五檔）；books/ 只有五檔沒有逐筆、preopen/ 只有盤前試撮，燈號算不出來，不轉。
輸出 data/recordings/<日期>_hist_<代號>.jsonl，族群「歷史資料」。只讀 zip 裡的 jsonl/csv 文字，不解壓、不執行任何東西。
- 試撮（08:30~09:00）丟掉；時間 = 當天 0 點起算秒數 → 跟群益一樣「台北時間當作 UTC」的秒數。
- 內外盤用永豐的旗標：外盤把賣價設成成交價、內盤把買價設成成交價（另一邊用當時五檔），選股王的外內盤判斷就會一樣。
- 五檔一秒只留最後一筆（原檔一天幾萬行，重播看不出差別）。
- 昨收用 DB prices 前一個交易日收盤。"""
import csv
import datetime as dt
import io
import json
import os
import re
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import capital   # noqa: E402
from data import connect   # noqa: E402

GROUP = "歷史資料"


def prev_close(con, code, day):
    r = con.execute("select close, name from prices where code=? and date<? order by date desc limit 1", (code, day)).fetchone()
    return (r[0], r[1]) if r else (None, None)


def convert(zpath, con):
    z = zipfile.ZipFile(zpath)
    names = z.namelist()
    lst = next((n for n in names if n.endswith("tw50_list.csv")), None)
    cname = {}
    if lst:
        for row in csv.DictReader(io.StringIO(z.read(lst).decode("utf-8-sig"))):
            cname[str(row.get("code", "")).strip()] = (row.get("name") or "").strip()
    ticks = sorted(n for n in names if re.match(r"tw50/\d{4}-\d{2}-\d{2}_\w+_tick\.jsonl$", n))
    order = [c for c in cname] or []
    out = 0
    for n in ticks:
        day, code = re.match(r"tw50/(\d{4}-\d{2}-\d{2})_(\w+)_tick\.jsonl$", n).groups()
        d0 = int((dt.datetime.strptime(day, "%Y-%m-%d") - dt.datetime(1970, 1, 1)).total_seconds())
        tk = [json.loads(x) for x in z.read(n).decode("utf-8").splitlines() if x.strip()]
        tk = [r for r in tk if not r[5] and 32400 <= r[0] <= 48700]
        if not tk:
            continue
        bn = n.replace("_tick.jsonl", "_book.jsonl")
        books = []
        if bn in names:
            last = {}
            for x in z.read(bn).decode("utf-8").splitlines():
                if not x.strip():
                    continue
                r = json.loads(x)
                if len(r) > 3 and r[3]:
                    continue
                last[int(r[0])] = r   # 一秒留最後一筆
            books = [last[k] for k in sorted(last)]
        ref, dbname = prev_close(con, code, day)
        name = cname.get(code) or dbname or ""
        ev, bi, bid, ask = [], 0, 0.0, 0.0
        for r in tk:
            while bi < len(books) and books[bi][0] <= r[0]:
                b = books[bi]
                bid = next((p for p, q in b[1] if p > 0), 0.0) if b[1] else 0.0
                ask = next((p for p, q in b[2] if p > 0), 0.0) if b[2] else 0.0
                bi += 1
            p, q, side = r[1], r[2], r[4]
            b, a = bid, ask
            if side == 1:
                a = p
                b = b if 0 < b < p else 0
            elif side == 2:
                b = p
                a = a if a > p else 0
            else:
                b = b if 0 < b < p else 0
                a = a if a > p else 0
            ev.append({"k": "t", "c": code, "t": d0 + int(r[0]), "ms": int(r[0] % 1 * 1000), "p": p, "q": q, "b": b, "a": a})
        for b in books:
            if 32400 - 60 <= b[0] <= 48700:
                ev.append({"k": "b", "c": code, "t": d0 + int(b[0]), "bid": [[p, q] for p, q in b[1]][:5], "ask": [[p, q] for p, q in b[2]][:5]})
        ev.sort(key=lambda e: (e["t"], e["k"] == "t"))
        gi = order.index(code) if code in order else len(order)
        path = os.path.join(capital.REC_DIR, day.replace("-", "") + "_hist_" + code + ".jsonl")
        with open(path, "w", encoding="utf-8") as f:
            f.write(json.dumps({"k": "meta", "codes": [code], "slots": [code], "names": {code: name}, "ref": {code: ref},
                                "t": d0 + 32340, "hist": True, "src": "RIDGE", "groups": {GROUP: gi}}, ensure_ascii=False) + "\n")
            for e in ev:
                f.write(json.dumps(e, ensure_ascii=False, separators=(",", ":")) + "\n")
        out += 1
    return out


if __name__ == "__main__":
    con = connect()
    os.makedirs(capital.REC_DIR, exist_ok=True)
    for zp in sys.argv[1:]:
        print(os.path.basename(zp), convert(zp, con), "檔", flush=True)
