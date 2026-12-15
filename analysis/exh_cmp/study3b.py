import sys, numpy as np, pandas as pd, json
sys.argv=['x']; exec(open('study3.py',encoding='utf-8').read().split('# ── ② 進場規則')[0])
exec(open('study3.py',encoding='utf-8').read().split('# ── ② 進場規則')[1].split('RULES = ')[0])
# 基準：每分鐘亂空一次（09:05~13:00）
rows=[]
for k in SL:
    ts,px,hw,lw,ref=day(k); d0=ts[0]-ts[0]%86400
    for t in np.arange(d0+9*3600+300, d0+13*3600, 60):
        j=np.searchsorted(ts,t,side="right")-1
        if j<0: continue
        u,g,h=trade(k,j); rows.append(dict(seg=META[k]["seg"],date=k[:8],up5=u,net=g-COST,stop=h=="停損"))
B=pd.DataFrame(rows); print(B.groupby('seg').agg(n=('net','size'),up5=('up5','median'),net=('net','mean'),stop=('stop','mean')).round(3))
print(B.groupby('date').net.mean().round(3).to_string())
B.groupby('seg').agg(up5=('up5','median'),net=('net','mean'),stop=('stop','mean')).to_csv('out/s3_base.csv',encoding='utf-8-sig')
