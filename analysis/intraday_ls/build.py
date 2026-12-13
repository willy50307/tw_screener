"""報告 → analysis/當沖放空做多_純走勢_20261213.pdf"""
import json, subprocess, html
from robust import *
R = pd.read_pickle(os.path.join(HERE, "cache", "cand.pkl"))
VW = pd.read_pickle(os.path.join(HERE, "cache", "vwap_tab.pkl"))
EXS = json.load(open(os.path.join(HERE, "cache", "examples.json"), encoding="utf-8"))
FIG = os.path.join(HERE, "fig").replace("\\", "/")
EXN = dict(close="不停損、收盤補", hod="停損＝當日最高+1檔", s3="停損 3%", s15="停損 1.5%", st="停損＝訊號K高點", st_tp2="訊號K高停損＋停利 2%", hod_t13="當日高停損、13:00 出",
           tp18="停利 1.8%／停損 1%", tp25="停利 2.5%／停損 1%", tp30="停利 3%／停損 1%", sl1_cl="停損 1%、不停利抱收盤", tp25_t11="停利 2.5%／停損 1%／11:00 出", st_tp25="停利 2.5%／停損＝結構低點")
def c(v, pct=True, d=2):
    if v != v: return "<td>–</td>"
    cls = "pos" if v > 0 else "neg" if v < 0 else ""
    return f'<td class="{cls}">{v:+.{d}f}{"%" if pct else ""}</td>'
def row_of(k, e):
    r = R[(R.key == k) & (R.exit == e)].iloc[0]; return r
def stat_table(items, extra_cols=True):
    h = ["<table><tr><th>代號</th><th>策略</th><th>出場</th><th>筆數</th><th>天數</th><th>勝率</th><th>每筆淨</th><th>PF</th><th>平均賺/賠</th><th>最大連虧</th><th>多頭2~8月</th><th>空頭9~12月</th><th>Q1 2~4月</th><th>Q2 5~8月</th><th>Q3 9~10月</th><th>Q4 11~12月</th></tr>"]
    for k, e in items:
        r = row_of(k, e)
        h.append(f"<tr><td><b>{k}</b></td><td class='l'>{html.escape(r['name'])}</td><td class='l'>{EXN.get(e, e)}</td><td>{r.n:,}</td><td>{r.days}</td><td>{r.win:.0f}%</td>{c(r.avg)}<td>{r.pf:.2f}</td><td>{r.avgw:+.2f}/{r.avgl:+.2f}</td><td>{r.maxlose}</td>{c(r.B)}{c(r.S)}{c(r.Q1)}{c(r.Q2)}{c(r.Q3)}{c(r.Q4)}</tr>")
    return "\n".join(h) + "</table>"
def exit_table(k, exits):
    h = [f"<table class='sm'><tr><th>出場方式</th><th>筆數</th><th>勝率</th><th>每筆淨</th><th>平均賺/賠</th><th>停損比例</th><th>停利比例</th><th>平均持有(分)</th><th>多頭</th><th>空頭</th></tr>"]
    for e in exits:
        q = R[(R.key == k) & (R.exit == e)]
        if not len(q): continue
        r = q.iloc[0]
        h.append(f"<tr><td class='l'>{EXN.get(e, e)}</td><td>{r.n:,}</td><td>{r.win:.0f}%</td>{c(r.avg)}<td>{r.avgw:+.2f}/{r.avgl:+.2f}</td><td>{r.stop:.0f}%</td><td>{r.tp:.0f}%</td><td>{r.hold:.0f}</td>{c(r.B)}{c(r.S)}</tr>")
    return "\n".join(h) + "</table>"
