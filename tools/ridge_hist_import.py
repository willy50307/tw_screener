"""朋友的 RIDGE 歷史明細 zip（永豐 Shioaji api.ticks，ticks/<日期>/<股號>.csv）→ 錄影重播檔。

用法：python tools/ridge_hist_import.py RIDGE_歷史明細_2026-05-04_2026-11-13.zip [--force]
輸出 data/recordings/<日期>_hist_<代號>.jsonl，族群「歷史明細」，跟 ridge_import.py（0050 即時錄影）同格式。
只讀 zip 裡的 csv 文字，不解壓、不執行任何東西。
- 只留盤中 09:00~13:35（secs 32400~48900），14:30 盤後定價丟掉。
- 沒抓完的檔不轉：盤中量 < DB prices 當日量的 90%（DB 沒資料就看 coverage 第一筆 ≤ 09:05、最後一筆 ≥ 13:28）。
- 內外盤用永豐 tick_type：外盤把賣價設成成交價、內盤把買價設成成交價，另一邊用附的最佳一檔。
- 只有最佳一檔，沒有五檔：每秒最佳一檔有變就寫一筆 k=b（只有一檔），重播的五檔只會顯示第一檔。
- 已經有同名檔（例如之前匯入過）就跳過，--force 才覆蓋。"""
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

GROUP = "歷史明細"
MIN_RATIO = 0.9


def day_info(con, code, day):
    r = con.execute("select close, name from prices where code=? and date<? order by date desc limit 1", (code, day)).fetchone()
    v = con.execute("select volume from prices where code=? and date=?", (code, day)).fetchone()
    return (r[0] if r else None), (r[1] if r else ""), (v[0] / 1000 if v and v[0] else None)


def convert(zpath, con, force=False):
    z = zipfile.ZipFile(zpath)
    names = [n for n in z.namelist() if re.match(r"ticks/\d{4}-\d{2}-\d{2}/\w+\.csv$", n)]
    cov = {}
    cn = next((n for n in z.namelist() if n.endswith("coverage.csv")), None)
    if cn:
        for r in csv.DictReader(io.StringIO(z.read(cn).decode("utf-8-sig"))):
            cov[(r["date"], r["code"])] = (float(r["first_secs"]), float(r["last_secs"]))
    order = {}   # 日期 -> 代號順序
    for n in sorted(names):
        day, code = re.match(r"ticks/(\d{4}-\d{2}-\d{2})/(\w+)\.csv$", n).groups()
        order.setdefault(day, []).append(code)
    stat = {"ok": [], "skip_partial": [], "skip_exists": [], "empty": []}
    for n in sorted(names):
        day, code = re.match(r"ticks/(\d{4}-\d{2}-\d{2})/(\w+)\.csv$", n).groups()
        path = os.path.join(capital.REC_DIR, day.replace("-", "") + "_hist_" + code + ".jsonl")
        if os.path.exists(path) and not force:
            stat["skip_exists"].append((day, code))
            continue
        rows = []
        for r in csv.DictReader(io.StringIO(z.read(n).decode("utf-8-sig"))):
            s = float(r["secs"])
            if 32400 <= s < 48900:
                rows.append((s, float(r["close"]), int(float(r["volume"])), float(r["bid_price"] or 0), int(float(r["bid_volume"] or 0)),
                             float(r["ask_price"] or 0), int(float(r["ask_volume"] or 0)), int(float(r["tick_type"] or 0))))
        if not rows:
            stat["empty"].append((day, code))
            continue
        ref, name, dbvol = day_info(con, code, day)
        vol = sum(r[2] for r in rows)
        if dbvol:
            ok = vol >= dbvol * MIN_RATIO
        else:
            f, l = cov.get((day, code), (rows[0][0], rows[-1][0]))
            ok = f <= 32700 and l >= 48480
        if not ok:
            stat["skip_partial"].append((day, code, round(vol / dbvol, 2) if dbvol else None))
            continue
        d0 = int((dt.datetime.strptime(day, "%Y-%m-%d") - dt.datetime(1970, 1, 1)).total_seconds())
        ev, lastbk = [], {}
        for s, p, q, bp, bq, ap, aq, side in rows:
            b, a = bp, ap
            if side == 1:
                a = p
                b = b if 0 < b < p else 0
            elif side == 2:
                b = p
                a = a if a > p else 0
            else:
                b = b if 0 < b < p else 0
                a = a if a > p else 0
            ev.append({"k": "t", "c": code, "t": d0 + int(s), "ms": int(s % 1 * 1000), "p": p, "q": q, "b": b, "a": a})
            if bp > 0 or ap > 0:
                lastbk[int(s)] = (bp, bq, ap, aq)   # 一秒留最後一筆
        prev = None
        for sec in sorted(lastbk):
            bk = lastbk[sec]
            if bk == prev:
                continue
            prev = bk
            bp, bq, ap, aq = bk
            ev.append({"k": "b", "c": code, "t": d0 + sec, "bid": [[bp, bq]] if bp > 0 else [], "ask": [[ap, aq]] if ap > 0 else []})
        ev.sort(key=lambda e: (e["t"], e["k"] == "t"))
        with open(path, "w", encoding="utf-8") as f:
            f.write(json.dumps({"k": "meta", "codes": [code], "slots": [code], "names": {code: name}, "ref": {code: ref},
                                "t": d0 + 32340, "hist": True, "src": "RIDGE_hist", "groups": {GROUP: order[day].index(code)}},
                               ensure_ascii=False) + "\n")
            for e in ev:
                f.write(json.dumps(e, ensure_ascii=False, separators=(",", ":")) + "\n")
        stat["ok"].append((day, code))
    return stat


if __name__ == "__main__":
    con = connect()
    os.makedirs(capital.REC_DIR, exist_ok=True)
    force = "--force" in sys.argv
    for zp in [a for a in sys.argv[1:] if a != "--force"]:
        st = convert(zp, con, force)
        days = {}
        for d, c in st["ok"]:
            days[d] = days.get(d, 0) + 1
        part = {}
        for d, c, r in st["skip_partial"]:
            part.setdefault(d, []).append(f"{c}({r})")
        for d in sorted(set(days) | set(part)):
            print(d, "轉", days.get(d, 0), "檔", ("；沒抓完跳過 " + " ".join(part[d])) if d in part else "", flush=True)
        print("合計 轉", len(st["ok"]), "／沒抓完", len(st["skip_partial"]), "／已存在", len(st["skip_exists"]), "／盤中沒成交", len(st["empty"]))
