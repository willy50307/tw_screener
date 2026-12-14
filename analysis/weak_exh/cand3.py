"""最後一版候選：竭盡 = 量大推不動（效率差）而且這推沒有比上一推推得遠；轉弱 = 效率差但這推還推得比上一推遠，或平衡・強燈"""
from evalc import *
from cand2 import B, S
def core(X, L, K, E, V): return (X.leg >= L) & (X.k >= K) & (X.eff_r.fillna(99) <= E) & (X.vol_r.fillna(0) >= V) & (X.newhi > 0.05)
cb = core(B, 2.5, 2, 0.7, 0.5); cs = core(S, 2, 2, 0.7, 0); cs3 = core(S, 2, 3, 0.7, 0)
sets = {
  "平衡 竭盡 = 核心 且 推幅≤上一推": B[cb & (B.mv_last <= 1)],
  "平衡 竭盡' = 核心 且 推幅≤上一推×1.2": B[cb & (B.mv_last <= 1.2)],
  "平衡 轉弱W1 = 核心 且 推幅>上一推": B[cb & (B.mv_last > 1)],
  "平衡 轉弱W2 = W1 或 平衡・強燈（不是竭盡）": B[(cb & (B.mv_last > 1)) | (B.strong & ~(cb & (B.mv_last <= 1)))],
  "平衡 轉弱W3 = 波段≥2 第≥2推 效率≤1（不是竭盡）": B[(B.leg >= 2) & (B.k >= 2) & (B.eff_r <= 1) & (B.newhi > 0.05) & ~(cb & (B.mv_last <= 1))],
  "嚴格 竭盡 = 核心(第≥2推) 且 推幅≤上一推": S[cs & (S.mv_last <= 1)],
  "嚴格 竭盡 = 核心(第≥3推) 且 推幅≤上一推×1.2": S[cs3 & (S.mv_last <= 1.2)],
  "嚴格 竭盡 = 核心(第≥3推)（不看上一推）": S[cs3],
  "嚴格 轉弱 = 嚴格・分級轉弱燈 或 核心(第≥2推)，不是竭盡": S[(S.strong | cs) & ~cs3],
}
T = table(sets); T.to_csv("out/cand_v3.csv", index=False, encoding="utf-8-sig")
print(T.round(2).to_string(index=False))
