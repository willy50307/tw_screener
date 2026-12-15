"""A 層：連續漲停 N 板之後那一天（隔日沖出貨日？）→ out/a_lu.csv
看全部檔日（不限有沒有拉 3%）：開盤、收盤還鎖、長上影、大黑、高點後跌幅、代用放空。"""
import sys, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
import lib
A = pd.read_pickle("cache/a.pkl")
A = A[(A.gap.abs() <= 10.6) & (A.ret_1.abs().fillna(0) <= 10.6)].copy()
A["P2"] = A.date >= lib.SPLIT
A["upsh"] = (A.H - A[["O", "C"]].max(axis=1)) / A.pc * 100
A["oc"] = (A.C / A.O - 1) * 100; A["ret"] = (A.C / A.pc - 1) * 100
A["longup"] = A.upsh >= 5; A["bigblk"] = A.oc <= -5; A["dump"] = A.longup | A.bigblk
A["lockC"] = A.luC.astype(bool)
rows = []
def add(nm, m):
    x = A[m.fillna(False)]
    if len(x) < 15: return
    a, b = x[~x.P2], x[x.P2]; t = x[x.s1 == 1]
    rows.append(dict(條件=nm, n=len(x), 前n=len(a), 後n=len(b), 開盤=x.gap.median(), 收盤漲跌=x.ret.mean(), 收盤鎖漲停=x.lockC.mean() * 100,
                     長上影5=x.longup.mean() * 100, 大黑5=x.bigblk.mean() * 100, 出貨K=x.dump.mean() * 100, 前出貨K=a.dump.mean() * 100, 後出貨K=b.dump.mean() * 100,
                     高點後跌=x.DD.mean(), 跌4以上=(x.DD >= 4).mean() * 100, 空n=len(t), 空收盤=t.s1r.mean(), 空最深=t.s1mfe.mean()))
add("全部檔日（基準）", A.hi > -99)
add("前日大紅 ≥5% 沒漲停", (A.ret_1 >= 5) & (A.nlu_1 == 0))
for n in (1, 2, 3):
    add(f"連 {n} 板後", A.nlu_1 == n)
add("連 ≥4 板後", A.nlu_1 >= 4)
for n, m in [("1 板", A.nlu_1 == 1), ("≥2 板", A.nlu_1 >= 2)]:
    add(f"{n}｜今天開低", m & (A.gap < 0)); add(f"{n}｜開平~+3%", m & A.gap.between(0, 3)); add(f"{n}｜開高 3~7%", m & A.gap.between(3, 7))
    add(f"{n}｜開高 ≥7%（沒開漲停）", m & (A.gap >= 7) & (A.O < A.lim * 0.999)); add(f"{n}｜開盤就漲停", m & (A.O >= A.lim * 0.999))
    add(f"{n}｜隔日沖買超 ≥5%", m & (A.dt_p_1 >= 5)); add(f"{n}｜隔日沖買超 ≥10%", m & (A.dt_p_1 >= 10)); add(f"{n}｜有分點但隔日沖沒買", m & (A.br_ok_1 == 1) & (A.dt_p_1.fillna(0) <= 0))
    add(f"{n}｜注意股", m & (A.att_1 == 1)); add(f"{n}｜週轉 ≥10%", m & (A.turn_1 >= 10)); add(f"{n}｜前日爆量 ≥3 倍", m & (A.vr5_1 >= 3))
    add(f"{n}｜前日一字鎖（振幅<2%）", m & (A.rng_1 < 2)); add(f"{n}｜前日開低拉上漲停（振幅≥8%）", m & (A.rng_1 >= 8))
R = pd.DataFrame(rows); R.to_csv("out/a_lu.csv", index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250); print(R.round(1).to_string(index=False))
