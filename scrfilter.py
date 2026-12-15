"""
選股過濾（籌碼整理 → ⭐ 選股過濾）：收盤後篩出「竭盡放空優先」的股票
規則來自 analysis/竭盡放空_高點後大段跌幅研究_20261215.pdf（熱門池 1 分K，兩段期間都成立的條件）

  ⑦ 過熱指標：11 個旗標中 ≥3 個（注意股、週轉≥10%、5日漲≥20%、乖離20≥15%、爆量≥5日均3倍、創20日新高、
     振幅≥10%、融資增≥10%、隔日沖分點買超≥5%量、收漲停、觸漲停沒鎖）；跟 ①~⑥ 重疊打紅星
  ① 連續漲停 ≥2 天
  ② 凱基城中／凱基站前／台新松德／統一南京 買超 ≥ 成交量 3%
  ③ 融資增 ≥5% 且 當日大紅（漲 ≥5%）            ①②③ 同時出現兩項以上打黃星
  ④ 主力買超 ≥5% 量 但 外資賣超 ≥5% 量
  ⑤ 收漲 ≥3% 但 主力賣超 ≥5% 量
  ⑥ 證交所／櫃買公布注意股（週轉率類打黃星）

資料（都是收盤後才有）：股價、三大法人（約 15~17 點）、分點（MoneyDJ 約傍晚）、注意股、融資（約 21~22 點）
主力買賣超＝MoneyDJ 個股主力進出 買超前15−賣超前15；只查候選股（外資賣超≥5%量、收漲≥3%、已有≥2個過熱旗標），存進 broker 表
"""
import datetime as dt
import json
import re
import threading
import time

import numpy as np
import pandas as pd

import broker
import chips
import notice
import settings
from data import connect
from limitup import limit_up

BRANCHES = [("凱基城中", "9200", "9227"), ("凱基站前", "9200", "0039003200300046"),
            ("台新松德", "9B00", "0039004200320061"), ("統一南京", "5850", "0035003800350055")]
MIN_VOL = 500            # 候選股最少成交量（張），避免小量股

job = {"running": False, "msg": "", "progress": "", "last": None, "error": None, "last_try": None}
_lock = threading.Lock()
_cache = {}


def _init(con):
    con.executescript("""
    CREATE TABLE IF NOT EXISTS scr_branch(date TEXT, branch TEXT, code TEXT, name TEXT, buy REAL, sell REAL, PRIMARY KEY(date, branch, code));
    CREATE TABLE IF NOT EXISTS scr_done(date TEXT, part TEXT, at TEXT, n INTEGER, PRIMARY KEY(date, part));
    """)


def _trade_dates(con, n=30):
    return [r[0] for r in con.execute("SELECT DISTINCT date FROM prices WHERE code='2330' ORDER BY date DESC LIMIT ?", (n,))]


# ---------------- 抓資料 ----------------
_GEN = re.compile(r"GenLink2stk\('AS([0-9A-Z]+)','([^']*)'\);.*?<td[^>]*>([\d,]+)</td>\s*<td[^>]*>([\d,]+)</td>", re.S | re.I)


def fetch_branch_day(name, bhid, bid, d):
    """某分點某天的買超個股清單 → [(code, name, buy, sell)]；None = 失敗；[] = 那天資料還沒出來"""
    h = broker._get("/z/zg/zgb/zgb0.djhtm", {"a": bhid, "b": bid, "c": "E", "e": d, "f": d})
    if h is None:
        return None
    m = re.search(r"資料日期：(\d{8})", h)
    if not m or f"{m.group(1)[:4]}-{m.group(1)[4:6]}-{m.group(1)[6:]}" != d:
        return []
    k = h.find(">買超<")
    s = h.find(">賣超<", k)
    part = h[k:s if s > 0 else len(h)]
    num = lambda x: float(x.replace(",", ""))
    return [(c, n.rstrip("*"), num(b), num(sl)) for c, n, b, sl in _GEN.findall(part)]


def _att_update(con):
    today = dt.date.today()
    att = notice.fetch_attention(today - dt.timedelta(days=10), today)
    con.execute("""CREATE TABLE IF NOT EXISTS attention(market TEXT, code TEXT, name TEXT, date TEXT, clauses TEXT, text TEXT,
                   PRIMARY KEY(market, code, date))""")
    con.executemany("INSERT OR REPLACE INTO attention VALUES(?,?,?,?,?,?)",
                    [(m, c, n, d, ",".join(map(str, notice._clauses(t))), t) for m, c, n, d, t in att])
    con.commit()
    return len(att)


def _mark(con, d, part, n):
    with _lock:
        con.execute("INSERT OR REPLACE INTO scr_done VALUES(?,?,?,?)", (d, part, dt.datetime.now().isoformat(timespec="minutes"), n))
        con.commit()


