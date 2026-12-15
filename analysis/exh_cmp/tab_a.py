import pandas as pd, numpy as np, json, sys
sys.stdout.reconfigure(encoding="utf-8")
A=pd.read_csv('out/score_a.csv',dtype={'var':str})
PK={'p15':'p15a_5','p10':'p10a_24','p19':'p19a_13','p28':'p28a_25','p03':'p03a_10','p13':'p13a_21','p09':'p09a_20','p25':'p25a_27'}
M=[x for b,a in PK.items() for x in (b,a)]
S=A[A['mode'].isin(M)].pivot_table(index='mode',columns='seg',values=['n','perday','top','catch','c_main','c_reb','reb_n','reb_top','main_top','gap','r15x','win','wash','cont'])
S.columns=[f'{a}_{b}' for a,b in S.columns]; S=S.loc[M]
for seg in ('調參','驗證'):
    r=S[f'top_{seg}'].rank(ascending=False)+S[f'win_{seg}'].rank(ascending=False)+S[f'r15x_{seg}'].rank(ascending=False)+S[f'wash_{seg}'].rank()
    S[f'rk_{seg}']=(r/4).rank(method='min').astype(int)
S.to_csv('out/cmp_a.csv',encoding='utf-8-sig')
pd.set_option('display.width',300)
print(S[[c for c in S.columns if c.endswith('驗證')]].round(2).to_string())
print(S[['rk_調參','top_調參','win_調參','c_reb_調參','catch_調參']].round(1).to_string())
