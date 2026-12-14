"""台指期近月到價通知（獨立小程式，不改選股王）

價格來源：選股王本機 http://127.0.0.1:5288/api/fut/table（期交所 MIS，群益有連線時用群益報價蓋上去）；
選股王沒開時改直接問期交所 MIS（同一個來源，免登入）。日盤、夜盤都看。
向上或向下碰到目標價就跳窗＋響聲，然後結束。

用法：python tools/tx_alert.py 37180 [輪詢秒數，預設 2]
碰到的判定：成交價 = 目標價，或兩次輪詢之間跨過目標價，或盤中最高價／最低價新碰到目標價（輪詢空檔內碰到又回頭也抓得到）。
"""
import ctypes
import datetime as dt
import sys
import threading
import time
import winsound

import requests

LOCAL = "http://127.0.0.1:5288/api/fut/table"
MIS = "https://mis.taifex.com.tw/futures/api/getQuoteList"


def f(x):
    try:
        return float(str(x).replace(",", ""))
    except (TypeError, ValueError):
        return None


def from_local():
    r = requests.get(LOCAL, timeout=8).json()
    rows = [x for x in r.get("rows", []) if x["sym"].startswith("TXF") and x.get("near")]
    if not rows or not rows[0].get("z"):
        return None
    x = rows[0]
    return {"sym": x["sym"], "z": x["z"], "h": x["h"], "l": x["l"], "t": x.get("t"), "src": x.get("src", "mis") + "(選股王)"}


def from_mis():
    now = dt.datetime.now().time()
    sess = "1" if now >= dt.time(14, 50) or now < dt.time(8, 30) else "0"
    r = requests.post(MIS, json={"MarketType": sess, "SymbolType": "F", "KindID": "1", "CID": "TXF", "ExpireMonth": "",
                                 "RowSize": "全部", "PageNo": "", "SortColumn": "", "AscDesc": "A"}, timeout=10)
    lst = [x for x in r.json().get("RtData", {}).get("QuoteList", [])
           if x.get("SymbolID", "")[:3] == "TXF" and "/" not in x["SymbolID"] and f(x.get("CLastPrice"))]
    if not lst:
        return None
    x = lst[0]  # MIS 依到期月排序，第一個是近月
    return {"sym": x["SymbolID"][:-2], "z": f(x["CLastPrice"]), "h": f(x["CHighPrice"]), "l": f(x["CLowPrice"]),
            "t": x.get("CTime"), "src": "MIS直連"}


def quote():
    try:
        return from_local()
    except Exception:
        pass
    try:
        return from_mis()
    except Exception as e:
        print(dt.datetime.now().strftime("%H:%M:%S"), "抓不到報價：", e)
        return None


def alarm(msg):
    def beep():
        for _ in range(8):
            winsound.PlaySound("SystemExclamation", winsound.SND_ALIAS)
            winsound.Beep(1500, 400)
            time.sleep(0.3)
    threading.Thread(target=beep, daemon=True).start()
    # MB_ICONWARNING | MB_SYSTEMMODAL | MB_SETFOREGROUND | MB_TOPMOST
    ctypes.windll.user32.MessageBoxW(0, msg, "台指期到價通知", 0x30 | 0x1000 | 0x10000 | 0x40000)


def main():
    target = float(sys.argv[1]) if len(sys.argv) > 1 else 37180
    every = float(sys.argv[2]) if len(sys.argv) > 2 else 2
    print(f"監控台指期近月，目標 {target:g}（向上或向下碰到都通知），每 {every:g} 秒看一次。Ctrl+C 結束。")
    prev = None
    last_print = 0
    while True:
        q = quote()
        if q and q["z"]:
            hit = None
            if q["z"] == target:
                hit = "成交價剛好"
            elif prev and prev["sym"] == q["sym"]:
                new_sess = (q["h"] or 0) < (prev["h"] or 0) or (q["l"] or 9e9) > (prev["l"] or 9e9)
                if new_sess:   # 日夜盤換盤，高低重算：新盤的範圍包含目標價就算碰到
                    if q["l"] and q["h"] and q["l"] <= target <= q["h"]:
                        hit = "新盤高低涵蓋"
                elif (prev["z"] - target) * (q["z"] - target) < 0:
                    hit = "向上穿過" if q["z"] > target else "向下穿過"
                elif q["h"] and prev["h"] and q["h"] >= target > prev["h"]:
                    hit = "最高價向上碰到"
                elif q["l"] and prev["l"] and q["l"] <= target < prev["l"]:
                    hit = "最低價向下碰到"
            now = dt.datetime.now().strftime("%m/%d %H:%M:%S")
            if hit:
                msg = (f"台指期 {q['sym']} 碰到 {target:g}（{hit}）\n現價 {q['z']:g}　高 {q['h']:g}　低 {q['l']:g}\n"
                       f"{now}　來源 {q['src']}")
                print(msg)
                alarm(msg)
                return
            if time.time() - last_print > 60:
                print(f"{now} {q['sym']} 現價 {q['z']:g} 高 {q['h']:g} 低 {q['l']:g}  距目標 {q['z'] - target:+g}  [{q['src']}]")
                last_print = time.time()
            prev = q
        time.sleep(every)


if __name__ == "__main__":
    main()
