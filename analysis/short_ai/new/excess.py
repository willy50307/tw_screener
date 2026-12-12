"""每個策略對「同池子、同一天」基準的超額：要求開高的 → 比當天所有開高股開盤空；其他 → 比當天所有股開盤空"""
import os, sys, json, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__)); SA = os.path.dirname(HERE); sys.path.insert(0, SA)
from feat import pools
from st import COST
ND = pd.read_pickle(os.path.join(SA, "cache", "new_daily.pkl"))
nd = ND[(ND.date >= "2026-02-02") & ND.pc.notna()].copy(); nd["r"] = (nd.open / nd.close - 1) * 100
ai, hot = pools(); B = {}
F = pd.read_pickle(os.path.join(SA, "cache", "new_dayfeat.pkl")).merge(nd[["code", "date", "close", "pc", "val_p"]], on=["code", "date"])
F["r10c"] = (F.pc * (1 + F.r10 / 100) / F.close - 1) * 100   # 10:00 空、收盤補
for pool, codes in [("AI", ai), ("HOT", hot)]:
    z = nd[nd.code.isin(codes)]
    if pool == "HOT": z = z[z.val_p >= 1]
    f_ = F[(F.pool == pool)]; f_ = f_[f_.val_p >= 1] if pool == "HOT" else f_
    B[(pool, "late")] = f_.groupby("date").r10c.mean()
    B[(pool, "all")] = z.groupby("date").r.mean(); B[(pool, "gap0")] = z[z.gap > 0].groupby("date").r.mean(); B[(pool, "gap1")] = z[z.gap >= 1].groupby("date").r.mean()
NEED = {"G1": "gap1", "G1b": "gap1", "G2": "gap1", "G3": "gap0", "G3o": "gap0", "G3r": "gap0", "G4": "gap0", "G4b": "gap0", "G6": "gap0", "M5": "gap0", "M6": "gap0", "X6": "gap1"}
C = json.load(open(os.path.join(SA, "cache", "new_cards.json"), encoding="utf-8"))
for k in C["cards"]:
    x = pd.read_pickle(os.path.join(SA, "cache", f"new_sel_{k}.pkl")); cat = NEED.get(k, "all")
    cc = [cat if (cat != "all" or et <= "09:30") else "late" for et in x.et]
    x["base"] = [B[(p, c_)].get(d, np.nan) for p, c_, d in zip(x.pool, cc, x.date)]; x["exd"] = x.r - x.base
    x.to_pickle(os.path.join(SA, "cache", f"new_sel_{k}.pkl"))
    for pool in ["AI", "HOT"]:
        for per in ["全部", "多頭2~8月", "空頭9~12月"]:
            g = x[x.pool == pool] if per == "全部" else x[(x.pool == pool) & (x.per == per)]
            st = C["cards"][k]["stats"][f"{pool}|{per}"]
            if st.get("n"): st["exd"] = float(g.exd.mean()); st["cat"] = cat
    a = C["cards"][k]["stats"]
    print(f"{k:4s} {cat:5s} AI 超額 {a['AI|全部'].get('exd', np.nan):+.2f} (多{a['AI|多頭2~8月'].get('exd', np.nan):+.2f} 空{a['AI|空頭9~12月'].get('exd', np.nan):+.2f}) | HOT 超額 {a['HOT|全部'].get('exd', np.nan):+.2f} (多{a['HOT|多頭2~8月'].get('exd', np.nan):+.2f} 空{a['HOT|空頭9~12月'].get('exd', np.nan):+.2f})")
json.dump(C, open(os.path.join(SA, "cache", "new_cards.json"), "w", encoding="utf-8"), ensure_ascii=False)
