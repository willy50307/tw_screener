"""→ analysis/當沖神器_竭盡模式總比較_20261215.pdf"""
import os, re, json, subprocess, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out"); FIG = os.path.join(HERE, "fig").replace("\\", "/")
img = lambda f, w=100: f'<img src="file:///{FIG}/{f}" style="width:{w}%">'
TIPS = json.load(open(os.path.join(HERE, "cache", "tips.json"), encoding="utf-8"))
META = json.load(open(os.path.join(HERE, "cache", "meta.json"), encoding="utf-8"))
R = pd.read_csv(os.path.join(OUT, "score.csv")); B = pd.read_csv(os.path.join(OUT, "base.csv"))
O = pd.read_csv(os.path.join(OUT, "modes_o.csv"), index_col=0); I = pd.read_csv(os.path.join(OUT, "modes_i.csv"), index_col=0)
F = pd.read_csv(os.path.join(OUT, "fam_o.csv"), index_col=0); C = pd.read_csv(os.path.join(OUT, "conf_o.csv"), index_col=0)
W = pd.read_csv(os.path.join(OUT, "weak_o.csv"), index_col=0)


def fmt(v, d=1):
    if isinstance(v, str): return v
    if v is None or (isinstance(v, float) and not np.isfinite(v)): return "–"
    if isinstance(v, (int, np.integer)) or (float(v).is_integer() and abs(v) >= 10): return f"{int(v):,}"
    return f"{v:.{d}f}"


def tbl(df, cols, heads, dd=None, left=(0,), hl=None):
    dd = dd or {}
    h = "<table><tr>" + "".join(f"<th>{x}</th>" for x in heads) + "</tr>"
    for _, r in df.iterrows():
        cls = ' class="hl"' if (hl is not None and hl(r)) else ""
        h += f"<tr{cls}>" + "".join(f'<td{" class=l" if i in left else ""}>{fmt(r[c], dd.get(c, 1))}</td>' for i, c in enumerate(cols)) + "</tr>"
    return h + "</table>"


nd = pd.Series({k: m["seg"] for k, m in META.items()}).value_counts()
dsub = pd.Series([k[:8] for k, m in META.items() if m["seg"] == "驗證"]).value_counts().sort_index()
bo = B[(B.side == "o") & (B.seg == "驗證")].iloc[0]; bi = B[(B.side == "i") & (B.seg == "驗證")].iloc[0]
bo15 = B[(B.side == "o") & (B.seg == "驗證1215")].iloc[0]; bo09 = B[(B.side == "o") & (B.seg == "驗證1209-11")].iloc[0]
TOP5 = O[O["n_驗證"] >= 60].head(5)

# ---------- 全模式表（買盤）
O["rank"] = O.rk_v.map(lambda x: "" if not np.isfinite(x) else int(x))
O["r15raw"] = O["r15_驗證"]
cols = ["name", "fam", "n_驗證", "perday_驗證", "top_驗證", "catch_驗證", "dtop_驗證", "gap_驗證", "r5x_驗證", "r15x_驗證", "r30x_驗證", "win_驗證", "wash_驗證", "cont_驗證", "top_調參", "win_調參", "rank"]
heads = ["模式", "家族", "顆數", "每檔每天", "在頂%", "抓頂%", "在日頂%", "離頂%", "5分跌", "15分跌", "30分跌", "勝率%", "被洗%", "再創高%", "調參在頂%", "調參勝率%", "排名"]
DD = {"perday_驗證": 2, "gap_驗證": 2, "r5x_驗證": 2, "r15x_驗證": 2, "r30x_驗證": 2}
ALL_O = tbl(O, cols, heads, DD, left=(0, 1), hl=lambda r: r["rank"] != "" and r["rank"] <= 5)
# 賣盤：燈完全一樣的合併
I["grp"] = I.groupby("sig").name.transform(lambda s: "、".join(s))
I1 = I.drop_duplicates("sig").copy()
I1 = I1.sort_values("score_v")
ALL_I = tbl(I1, ["grp", "n_驗證", "perday_驗證", "top_驗證", "catch_驗證", "gap_驗證", "r15x_驗證", "win_驗證", "wash_驗證", "top_調參", "win_調參"],
            ["模式（燈號完全一樣的放一起）", "顆數", "每檔每天", "在頂%", "抓頂%", "離頂%", "15分漲 扣基準", "勝率%", "被洗%", "調參在頂%", "調參勝率%"],
            {"perday_驗證": 2, "gap_驗證": 2, "r15x_驗證": 2})
