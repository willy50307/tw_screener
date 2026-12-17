"""永豐 Shioaji 補抓過去的逐筆 → 錄影重播檔（data/recordings/<日期>_backfill_<代號>.jsonl，格式同 backfill_ticks.py）。
名單 = 設定裡的每日補抓族群（bf_groups）。從指定日期往回抓到 2025-04-01，已經有的檔案跳過（可以隨時中斷、重跑接著抓）。
- 只收報價，不下單。金鑰從 data/settings.json 讀，不印出。
- 盤中（平日 08:30~13:45）不抓：永豐盤中 ticks 只能查 10 次，留給選股王。
- 每天流量 500MB（08:00 歸零）：剩不到 RESERVE 就結束；選股王每天群益補抓跑完後會再叫一次，接著抓。
- 今天的：等選股王的群益每日補抓（13:35）跑完，群益抓不到的才用永豐補。
- 內外盤用永豐的 tick_type（跟 sinopac.py 一樣的換算）。

用法：pythonw tools/sj_backfill.py [從哪天往回，預設 2026-12-14]
log：data/CapitalLog/backfill/sj_backfill.log"""
import datetime as dt
import json
import os
import sqlite3
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import settings  # noqa: E402

FIRST = "2025-04-01"          # 補抓最早到這天（永豐歷史逐筆最早 2020-03-02）
RESERVE = 25 * 1024 * 1024    # 流量留 25MB 給選股王盤中用
REC_DIR = os.path.join(settings.BASE, "data", "recordings")
LOG = os.path.join(settings.BASE, "data", "CapitalLog", "backfill", "sj_backfill.log")
GROUPS = {}
_lockf = None


def log(*a):
    s = dt.datetime.now().strftime("%m/%d %H:%M:%S ") + " ".join(str(x) for x in a)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(s + "\n")


def parse(text):
    codes = []
    for line in (text or "").splitlines():
        g, _, cs = line.rpartition("=")
        g = g.strip() or "補抓"
        for c in cs.replace("，", ",").replace("、", ",").split(","):
            c = c.strip()
            if c:
                codes.append(c)
                GROUPS.setdefault(c, {}).setdefault(g, len([1 for v in GROUPS.values() if g in v]))
    return list(dict.fromkeys(codes))


def days(start):
    con = sqlite3.connect(os.path.join(settings.BASE, "data", "stocks.db"))
    return [d for d, in con.execute("SELECT DISTINCT date FROM prices WHERE code='2330' AND date BETWEEN ? AND ? ORDER BY date DESC",
                                    (FIRST, start))]


def prev_close(code, date):
    con = sqlite3.connect(os.path.join(settings.BASE, "data", "stocks.db"))
    r = con.execute("SELECT close, name FROM prices WHERE code=? AND date<? ORDER BY date DESC LIMIT 1", (code, date)).fetchone()
    return r or (None, "")


def tick_tuple(sec, ms, p, q, tt, bid, ask):   # 同 sinopac._ticktuple：讓 p>=賣價=外盤、p<=買價=內盤 照永豐旗標
    if tt == 1:
        a, b = p, (bid if 0 < bid < p else 0)
    elif tt == 2:
        b, a = p, (ask if ask > p else 0)
    else:
        b = a = 0
    return (sec, p, q, b, a, ms)


def save(code, date, r, name, ref):
    ticks = []
    for i, x in enumerate(r.ts):
        x = int(x)
        ticks.append(tick_tuple(x // 10**9, x // 10**6 % 1000, float(r.close[i]), int(r.volume[i]), int(r.tick_type[i]),
                                float(r.bid_price[i]), float(r.ask_price[i])))
    if ticks and ticks[0][0] % 86400 < 6 * 3600:   # 萬一是真正 UTC：轉成「台北時間當 UTC」
        ticks = [(t[0] + 28800,) + t[1:] for t in ticks]
    ticks.sort()
    d = dt.datetime.strptime(date, "%Y-%m-%d")
    t0 = int((d.replace(hour=8, minute=59) - dt.datetime(1970, 1, 1)).total_seconds())
    path = os.path.join(REC_DIR, d.strftime("%Y%m%d") + "_backfill_" + code + ".jsonl")
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(json.dumps({"k": "meta", "codes": [code], "slots": [code], "names": {code: name}, "ref": {code: ref}, "t": t0,
                            "backfill": True, "src": "sinopac", "groups": GROUPS.get(code, {})}, ensure_ascii=False) + "\n")
        for t in ticks:
            f.write(json.dumps({"k": "t", "c": code, "t": t[0], "ms": t[5], "p": t[1], "q": t[2], "b": t[3], "a": t[4]},
                               separators=(",", ":")) + "\n")
    os.replace(tmp, path)
    return len(ticks)


def market_hours():
    n = dt.datetime.now()
    return n.weekday() < 5 and "08:30" <= n.strftime("%H:%M") < "13:45"


def wait_until_ok():
    while market_hours():
        time.sleep(60)


