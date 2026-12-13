"""報告 → analysis/竭盡燈號回推_連次連量與五檔_20261214.pdf"""
import os, json, pickle, subprocess, html
import numpy as np, pandas as pd
from lab import HERE
FIG = os.path.join(HERE, "fig").replace("\\", "/")
R, alerts, tier = pickle.load(open(HERE + "/cache/final.pkl", "rb"))
SB = pickle.load(open(HERE + "/cache/strict_book.pkl", "rb"))
FG = json.load(open(HERE + "/cache/figs.json", encoding="utf-8"))
W = pickle.load(open(HERE + "/cache/walls.pkl", "rb"))
PE = pd.read_csv(HERE + "/out/book_pull_eat.csv", dtype={"day": str, "code": str})
B = pickle.load(open(HERE + "/cache/bookgrid.pkl", "rb"))
E, T, I = pickle.load(open(HERE + "/cache/lab.pkl", "rb"))
ND = I.key.nunique(); NDAY = I.day.nunique()
def pc(v, d=0): return "–" if v != v else f"{v * 100:.{d}f}%"
def sg(v, d=2):
    if v != v: return "<td>–</td>"
    return f'<td class="{"pos" if v > 0 else "neg" if v < 0 else ""}">{v:+.{d}f}%</td>'
def img(fn, cls="ex"): return f'<img class="{cls}" src="file:///{FIG}/{fn}">'

# ---------- 嘗試過的方案總表 ----------
trial = []
def add(stage, desc, side, r, extra=""):
    trial.append(dict(stage=stage, desc=desc, side=side, trpd=r["tr_per_day"], trp=r["tr_prec"], trr=r["tr_rec_major"], tepd=r["te_per_day"], tep=r["te_prec"], ter=r["te_rec_major"], r5=r.get("te_r5", np.nan), extra=extra))
g1 = pd.read_csv(HERE + "/out/grid_o.csv"); g1["tr_f1"] = 2 * g1.tr_prec * g1.tr_rec_major / (g1.tr_prec + g1.tr_rec_major)
for fam, g in g1.groupby("fam"):
    r = g.sort_values("tr_f1", ascending=False).iloc[0]; add("第1輪", f"{fam}：{r.rule}（{r.trig}）", "o", r)
g2 = pd.read_csv(HERE + "/out/grid2_o.csv")
for vm, g in g2.groupby("vm"):
    r = g.sort_values("tr_f1", ascending=False).iloc[0]; add("第2輪", f"連量換算成「{vm}」＋推幅＋離高點：{r.rule}（{r.trig}）", "o", r)
g3 = pd.read_csv(HERE + "/out/grid3_o.csv")
for ra, g in g3.groupby("rearm"):
    r = g.sort_values("tr_f1", ascending=False).iloc[0]
    add("第3輪", f"{'同段創新高可再亮' if ra else '每段只亮一次'}：{r.vm}≥{r.vth} 連次≥{r.n} 推幅≥{r.mv}% {r.extra or ''}", "o", r)
for ex, g in g3[g3.rearm].groupby("extra", dropna=False):
    r = g.sort_values("tr_f1", ascending=False).iloc[0]
    add("第3輪", f"加條件「{ex if isinstance(ex, str) and ex else '無'}」", "o", r)
