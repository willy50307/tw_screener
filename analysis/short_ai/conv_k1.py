"""群益 1 分K csv → cache/c1_<code>.pkl（時間改成 K 棒開始時間，09:00~13:29；13:29 那根含收盤集合競價）
再重組 5 分K → cache/c5_<code>.pkl"""
import glob, os, pandas as pd
B = os.path.dirname(os.path.abspath(__file__))
for f in glob.glob(os.path.join(B, "cache", "k1", "*.csv")):
    c = os.path.basename(f)[:-4]
    df = pd.read_csv(f, header=None, names=["dt", "open", "high", "low", "close", "volume"], skipinitialspace=True)
    df.index = pd.to_datetime(df.dt, format="%Y/%m/%d %H:%M") - pd.Timedelta(minutes=1)
    df = df.drop(columns=["dt"]).astype(float)
    df = df[~df.index.duplicated()].sort_index()
    df.to_pickle(os.path.join(B, "cache", f"c1_{c}.pkl"))
    m5 = df.groupby(df.index.floor("5min")).agg(open=("open", "first"), high=("high", "max"), low=("low", "min"),
                                                 close=("close", "last"), volume=("volume", "sum"))
    m5.to_pickle(os.path.join(B, "cache", f"c5_{c}.pkl"))
print("ok")
