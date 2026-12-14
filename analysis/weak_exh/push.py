"""每顆基本燈（平衡 / 嚴格 的買盤燈 = 連外段被反方向格打斷那刻）算「這一推 vs 同一段拉升前面幾推」：
  波段起點 = 過去 45 分最低點（跟 dtStrong 一樣，盤中算得出來）；leg = 現在最高離起點幾 %
  前面幾推 = 波段起點之後、這段之前結束的連外段（推幅 ≥0.3%）
  這推：mv 推幅%、vol 連量、n 連次、vp 占今日%、str 竭盡強度；newhi = 這推比前面波段最高多推了幾 %
  比值：mv_r = 這推推幅 ÷ 前面最大推幅；vol_r = 這推連量 ÷ 那一推連量；eff_r = (推幅/連量) ÷ (那推的)；
        mv_last = 這推 ÷ 上一推；vol_last 同理；k = 第幾推
  另外存事後標籤（在頂 / 漲不動 / 再創高 / 勝 / r15）"""
from base import *
rows = []
for key, D in DAYS.items():
    for m in ("bal", "strict"):
        runs = [r for r in D.runs[m] if r[0] == "o"]
        for e in D.ev[m]:
            if e["side"] != "o" or e["kind"] != "exh": continue
            t = e["t"]; j = np.searchsorted(D.ts, t + 5, side="right") - 1
            j0 = np.searchsorted(D.ts, t - 2700)
            a = j0 + int(np.argmin(D.lw[j0:j + 1])); low = D.lw[a]; t_low = D.ts[a] - 5
            hh = D.hw[a:j + 1].max(); leg = (hh - low) / D.ref * 100
            prev = [r for r in runs if r[1] >= t_low - 5 and r[2] < e["from"]]
            P = [dict(mv=(r[4] - r[3]) / D.ref * 100, vol=r[7], n=r[6], t=r[2], hh=r[4]) for r in prev]
            P = [p for p in P if p["mv"] >= 0.3]
            # 這推開始前的波段最高
            js = np.searchsorted(D.ts, e["from"] + 5, side="right") - 1
            hi_pre = D.hw[a:js].max() if js > a else low
            cur_hh = D.px[j] + e["mv"] * 0 if False else None
            d = dict(key=key, part=part(key), mode=m, t=t, mv=e["mv"], vol=e["vol"], n=e["n"], vp=e["vp"], str=e["str"], again=e["again"],
                     leg=leg, k=len(P) + 1, newhi=(hh - hi_pre) / D.ref * 100, minute=(int(t) % 86400 - 9 * 3600) / 60,
                     from_open=(D.px[j] - D.px[0]) / D.ref * 100, chg=(D.px[j] - D.ref) / D.ref * 100)
            if P:
                big = max(P, key=lambda p: p["mv"]); last = P[-1]
                d.update(mv_r=e["mv"] / big["mv"], vol_r=e["vol"] / big["vol"], eff_r=(e["mv"] / e["vol"]) / (big["mv"] / big["vol"]),
                         mv_last=e["mv"] / last["mv"], vol_last=e["vol"] / last["vol"], n_r=e["n"] / big["n"], big_mv=big["mv"],
                         first_mv=P[0]["mv"], first_vol=P[0]["vol"])
            o = D.outcome(t)
            # 也算有沒有在「一段真拉升」的頂
            d.update(o)
            rows.append(d)
R = pd.DataFrame(rows)
# 一段真拉升的頂
RL = pd.read_pickle("cache/rallies.pkl")
def at_rally_top(r):
    D = DAYS[r.key]; g = RL[(RL.key == r.key) & RL.real]
    return bool(((abs(g.t1 - r.t) <= 300) & (abs(g.p1 - r.p) <= 0.6 * D.ref / 100)).any())
R["rtop"] = R.apply(at_rally_top, axis=1)
R.to_pickle("cache/push.pkl")
print(R.groupby("mode").agg(n=("t", "size"), 在頂=("top", "mean"), 拉升頂=("rtop", "mean"), 漲不動=("stall", "mean"), 再創高=("cont", "mean")).round(3))