# 穩健度
rob = []; mon = {}
for k, e in [("SB2", "close"), ("SA2", "close"), ("SA1", "close"), ("SA3", "hod"), ("SA4", "hod"), ("SA5", "hod"), ("SA6", "close"), ("SB1", "close"), ("SB3", "hod"), ("SC1", "close"), ("SC2", "close"),
             ("LA3", "tp25"), ("LA1", "tp25"), ("LA2", "tp25"), ("LA4", "tp25"), ("LB1", "tp25"), ("LB2", "tp25"), ("LB4", "tp25"), ("LB7", "tp25")]:
    x = sel(CD[k]); x = x[x.exit == e]; m = x.groupby(x.date.str[5:7]).net.mean(); mon[(k, e)] = m
    dm = x.groupby("date").net.mean(); cs = x.groupby("code").net.sum().sort_values(ascending=False)
    rob.append(dict(k=k, e=e, codes=x.code.nunique(), mpos=f"{(m > 0).sum()}/{len(m)}", top5d=dm.sort_values().tail(5).sum() / dm.sum() * 100 if dm.sum() > 0 else np.nan,
                    top5c=cs.head(5).sum() / x.net.sum() * 100 if x.net.sum() > 0 else np.nan, trim=x.net[x.net < x.net.quantile(0.95)].mean(), worst=x.net.min()))
def rob_table(keys):
    h = ["<table class='sm'><tr><th>代號</th><th>出場</th><th>出現檔數</th><th>賺錢月份</th><th>最好5天占總獲利</th><th>最好5檔占總獲利</th><th>拿掉最好5%交易後每筆</th><th>最差一筆</th></tr>"]
    for r in rob:
        if r["k"] not in keys: continue
        h.append(f"<tr><td><b>{r['k']}</b></td><td class='l'>{EXN.get(r['e'])}</td><td>{r['codes']}</td><td>{r['mpos']}</td><td>{'–' if r['top5d'] != r['top5d'] else f'{r[chr(116)+chr(111)+chr(112)+chr(53)+chr(100)]:.0f}%'}</td><td>{'–' if r['top5c'] != r['top5c'] else f'{r[chr(116)+chr(111)+chr(112)+chr(53)+chr(99)]:.0f}%'}</td>{c(r['trim'])}{c(r['worst'])}</tr>")
    return "\n".join(h) + "</table>"
def mon_table(keys):
    ks = [x for x in mon if x[0] in keys]
    h = ["<table class='sm'><tr><th>月</th>" + "".join(f"<th>{k}</th>" for k, e in ks) + "</tr>"]
    for mo in ["02", "03", "04", "05", "06", "07", "08", "09", "10", "11", "12"]:
        h.append(f"<tr><td>{int(mo)} 月</td>" + "".join(c(mon[k].get(mo, np.nan)) for k in ks) + "</tr>")
    return "\n".join(h) + "</table>"
def ex_imgs(k):
    return "".join(f'<img class="ex" src="file:///{FIG}/{e["fn"]}">' for e in EXS if e["k"] == k)
def vw_table():
    h = ["<table class='sm'><tr><th>進場方式</th><th>時段</th><th>全部：筆數</th><th>全部：每筆淨</th><th>全部：勝率</th><th>全部 多頭/空頭</th><th>強勢股：筆數</th><th>強勢股：每筆淨</th><th>強勢股：勝率</th><th>強勢股 多頭/空頭</th></tr>"]
    for _, r in VW.iterrows():
        h.append(f"<tr><td class='l'>{r.typ}</td><td class='l'>{r.win}</td><td>{r.all_n:,}</td>{c(r.all_avg)}<td>{r.all_win:.0f}%</td><td>{r.all_B:+.2f} / {r.all_S:+.2f}</td><td>{r.s_n:,}</td>{c(r.s_avg)}<td>{r.s_win:.0f}%</td><td>{r.s_B:+.2f} / {r.s_S:+.2f}</td></tr>")
    return "\n".join(h) + "</table>"
