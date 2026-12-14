"""確認型竭盡：先有「上膛」的燈（買盤基本燈／轉弱），記住波段高 H（之後再創高就跟著更新），
價格從 H 回落 D% 且 H 是最近 T 分鐘內的高、之後沒再過高 → 竭盡（每個 H 只跳一次，跳過要等新的燈再上膛）。
上膛有效 W 分鐘（從最後一顆燈算）。"""
import itertools, numpy as np, pandas as pd
from evalc import *
X = pd.read_pickle("cache/push2.pkl")
def run(arm, D, T, W=20):
    out = []
    for key, g in arm.groupby("key"):
        Dy = DAYS[key]; rr = Dy.ref / 100; lamps = sorted(g.t.tolist()); li = 0
        armed_until = -1; H = None; tH = None; fired_H = None
        for j, t in enumerate(Dy.ts):
            while li < len(lamps) and lamps[li] + 5 <= t:     # 燈在這格走完時生效
                armed_until = lamps[li] + W * 60; li += 1
                if H is None or fired_H is not None: H = None; fired_H = None
            if t > armed_until: H = None; continue
            # 跟踪 H：上膛後的最高（含上膛前 45 分的高，以燈的那推為準）
            if H is None:
                j0 = np.searchsorted(Dy.ts, t - 600); k = j0 + int(np.argmax(Dy.hw[j0:j + 1])); H = Dy.hw[k]; tH = Dy.ts[k]
            if Dy.hw[j] > H: H = Dy.hw[j]; tH = t; fired_H = None
            if fired_H is None and Dy.px[j] <= H - D * rr and t - tH <= T * 60:
                fired_H = H; out.append(dict(key=key, part=part(key), t=t - 5, H=H, tH=tH))
    df = pd.DataFrame(out)
    if not len(df): return df
    o = [DAYS[r.key].outcome(r.t) for r in df.itertuples()]; df = pd.concat([df, pd.DataFrame(o)], axis=1)
    df["rtop"] = [bool(((RLr.key == r.key) & (abs(RLr.t1 - r.t) <= 300) & (abs(RLr.p1 - r.p) <= 0.6 * DAYS[r.key].ref / 100)).any()) for r in df.itertuples()]
    return df
if __name__ == "__main__":
    B = X[X["mode"] == "bal"]
    st = set((k, e["t"]) for k, Dy in DAYS.items() for e in Dy.ev["bals"] if e["side"] == "o")
    arms = {"平衡燈 波段≥2": B[B.leg >= 2], "平衡燈 波段≥2.5": B[B.leg >= 2.5], "平衡燈 波段≥2 第≥2推": B[(B.leg >= 2) & (B.k >= 2)],
            "平衡・強燈(=轉弱)": B[[(r.key, r.t) in st for r in B.itertuples()]], "推比寬核心": B[(B.leg >= 2.5) & (B.k >= 2) & (B.eff_r <= 0.7) & (B.vol_r >= 0.5) & (B.newhi > 0.05)]}
    res = []
    for (an, arm), D, T in itertools.product(arms.items(), (0.3, 0.4, 0.5, 0.6, 0.8), (3, 5, 8)):
        df = run(arm, D, T)
        if len(df) < 10: continue
        Tb = table({f"{an} 回落{D}% {T}分內": df})
        for r in Tb.itertuples(): res.append(dict(上膛=an, 回落=D, T=T, **r._asdict()))
    G = pd.DataFrame(res).drop(columns=["Index", "組"]); G.to_csv("out/confirm_grid.csv", index=False, encoding="utf-8-sig")
    P = G.pivot_table(index=["上膛", "回落", "T"], columns="段", values=["頂", "抓到", "每檔每天", "勝", "再創高"]).round(2)
    pd.set_option("display.width", 300); pd.set_option("display.max_rows", 200)
    print(P.to_string())