ngrp_o = O.sig.nunique()
# 家族、確認
F2 = F.reset_index(); Ft = tbl(F2, ["fam", "模式數", "每天", "在頂", "抓頂", "勝率", "被洗", "r15x", "在頂_調參"], ["家族", "模式數", "每檔每天", "在頂%", "抓頂%", "勝率%", "被洗%", "15分跌 扣基準", "調參在頂%"], {"每天": 2, "r15x": 2})
C2 = C.reset_index(); C2["conf"] = C2.conf.map({True: "有「回落確認」", False: "沒有確認（直接亮）"})
Ct = tbl(C2, ["conf", "perday_驗證", "top_驗證", "catch_驗證", "win_驗證", "wash_驗證", "r15x_驗證", "gap_驗證", "top_調參"], ["推01~30", "每檔每天", "在頂%", "抓頂%", "勝率%", "被洗%", "15分跌 扣基準", "離頂%", "調參在頂%"], {"perday_驗證": 2, "r15x_驗證": 2, "gap_驗證": 2})
# 鏈：基本 → 強 → 確認
def g(m, c): return O.loc[m, c]
CHAIN = pd.DataFrame([dict(step=f"{a}", **{c: g(m, c) for c in ["perday_驗證", "top_驗證", "catch_驗證", "win_驗證", "wash_驗證", "r15x_驗證", "gap_驗證"]}) for a, m in
                      [("平衡（基本）", "bal"), ("→ 平衡・強（波段≥2%、推≥2段）", "bals"), ("→ 推09 平衡・轉弱後確認（再等回落 0.5%）", "p09"),
                       ("小哥式（基本）", "xg"), ("→ 小哥式・強", "xgs"), ("→ 推13 小哥式・轉弱後確認", "p13"), ("嚴格（基本）", "strict"), ("→ 推03 嚴格・轉弱後確認", "p03")]])
CHt = tbl(CHAIN, ["step", "perday_驗證", "top_驗證", "catch_驗證", "win_驗證", "wash_驗證", "r15x_驗證", "gap_驗證"], ["", "每檔每天", "在頂%", "抓頂%", "勝率%", "被洗%", "15分跌 扣基準", "離頂%"], {"perday_驗證": 2, "r15x_驗證": 2, "gap_驗證": 2})
# 前五名分段
rows = []
for m in TOP5.index:
    for seg in ("調參", "驗證1209-11", "驗證1215"):
        x = R[(R["mode"] == m) & (R.side == "o") & (R.kind == "exh") & (R.seg == seg)].iloc[0]
        rows.append(dict(name=TIPS[m]["name"], seg=seg, n=x.n, top=x.top, win=x.win, wash=x.wash, r15=x.r15, r15x=x.r15x if "r15x" in x else np.nan, gap=x.gap, early=x.early))
T5 = pd.DataFrame(rows)
bmap = B.set_index(["side", "seg"]).r15
T5["r15x"] = [r.r15 - bmap[("o", r.seg)] for r in T5.itertuples()]
T5t = tbl(T5, ["name", "seg", "n", "top", "win", "wash", "r15", "r15x", "gap", "early"], ["模式", "段", "顆數", "在頂%", "勝率%", "被洗%", "15分跌", "扣基準", "離頂%", "10點前%"], {"r15": 2, "r15x": 2, "gap": 2})
# 轉弱燈
Wv = W[W["n_驗證"] >= 60].drop_duplicates("sig").sort_values("top_驗證", ascending=False).head(12)
Wt = tbl(Wv, ["name", "n_驗證", "perday_驗證", "top_驗證", "catch_驗證", "win_驗證", "wash_驗證", "cont_驗證", "r15x_驗證"], ["模式的「轉弱」燈", "顆數", "每檔每天", "在頂%", "抓頂%", "勝率%", "被洗%", "再創高%", "15分跌 扣基準"], {"perday_驗證": 2, "r15x_驗證": 2})
# 附錄：模式說明
def clean(t):
    t = re.split(r"。?(竭盡在頂|回推)", t)[0]; return t
