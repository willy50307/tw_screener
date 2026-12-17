"""當沖神器「買盤竭盡」燈號推播到 Discord（2026-12-17 willy：白天不在電腦前，選股王開著就推到手機）

- 燈號在後端算：開一個 node 子程序跑 static/daytrade.js 原本那套 dtCalc（tools/dt_worker.js），跟網頁同一份程式，
  所以不用開著即時報價頁，只要選股王開著、群益 API 連線中就會推。
- 看哪幾檔：即時報價 › 四格看盤填的那些代號（settings 的 rt_board），有群益逐筆的才算（群益逐筆最多 8 檔固定訂）。
  選股王剛打開、還沒開過四格看盤時，這裡會自己幫忙訂前 8 檔。
- 每 5 秒（一格走完）算一次；同一檔同一模式冷卻 dc_cool 分鐘。
- webhook 網址只存在 data/settings.json（已在 .gitignore），不寫進 log、不傳到網頁。
"""
import calendar
import datetime as dt
import json
import os
import subprocess
import threading
import time
import traceback

import requests

import capital
import settings

WORKER = os.path.join(settings.BASE, "tools", "dt_worker.js")
LOG = os.path.join(settings.BASE, "data", "dcnotify.log")

_proc = None
_plock = threading.Lock()
_seen = {}      # (code, mode) -> set(事件 t)：算過的事件；第一次算到的（打開前就亮過的）不推
_last = {}      # (code, mode) -> 上次推播時間（time.time()）
_day = None
status = {"msg": "還沒開始", "sent": 0, "last": None, "codes": []}


def _log(msg):
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(dt.datetime.now().strftime("%m/%d %H:%M:%S ") + msg + "\n")
    except Exception:
        pass


