"""當沖神器引擎的 Python 版（照 static/daytrade.js 的 dtSlots / dtCalc / dtFin 一行一行搬過來，2026-11-29）。
另外多記：每一段「被確認翻轉」的那一刻（flip_t = 觸發翻轉那格的結束秒），回測只能用那一刻以前知道的東西。
讀錄影：data/recordings/*.jsonl，同一天同一檔多個檔案合併、去重。
"""
import json, os, glob, collections, math

DT_SEC = 5
DT_WAVE_N = 5
DEF = dict(brk=50, win=30, m=3, n=10, bigQ=50, bigX=1, stall=6)   # brk=0 = 小哥原版（一格反向就翻號）
BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REC_DIR = os.path.join(BASE, "data", "recordings")


def load_recordings(rec_dir=REC_DIR):
    """回傳 {(日期 'YYYYMMDD', 代號): {"name":..., "ref":..., "ticks": [[秒,價,量,買,賣,ms], ...]}}"""
    out = {}
    seen = collections.defaultdict(set)
    for fn in sorted(glob.glob(os.path.join(rec_dir, "*.jsonl"))):
        day = os.path.basename(fn)[:8]
        with open(fn, encoding="utf-8") as f:
            meta = json.loads(f.readline())
            for c in meta.get("codes", []):
                d = out.setdefault((day, c), {"name": meta.get("names", {}).get(c, ""), "ref": (meta.get("ref") or {}).get(c), "ticks": []})
                if not d["ref"]:
                    d["ref"] = (meta.get("ref") or {}).get(c)
            for line in f:
                if line.startswith('{"k":"b"') or line.startswith('{"k": "b"'):
                    continue
                try:
                    d = json.loads(line)
                except ValueError:   # 當掉時最後一行可能寫一半
                    continue
                k = d.get("k")
                if k == "t":
                    t = [d["t"], d["p"], d["q"], d["b"], d["a"], d.get("ms", 0)]
                    ticks = [t]
                elif k == "h":
                    ticks = d["ticks"]
                else:
                    continue
                key = (day, d["c"])
                if key not in out:
                    out[key] = {"name": "", "ref": None, "ticks": []}
                s = seen[key]
                for t in ticks:
                    sig = (t[0], t[5] if len(t) > 5 else 0, t[1], t[2])
                    if sig in s:
                        continue
                    s.add(sig)
                    out[key]["ticks"].append(list(t))
    for v in out.values():
        v["ticks"].sort(key=lambda t: (t[0], t[5] if len(t) > 5 else 0))
    return {k: v for k, v in out.items() if v["ticks"]}


def slots5(ticks, n=DT_SEC):
    by = {}
    for t in ticks:
        s = t[0] - t[0] % n
        p, q, b, a = t[1], t[2], t[3], t[4]
        o = by.get(s)
        if o is None:
            o = by[s] = [s, 0, 0, 0, p, 0, 0, p, p]   # 12/04 版：多記外盤最大單筆、內盤最大單筆、最高、最低
        if a > 0 and p >= a:
            o[1] += q; o[5] = max(o[5], q)
        elif b > 0 and p <= b:
            o[2] += q; o[6] = max(o[6], q)
        o[3] += q
        o[4] = p; o[7] = max(o[7], p); o[8] = min(o[8], p)
    return [by[k] for k in sorted(by)]


class Run:
    __slots__ = ("side", "n", "vol", "ov", "iv", "ins", "insN", "start", "p0", "lo", "hi", "lit", "spike", "maxRatio", "cs",
                 "prevSame", "t", "pc", "avg5", "ratio", "p", "share", "shrink", "ext", "wave", "vsPrev", "flip_t", "flip_p", "pend",
                 "ext2", "stallN", "stalled", "stallMax", "big", "bigMax", "flipVol", "flipStr")

    def __init__(self, side, s, p, prev):
        self.side, self.n, self.vol, self.ov, self.iv, self.ins, self.insN = side, 0, 0, 0, 0, 0, 0
        self.start, self.p0, self.lo, self.hi, self.lit, self.spike, self.maxRatio = s, p, p, p, False, False, None
        self.cs, self.prevSame = [], prev
        self.t = self.pc = self.avg5 = self.ratio = None
        self.p = p
        self.share = self.shrink = self.ext = self.vsPrev = None
        self.wave = 1
        self.flip_t = self.flip_p = None
        self.pend = 0
        self.ext2 = None; self.stallN = 0; self.stalled = False; self.stallMax = 0
        self.big = 0; self.bigMax = 0; self.flipVol = self.flipStr = None