APP = "<table><tr><th>代號</th><th>名稱</th><th>規則（程式裡的說明，拿掉舊的回推數字）</th></tr>" + "".join(
    f"<tr><td>{k}</td><td class=l>{v['name']}</td><td class=l>{clean(v['tip'])}</td></tr>" for k, v in TIPS.items()) + "</table>"

t5 = lambda i, c: TOP5.iloc[i][c]
CSS = """@page { size: A4 landscape; margin: 11mm 11mm; }
body { font-family: "Microsoft JhengHei", sans-serif; color:#191919; font-size:10pt; line-height:1.55; }
h1 { font-size:17pt; margin:0 0 4px; } h2 { font-size:13pt; border-bottom:2px solid #257de0; padding-bottom:2px; margin-top:14px; }
h3 { font-size:11pt; margin:10px 0 4px; } .sub { color:#666; font-size:9pt; }
.box { background:#f3f7fd; border-left:4px solid #257de0; padding:6px 12px; margin:8px 0; } .warn { background:#fff6ee; border-left:4px solid #f47230; padding:6px 12px; margin:8px 0; }
table { border-collapse:collapse; margin:4px 0; font-size:7.9pt; width:100%; } th,td { border:1px solid #ddd; padding:1px 3px; text-align:center; }
th { background:#f4f4f4; font-weight:600; } td.l { text-align:left; } tr.hl td { background:#fff3e6; } .pb { page-break-before:always; } li { margin:2px 0; }
.small { font-size:8.4pt; color:#555; } .two { display:flex; gap:14px; } .two > div { flex:1; }"""

H = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>竭盡模式總比較</title><style>{CSS}</style></head><body>
<h1>當沖神器：全部 {len(TIPS)} 種竭盡模式，同一批錄影、同一套標準重比</h1>
<div class="sub">2026-12-15｜只回測，沒改當沖神器程式｜燈號 = node 直接跑 static/daytrade.js（跟盤中一樣，只用當下以前的資料）｜程式 analysis/exh_cmp/（prep → dump.js → score → ana → build）</div>

<div class="box"><b>結論</b>
<ol>
<li><b>買盤竭盡前五名（驗證段）</b>：
① {t5(0,'name')}（在頂 {t5(0,'top_驗證'):.0f}%、勝率 {t5(0,'win_驗證'):.0f}%，但每檔每天只 {t5(0,'perday_驗證'):.2f} 顆）、
② {t5(1,'name')}（{t5(1,'top_驗證'):.0f}%／{t5(1,'win_驗證'):.0f}%）、
③ {t5(2,'name')}（{t5(2,'top_驗證'):.0f}%／{t5(2,'win_驗證'):.0f}%）、
④ {t5(3,'name')}（{t5(3,'top_驗證'):.0f}%／{t5(3,'win_驗證'):.0f}%，抓頂 {t5(3,'catch_驗證'):.0f}% 最多）、
⑤ {t5(4,'name')}（{t5(4,'top_驗證'):.0f}%／{t5(4,'win_驗證'):.0f}%）。
<b>五個全是「先轉弱、再等價格從高點回落 0.5~0.6% 才亮」的確認型。</b>亂猜基準在頂只有 {bo.top:.1f}%、勝率 {bo.win:.0f}%。</li>
<li><b>造成差異的第一大原因是「有沒有等回落確認」</b>：同一個底（平衡）從 基本 → 強 → 確認，在頂 {g('bal','top_驗證'):.0f}% → {g('bals','top_驗證'):.0f}% → {g('p09','top_驗證'):.0f}%，每天顆數 {g('bal','perday_驗證'):.1f} → {g('bals','perday_驗證'):.1f} → {g('p09','perday_驗證'):.1f}。
確認型的代價是晚一點、少一點，但「離頂」反而更小（亮在真正的頂之後一點，而不是拉升半路）。</li>
<li><b>第二是頻率</b>：每檔每天亮 &gt;5 顆的（現行、平衡、小哥式）在頂都 &lt;20%，只能當「現在有人在推」的提示；亮 0.3~1 顆的才有 50~65%。</li>
<li><b>推31~45 新訊號家族普遍輸給推21~30</b>（中位在頂 {F.loc['推31~45 新訊號','在頂']:.0f}% vs {F.loc['推21~30','在頂']:.0f}%）；推32 假突破→MACD 驗證段 59% 但只有 41 顆、調參段 38%，不穩。</li>
<li><b>驗證段普遍比調參段差</b>（推01~30 中位 −5~10 個百分點），模式說明裡寫的「後段 70%+」在沒看過的資料上大多掉到 50~57%。前五名掉得少。</li>
<li><b>賣盤竭盡全部偏弱</b>：最好的一組（小哥式系列）在頂 {I1.iloc[0]['top_驗證']:.0f}%、勝率 {I1.iloc[0]['win_驗證']:.0f}%（亂猜 {bi.top:.1f}%／{bi.win:.0f}%），抄底 15 分後扣基準只多 +{I1.iloc[0]['r15x_驗證']:.2f}%。推系列的賣盤燈跟各自的基底一樣（程式設計如此），所以 {len(I)} 個模式其實只有 {I.sig.nunique()} 種賣盤燈。不建議拿賣盤竭盡進場。</li>
</ol></div>

