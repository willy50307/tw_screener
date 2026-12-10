"""回推「買盤竭盡／賣盤竭盡」：拿五格看盤全部錄影跑當沖神器引擎（dt_engine.py = daytrade.js 的 Python 版），
看日內轉折點前後的連次／連量／占比／量縮比／波數／量比上波／均量比長什麼樣子，跟「推完還繼續」的段比。

事件 = 每一段 n ≥ 5（算得上一波）的連續，被反方向量打斷、確認翻轉的那一刻（flip_t）。
  外盤段結束 → 買盤竭盡候選 → 放空方向；內盤段結束 → 賣盤竭盡候選 → 做多方向。
  進場價 = 翻轉那格最後成交價；之後 1/3/5/15 分鐘的價格變化（照訊號方向，正 = 對）。
  只用 flip_t 以前就知道的數字當特徵，不偷看未來。
轉折標記（事後才知道，只拿來分組描述）：翻轉後價格先反向走 ≥ TURN_PCT 才回到段的極值 = 真轉折，否則 = 續行。
輸出到 out/。
"""
import os, pickle, math, collections
import numpy as np, pandas as pd
from dt_engine import slots5, dt_calc

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)
CLOSE = 13 * 3600 + 30 * 60 + 5
TURN_PCT = 1.0          # 真轉折：翻轉後先反向 1%
HORIZ = [1, 3, 5, 15]   # 分鐘
TRAIN_END = "20261110"  # 以前的日子找規則，之後的日子驗證
MODE = os.environ.get("DT_MODE", "brk50")   # brk50 = 量打斷 50%（預設）；orig = 小哥原版一格就翻號
OPT = dict(brk=0 if MODE == "orig" else 50, win=30, m=3, n=10, bigQ=50, bigX=1, stall=6)
SUF = "" if MODE == "brk50" else "_" + MODE


def tick_size(p):
    return 0.01 if p < 10 else 0.05 if p < 50 else 0.1 if p < 100 else 0.5 if p < 500 else 1 if p < 1000 else 5