for s in "oi":
    g4 = pd.read_csv(HERE + f"/out/grid4_{s}.csv")
    for nm, q in (("加 時段 13:00 前", g4[g4.tc == 180]), ("加 波數≥2", g4[g4.w == 2]), ("加 連量≥今日同向最大×0.3", g4[g4.vx == 0.3]), ("加 竭盡強度≥0.5", g4[g4.ps == 0.5])):
        r = q.sort_values("tr_f1", ascending=False).iloc[0]; add("第4輪", nm, s, r)
    for mode in ("brk50", "b0"):
        g5 = pd.read_csv(HERE + f"/out/grid5_{s}_{mode}.csv")
        r = g5.sort_values("tr_f1", ascending=False).iloc[0]
        add("第5輪", f"{'量打斷50%' if mode == 'brk50' else '一格翻號（小哥原版）'}：占今日≥{r.vp}% 連次≥{r.n} 推幅≥{r.mv}% 竭盡強度≥{r.ps} 反向格≥今日均×{r.pu}", s, r)
        for pu in (2, 4):
            r = g5[g5.pu == pu].sort_values("tr_f1", ascending=False).iloc[0]
            add("第5輪", f"{'量打斷50%' if mode == 'brk50' else '一格翻號'}＋反向那格 ≥ 今日平均每格 {pu} 倍", s, r)
g6 = pd.read_csv(HERE + "/out/grid6_xg.csv")
for s in "oi":
    q = g6[(g6.side == s) & (g6.mv == 0)]
    r = q.sort_values("tr_f1", ascending=False).iloc[0]
    add("第6輪", f"小哥式（不看推幅）：一格翻號 連次≥{r.n} 占今日≥{r.vp}% 反向格≥今日均×{r.pu}，兩個參考案例都亮 = {'是' if r.ref_ok == 2 else '否'}", s, r)
TR = pd.DataFrame(trial)
def trial_table(side):
    h = ["<table class='sm'><tr><th>輪</th><th>方案</th><th>前段 每檔每天亮幾次</th><th>前段 精準</th><th>前段 抓到大轉折</th><th>後段 每檔每天</th><th>後段 精準</th><th>後段 抓到大轉折</th><th>後段 5分鐘報酬</th></tr>"]
    for _, r in TR[TR.side == side].iterrows():
        h.append(f"<tr><td>{r.stage}</td><td class='l'>{html.escape(r.desc)}</td><td>{r.trpd:.1f}</td><td>{pc(r.trp)}</td><td>{pc(r.trr)}</td><td>{r.tepd:.1f}</td><td>{pc(r.tep)}</td><td>{pc(r.ter)}</td>{sg(r.r5)}</tr>")
    return "\n".join(h) + "</table>"
def final_table(side):
    h = ["<table><tr><th>方案</th><th>翻號方式</th><th>前段 每檔每天</th><th>前段 精準</th><th>前段 抓到大轉折</th><th>後段 每檔每天</th><th>後段 精準</th><th>後段 抓到大轉折</th><th>先走1%比例</th><th>5分鐘報酬</th><th>落後轉折(秒)</th></tr>"]
    for _, r in R[R.side == side].iterrows():
        b = "class='star'" if r["name"].startswith("★") else ""
        h.append(f"<tr {b}><td class='l'>{html.escape(r['name'])}</td><td>{r['mode']}</td><td>{r.tr_per_day:.1f}</td><td>{pc(r.tr_prec)}</td><td>{pc(r.tr_rec_major)}</td><td>{r.te_per_day:.1f}</td><td>{pc(r.te_prec)}</td><td>{pc(r.te_rec_major)}</td><td>{pc(r.all_win)}</td>{sg(r.all_r5)}<td>{r.all_lag:+.0f}</td></tr>")
    return "\n".join(h) + "</table>"
def tier_table(side):
    h = ["<table><tr><th>方案</th><th colspan=3>小量股（全天 ≤2.2 萬張）</th><th colspan=3>中量股</th><th colspan=3>大量股（≥7.2 萬張）</th></tr><tr><th></th>" + "<th>每天亮</th><th>精準</th><th>抓到</th>" * 3 + "</tr>"]
    for _, r in R[R.side == side].iterrows():
        h.append(f"<tr><td class='l'>{html.escape(r['name'])}</td>" + "".join(f"<td>{r[t + '_pd']:.1f}</td><td>{pc(r[t + '_prec'])}</td><td>{pc(r[t + '_rec'])}</td>" for t in ("小量", "中量", "大量")) + "</tr>")
    return "\n".join(h) + "</table>"