<div class="warn"><b>限制</b>：驗證段 {int(nd['驗證'])} 檔日裡 {int(dsub.get('20261215',0))} 檔是 <b>12/15 單一天</b>（群益盤後補抓 19 族群），12/15 偏弱（亂空 15 分平均 +{bo15.r15:.2f}%，12/09~11 只有 +{bo09.r15:.2f}%），所以一律看「扣基準」欄；12/09~11 是 0050 成分股（朋友永豐錄的，量偏大、波動小），模式燈很少。
所有模式都是用調參段那 99 檔日做出來的，所以只有驗證段算公平比較。報酬沒扣成本、滑價。</div>

<h2 class="pb">1. 資料怎麼分</h2>
<table><tr><th>段</th><th>日期</th><th>檔日</th><th>來源</th><th>說明</th></tr>
<tr><td>調參段</td><td class=l>11/02~12/14（14 天）</td><td>{int(nd['調參'])}</td><td class=l>看盤錄影（群益）</td><td class=l>之前做平衡／嚴格／小哥式／分級／推比／推01~45 時都看過這些，成績會偏好看</td></tr>
<tr><td>驗證段 A</td><td class=l>12/09、12/11</td><td>{int(dsub.get('20261209',0)+dsub.get('20261211',0))}</td><td class=l>朋友 RIDGE 永豐逐筆（0050 成分股）</td><td class=l>12/10 從 09:27 才開始錄，不能用；這兩天已在調參段的 8 檔不重複算</td></tr>
<tr><td>驗證段 B</td><td class=l>12/15</td><td>{int(dsub.get('20261215',0))}</td><td class=l>群益盤後補抓（每日補抓 19 族群 187 檔）</td><td class=l>一天 300 筆以下、09:05 後才成交的冷門股剔除（32 檔）</td></tr>
</table>
<p class="small">每檔日：有昨收、09:05 前有成交、13:00 後還有成交、≥300 筆；13:30:05 以後切掉。真拉升的頂：買盤 驗證段 486 個、調參段 242 個；賣盤（真下殺的底）446／266 個。</p>

