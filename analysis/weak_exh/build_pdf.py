"""成績說明 PDF → analysis/當沖神器_各模式成績說明_20261215.pdf"""
import os, subprocess, html, pandas as pd, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); FIG = os.path.join(HERE, "fig").replace("\\", "/")
T = pd.read_pickle(os.path.join(HERE, "cache", "score_all.pkl"))
pc = lambda v: "–" if pd.isna(v) else f"{v:.0%}"
img = lambda f, w=100: f'<img src="file:///{FIG}/{f}" style="width:{w}%">'
DESC = {
 "現行": "連外次數、均量比到門檻就點燈，連外被打斷算竭盡",
 "平衡": "每一段連外被反向打斷就亮（基本燈，最多）", "嚴格": "門檻較高的基本燈", "小哥式": "照小哥截圖抓的基本燈",
 "平衡・強": "基本燈＋這段漲夠多（波段≥2%、這推≥2%）才亮", "小哥式・強": "小哥式＋同樣的「夠強」條件",
 "量縮確認": "竭盡之後等量縮確認", "量價背離": "1 分 K 量大價不動", 
 "平衡・分級": "平衡燈分「轉弱／竭盡」兩級", "嚴格・分級": "嚴格燈分兩級", "小哥式・分級": "小哥式燈分兩級",
 "平衡・推比": "這推跟前面幾推比：量大推不動、沒比上一推遠＝竭盡", "平衡・推比寬": "推比，拿掉「沒比上一推遠」", "嚴格・推比": "嚴格切段的推比",
 "推01": "背離嚴選：量大推不動＋這推沒比上一推遠", "推02": "20 個數據打分，前 10% 才亮", "推03": "轉弱後從高點回落 0.6% 沒再過高才亮",
 "推04": "這推只有上一推一半以下遠（減速）", "推05": "背離或減速", "推06": "第 2 推以後的燈，回落 0.6% 確認",
 "推07": "打分前 20%", "推08": "打分前 20%／雙頂／減速 任一", "推09": "轉弱後回落 0.5% 確認",
 "推10": "背離嚴選／雙頂，或轉弱後回落 0.6% 確認", "推11": "背離／減速／雙頂 任一", "推12": "背離（效率差、量夠）",
 "推13": "轉弱後回落 0.5% 確認（小哥式切段）", "推14": "打分前 30% 後回落 0.5% 確認", "推15": "打分前 10%，或轉弱後回落確認",
 "推16": "背離，或第 2 推以後回落確認", "推17": "高潮：這推是最大最急的一推（≥2%）", "推18": "背離或減速（小哥式切段）",
 "推19": "背離或高潮", "推20": "背離／高潮／雙頂 任一"}