def wait_capital_bf():
    """選股王的群益每日補抓（13:35）還沒跑完就等：當天的先讓群益抓，群益抓不到的永豐再補"""
    import urllib.request
    p = settings.load()
    if not p.get("bf_on", True):
        return
    bt = p.get("bf_time") or "13:35"
    while True:
        try:
            with urllib.request.urlopen("http://127.0.0.1:5288/api/rt/bf", timeout=5) as r:
                running = json.loads(r.read()).get("running")
        except Exception:
            return   # 選股王沒開：不等
        late = (dt.datetime.now() - dt.timedelta(minutes=5)).strftime("%H:%M") >= bt
        if late and not running:
            return
        time.sleep(30)


def login():
    import shioaji as sj
    p = settings.load()
    api = sj.Shioaji(simulation=False)
    api.login(api_key=p["sinopac_api_key"], secret_key=p["sinopac_secret"], subscribe_trade=False)
    return api


def remaining(api):
    try:
        u = api.usage()
        return int(u.limit_bytes) - int(u.bytes)
    except Exception:
        return None


def main():
    start = next((a for a in sys.argv[1:] if not a.startswith("--")), dt.date.today().isoformat())
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    codes = parse(settings.load().get("bf_groups"))
    con = sqlite3.connect(os.path.join(settings.BASE, "data", "stocks.db"))
    traded = set(con.execute("SELECT code, date FROM prices WHERE date BETWEEN ? AND ? AND volume > 0", (FIRST, start)))   # 那天有成交才抓（還沒上市的不浪費次數）
    todo = [(d, c) for d in days(start) for c in codes if (c, d) in traded]
    now = dt.datetime.now()
    today = now.strftime("%Y-%m-%d")
    if now.weekday() < 5 and now.strftime("%H:%M") >= "08:30" and start >= today and not any(d == today for d, _ in todo):   # 今天：群益每日補抓先抓，抓不到的才由永豐補
        todo = [(today, c) for c in codes] + todo
    todo = [(d, c) for d, c in todo if not os.path.exists(os.path.join(REC_DIR, d.replace("-", "") + "_backfill_" + c + ".jsonl"))]
    if "--dry" in sys.argv:
        print(len(codes), "檔", len(days(start)), "天", len(todo), "檔次", todo[:3], todo[-2:])
        return
    import msvcrt   # 只能跑一個（選股王每天會叫一次；已經在跑就直接結束）
    global _lockf
    _lockf = open(LOG + ".lock", "a+")
    try:
        msvcrt.locking(_lockf.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        return
    log(f"開始：{len(codes)} 檔，從 {start} 往回，待抓 {len(todo)} 檔次")
    i = 0
    while i < len(todo):
        wait_until_ok()
        try:
            api = login()
        except Exception as e:
            log("登入失敗", type(e).__name__, "；10 分鐘後再試")
            time.sleep(600)
            continue
        empty, day_n, cur = 0, 0, None
        try:
            while i < len(todo):
                if market_hours():
                    log("進入盤中，暫停")
                    break
                rem = remaining(api)
                if rem is not None and rem < RESERVE:
                    log(f"今天流量用完（剩 {rem // 1048576} MB），抓到 {todo[i - 1][0] if i else start}；明天群益補抓完後選股王會再叫我")
                    return
                d, c = todo[i]
                if d == dt.date.today().isoformat() and cur != d:
                    wait_capital_bf()
                    if os.path.exists(os.path.join(REC_DIR, d.replace("-", "") + "_backfill_" + c + ".jsonl")):
                        i += 1   # 群益剛補好了
                        continue
                if d == dt.date.today().isoformat() and os.path.exists(os.path.join(REC_DIR, d.replace("-", "") + "_backfill_" + c + ".jsonl")):
                    i += 1
                    continue
                if d != cur:
                    if cur:
                        log(f"{cur} 完成，{day_n} 筆；流量剩 {(rem or 0) // 1048576} MB")
                    cur, day_n = d, 0
                t = time.time()
                r = api.ticks(contract=api.contracts.get(c), date=d) if api.contracts.get(c) is not None else None
                n = len(getattr(r, "ts", []) or []) if r is not None else 0
                if n:
                    ref, name = prev_close(c, d)
                    day_n += save(c, d, r, name, ref)
                    empty = 0
                else:
                    empty += 1
                    if empty >= 30:   # 連續 30 檔都空：可能流量爆了或被擋，先停一下
                        log(f"連續 30 檔沒資料（{d}），流量剩 {rem}；1 小時後再試")
                        i -= 29
                        time.sleep(3600)
                        break
                i += 1
                time.sleep(max(0, 0.25 - (time.time() - t)))   # 一秒最多 4 次（上限 10 秒 50 次）
        except Exception as e:
            log("錯誤", type(e).__name__, str(e)[:150], "；1 分鐘後重登")
            time.sleep(60)
        finally:
            try:
                api.logout()
            except Exception:
                pass
    log("全部抓完")


if __name__ == "__main__":
    main()
