"""異常大單（牆）事件研究（willy：委賣掛很大單像壓力 → 先往下跌幾檔 → 突然爆拉、拉過那個大單檔位）
牆 = 某一檔掛單 ≥ W × 今天每檔中位數，而且 ≥ 3 倍同側其他四檔平均（鶴立雞群）；同側同價位 2 分鐘內不重算。
之後 10 分鐘逐秒追蹤：
  被吃掉（突破）= 成交價 > 牆價，或委賣一檔已經在牆價之上（那一檔整個成交掉）
  被抽掉 = 價格還沒碰到，牆價還在五檔裡但量剩不到 3 成
  還在 = 都沒有
  突破前先往反方向跌（漲）了幾檔、突破之後 1/3/5 分鐘（中價）報酬、突破後 10 分鐘內有沒有再推 1%
委買牆鏡像（往上彈幾檔 → 殺破）。報酬一律用中價 (買一+賣一)/2，避免成交價在買賣價跳來跳去。"""
import os, pickle, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
G = pickle.load(open(os.path.join(HERE, "cache", "g1s.pkl"), "rb"))
rows = []
for key, df in G.items():
    a = df.attrs; n = len(df)
    v = df.valid.values
    mid = np.where(v, (df.bp1.values + df.ap1.values) / 2, np.nan); mid = pd.Series(mid).ffill().bfill().values
    px = df.px.values.astype(float); tk = df.tk.values; t = df.t.values
    for side in ("ask", "bid"):
        s = "a" if side == "ask" else "b"
        Q = df[[f"{s}{k}" for k in range(1, 6)]].values.astype(float)
        P = df[[f"{s}p{k}" for k in range(1, 6)]].values.astype(float)
        mx = Q.max(1); lev = Q.argmax(1)
        oth = (Q.sum(1) - mx) / 4
        for W in (5,):
            cand = np.where(v & (mx >= W) & (mx >= 3 * np.maximum(oth, 0.05)) & ((t % 86400) >= 9 * 3600 + 120) & ((t % 86400) <= 13 * 3600 + 10 * 60))[0]
            last = {}
            for i in cand:
                wp = P[i, lev[i]]; q0 = mx[i]
                if wp <= 0: continue
                if wp in last and t[i] - last[wp] < 120: last[wp] = t[i]; continue
                last[wp] = t[i]
                end = min(n, i + 601)
                fate, j_end = "還在", None
                for j in range(i + 1, end):
                    if not v[j]: continue
                    if side == "ask":
                        brk = px[j] > wp or P[j, 0] > wp
                    else:
                        brk = px[j] < wp or P[j, 0] < wp
                    if brk: fate, j_end = "突破", j; break
                    inbook = np.where(P[j] == wp)[0]
                    if len(inbook) and Q[j, inbook[0]] < 0.3 * q0: fate, j_end = "抽掉", j; break
                    if not len(inbook) and (P[j, 4] - wp) * (1 if side == "ask" else -1) > 0 and False: pass
                sg = 1 if side == "ask" else -1   # 對委賣牆來說「往上」= 突破方向
                seg = mid[i:(j_end if j_end else end) + 1]
                pre_dip = (mid[i] - seg.min()) / tk[i] if side == "ask" else (seg.max() - mid[i]) / tk[i]
                r = dict(key=key, day=a["day"], code=a["code"], name=a["name"], side=side, t=t[i], q=q0, lev=int(lev[i]),
                         dist=abs(wp - mid[i]) / tk[i], wp=wp, mid0=mid[i], tkp=tk[i] / mid[i] * 100, fate=fate,
                         wait=(j_end - i) if j_end else np.nan, pre_dip=pre_dip, train=a["day"] <= "20261113")
                for w in (60, 180, 300, 600):
                    k = min(n - 1, i + w); r[f"g{w}"] = (mid[k] / mid[i] - 1) * 100 * sg   # 從牆出現算、往突破方向的報酬
                if fate == "突破":
                    e = j_end
                    for w in (60, 180, 300):
                        k = min(n - 1, e + w); r[f"a{w}"] = (mid[k] / mid[e] - 1) * 100 * sg
                    seg2 = mid[e:min(n, e + 601)] * sg
                    r["run10"] = (seg2.max() / (mid[e] * sg) - 1) * 100 if sg == 1 else (1 - (seg2.max() / (mid[e] * sg))) * -100
                    r["run10"] = ((mid[e:min(n, e + 601)].max() / mid[e] - 1) if sg == 1 else (1 - mid[e:min(n, e + 601)].min() / mid[e])) * 100
                    r["dd10"] = ((1 - mid[e:min(n, e + 601)].min() / mid[e]) if sg == 1 else (mid[e:min(n, e + 601)].max() / mid[e] - 1)) * 100
                rows.append(r)
    print(key, len(rows), flush=True)
W = pd.DataFrame(rows)
W.to_pickle(os.path.join(HERE, "cache", "walls.pkl"))
print(W.groupby(["side", "fate"]).size())
