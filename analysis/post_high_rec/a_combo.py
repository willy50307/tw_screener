"""A 層：過熱分數（盤前就知道的旗標加總）＋ 盤中進場狀態 → out/a_score.csv、out/a_entry.csv、out/a_combo.csv"""
import sys, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
import lib
U = lib.universe()
B = lambda s: s.fillna(False).astype(bool)
HOT = {
 "注意股（前日公布）": U.att_1 == 1, "週轉 ≥10%": U.turn_1 >= 10, "5日漲 ≥20%": U.ret5_1 >= 20, "乖離20 ≥15%": U.bias20_1 >= 15,
 "前日爆量 ≥3倍": U.vr5_1 >= 3, "創20日新高": B(U.nh20_1), "前日振幅 ≥10%": U.rng_1 >= 10, "融資增 ≥10%": U.mchg_p_1 >= 10,
 "隔日沖買超 ≥5%": U.dt_p_1 >= 5, "前日漲停": U.nlu_1 >= 1, "觸漲停沒鎖": B(U.touch_1) & ~B(U.lu_1),
}
COLD = {"處置中": B(U.disp_t), "借券賣 ≥5%": U.sbl_p_1 >= 5, "外資大賣 ≥10%": U.fi_p_1 <= -10, "MA20 下": U.bias20_1 < 0, "前日量縮": U.vr5_1 < 0.6}
for k, v in HOT.items(): U["H_" + k] = B(pd.Series(v, index=U.index))
for k, v in COLD.items(): U["C_" + k] = B(pd.Series(v, index=U.index))
U["hot"] = U[[c for c in U if c.startswith("H_")]].sum(1); U["cold"] = U[[c for c in U if c.startswith("C_")]].sum(1)
U.to_pickle("cache/u.pkl")
rows = []
for nm, m in [("過熱 0 個", U.hot == 0), ("過熱 1 個", U.hot == 1), ("過熱 2 個", U.hot == 2), ("過熱 3 個", U.hot == 3), ("過熱 4~5 個", U.hot.between(4, 5)), ("過熱 ≥6 個", U.hot >= 6),
              ("過熱 ≥3 且 冷 0", (U.hot >= 3) & (U.cold == 0)), ("過熱 ≥3 且 冷 ≥1", (U.hot >= 3) & (U.cold >= 1)), ("冷 ≥2", U.cold >= 2)]:
    o = lib.stat(U[m]); o["組"] = nm; rows.append(o)
S = pd.DataFrame(rows); S.to_csv("out/a_score.csv", index=False, encoding="utf-8-sig")
pd.set_option("display.width", 250)
print(S[["組", "n", "天數", "DD", "大", "小", "扣基準", "前扣", "後扣", "空n", "空收盤", "前空", "後空", "空最深"]].round(2).to_string(index=False))
# 每個旗標「單獨拿掉其他旗標」的貢獻：只有它一個 vs 0 個
print()
for k in HOT:
    x = U[U["H_" + k] & (U.hot == 1)]
    print(f"{k:14s} 只有它 n={len(x):5d} DD={x.DD.mean():.2f} 扣={x.exc.mean():+.2f} 前{x[~x.P2].exc.mean():+.2f} 後{x[x.P2].exc.mean():+.2f}")
