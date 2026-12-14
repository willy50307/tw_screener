"""每顆平衡／嚴格基本燈多算幾個特徵（都只用亮燈當下以前的資料）：
  pb      = 前高（這推開始前的波段最高）之後回檔多深 %
  gap_hi  = 這推的最高 離 前高 還差幾 %（負 = 已經過前高）
  dayhi   = 這推最高 離 今日最高（到現在）幾 %（0 = 今天新高）
  vwap    = 現價 離 均價線 %（以昨收算）
  speed   = 這推推幅 ÷ 這推花幾分鐘
  rise_pb = 從回檔低點拉到現在幾 %
  tleg    = 波段起點到現在幾分鐘
  vol_x   = 這推每格量 ÷ 今天每格平均量
  run_ratio = 這推推幅 ÷ 波段
  bigK    = 這推是不是波段裡推幅最大的"""
from base import *
P = pd.read_pickle("cache/push.pkl")
ex = []
for r in P.itertuples():
    D = DAYS[r.key]; ref = D.ref
    j = np.searchsorted(D.ts, r.t + 5, side="right") - 1
    j0 = np.searchsorted(D.ts, r.t - 2700); a = j0 + int(np.argmin(D.lw[j0:j + 1]))
    e = next(x for x in D.ev[r.mode] if x["t"] == r.t and x["side"] == "o" and x["kind"] == "exh")
    js = np.searchsorted(D.ts, e["from"] + 5, side="right") - 1
    if js > a:
        ih = a + int(np.argmax(D.hw[a:js])); hpre = D.hw[ih]; lpb = D.lw[ih:js + 1].min()
    else: hpre = lpb = D.lw[a]
    hrun = D.hw[js:j + 1].max(); S = np.array(L_ := None) if False else None
    o = L[r.key]["slots"]
    vol = np.array([s[4] for s in o[:j + 1]], float); px = D.px[:j + 1]
    vw = (vol * px).sum() / max(vol.sum(), 1)
    ex.append(dict(pb=(hpre - lpb) / ref * 100, gap_hi=(hpre - hrun) / ref * 100, dayhi=(D.hw[:j + 1].max() - hrun) / ref * 100,
                   vwap=(D.px[j] - vw) / ref * 100, speed=r.mv / max((r.t - e["from"]) / 60, 0.5), rise_pb=(D.px[j] - lpb) / ref * 100,
                   tleg=(r.t - D.ts[a]) / 60, vol_x=(e["vol"] / e["n"]) / max(vol.sum() / (j + 1), 1e-9), run_ratio=r.mv / max(r.leg, 0.1),
                   bigK=bool(r.k == 1 or r.mv >= r.big_mv)))
X = pd.concat([P.reset_index(drop=True), pd.DataFrame(ex)], axis=1)
X.to_pickle("cache/push2.pkl"); print(len(X))
B = X[(X["mode"] == "bal") & (X.leg >= 1.5)]
for f, bins in [("pb", [-1, .3, .7, 1.2, 2, 99]), ("gap_hi", [-99, -1, -.3, 0, .3, .8, 99]), ("dayhi", [-1, .05, .5, 1.5, 99]), ("vwap", [-99, 0, 1, 2, 4, 99]),
                ("speed", [0, .1, .2, .4, .8, 99]), ("tleg", [0, 10, 20, 35, 99]), ("vol_x", [0, 1, 2, 4, 99]), ("run_ratio", [0, .3, .5, .8, 99]), ("bigK", [-1, 0, 1])]:
    g = B.groupby(pd.cut(B[f].astype(float), bins), observed=True).agg(n=("t", "size"), 頂=("rtop", "mean"), 再創高=("cont", "mean"), 勝=("win", lambda x: (x == 1).mean()))
    print("--", f); print(g.round(2).to_string())
