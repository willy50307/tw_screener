"""一天之中哪段在漲哪段在跌：熱門池平均每段報酬（等權）"""
from lib import *
from multiprocessing import Pool
CK = [0, 15, 30, 60, 90, 120, 150, 180, 210, 240, 255, 264, 269]
def one(f):
    dates, G, M = load(f); out = []
    for k in range(len(dates)):
        m = M[k]
        if m[MI["val_p"]] < 1 or m[MI["pc"]] < 10: continue
        C = G[k, 3]; O0 = G[k, 0, 0]
        p = np.r_[m[0], O0, C[CK[1:]]]
        out.append((dates[k], m[MI["gap"]], np.diff(np.log(p)) * 100))
    return out
if __name__ == "__main__":
    R = []
    with Pool(4) as p:
        for r in p.imap_unordered(one, files("HOT"), chunksize=8): R += r
    D = pd.DataFrame([x[2] for x in R], columns=["隔夜跳空", "09:00-15", "-30", "-10:00", "-10:30", "-11:00", "-11:30", "-12:00", "-12:30", "-13:00", "-13:15", "-13:24", "收盤競價"])
    D["date"] = [x[0] for x in R]; D["gap"] = [x[1] for x in R]; D["per"] = np.where(D.date <= BULL_END, "多頭2~8月", "空頭9~12月")
    pd.set_option("display.width", 250)
    print(D.groupby("per").mean(numeric_only=True).drop(columns="gap").round(3).T)
    D["gb"] = pd.cut(D.gap, [-11, -3, -1, 1, 3, 6, 11])
    print(D.groupby("gb", observed=True).mean(numeric_only=True).drop(columns="gap").round(3).T)
    D.to_pickle(os.path.join(HERE, "cache", "drift.pkl"))
