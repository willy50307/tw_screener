"""美股指數期貨、費城半導體指數：從 Yahoo Finance 抓（免帳號、免安裝新套件，用原本的 yfinance）。
日K 存在資料庫 us_k 當快取，10 分鐘內重複點不會重抓；第一次抓整段歷史（期貨 2000 年起、SOX 1994 年起），之後只補最近幾天。
期貨是 Yahoo 的「連續月」（NQ=F 等），換月時會有價差跳動。分K 走 intraday.py（5分K 約最近 60 天、60分K 約最近 2 年）。"""
import threading
import time

import pandas as pd
import yfinance as yf

from data import connect

# 代號: (Yahoo 代號, 名稱, 類別, 量的單位)
US = {
    "NQ": ("NQ=F", "小那斯達克期貨 連續月", "美股期貨", "口"),
    "ES": ("ES=F", "小標普500期貨 連續月", "美股期貨", "口"),
    "YM": ("YM=F", "小道瓊期貨 連續月", "美股期貨", "口"),
    "SOX": ("^SOX", "費城半導體指數", "美股指數", ""),
}
TTL = 600
_last = {}
_lock = threading.Lock()


def daily(code, fetch=True):
    """回傳 DataFrame：date（美東交易日 YYYY-MM-DD）、open/high/low/close/volume（口；指數沒有量＝0）"""
    con = connect()
    try:
        con.execute("""CREATE TABLE IF NOT EXISTS us_k(code TEXT, date TEXT, open REAL, high REAL, low REAL,
                       close REAL, volume REAL, PRIMARY KEY(code, date))""")
        if fetch and time.time() - _last.get(code, 0) > TTL:
            last = con.execute("SELECT MAX(date) FROM us_k WHERE code=?", (code,)).fetchone()[0]
            try:
                tk = yf.Ticker(US[code][0])
                if last:
                    start = (pd.Timestamp(last) - pd.Timedelta(days=7)).strftime("%Y-%m-%d")
                    h = tk.history(start=start, interval="1d", auto_adjust=False)
                else:
                    h = tk.history(period="max", interval="1d", auto_adjust=False)
                rows = [(code, d.strftime("%Y-%m-%d"), float(o), float(hi), float(lo), float(c), float(v or 0))
                        for d, o, hi, lo, c, v in zip(h.index, h["Open"], h["High"], h["Low"], h["Close"], h["Volume"])
                        if c == c and o == o]
                if rows:
                    with _lock:
                        con.executemany("INSERT OR REPLACE INTO us_k VALUES(?,?,?,?,?,?,?)", rows)
                        con.commit()
                _last[code] = time.time()
            except Exception as e:
                print("美股日K抓取失敗", code, e)
        return pd.read_sql("SELECT date, open, high, low, close, volume FROM us_k WHERE code=? ORDER BY date",
                           con, params=(code,))
    finally:
        con.close()