def sb_table():
    h = ["<table class='sm'><tr><th>嚴格版買盤竭盡再加五檔條件</th><th>期間</th><th>次數</th><th>每檔每天</th><th>精準</th><th>抓到大轉折</th><th>先跌1%比例</th><th>5分鐘報酬</th></tr>"]
    for _, r in SB.iterrows():
        h.append(f"<tr><td class='l'>{r.rule}</td><td>{r.part}</td><td>{r.n}</td><td>{r.per_day:.1f}</td><td>{pc(r.prec)}</td><td>{pc(r.rec)}</td><td>{pc(r.win)}</td>{sg(r.r5)}</tr>")
    return "\n".join(h) + "</table>"
# 牆
Bb = B[(B.t % 86400) >= 9 * 3600 + 180]
base_f5 = Bb.f5.mean(); base_up = (Bb.first1 == 1).mean(); base_dn = (Bb.first1 == -1).mean()
def wall_table():
    h = ["<table class='sm'><tr><th>時刻</th><th>次數</th><th>之後3分</th><th>之後5分</th><th>之後10分</th><th>先漲1%</th><th>先跌1%</th><th>前段 5分</th><th>後段 5分</th></tr>"]
    h.append(f"<tr><td class='l'>（對照）任何時刻</td><td>{len(Bb):,}</td>{sg(Bb.f3.mean())}{sg(base_f5)}{sg(Bb.f10.mean())}<td>{pc(base_up)}</td><td>{pc(base_dn)}</td><td></td><td></td></tr>")
    W2 = W.copy()
    for side, lab in (("ask", "委賣"), ("bid", "委買")):
        for th in (5, 10):
            q = W2[(W2.side == side) & (W2.x >= th)]
            h.append(f"<tr><td class='l'>{lab}某一檔出現 ≥{th} 倍大單（剛出現）</td><td>{len(q)}</td><td>–</td>{sg(q.f5.mean())}{sg(q.f10.mean())}<td>{pc((q.first1 == 1).mean())}</td><td>{pc((q.first1 == -1).mean())}</td>{sg(q[q.train].f5.mean())}{sg(q[~q.train].f5.mean())}</tr>")
        for kd in ("吃掉", "撤掉"):
            q = PE[(PE.side == side) & (PE.kind == kd)]
            h.append(f"<tr><td class='l'>{lab}大單被{kd}的那一刻</td><td>{len(q)}</td>{sg(q.f3.mean())}{sg(q.f5.mean())}{sg(q.f10.mean())}<td>{pc((q.first1 == 1).mean())}</td><td>{pc((q.first1 == -1).mean())}</td>{sg(q[q.train].f5.mean())}{sg(q[~q.train].f5.mean())}</tr>")
            q = q[q.x >= 10]
            h.append(f"<tr><td class='l'>　└ 其中 ≥10 倍的</td><td>{len(q)}</td>{sg(q.f3.mean())}{sg(q.f5.mean())}{sg(q.f10.mean())}<td>{pc((q.first1 == 1).mean())}</td><td>{pc((q.first1 == -1).mean())}</td>{sg(q[q.train].f5.mean())}{sg(q[~q.train].f5.mean())}</tr>")
    return "\n".join(h) + "</table>"
eaten_pct = (W[(W.side == "ask")].fate == "被吃掉").mean()
def figs(tag): return "".join(img(f["fn"]) for f in FG if f["tag"] == tag)
others = sorted({f["tag"] for f in FG if f["tag"] not in ("1815", "2344")})
r_bal_o = R[R.name == "★平衡版 買盤竭盡"].iloc[0]; r_str_o = R[R.name.str.startswith("★嚴格版 買")].iloc[0]
r_bal_i = R[R.name == "★平衡版 賣盤竭盡"].iloc[0]; r_str_i = R[R.name.str.startswith("★嚴格版 賣")].iloc[0]
r_now = R[(R.name.str.startswith("現行")) & (R.side == "o")].iloc[0]

H = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
@page {{ size: A4; margin: 13mm 11mm; }}
body {{ font-family: "Microsoft JhengHei", sans-serif; font-size: 10.5pt; color: #222; line-height: 1.55; }}
h1 {{ font-size: 19pt; margin: 0 0 4px; }} h2 {{ font-size: 14pt; border-left: 5px solid #c33; padding-left: 8px; margin-top: 18px; page-break-after: avoid; }}
h3 {{ font-size: 11.5pt; margin: 12px 0 4px; page-break-after: avoid; }}
table {{ border-collapse: collapse; width: 100%; margin: 6px 0 10px; font-size: 9pt; page-break-inside: avoid; }}
th, td {{ border: 1px solid #ccc; padding: 3px 5px; text-align: center; }} th {{ background: #f2f2f2; }}
td.l {{ text-align: left; }} .sm {{ font-size: 8pt; }} .pos {{ color: #c00; }} .neg {{ color: #080; }}
tr.star td {{ background: #fff6e0; font-weight: bold; }}
.box {{ background: #f6f8fb; border: 1px solid #cdd6e3; padding: 8px 12px; margin: 8px 0; border-radius: 4px; }}
.warn {{ background: #fff4f0; border-color: #e8c0b0; }}
img.ex {{ width: 100%; margin: 4px 0; page-break-inside: avoid; }} img.half {{ width: 49%; }}
.pb {{ page-break-before: always; }} .muted {{ color: #777; font-size: 9pt; }}
</style></head><body>
<h1>當沖神器 竭盡燈號回推：連次連量參數設計 ＋ 五檔掛單觀察</h1>
<div class="muted">2026-12-14｜資料：五檔看盤錄影 {NDAY} 天（10/29～12/11）、{ND} 個可用檔日（同一檔同一天算一個）｜前段 10/29～11/13 找參數，後段 11/16～12/11 驗證（樣本外）</div>

<div class="box"><b>一頁結論</b><ol>
<li><b>現在的點燈條件（連次≥10 且 均量比≥3）幾乎抓不到轉折</b>：後段只抓到 {pc(r_now.te_rec_major)} 的大轉折。真正高點附近那段的均量比中位數只有約 1.5 倍，3 倍太嚴，燈很少亮；亮了也大多不在轉折點。</li>
<li><b>「連量」不能用張數</b>：用「連量≥1000 張」時，小量股的大轉折一個都沒抓到，大量股卻一天亮 18 次。改成<b>「連量占今天到目前總成交量的 %」</b>以後，大、中、小量股的精準度都差不多（46～50%）。這就是你擔心的「熱門股連量 6000、冷門股才 500」的問題，用這個比例就解決了。</li>
<li><b>比連次連量更有用的是「這段把價格推了多少」</b>：一段外盤連續把股價推高 ≥0.6%（以昨收算）以後出現第一個內盤格，才是像樣的買盤竭盡。只看連次連量、不看推幅，精準度只有 35～44%；加上推幅，提高到 46～63%。</li>
<li><b>建議兩組參數</b>（買盤竭盡）：<br>
 ・<b>平衡版</b>（量打斷 50% 的切段方式）：連次≥5、連量占今日≥0.5%、推幅≥0.6%、反向那格量≥段平均每格量×0.5 → 後段精準 {pc(r_bal_o.te_prec)}、抓到大轉折 {pc(r_bal_o.te_rec_major)}，但每檔每天會亮約 {r_bal_o.te_per_day:.0f} 次。<br>
 ・<b>嚴格版</b>（小哥原版：一格反向就翻號）：連次≥5、連量占今日≥0.5%、推幅≥0.8%、竭盡強度≥0.5 → 後段精準 {pc(r_str_o.te_prec)}、每檔每天約 {r_str_o.te_per_day:.1f} 次，燈亮後 5 分鐘平均 +{r_str_o.all_r5:.2f}%（往下的方向）。</li>
<li><b>你給的兩個小哥參考都對上了</b>：富喬（1815）12/10 09:07 平衡版和嚴格版都亮了買盤竭盡（高點是 09:06:30）。華邦電（2344）12/11 09:08 小哥的賣盤竭盡，是「一段沒什麼量的內盤（連 16 次、494 張），被一格外盤 367 張打斷」。我們的「推幅」條件會把它擋掉，因為那段價格沒有再往下推；這是設計上的取捨，詳見第 3 節。</li>
<li><b>賣盤竭盡（找低點）比較難</b>：精準度只有 40～44%，燈亮後 5 分鐘平均還是往下。這段期間盤勢大多往下，低點常常一路被跌破（看案例圖，下跌途中綠燈亮好幾次）。</li>
<li><b>五檔：「委賣掛很大＝主力要拉過去」這說法，資料不支持</b>。委賣出現 ≥5 倍大單之後沒有比較會漲；大委賣<b>被吃掉的那一刻</b>，之後 5 分鐘反而平均 {PE[(PE.side == 'ask') & (PE.kind == '吃掉')].f5.mean():+.2f}%（前後段都是負的），比較像「最後一推」。真正有用的五檔訊號是：<b>買盤竭盡燈亮時，委賣五檔總量≥委買，或最近 1 分鐘委買變少</b>，嚴格版精準度會從 61～63% 拉到 66～78%（但次數減半）。</li>
</ol></div>

<h2>1. 怎麼做的</h2>
<ul>
<li><b>引擎</b>：照當沖神器 daytrade.js 的算法，每 5 秒一格比外盤量和內盤量，同方向連續算一段（連次 = 格數，連量 = 張數）。切段有兩種：<b>量打斷 50%</b>（反方向累積量 ≥ 最近 6 格量的一半才翻號，現在神器的預設），和<b>一格翻號</b>（小哥原版，反方向一格就翻）。</li>
<li><b>事後的轉折點</b>：用 5 秒收盤價找來回 ≥1% 的高低點（之前漲 ≥1%、之後跌 ≥1% 的高點，低點反過來）。<b>大轉折</b> = 之前推 ≥2%、之後回 ≥1.5%。全部 {len(T):,} 個轉折，其中大轉折 {int(T.major.sum())} 個。</li>
<li><b>燈號</b>：某一段在進行中，只要出現反方向的 5 秒格，就用「那一刻以前知道的數字」檢查條件，符合就亮燈（同一段只亮一次；如果同一段之後又創新高，可以再亮一次）。</li>
<li><b>評分</b>：<br>・<b>精準</b> = 燈亮在事後轉折點前後 3 分鐘內，且價格離轉折價 0.5% 或 2 檔以內（買盤竭盡對高點，賣盤竭盡對低點）。<br>・<b>抓到大轉折</b> = 大轉折附近有亮燈的比例。<br>・<b>先走 1% 比例</b> = 燈亮後，先往燈號方向走 1%、才反向走 0.5% 的比例（照燈號做的話，先賺 1% 的機率）。<br>・<b>5 分鐘報酬</b> = 燈號方向的 5 分鐘報酬，買盤竭盡用「往下」算正。</li>
<li><b>前段找、後段驗</b>：所有參數都只在前段（10/29～11/13）挑，後段（11/16～12/11）不調參，只看結果。下面表格「後段」那欄才是可信的數字。</li>
</ul>
<div class="box"><b>名詞</b>：<b>連量占今日%</b> = 這段連量 ÷ 今天到現在的總成交量（扣掉開盤集合競價那筆）；<b>推幅</b> = 這段從起點推到最高（低）點，漲（跌）幾 %，以昨收算；<b>竭盡強度</b> = 打斷那一格反向量 ÷ 這段平均每格量；<b>量格數</b> = 連量 ÷ 今天平均每 5 秒成交量；<b>均量比</b> = 這段平均每格量 ÷ 今天平均每格量（現在神器的點燈用的就是它）。</div>

<h2 class="pb">2. 最後建議的方案 vs 現在的做法</h2>
{img("compare.png")}
<h3>買盤竭盡（找高點，之後跌）</h3>{final_table("o")}
<h3>賣盤竭盡（找低點，之後漲）</h3>{final_table("i")}
<div class="muted">落後轉折 = 燈亮的時間減掉事後轉折點的時間（中位數，正 = 轉折之後才亮）。平衡版、嚴格版大多在轉折後 10～15 秒亮，也就是高點出現後的第 2～3 個 5 秒格。</div>
<div class="box"><b>參數一覽（買盤竭盡；賣盤竭盡把外內盤、高低反過來）</b><br>
<b>平衡版</b>：切段 = 量打斷 50%（現行）｜外盤連次 ≥5｜連量占今日 ≥0.5%｜這段推幅 ≥0.6%｜出現內盤格、且那一格內盤量 ≥ 段平均每格量 × 0.5 → 亮紅燈｜同段再創新高可以再亮。<br>
<b>嚴格版</b>：切段 = 一格翻號（小哥原版）｜外盤連次 ≥5｜連量占今日 ≥0.5%｜推幅 ≥0.8%｜竭盡強度 ≥0.5 → 亮紅燈。<br>
<b>嚴格版＋五檔</b>：再加「委賣五檔總量 ≥ 委買」或「最近 1 分鐘委買總量變少」→ 精準度更高，次數更少（見第 6 節）。<br>
<b>賣盤竭盡</b>：平衡版 = 內盤連次 ≥3、推幅（往下）≥1%；嚴格版 = 一格翻號、連次 ≥5、占今日 ≥1%、推幅 ≥0.6%。</div>

<h2 class="pb">3. 你給的兩個參考案例</h2>
<p><b>富喬（1815）12/10 09:07 買盤竭盡</b>：09:05:40 到 09:06:55 外盤連 16 次、3,433 張（占今天到目前 35%），把價格從 116.5 推到 118.5（推幅 1.8%）。09:07:00 那一格內盤 254 張、外盤 35 張，竭盡強度 1.35，是今天平均每格量的 2.3 倍。<b>平衡版、嚴格版都在 09:07:05 亮燈</b>，事後高點是 09:06:30 的 118.5，之後跌到 117.0。之後 09:12 又摸到 118.5 一次才真正往下（09:27 再一次高點後跌到 112.5）。</p>
{figs("1815")}
<p><b>華邦電（2344）12/11 09:08 賣盤竭盡</b>：用小哥的一格翻號切段，09:07:20 到 09:08:35 內盤連 16 次、只有 494 張，價格停在 101.5 沒有再往下；09:08:40 一格外盤 367 張打斷（竭盡強度 13 倍、今天平均每格量 3.5 倍）。真正的低點是 09:05 的 101.0～101.5。<br>
我們的方案在 09:06:10 就先亮了（前一段內盤連 31 次、3,085 張，把價格壓到 101.0，被 253 張外盤打斷），比小哥早 2.5 分鐘、價格也更接近低點。09:08:40 那次因為那段沒有推幅，被擋掉了。<br>
<b>如果你想跟小哥一樣在 09:08 亮</b>，要用「小哥式」：一格翻號、連次 ≥5、連量占今日 ≥1%、不看推幅。這樣兩個案例都會亮，但後段精準度掉到 37～44%，每檔每天要亮 9～15 次（見第 4 節第 6 輪）。</p>
{figs("2344")}

<h2 class="pb">4. 嘗試過的全部方案（每一類只列前段最好的那組）</h2>
<p class="muted">總共試了約 2 萬 5 千組參數。「精準」跟「抓到大轉折」是互相拉扯的：條件越嚴，精準越高，但抓到的越少。前段挑最好的方式，是讓兩者的調和平均（F1）最高。</p>
<h3>買盤竭盡</h3>{trial_table("o")}
<h3>賣盤竭盡</h3>{trial_table("i")}
<div class="box"><b>從這些嘗試看到的事</b><ol>
<li><b>連量用張數（B 類）</b>：整體數字看起來還可以，但幾乎都是大量股撐起來的（見第 5 節）。</li>
<li><b>均量比（A 類）</b>：門檻設多少都沒用，最好的組合甚至是「均量比≥0」（等於不看）。</li>
<li><b>量格數、占今日%、占近 10 分鐘量%、跟今天其他段的 P80 比（C/D/E 類）</b>：都能解決大小量股的問題，彼此差不多，其中「占今日%」最穩，也最好理解。</li>
<li><b>真正把精準度拉上來的是推幅和離高點</b>（F 類、第 2 輪）：+10～15 個百分點。</li>
<li><b>同一段創新高可以再亮</b>（第 3 輪）：抓到大轉折從約 40% 提高到 60～70%，精準度幾乎不掉。因為主升段常常一段推好幾個小高點，只亮第一次會太早。</li>
<li><b>波數≥2、連量創今日最大、13:00 前</b>：精準度略升，但抓到的變少很多，整體沒有比較好。</li>
<li><b>一格翻號 vs 量打斷 50%</b>：一格翻號亮得比較早、價格比較好（5 分鐘報酬 +0.36～0.41% vs +0.17～0.24%），但抓到的比較少。所以嚴格版用一格翻號，平衡版用量打斷。</li>
<li><b>反向那格要爆量（反向格 ≥ 今日平均每格 2～4 倍）</b>：小哥兩個案例都有這個特徵，但當成必要條件以後抓到的太少，F1 沒有比較好；只要求竭盡強度 ≥0.5（打斷那格不能太小）就夠了。</li>
</ol></div>

<h2 class="pb">5. 熱門股 vs 冷門股：為什麼連量要用比例</h2>
<p>把 {ND} 個檔日按全天成交量分三等份（小量 ≤2.2 萬張、大量 ≥7.2 萬張），每一種方案分開看：</p>
<h3>買盤竭盡</h3>{tier_table("o")}
<h3>賣盤竭盡</h3>{tier_table("i")}
<div class="box">「連量≥1000 張」：小量股每天只亮 0.3 次、抓到 0% 的大轉折，大量股每天亮 18 次。「連量≥500 張」也一樣，小量股只抓到 8%。<br>
平衡版用「占今日%」：小量股抓到 62%、大量股 80%，精準度 46% vs 50%，三種量級都能用。大量股抓得比較多，是因為大量股走勢比較連續、轉折比較清楚。</div>
<h3>案例：大量股、小量股（都是後段，參數沒有用這些天調過）</h3>
{"".join(figs(t) for t in others)}
<div class="muted">小量股的案例可以看到，在一路下跌的日子裡，賣盤竭盡（綠▲）會在下跌途中亮好幾次。這就是賣盤竭盡精準度比較低的原因：低點常常一路被跌破。</div>

<h2 class="pb">6. 五檔掛單：轉折點附近有什麼訊號</h2>
<p>五檔快照每一筆都有錄（約 400 萬筆）。為了大量股、小量股可以放在一起比，掛單量都除以「這檔今天每一個檔位掛單量的中位數」（倍數）。</p>
<h3>6-1 轉折點前後 3 分鐘，五檔的變化（中位數）</h3>
{img("book_pivots.png")}
<div class="box"><b>高點（之後跌）</b>：越接近高點，委賣總量越多、委買越少，委買委賣比從 +0.09 一路掉到 −0.09（高點那一刻委賣比委買多）。<b>低點（之後漲）</b>剛好相反，委買變厚、委賣變薄。<br>
也就是說，<b>在真正的高點，上面的賣壓是真的</b>，不是騙人的；跌下來以後委賣才慢慢撤掉。注意這有一部分是機械性的：價格碰到委賣價時，委賣就在眼前。</div>
<h3>6-2 「委賣某一檔掛異常大單」到底是不是騙人的？</h3>
<p>定義：某一檔位的掛單 ≥ 今天每檔位中位數的 5 倍（或 10 倍）＝ 大單，同價位 5 分鐘內只算一次。委賣大單出現後 3 分鐘內，被吃掉（成交到那個價位）的比例是 {pc(eaten_pct)}。</p>
{wall_table()}
<div class="box"><b>結論</b>：<ol>
<li>委賣出現大單，之後沒有比較會漲（「先漲 1%」的比例跟平常差不多），<b>「壓力大反而會拉上去」在這 {NDAY} 天的資料裡不成立</b>。</li>
<li><b>委賣大單被吃掉的那一刻，之後 5 分鐘平均是跌的</b>，而且前後段都一樣，先跌 1% 的機率也比平常高。吃掉大單常常是這波的<b>最後一推</b>，跟買盤竭盡是同一件事。</li>
<li>委賣大單被撤掉（價格還沒到，大單就不見了）之後也偏跌。</li>
<li>委買 ≥10 倍的大單被吃掉（打穿）之後，反而偏漲（+0.36%，前後段都正），但只有 41 次，樣本太少，先當觀察。</li>
<li>委買 ≥20 倍的大單在下面撐著的時候，之後「先跌 1%」只有 4%（平常 38%）：<b>下面有超大委買，短線很難跌 1%</b>。這比委賣大單有用。</li>
</ol></div>
<h3>6-3 把五檔加到竭盡燈號上</h3>
{sb_table()}
<div class="box">嚴格版買盤竭盡亮燈時，如果<b>委賣五檔總量 ≥ 委買</b>（買賣比 ≤0.1），或<b>最近 1 分鐘委買總量變少</b>，精準度從 61～63% 提高到 66～78%，前後段都成立；代價是次數變少，後段每檔每天只剩約 1 次。<br>
平衡版加這些五檔條件，精準度幾乎不變（47% → 47～51%）。賣盤竭盡加五檔條件也沒有穩定的改善。</div>

<h2>7. 限制與下一步</h2>
<ul>
<li>只有 {NDAY} 天、約 10 檔，大多是你自選的熱門股，而且期間整體偏空，所以買盤竭盡（往下）佔便宜，賣盤竭盡吃虧。等多頭的日子錄多一點，要再驗一次賣盤竭盡。</li>
<li>「精準」是用轉折點前後 3 分鐘、0.5% 或 2 檔以內來算，不是交易回測：沒有算手續費、滑價、停損。嚴格版「先跌 1%」的比例約 52～57%，扣掉成本後還要再驗才能說可以交易。</li>
<li>平衡版亮得多（每檔每天 13 次），適合當「注意這裡可能是頭」的提示；要拿來進場，用嚴格版或嚴格版＋五檔。</li>
<li>如果要放進當沖神器，可以加一個「竭盡模式」選單（現行／平衡／嚴格／小哥式），把連量改成「占今日%」，再加推幅、竭盡強度兩個門檻。你說要做再做。</li>
</ul>
<div class="muted">程式：analysis/exhaust_lamp/（prep.py 事件 → lab.py 評分 → grid*.py 網格 → final.py 定案 → book_*.py 五檔 → figs.py 圖 → build.py 報告）。全部網格結果在 analysis/exhaust_lamp/out/*.csv。</div>
</body></html>"""
out_html = os.path.join(HERE, "report.html")
open(out_html, "w", encoding="utf-8").write(H)
pdf = os.path.abspath(os.path.join(HERE, "..", "竭盡燈號回推_連次連量與五檔_20261214.pdf"))
chrome = next(p for p in [r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"] if os.path.exists(p))
subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--allow-file-access-from-files", f"--print-to-pdf={pdf}", "file:///" + out_html.replace("\\", "/")], check=True, capture_output=True)
print("ok", pdf)
