"""開盤系列進場 × 日K條件"""
import pickle, numpy as np, pandas as pd
from common import *
from engine import *
D, IDX, TXI = pickle.load(open(os.path.join(BASE, "cache", "days.pkl"), "rb"))
d = load_daily()
s = d[(d.date >= "2026-08-31") & d.date_n1.notna()].copy()
# 前一天的條件 → 今天 (date_n1) 交易
F = {
 "全部": s.index == s.index,
 "前日漲停": s.limup,
 "前日摸漲停沒鎖": s.touch_lim & ~s.limup,
 "前日5日漲≥20%": s.ret5 >= 20,
 "前日乖離MA20≥15%": s.bias20 >= 15,
 "前日連兩天大紅K": s.nbigred >= 2,
 "前日跳空≥3%收黑": (s.gap >= 3) & (s.close < s.open),
 "前日自營自行大買≥3%": s.dp_pct >= 3,
 "前日碰20日高收不上上影≥2%": (s.high >= s.hh20p) & (s.close < s.hh20p) & (s.upsh >= 2),
}
E = {
 "開盤空(無停損)": lambda x: sim(x, e_open(x)),
 "開盤空 停損3%": lambda x: sim(x, e_open(x, 3)),
 "首根收黑09:05空 停損首根高": lambda x: sim(x, e_bar1_black(x)),
 "跌破首根低 停損首根高": lambda x: sim(x, e_break_bar1_low(x)),
 "ORB15跌破 停損當日高": lambda x: sim(x, e_orb(x, 3)),
 "VWAP跌破(站上後) 停損當日高": lambda x: sim(x, e_vwap_lose(x)),
 "VWAP反壓收黑 停損K高": lambda x: sim(x, e_vwap_reject(x)),
 "二次不過高 停損當日高": lambda x: sim(x, e_lower_high(x)),
}
rows = []
for fn, fm in F.items():
    ev = s[fm]
    for en, ef in E.items():
        res = []
        for r in ev.itertuples():
            x = D.get((r.code, r.date_n1))
            if x is None: continue
            o = ef(x)
            if o is None: continue
            res.append(dict(date_t=r.date_n1, code=r.code, r=o[0], why=o[1]))
        R = pd.DataFrame(res)
        if not len(R): continue
        st = split_stats(R); st.update(filt=fn, entry=en, stop_rate=(R.why == "stop").mean() * 100)
        rows.append(st)
        print(f"{fn:18s} {en:24s} {fmt(st)} 停損率{st['stop_rate']:.0f}%", flush=True)
pd.DataFrame(rows).to_csv("out_open.csv", index=False, encoding="utf-8-sig")
