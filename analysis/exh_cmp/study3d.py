import sys, json, numpy as np, pandas as pd
src=open('study3.py',encoding='utf-8').read()
exec(src.split('# ── ② 進場規則')[0]); exec(src.split('# ── ② 進場規則')[1].split('RULES = ')[0])
# 基準（停損 1.5%）
def tr(k,j,S,T=1.5):
    ts,px,hw,lw,ref=day(k); e=px[j]; end=min(ts[j]+1800, ts[j]-ts[j]%86400+13*3600+25*60)
    for i in range(j+1,len(ts)):
        if hw[i]>=e*(1+S/100): return -S
        if lw[i]<=e*(1-T/100): return T
        if ts[i]>=end: return (e-px[i])/e*100
    return (e-px[-1])/e*100
rows=[]
for k in SL:
    ts,px,hw,lw,ref=day(k); d0=ts[0]-ts[0]%86400
    for t in np.arange(d0+9*3600+300, d0+13*3600, 120):
        j=np.searchsorted(ts,t,side="right")-1
        if j>=0: rows.append(dict(seg=META[k]['seg'],n1=tr(k,j,1.0)-COST,n15=tr(k,j,1.5)-COST,n2=tr(k,j,2.0)-COST))
B=pd.DataFrame(rows).groupby('seg').mean().round(3); print('基準',B); B.to_csv('out/s3_base_stop.csv',encoding='utf-8-sig')
# 15a 多出來的燈 vs 跟 15 重疊的燈（等10秒、停損1.5%）
for a,b in (('p15a','p15'),('p13a','p13'),('p09a','p09')):
    base={}
    for k,t,p in lamps(b): base.setdefault(k,[]).append(t)
    r=[]
    for k,t,p in lamps(a):
        if int(t)%86400>13*3600: continue
        ts=day(k)[0]; j=np.searchsorted(ts,t+15,side='right')-1
        r.append(dict(seg=META[k]['seg'],extra=not any(abs(t-x)<=60 for x in base.get(k,[])),net=tr(k,j,1.5)-COST))
    R=pd.DataFrame(r); print(a, R.groupby(['seg','extra']).net.agg(['size','mean']).round(3).to_string())