def status(d=None):
    con = connect()
    _init(con)
    d = d or _trade_dates(con, 1)[0]
    done = {p: (a, n) for p, a, n in con.execute("SELECT part, at, n FROM scr_done WHERE date=?", (d,))}
    fetched = {(k, m) for k, m in con.execute("SELECT kind, market FROM chips_fetched WHERE date=?", (d,))}
    con.close()
    att_at = (done.get("att") or [None])[0]
    parts = {
        "inst": {("inst", "上市"), ("inst", "上櫃")} <= fetched,
        "margin": {("margin", "上市"), ("margin", "上櫃")} <= fetched,
        # 注意股：盤後公布，晚上 9 點後（或已經是隔天）抓的才算齊
        "att": bool(att_at) and (att_at[:10] > d or att_at[11:16] >= "21:00"),
        "branch": "branch" in done,
        "mf": "mf" in done,
    }
    return {"date": d, "parts": parts, "done": {k: v[0] for k, v in done.items()}, "complete": all(parts.values()),
            "running": job["running"], "msg": job["msg"], "progress": job["progress"], "last": job["last"], "error": job["error"]}


def update(d=None):
    """抓 d（預設最新交易日）還缺的資料：法人、融資、注意股、四個分點、候選股主力進出"""
    if job["running"]:
        return
    job.update(running=True, error=None, msg="開始…", progress="")
    try:
        con = connect()
        _init(con)
        chips._init(con)
        d = d or _trade_dates(con, 1)[0]
        st = status(d)["parts"]
        if not (st["inst"] and st["margin"]) and d == _trade_dates(con, 1)[0]:
            job["msg"] = "抓三大法人／融資…"
            ds = dt.date.fromisoformat(d)
            for mk in ("上市", "上櫃"):
                for kind in ("inst", "margin"):
                    if st[kind]:
                        continue
                    try:
                        chips._market_job(mk, [ds], 1.0, {}, (kind,))
                    except Exception as e:          # 還沒公布時櫃買回傳的表格欄位不一樣 → 等下次
                        print("選股過濾：", mk, kind, "還沒有", e)
        job["msg"] = "抓注意股公告…"
        try:
            _mark(con, d, "att", _att_update(con))
        except Exception as e:
            job["error"] = f"注意股：{e}"
        if not st["branch"]:
            job["msg"] = "抓四個分點買超…"
            rows, ok = [], True
            for nm, bhid, bid in BRANCHES:
                r = fetch_branch_day(nm, bhid, bid, d)
                if not r:
                    ok = False
                    continue
                rows += [(d, nm, *x) for x in r]
                time.sleep(0.3)
            with _lock:
                con.executemany("INSERT OR REPLACE INTO scr_branch VALUES(?,?,?,?,?,?)", rows)
                con.commit()
            if ok:
                _mark(con, d, "branch", len(rows))
        st = status(d)["parts"]
        if st["inst"] and not st["mf"]:
            df = _frame(con, d)
            cand = df[(df.vol >= MIN_VOL) & ((df.fi_p <= -5) | (df.ret >= 3) | (df.hot0 >= 2) | df.lu)].code.tolist()
            have = {r[0] for r in con.execute("SELECT code FROM broker WHERE date=? GROUP BY code HAVING COUNT(*) >= 2", (d,))}
            todo = [c for c in cand if c not in have]
            bad = 0
            for i, c in enumerate(todo, 1):
                job["msg"] = "查候選股主力進出…"
                job["progress"] = f"{i}/{len(todo)}"
                h = broker._get("/z/zc/zco/zco.djhtm", {"a": c, "e": d, "f": d})
                if h is None:
                    bad += 1
                    continue
                _, rr = broker._parse_stock(h)
                if rr:
                    with _lock:
                        con.executemany("INSERT OR REPLACE INTO broker VALUES(?,?,?,?,?,?,?,?)",
                                        [(d, c, x["side"], x["rank"], x["bid"], x["branch"], x["buy"], x["sell"]) for x in rr])
                        con.executemany("INSERT OR REPLACE INTO broker_id VALUES(?,?,?)", [(x["bid"], x["bhid"], x["branch"]) for x in rr])
                        con.commit()
                time.sleep(0.15)
            # 資料來源當天還沒更新時，主力進出會是空的 → 查到的太少就不算完成
            got = con.execute("SELECT COUNT(DISTINCT code) FROM broker WHERE date=?", (d,)).fetchone()[0]
            if bad <= max(3, len(todo) // 20) and got >= len(cand) * 0.8:
                _mark(con, d, "mf", len(cand))
        con.close()
        _cache.clear()
        job["last"] = dt.datetime.now().strftime("%m/%d %H:%M")
        job["msg"] = "完成"
    except Exception as e:
        import traceback
        traceback.print_exc()
        job.update(error=str(e), msg="失敗")
    finally:
        job.update(running=False, progress="")
        job["last_try"] = dt.datetime.now()


def auto_tick(now=None):
    """排程每分鐘呼叫：最新交易日資料還沒齊 → 晚上 scr_time（預設 19:10）後、或已經是隔天，每 20 分鐘補一次"""
    now = now or dt.datetime.now()
    if job["running"] or not settings.load().get("scr_on", True):
        return
    if job["last_try"] and now - job["last_try"] < dt.timedelta(minutes=20):
        return
    st = status()
    if st["complete"]:
        return
    t = settings.load().get("scr_time", "19:10")
    if st["date"] < now.date().isoformat() or now.strftime("%H:%M") >= t:
        if now.strftime("%H:%M") < "23:55":
            job["last_try"] = now
            threading.Thread(target=update, daemon=True).start()


# ---------------- 計算 ----------------
def _frame(con, d):
    """d 當天每檔股票的特徵（只用 d 以前的資料）"""
    ds = _trade_dates(con, 400)
    ds = [x for x in ds if x <= d]
    lo = ds[min(len(ds) - 1, 30)]
    px = pd.read_sql("SELECT code, date, market, name, open, high, low, close, volume FROM prices WHERE date >= ? AND date <= ? "
                     "AND length(code)=4 AND substr(code,1,1) != '0' ORDER BY code, date", con, params=(lo, d))
    px = px[px.volume > 0]
    g = px.groupby("code", sort=False)
    px["pc"] = g.close.shift()
    px["vol"] = px.volume / 1000
    px["c5"] = g.close.shift(5)
    px["ma20"] = g.close.transform(lambda s: s.rolling(20).mean())
    px["v5"] = g.vol.transform(lambda s: s.rolling(5).mean().shift())
    px["hc20"] = g.close.transform(lambda s: s.shift().rolling(20).max())
    lu = px.pc.notna() & (px.close >= limit_up(px.pc.fillna(0)) - 1e-6)
    px["lu"] = lu
    b = lu.astype(int)
    px["nlu"] = b.groupby([px.code, (b != b.groupby(px.code).shift()).cumsum()]).cumsum() * b
    df = px[px.date == d].copy()
    df["ret"] = (df.close / df.pc - 1) * 100
    df["rng"] = (df.high - df.low) / df.pc * 100
    df["ret5"] = (df.close / df.c5 - 1) * 100
    df["bias20"] = (df.close / df.ma20 - 1) * 100
    df["vr5"] = df.vol / df.v5
    df["nh20"] = df.close >= df.hc20
    df["touch"] = (df.high >= limit_up(df.pc) - 1e-6) & ~df.lu
    meta = notice.load_meta().get("company", {})
    df["turn"] = df.apply(lambda r: r.volume / ((meta.get(r.code) or {}).get("shares") or np.nan) * 100, axis=1)
    ins = pd.read_sql("SELECT code, fi, it FROM inst WHERE date=?", con, params=(d,))
    mg = pd.read_sql("SELECT code, m_prev, m_bal FROM margin WHERE date=?", con, params=(d,))
    att = pd.read_sql("SELECT code, text FROM attention WHERE date=?", con, params=(d,))
    att = att.groupby("code").text.apply(lambda s: "｜".join(s)).reset_index()
    df = df.merge(ins, on="code", how="left").merge(mg, on="code", how="left").merge(att, on="code", how="left")
    df["fi_p"] = df.fi / df.vol * 100
    df["it_p"] = df.it / df.vol * 100
    df["m_p"] = np.where(df.m_prev > 0, (df.m_bal - df.m_prev) / df.m_prev * 100, np.nan)
    df["att"] = df.text.notna()
    df["att_turn"] = df.text.fillna("").str.contains("週轉")
    # 分點：主力（前15買超−賣超）、隔日沖分點
    br = pd.read_sql("SELECT code, side, rank, branch, buy, sell FROM broker WHERE date=?", con, params=(d,))
    if len(br):
        br["net"] = br.buy - br.sell
        dts, hq = set(chips._dt_list()), set(chips.DT_HQ)
        nm = br.branch.map(chips.norm)
        br["isdt"] = nm.isin(dts) | ((br["rank"] == 1) & (br.side == "B") & nm.isin(hq))
        cnt = br.groupby("code").size()
        a = br.groupby("code").agg(mf=("net", "sum"), dt_net=("net", lambda s: s[br.loc[s.index, "isdt"]].sum()))
        a = a[cnt.reindex(a.index) >= 2]
        df = df.merge(a.reset_index(), on="code", how="left")
    else:
        df["mf"] = np.nan
        df["dt_net"] = np.nan
    df["mf_p"] = df.mf / df.vol * 100
    df["dt_p"] = df.dt_net / df.vol * 100
    sb = pd.read_sql("SELECT branch, code, buy, sell FROM scr_branch WHERE date=?", con, params=(d,))
    sb["net"] = sb.buy - sb.sell
    df["br4"] = df.code.map(lambda c: [])
    if len(sb):
        v = df.set_index("code").vol
        sb["pct"] = sb.net / sb.code.map(v) * 100
        big = sb[(sb.pct >= 3) & (sb.net > 0)]
        m = big.groupby("code").apply(lambda x: [[r.branch, int(r.net), round(r.pct, 1)] for r in x.itertuples()], include_groups=False)
        df["br4"] = df.code.map(m).apply(lambda x: x if isinstance(x, list) else [])
    F = {"注意股": df.att, "週轉≥10%": df.turn >= 10, "5日漲≥20%": df.ret5 >= 20, "乖離20≥15%": df.bias20 >= 15,
         "爆量≥3倍": df.vr5 >= 3, "創20日新高": df.nh20.fillna(False).astype(bool), "振幅≥10%": df.rng >= 10,
         "融資增≥10%": df.m_p >= 10, "隔日沖買超≥5%": df.dt_p >= 5, "收漲停": df.lu, "觸漲停沒鎖": df.touch}
    F = {k: v.fillna(False).astype(bool) for k, v in F.items()}
    df["flg"] = [[k for k in F if F[k].iloc[i]] for i in range(len(df))]
    df["hot"] = df.flg.str.len()
    df["hot0"] = df.hot - F["隔日沖買超≥5%"].astype(int)
    return df


def _row(r, extra=None):
    f = lambda v, n=2: None if v is None or v != v else round(float(v), n)
    o = {"code": r.code, "name": r.name, "market": r.market, "close": f(r.close), "ret": f(r.ret), "vol": int(r.vol),
         "hot": int(r.hot), "flags": r.flg, "fi_p": f(r.fi_p, 1), "it_p": f(r.it_p, 1), "mf": f(r.mf, 0), "mf_p": f(r.mf_p, 1),
         "m_p": f(r.m_p, 1), "turn": f(r.turn, 1), "nlu": int(r.nlu), "dt_p": f(r.dt_p, 1), "br4": r.br4, "att": r.text if r.att else None}
    o.update(extra or {})
    return o


def report(d=None, min_vol=MIN_VOL):
    con = connect()
    _init(con)
    chips._init(con)
    dates = _trade_dates(con, 20)
    d = d if d in dates else dates[0]
    st = status(d)
    key = (d, json.dumps(st["done"], sort_keys=True), st["parts"]["inst"], st["parts"]["margin"], min_vol)
    if key in _cache:
        con.close()
        return _cache[key]
    df = _frame(con, d)
    con.close()
    df = df[df.vol >= min_vol]
    S = {}
    S["s1"] = df[df.nlu >= 2]
    S["s2"] = df[df.br4.str.len() > 0]
    S["s3"] = df[(df.m_p >= 5) & (df.ret >= 5)]
    S["s4"] = df[(df.mf_p >= 5) & (df.fi_p <= -5)]
    S["s5"] = df[(df.ret >= 3) & (df.mf_p <= -5)]
    S["s6"] = df[df.att]
    S["s7"] = df[df.hot >= 3]
    NAME = {"s1": "①連板", "s2": "②分點", "s3": "③融資大紅", "s4": "④主力買外資賣", "s5": "⑤漲但主力賣", "s6": "⑥注意股"}
    sets = {k: set(v.code) for k, v in S.items()}
    in123 = lambda c: [NAME[k] for k in ("s1", "s2", "s3") if c in sets[k]]
    out = {"date": d, "dates": dates, "status": st, "min_vol": min_vol, "sec": {}}
    for k in ("s1", "s2", "s3", "s4", "s5", "s6"):
        x = S[k].sort_values(["hot", "ret"], ascending=False)
        rows = []
        for r in x.itertuples():
            o = in123(r.code)
            star = (k in ("s1", "s2", "s3") and len(o) >= 2) or (k == "s6" and r.att_turn)
            rows.append(_row(r, {"star": "y" if star else "", "also": [n for n in o if n != NAME[k]] if k in ("s1", "s2", "s3") else [],
                                 "hot7": r.code in sets["s7"]}))
        out["sec"][k] = rows
    rows = []
    for r in S["s7"].sort_values(["hot", "ret"], ascending=False).itertuples():
        also = [NAME[k] for k in ("s1", "s2", "s3", "s4", "s5", "s6") if r.code in sets[k]]
        rows.append(_row(r, {"star": "r" if also else "", "also": also}))
    out["sec"]["s7"] = rows
    out["n_univ"] = len(df)
    _cache[key] = out
    return out
