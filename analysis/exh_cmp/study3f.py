import sys, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
R=pd.read_pickle('cache/s3_open.pkl'); F=pd.read_pickle('cache/s3_openF.pkl'); N=len(F)
for c in ('r30','r60','rc'): 
    mu=F.groupby('date')[c].mean(); R[c+'x']=R[c]-R.date.map(mu); F[c+'x']=F[c]-F.date.map(mu)
NM=dict(pd.read_csv('out/s3_open.csv')[['mode','name']].values)
T=[]
for (m,side),g in R.groupby(['mode','side']):
    if len(g)<15: continue
    s=g.pred
    T.append(dict(mode=m,name=NM.get(m,m),side='看空(買盤竭盡)' if side=='o' else '看多(賣盤竭盡)',n=len(g),cov=len(g)/N*100,tmed=g.t.median()/60,
      hit60=((s*g.r60)>0).mean()*100, avg60=(s*g.r60).mean(), x30=(s*g.r30x).mean(), x60=(s*g.r60x).mean(), xc=(s*g.rcx).mean(),
      hitx60=((s*g.r60x)>0).mean()*100, x60_t=(s*g.r60x)[g.seg=='調參'].mean(), n_t=(g.seg=='調參').sum(), x60_v=(s*g.r60x)[g.seg=='驗證'].mean(),
      ndays=g.date.nunique()))
T=pd.DataFrame(T).sort_values('x60',ascending=False); T.to_csv('out/s3_open.csv',index=False,encoding='utf-8-sig')
pd.set_option('display.width',260); print(T.round(2).to_string())
F['pm']=np.sign(F.mom); 
for lab,mask,pred in [('09:03比開盤低→看空',F.mom<0,-1),('09:03比開盤高→看多',F.mom>0,1),('3分外盤比>55%→看多',F.oir>0.55,1),('3分外盤比<45%→看空',F.oir<0.45,-1),('跳空>3%→看空',F.gap>3,-1)]:
    g=F[mask]; print(lab,len(g),'扣同日平均 60分',round((pred*g.r60x).mean(),2),'調參',round((pred*g[g.seg=="調參"].r60x).mean(),2),'驗證',round((pred*g[g.seg=="驗證"].r60x).mean(),2))
