"""分點條件（前一天）→ 今天放空"""
import numpy as np, pandas as pd
from common import *
from report_lib import *
T = pd.read_pickle(os.path.join(BASE, "cache", "trades_f.pkl"))
F = pd.read_pickle(os.path.join(BASE, "cache", "brfeat.pkl"))
d = load_daily()[["code", "date", "date_n1"]]
F = F.merge(d, on=["code", "date"]).rename(columns={"date": "date_b"}).drop(columns="vol_k")
F["mf_prev"] = F.groupby("code").mf_pct.shift(1)
F["dt_prev"] = F.groupby("code").dt_pct.shift(1)
T = T.merge(F, left_on=["code", "date_t"], right_on=["code", "date_n1"], how="inner", suffixes=("", "_b"))
T.to_pickle(os.path.join(BASE, "cache", "trades_fb.pkl"))
t = T
HOT = (t.ret5 >= 20) | ((t.gap_s >= 3) & (t.close < t.open)) | (t.touch_lim & ~t.limup) | ((t.mh > 0) & (t.hshrink >= 0.4) & (t.bias20 >= 10))
C = {
 "隔日沖買超≥5%量": t.dt_pct >= 5,
 "隔日沖買超≥10%量": t.dt_pct >= 10,
 "隔日沖連2天買超(各≥2%)": t.dt_days >= 2,
 "隔日沖連2天+前日漲≥5%": (t.dt_days >= 2) & (t.ret >= 5),
 "1 連兩天大紅K+隔日沖連2天": (t.nbigred >= 2) & (t.dt_days >= 2),
 "隔日沖≥5%+前日漲停": (t.dt_pct >= 5) & t.limup,
 "隔日沖<1%+前日漲停": (t.dt_pct < 1) & t.limup,
 "主力買超≥10%(前日)": t.mf_pct >= 10,
 "主力買超≥20%": t.mf_pct >= 20,
 "主力賣超≤-10%": t.mf_pct <= -10,
 "主力一賣一買(前2日賣≤-5,前日買≥5)": (t.mf_prev <= -5) & (t.mf_pct >= 5),
 "主力連買≥3天": t.mf_days >= 3,
 "主力連買≥5天": t.mf_days >= 5,
 "外資券商買超≥10%": t.fx_pct >= 10,
 "外資券商賣超≤-10%": t.fx_pct <= -10,
 "單一分點連買2天": t.big_run == 2,
 "單一分點連買3天": t.big_run == 3,
 "單一分點連買4~5天": t.big_run.between(4, 5),
 "單一分點連買≥6天": t.big_run >= 6,
 "單一分點連買≥3天且累計≥20%量": (t.big_run >= 3) & (t.big_cum >= 20),
 "前日第一大買超≥15%量": t.top1_pct >= 15,
}
for rl in ["O_close", "B1black", "BrkB1", "LosePC", "VWAPlose"]:
    print(f"===== {rl}")
    r = t.rule == rl
    print(line("基準(全部)", full_stats(t[r])))
    for k, m in C.items():
        s = full_stats(t[r & m])
        if s.get("n", 0) >= 15: print(line(k, s))
    for k in ["隔日沖買超≥5%量", "主力買超≥10%(前日)", "單一分點連買≥3天且累計≥20%量", "主力連買≥3天"]:
        s = full_stats(t[r & C[k] & HOT])
        if s.get("n", 0) >= 15: print(line("HOT+" + k, s))
