"""個股K 盤中即時：今天這根 K 棒（日／週／月K 用今天的開高低收量，5／60 分K 用群益逐筆組的 1 分K）。
來源：有登入群益就用群益（報價只訂一組 "kline" 一檔、不會一直累積；分K 才訂逐筆，跟走勢圖共用 MAX_TICKS 的空位），
沒有就退回證交所 MIS（同一檔 5 秒內共用一次）。資料庫已經有今天（盤後更新過）就不動。"""
import datetime as dt
import time

import pandas as pd

import capital

_mis_cache = {}     # code -> (時間, 結果)
_mis_fail = [0]     # MIS 失敗後冷卻到這個時間


def _now():
    return dt.datetime.now()


def active():
    """平日 09:00~16:00 才去抓（收盤後到晚上更新資料庫前，日K 也要看得到今天）"""
    n = _now()
    return n.weekday() < 5 and "09:00" <= n.strftime("%H:%M") <= "16:00"


FUT = ("TX", "TXD")   # 台指期（個股K 輸入 TX／TXD）


def now_sec():
    return int((_now() - dt.datetime(1970, 1, 1)).total_seconds())


def session(code=""):
    """盤中（網頁要不要每幾秒更新）。台指期：日盤 08:45～13:45；TX 再加夜盤 15:00～隔天 05:00"""
    n = _now()
    hm, wd = n.strftime("%H:%M"), n.weekday()
    if code in FUT:
        day = wd < 5 and "08:44" <= hm <= "13:46"
        night = (wd < 5 and hm >= "15:00") or (1 <= wd <= 5 and hm <= "05:01")
        return day or (code == "TX" and night)
    return wd < 5 and "08:59" <= hm <= "13:36"


def _cap_quote(code):
    if not capital.ready():
        return None
    capital.subscribe_group("kline", {code})
    q = capital._quotes.get(code)
    if not q or not q.get("z") or q.get("d") != _now().strftime("%Y%m%d"):
        return None
    return {"o": q["o"], "h": q["h"], "l": q["l"], "c": q["z"], "v": q["v"] or 0, "t": q.get("t", ""), "src": "capital"}


def _mis_quote(code, market):
    c = _mis_cache.get(code)
    if c and time.time() - c[0] < 5:
        return c[1]
    if time.time() < _mis_fail[0]:
        return c[1] if c else None
    from warrants import _mis
    from data import _num
    out = None
    try:
        raw = _mis([f"{'otc' if market == '上櫃' else 'tse'}_{code}.tw"])
        x = next((r for r in raw if r.get("c") == code), None)
        if x and x.get("d") == _now().strftime("%Y%m%d"):
            first = lambda s: _num((s or "").split("_")[0]) if s else None
            z = _num(x.get("z")) or _num(x.get("pz")) or first(x.get("b")) or first(x.get("a"))
            if z:
                out = {"o": _num(x.get("o")) or z, "h": _num(x.get("h")) or z, "l": _num(x.get("l")) or z, "c": z,
                       "v": _num(x.get("v")) or 0, "t": x.get("t", ""), "src": "mis"}
    except Exception as e:
        print("livebar MIS 失敗", code, e)
        _mis_fail[0] = time.time() + 30
    _mis_cache[code] = (time.time(), out)
    return out


def today(code, market):
    """今天的開高低收（量＝張）＋來源；不是交易日、還沒開盤、抓不到就回 None"""
    if not code[:1].isdigit() or not active():
        return None
    q = _cap_quote(code) or _mis_quote(code, market)
    if q:
        q["date"] = _now().strftime("%Y-%m-%d")
    return q


def append_day(df, lv):
    """日K（date 是 "YYYY-MM-DD"）接上今天；資料庫已經有今天就原樣回傳"""
    if lv is None or not len(df) or str(df["date"].iloc[-1])[:10] >= lv["date"]:
        return df
    row = {"date": lv["date"], "open": lv["o"], "high": lv["h"], "low": lv["l"], "close": lv["c"], "volume": lv["v"] * 1000}
    for k in ("code", "market", "name"):
        if k in df.columns:
            row[k] = df[k].iloc[-1]
    return pd.concat([df, pd.DataFrame([row])], ignore_index=True)


def merge_fut(src, code, tf):
    """台指期 5／60 分K：資料庫（期交所每天下午抓）後面接上群益 TX00 逐筆組的分K（含夜盤；TXD 只留日盤）。
    回傳 (DataFrame, 有沒有接上群益)"""
    if not capital.ready():
        return src, False
    b = capital.bars_1m("TX00")
    if b is None or not len(b):
        return src, False
    if code == "TXD":
        s = b["date"] % 86400
        b = b[(s >= 8 * 3600 + 45 * 60) & (s < 13 * 3600 + 45 * 60)]
        if not len(b):
            return src, False
    P = 300 if tf == "5" else 3600
    off = int(src["date"].iloc[-1]) % P if src is not None and len(src) else (0 if tf == "5" else 2700)   # 60分K 從 08:45 / 15:45 切
    k = b["date"] - ((b["date"] - off) % P)
    g = b.assign(k=k).groupby("k")
    agg = pd.DataFrame({"open": g["open"].first(), "high": g["high"].max(), "low": g["low"].min(),
                        "close": g["close"].last(), "volume": g["volume"].sum()}).reset_index().rename(columns={"k": "date"})
    first = int(agg["date"].iloc[0])
    old = src[src["date"] < first] if src is not None and len(src) else pd.DataFrame(columns=agg.columns)
    return pd.concat([old[["date", "open", "high", "low", "close", "volume"]], agg], ignore_index=True), True


def merge_intra(src, code, tf):
    """5／60 分K：今天的部分用群益逐筆組的 1 分K 重新合成（Yahoo 會延遲約 20 分鐘）。沒登入群益就原樣回傳。
    回傳 (DataFrame, 有沒有換成群益)"""
    if not capital.ready_ticks(code) or not code[:1].isdigit() or not active():
        return src, False
    b = capital.bars_1m(code)   # 會訂這檔的逐筆（滿 10 檔就退掉最早訂、不是五格看盤固定的那檔）
    if b is None or not len(b):
        return src, False
    day0 = int(b["date"].iloc[0]) // 86400 * 86400
    if int(b["date"].iloc[0]) - day0 < 9 * 3600 - 60:   # 只取 08:59 以後（試撮不算）
        b = b[b["date"] - day0 >= 9 * 3600 - 60]
    if not len(b):
        return src, False
    P = 300 if tf == "5" else 3600
    k = day0 + 9 * 3600 + ((b["date"] - day0 - 9 * 3600).clip(lower=0) // P) * P   # 以 09:00 為起點切段
    g = b.assign(k=k).groupby("k")
    agg = pd.DataFrame({"open": g["open"].first(), "high": g["high"].max(), "low": g["low"].min(),
                        "close": g["close"].last(), "volume": g["volume"].sum()}).reset_index().rename(columns={"k": "date"})
    old = src[src["date"] < day0] if src is not None and len(src) else pd.DataFrame(columns=agg.columns)
    return pd.concat([old[["date", "open", "high", "low", "close", "volume"]], agg], ignore_index=True), True