def dt_calc(slots, opt=DEF):
    W = max(DT_SEC, opt.get("win", 30))
    B = opt.get("brk", 50) / 100
    runs = []
    prev = {"o": None, "i": None}
    cum = 0
    run = None
    pend = []

    def add(r, x, counted):
        r.ov += x[1]; r.iv += x[2]; r.p = x[4]; r.lo = min(r.lo, x[4]); r.hi = max(r.hi, x[4])
        if not counted:
            return
        # 12/04 版大單：主動方這格還贏，但裡面有反方向單筆大單
        opp = x[7] if r.side == "o" else x[6]
        per = r.vol / r.n if r.n else 0
        if opp and r.n >= math.ceil(opt.get("n", 10) / 2) and opp >= max(opt.get("bigQ", 50), opt.get("bigX", 1) * per):
            r.big += 1; r.bigMax = max(r.bigMax, opp)
        # 漲不動／跌不動：連續幾格沒創新高（連內 = 新低）
        hw, lw = x[8], x[9]
        if r.ext2 is None or (hw > r.ext2 if r.side == "o" else lw < r.ext2):
            r.ext2 = hw if r.side == "o" else lw; r.stallN = 0; r.stalled = False
        else:
            r.stallN += 1
        r.stallMax = max(r.stallMax, r.stallN)
        r.n += 1; r.vol += x[3]; r.t = x[0]; r.pc = x[4]; r.avg5 = x[5]; r.cs.append((x[0], x[3]))
        r.ratio = r.vol / r.n / x[5] if x[5] else None
        if r.ratio is not None:
            r.maxRatio = max(r.maxRatio or 0, r.ratio)
        r.spike = r.ratio is not None and r.ratio >= opt.get("m", 3)
        if not r.lit and r.n >= opt.get("n", 10) and r.spike:   # 網頁的點燈（lamp 打勾時）：連次≥10 且 均量比≥3
            r.lit = True
        if not r.stalled and r.lit and r.stallN >= opt.get("stall", 6):
            r.stalled = True

    def close(r):
        fin(r)
        runs.append(r)
        if r.n >= DT_WAVE_N:
            prev[r.side] = r

    for sl in slots:
        s, o, i, v, p = sl[:5]
        bo, bi, hw, lw = (sl[5], sl[6], sl[7], sl[8]) if len(sl) >= 9 else (0, 0, p, p)
        d9 = s - s % 86400 + 9 * 3600
        el = (min(s, d9 + 16500) - d9) // DT_SEC
        avg5 = cum / el if el >= 12 and cum > 0 else None
        cum += v
        side = "o" if o > i else "i" if i > o else None
        x = (s, o, i, v, p, avg5, bo, bi, hw, lw)
        if not side:
            if run:
                add(run, x, False)
            continue
        if not run:
            run = Run(side, s, p, prev[side]); add(run, x, True); continue
        if side == run.side:
            for y in pend:
                run.ins += y[3]; run.insN += 1
            pend = []
            add(run, x, True)
            continue
        pend.append(x)
        add(run, x, False)
        recent = sum(c[1] for c in run.cs[-round(W / DT_SEC):])
        if sum(y[3] for y in pend) >= B * recent:
            run.ov -= sum(y[1] for y in pend); run.iv -= sum(y[2] for y in pend)
            pv = sum(y[3] for y in pend)
            run.flipVol = pv; run.flipStr = pv / (run.vol / run.n) if run.n and run.vol else None   # 竭盡強度
            run.p = run.pc
            run.flip_t, run.flip_p = s + DT_SEC, p   # 這一刻才知道上一段結束了
            close(run)
            run = Run(side, pend[0][0], pend[0][4], prev[side])
            for y in pend:
                add(run, y, True)
            pend = []
    if run:
        fin(run)
        run.pend = sum(y[3] for y in pend)
        runs.append(run)   # 收盤時還在進行中（flip_t = None）
    return runs


def fin(r):
    tot = r.ov + r.iv
    r.share = (r.ov if r.side == "o" else r.iv) / tot if tot else None
    tt = r.t if r.t is not None else r.start
    dur = tt - r.start + DT_SEC
    rec = sum(c[1] for c in r.cs if c[0] > tt - 60)
    r.shrink = rec / (r.vol / dur * 60) if dur >= 120 and r.vol else None
    ps = r.prevSame
    r.ext = r.lo if r.side == "i" else r.hi
    r.wave = ps.wave + 1 if ps and ((r.lo < ps.ext) if r.side == "i" else (r.hi > ps.ext)) else 1
    r.vsPrev = r.vol / ps.vol if ps and ps.vol else None
