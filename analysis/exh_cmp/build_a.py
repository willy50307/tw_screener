"""a 版新模式（抓反彈頂／短周期高點）vs 原 8 模式 → analysis/當沖神器_竭盡a版新模式_20261216.pdf"""
import os, json, subprocess, time, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
S = pd.read_csv(os.path.join(HERE, "out", "cmp_a.csv"), index_col=0)
TIPS = json.load(open(os.path.join(HERE, "cache", "tips.json"), encoding="utf-8"))
PK = {'p15': 'p15a_5', 'p10': 'p10a_24', 'p19': 'p19a_13', 'p28': 'p28a_25', 'p03': 'p03a_10', 'p13': 'p13a_21', 'p09': 'p09a_20', 'p25': 'p25a_27'}
NM = {a: b[1:] + "a" for b, a in PK.items()}; NM.update({b: TIPS[b]["name"] for b in PK})
LA = {}
for f in ["lamps_a.json", "lamps_a2.json", "lamps_a3.json"]:
    for k, o in json.load(open(os.path.join(HERE, "cache", f), encoding="utf-8"))["ev"].items(): LA.setdefault(k, {}).update(o)
hm = lambda t: time.strftime("%H:%M", time.gmtime(t))
def f(x, d=1): return "–" if not np.isfinite(x) else (f"{int(x):,}" if d == 0 else f"{x:.{d}f}")
def tbl(seg):
    h = "<table><tr><th>模式</th><th>16個裡排名</th><th>顆數</th><th>每檔每天</th><th>在頂%</th><th>勝率%</th><th>15分跌 扣基準</th><th>被洗%</th><th>抓頂% 全部</th><th>抓主峰%</th><th>抓反彈頂%</th><th>反彈段的燈 每檔每天</th><th>反彈段的燈 在頂%</th></tr>"
    for m, r in S.iterrows():
        g = lambda c, d=1: f(r[f"{c}_{seg}"], d)
        h += f'<tr{" class=hl" if "a_" in m else ""}><td class=l>{NM[m]}</td><td>{int(r["rk_" + seg])}</td><td>{g("n",0)}</td><td>{g("perday",2)}</td><td>{g("top")}</td><td>{g("win")}</td><td>{g("r15x",2)}</td><td>{g("wash")}</td><td>{g("catch")}</td><td>{g("c_main")}</td><td><b>{g("c_reb")}</b></td><td>{g("reb_n",2)}</td><td>{g("reb_top")}</td></tr>'
    return h + "</table>"
k = "20261215_2313"
def at(m, a, b):
    x = [f"{hm(e[2])}（{e[3]:g}）" for e in LA[k][m] if e[0] == "exh" and a <= e[2] % 86400 < b]
    return "、".join(x) if x else "—"
W = [(9*3600, 9*3600+15*60, "09:00~09:15 主峰（高 181.5＠09:10）"), (9*3600+35*60, 9*3600+55*60, "09:35~09:55 反彈到均線（高 174＠09:45）"),
     (11*3600+10*60, 11*3600+30*60, "11:10~11:30 第二波（高 176＠11:22）")]