def hm(s):
    return "%02d:%02d:%02d" % (s % 86400 // 3600, s % 3600 // 60, s % 60)


def main():
    data = pickle.load(open(os.path.join(HERE, "cache", "ticks.pkl"), "rb"))
    names = {}
    for (day, c), v in data.items():
        if v["name"]:
            names[c] = v["name"]
    rows, cover, series = [], [], {}
    for (day, code), v in sorted(data.items()):
        tk = [t for t in v["ticks"] if t[0] % 86400 <= CLOSE]
        if not tk:
            continue
        t0, t1 = tk[0][0] % 86400, tk[-1][0] % 86400
        ok = len(tk) >= 1500 and t0 <= 9 * 3600 + 300 and t1 >= 10 * 3600 + 30 * 60
        cover.append(dict(day=day, code=code, name=names.get(code, ""), ticks=len(tk), first=hm(t0), last=hm(t1), used=ok))
        if not ok:
            continue
        sl = slots5(tk)
        # 每 5 秒的最後價（沒成交的格子沿用前一格），算未來報酬用
        ts = np.array([s[0] for s in sl]); px = np.array([s[4] for s in sl], float)
        hi_cum = np.maximum.accumulate(px); lo_cum = np.minimum.accumulate(px)
        vol_day = sum(s[3] for s in sl)
        runs = dt_calc(sl, OPT)
        # 對照組：同一檔同一天，任何一格隨便進場（做多）之後 h 分鐘的平均報酬（扣掉這個 = 比亂進場多賺多少）
        base = {}
        for h in HORIZ:
            jj = np.searchsorted(ts, ts + h * 60, side="right") - 1
            okb = (ts % 86400 + 5 + h * 60 <= CLOSE)
            base[h] = float(((px[jj] - px) / px * 100)[okb].mean()) if okb.any() else 0.0
        series[(day, code)] = (ts, px, [(r.side, r.start, r.t, r.flip_t, r.n, r.vol) for r in runs])
        for k, r in enumerate(runs):
            if r.flip_t is None or r.n < 5:
                continue
            sgn = -1 if r.side == "o" else 1      # 外盤段結束 → 空；內盤段結束 → 多
            e = r.flip_p
            j0 = np.searchsorted(ts, r.flip_t - 5, side="right") - 1   # 翻轉那格
            rec = dict(day=day, code=code, name=names.get(code, ""), side="外" if r.side == "o" else "內",
                       start=hm(r.start), end=hm(r.t), flip=hm(r.flip_t), tod=(r.flip_t % 86400 - 9 * 3600) / 60,
                       n=r.n, vol=r.vol, vol_pct_day=r.vol / vol_day * 100, ratio=r.ratio, maxRatio=r.maxRatio,
                       share=r.share, shrink=r.shrink, wave=r.wave, vsPrev=r.vsPrev, lit=int(r.lit),
                       big=r.big, bigMax=r.bigMax, big_rel=r.bigMax / (r.vol / r.n) if r.n and r.vol else 0, stall_end=r.stallN, stall_max=r.stallMax, stalled=int(r.stalled),
                       flipVol=r.flipVol, flipStr=r.flipStr,
                       ins_pct=r.ins / (r.vol + r.ins) * 100 if r.vol + r.ins else 0,
                       dur_min=(r.t - r.start + 5) / 60, p0=r.p0, pend=r.p, hi=r.hi, lo=r.lo, entry=e,
                       move_pct=(r.p - r.p0) / r.p0 * 100 * (1 if r.side == "o" else -1),   # 這段往主動方向推了幾 %
                       ticks_move=(r.hi - r.lo) / tick_size(r.p0),
                       giveback_pct=((r.hi - e) / r.hi * 100) if r.side == "o" else ((e - r.lo) / r.lo * 100),  # 翻轉時已經從極值退多少
                       )
            # 段的極值是不是今天到目前的日高／日低（推到新高後竭盡）
            jst = np.searchsorted(ts, r.start, side="left")
            before = px[:jst]
            if r.side == "o":
                rec["day_ext"] = int(len(before) == 0 or r.hi >= before.max())
            else:
                rec["day_ext"] = int(len(before) == 0 or r.lo <= before.min())
            rec["pos_in_range"] = (e - lo_cum[j0]) / (hi_cum[j0] - lo_cum[j0]) if hi_cum[j0] > lo_cum[j0] else 0.5
            # 前一段（反方向）的連次、量，跟這段比
            pr = runs[k - 1] if k > 0 else None
            rec["prev_n"] = pr.n if pr else None
            rec["vs_opp"] = r.vol / pr.vol if pr and pr.vol else None
            # 下一段（翻轉後那段）的資料（事後）
            nx = runs[k + 1] if k + 1 < len(runs) else None
            rec["next_n"] = nx.n if nx else None
            rec["next_vol"] = nx.vol if nx else None
            # 未來報酬
            for h in HORIZ:
                j = np.searchsorted(ts, r.flip_t + h * 60 - 5, side="right") - 1   # flip_t + h 分鐘以前最後一格
                ok_h = r.flip_t % 86400 + h * 60 <= CLOSE and ts[-1] >= r.flip_t + h * 60 - 60
                rec[f"r{h}"] = sgn * (px[j] - e) / e * 100 if ok_h else None
                rec[f"x{h}"] = rec[f"r{h}"] - sgn * base[h] if ok_h else None   # 扣掉同檔同日亂進場的漂移
            j15 = np.searchsorted(ts, r.flip_t + 15 * 60 - 5, side="right")
            seg = px[j0 + 1:j15]
            if len(seg):
                fav = (seg.max() - e) if sgn > 0 else (e - seg.min())
                adv = (e - seg.min()) if sgn > 0 else (seg.max() - e)
                rec["mfe15"] = fav / e * 100; rec["mae15"] = adv / e * 100
            # 真轉折 / 續行：翻轉後先反向 TURN_PCT（從段極值算），還是先回到段極值之外
            ext = r.hi if r.side == "o" else r.lo
            lab = None
            for q in px[j0 + 1:]:
                if (r.side == "o" and q > ext) or (r.side == "i" and q < ext):
                    lab = "續行"; break
                if (r.side == "o" and q <= ext * (1 - TURN_PCT / 100)) or (r.side == "i" and q >= ext * (1 + TURN_PCT / 100)):
                    lab = "轉折"; break
            rec["label"] = lab or "盤整"
            rows.append(rec)
    df = pd.DataFrame(rows)
    pickle.dump(series, open(os.path.join(HERE, "cache", f"series{SUF}.pkl"), "wb"))
    pd.DataFrame(cover).to_csv(os.path.join(OUT, "coverage.csv"), index=False, encoding="utf-8-sig")
    df.to_csv(os.path.join(OUT, f"events_all{SUF}.csv"), index=False, encoding="utf-8-sig")
    print(len(df), "events", df.groupby(["side", "label"]).size())
    return df


if __name__ == "__main__":
    main()
