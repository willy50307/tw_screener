"""漲停股五檔研究 → analysis/漲停股五檔研究_20261214.pdf（只觀察回測，沒有改程式）"""
import os, subprocess, pandas as pd, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); FIG = os.path.join(HERE, "fig").replace("\\", "/")
img = lambda f, w=100: f'<img src="file:///{FIG}/{f}" style="width:{w}%">'
P = pd.read_pickle(os.path.join(HERE, "cache", "lock_day.pkl")); Q = pd.read_pickle(os.path.join(HERE, "cache", "limq.pkl")).set_index("key")
O = pd.read_pickle(os.path.join(HERE, "cache", "open.pkl")).set_index("key")
rows = ""
for r in P.itertuples():
    o = O.loc[r.key]; q = Q.loc[r.key] if r.key in Q.index else None
    st = "開盤就漲停" if o.gap >= 9.5 else ("沒鎖住" if r.lock_frac == 0 else f"鎖 {r.lock_frac*100:.0f}%、開 {r.n_open} 次")
    rows += (f"<tr><td>{r.day[4:6]}/{r.day[6:]}</td><td class='l'>{r.name}({r.code})</td><td>{o.gap:+.1f}%</td><td>{o.r5:+.1f}%</td><td>{o.of5*100:.0f}%</td>"
             f"<td>{r.touch}</td><td>{'' if q is None else f'{q.peakL_lots:,.0f}'}</td><td>{st}</td><td>{r.close:+.1f}%</td></tr>")
H = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>漲停股五檔研究</title><style>
@page {{ size: A4; margin: 14mm 13mm; }}
body {{ font-family: "Microsoft JhengHei", sans-serif; color:#191919; font-size:10.5pt; line-height:1.6; }}
h1 {{ font-size:18pt; margin:0 0 4px; }} h2 {{ font-size:13.5pt; border-bottom:2px solid #257de0; padding-bottom:2px; margin-top:20px; }}
.sub {{ color:#666; font-size:9.5pt; }}
.box {{ background:#f3f7fd; border-left:4px solid #257de0; padding:8px 12px; margin:10px 0; }}
.warn {{ background:#fff6ee; border-left:4px solid #f47230; padding:8px 12px; margin:10px 0; }}
table {{ border-collapse:collapse; margin:6px 0; font-size:9pt; }} th,td {{ border:1px solid #ddd; padding:2px 6px; text-align:center; }}
th {{ background:#f4f4f4; }} td.l {{ text-align:left; }} .pb {{ page-break-before:always; }} li {{ margin:2px 0; }}
</style></head><body>
<h1>當天碰到漲停的股票，五檔怎麼變？</h1>
<div class="sub">2026-12-14｜錄影檔 16 天（10/29～12/11）、112 檔日，其中 20 檔日盤中碰到漲停（不一定鎖住）｜程式：analysis/limitup_book/｜只觀察回測，沒有改程式</div>
<div class="box"><b>重點</b>
<ol>
<li><b>開盤 5 分鐘：看價格和外盤比，不是看五檔厚薄。</b>開高 2～9.5% 的 45 檔日裡，開盤 5 分鐘「再漲 1% 以上、外盤比 55% 以上」的 8 檔有 7 檔碰到漲停（88%），其他的只有 24%。五檔厚薄反而是委賣比較厚的那些比較會漲停（4 檔裡 4 檔）。</li>
<li><b>拉漲停那一波，委賣越拉越厚，價格還是一直上去。</b>碰漲停前 2 分鐘，委賣五檔總量是平常一檔的 25～45 倍；沒拉到漲停就回頭的 3% 波段只有 5～6 倍。厚的大部分是<b>掛在漲停價的賣單</b>，但扣掉那一檔，其他檔位的委賣也比失敗波段厚（約 8～11 倍 vs 5.5 倍）。</li>
<li><b>漲停價那一大筆委賣，碰漲停那一刻通常是一口氣被吃光。</b>漲停價委賣最多時的中位數約 4,500 張；碰到之後 30 秒內漲停價委賣幾乎歸零，委買開始排隊。這就是你看到的「委賣掛很大單，結果被一路吃上去」。</li>
<li><b>拉之前不太需要大量。</b>拉漲停那一波起點前 5 分鐘，成交量比失敗波段起點前還小（約 2 倍 vs 4.4 倍），委買委賣厚薄也已經偏委賣厚（−0.08 vs +0.21）。失敗的波段比較像「大量殺完後的反彈」。</li>
<li><b>鎖住之後，看排隊買漲停的量。</b>排隊量掉到這次鎖住以來最多時的 30% 以下，60 秒內打開 18%；最近 60 秒成交量已經比排隊量多，打開 59%；排隊量沒減少時，60 秒內打開不到 1%。</li>
</ol></div>
<div class="warn"><b>樣本很少，只能當觀察</b>：碰漲停的只有 20 檔日，而且集中在 11/09、11/10、11/30 三天，台玻(1802) 就占 6 次；錄影從 09:00 才開始，<b>沒有開盤前試撮的五檔</b>；另外有 4 檔日（台勝科(3532)、強新(5013) 11/09、聯茂(6213)、冠西電(2466)）整天只錄到一百多筆成交，資料不完整沒算進來。</div>

<h2>1. 這 20 檔日</h2>
<table><tr><th>日期</th><th>股票</th><th>開盤</th><th>開盤後5分</th><th>5分外盤比</th><th>碰漲停</th><th>漲停價委賣最多(張)</th><th>碰到之後</th><th>收盤</th></tr>{rows}</table>
<div class="sub">開盤後 5 分 = 09:05 的價格跟開盤價比。鎖 x% = 碰到之後鎖在漲停（委賣空掉）的時間比例；開 n 次 = 鎖住之後又有低於漲停價成交的次數。</div>

<h2 class="pb">2. 早盤開盤的訊號</h2>
<p>只看開高 2～9.5% 的檔日（45 檔日，16 檔日之後碰到漲停）。開盤就漲停的 2 檔日（景碩(3189) 11/18、欣興(3037) 11/30）另外算。</p>
{img("f1_open.png")}
<ul>
<li>開盤後 5 分鐘<b>還能再漲 1% 以上</b>：12 檔日有 10 檔日碰到漲停；開完就往下的 25 檔日只有 4 檔日碰到。</li>
<li><b>外盤比 &gt; 55%</b>（主動買的比較多）：12 檔日有 9 檔日碰到；&lt; 45% 只有 12%。</li>
<li>兩個一起成立（再漲 ≥1% 且外盤比 ≥55%）：8 檔日 7 檔日碰到漲停（唯一沒碰到的是 華邦電(2344) 11/10，最高 +7.2%）。</li>
<li>五檔厚薄：碰到漲停的檔日開盤 5 分鐘委買委賣大約一樣厚（中位數 +0.01），沒碰到的反而委買比較厚（+0.09～+0.22）。開盤委賣厚卻還在漲，代表賣單一直被吃，比較強。</li>
<li>委賣斷層（五檔之間空檔）、委賣大單、價差：兩邊差不多，開盤時看不出差別。</li>
</ul>

<h2 class="pb">3. 拉漲停那一波前的五檔</h2>
<p>「拉漲停那一波」= 第一次碰漲停前 30 分鐘內的最低點 → 碰漲停（18 次，中位數漲 5.4%）。對照組 = 同樣漲 ≥3% 但沒碰到漲停就回頭的波段（106 次）。兩組都對齊波段頂點（碰漲停那一秒／失敗波段的最高點）。</p>
{img("f2_wave.png")}
<ul>
<li><b>委賣越來越厚</b>：離漲停 10 分鐘就已經是失敗波段的 2 倍，最後 1 分鐘衝到 40 倍以上。虛線是扣掉漲停價那一檔，其他檔位也比較厚。</li>
<li><b>委買沒有比較厚</b>：委買五檔總量兩組差不多（約 5 倍），所以厚薄 imb 一路往委賣厚走到 −0.8。<b>這跟一般時候「委賣特別厚偏跌」相反</b>：在快漲停時，委賣厚是賣在漲停價的人在排隊，不是壓力。</li>
<li><b>外盤比</b>：兩組在最後 2 分鐘都衝到 75～85%，這段分不出來；但拉漲停那一波整段外盤比都在 55～65%，失敗波段前段只有 50% 左右。</li>
<li><b>最後 20 秒的大單</b>：碰漲停前 20 秒最大一筆成交（中位數）是平常一檔掛單的 2.6 倍，失敗波段是 1.0 倍，常見一筆大買單把漲停價掃掉。</li>
</ul>
<p><b>起點附近</b>（波段開始前 5 分鐘）：</p>
<table><tr><th></th><th>拉漲停那一波</th><th>失敗波段</th></tr>
<tr><td class="l">起點前 5 分 30 秒成交量（平常一檔的幾倍）</td><td>2.0</td><td>4.4</td></tr>
<tr><td class="l">起點前 5 分 委買委賣厚薄 imb</td><td>−0.08（委賣偏厚）</td><td>+0.21（委買偏厚）</td></tr>
<tr><td class="l">起點前 5 分 外盤比</td><td>46%</td><td>39%</td></tr>
<tr><td class="l">起點後 5~10 分 外盤比</td><td>59%</td><td>54%</td></tr></table>
<p>失敗波段比較像「大量殺下來、委買撐住後的反彈」；拉漲停那一波是「量不大、委賣有掛，但買盤持續主動吃」。</p>

<h2 class="pb">4. 例子</h2>
{img("f4a.png")}
<p>燿華(2367) 11/30：碰漲停前 10 分鐘，漲停價就有 1,000～1,300 張委賣（價格離漲停 5 檔內才看得到）。碰到那一刻整筆被吃光，馬上變成委買排 2,000 張。之後排隊量慢慢從 2,300 減到 1,400 張，第 20 分鐘排隊量一下子歸零就打開了。</p>
{img("f4b.png")}
<p>台玻(1802) 11/12：漲停價委賣最多 3.3 萬張，碰到以後一直鎖不住（打開 63 次），收 +6.3%。漲停價委賣太大、吃不完，排隊的量也很少。</p>
{img("f4c.png")}

<h2 class="pb">5. 鎖住之後：什麼時候會打開？</h2>
{img("f3_lock.png")}
<ul>
<li>20 檔日裡 14 檔日收在漲停；4 檔日碰到但完全沒鎖住（達航科技(4577)、京元電子(2449)、景碩(3189) 11/30、啟碁(6285)）。</li>
<li>每 10 秒看一次鎖住中的狀態：排隊量還在高點附近（&gt;90%）時，之後 60 秒打開只有 0.1%；掉到 30% 以下是 18%。</li>
<li>最近 60 秒成交量（就是有人在賣給排隊的人）跟排隊量比：&lt;5% 時幾乎不會開（0.3%）；超過排隊量 100% 時 59% 會在 60 秒內打開。</li>
<li>最近 60 秒排隊量少了一半以上：41% 會打開；少 5～20%：10%。</li>
<li>會打開的鎖住段，排隊量最多時中位數 1,185 張（當天成交量的 0.7%）；沒打開的 2,520 張（2.3%）。排隊量占當天量越大越穩。</li>
</ul>

<h2>6. 怎麼用</h2>
<div class="box"><ol>
<li>開高的股票，開盤 5 分鐘還在漲（≥1%）、外盤比 ≥55%：今天有機會碰漲停，比較不要放空。</li>
<li>快到漲停時委賣很厚（尤其漲停價那檔）是正常的，不代表壓力；要看的是它<b>有沒有一直被吃</b>（外盤比 ≥55%、漲停價委賣在變少）。</li>
<li>鎖住之後盯「排隊量」：一直減少、或 1 分鐘成交量已經接近排隊量，就是快打開。</li>
</ol></div>
<div class="sub">做法：每秒取最後一筆五檔快照；掛單量除以這檔這天每個檔位掛單量的中位數（「平常一檔的幾倍」），大小量股才能比；外盤／內盤用成交價對當時的委買委賣判斷；鎖漲停 = 委賣空掉、委買第一檔是漲停價或市價單。</div>
</body></html>"""
open(os.path.join(HERE, "report.html"), "w", encoding="utf-8").write(H)
out = os.path.abspath(os.path.join(HERE, "..", "漲停股五檔研究_20261214.pdf"))
chrome = next(p for p in [r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"] if os.path.exists(p))
subprocess.run([chrome, "--headless", "--disable-gpu", "--allow-file-access-from-files", "--no-pdf-header-footer", f"--print-to-pdf={out}", "file:///" + os.path.join(HERE, "report.html").replace("\\", "/")], check=True, capture_output=True)
print(out, os.path.getsize(out))