<h2>2. 評分標準（白話）</h2>
<table><tr><th>欄位</th><th>怎麼算</th><th>白話</th><th>好的方向</th></tr>
<tr><td>在頂%（精準度）</td><td class=l>燈亮在某段「真拉升」的頂 ±5 分鐘內、價格差 ≤0.6%（以昨收算）。真拉升 = 5 秒價從低點漲 ≥2%、之後跌 ≥1.5%</td><td class=l>亮 10 顆有幾顆真的是頂</td><td>高</td></tr>
<tr><td>抓頂%</td><td class=l>全部真拉升的頂裡，有幾成至少被一顆燈在頂抓到</td><td class=l>真的頂有幾成會提醒你</td><td>高</td></tr>
<tr><td>在日頂%</td><td class=l>燈在當天最高點 ±5 分、0.6% 內</td><td class=l>抓到「今天最高」的比例</td><td>高</td></tr>
<tr><td>離頂%</td><td class=l>燈的價格比「亮燈前後 30 分內最高價」低幾 %，取中位數</td><td class=l>空在離最高點多遠（0 = 空在最高）</td><td>小</td></tr>
<tr><td>每檔每天</td><td class=l>顆數 ÷ 檔日數</td><td class=l>看 1 檔一天會叫幾次</td><td>看用途</td></tr>
<tr><td>5／15／30 分跌</td><td class=l>亮燈後 5/15/30 分鐘價格往下走幾 %，<b>減掉亂猜基準</b>（同段每分鐘亂亮一顆的平均）</td><td class=l>空下去之後平均賺幾 %（扣掉當天大盤順風）</td><td>高</td></tr>
<tr><td>勝率%</td><td class=l>30 分內先跌 1%，才漲 0.5%</td><td class=l>「停利 1%、停損 0.5%」先打到停利的比例</td><td>高</td></tr>
<tr><td>被洗%</td><td class=l>30 分內又漲到亮燈價 +1%</td><td class=l>停損放 1% 會被打掉的比例</td><td>低</td></tr>
<tr><td>再創高%</td><td class=l>15 分內比亮燈前 45 分的最高再高 0.5%</td><td class=l>只是休息、還會再創高</td><td>低</td></tr>
</table>
<p class="small">賣盤竭盡把價格上下翻過來，用同一套算（在底、15 分漲幾 %、被洗 = 又跌 1%）。亂猜基準（驗證段）買盤：在頂 {bo.top:.1f}%、勝率 {bo.win:.1f}%、被洗 {bo.wash:.1f}%、15 分跌 {bo.r15:+.2f}%；賣盤：在底 {bi.top:.1f}%、勝率 {bi.win:.1f}%、被洗 {bi.wash:.1f}%。</p>
<p><b>排名依據</b>：驗證段、顆數 ≥60（約每檔每 4 天 1 顆以上，太少的不排）的模式，分別排 在頂%、勝率%、15 分跌（扣基準）、被洗%（越低越好），四個名次平均；越小越前面。「在頂」管準不準、「勝率／15 分跌」管空下去賺不賺、「被洗」管停損會不會被打。</p>

