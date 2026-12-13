"""候選策略：明確規則 → 完整統計"""
from scan2 import *
D = pd.read_pickle(os.path.join(HERE, "..", "short_ai", "cache", "new_daily.pkl"))
MG = D[D.val_p >= 1].groupby("date").gap.median()
T["mkgap"] = T.date.map(MG)
def stat(x):
    if len(x) == 0: return dict(n=0)
    n = x.net.values; w = n[n > 0]; l = n[n <= 0]
    dm = x.groupby("date").net.mean().sort_index(); eq = dm.cumsum(); mdd = (eq - eq.cummax().clip(lower=0)).min()
    seq = x.sort_values(["date", "et"]).net.values <= 0; mx = cur = 0
    for v in seq: cur = cur + 1 if v else 0; mx = max(mx, cur)
    q = x.groupby("q").net.mean(); p = x.groupby("per").net.agg(["count", "mean"])
    return dict(n=len(n), days=len(dm), win=(n > 0).mean() * 100, avg=n.mean(), med=np.median(n), avgw=w.mean() if len(w) else np.nan, avgl=l.mean() if len(l) else np.nan,
                pf=w.sum() / -l.sum() if l.sum() < 0 else np.nan, dwin=(dm > 0).mean() * 100, mdd=mdd, maxlose=mx, stop=(x.why == "stop").mean() * 100, tp=(x.why == "tp").mean() * 100,
                hold=(x.xt - x.et).mean(), B_n=p["count"].get("B", 0), B=p["mean"].get("B", np.nan), S_n=p["count"].get("S", 0), S=p["mean"].get("S", np.nan),
                Q1=q.get("Q1", np.nan), Q2=q.get("Q2", np.nan), Q3=q.get("Q3", np.nan), Q4=q.get("Q4", np.nan))