def _call(req):
    """丟一筆給 node 子程序，等一行回來；子程序掛了就重開"""
    global _proc
    with _plock:
        for _ in range(2):
            if _proc is None or _proc.poll() is not None:
                _proc = subprocess.Popen(["node", WORKER], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                         text=True, encoding="utf-8", cwd=settings.BASE,
                                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            try:
                _proc.stdin.write(json.dumps(req) + "\n")
                _proc.stdin.flush()
                line = _proc.stdout.readline()
                if line:
                    return json.loads(line)
            except Exception:
                pass
            try:
                _proc.kill()
            except Exception:
                pass
            _proc = None
    raise RuntimeError("node 子程序沒有回應（有安裝 Node.js 嗎？）")


def modes():
    """[[key, 名稱], ...]：設定頁勾選用"""
    return _call({"id": 0, "cmd": "modes"}).get("modes", [])


def send(url, text):
    """送一則訊息到 Discord webhook；回傳 (成功?, 說明)"""
    if not url or not url.startswith("https://discord.com/api/webhooks/") and not url.startswith("https://discordapp.com/api/webhooks/"):
        return False, "webhook 網址不對（要 https://discord.com/api/webhooks/ 開頭）"
    try:
        r = requests.post(url, json={"content": text[:1900]}, timeout=10)
        if r.status_code == 429:   # 被限速：等它說的秒數再送一次
            time.sleep(min(5, float((r.json() or {}).get("retry_after", 1))))
            r = requests.post(url, json={"content": text[:1900]}, timeout=10)
        if r.status_code in (200, 204):
            return True, "已送出"
        return False, f"Discord 回 {r.status_code}"
    except Exception as e:
        return False, f"送不出去：{type(e).__name__}"


def _tx_block():
    """台指期濾網：日盤站上開盤價、或離今天低點拉超過 2% → 回傳原因（不推）；抓不到資料就不擋"""
    try:
        import futures
        d = (futures.tx_day_live() or {}).get("day")
        if not d:
            return None
        _, o, h, l, c, _v = d
        if c > o:
            return f"台指 {c:.0f} 站上開盤 {o:.0f}"
        if l and (c - l) / l * 100 > 2:
            return f"台指離低點 {l:.0f} 拉了 {(c - l) / l * 100:.1f}%"
    except Exception:
        return None
    return None


name_of = None   # app.py 啟動時塞進來：codes -> {code: 名稱}（engine.names → 群益商品名）


def _names(codes):
    try:
        if name_of:
            return name_of(codes)
    except Exception:
        pass
    return {c: capital._names.get(c, "") for c in codes}


def _fmt(code, name, mode_name, e, ref):
    hm = time.strftime("%H:%M:%S", time.gmtime(e["t"]))
    side = "買盤竭盡" if e["side"] == "o" else "賣盤竭盡"
    pct = f"（{(e['p'] - ref) / ref * 100:+.2f}%）" if ref else ""
    dot = "🔴" if e["side"] == "o" else "🟢"
    return f"{dot} **{name}({code})** {side}［{mode_name}］\n價格 {e['p']:g}{pct}　時間 {hm}"


def _step():
    global _day
    p = settings.load()
    url = p.get("dc_webhook") or ""
    if not p.get("dc_on") or not url:
        status["msg"] = "關" if not p.get("dc_on") else "沒有填 webhook"
        return
    now = dt.datetime.now()
    if now.weekday() >= 5 or not (dt.time(9, 0) <= now.time() <= dt.time(13, 31)):
        status["msg"] = "非盤中，不推"
        return
    if _day != now.date():   # 換日：清掉昨天的紀錄
        _day = now.date()
        _seen.clear()
        _last.clear()
    if not capital.ready_ticks():
        status["msg"] = "群益、永豐 API 都沒連線，算不了燈號"
        return
    want = [m for m in (p.get("dc_modes") or []) if m]
    board = [c for c in (p.get("rt_board") or []) if c]
    if not want or not board:
        status["msg"] = "沒有勾模式" if not want else "四格看盤沒有填股票"
        return
    if not capital._pinned:   # 還沒開過四格看盤：自己訂前 8 檔的逐筆（其他的給永豐）
        capital.pin(p.get("rt_board") or [])   # 照格子位置：A、B 組群益、其他永豐
    capital.touch(board)
    capital.subscribe(board)
    codes = [c for c in dict.fromkeys(board) if capital._ticks.get(c)]
    status["codes"] = codes
    mode_names = dict(_mode_cache())
    tnow = calendar.timegm(time.localtime()) - 1   # 跟網頁 dtNow() - 1 一樣：台北時間當 UTC 的秒數
    cool = max(0, float(p.get("dc_cool") or 0)) * 60
    sell = bool(p.get("dc_sell"))
    names = None
    for c in codes:
        t = list(capital._ticks.get(c, []))
        ref = (capital._quotes.get(c) or {}).get("y")
        r = _call({"id": 1, "slots": capital.slots5(t), "ref": ref, "now": tnow, "modes": want})
        if r.get("error"):
            _log(f"{c} 算燈號錯誤：{r['error'][:300]}")
            continue
        for m, evs in (r.get("ev") or {}).items():
            k = (c, m)
            first = k not in _seen
            seen = _seen.setdefault(k, set())
            for e in evs:
                if e["t"] in seen:
                    continue
                seen.add(e["t"])
                if first or e.get("muted") or tnow - e["t"] > 60:
                    continue
                if e["side"] != "o" and not sell:
                    continue
                if cool and time.time() - _last.get(k, 0) < cool:
                    continue
                if p.get("dc_tx_filter") and e["side"] == "o":
                    why = _tx_block()
                    if why:
                        _log(f"{c} {m} 竭盡 {e['p']} 被台指濾網擋掉：{why}")
                        continue
                names = names or _names(codes)
                ok, msg = send(url, _fmt(c, names.get(c, ""), mode_names.get(m, m), e, ref))
                _log(f"{c} {m} {'買' if e['side'] == 'o' else '賣'}盤竭盡 {e['p']} → {msg}")
                if ok:
                    _last[k] = time.time()
                    status["sent"] += 1
                    status["last"] = f"{now:%H:%M:%S} {names.get(c, '')}({c}) {mode_names.get(m, m)}"
    status["msg"] = f"監看中：{len(codes)} 檔、{len(want)} 個模式"


_mc = {"v": None}


def _mode_cache():
    if _mc["v"] is None:
        _mc["v"] = modes()
    return _mc["v"]


def loop():
    while True:
        try:
            _step()
        except Exception as e:
            status["msg"] = f"錯誤：{e}"
            _log("loop 錯誤：" + traceback.format_exc()[-500:])
        time.sleep(5 - time.time() % 5 + 1.2)   # 每格（5 秒）走完後 1.2 秒算：now = 秒數 - 1 剛好等於格子結束（跟網頁同一秒算到）


def start(names=None):
    global name_of
    name_of = names
    threading.Thread(target=loop, daemon=True).start()
