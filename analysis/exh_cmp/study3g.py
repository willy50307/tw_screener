import sys, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
L=pd.read_pickle('cache/lamp_out.pkl'); L=L[(L.side=='o')&(L.kind=='exh')]
LA=pd.read_pickle('cache/lamp_out_a.pkl'); AM={'p15a_5':'p15a','p13a_21':'p13a','p09a_20':'p09a'}
LA=LA[LA['mode'].isin(AM)].copy(); LA['mode']=LA['mode'].map(AM)
M=["p15a","p15","p13a","p13","p09a","p09","p28","p03","p25","p10"]
X=pd.concat([L[L['mode'].isin(M)],LA],ignore_index=True)
def grp(r):
    d=r.key[:8]
    if r.seg=='調參': return '12/14' if d=='20261214' else '調參(11/02~12/11)'
    return '12/15' if d=='20261215' else '12/09、12/11'
X['g']=X.apply(grp,axis=1)
B=pd.read_csv('out/base.csv').query("side=='o'").set_index('seg')
T=X.groupby(['mode','g']).agg(n=('top','size'),top=('top','mean'),win=('win','mean'),wash=('wash','mean'),r15=('r15','mean')).reset_index()
T['top']*=100; T['win']*=100; T['wash']*=100
P=T.pivot_table(index='mode',columns='g',values=['n','top','win']).reindex(M)
P.to_csv('out/s3_bydate.csv',encoding='utf-8-sig'); pd.set_option('display.width',250); print(P.round(0).to_string())
# 12/15 基準（亂亮）
print(B)
