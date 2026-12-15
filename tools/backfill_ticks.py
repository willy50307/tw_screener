"""補抓今天某幾檔的群益逐筆，存成「即時報價 › 錄影重播」打得開的錄影檔（data/recordings/*.jsonl）。

用法（盤後跑，13:30 收盤集合競價才會在裡面）：
    python tools/backfill_ticks.py 7765 [其他代號…]
    python tools/backfill_ticks.py AI伺服器=2382,3231,2356 記憶體=2408,2344 7765
      「族群=代號,代號」會記在錄影檔裡，重播選單照 日期 → 族群 → 個股 分；沒寫族群的歸「補抓」。
      同一檔可以在好幾個族群；之後再補同一檔，族群會合併不會蓋掉。

做法：另開一個程序、用設定裡的群益帳號自己登入（不會踢掉選股王的連線，11/01 實測），
RequestTicks 後群益會把今天全部逐筆回補（OnNotifyHistoryTicksLONG），收到不再增加就存檔。
五檔沒辦法事後補，所以錄影裡只有逐筆；當沖神器用的是逐筆的外內盤，照樣能算竭盡。
逐筆一次最多訂 10 檔，超過就分批（補完退訂再下一批），一檔存一個錄影檔。不改選股王、不會重開選股王。"""
import datetime as dt
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import capital   # noqa: E402
import settings  # noqa: E402


def wait(cond, sec):
    end = time.time() + sec
    while time.time() < end:
        capital._pump()
        if cond():
            return True
        time.sleep(0.05)
    return False


GROUPS = {}   # 代號 -> {族群: 在族群裡的順序}


def parse(args):
    codes = []
    for a in args:
        g, _, cs = a.rpartition("=")
        g = g.strip() or "補抓"
        for i, c in enumerate(x.strip() for x in cs.replace("，", ",").split(",")):
            if c:
                codes.append(c)
                GROUPS.setdefault(c, {}).setdefault(g, len([1 for v in GROUPS.values() if g in v]))
    return list(dict.fromkeys(codes))


def main(args):
    codes = parse(args)
    p = settings.load()
    if not p.get("capital_id") or not p.get("capital_pwd"):
        sys.exit("設定裡沒有群益帳號")
    import comtypes
    import comtypes.client as cc
    comtypes.CoInitialize()
    sk = cc.GetModule(p.get("capital_dll") or capital.DLL)
    center = cc.CreateObject(sk.SKCenterLib)
    reply = cc.CreateObject(sk.SKReplyLib)
    quote = cc.CreateObject(sk.SKQuoteLib)
    log = os.path.join(settings.BASE, "data", "CapitalLog", "backfill")
    os.makedirs(log, exist_ok=True)
    center.SKCenterLib_SetLogPath(log)
    keep = [cc.GetEvents(reply, capital._Reply()), cc.GetEvents(quote, capital._Events(quote))]  # noqa: F841

    code = center.SKCenterLib_LoginSetQuote(p["capital_id"], p["capital_pwd"], "Y")
    if code not in (0, capital.LOGIN_ALREADY):
        sys.exit(f"群益登入失敗：{center.SKCenterLib_GetReturnCodeMessage(code)}（{code}）")
    capital.status.update(state="connecting")
    quote.SKQuoteLib_EnterMonitorLONG()
    if not wait(capital.ready, 60):
        sys.exit("報價主機 60 秒沒準備好")
    for i in range(0, len(codes), capital.MAX_TICKS):   # 逐筆一次最多 10 檔：一批補完退訂再下一批
        batch = codes[i:i + capital.MAX_TICKS]
        quote.SKQuoteLib_RequestStocks(1, ",".join(batch))
        for k, c in enumerate(batch):
            print(c, "RequestTicks", quote.SKQuoteLib_RequestTicks(k, c), flush=True)
        # 回補要等一下；筆數連續 15 秒不再增加（而且每檔都有）就算收完，最多等 3 分鐘
        last, still_since, end = None, time.time(), time.time() + 180
        while time.time() < end:
            wait(lambda: False, 1)
            n = tuple(len(capital._ticks.get(c, [])) for c in batch)
            if n != last:
                last, still_since = n, time.time()
            elif all(n) and time.time() - still_since > 15:
                break
        for c in batch:
            quote.SKQuoteLib_CancelRequestTicks(c)
        wait(lambda: False, 2)
        for c in batch:
            save(c)
    quote.SKQuoteLib_LeaveMonitor()


def save(c):
    """一檔存一個錄影檔：data/recordings/<日期>_backfill_<代號>.jsonl"""
    ticks = sorted(capital._ticks.get(c, []))   # 不去重：同一秒同價同量的兩筆是真的兩筆
    if not ticks:
        print(c, "沒有逐筆（今天沒成交或代號錯）", flush=True)
        return
    day = dt.datetime(1970, 1, 1) + dt.timedelta(seconds=ticks[0][0])
    t0 = int((day.replace(hour=8, minute=59, second=0) - dt.datetime(1970, 1, 1)).total_seconds())
    name = day.strftime("%Y%m%d") + "_backfill_" + c
    os.makedirs(capital.REC_DIR, exist_ok=True)
    path = os.path.join(capital.REC_DIR, name + ".jsonl")
    groups = {}
    try:   # 同一檔之前補過：族群合併
        with open(path, encoding="utf-8") as f:
            groups = json.loads(f.readline()).get("groups") or {}
    except (OSError, ValueError):
        pass
    for g, i in GROUPS.get(c, {}).items():
        groups[g] = i
    with open(path, "w", encoding="utf-8") as f:
        f.write(json.dumps({"k": "meta", "codes": [c], "slots": [c], "names": {c: capital._names.get(c, "")},
                            "ref": {c: (capital._quotes.get(c) or {}).get("y")}, "t": t0, "backfill": True, "groups": groups},
                           ensure_ascii=False) + "\n")
        for t in ticks:   # 寫成即時逐筆（k=t），重播的時間軸才會一路走到收盤
            f.write(json.dumps({"k": "t", "c": c, "t": t[0], "ms": t[5], "p": t[1], "q": t[2], "b": t[3], "a": t[4]},
                               separators=(",", ":")) + "\n")
    print("存好", name, capital._names.get(c, ""), len(ticks), "筆", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