# 前日漲停開盤買 依開盤跳空
x = T[(T.rule == "L1_前日漲停開盤買") & (T.exit == "tp25")]; x = x.assign(gb=pd.cut(x.gap, [-11, -3, -1, 1, 3, 5, 7, 10.5]))
LU = x.groupby("gb", observed=True).apply(lambda h: pd.Series(dict(n=len(h), win=(h.net > 0).mean() * 100, avg=h.net.mean(), B=h[h.per == "B"].net.mean(), S=h[h.per == "S"].net.mean())))
lu_lab = {"(-11.0, -3.0]": "開低 3% 以上", "(-3.0, -1.0]": "開低 1~3%", "(-1.0, 1.0]": "開平盤 ±1%", "(1.0, 3.0]": "開高 1~3%", "(3.0, 5.0]": "開高 3~5%", "(5.0, 7.0]": "開高 5~7%", "(7.0, 10.5]": "開高 7% 以上"}
lu_t = "<table class='sm'><tr><th>今天開盤</th><th>筆數</th><th>勝率</th><th>每筆淨</th><th>多頭</th><th>空頭</th></tr>" + "".join(
    f"<tr><td class='l'>{lu_lab[str(i)]}</td><td>{int(r.n)}</td><td>{r.win:.0f}%</td>{c(r.avg)}{c(r.B)}{c(r.S)}</tr>" for i, r in LU.iterrows()) + "</table>"
# 全部策略 × 出場 附錄
def full(prefix):
    h = ["<table class='xs'><tr><th>代號</th><th>策略</th><th>出場</th><th>筆數</th><th>勝率</th><th>每筆淨</th><th>PF</th><th>最大連虧</th><th>多頭</th><th>空頭</th><th>Q1</th><th>Q2</th><th>Q3</th><th>Q4</th></tr>"]
    for _, r in R[R.key.str[0] == prefix].iterrows():
        h.append(f"<tr><td>{r.key}</td><td class='l'>{html.escape(r['name'])}</td><td class='l'>{EXN.get(r.exit, r.exit)}</td><td>{r.n:,}</td><td>{r.win:.0f}%</td>{c(r.avg)}<td>{r.pf:.2f}</td><td>{r.maxlose}</td>{c(r.B)}{c(r.S)}{c(r.Q1)}{c(r.Q2)}{c(r.Q3)}{c(r.Q4)}</tr>")
    return "\n".join(h) + "</table>"
S0 = T[T.rule.str.startswith("S0_") & (T.exit == "close")]
s0 = S0.groupby("rule").apply(lambda h: pd.Series(dict(n=len(h), avg=h.net.mean(), win=(h.net > 0).mean() * 100, B=h[h.per == "B"].net.mean(), S=h[h.per == "S"].net.mean())))
s0_t = "<table class='sm'><tr><th>幾點放空（抱到收盤）</th><th>筆數</th><th>勝率</th><th>每筆淨</th><th>多頭</th><th>空頭</th></tr>" + "".join(
    f"<tr><td>{i[3:]}</td><td>{int(r.n):,}</td><td>{r.win:.0f}%</td>{c(r.avg)}{c(r.B)}{c(r.S)}</tr>" for i, r in s0.iterrows()) + "</table>"

