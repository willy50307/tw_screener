"""三：日K條件 → 隔天開盤放空、收盤回補（基準執行），看隔天大黑K機率"""
import numpy as np, pandas as pd
from common import *
d = load_daily()
s = d[(d.date >= "2026-08-31") & (d.date <= "2026-12-10") & d.date_n1.notna()].copy()
s["date_t"] = s.date_n1
s["r"] = -s.oc_n1                                  # 開盤空、收盤補
s["bigblk"] = s.oc_n1 <= -3
s["blk"] = s.oc_n1 < 0
s["hot"] = s.val_e >= 5                            # 當天成交值 ≥ 5 億
D = {}
def add(name, m): D[name] = m
add("全部", s.index == s.index)
add("熱門(成交值≥5億)", s.hot)
add("1 連兩天大紅K(≥5%)", s.nbigred >= 2)
add("1b 連三天以上紅K", s.nred >= 3)
add("1c 今天漲停", s.limup)
add("1d 連兩根漲停", s.nlimup >= 2)
add("1e 漲停且量比≥2", s.limup & (s.vr5 >= 2))
add("1f 摸漲停沒鎖(上影)", s.touch_lim & ~s.limup)
add("3a 碰前20日高沒站上(上影≥2%)", (s.high >= s.hh20p) & (s.close < s.hh20p) & (s.upsh >= 2))
add("3b 碰60日高收不上", (s.high >= s.hh60p) & (s.close < s.hh60p))
add("3c 收在布林上軌外", s.close > s.bbu)
add("3d 碰布林上軌留上影≥2%", (s.high > s.bbu) & (s.upsh >= 2))
add("3e 乖離MA20 ≥15%", s.bias20 >= 15)
add("3f 乖離MA20 ≥25%", s.bias20 >= 25)
add("3g 5日漲≥20%", s.ret5 >= 20)
add("3h 長上影(≥3%)", s.upsh >= 3)
add("3i 長上影≥3%且收黑", (s.upsh >= 3) & (s.close < s.open))
add("3j 今天黑K(跌≥3%)非大盤", (s.oc <= -3) & (s.tx_ret > -0.5))
add("3k 今天黑K(跌≥3%)大盤跌", (s.oc <= -3) & (s.tx_ret <= -1))
add("3l 反彈到前20日低附近(弱勢股)", (s.close < s.ma20) & (s.high >= s.ma5) & (s.close < s.ma5))
add("4a MACD紅柱縮≥40%", (s.mh > 0) & (s.hshrink >= 0.4))
add("4b 紅柱縮≥40%且第一天", (s.mh > 0) & (s.hshrink >= 0.4) & (s.groupby("code").hshrink.shift(1).fillna(0) < 0.4))
add("4c 紅柱縮≥40% 且乖離≥10%", (s.mh > 0) & (s.hshrink >= 0.4) & (s.bias20 >= 10))
add("5a 外資大買(≥10%量)", s.fi_pct >= 10)
add("5b 投信大買(≥5%量)", s.it_pct >= 5)
add("7a 自營避險大買(≥5%量)", s.dh_pct >= 5)
add("7b 自營避險大買(≥10%量)", s.dh_pct >= 10)
add("7c 自營自行大買(≥3%量)", s.dp_pct >= 3)
add("6a 進處置前一天", s.disp.str.contains("pre"))
add("6b 處置最後一天(出關前一天)", s.disp.str.contains("last"))
add("6c 出關當天", s.disp.str.contains("out"))
add("6d 處置中", s.disp.str.contains("in"))
add("8 今天漲停(→隔天看開低)", s.limup)
add("x 量比≥3", s.vr5 >= 3)
add("x 量比≥2且收長上影≥2%", (s.vr5 >= 2) & (s.upsh >= 2))
add("x 跳空≥3%收黑", (s.gap >= 3) & (s.close < s.open))
rows = []
for k, m in D.items():
    x = s[m]
    st = split_stats(x)
    st.update(name=k, bigblk=x.bigblk.mean() * 100, blk=x.blk.mean() * 100, gapn=x.gap_n1.mean())
    rows.append(st)
R = pd.DataFrame(rows).set_index("name")
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(R[["n", "blk", "bigblk", "gapn", "win", "avg", "rr", "pf", "mdd", "n1", "avg1", "n2", "avg2"]].round(2).to_string())
R.to_csv("out_cond_open.csv", encoding="utf-8-sig")
