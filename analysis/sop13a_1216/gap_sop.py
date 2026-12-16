"""跳空 SOP（Acer2266，DUET 整理 PDF 第 8 章規則）用台指期日盤 5 分 K 分類。
跳空＝今日 08:45 開 vs 前一日日盤收（同一近月用 fut_tx，換月日用 5 分 K），|gap|<G → 無跳空。
越過開盤價＝5 分 K 收盤離開盤價 ≥k（0.1%）。
  開高：跌破開盤 → 開高SOP1（空）；SOP1 後又站回開盤 → 開高SOP2（多）；一直沒跌破 → 開高SOPX（多）
  開低：站上開盤 → 開低SOP1（多）；SOP1 後又跌回開盤下 → 開低SOP2（空）；一直沒站上 → 開低SOPX（空）
三種時點：win＝只看 08:45–09:30（作者判斷時窗）；fin＝整個日盤看最後狀態（事後）；state(t)＝只看 t 以前（盤中可知）"""
import numpy as np, pandas as pd
from tx_sop import load
K = 0.1
def classify(O, gap, closes, G):
    if not np.isfinite(gap) or abs(gap) < G: return "無跳空"
    up = gap > 0; st = "SOPX"; crossed = False
    for c in closes:
        below, above = c <= O * (1 - K / 100), c >= O * (1 + K / 100)
        if up:
            if below: st = "SOP1"; crossed = True
            elif above and crossed: st = "SOP2"
        else:
            if above: st = "SOP1"; crossed = True
            elif below and crossed: st = "SOP2"
    return ("開高" if up else "開低") + st
def table(G=0.3):
    D, B = load(); rows = {}
    for d, g in B.groupby("d"):
        if d not in D.index: continue
        g = g.sort_values("ts"); O = D.loc[d, "O"]; gap = D.loc[d, "gap"]
        hm = pd.to_datetime(g.ts, unit="s").dt.strftime("%H%M").astype(int)
        rows[d] = dict(win=classify(O, gap, g.close[(hm < 930).values].values, G), fin=classify(O, gap, g.close.values, G))
    return D.join(pd.DataFrame(rows).T), B
def state_at(B, D, d, t, G=0.3):
    g = B[(B.d == d) & (B.ts + 300 <= t)].sort_values("ts")
    return classify(D.loc[d, "O"], D.loc[d, "gap"], g.close.values, G)
if __name__ == "__main__":
    import sys, os; sys.stdout.reconfigure(encoding="utf-8")
    D, _ = table(); D.round(2).to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "tx_gap_sop.csv"), encoding="utf-8-sig")
    print(D[["O", "C", "gap", "oc", "sop", "win", "fin"]].round(2).to_string())
    print(D.win.value_counts().to_dict()); print(D.fin.value_counts().to_dict())
