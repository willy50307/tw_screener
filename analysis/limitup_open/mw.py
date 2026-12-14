import numpy as np, pandas as pd, math
def mannwhitneyu(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float); n1, n2 = len(x), len(y)
    if n1 < 2 or n2 < 2: return type("R", (), {"pvalue": np.nan})()
    r = pd.Series(np.concatenate([x, y])).rank().values; U = r[:n1].sum() - n1 * (n1 + 1) / 2
    mu = n1 * n2 / 2; sd = math.sqrt(n1 * n2 * (n1 + n2 + 1) / 12); z = (U - mu) / sd if sd else 0
    return type("R", (), {"pvalue": math.erfc(abs(z) / math.sqrt(2))})()
