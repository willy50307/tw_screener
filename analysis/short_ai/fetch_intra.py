"""抓股票池 5 分K（Yahoo 近 60 天）與 1 分K（近 30 天，每次 7 天），存 cache/m5_<code>.pkl / m1_<code>.pkl
時間：台北時間 naive。另外把資料庫裡 8/31~10/16 的 5 分K 合併進來。"""
import sys, os, time, sqlite3
import pandas as pd, yfinance as yf
sys.path.insert(0, os.path.dirname(__file__))
from universe import CODES
BASE = os.path.dirname(__file__)
DB = os.path.join(BASE, "..", "..", "data", "stocks.db")
con = sqlite3.connect(DB)
mk = dict(con.execute("select code, market from prices where date='2026-12-11'").fetchall())

def tk(c):
    if c == "TAIEX": return "^TWII"
    if c == "OTC": return "^TWOII"
    return f"{c}.{'TWO' if mk.get(c)=='上櫃' else 'TW'}"

def yh(c, iv, start, end=None):
    h = yf.Ticker(tk(c)).history(start=start, end=end, interval=iv, auto_adjust=False)
    if not len(h): return pd.DataFrame()
    h.index = h.index.tz_convert("Asia/Taipei").tz_localize(None)
    h = h.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]]
    return h[h.close == h.close]

def db5(c):
    df = pd.read_sql("select ts,open,high,low,close,volume from intraday where code=? and tf='5' and ts>=1788000000", con, params=(c,))
    df.index = pd.to_datetime(df.ts, unit="s"); return df.drop(columns="ts")

for c in ["TAIEX", "OTC"] + CODES:
    f5 = os.path.join(BASE, "cache", f"m5_{c}.pkl")
    if not os.path.exists(f5):
        try:
            a = yh(c, "5m", (pd.Timestamp.now() - pd.Timedelta(days=58)).strftime("%Y-%m-%d"))
        except Exception as e:
            print(c, "5m err", e); a = pd.DataFrame()
        b = db5(c) if c != "OTC" else pd.DataFrame()
        m = pd.concat([b, a]); m = m[~m.index.duplicated(keep="last")].sort_index()
        m.to_pickle(f5)
        print(c, "5m", len(m), m.index.min() if len(m) else None, flush=True)
    f1 = os.path.join(BASE, "cache", f"m1_{c}.pkl")
    if not os.path.exists(f1):
        parts = []
        now = pd.Timestamp.now().normalize()
        s = now - pd.Timedelta(days=29)
        while s < now:
            e = min(s + pd.Timedelta(days=7), now + pd.Timedelta(days=1))
            try: parts.append(yh(c, "1m", s.strftime("%Y-%m-%d"), e.strftime("%Y-%m-%d")))
            except Exception as ex: print(c, "1m err", ex)
            s = e
        m = pd.concat(parts) if parts else pd.DataFrame()
        if len(m): m = m[~m.index.duplicated()].sort_index()
        m.to_pickle(f1)
        print(c, "1m", len(m), flush=True)
