"""用群益 API（選股王 capital.py 的登入流程、本機設定的帳號）抓歷史 1 分K：RequestKLineAMByDate
用法：python fetch_capital_k1.py 20260901 20261211 [代號...]   → cache/k1/<code>.csv"""
import os, sys, time, threading
BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(BASE, "..", "..")
sys.path.insert(0, ROOT); sys.path.insert(0, BASE)
os.chdir(ROOT)
import capital
from universe import CODES

start, end = sys.argv[1], sys.argv[2]
K1DIR = os.environ.get("K1DIR", "k1")
codes = sys.argv[3:] or CODES
codes = [c for c in codes if not os.path.exists(os.path.join(BASE, "cache", K1DIR, f"{c}.csv"))]
buf = {}; done = set(); pending = list(codes); cur = {"code": None, "t": 0}

def OnNotifyKLineData(self, bstrStockNo, bstrData):
    buf.setdefault(bstrStockNo, []).append(bstrData)
def OnKLineComplete(self, nCode):
    done.add(cur["code"])
capital._Events.OnNotifyKLineData = OnNotifyKLineData
capital._Events.OnKLineComplete = OnKLineComplete

_orig = capital._pump
def pump():
    _orig()
    if capital.status["state"] != "ready": return
    c = cur["code"]
    if c is not None and (c in done or time.time() - cur["t"] > 60):
        rows = buf.pop(c, [])
        with open(os.path.join(BASE, "cache", K1DIR, f"{c}.csv"), "w", encoding="utf-8") as f:
            f.write("\n".join(rows))
        print(c, len(rows), "timeout" if c not in done else "", flush=True)
        cur["code"] = None
    if cur["code"] is None and pending:
        c = pending.pop(0); cur.update(code=c, t=time.time())
        q = capital._keep[0][2]
        rc = q.SKQuoteLib_RequestKLineAMByDate(c, 0, 1, 0, start, end, 1)
        if rc != 0: print(c, "rc", rc, flush=True)
capital._pump = pump
capital.start()
t0 = time.time()
while (pending or cur["code"]) and time.time() - t0 < 3600:
    time.sleep(0.5)
    if time.time() - t0 > 60 and capital.status["state"] != "ready" and cur["code"] is None:
        print("status", capital.status, flush=True); break
print("finished", capital.status, flush=True)
os._exit(0)
