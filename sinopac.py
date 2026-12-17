"""永豐 Shioaji 即時報價：補群益不夠的部分，跟群益同時並存。只收報價，不下單、不啟用憑證（activate_ca）。

分工（同一檔股票同時只有一個來源，逐筆不會重複）：
- 群益優先。群益逐筆＋五檔最多 10 檔，滿了訂不到的股票改由永豐接手；
- 群益沒開或沒連上時，股票的逐筆＋五檔全部由永豐接手；
- 永豐接手的股票一樣寫進 capital._ticks / _best5 / _quotes，看盤、當沖神器、走勢圖、錄影都不用改；
- 只接股票（代號數字開頭）；期貨、選擇權維持群益／期交所 MIS。
- 接手的股票 HOLD 秒沒人要（也不是四格看盤固定的）就退訂、還給群益。

金鑰放 data/settings.json 的 sinopac_api_key / sinopac_secret（只存在這台電腦），只在登入時讀，不印、不寫 log。
金鑰建議只勾「行情／資料」＋「正式環境」，不要勾「交易」。

永豐限制（官方文件）：訂閱最多 200 個（一檔 = 逐筆＋五檔 2 個）；同一身分證最多 5 條連線、login 每天 1000 次；
盤中 api.ticks（今天已經成交的逐筆回補）最多 10 次，所以盤中接手只回補前 BF_MAX 檔，其餘從接手那一刻開始收。"""
import datetime as dt
import threading
import time

import capital
import settings

HOLD = 120          # 接手的股票多久沒人要就退訂（秒）
MAX_CODES = 95      # 一檔 2 個訂閱，200 個上限留一點餘裕
BF_MAX = 8          # 盤中最多回補幾檔今天的逐筆（官方上限 10 次）
RELOGIN = 60        # 斷線後多久重新登入（秒）
LOGIN_FAIL_WAIT = 300   # 登入失敗後隔多久再試（login 每天上限 1000 次）

status = {"state": "off", "msg": "未啟用"}   # off / connecting / ready / error
_own = {}           # 永豐接手的股票：code -> 接手時間
_pending = []       # 等 _run 去訂閱的股票
_unsub = []         # 等 _run 去退訂的股票（還給群益）
_contract = {}      # code -> Contract
_ref = {}           # code -> (參考價, 昨量)
_ba = {}            # code -> (買1, 賣1)，逐筆分內外盤用
_bf = {"day": None, "n": 0}
_lock = threading.RLock()
_api = None
_thread = None
_want_on = False
_login_req = False
_down_at = None     # 永豐斷線的時間


def ready():
    return status["state"] == "ready"


def _is_stock(code):
    return bool(code) and code[:1].isdigit()


def owns(code):
    return code in _own


def take(code):
    """群益服務不到這檔時呼叫：永豐接手這檔的逐筆＋五檔。回傳有沒有接手"""
    if code in _own:
        return True
    if not ready() or not _is_stock(code):
        return False
    with _lock:
        if len(_own) >= MAX_CODES:
            return False
        _own[code] = time.time()   # 先佔住：群益的事件從這一刻起不寫這檔
        _pending.append(code)
    return True


def drop(code):
    """永豐斷線時：把這檔還給群益（還沒退訂的由 _run 重新登入時整批清掉）"""
    with _lock:
        _own.pop(code, None)


def give_back(code):
    """群益要接回這檔（四格看盤 A、B 組固定用群益）：馬上不再寫，_run 去退訂"""
    with _lock:
        if _own.pop(code, None) is not None:
            _unsub.append(code)


def _sec(d):
    return int((d - dt.datetime(1970, 1, 1)).total_seconds())


def _ticktuple(sec, ms, p, q, tick_type, bid, ask):
    """轉成群益逐筆格式 (秒, 價, 量(張), 買價, 賣價, 毫秒)。capital.slots5／tick_stats 用「價 ≥ 賣價 = 外盤、價 ≤ 買價 = 內盤」分，
    這裡依永豐的 tick_type（1 外盤、2 內盤、0 不明）調整買賣價，讓分類跟永豐一致"""
    if tick_type == 1:
        a, b = p, (bid if 0 < bid < p else 0)
    elif tick_type == 2:
        b, a = p, (ask if ask > p else 0)
    else:
        b = a = 0
    return (sec, p, q, b, a, ms)