HT = "<table><tr><th>模式</th>" + "".join(f"<th>{w[2]}</th>" for w in W) + "</tr>"
for m in S.index: HT += f'<tr{" class=hl" if "a_" in m else ""}><td class=l>{NM[m]}</td>' + "".join(f"<td>{at(m, a - 32400 + 32400, b)}</td>" for a, b, _ in W) + "</tr>"
HT += "</table>"
v = lambda m, c: S.loc[m, c + "_驗證"]
CSS = open(os.path.join(HERE, "build_extra.py"), encoding="utf-8").read().split('CSS = """')[1].split('"""')[0]
H = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>
<h1>竭盡 a 版新模式：抓反彈頂、短周期高點（買盤竭盡）</h1>
<div class="sub">2026-12-16｜同一批錄影、同一套評分（同《竭盡模式總比較》）｜a 版只用調參段 99 檔日挑參數，驗證段 245 檔日報告｜只回測，沒改當沖神器程式（改的是研究用副本 cache/daytrade_a.js）｜橘底 = a 版</div>
<div class="box"><b>先回答：大波段高點、短周期高點各用哪個</b><ul>
<li><b>大波段（當天主峰）→ 推28、推03</b>：主峰附近的燈在頂 {v('p28','main_top'):.0f}%／{v('p03','main_top'):.0f}%、勝率 {v('p28','win'):.0f}%／{v('p03','win'):.0f}%，亮了就是大的；但一天不到 1 顆，反彈頂幾乎不亮（抓反彈頂 {v('p28','c_reb'):.0f}%／{v('p03','c_reb'):.0f}%）。</li>
<li><b>短周期、反彈頂（比今日最高低 1.5% 以上的高點）→ 推09a（提醒＋進場都可）、推13a（進場）</b>：推09a 抓反彈頂 {v('p09','c_reb'):.0f}% → {v('p09a_20','c_reb'):.0f}%，整體在頂只從 {v('p09','top'):.0f}% 掉到 {v('p09a_20','top'):.0f}%，被洗 {v('p09a_20','wash'):.0f}% 是 16 個裡最低；推13a 抓反彈頂 {v('p13','c_reb'):.0f}% → {v('p13a_21','c_reb'):.0f}%，在頂 {v('p13a_21','top'):.0f}%、驗證段排第 {int(S.loc['p13a_21','rk_驗證'])}（a 版最好）。</li>
<li><b>只想「每個高點都叫一下」→ 推15a</b>：抓頂 {v('p15a_5','catch'):.0f}%（主峰 {v('p15a_5','c_main'):.0f}%、反彈 {v('p15a_5','c_reb'):.0f}%）是全部最多，但每檔每天 {v('p15a_5','perday'):.1f} 顆、在頂 {v('p15a_5','top'):.0f}%，只能當提醒。</li></ul></div>
<div class="box"><b>重點</b><ol>
<li><b>原版為什麼抓不到反彈頂</b>：三個關卡。(1) 強燈要「比上一顆強燈再高 1%」才能再亮，反彈頂一定比早上的頂低，永遠過不了；(2) 確認型的高點 H 是從上膛那刻記住的，早上記了 181.5，之後的反彈回落永遠「沒過 H」；(3) 45 分波段要 ≥2%（反彈常常只有 1.5~2.5%）。原版 8 個模式在驗證段只抓到 5~27% 的反彈頂。</li>
<li><b>a 版改了什麼</b>（每個模式只挑一組，選法：調參段在頂、勝率不能比原版掉超過 8／6 個百分點，15 分跌不能少 0.3% 以上，裡面抓反彈頂最多的）：
  ① 上一顆強燈之後回落 ≥1.5~2%，強燈「重新起算」；② 確認型新上膛時，最近 10 分最高比舊高點低 1% 以上就換成新的高點；③ 反彈段（離今日高 ≥1.5%）的波段門檻 2.5~3%，反彈段的強燈不能離均價線太遠（09a／13a），原本有竭盡條件的模式另加一條「反彈竭盡」（10a／19a：第≥2推、波段夠、創新高）；推28／推25 是在上膛條件加反彈子句。各版參數見第 3 節。</li>
