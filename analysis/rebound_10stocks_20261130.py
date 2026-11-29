import sqlite3, pandas as pd, numpy as np, sys
c=sqlite3.connect('file:E:/claude/tw_screener/data/stocks.db?mode=ro',uri=True)
codes=['2409','3105','6488','2327','4958','1519','2049','2449','6285','3035']
def rsi(s,n=14):
    d=s.diff(); u=d.clip(lower=0).ewm(alpha=1/n).mean(); v=(-d.clip(upper=0)).ewm(alpha=1/n).mean(); return 100-100/(1+u/v)
for code in codes:
    p=pd.read_sql('select date,open,high,low,close,volume,name from prices where code=? order by date',c,params=[code])
    p['date']=pd.to_datetime(p.date); p=p.set_index('date'); cl=p.close
    name=p.name.iloc[-1]; last=cl.iloc[-1]
    ma={n:cl.rolling(n).mean().iloc[-1] for n in (5,10,20,60,120,240)}
    r=rsi(cl).iloc[-1]
    lo9=p.low.rolling(9).min(); hi9=p.high.rolling(9).max(); rsv=(cl-lo9)/(hi9-lo9)*100
    k=rsv.ewm(alpha=1/3).mean(); d=k.ewm(alpha=1/3).mean()
    e12=cl.ewm(span=12).mean(); e26=cl.ewm(span=26).mean(); dif=e12-e26; sig=dif.ewm(span=9).mean(); osc=dif-sig
    bb_m=cl.rolling(20).mean(); bb_s=cl.rolling(20).std()
    vol=p.volume/1000
    h60=p.high[-60:].max(); h60d=p.high[-60:].idxmax().date(); h250=p.high[-250:].max()
    lo20=p.low[-20:].min(); lo20d=p.low[-20:].idxmin().date()
    print(f'\n===== {name}({code}) close {last}')
    print(f' chg1d {cl.pct_change().iloc[-1]*100:.1f}% 5d {(last/cl.iloc[-6]-1)*100:.1f}% 20d {(last/cl.iloc[-21]-1)*100:.1f}% 60d {(last/cl.iloc[-61]-1)*100:.1f}% 250d {(last/cl.iloc[-251]-1)*100:.1f}%')
    print(f' 60dHigh {h60} on {h60d} drawdown {(last/h60-1)*100:.1f}% ; 250dHigh {h250}; 20dLow {lo20} on {lo20d}; rebound from low {(last/lo20-1)*100:.1f}%')
    print(' MA',{k:round(v,1) for k,v in ma.items()}, ' bias20 %.1f%% bias60 %.1f%%'%((last/ma[20]-1)*100,(last/ma[60]-1)*100))
    print(f' RSI14 {r:.0f}  K {k.iloc[-1]:.0f} D {d.iloc[-1]:.0f}  MACD dif {dif.iloc[-1]:.2f} sig {sig.iloc[-1]:.2f} osc {osc.iloc[-1]:.2f} prev osc {osc.iloc[-2]:.2f},{osc.iloc[-3]:.2f}')
    print(f' BB lower {bb_m.iloc[-1]-2*bb_s.iloc[-1]:.1f} mid {bb_m.iloc[-1]:.1f} upper {bb_m.iloc[-1]+2*bb_s.iloc[-1]:.1f}; vol last {vol.iloc[-1]:.0f} vs 20d avg {vol[-21:-1].mean():.0f}')
    print(' last 12 days OHLCV:')
    for dt,row in p[-12:].iterrows(): print(f'   {dt.date()} O{row.open} H{row.high} L{row.low} C{row.close} V{row.volume/1000:.0f}')
    m=p.resample('ME').agg({'open':'first','high':'max','low':'min','close':'last','volume':'sum'}).dropna()
    print(' monthly last 14:')
    for dt,row in m[-14:].iterrows(): print(f'   {dt.strftime("%Y-%m")} O{row.open} H{row.high} L{row.low} C{row.close} V{row.volume/1e6:.0f}k')
    mm=m.close; print(f'  monthly MA5 {mm.rolling(5).mean().iloc[-1]:.1f} MA10 {mm.rolling(10).mean().iloc[-1]:.1f} MA20 {mm.rolling(20).mean().iloc[-1]:.1f}')
    # volume profile last 120 days
    q=p[-120:]; bins=np.linspace(q.low.min(),q.high.max(),13); tp=(q.high+q.low+q.close)/3
    vp=pd.Series(q.volume.values,index=pd.cut(tp,bins)).groupby(level=0,observed=False).sum()/1e3
    print(' 120d volume profile (lots):', '; '.join(f'{iv.left:.0f}-{iv.right:.0f}:{v:.0f}' for iv,v in vp.items()))
    # inst
    i=pd.read_sql('select date,fi,it,dp from inst where code=? order by date desc limit 60',c,params=[code])
    print(' INST (lots) last 10:', [(r.date[5:],round(r.fi),round(r.it),round(r.dp)) for r in i[:10].itertuples()])
    for n in (5,20,60): print(f'   sum{n}: fi {i.fi[:n].sum():.0f} it {i.it[:n].sum():.0f} dp {i.dp[:n].sum():.0f}')
    mg=pd.read_sql('select date,m_bal,s_bal from margin where code=? order by date desc limit 61',c,params=[code])
    print(f' MARGIN bal {mg.m_bal[0]:.0f} chg5 {mg.m_bal[0]-mg.m_bal[5]:.0f} chg20 {mg.m_bal[0]-mg.m_bal[20]:.0f} chg60 {mg.m_bal[0]-mg.m_bal[60]:.0f}; SHORT {mg.s_bal[0]:.0f} chg5 {mg.s_bal[0]-mg.s_bal[5]:.0f} chg20 {mg.s_bal[0]-mg.s_bal[20]:.0f}; 券資比 {mg.s_bal[0]/mg.m_bal[0]*100:.1f}%')
    sb=pd.read_sql('select date,bal from sbl where code=? order by date desc limit 21',c,params=[code])
    if len(sb)>5: print(f' SBL bal raw {sb.bal[0]:.0f} chg5 {(sb.bal[0]-sb.bal[5]):.0f} chg20 {(sb.bal[0]-sb.bal[min(20,len(sb)-1)]):.0f}')
    # broker: top net branches 5d and 20d from broker_hist
    for n in (1,5,20):
        ds=[r[0] for r in c.execute('select distinct date from broker where code=? order by date desc limit ?',(code,n))]
        if not ds: continue
        b=pd.read_sql('select branch,sum(buy-sell) net from broker where code=? and date>=? group by branch order by net',c,params=[code,ds[-1]])
        top=b.tail(6)[::-1]; bot=b.head(6)
        print(f'  BROKER {n}d ({ds[-1]}~): buy:',[(x,round(y)) for x,y in zip(top.branch,top.net)],' sell:',[(x,round(y)) for x,y in zip(bot.branch,bot.net)])
    # warrants
    w=pd.read_sql('select d.date, i.cp, sum(d.amount) amt from warrant_daily d join warrant_info i on d.code=i.code where d.und_code=? and d.date>=? group by d.date,i.cp order by d.date',c,params=[code,'2026-11-01'])
    if len(w):
        pv=w.pivot(index='date',columns='cp',values='amt').fillna(0)/1e6
        print(' WARRANT amt (M NTD) C/P last 8:',[(d[5:],round(r.get('C',0),1),round(r.get('P',0),1)) for d,r in pv[-8:].iterrows()])
    wb=pd.read_sql('select wb.branch, i.cp, sum(wb.buy-wb.sell) net from warrant_broker wb join warrant_info i on wb.code=i.code where i.und_code=? and wb.date>=? group by wb.branch,i.cp order by net desc',c,params=[code,'2026-11-23'])
    if len(wb): print(' WARRANT broker net 11/23~ top:',[(r.branch,r.cp,round(r.net)) for r in wb[:5].itertuples()], ' bottom:',[(r.branch,r.cp,round(r.net)) for r in wb[-3:].itertuples()])
    at=c.execute('select date,clauses from attention where code=? and date>=? ',(code,'2026-10-15')).fetchall()
    ds=c.execute('select start,end,measure from disposal where code=? and end>=?',(code,'2026-11-01')).fetchall()
    if at or ds: print(' ATTN',at,'DISP',ds)
