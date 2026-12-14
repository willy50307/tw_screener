"""平衡・強 的燈（= 平衡・分級 的轉弱）拆兩級：加上「這推跟前面推比」決定是轉弱還是竭盡"""
from evalc import *
B = R[R["mode"] == "bal"].copy()
st = set()
for k, D in DAYS.items():
    for e in D.ev["bals"]:
        if e["side"] == "o": st.add((k, e["t"]))
B["strong"] = [(r.key, r.t) in st for r in B.itertuples()]
S = R[R["mode"] == "strict"].copy(); st2 = set()
for k, D in DAYS.items():
    for e in D.ev["strictt"]:
        if e["side"] == "o" and e["kind"] == "weak": st2.add((k, e["t"]))
S["strong"] = [(r.key, r.t) in st2 for r in S.itertuples()]
if __name__ == "__main__": print("平衡・強燈對到基本燈", B.strong.sum(), "嚴格・分級轉弱對到", S.strong.sum())
def ex(X, L, K, E, V, N): return (X.leg >= L) & (X.k >= K) & (X.eff_r.fillna(99) <= E) & (X.vol_r.fillna(0) >= V) & (X.newhi > N)
E1 = ex(B, 2.5, 2, 0.7, 0.5, 0.05); E0 = ex(B, 2, 2, 0.7, 0.5, 0.05)
SE = ex(S, 2, 3, 0.7, 0, 0.05); SE2 = ex(S, 2, 2, 0.7, 0, 0.05)
sets = {
  "C1 平衡・強燈 且 效率≤0.7 量≥0.5 創高 → 竭盡": B[B.strong & E0],
  "C1 平衡・強燈 其他 → 轉弱": B[B.strong & ~E0],
  "C2 竭盡 = 任何平衡燈 波段≥2.5 第≥2推 效率≤0.7 量≥0.5 創高": B[E1],
  "C2 轉弱 = 平衡・強燈 且不是竭盡": B[B.strong & ~E1],
  "C3 嚴格・分級轉弱燈 且 效率≤0.7 創高 → 竭盡": S[S.strong & SE2],
  "C3 嚴格・分級轉弱燈 其他 → 轉弱": S[S.strong & ~SE2],
  "C4 竭盡 = 任何嚴格燈 波段≥2 第≥3推 效率≤0.7 創高": S[SE],
  "C4 轉弱 = 嚴格・分級轉弱燈 且不是竭盡": S[S.strong & ~SE],
}
if __name__ == "__main__": T = table(sets); T.to_csv("out/cand_v2.csv", index=False, encoding="utf-8-sig")
if __name__ == "__main__": print(T.round(2).to_string(index=False))
