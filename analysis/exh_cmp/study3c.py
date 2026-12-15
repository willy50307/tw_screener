import sys, numpy as np, pandas as pd
src=open('study3.py',encoding='utf-8').read()
exec(src.split('# ── ② 進場規則')[0]); exec(src.split('# ── ② 進場規則')[1].split('RULES = ')[0])
E=pd.read_pickle('cache/s3_entry.pkl'); E['date']=E.key.str[:8].where(E.seg=='驗證','調參')
E.loc[(E.seg=='驗證')&(E.date=='20261215'),'date']='12/15'; E.loc[E.date.isin(['20261209','20261211']),'date']='12/09+11'
x=E[E.took&E.rule.isin(['立刻','等10秒','等30秒','等60秒','等2分'])]
print(x.pivot_table(index='mode',columns=['date','rule'],values='net',sort=False).round(2).to_string())
print(x.groupby(['date','rule'],sort=False).net.mean().unstack().round(3))
# 停損變化（立刻 vs 等10秒），含「燈前 1 分最高 +0.3%」停損
rows=[]
def trade2(k,j,stopP,T,ts,px,hw,lw):
    e=px[j]; end=min(ts[j]+1800, ts[j]-ts[j]%86400+13*3600+25*60)
    for i in range(j+1,len(ts)):
        if hw[i]>=stopP: return (e-stopP)/e*100
        if lw[i]<=e*(1-T/100): return T
        if ts[i]>=end: return (e-px[i])/e*100
    return (e-px[-1])/e*100
for m in MODES:
    for k,t,p in lamps(m):
        if int(t)%86400>13*3600: continue
        ts,px,hw,lw,ref=day(k)
        for rn,d in (('立刻',0),('等10秒',10),('等60秒',60)):
            j=np.searchsorted(ts,t+5+d,side='right')-1; e=px[j]
            Hb=hw[np.searchsorted(ts,t-60):j+1].max()
            for sn,sp in (('停損0.6%',e*1.006),('停損1%',e*1.01),('停損1.5%',e*1.015),('停損2%',e*1.02),('高點+0.3%',max(Hb*1.003,e*1.002)),('高點+0.6%',max(Hb*1.006,e*1.002))):
                rows.append(dict(mode=m,seg=META[k]['seg'],rule=rn,stop=sn,net=trade2(k,j,sp,1.5,ts,px,hw,lw)-COST,sd=(sp-e)/e*100))
S=pd.DataFrame(rows); S.to_pickle('cache/s3_stop.pkl')
print(S.pivot_table(index=['seg','rule'],columns='stop',values='net').round(3).to_string())
print(S.groupby('stop').sd.median().round(2))
print(S[S.rule=='等10秒'].pivot_table(index='mode',columns=['seg','stop'],values='net').round(2).to_string())
