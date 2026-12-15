"""開盤 3 分內（09:03 前）判斷多空：各模式 09:03 前第一顆竭盡燈（買盤竭盡→看空、賣盤竭盡→看多）vs 之後走勢；加簡單基準"""
import sys, json, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
SL=json.load(open('cache/slots.json',encoding='utf-8')); META=json.load(open('cache/meta.json',encoding='utf-8'))
LM=json.load(open('cache/lamps.json',encoding='utf-8')); EV=LM['ev']; NAMES=LM['names']
TK=json.load(open('cache/ticks.json'))
CUT=9*3600+180
rows=[]; F=[]
for k,o in SL.items():
    S=np.array(o['slots'],float); ts=S[:,0]+5; px=S[:,1]; hw=S[:,2]; lw=S[:,3]; ref=o['ref']; d0=ts[0]-ts[0]%86400
    at=lambda t: px[max(np.searchsorted(ts,d0+t,side='right')-1,0)]
    p3=at(CUT); po=px[0]
    out=dict(key=k,seg=META[k]['seg'],date=k[:8],r30=(at(9*3600+1800)-p3)/ref*100,r60=(at(10*3600)-p3)/ref*100,rc=(px[-1]-p3)/ref*100,
             hi_early=hw[ts<=d0+CUT].max()>=hw.max()-0.3*ref/100, lo_early=lw[ts<=d0+CUT].min()<=lw.min()+0.3*ref/100)
    tk=np.array([x[:5] for x in TK[k]['ticks']],float); m=(tk[:,0]%86400>9*3600)&(tk[:,0]%86400<CUT)   # 扣開盤集合競價那筆
    ov=tk[m][tk[m][:,1]>=tk[m][:,4],2].sum(); iv=tk[m][tk[m][:,1]<=tk[m][:,3],2].sum()
    F.append(dict(out, mom=np.sign(p3-po), gap=(po-ref)/ref*100, oir=ov/max(ov+iv,1)))
    for mname,ev in EV[k].items():
        e=[x for x in ev if x[0]=='exh' and (int(x[2])%86400)+5<=CUT]
        if e: rows.append(dict(out,mode=mname,side=e[0][1],pred=-1 if e[0][1]=='o' else 1,t=(int(e[0][2])%86400-32400)))
R=pd.DataFrame(rows); F=pd.DataFrame(F); R.to_pickle('cache/s3_open.pkl'); F.to_pickle('cache/s3_openF.pkl')
N=len(F); print('檔日',N,' 09:03→10:00 下跌比例',(F.r60<0).mean().round(3),' 平均',F.r60.mean().round(2))
print(F.groupby('date').r60.mean().round(2).to_string())
def ev(g,col):
    s=g.pred*g[col]; return pd.Series(dict(n=len(g),cov=len(g)/N*100,hit=(s>0).mean()*100,avg=s.mean()))
T=[]
for mname,g in R.groupby('mode'):
    for side,gg in [('全部',g),('看空(買竭)',g[g.side=='o']),('看多(賣竭)',g[g.side=='i'])]:
        if len(gg)<15: continue
        a=ev(gg,'r60'); b=ev(gg,'r30'); c=ev(gg,'rc')
        # 同一批檔日的基準：同方向無條件
        T.append(dict(mode=mname,name=NAMES.get(mname,mname),side=side,n=a.n,cov=a.cov,hit30=b.hit,hit60=a.hit,hitc=c.hit,avg60=a.avg,avgc=c.avg,
                      hit60_t=ev(gg[gg.seg=='調參'],'r60').hit if (gg.seg=='調參').sum() else np.nan, hit60_v=ev(gg[gg.seg=='驗證'],'r60').hit,
                      n_t=(gg.seg=='調參').sum(),
                      top_early=(gg[gg.side=='o'].hi_early.mean()*100 if (gg.side=='o').any() else np.nan)))
T=pd.DataFrame(T); T.to_csv('out/s3_open.csv',index=False,encoding='utf-8-sig')
pd.set_option('display.width',260); pd.set_option('display.max_rows',300)
print(T[T.side!='全部'].sort_values('avg60',ascending=False).round(1).head(40).to_string())
# 基準
F['pmom']=F.mom; F['prev']=-F.mom; F['poir']=np.where(F.oir>0.55,1,np.where(F.oir<0.45,-1,0))
for c in ['pmom','prev','poir']:
    g=F[F[c]!=0]
    for side in (1,-1):
        x=g[g[c]==side]; s=side*x.r60
        print(c,side,len(x),'hit',round((s>0).mean()*100,1),'avg',round(s.mean(),2), '調參hit',round(((side*x[x.seg=="調參"].r60)>0).mean()*100,1),'驗證hit',round(((side*x[x.seg=="驗證"].r60)>0).mean()*100,1))
print('無條件 看空 hit',round((F.r60<0).mean()*100,1),'看多',round((F.r60>0).mean()*100,1), '調參 down',round((F[F.seg=="調參"].r60<0).mean()*100,1),'驗證 down',round((F[F.seg=="驗證"].r60<0).mean()*100,1))