def d(n): return DESC.get(n.split(" ")[0], DESC.get(n, ""))
B = T[T.燈.str.startswith("買盤")]
def buy_table():
    h = ["<table class='xs'><tr><th class='l'>模式</th><th class='l'>竭盡怎麼亮（白話）</th><th>竭盡<br>每檔每天</th><th>在頂<br>前段</th><th>在頂<br>後段</th><th>在頂<br>12/14</th><th>在頂<br>全部</th><th>抓到<br>的頂</th><th>之後<br>再創高</th><th>先跌1%<br>勝率</th><th>15分後<br>平均跌</th><th>轉弱<br>每檔每天</th><th>轉弱<br>在頂</th><th>轉弱後<br>漲不動</th></tr>"]
    bl = T[T.燈 == "買盤亂猜"].iloc[0]
    h.append(f"<tr class='base'><td class='l'>亂猜基準</td><td class='l'>每分鐘隨便亮一顆</td><td>–</td><td>{pc(bl.前段準)}</td><td>{pc(bl.後段準)}</td><td>{pc(bl['12/14準'])}</td><td>{pc(bl.全準)}</td><td>–</td><td>{pc(bl.全再創)}</td><td>{pc(bl.全勝)}</td><td>{bl.全r15:+.2f}%</td><td>–</td><td>–</td><td>{pc(bl.全不動)}</td></tr>")
    for m in dict.fromkeys(B.模式):
        e = B[(B.模式 == m) & (B.燈 == "買盤竭盡")]; w = B[(B.模式 == m) & (B.燈 == "買盤轉弱")]
        if not len(e): continue
        e = e.iloc[0]; w = w.iloc[0] if len(w) else None
        hi = "hi" if e.全準 >= 0.55 else ""
        h.append(f"<tr class='{hi}'><td class='l'><b>{html.escape(m)}</b></td><td class='l'>{d(m)}</td><td>{e.全每天:.2f}</td><td>{pc(e.前段準)}</td><td>{pc(e.後段準)}</td><td>{pc(e['12/14準'])}<span class='n'>({int(e['12/14n'])})</span></td><td><b>{pc(e.全準)}</b></td><td>{pc(e.全抓到)}</td><td>{pc(e.全再創)}</td><td>{pc(e.全勝)}</td><td>{e.全r15:+.2f}%</td>"
                 + (f"<td>{w.全每天:.2f}</td><td>{pc(w.全準)}</td><td>{pc(w.全不動)}</td></tr>" if w is not None else "<td>–</td><td>–</td><td>–</td></tr>"))
    return "".join(h) + "</table>"
def sell_table():
    S = T[T.燈.str.startswith("賣盤") & (T.燈 != "賣盤亂猜")].copy(); S["sig"] = S.apply(lambda r: (r.燈, r.全n, round(r.全準, 4)), axis=1)
    h = ["<table class='xs'><tr><th class='l'>模式（賣盤燈一樣的放一起）</th><th>燈</th><th>每檔每天</th><th>在底 前段</th><th>後段</th><th>12/14</th><th>在底 全部</th><th>抓到的底</th><th>之後再破底</th><th>先漲1%勝率</th><th>15分後平均漲</th></tr>"]
    bs = T[T.燈 == "賣盤亂猜"].iloc[0]
    h.append(f"<tr class='base'><td class='l'>亂猜基準</td><td>–</td><td>–</td><td>{pc(bs.前段準)}</td><td>{pc(bs.後段準)}</td><td>{pc(bs['12/14準'])}</td><td>{pc(bs.全準)}</td><td>–</td><td>{pc(bs.全再創)}</td><td>{pc(bs.全勝)}</td><td>{bs.全r15:+.2f}%</td></tr>")
    for sig, g in S.groupby("sig", sort=False):
        r = g.iloc[0]; names = list(dict.fromkeys(g.模式))
        nm = names[0] if len(names) == 1 else names[0] + f" 等 {len(names)} 個<br><span class='n'>（" + "、".join(n.split(" ")[0] for n in names[1:]) + "）</span>"
        h.append(f"<tr><td class='l'>{nm}</td><td style='white-space:nowrap'>{r.燈[2:]}</td><td>{r.全每天:.2f}</td><td>{pc(r.前段準)}</td><td>{pc(r.後段準)}</td><td>{pc(r['12/14準'])}</td><td><b>{pc(r.全準)}</b></td><td>{pc(r.全抓到)}</td><td>{pc(r.全再創)}</td><td>{pc(r.全勝)}</td><td>{r.全r15:+.2f}%</td></tr>")
    return "".join(h) + "</table>"
