"""放空（純走勢）＋ 做多當沖 策略回測：熱門池 / AI 池 1 分K，2026/2/2~12/11"""
import os, sys, numpy as np, pandas as pd
from multiprocessing import Pool
from lib import *
MK = None
def W(i):  # 時段
    return "W1早盤" if i < 120 else ("W2中盤" if i < 210 else "W3尾盤")

def run_file(f):
    global MK
    if MK is None: MK = mkt()
    pool, code = os.path.basename(f)[:-4].split("_")
    dates, G, M = load(f); rows = []
    for k in range(len(dates)):
        m = M[k]; ds = dates[k]
        if m[MI["val_p"]] < 1 or m[MI["pc"]] < 10: continue
        mk = MK.get(ds)
        if mk is None: continue
        if not (m[0] * 0.895 <= m[MI["low"]] and m[MI["high"]] <= m[0] * 1.105): continue   # 除權減資/新股等沒有正常漲跌幅的日子
        d = Day(G[k], m); pc = d.pc; O, H, L, C, V, VW = d.O, d.H, d.L, d.C, d.V, d.VW
        HODc = np.maximum.accumulate(H); LODc = np.minimum.accumulate(L)
        prevLU = m[MI["nlu_p"]] >= 1; gap = m[MI["gap"]]
        base = dict(pool=pool, code=code, date=ds, gap=round(gap, 2), plu=int(m[MI["nlu_p"]]), ret_p=round(m[MI["ret_p"]], 2), val_p=round(m[MI["val_p"]], 1))
        cumV = np.cumsum(V); v20 = m[MI["v20"]]
        def tags(i):
            if i == 0:
                return dict(et=0, r_pc=np.nan, mk_pc=np.nan, mk_op=np.nan, r_op=np.nan, abv=np.nan, dhod=np.nan, dlod=np.nan, cvr=np.nan, rng=np.nan, ret5p=round(m[MI["ret5p"]], 1))
            j = i - 1
            return dict(cvr=round(cumV[j] / v20, 2) if v20 > 0 else np.nan, rng=round((HODc[j] / LODc[j] - 1) * 100, 2), ret5p=round(m[MI["ret5p"]], 1),et=i, r_pc=round((C[j] / pc - 1) * 100, 2), mk_pc=round(mk[j], 2), mk_op=round(mk[j] - mk[0], 2),
                        r_op=round((C[j] / O[0] - 1) * 100, 2), abv=int(C[j] > VW[j]), dhod=round((HODc[j] / C[j] - 1) * 100, 2),
                        dlod=round((C[j] / LODc[j] - 1) * 100, 2))
        def emit(rule, side, i, st=None, **kw):
            if i is None or i >= 265: return
            t = tags(i); px0 = O[i]
            if side > 0 and px0 >= d.lim - 1e-9: return
            if side < 0 and px0 <= d.ldn + 1e-9: return
            ex = []
            if side < 0:
                hod = HODc[i - 1] if i > 0 else H[0]
                ex = [("close", None, None), ("s15", px0 * 1.015, None), ("s3", px0 * 1.03, None), ("hod", max(hod, px0 * 1.005) + tick(hod), None), ("hod_t13", max(hod, px0 * 1.005) + tick(hod), None, 240)]
                if st is not None and st > px0: ex += [("st", st, None), ("st_tp2", st, 2.0)]
            else:
                sl = px0 * 0.99
                ex = [("tp18", sl, 1.8), ("tp25", sl, 2.5), ("tp30", sl, 3.0), ("sl1_cl", sl, None), ("tp25_t11", sl, 2.5, 120)]
                if st is not None and st < px0: ex += [("st_tp25", st, 2.5)]
            seg = slice(i, 269)
            mfe = (H[seg].max() / px0 - 1) * 100 if side > 0 else (1 - L[seg].min() / px0) * 100
            mae = (L[seg].min() / px0 - 1) * 100 if side > 0 else (1 - H[seg].max() / px0) * 100
            for xx in ex:
                xn, stop, tp = xx[:3]; tx = xx[3] if len(xx) > 3 else None
                if tx is not None and tx <= i + 5: continue
                o = sim(d, side, i, px0, stop, tp, tex=tx)
                if o is None: continue
                rows.append(dict(base, rule=rule, side=side, exit=xn, r=round(o[0], 3), why=o[1], xt=o[2], stp=round((stop / px0 - 1) * 100 * side * -1, 2) if stop else np.nan,
                                 mfe=round(mfe, 2), mae=round(mae, 2), **t, **kw))
        n5 = 54
        # ================= 放空 =================
        # S0 定時空、收盤補（基準；之後用 tag 切「抗跌股」）
        for t0 in (60, 120, 150, 180, 210, 240):
            emit(f"S0_{hm(t0)}", -1, t0)
        # S1 均價線：第一次跌破 / 碰均價收不上 / 站回後再跌破；每個時段各取第一個訊號
        above_n = 0; brk1 = False; reclaim = False; bhi = 0; done = set(); firstdone = set()
        for kk in range(3, 53):
            e = 5 * kk + 4; i = e + 1
            if i > 260: break
            w = W(i); hi = HODc[e]
            if C[e] > VW[e]:
                above_n += 1
                if brk1: reclaim = True
                continue
            # 收在均價下
            if not brk1:
                if above_n >= 3:
                    brk1 = True; bhi = d.h5[kk]
                    if w not in firstdone: firstdone.add(w); emit("S1F_首破均價_" + w, -1, i, st=hi + tick(hi))
                continue
            bhi = max(bhi, d.h5[kk])
            touch = d.h5[kk] >= d.vw5[kk] * 0.998
            if reclaim and ("B" + w) not in done:
                done.add("B" + w); emit("S1B_站回再破_" + w, -1, i, st=max(bhi, d.h5[kk]) + tick(hi))
                reclaim = False
            elif touch and not reclaim and ("A" + w) not in done:
                done.add("A" + w); emit("S1A_碰均價收不上_" + w, -1, i, st=d.h5[kk] + tick(d.h5[kk]), blk=int(d.c5[kk] < d.o5[kk]))
            if reclaim: reclaim = False
        # S2 抗跌股：大盤代理弱、個股在昨收上且站上均價 → 之後第一次收破均價空
        for t0, nm in ((90, "10:30"), (150, "11:30"), (210, "12:30")):
            j = t0 - 1
            if mk[j] <= -0.5 and C[j] >= pc and C[j] > VW[j]:
                for kk in range(t0 // 5, 53):
                    e = 5 * kk + 4
                    if e + 1 > 260: break
                    if C[e] < VW[e]:
                        emit(f"S2_抗跌股破均價_{nm}起", -1, e + 1, st=HODc[e] + tick(HODc[e])); break
        # S3 創新高但量縮（低於當日 5 分平均量）→ 之後 6 根內收破該根低點空；對照組：爆量創高
        for kk in range(12, 50):
            if d.h5[kk] > d.h5[:kk].max():
                av = d.v5[:kk].mean(); lowv = d.v5[kk] < av; hiv = d.v5[kk] > 2 * av
                if not (lowv or hiv): continue
                nm = "S3_量縮創高後破低" if lowv else "S3c_爆量創高後破低"
                for k2 in range(kk + 1, min(kk + 7, 53)):
                    if d.h5[k2] > d.h5[kk]: break
                    if d.c5[k2] < d.l5[kk]:
                        h = HODc[5 * k2 + 4]; emit(nm, -1, 5 * k2 + 5, st=h + tick(h)); break
                break_flag = True
                break
        # S4 盤中 60 分鐘窄幅盤整後跌破（10:30 後）
        for kk in range(18, 50):
            hi12 = d.h5[kk - 12:kk].max(); lo12 = d.l5[kk - 12:kk].min()
            if (hi12 / lo12 - 1) * 100 <= 1.2 and d.c5[kk] < lo12:
                emit("S4_窄幅盤整跌破", -1, 5 * kk + 5, st=hi12 + tick(hi12), abv12=int(lo12 > d.vw5[kk - 1])); break
        # S6 1 分K 爆量長上影創高（10:00 後）→ 下一分鐘空，停損該高
        for j in range(60, 240):
            if H[j] >= HODc[j] and j > 0 and H[j] > HODc[j - 1]:
                av = V[max(0, j - 30):j].mean()
                rng = H[j] - L[j]
                if av > 0 and V[j] >= 6 * av and rng > 0 and (H[j] - max(O[j], C[j])) >= 0.5 * rng:
                    emit("S6_1分爆量長上影創高", -1, j + 1, st=H[j] + tick(H[j])); break
        # ================= 做多 =================
        # L0 基準：開盤買 / 09:30 買
        emit("L0_開盤買", 1, 0); emit("L0_0930買", 1, 30)
        # L1 前日漲停 開盤買（開盤沒鎖）
        if prevLU: emit("L1_前日漲停開盤買", 1, 0)
        # L2 開盤拉回守第一根 5 分低（先上拉 ≥1%），再收過回檔那根高 → 買（10:30 前）
        lo0, hi0 = d.l5[0], d.h5[0]
        if (HODc[4] / O[0] - 1) * 100 >= 1.0 or True:
            pulled = -1
            for kk in range(1, 18):
                if d.l5[kk] < lo0 - 1e-9: break
                runup = (HODc[5 * kk + 4] / O[0] - 1) * 100
                if pulled < 0 and runup >= 1.0 and d.l5[kk] <= lo0 * 1.005: pulled = kk; continue
                if pulled >= 0:
                    if d.l5[kk] < d.l5[pulled]: pulled = kk; continue
                    if d.c5[kk] > d.h5[pulled]:
                        emit("L2_守首根5分低再攻", 1, 5 * kk + 5, st=lo0 - tick(lo0)); break
        # L2m 1 分K 版：首分鐘低點，前 30 分內
        lo1 = L[0]; pulled = -1
        for j in range(1, 30):
            if L[j] < lo1 - 1e-9: break
            runup = (HODc[j] / O[0] - 1) * 100
            if pulled < 0 and runup >= 1.0 and L[j] <= lo1 * 1.003: pulled = j; continue
            if pulled >= 0:
                if L[j] < L[pulled]: pulled = j; continue
                if C[j] > H[max(pulled - 2, 0):pulled + 1].max():
                    emit("L2m_守首分鐘低再攻", 1, j + 1, st=lo1 - tick(lo1)); break
        # L3 開盤 15 分區間帶量突破（10:30 前、均價上）
        hi15 = d.h5[:3].max()
        for kk in range(3, 18):
            if d.c5[kk] > hi15:
                if d.v5[kk] >= d.v5[:kk].mean() and d.c5[kk] > d.vw5[kk]:
                    emit("L3_15分區間帶量突破", 1, 5 * kk + 5, st=d.l5[kk] - tick(d.l5[kk]))
                break
        # L4 強勢股（曾漲 ≥2%、一路在均價上）回測均價收紅 → 買（09:30~12:00）
        okabv = True
        for kk in range(3, 36):
            e = 5 * kk + 4
            if (HODc[e] / pc - 1) * 100 >= 2 and kk >= 6 and d.l5[kk] <= d.vw5[kk] * 1.003 and d.c5[kk] > d.vw5[kk] and d.c5[kk] > d.o5[kk] and okabv:
                emit("L4_強勢回測均價收紅", 1, e + 1, st=d.l5[kk] - tick(d.l5[kk])); break
            if d.c5[kk] < d.vw5[kk]: okabv = False
        # L5 開低 ≤-1.5% 後帶量收復平盤（10:30 前）
        if gap <= -1.5:
            for kk in range(1, 18):
                if d.c5[kk] > pc:
                    if d.v5[kk] >= d.v5[:kk].mean(): emit("L5_開低帶量收復平盤", 1, 5 * kk + 5, st=LODc[5 * kk + 4] - tick(pc))
                    break
        # L6 旗形：漲 ≥3% 後 4 根窄幅（≤1.2%）都在均價上，收過旗形高 → 買（09:30~12:00）
        for kk in range(6, 36):
            e = 5 * kk + 4
            hh = d.h5[kk - 4:kk].max(); ll = d.l5[kk - 4:kk].min()
            if (C[5 * kk - 1] / pc - 1) * 100 >= 3 and (hh / ll - 1) * 100 <= 1.2 and (d.c5[kk - 4:kk] > d.vw5[kk - 4:kk]).all() and d.c5[kk] > hh:
                emit("L6_旗形突破", 1, e + 1, st=ll - tick(ll)); break
        # L7 第一次碰 +7%（12:00 前）→ 追到漲停
        w = np.where(H[:180] >= pc * 1.07)[0]
        if len(w) and C[max(w[0] - 1, 0)] < pc * 1.07 and w[0] >= 1:
            j = w[0]; av = V[max(0, j - 30):j].mean()
            emit("L7_首次碰7%追", 1, j + 1, vr=round(V[j] / av, 1) if av > 0 else np.nan)
        # L8 相對強勢：09:30 大盤代理 ≤-0.5%、個股 ≥+1% 且均價上 → 之後突破當日高買（10:30 前）
        if mk[29] <= -0.5 and C[29] >= pc * 1.01 and C[29] > VW[29]:
            h0 = HODc[29]; w = np.where(H[30:90] > h0)[0]
            if len(w): emit("L8_弱盤中強勢股創高", 1, 30 + w[0] + 1)
        # L9 前日強收（漲 5~9.3% 收在最高附近、非漲停），今突破首根 5 分高（10:00 前）
        ph = m[MI["ph"]]
        if 5 <= m[MI["ret_p"]] < 9.3 and pc >= ph * 0.99:
            for kk in range(1, 12):
                if d.c5[kk] > hi0: emit("L9_前日強收突破首根高", 1, 5 * kk + 5, st=lo0 - tick(lo0)); break
        # L10 午後帶量創當日新高（12:00~13:00、當日漲 2~8%）
        for kk in range(36, 48):
            e = 5 * kk + 4
            if d.c5[kk] > d.h5[:kk].max() and d.v5[kk] >= 1.5 * d.v5[:kk].mean() and 2 <= (C[e] / pc - 1) * 100 <= 8:
                emit("L10_午後帶量創高", 1, e + 1); break
        # L11 開高 2~6% 回測昨收附近不破，收回開盤價上 → 買（10:30 前）
        if 2 <= gap <= 6:
            tested = False
            for kk in range(0, 18):
                if d.l5[kk] < pc * 0.997: break
                if d.l5[kk] <= pc * 1.008: tested = True; continue
                if tested and d.c5[kk] > O[0]:
                    emit("L11_開高回測平盤不破", 1, 5 * kk + 5, st=pc * 0.997); break
        # L12 急殺 V 轉：10:30 前跌 ≥5%，1 分爆量長下影，下一分收過該根高 → 買
        for j in range(5, 90):
            if (L[j] / pc - 1) * 100 <= -5 and L[j] <= LODc[j]:
                av = V[max(0, j - 30):j].mean(); rng = H[j] - L[j]
                if av > 0 and V[j] >= 4 * av and rng > 0 and (min(O[j], C[j]) - L[j]) >= 0.5 * rng and C[j + 1] > H[j]:
                    emit("L12_急殺爆量V轉", 1, j + 2, st=L[j] - tick(L[j])); break
        # L13 開低 ≤-3% 開盤買（均值回歸）、L13b 等第一根 5 分K 收紅再買
        if gap <= -3:
            emit("L13_開低3%開盤買", 1, 0)
            if d.c5[0] > d.o5[0]: emit("L13b_開低3%首根收紅買", 1, 5, st=d.l5[0] - tick(d.l5[0]))
        # S7 開高 ≥2%：跌破開盤價後反彈碰開盤價收不上 → 空（09:15~12:00）
        if gap >= 2:
            under = False
            for kk in range(3, 36):
                if d.c5[kk] < O[0]: under = True
                if under and d.h5[kk] >= O[0] * 0.998 and d.c5[kk] < O[0]:
                    emit("S7_開高破開盤反彈不過", -1, 5 * kk + 5, st=HODc[5 * kk + 4] + tick(HODc[5 * kk + 4])); break
        # L13 前日漲停：開盤拉回守首根 5 分低再攻（使用者兩個想法合併）→ 用 L2 tag plu 切
    return rows

if __name__ == "__main__":
    fs = files("HOT") + files("AI")
    out = []
    with Pool(4) as p:
        for i, r in enumerate(p.imap_unordered(run_file, fs, chunksize=4)):
            out += r
            if i % 100 == 0: print(i, len(out), flush=True)
    T = pd.DataFrame(out)
    T.to_pickle(os.path.join(HERE, "cache", "trades.pkl"))
    print(T.shape); print(T.groupby(["pool", "rule"]).size().unstack(0))