def _on_tick(exchange, tick):
    try:
        code = tick.code
        if code not in _own or tick.simtrade or tick.intraday_odd:
            return
        p, q = float(tick.close), int(tick.volume)
        bid, ask = _ba.get(code, (0, 0))
        t = _ticktuple(_sec(tick.datetime), tick.datetime.microsecond // 1000, p, q, int(tick.tick_type), bid, ask)
        with _lock:
            capital._ticks.setdefault(code, []).append(t)
        capital._write({"k": "t", "c": code, "t": t[0], "ms": t[5], "p": t[1], "q": t[2], "b": t[3], "a": t[4]})
        if not capital.ready() or code not in capital._quotes:   # 群益有在送報價就用群益的
            y, yv = _ref.get(code, (None, None))
            now = dt.datetime.now()
            capital._quotes[code] = {"code": code, "name": capital._names.get(code, ""), "z": p, "y": y,
                                     "o": float(tick.open), "h": float(tick.high), "l": float(tick.low),
                                     "v": int(tick.total_volume), "yv": yv, "bid": bid, "ask": ask, "oi": 0,
                                     "t": now.strftime("%H:%M:%S"), "d": now.strftime("%Y%m%d"), "src": "sinopac"}
    except Exception as e:
        print("sinopac tick:", type(e).__name__, e, flush=True)


def _on_bidask(exchange, ba):
    try:
        code = ba.code
        if code not in _own or ba.simtrade or ba.intraday_odd:
            return
        bid = [[float(p), int(v)] for p, v in zip(ba.bid_price, ba.bid_volume)][:5]
        ask = [[float(p), int(v)] for p, v in zip(ba.ask_price, ba.ask_volume)][:5]
        _ba[code] = (bid[0][0] if bid else 0, ask[0][0] if ask else 0)
        b = capital._best5[code] = {"bid": bid, "ask": ask, "t": capital._now_sec()}
        capital._write({"k": "b", "c": code, "t": b["t"], "bid": bid, "ask": ask})
    except Exception as e:
        print("sinopac bidask:", type(e).__name__, e, flush=True)


def _backfill(code, c):
    """今天已經成交的逐筆（接手前的）。盤中有次數限制，超過就只從接手那一刻開始收"""
    now = dt.datetime.now()
    day = now.date()
    if _bf["day"] != day:
        _bf.update(day=day, n=0)
    intraday = now.weekday() < 5 and "08:30" <= now.strftime("%H:%M") <= "13:40"
    if intraday and _bf["n"] >= BF_MAX:
        return False
    if intraday:
        _bf["n"] += 1
    r = _api.ticks(contract=c, date=day.strftime("%Y-%m-%d"))
    ts = list(getattr(r, "ts", []) or [])
    if not ts:
        return True
    off = 28800 if (int(ts[0]) // 10**9) % 86400 < 6 * 3600 else 0   # ts 若是真正 UTC 就加 8 小時（app 用「台北時間當 UTC」）
    hist = []
    for i, x in enumerate(ts):
        x = int(x)
        hist.append(_ticktuple(x // 10**9 + off, x // 10**6 % 1000, float(r.close[i]), int(r.volume[i]), int(r.tick_type[i]),
                               float(r.bid_price[i]), float(r.ask_price[i])))
    with _lock:
        last = (hist[-1][0], hist[-1][5])
        live = [t for t in capital._ticks.get(code, []) if (t[0], t[5]) > last]
        capital._ticks[code] = hist + live
    return True


def _subscribe(code):
    import shioaji as sj
    c = _contract.get(code) or _api.contracts.get(code)
    if c is None:
        drop(code)
        print(f"sinopac: 永豐找不到 {code}", flush=True)
        return
    _contract[code] = c
    try:   # 參考價、昨量、名稱（一檔查一次）
        s = _api.snapshots([c])[0]
        _ref[code] = (float(s.close) - float(s.change_price), int(s.yesterday_volume))
    except Exception:
        pass
    name = getattr(c, "name", "") or ""
    if name:
        capital._names.setdefault(code, name)
    _api.subscribe(c, quote_type=sj.QuoteType.Tick, version=sj.QuoteVersion.v1)
    _api.subscribe(c, quote_type=sj.QuoteType.BidAsk, version=sj.QuoteVersion.v1)
    if not capital._ticks.get(code):   # 群益之前已經收過今天的逐筆就接著用，不浪費回補次數
        try:
            _backfill(code, c)
        except Exception as e:
            print(f"sinopac: {code} 回補逐筆失敗 {type(e).__name__}", flush=True)


def _unsubscribe(code):
    import shioaji as sj
    c = _contract.get(code)
    with _lock:
        _own.pop(code, None)
    if c is not None:
        for qt in (sj.QuoteType.Tick, sj.QuoteType.BidAsk):
            try:
                _api.unsubscribe(c, quote_type=qt, version=sj.QuoteVersion.v1)
            except Exception:
                pass


def _safe(e, key, secret):
    """錯誤訊息裡萬一帶到金鑰就遮掉"""
    m = f"{type(e).__name__}: {e}"
    for s in (key, secret):
        if s:
            m = m.replace(s, "********")
    return m[:200]


def _on_down():
    global _down_at
    _down_at = time.time()
    status.update(state="error", msg="永豐報價斷線，稍後自動重新登入")


def _login(key, secret):
    global _api
    import shioaji as sj
    if _api is not None:
        try:
            _api.logout()
        except Exception:
            pass
    with _lock:
        _own.clear()
        _pending.clear()
    _contract.clear()
    status.update(state="connecting", msg="登入永豐中…")
    api = sj.Shioaji(simulation=False)
    api.login(api_key=key, secret_key=secret, subscribe_trade=False)   # subscribe_trade=False：不收委託成交回報
    api.set_on_tick_stk_v1_callback(_on_tick)
    api.set_on_bidask_stk_v1_callback(_on_bidask)
    try:
        api.set_session_down_callback(_on_down)
    except Exception:
        pass
    _api = api
    status.update(state="ready", msg="永豐報價已連線")


def _run():
    global _login_req, _down_at
    try:
        import shioaji  # noqa: F401
    except ImportError:
        status.update(state="error", msg="還沒安裝 shioaji（pip install shioaji）")
        return
    retry_at, last_gc = 0, 0
    while True:
        try:
            if not _want_on:
                if _api is not None and _own:
                    for c in list(_own):
                        _unsubscribe(c)
                if status["state"] != "off":
                    status.update(state="off", msg="已關閉")
                time.sleep(0.5)
                continue
            if (_login_req or (_down_at and time.time() - _down_at > RELOGIN)) and time.time() > retry_at:
                _login_req, _down_at = False, None
                p = settings.load()
                key, secret = p.get("sinopac_api_key") or "", p.get("sinopac_secret") or ""
                try:
                    _login(key, secret)
                except Exception as e:
                    status.update(state="error", msg=f"永豐登入失敗：{_safe(e, key, secret)}")
                    print("sinopac:", status["msg"], flush=True)
                    _down_at, retry_at = time.time(), time.time() + LOGIN_FAIL_WAIT
                del key, secret
            if not ready():
                time.sleep(0.5)
                continue
            with _lock:
                todo = list(dict.fromkeys(_pending))
                _pending.clear()
            with _lock:
                back = list(_unsub)
                _unsub.clear()
            for code in back:
                if code not in _own:
                    _unsubscribe(code)
            for code in todo:
                if code in _own:
                    try:
                        _subscribe(code)
                    except Exception as e:
                        drop(code)
                        print(f"sinopac: 訂 {code} 失敗 {type(e).__name__}: {e}", flush=True)
            if time.time() - last_gc > 5:   # 沒人要的還給群益
                last_gc = time.time()
                for code, since in list(_own.items()):
                    if code in capital._pinned or time.time() - since < HOLD:
                        continue
                    if time.time() - capital._req.get(code, 0) > HOLD:
                        _unsubscribe(code)
            time.sleep(0.1)
        except Exception as e:
            status.update(state="error", msg=f"永豐：{type(e).__name__}")
            print("sinopac:", type(e).__name__, e, flush=True)
            time.sleep(2)


def start():
    """App 啟動或設定改了之後呼叫；沒勾啟用或沒填金鑰就不連"""
    global _thread, _want_on, _login_req
    p = settings.load()
    if not p.get("sinopac_enabled") or not p.get("sinopac_api_key") or not p.get("sinopac_secret"):
        stop()
        return
    _want_on = _login_req = True
    if not (_thread and _thread.is_alive()):
        _thread = threading.Thread(target=_run, daemon=True)
        _thread.start()


def stop():
    global _want_on
    _want_on = False
    if not (_thread and _thread.is_alive()):
        status.update(state="off", msg="未啟用")


def info():
    return {**status, "own": {c: len(capital._ticks.get(c, [])) for c in list(_own)}, "backfill": _bf["n"]}