g = lambda m: B[(B.模式.str.startswith(m)) & (B.燈 == "買盤竭盡")].iloc[0]
r13 = g("推13"); bl = T[T.燈 == "買盤亂猜"].iloc[0]
CSS = """
@page { size: A4; margin: 12mm 11mm; }
body { font-family: 'Microsoft JhengHei', sans-serif; font-size: 10.3pt; color: #222; line-height: 1.6; }
h1 { font-size: 19pt; margin: 0 0 4px; } h2 { font-size: 14pt; border-left: 5px solid #257de0; padding-left: 8px; margin-top: 20px; page-break-after: avoid; }
h3 { font-size: 11.5pt; margin: 12px 0 4px; page-break-after: avoid; } .sub { color: #666; margin-bottom: 8px; }
table { border-collapse: collapse; width: 100%; margin: 6px 0 10px; font-size: 8.8pt; page-break-inside: avoid; }
th { background: #f1f3f6; } th, td { border: 1px solid #d8dce2; padding: 3px 5px; text-align: right; vertical-align: middle; } td.l, th.l { text-align: left; }
table.xs { font-size: 7.6pt; } table.xs td, table.xs th { padding: 2px 3px; } tr.hi td { background: #fff6e0; } tr.base td { background: #f3f3f3; color: #555; }
.n { color: #888; font-size: 7pt; } .box { border: 1px solid #d8dce2; border-radius: 6px; padding: 8px 12px; margin: 8px 0; background: #fafbfc; page-break-inside: avoid; }
.key { background: #fff8e6; border-color: #f0d68a; } .warn { background: #fff1f0; border-color: #f2b8b5; }
ul { margin: 4px 0 4px 18px; padding: 0; } li { margin: 2px 0; } .pb { page-break-before: always; } img { page-break-inside: avoid; display:block; } .note { color: #555; font-size: 8.8pt; }
table.def td:first-child { white-space: nowrap; font-weight: bold; } table.def td { text-align: left; }
"""
H = f"""<html><head><meta charset="utf-8"><style>{CSS}</style></head><body>
<h1>當沖神器：各模式成績怎麼看</h1>
<div class="sub">2026/12/15　資料：錄影 99 個檔日（11/02～12/14，每天 5～10 檔），用網頁上的 daytrade.js 原封不動重播算出每一顆燈。交叉過濾＝不過濾。</div>

<div class="box key"><b>一頁看懂</b><ul>
<li>評分只問一件事：<b>買盤竭盡亮的時候，是不是真的在一段拉升的最高點附近？</b>賣盤竭盡反過來，是不是在一段下殺的最低點附近。</li>
<li>最重要的三個數字：
  <ul><li><b>在頂</b>：亮的燈有幾成真的在頂。越高越準。隨便亂亮只有 4%。</li>
  <li><b>抓到的頂</b>：所有真拉升的頂裡，有幾成被燈抓到。越高越少漏。</li>
  <li><b>每檔每天</b>：一檔股票一天會亮幾顆。越多越吵。</li></ul></li>
<li><b>準和抓得多是互相拉扯的</b>：最準的平衡・推比、推01 有六、七成在頂，但一天 0.3 顆，九成以上的頂都沒抓到。抓最多的平衡基本燈抓到 78% 的頂，但只有 20% 的燈在頂，一天亮 14 顆。</li>
<li>新模式（推比、推01～推20）的買盤竭盡大約 <b>五到七成在頂</b>，舊模式大多兩到四成。</li>
<li><b>轉弱</b>每個模式都只有 34～42% 在頂，它比較像「休息一下」，不是轉折。</li>
<li><b>賣盤燈不是底</b>：每一種都只有 7～24% 在底，而且亮完之後一半以上還會再破底。賣盤燈要當成「還在殺」來看。</li>
</ul></div>

<h2>1. 先定義「真拉升」和「頂」</h2>
<p>要評一顆燈準不準，得先知道那天真正的頂在哪。這裡用事後的走勢來找：</p>
<ul>
<li><b>真拉升</b>：股價從一個低點<b>漲 2% 以上</b>，之後又<b>跌 1.5% 以上</b>。中間的小回檔（不到 1.5%）不算斷開，算同一段。百分比都是用昨收算。</li>
<li><b>頂區</b>：這段拉升最高點的<b>前後 5 分鐘內、價格上下 0.6% 內</b>（圖上的黃框）。燈落在黃框裡就算「在頂」。</li>
<li>99 個檔日裡一共有 <b>242 段真拉升</b>，平均每檔每天約 2.4 段。</li>
</ul>
{img("f1_concept.png")}
<div class="note">例：穩懋(3105) 12/14 前一個半小時有 4 段真拉升（第 5 段在 12:58 沒畫到）。推09 的燈：
09:09 竭盡落在第二個黃框（在頂 ○）；09:25 竭盡和 09:26 轉弱亮在拉升半山腰，價格比 535 的頂低 1.5%，不在黃框裡（×）；09:31 竭盡在 535 的頂旁邊（○）。</div>

<h2 class="pb">2. 每個欄位是什麼意思</h2>
<table class="def">
<tr><th class="l">欄位</th><th class="l">白話</th><th class="l">怎麼算</th><th class="l">越高越好？</th><th class="l">亂猜基準</th></tr>
<tr><td>每檔每天</td><td>這個模式一天會叫幾次</td><td>總顆數 ÷ 99 個檔日。你一天看 8 檔就再乘 8</td><td>看個人：太少會漏，太多會吵</td><td>–</td></tr>
<tr><td>在頂</td><td>亮的燈有幾成是對的</td><td>落在黃框裡的燈 ÷ 全部燈</td><td>越高越好（最重要）</td><td>{pc(bl.全準)}</td></tr>
<tr><td>前段／後段／12/14</td><td>分三段時間看，確認不是只在某幾天好</td><td>前段 11/02～11/13 是拿來調參數的；後段 11/16～12/11 參數沒看過，是真正的考試；12/14 只有 8 檔，參考用</td><td>後段也要好才可信</td><td>–</td></tr>
<tr><td>抓到的頂</td><td>真頂有幾成被叫到</td><td>242 段真拉升裡，黃框裡至少有一顆竭盡的段數 ÷ 242</td><td>越高越少漏</td><td>–</td></tr>
<tr><td>之後再創高</td><td>亮完又被軋上去的比例</td><td>亮燈後 15 分鐘內，股價比亮燈前 45 分鐘的最高點再高 0.5%</td><td><b>越低越好</b></td><td>{pc(bl.全再創)}</td></tr>
<tr><td>先跌 1% 勝率</td><td>如果亮燈就空，會不會先賺</td><td>亮燈後 30 分鐘內，先跌 1% 算勝，先漲 0.5% 算輸，都沒碰到算平</td><td>越高越好</td><td>{pc(bl.全勝)}</td></tr>
<tr><td>15 分後平均跌</td><td>亮完 15 分鐘平均走了多少</td><td>(亮燈價 − 15 分後價) ÷ 昨收。正的 = 跌了</td><td>越大越好</td><td>{bl.全r15:+.2f}%</td></tr>
<tr><td>轉弱在頂</td><td>轉弱燈有幾成剛好在頂</td><td>同「在頂」</td><td>–（轉弱本來就不一定是頂）</td><td>–</td></tr>
<tr><td>轉弱後漲不動</td><td>轉弱亮完真的停住的比例</td><td>亮燈後 10 分鐘內最高沒超過亮燈價 +0.3%</td><td>越高越好</td><td>{pc(bl.全不動)}</td></tr>
</table>
<div class="note">「亂猜基準」是每分鐘隨便亮一顆燈算出來的成績。任何模式都要明顯比它好才有意義。注意這段期間股價整體往下，所以亂猜的 15 分後也有 +0.15%。</div>

<h3>同一張圖看「再創高」「勝負」「15 分後」</h3>
{img("f2_outcome.png")}
<ul>
<li><b>例 A（09:25，太早）</b>：亮完 5 分鐘就漲過紫線（再創高 = 是），也先碰到紅線（漲 0.5%，輸）。15 分後的價格跟亮燈時一樣。</li>
<li><b>例 B（09:31，真頂）</b>：之後沒再創高，30 分鐘內先碰到綠線（跌 1%，勝），15 分後跌了 2.75%。</li>
</ul>

<h3>拿一行來讀：推13 小哥式・轉弱後確認</h3>
<div class="box">
<ul>
<li><b>竭盡每檔每天 {r13.全每天:.2f}</b>：你看 8 檔，一天大約會叫 {r13.全每天 * 8:.0f} 次竭盡。</li>
<li><b>在頂 前段 {pc(r13.前段準)}／後段 {pc(r13.後段準)}／全部 {pc(r13.全準)}</b>：大約一半多的竭盡亮在頂附近，另一半太早或在半山腰。後段沒有變差，代表不是調參數調出來的。</li>
<li><b>抓到的頂 {pc(r13.全抓到)}</b>：一檔一天平均 2.4 段真拉升，大約一天抓到其中半段到一段；其他的頂沒有叫。</li>
<li><b>之後再創高 {pc(r13.全再創)}</b>：每 3 顆大約有 1 顆之後又被拉上去（亂猜是 9%，所以竭盡常亮在強勢股上，被軋的機會也比較高）。</li>
<li><b>先跌 1% 勝率 {pc(r13.全勝)}、15 分後平均跌 {r13.全r15:.2f}%</b>：亂猜是 30% 和 0.15%，亮燈後往下的機會明顯比較大。</li>
</ul></div>

<h2>3. 配合盤中走勢看</h2>
<p>上半是 5 秒價，黃框是頂區。下半每一行是一個模式：<span style="color:#1e8449">▼綠</span> = 竭盡在頂，<span style="color:#c0392b">▼紅</span> = 竭盡不在頂，<span style="color:#e67e22">｜橘</span> = 轉弱。</p>
<h3>穩懋(3105) 12/14：開高兩段拉升，09:30 535 是當天高點</h3>
{img("d1_wms.png")}
<ul>
<li>09:09 第一個頂（525）：推03、推09、推10、推13、推14 都在頂亮竭盡。平衡・強、推12 在 09:08 亮在 521，比頂低 0.8%，差一點沒進黃框，而且之後再創高。</li>
<li>09:25～09:26 第二段拉到一半（527～529）：幾乎所有模式都亮了一顆不在頂的燈，之後再拉到 535。這就是「太早」的那顆。</li>
<li>09:31 真頂（533～535）：只有推09、推13、推14 這三個「轉弱後確認」型抓到。它們要等價格從高點回落 0.5% 沒再過高才亮，所以晚一點但準。</li>
</ul>
<h3>上銀(2049) 12/14：09:08 300 第一頂，09:29 299 不過高的第二頂</h3>
{img("d2_hiwin.png")}
<ul><li>第一頂每個模式都抓到。第二頂沒過前高，只有推10 在 09:26、09:31 亮。其他模式在第二頂都沒有亮。</li></ul>
<h3>南亞科(2408) 11/17：一天七段真拉升</h3>
{img("d3_nanya.png")}
<ul><li>早上 09:09、09:14、09:20 連續三個頂一個比一個高。燈大多落在黃框裡（○），但亮完又被下一段拉上去（再創高）。這種天「在頂」高，但空下去會被軋，所以「再創高」也要一起看。</li>
<li>10:00 以後的幾段比較小，大部分模式沒有亮，所以「抓到的頂」不高。</li></ul>
<h3>高力(8996) 11/02：一路漲的強勢日</h3>
{img("d4_gaoli.png")}
<ul><li>10:30 之後一路漲到 12:40 的 1535，中間 11:14、11:31 的竭盡全部是錯的。12:40 那顆離最高點 0.7%，差一點沒算到。</li>
<li>推03、推12（嚴格切段）這天一顆都沒亮，所以它們數量少、比較準，但也比較會漏。</li></ul>

<h2 class="pb">4. 準度和抓到多少：要選哪一邊</h2>
{img("f4_scatter.png")}
<ul>
<li><b>左上（準、少）</b>：平衡・推比、推01、推02、推03。亮了大多是對的，但一天不到一顆，大部分的頂不會叫。</li>
<li><b>中間（平衡）</b>：推06～推10、推13。五成五到六成在頂，抓到兩成半到三成半的頂。</li>
<li><b>右邊（抓多、較雜）</b>：推15、推19、推20。抓到三成多的頂，準度掉到五成左右。</li>
<li><b>右下（舊的基本燈）</b>：平衡、小哥式。幾乎每個頂都有亮，但八成是錯的，一天叫十幾次。</li>
</ul>
<h3>買盤成績總表</h3>
<div class="note">底色黃 = 竭盡全部在頂 ≥55%。12/14 括號是顆數，太少不能看。</div>
{buy_table()}

<h2 class="pb">5. 賣盤燈：拿來抓底不準</h2>
<p>賣盤用同一套方法反過來看：<b>真下殺</b> = 從高點跌 2% 以上、之後又彈 1.5% 以上（共 266 段），<b>在底</b> = 落在最低點前後 5 分鐘、上下 0.6% 內。</p>
{img("f5_sell.png")}
<div class="note">富喬(1815) 11/04：10:05 之後一路殺到 12:00。平衡・強和平衡・分級的賣盤燈沒有一顆算「在底」：10:40 那顆在下殺途中；11:10 和 12:00 兩顆比最低點高 1 塊（0.8%，超過 0.6%）；11:14 那顆價格對了，但比最低點晚了 6 分鐘。有幾顆是差一點，但也有不少亮在半路。</div>
{sell_table()}
<ul>
<li>賣盤燈在底的比例只有 7～24%，比買盤竭盡差很多。</li>
<li>賣盤<b>轉弱</b>亮完 15 分鐘內，有 55～58% 又破底（亂猜才 18%）；15 分後平均還在跌。</li>
<li>所以賣盤燈要讀成「<b>賣壓還在、還在殺</b>」，不是止跌。之前的研究和這 20 個新模式都只調了買盤，賣盤如果要抓底，要另外研究。</li>
</ul>

<h2>6. 怎麼挑</h2>
<ul>
<li><b>只想要少而準的竭盡</b>：推01、推03、推02、平衡・推比。</li>
<li><b>準度和次數兼顧</b>：推06、推07、推08、推09、推10、推13。</li>
<li><b>想少漏一些頂、能接受雜一點</b>：推15、推19、推20。</li>
<li>你先前覺得不錯的推12、推13、推14：推13 前後段都穩；推12 準度中等但每天只 0.7 顆；推14 後段比前段好。</li>
<li>「轉弱後確認」型（推03、推09、推13、推14）會比真頂晚一點亮（要先回落 0.5～0.6%），但最常抓到真頂。</li>
<li>強勢一路漲的日子（像高力）每個模式都會連錯，看到「再創高」就不要硬空。</li>
</ul>
<div class="box warn"><b>限制</b>：每個模式的竭盡大多只有幾十到一百多顆，12/14 只有 8 檔。前段、後段都好的比較可信，但再多錄一些天，成績還可能變動。這裡的「頂」是事後才知道的，盤中無法確定那是不是最後一個頂。</div>
<div class="note">程式：analysis/weak_exh/score_all.py（評分）、pdf_figs.py（圖）、build_pdf.py（本 PDF）；數字在 out/score_all.csv。</div>
</body></html>"""
out_html = os.path.join(HERE, "cache", "score_report.html"); open(out_html, "w", encoding="utf-8").write(H)
pdf = os.path.abspath(os.path.join(HERE, "..", "當沖神器_各模式成績說明_20261215.pdf"))
chrome = next(p for p in [r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"] if os.path.exists(p))
subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--allow-file-access-from-files", f"--print-to-pdf={pdf}", "file:///" + out_html.replace("\\", "/")], check=True, capture_output=True)
print("ok", pdf)
