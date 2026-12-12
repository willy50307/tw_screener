"""使用者點子：研究期 vs 樣本外（開盤空收盤補，AI 族群）"""
import json
from common import *
from final import card_stats
t = pd.read_pickle(os.path.join(BASE, "cache", "trades_all.pkl")); t = t[t.rule == "O_close"]
t["gap_t"] = (t.open_n1 / t.close - 1) * 100
C = {"前日連兩天大紅K": t.nbigred >= 2, "前日碰20日高、上影≥2%": (t.high >= t.hh20p) & (t.close < t.hh20p) & (t.upsh >= 2),
     "前日收在布林上軌外": t.close > t.bbu, "前日跌破20日低點": t.low < t.ll20p, "前日乖離≥15%": t.bias20 >= 15,
     "前日紅柱縮≥40%": (t.mh > 0) & (t.hshrink >= 0.4), "前日紅柱縮≥40%+乖離≥10%": (t.mh > 0) & (t.hshrink >= 0.4) & (t.bias20 >= 10),
     "前日長上影≥3%收黑": (t.upsh >= 3) & (t.close < t.open), "前日量比≥3": t.vr5 >= 3, "前日漲停": t.limup,
     "前日漲停、今開低": t.limup & (t.gap_t < -0.3), "前日自營避險≥5%": t.dh_pct >= 5, "前日自營自行≥3%": t.dp_pct >= 3,
     "前日外資買超≥10%": t.fi_pct >= 10, "前日投信買超≥5%": t.it_pct >= 5, "前日5日漲≥20%": t.ret5 >= 20, "全部": t.r == t.r}
R = {}
for k, m in C.items():
    x = t[m]; R[k] = {p: card_stats(g) for p, g in x.groupby("per")}
    print(k, {p[:3]: (v["n"], round(v["avg"], 2), round(v["win"], 1)) for p, v in R[k].items()})
json.dump(R, open(os.path.join(BASE, "cache", "ideas_oos.json"), "w", encoding="utf-8"), ensure_ascii=False)
