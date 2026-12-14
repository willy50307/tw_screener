from evalc import *
B = R[R["mode"] == "bal"]; S = R[R["mode"] == "strict"]
def ex(X, L, K, E, V, N):
    return (X.leg >= L) & (X.k >= K) & (X.eff_r.fillna(99) <= E) & (X.vol_r.fillna(0) >= V) & (X.newhi > N)
sets = {
  "現行 平衡・分級 轉弱": cur("balt", "weak"), "現行 平衡・分級 竭盡": cur("balt", "exh"), "現行 平衡・強 竭盡": cur("bals", "exh"),
  "現行 嚴格・分級 轉弱": cur("strictt", "weak"), "現行 嚴格・分級 竭盡": cur("strictt", "exh"),
  "候選 平衡 竭盡 (波段≥2.5 第≥2推 效率≤0.7 量≥0.5 創高)": B[ex(B, 2.5, 2, 0.7, 0.5, 0.05)],
  "候選 平衡 竭盡 (波段≥3 …同上)": B[ex(B, 3, 2, 0.7, 0.5, 0.05)],
  "候選 平衡 轉弱A (波段≥2、不是竭盡)": B[(B.leg >= 2) & ~ex(B, 2.5, 2, 0.7, 0.5, 0.05)],
  "候選 平衡 轉弱B (波段≥2、第1推或效率>0.7)": B[(B.leg >= 2) & ((B.k == 1) | (B.eff_r > 0.7))],
  "候選 嚴格 竭盡 (波段≥2 第≥3推 效率≤0.7 創高)": S[ex(S, 2, 3, 0.7, 0, 0.05)],
  "候選 嚴格 竭盡 (波段≥2.5 第≥2推 效率≤1 量≥0.8 創高)": S[ex(S, 2.5, 2, 1.0, 0.8, 0.05)],
  "候選 嚴格 轉弱A (波段≥2、不是竭盡)": S[(S.leg >= 2) & ~ex(S, 2, 3, 0.7, 0, 0.05)],
}
T = table(sets); T.to_csv("out/cand_v1.csv", index=False, encoding="utf-8-sig")
print(T.round(2).to_string(index=False))