<li><b>結果：反彈頂抓得多很多，代價是在頂掉 2~14 個百分點</b>。驗證段抓反彈頂：推09 {v('p09','c_reb'):.0f}→{v('p09a_20','c_reb'):.0f}%、推13 {v('p13','c_reb'):.0f}→{v('p13a_21','c_reb'):.0f}%、推10 {v('p10','c_reb'):.0f}→{v('p10a_24','c_reb'):.0f}%、推15 {v('p15','c_reb'):.0f}→{v('p15a_5','c_reb'):.0f}%、推25 {v('p25','c_reb'):.0f}→{v('p25a_27','c_reb'):.0f}%；主峰也多抓 0~10 個百分點（重新起算讓同一個主峰的第二次衝高也能亮）。</li>
<li><b>反彈頂本身比較難</b>：反彈段亮的燈只有 27~41% 在頂（主峰附近的燈 43~67%），亮完 15 分跌也比較少。所以反彈燈比較適合「小部位、近停損」：停損放剛剛的高點上面一點。</li>
<li><b>掉最少的是推13a、推09a、推03a</b>（在頂只掉 2~5 個百分點、勝率掉不到 4）；<b>掉最多的是推28a、推25a</b>（在頂掉 9~14 個百分點），兩段方向一致：推28 原本就靠「只抓最大的高潮推」才準，加了反彈就不像推28 了。<b>推19a</b> 本來就最鬆，再加反彈變 16 個裡最後一名。</li>
</ol></div>
<h2 class="pb">1. 驗證段成績（245 檔日，模式和參數都沒看過）</h2>
{tbl('驗證')}
<p class="small">主峰 = 頂離當時今日最高 &lt;1.5%（驗證段 324 個）；反彈頂 = 比當時今日最高低 ≥1.5%（162 個，其中均價線附近 ±0.7% 有 77 個、均價線上 65 個、均價線下 20 個）。「反彈段的燈」= 亮的時候價格比今日最高低 ≥1.5%。排名 = 這 16 個裡在頂、勝率、15 分跌、被洗四個名次平均。</p>
<h2 class="pb">2. 調參段成績（99 檔日，a 版用這段挑參數）</h2>
{tbl('調參')}
<h2>3. 華通（2313）12/15 實例：買盤竭盡亮在哪（括號是價格）</h2>
{HT}
<p class="small">當天昨收 183.5、開 173，09:10 最高 181.5，10:03 最低 166；09:45 反彈到 174（均價線約 174.6 下面一點），11:22 第二波到 176（已站上均價線約 172.7）。</p>
<ul><li><b>09:08 那顆</b>：8 個原版都有亮（178~178.5，離最高 181.5 約 1.7%），推15、推19 在 09:10 的 180.5 再亮一次，最接近當天高點。</li>
<li><b>09:45 反彈到均線</b>：原版全部沒亮。a 版裡推15a、推19a、推13a 在 09:46 的 173、推03a 在 09:46 的 172.5 亮（頂 174，晚 1 分鐘）；推09a、推10a 沒亮，因為推09a 要求反彈段的強燈不能低於均價線 0.7% 以上（173 比均價線低約 0.9%），推10a 要波段 3%。</li>
<li><b>11:22 第二波</b>：原版只有推15、推19（11:22 的 175.5）、推25（11:24 的 174.5）亮；a 版多了推10a（11:22）、推13a、推09a、推28a（11:24 的 175）。</li></ul>
<h2>4. a 版參數（相對原版）</h2>
<table><tr><th>a 版</th><th>強燈回落多少重新起算</th><th>反彈段波段門檻</th><th>反彈竭盡條件</th><th>其他</th></tr>
<tr><td class=l>15a</td><td>1.5%</td><td>同原版 2%</td><td>—</td><td>確認高點換新（舊高點高 1% 以上）</td></tr>
<tr><td class=l>10a</td><td>2%</td><td>3%</td><td>第≥2推、創新高、不低於均價線 1.5%</td><td>同上</td></tr>
<tr><td class=l>19a</td><td>1.5%</td><td>2.5%</td><td>第≥2推、創新高</td><td>同上</td></tr>
<tr><td class=l>28a</td><td>—</td><td>—</td><td>上膛多一條：離今日高 ≥1.5%、波段 ≥2.5%、這推 ≥0.8% 且是最大推</td><td>同上</td></tr>
<tr><td class=l>03a</td><td>2%</td><td>同原版</td><td>—</td><td>反彈段連量占今日% 門檻打 5 折；確認高點換新</td></tr>
<tr><td class=l>13a</td><td>2%</td><td>2.5%</td><td>—（反彈段的強燈價格不能低於均價線 1.5% 以上）</td><td>確認高點換新</td></tr>
<tr><td class=l>09a</td><td>2%</td><td>2.5%</td><td>—（反彈段的強燈價格不能低於均價線 0.7% 以上）</td><td>確認高點換新</td></tr>
<tr><td class=l>25a</td><td>—</td><td>—</td><td>上膛多一條：離今日高 ≥1.5%、波段 ≥2.5%、第≥2推、不低於均價線 0.7%</td><td>確認高點換新</td></tr></table>
<h2>5. 各自的優缺點和用途</h2>
<table><tr><th>模式</th><th>優點</th><th>缺點</th><th>適合</th></tr>
<tr><td class=l>推28（原版）</td><td>主峰最準（在頂 {v('p28','top'):.0f}%、勝率 {v('p28','win'):.0f}%）</td><td>一天 0.27 顆，反彈頂幾乎不亮</td><td><b>進場用</b>：抓當天大波段高點</td></tr>
<tr><td class=l>推03（原版）</td><td>主峰在頂 {v('p03','main_top'):.0f}%，兩段都穩</td><td>抓頂只有 {v('p03','catch'):.0f}%</td><td><b>進場用</b>：大波段高點</td></tr>
<tr class=hl><td class=l>13a</td><td>a 版最好：在頂 {v('p13a_21','top'):.0f}%、被洗 {v('p13a_21','wash'):.0f}%、15 分跌扣基準 +{v('p13a_21','r15x'):.2f}%，抓頂 {v('p13','catch'):.0f}→{v('p13a_21','catch'):.0f}%</td><td>反彈頂只抓 {v('p13a_21','c_reb'):.0f}%；調參段在頂掉 8 個百分點</td><td><b>進場用</b>：主峰＋均線上方的反彈</td></tr>
<tr class=hl><td class=l>09a</td><td>抓頂 {v('p09a_20','catch'):.0f}%、反彈 {v('p09a_20','c_reb'):.0f}%；反彈燈在頂 {v('p09a_20','reb_top'):.0f}%（a 版最高）、被洗最低</td><td>每天 {v('p09a_20','perday'):.1f} 顆；15 分跌少 0.2%</td><td><b>提醒＋小部位進場</b>：短周期高點首選</td></tr>
<tr class=hl><td class=l>03a</td><td>在頂 {v('p03a_10','top'):.0f}%，準度掉最少之一</td><td>反彈頂只多抓到 {v('p03a_10','c_reb'):.0f}%</td><td>想保留推03 的準度、多一點反彈燈</td></tr>
<tr class=hl><td class=l>10a</td><td>抓頂 {v('p10a_24','catch'):.0f}%、反彈 {v('p10a_24','c_reb'):.0f}%；勝率 {v('p10a_24','win'):.0f}% 幾乎沒掉</td><td>在頂 {v('p10a_24','top'):.0f}%；15 分跌扣基準 +{v('p10a_24','r15x'):.2f}%</td><td><b>提醒用</b></td></tr>
<tr class=hl><td class=l>15a</td><td>抓頂最多（{v('p15a_5','catch'):.0f}%、反彈 {v('p15a_5','c_reb'):.0f}%）</td><td>每天 {v('p15a_5','perday'):.1f} 顆、在頂 {v('p15a_5','top'):.0f}%、再創高少</td><td><b>提醒用</b>：每個高點都要叫</td></tr>
<tr class=hl><td class=l>25a</td><td>反彈 {v('p25','c_reb'):.0f}→{v('p25a_27','c_reb'):.0f}%</td><td>在頂 {v('p25','top'):.0f}→{v('p25a_27','top'):.0f}%、勝率掉 7</td><td>不建議，用 09a 取代</td></tr>
<tr class=hl><td class=l>28a</td><td>反彈 {v('p28','c_reb'):.0f}→{v('p28a_25','c_reb'):.0f}%</td><td>在頂 {v('p28','top'):.0f}→{v('p28a_25','top'):.0f}%、勝率掉 11；失去推28 的特色</td><td>不建議，推28 維持原版</td></tr>
<tr class=hl><td class=l>19a</td><td>反彈 {v('p19','c_reb'):.0f}→{v('p19a_13','c_reb'):.0f}%</td><td>16 個裡最後一名，在頂 {v('p19a_13','top'):.0f}%</td><td>不建議</td></tr></table>
<div class="warn"><b>怎麼搭</b>：大波段用推28 或推03 進場；短周期／反彈高點用 09a 提醒，13a 亮了再進場（停損放剛剛的反彈高點上面）；想不漏就 15a 當提醒。<br>
<b>限制</b>：驗證段大多是 12/15 一天（偏弱，反彈常常一碰均線就下來，可能讓反彈燈看起來比平常好）；反彈頂驗證段只有 162 個；a 版的參數只在調參段挑過一次，沒有更多段可以再驗。12/16 已把 09a、13a、15a 加進當沖神器選單（daytrade.js 加 4 個選項，原本模式的燈不變）。</div>
</body></html>"""
open(os.path.join(HERE, "report_a.html"), "w", encoding="utf-8").write(H)
out = os.path.abspath(os.path.join(HERE, "..", "當沖神器_竭盡a版新模式_20261216.pdf"))
chrome = next(p for p in [r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"] if os.path.exists(p))
subprocess.run([chrome, "--headless", "--disable-gpu", "--allow-file-access-from-files", "--no-pdf-header-footer", f"--print-to-pdf={out}",
                "file:///" + os.path.join(HERE, "report_a.html").replace("\\", "/")], check=True, capture_output=True)
print(out, os.path.getsize(out))
