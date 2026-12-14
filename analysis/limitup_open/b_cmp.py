import os, numpy as np, pandas as pd
from mw import mannwhitneyu
HERE = os.path.dirname(os.path.abspath(__file__))
X = pd.read_pickle(os.path.join(HERE, "cache", "b_feat.pkl")); X = X[X.gap < 9.4]
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
X["grp"] = np.where(X.touch & (X.t_touch < 60), "碰(10點前)", np.where(X.touch, "碰(10點後)", np.where(X.hi >= 5, "沒碰 漲>=5%", "沒碰")))
print(X.groupby("grp").size())
for w in (3, 5):
    Y = X[~(X.t_touch < w)]
    F = [f"{c}{w}" for c in ("r", "hi", "lo", "of", "v", "vwap", "nt", "imb", "sb", "sa", "b1", "a1", "sa_tr", "sb_tr", "awall", "bwall", "awall_n", "awall_eat", "bwall_n", "spread", "bigo", "bigi")] + ["gap", "auc_x", "prev_r"]
    print(f"===== 前 {w} 分（排除 {w} 分內就碰的）")
    g = Y.groupby("grp")[F].median().T
    yes, no = Y[Y.touch], Y[~Y.touch]
    g["p(碰vs沒碰)"] = [mannwhitneyu(yes[f].dropna(), no[f].dropna()).pvalue if yes[f].notna().sum() > 3 else np.nan for f in F]
    print(g.round(3).to_string())
    Z = Y[(Y.gap >= 1)]
    print(f"--- 只看開高>=1%：{len(Z)} 檔日，碰 {Z.touch.sum()}")
    g = Z.groupby("touch")[F].median().T
    g["p"] = [mannwhitneyu(Z[Z.touch][f].dropna(), Z[~Z.touch][f].dropna()).pvalue for f in F]
    print(g.round(3).to_string())