CSS = """
@page { size: A4; margin: 13mm 11mm; }
body { font-family: 'Microsoft JhengHei', sans-serif; font-size: 10.2pt; color: #222; line-height: 1.55; }
h1 { font-size: 20pt; margin: 0 0 4px; } h2 { font-size: 14.5pt; border-left: 5px solid #257de0; padding-left: 8px; margin-top: 22px; page-break-after: avoid; }
h3 { font-size: 11.8pt; margin: 14px 0 5px; page-break-after: avoid; } .sub { color: #666; margin-bottom: 10px; }
table { border-collapse: collapse; width: 100%; margin: 6px 0 10px; font-size: 8.6pt; page-break-inside: avoid; }
th { background: #f1f3f6; font-weight: bold; } th, td { border: 1px solid #d8dce2; padding: 3px 5px; text-align: right; } td.l, th.l { text-align: left; }
table.sm { font-size: 8.4pt; } table.xs { font-size: 7.6pt; } table.xs td { padding: 2px 4px; }
.pos { color: #c0392b; font-weight: bold; } .neg { color: #14995a; }
.box { border: 1px solid #d8dce2; border-radius: 6px; padding: 8px 12px; margin: 8px 0; background: #fafbfc; page-break-inside: avoid; }
.key { background: #fff8e6; border-color: #f0d68a; } .warn { background: #fff1f0; border-color: #f2b8b5; }
.card { border: 1px solid #cfd6df; border-radius: 6px; padding: 8px 12px; margin: 10px 0; page-break-inside: avoid; }
.card h3 { margin-top: 0; } .tag { display: inline-block; padding: 0 7px; border-radius: 9px; font-size: 8.5pt; color: white; margin-right: 6px; }
.A { background: #c0392b; } .B { background: #e67e22; } .C { background: #7f8c8d; } .D { background: #34495e; }
img.full { width: 100%; margin: 4px 0; } img.ex { width: 49%; margin: 2px 0; } ul { margin: 4px 0 4px 18px; padding: 0; } li { margin: 2px 0; }
.pb { page-break-before: always; } .note { color: #555; font-size: 8.8pt; }
"""
def card(k, grade, rule_html, why, exits, extra=""):
    r = R[R.key == k].iloc[0]
    return f"""<div class="card"><h3><span class="tag {grade}">{grade} 級</span>{k}　{html.escape(r['name'])}</h3>
<div><b>規則：</b>{rule_html}</div><div class="note"><b>為什麼可能有效：</b>{why}</div>{exit_table(k, exits)}{extra}{ex_imgs(k)}</div>"""
SX = ["close", "hod", "s3", "s15", "st", "hod_t13"]; LX = ["tp18", "tp25", "tp30", "sl1_cl", "tp25_t11", "st_tp25"]
H = f"""<html><head><meta charset="utf-8"><style>{CSS}</style></head><body>
<h1>當沖純走勢研究：放空（1／5 分K＋價量）與做多</h1>
<div class="sub">2026/12/13　資料：熱門池 621 檔（2026 年曾漲停的股票）群益 1 分K，2026/2/2～12/11 共 207 個交易日、約 12.3 萬個「股票日」。只看前一天成交值 ≥1 億、股價 ≥10 元的股票。</div>

<div class="box key"><b>一頁結論</b><ul>
<li><b>「中盤、尾盤突然跌」不是每檔都有，是有條件的。</b>熱門池全部股票 11:00 以後放空抱到收盤，平均是賠的（11:00 空 −0.10%，13:00 空 −0.21%）。真正的跌大多發生在隔夜跳空，盤中整體反而偏漲一點。</li>
<li><b>你的均價線想法（跌破先不空、等反彈碰均價收不上再空）：全部股票做是 0 附近</b>（早盤 +0.03%，中盤 −0.13%，尾盤 −0.23%）。「等第二次」跟「第一次破就空」差不多，沒有比較好。</li>
<li><b>加一個條件就變成正的：只挑「比大盤強」的股票。</b>個股漲幅減掉大盤代理 ≥3%、大盤代理本身沒漲，早盤碰均價收不上空 → +0.29%，四個子期間都賺。這就是你說的「大盤不好他始終沒什麼跌」。</li>
<li><b>最穩的放空：SB2「接近漲停（漲 >7%）時，1 分K 爆量（≥ 前 30 分均量 6 倍）長上影創新高 → 下一分鐘空」</b>，+0.30%／筆，11 個月每個月都賺，最大單筆虧損只有 −3.2%（漲停封頂）。這最接近「買盤竭盡」。</li>
<li><b>放空不要設緊停損。</b>停損設在訊號K高點會被洗掉（勝率剩 24%、變成 −0.25%）。用「當日最高+1檔」或 3% 當災難停損，或乾脆抱到收盤。13:00 先回補也比抱到收盤差，代表這些股票最後 30 分鐘確實還會往下。</li>
<li><b>做多：追強的做法扣成本後幾乎全部賠錢</b>，包括你的兩個想法：漲停隔天開盤買 −0.11%、守第一根 5 分低再攻 −0.42%。隨便開盤買的基準就有 −0.35%（停利 2.5%、停損 1% 要勝率 36% 以上才打平）。</li>
<li><b>做多能賺的是「反彈」不是「追強」：</b>前日漲停但今天開低 ≥3% 開盤買 +0.67%（停利 2.5%），開低 ≥3% 且昨天已跌 ≥3% 開盤買 +0.54%。停利 1.8~3%、停損 1% 的設定剛好適合，平均 11 分鐘內就出場。</li>
<li><b>注意：</b>放空方案的獲利很依賴少數大跌日（例如 SA2 最好的 5 天占總獲利 92%），拿掉最好的 5% 交易有幾個會轉負。SB2、SA2 拿掉後還是正的。</li>
</ul></div>

<h2>研究方法</h2>
<ul>
<li><b>成交：</b>訊號出現在一根 K 棒收盤，下一分鐘開盤價成交。停損觸價時多算 1 檔滑價。停利用限價，同一分鐘停損和停利都碰到時算停損（保守）。收盤用 13:30 收盤價。</li>
<li><b>成本：</b>來回 0.25%（證交稅當沖減半 0.15%＋手續費約 3 折），表內所有「每筆淨」「勝率」都是<b>扣完成本</b>。</li>
<li><b>樣本外：</b>2026/2~8 加權大漲（多頭），9~12 月大跌（空頭）。只採用兩段都賺的。另外切成四段：Q1 2~4月、Q2 5~8月、Q3 9~10月、Q4 11~12月，A 級要四段都正。</li>
<li><b>大盤代理：</b>沒有 2~8 月的加權 1 分K，所以用「熱門池每一分鐘漲跌幅的中位數」代替大盤。實際操作可以用加權／櫃買指數漲跌幅來看，方向相同、數字會有差。</li>
<li><b>偏差：</b>熱門池是事後選的（2026 年曾經漲停），整體偏強，對做多有利、對放空不利，所以放空能賺的結果相對保守。成交量是張數。</li>
<li><b>多重比較：</b>條件是從很多組合掃出來的（放空 268 組、做多 10 組四段都正），難免有運氣成分。我只挑「有交易邏輯、四段都正、筆數 ≥250」的當 A/B 級。</li>
</ul>

<h2 class="pb">第一部分　放空（只看走勢、K棒、價量）</h2>
<h3>1. 先檢驗你的直覺：一天之中哪一段在跌？</h3>
<img class="full" src="file:///{FIG}/drift.png">
<div class="note">每一段都是「熱門池全部股票等權平均」。多頭期 13:00~13:15 還小漲，空頭期 12:30 以後才是連續小跌（−0.11、−0.12、−0.04）。開高的股票（跳空 >6%）開盤 15 分鐘平均跌 0.54%，前 1 小時最弱。</div>
{s0_t}
<div class="note">定時放空、抱到收盤（不挑股）全部是賠錢的，越晚空越差。所以要靠「挑股」，不能只靠時間。</div>

<h3>2. 你的均價線策略：三種進場 × 三個時段</h3>
<div class="box"><b>定義（5 分K）：</b>先在均價線上至少 3 根，之後：<br>
①<b>首破就空</b>：第一次 5 分K 收在均價下 → 下一根開盤空。<br>
②<b>碰均價收不上</b>（你的版本 A）：破了之後反彈，5 分K 高點碰到均價（差 0.2% 內）但收在均價下 → 空。<br>
③<b>站回後再破</b>（你的版本 B）：破了之後有一根收回均價上，下一根又收破 → 空。<br>
每個時段每天只取第一個訊號，不停損、收盤補。</div>
<img class="full" src="file:///{FIG}/vwap3.png">
{vw_table()}
<div class="note"><b>解讀：</b>不挑股的話三種做法都差不多是 0，中盤、尾盤更差。挑「比大盤強 ≥3% 且大盤代理沒漲」的強勢股之後，早盤三種都有 +0.26~0.29%，中盤 +0.13~0.19%，<b>空頭期比多頭期好很多</b>。尾盤（12:30 以後）才破均價就算是強勢股也不好，因為剩下的時間不夠跌。等第二次（②③）沒有比第一次破就空（①）更好，差別只是少做幾筆。</div>

<h3 class="pb">3. 好的放空方案</h3>
{stat_table([("SB2", "close"), ("SA2", "close"), ("SA1", "close"), ("SA3", "hod"), ("SA4", "hod"), ("SA6", "close"), ("SA5", "hod"), ("SB1", "close"), ("SB3", "hod")])}
<img class="full" src="file:///{FIG}/eq_short.png">
<h3>穩健度（這段一定要看）</h3>
{rob_table(["SB2", "SA2", "SA1", "SA3", "SA4", "SA5", "SA6", "SB1", "SB3", "SC1", "SC2"])}
<div class="note">「最好 5 天占總獲利」超過 100% 代表其他日子加起來是虧的。SA3、SA5、SB3 幾乎全靠幾個大跌日，算「大跌日放大器」：平常小賠、崩盤日賺很多。SB2 只有 35%，最分散。</div>
{mon_table(["SB2", "SA2", "SA1", "SA3", "SB1"])}

{card("SB2", "A", "當天漲幅 &gt;7%（接近漲停）、10:00~13:00 之間，某一根 <b>1 分K 創當日新高</b>，量 ≥ 前 30 分鐘平均量的 <b>6 倍</b>，而且上影線 ≥ 這根K棒全長的一半 → 下一分鐘開盤空，收盤補。",
      "接近漲停時最後一波大買單把價格推上去卻收不住，就是「買盤竭盡」。漲停封頂讓虧損上限很小（最差 −3.2%），停損反而不用設（停損 3% 幾乎不會被碰到，結果一樣）。", SX)}
{card("SA2", "A", "前一天漲 3~9.3%（沒漲停），今天比大盤代理強，09:30~11:00 第一次跌破均價後，反彈碰均價收不上 → 空，收盤補。",
      "昨天追進的人今天想賣，強勢股一旦守不住均價，買盤就縮手。四段都賺，但獲利集中在大跌日（最好 5 天占 92%）。", SX)}
{card("SA1", "B", "大盤代理在平盤以下、個股漲幅比大盤代理多 ≥3%（抗跌／逆勢強），09:30~11:00 跌破均價後反彈碰均價收不上 → 空，收盤補。",
      "就是你說的「大盤不好但他始終不跌」。這類股票一旦失守均價，追高的人比較多，跌起來就是一段。拿掉最好 5% 交易後是 −0.09%，代表平常日子小賠、靠尾端大跌。", SX)}
{card("SB1", "B", "開高 ≥2%，而且過去 5 天已經漲 5~15%：盤中先跌破開盤價，之後 5 分K 反彈碰到開盤價（差 0.2% 內）但收不上 → 空（09:15~12:00）。",
      "跟你的均價線想法一樣，只是把「均價」換成「開盤價」。開高的股票開盤價就是今天最多人的成本，反彈到這裡解套賣壓重。空頭期 +0.50%，多頭期只有 +0.14%。", SX)}
{card("SA3", "B", "前一天漲停，今天 09:30~11:00 漲 1~3% 時第一次收破均價 → 空，停損設當日最高+1檔。",
      "漲停隔天只漲一點又破均價＝昨天的追價買盤續航失敗。Q4（11~12月）+2.34% 撐起整體，其他段落接近 0，要小心。", SX)}

<h3 class="pb">4. 普通、不好但可以改的放空（附數據讓你判斷）</h3>
{stat_table([("SC1", "close"), ("SC2", "close"), ("SC5", "close"), ("SC3", "close"), ("SC4", "close"), ("SC6", "close"), ("SC8", "close"), ("SC9", "close"), ("SC7", "close")])}
<img class="full" src="file:///{FIG}/eq_short_user.png">
<ul>
<li><b>SC1/SC2/SC5 你的均價線原版（不挑股）：</b>大約打平，多空頭都一樣。<b>修改方向：</b>加上「強勢股」或「前日漲」條件，就變成 SA1/SA2（見上）。也可以試著加「破均價那根量 ≥ 早盤平均量」。</li>
<li><b>SC3/SC4 中盤、尾盤才碰均價收不上：</b>−0.13%、−0.23%。尾盤破均價剩下的時間太短，跌幅不夠付成本。<b>修改方向：</b>只在空頭期或大盤代理 ≤−1% 的日子做（中盤在空頭期 −0.03%，接近打平）。</li>
<li><b>SC6 抗跌股（大盤代理 ≤−0.5%、個股在平盤上、站在均價上）10:30 起破均價：</b>−0.02%。前日漲停的子集合（SB3）+0.51%，但只有 61 天，最好 5 天占 167%。</li>
<li><b>SC8 窄幅盤整 60 分鐘後跌破：</b>−0.12%。盤整跌破常常是假跌破。</li>
<li><b>SC9 開高破開盤反彈不過（全部）：</b>−0.07%。只做「5 日漲 5~15%」那一段才轉正（SB1）。</li>
<li><b>SC7 量縮創新高後跌破那根低點：</b>−0.44%，是反指標。量縮創高其實是「沒人賣」，之後常常繼續漲。反過來看，<b>爆量</b>創高（SB2）才是竭盡。</li>
</ul>
<h3>5. 放空停損怎麼設</h3>
{exit_table("SA1", SX)}
<div class="note">以 SA1 為例：停損設在訊號K高點（約 0.5~1%）有 74% 會被洗掉，變成 −0.25%。停損 1.5% 也被洗掉一半。停損放在當日最高或 3% 才保得住優勢。13:00 先回補（當日高停損、13:00 出）只剩 +0.06%，最後 30 分鐘確實是在跌的。<b>建議：</b>災難停損放在當日最高+1檔，部位放小一點，抱到 13:25 左右再補。</div>

<h2 class="pb">第二部分　做多當沖（停利 1.8~3%、停損 1%）</h2>
<h3>1. 先看門檻：隨便買會怎樣？</h3>
{stat_table([("L00", "tp25"), ("L01", "tp25")])}
<div class="note">停利 2.5%／停損 1%，扣成本要勝率 ≥36% 才打平。隨便開盤買勝率只有 32%，每筆 −0.35%。熱門股盤中平均是往下走的，做多本來就站在不利的一邊，這跟你說的「做多要資金推、放空只要買盤縮手」一致。</div>

<h3>2. 你的兩個想法</h3>
<b>(a) 漲停隔天開盤直接買</b>（依今天開盤跳空分組，停利 2.5%／停損 1%）
{lu_t}
<div class="note">整體 −0.11%。開越高越差（開高 7% 以上 −0.75%，常常開完就殺）。<b>只有「開低 3% 以上」是正的</b>，多空頭都賺（見 LA3）。開平到開高 3% 大約打平。這類股票開盤波動大，停利／停損平均 7 分鐘內就被碰到。</div>
<b>(b) 開盤先上拉，拉回守住第一根 5 分K 低點，再往上時買</b>（LB4，5 分K 版）／ LB6（1 分K 版）
{stat_table([("LB4", "tp25"), ("LB4", "st_tp25"), ("LB5", "tp25"), ("LB6", "tp25")])}
<div class="note">11 個月沒有一個月賺錢。拉回守住再攻在熱門股上常常是第二次假突破。前日漲停的子集合（LB5）−0.31%，稍微好一點，但還是賠。</div>
<img class="full" src="file:///{FIG}/eq_long_bad.png">

<h3 class="pb">3. 好的做多方案：都是「反彈」</h3>
{stat_table([("LA3", "tp25"), ("LA3", "tp30"), ("LA1", "tp25"), ("LA1", "tp30"), ("LA2", "tp25"), ("LB1", "tp25"), ("LA4", "tp25")])}
<img class="full" src="file:///{FIG}/eq_long.png">
{rob_table(["LA3", "LA1", "LA2", "LA4", "LB1", "LB2", "LB4", "LB7"])}
{mon_table(["LA3", "LA1", "LA2", "LB1"])}
{card("LA3", "A", "前一天漲停，今天<b>開低 ≥3%</b> → 開盤（集合競價）買，停利 2.5~3%、停損 1%。",
      "昨天漲停代表有主力或題材，今天開低多半是隔日沖倒貨或恐慌賣壓，開盤賣完常有一段反彈。只有 351 筆、97 天，樣本偏少。", LX)}
{card("LA1", "B", "前一天跌 ≥3%，今天又<b>開低 ≥3%</b> → 開盤買，停利 2.5%、停損 1%。",
      "連續殺低後開盤的恐慌單，開盤後 15~60 分鐘平均反彈 0.4~0.6%。Q3（9~10月）接近 0，連續下跌的空頭市場會失效。", LX)}
{card("LA2", "B", "5 天跌 ≥5%，今天開低 ≥3% → 開盤買，停利 2.5%、停損 1%。", "同 LA1，用 5 日跌幅定義「跌深」。Q3 −0.20%。", LX)}

<h3>4. 普通、不好但可以改的做多（附數據）</h3>
{stat_table([("LB1", "tp25"), ("LB17", "st_tp25"), ("LB3", "tp30"), ("LA4", "tp25"), ("LB7", "tp25"), ("LB8", "tp25"), ("LB9", "tp25"), ("LB10", "tp25"), ("LB11", "tp25"), ("LB12", "tp25"), ("LB13", "tp25"), ("LB14", "tp25"), ("LB15", "tp25"), ("LB16", "tp25")])}
<ul>
<li><b>LB1 開低 ≥3% 開盤買（不分昨天）：</b>+0.26%，Q3 −0.23%。加「昨天跌」或「前日漲停」就是 LA1／LA3。</li>
<li><b>LB17 開低 ≥3%，等第一根 5 分K 收紅再買（停損放第一根低點）：</b>+0.11%。等確認反而少賺開盤那段反彈，但停損比較有依據。可以試試「第一根 1 分K 收紅」縮短等待。</li>
<li><b>LB3 前日漲停、今天開平~開高 3% 開盤買：</b>停利 3% 時 −0.01%，接近打平。<b>修改方向：</b>加量能條件（例如開盤第一分鐘量 ≥ 昨天均量的 x%）。</li>
<li><b>LA4 已經跌 ≥4% 後收過開盤 15 分高點：</b>+0.63%，但 319 筆只分布在 38 天，幾乎都是大盤崩盤日的 V 轉，不能常態使用。</li>
<li><b>LB7 開盤 15 分區間帶量突破、LB8 旗形、LB9 第一次碰 7% 追漲停、LB10 午後帶量創高、LB11 弱盤中強勢股創高：</b>全部在 −0.3~−0.5%。突破型做多在熱門股上被賣壓吃掉，追 7% 的大多沒鎖到漲停。</li>
<li><b>LB13 開高回測平盤不破、LB14 強勢回測均價收紅、LB15 開低帶量收復平盤、LB16 急殺爆量 V 轉：</b>−0.4~−0.6%，回測買點在熱門股上常常是「回測失敗」。</li>
</ul>
<h3>5. 停利設多少</h3>
{exit_table("LA3", LX)}
{exit_table("LA1", LX)}
<div class="note">反彈型的做多，停利 3% 比 1.8% 好（平均賺的比較多），勝率從 65% 降到 55%。不停利抱到收盤（停損 1%、抱收盤）勝率只剩 22~37%，但 LA1 平均反而最高（+1.05%），因為偶爾會反彈一整天。你想「吃最有動能那段」的話，停利 2.5~3% 是合理的折衷。</div>

<h2 class="pb">附錄 A　所有放空策略 × 出場方式</h2>
{full("S")}
<h2 class="pb">附錄 B　所有做多策略 × 出場方式</h2>
{full("L")}
<h2>附錄 C　其他範例圖</h2>
{ex_imgs("LB2")}{ex_imgs("LB4")}{ex_imgs("SA3")}
<div class="note">程式：analysis/intraday_ls（prep → mkt → bt → cand → figs → examples → build）。名詞：「每筆淨」＝扣 0.25% 成本後的平均報酬；「PF」＝總賺÷總賠；「最大連虧」＝依時間排序最多連續幾筆賠錢；「天數」＝有訊號的交易日數。</div>
</body></html>"""
out_html = os.path.join(HERE, "report.html"); open(out_html, "w", encoding="utf-8").write(H)
pdf = os.path.abspath(os.path.join(HERE, "..", "當沖純走勢_放空與做多研究_20261213.pdf"))
chrome = next(p for p in [r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"] if os.path.exists(p))
subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--allow-file-access-from-files", f"--print-to-pdf={pdf}", "file:///" + out_html.replace("\\", "/")], check=True, capture_output=True)
print("ok", pdf)