<h2 class="pb">3. 買盤竭盡：前五名</h2>
{img("f3_top15_o.png", 92)}
<h3>前五名在各段的成績</h3>
{T5t}
<p class="small">12/09~11 那段顆數很少（權值股不常拉 2%），主要靠 12/15；兩段方向一致。</p>
<table><tr><th>名次</th><th>模式</th><th>怎麼亮</th><th>優點</th><th>缺點</th><th>適合</th></tr>
<tr><td>1</td><td class=l>{t5(0,'name')}</td><td class=l>小哥式切段；先有「高潮推」（波段 ≥3%、這推 ≥1.5%）上膛，之後從高點回落 0.5% 沒再過高才亮</td><td class=l>最準：在頂 {t5(0,'top_驗證'):.0f}%、勝率 {t5(0,'win_驗證'):.0f}%、15 分跌扣基準 +{t5(0,'r15x_驗證'):.2f}%；離頂 {t5(0,'gap_驗證'):.2f}%</td><td class=l>很少：每檔每天 {t5(0,'perday_驗證'):.2f} 顆、只抓到 {t5(0,'catch_驗證'):.0f}% 的頂；調參段第 {int(t5(0,'rk_t'))} 名（驗證段才衝上來，樣本 65 顆要再看）</td><td class=l><b>進場用</b>（大波段急拉後的空點）</td></tr>
<tr><td>2</td><td class=l>{t5(1,'name')}</td><td class=l>嚴格切段；轉弱（強燈）之後回落 0.6% 才亮</td><td class=l>兩段都穩：調參在頂 {t5(1,'top_調參'):.0f}% → 驗證 {t5(1,'top_驗證'):.0f}%；勝率 {t5(1,'win_驗證'):.0f}%</td><td class=l>每天 {t5(1,'perday_驗證'):.2f} 顆、抓頂 {t5(1,'catch_驗證'):.0f}%；離頂 {t5(1,'gap_驗證'):.2f}%，比推13 晚一點</td><td class=l><b>進場用</b></td></tr>
<tr><td>3</td><td class=l>{t5(2,'name')}</td><td class=l>小哥式切段；轉弱之後回落 0.5% 才亮</td><td class=l>準度和數量平衡：在頂 {t5(2,'top_驗證'):.0f}%、抓頂 {t5(2,'catch_驗證'):.0f}%、離頂 {t5(2,'gap_驗證'):.2f}%（前五最小）；調參段第 {int(t5(2,'rk_t'))} 名，最穩定</td><td class=l>被洗 {t5(2,'wash_驗證'):.0f}%，停損 1% 每 3 次約 1 次被打</td><td class=l><b>進場用＋提醒用</b>（如果只選一個，選這個）</td></tr>
<tr><td>4</td><td class=l>{t5(3,'name')}</td><td class=l>平衡切段；轉弱之後回落 0.5% 才亮</td><td class=l>前五名裡抓頂最多（{t5(3,'catch_驗證'):.0f}%）、每天 {t5(3,'perday_驗證'):.2f} 顆；被洗 {t5(3,'wash_驗證'):.0f}% 前五最低</td><td class=l>在頂 {t5(3,'top_驗證'):.0f}%，一半是半路</td><td class=l><b>提醒用</b>（亮了去看盤，配合五檔／K棒再決定）</td></tr>
<tr><td>5</td><td class=l>{t5(4,'name')}</td><td class=l>20 個數據打分前 20% 的燈上膛，之後回落 0.6% 才亮</td><td class=l>勝率 {t5(4,'win_驗證'):.0f}%、在頂 {t5(4,'top_驗證'):.0f}%；調參段也不錯（{t5(4,'top_調參'):.0f}%）</td><td class=l>評分靠 20 個特徵，比較黑箱；離頂 {t5(4,'gap_驗證'):.2f}% 前五最大</td><td class=l><b>進場用</b>（跟推03 互相確認）</td></tr>
</table>
<p class="small">差一點的：推14 平衡・評分後確認（第 6）、推27 嚴格・高潮後確認、推21、推22（並列第 7）。推32 新・共振・假突破→MACD 在頂 59%、被洗只有 20%，但只有 41 顆、調參段才 38%，沒列入排名。</p>

<h2 class="pb">4. 買盤竭盡：全部模式成績（驗證段）</h2>
<p class="small">「5/15/30分跌」都已扣亂猜基準（%）；橘色 = 前五名；排名空白 = 顆數 &lt;60。燈號完全一樣的模式共 {ngrp_o} 種。</p>
{ALL_O}