STR = lambda x: (x.rs >= 3)
CANDS = [
 # ---------- 放空 ----------
 ("SA1", "強勢股早盤碰均價收不上", -1, "S1A_碰均價收不上_W1早盤", lambda x: (x.rs >= 3) & (x.mk_pc <= 0)),
 ("SA2", "前日漲3~9%＋早盤碰均價收不上", -1, "S1A_碰均價收不上_W1早盤", lambda x: (x.ret_p > 3) & (x.ret_p <= 9.3) & (x.rs >= 0)),
 ("SA3", "前日漲停＋早盤首破均價(今漲1~3%)", -1, "S1F_首破均價_W1早盤", lambda x: (x.plu >= 1) & (x.r_op > 1) & (x.r_op <= 3)),
 ("SA4", "前日漲停＋中盤碰均價收不上(強於大盤3%)", -1, "S1A_碰均價收不上_W2中盤", lambda x: (x.plu >= 1) & (x.rs >= 3)),
 ("SA5", "強勢股早盤首破均價", -1, "S1F_首破均價_W1早盤", lambda x: (x.rs >= 3) & (x.mk_pc <= 0)),
 ("SA6", "強勢股早盤站回再破", -1, "S1B_站回再破_W1早盤", lambda x: (x.rs >= 3) & (x.mk_pc <= 0)),
 ("SB1", "開高破開盤反彈不過(5日漲5~15%)", -1, "S7_開高破開盤反彈不過", lambda x: (x.ret5p > 5) & (x.ret5p <= 15)),
 ("SB2", "近漲停1分爆量長上影", -1, "S6_1分爆量長上影創高", lambda x: (x.r_pc > 7)),
 ("SB3", "抗跌股破均價(10:30起，前日漲停)", -1, "S2_抗跌股破均價_10:30起", lambda x: (x.plu >= 1)),
 ("SC1", "使用者原版：碰均價收不上(全部、早盤)", -1, "S1A_碰均價收不上_W1早盤", None),
 ("SC2", "使用者原版：站回再破(全部、早盤)", -1, "S1B_站回再破_W1早盤", None),
 ("SC3", "使用者原版：碰均價收不上(中盤)", -1, "S1A_碰均價收不上_W2中盤", None),
 ("SC4", "使用者原版：碰均價收不上(尾盤)", -1, "S1A_碰均價收不上_W3尾盤", None),
 ("SC5", "首破均價就空(早盤、全部)", -1, "S1F_首破均價_W1早盤", None),
 ("SC6", "抗跌股破均價(10:30起，全部)", -1, "S2_抗跌股破均價_10:30起", None),
 ("SC7", "量縮創高後破低", -1, "S3_量縮創高後破低", None),
 ("SC8", "窄幅盤整跌破", -1, "S4_窄幅盤整跌破", None),
 ("SC9", "開高破開盤反彈不過(全部)", -1, "S7_開高破開盤反彈不過", None),
 # ---------- 做多 ----------
 ("LA1", "開低≥3%＋昨跌≥3% 開盤買", 1, "L13_開低3%開盤買", lambda x: (x.ret_p <= -3)),
 ("LA2", "開低≥3%＋5日跌≥5% 開盤買", 1, "L13_開低3%開盤買", lambda x: (x.ret5p <= -5)),
 ("LA3", "前日漲停今開低≥3% 開盤買", 1, "L1_前日漲停開盤買", lambda x: (x.gap <= -3)),
 ("LA4", "跌≥4%後收過開盤15分高", 1, "L3_15分區間帶量突破", lambda x: (x.r_pc <= -4)),
 ("LB1", "開低≥3% 開盤買(全部)", 1, "L13_開低3%開盤買", None),
 ("LB2", "前日漲停開盤買(全部)", 1, "L1_前日漲停開盤買", None),
 ("LB3", "前日漲停開平~開高3%內 開盤買", 1, "L1_前日漲停開盤買", lambda x: (x.gap > -1) & (x.gap <= 3)),
 ("LB4", "守首根5分低再攻(全部)", 1, "L2_守首根5分低再攻", None),
 ("LB5", "守首根5分低再攻(前日漲停)", 1, "L2_守首根5分低再攻", lambda x: x.plu >= 1),
 ("LB6", "守首分鐘低再攻", 1, "L2m_守首分鐘低再攻", None),
 ("LB7", "15分區間帶量突破", 1, "L3_15分區間帶量突破", None),
 ("LB8", "旗形突破", 1, "L6_旗形突破", None),
 ("LB9", "首次碰7%追漲停", 1, "L7_首次碰7%追", None),
 ("LB10", "前日強收突破首根高", 1, "L9_前日強收突破首根高", None),
 ("LB11", "弱盤中強勢股創高", 1, "L8_弱盤中強勢股創高", None),
 ("LB12", "午後帶量創高", 1, "L10_午後帶量創高", None),
 ("LB13", "開高回測平盤不破", 1, "L11_開高回測平盤不破", None),
 ("LB14", "強勢回測均價收紅", 1, "L4_強勢回測均價收紅", None),
 ("LB15", "開低帶量收復平盤", 1, "L5_開低帶量收復平盤", None),
 ("LB16", "急殺爆量V轉", 1, "L12_急殺爆量V轉", None),
 ("LB17", "開低≥3% 等首根5分收紅才買", 1, "L13b_開低3%首根收紅買", None),
 ("L00", "基準：開盤買(全部)", 1, "L0_開盤買", None),
 ("L01", "基準：09:30 買(全部)", 1, "L0_0930買", None),
]
def sel(c):
    key, nm, side, rule, f = c
    x = T[T.rule == rule]
    if f is not None: x = x[f(x).fillna(False).values]
    return x
if __name__ == "__main__":
    pd.set_option("display.width", 300); pd.set_option("display.max_rows", 500)
    rows = []
    for c in CANDS:
        x = sel(c)
        for e, g in x.groupby("exit"):
            rows.append(dict(key=c[0], name=c[1], exit=e, **stat(g)))
    R = pd.DataFrame(rows); R.to_pickle(os.path.join(HERE, "cache", "cand.pkl"))
    print(R.round(2).to_string())