<h2 class="pb">5. 為什麼差這麼多</h2>
<div class="two"><div>{img("f1_freq_top_o.png")}</div><div>{img("f2_stab_o.png")}</div></div>
<h3>(1) 等回落確認是最大差別</h3>
{CHt}
<ul>
<li>「基本燈」只是「一段外盤推完被內盤打斷」，拉升途中每推完一段就亮，所以在頂只有 11~28%，而且 15 分跌幅很小（拉升還沒結束）。</li>
<li>「強」加了波段 ≥2%、推 ≥2 段：把拉升初段的燈拿掉，在頂提高到 33~41%。</li>
<li>「確認」再要求價格從高點回落 0.5~0.6%、沒再過高：把「休息一下又創高」的燈拿掉（再創高從 48~60% 降到 30~40%），在頂到 51~57%。離頂反而變小，因為基本燈多半亮在拉升半路，真正的頂還在上面。</li>
</ul>
{Ct}
<h3>(2) 切段方式（平衡／嚴格／小哥式）影響比較小</h3>
<p>同樣是「轉弱後確認」：嚴格（推03）{g('p03','top_驗證'):.0f}%、小哥式（推13）{g('p13','top_驗證'):.0f}%、平衡（推09）{g('p09','top_驗證'):.0f}%，差 6 個百分點；平衡切得比較細、燈比較多（{g('p09','perday_驗證'):.2f} vs {g('p03','perday_驗證'):.2f} 顆），所以抓頂多、在頂略低。</p>
<h3>(3) 家族比較</h3>
{Ft}
<ul>
<li><b>分級／推比</b>（平衡・分級、嚴格・分級、推比）：竭盡要等量價背離（5 分K 收盤才判斷）或推比條件，亮得晚而且少；驗證段在頂只有 15~47%，在頂大幅掉（推比調參 48~69% → 驗證 30~47%）。</li>
<li><b>背離／評分但沒確認</b>（推01、推02、推07、推12、推17 等）：驗證段 31~46%，比調參段掉 6~33 個百分點——條件比較多、比較細，比較容易只配合調參段。</li>
<li><b>新訊號（推31~45）</b>：MACD、布林、外盤比、成交速度、K 線型態等，跟「誰在推」的內外盤資訊重複少，但單獨用不準（17~59%），而且有些需要筆數資料、顆數很少（推38 9 顆、推44 6 顆、推41 23 顆）。推40 最大量K→量縮新高 15 分跌扣基準 +1.26% 最大，但在頂只有 38%。</li>
<li><b>量縮確認</b>：在頂 1%，因為它要求高點之後 5 分鐘以上沒再創高，亮的時候價格已經離頂（離頂中位 {g('conf','gap_驗證'):.2f}%），不適合用「在頂」評分；15 分跌扣基準 +{g('conf','r15x_驗證'):.2f}% 也普通。</li>
<li><b>現行</b>：被洗最低（{g('now','wash_驗證'):.0f}%）是因為它多半亮在沒什麼波動的地方，不是因為準（在頂 {g('now','top_驗證'):.0f}%）。</li>
</ul>

<h2 class="pb">6. 賣盤竭盡（抄底）</h2>
{img("f4_freq_top_i.png", 62)}
{ALL_I}
<ul>
<li>推01~45、分級、推比的賣盤燈都直接用基底（平衡／嚴格／小哥式）的分級規則，所以燈號完全一樣，合併成一列。</li>
<li>最好的小哥式系列在底 {I1.iloc[0]['top_驗證']:.0f}%（亂猜 {bi.top:.1f}%），但勝率只有 {I1.iloc[0]['win_驗證']:.0f}%、被洗 {I1.iloc[0]['wash_驗證']:.0f}%，15 分扣基準 +{I1.iloc[0]['r15x_驗證']:.2f}%。驗證段偏空（12/15 弱），賣盤燈逆勢，成績本來就會差；但調參段也只有 7~13%，兩段都弱。</li>
<li>結論：賣盤竭盡目前只能當「殺盤可能告一段落」的<b>提醒</b>，不適合進場做多。</li>
</ul>

<h2 class="pb">7. 補充：分級／推系列的「轉弱」燈（買盤）</h2>
{Wt}
<p class="small">轉弱燈是確認型的前一步，在頂比對應的竭盡低，但比較早、比較多；適合「先提醒、等竭盡（確認）再進場」。只列顆數 ≥60、燈號不重複的前 12 種。</p>

<h2 class="pb">附錄：每個模式的規則</h2>
{APP}
<div class="sub">成本／滑價都沒扣。cache/lamps.json = 全部模式燈號；out/score.csv = 每個模式 × 邊 × 燈種 × 段 的全部數字；out/modes_o.csv、modes_i.csv = 排名用的寬表。</div>
</body></html>"""
open(os.path.join(HERE, "report.html"), "w", encoding="utf-8").write(H)
out = os.path.abspath(os.path.join(HERE, "..", "當沖神器_竭盡模式總比較_20261215.pdf"))
chrome = next(p for p in [r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"] if os.path.exists(p))
subprocess.run([chrome, "--headless", "--disable-gpu", "--allow-file-access-from-files", "--no-pdf-header-footer", f"--print-to-pdf={out}",
                "file:///" + os.path.join(HERE, "report.html").replace("\\", "/")], check=True, capture_output=True)
print(out, os.path.getsize(out))
