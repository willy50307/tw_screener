"""新 25 模式＋全部模式懶人包 PDF → analysis/當沖神器_新25模式_20261215.pdf"""
import os, re, json, html, subprocess, numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import score_all as S
plt.rcParams.update({"font.family": "Microsoft JhengHei", "axes.unicode_minus": False, "font.size": 9})
HERE = os.path.dirname(os.path.abspath(__file__)); FIG = os.path.join(HERE, "fig").replace("\\", "/")
L = S.L; src = open("../../static/daytrade.js", encoding="utf-8").read()
NAMES = dict(re.findall(r'\n  (\w+)\s*:\s*\{name: "([^"]+)"', src))
TIPS = dict(re.findall(r'\n  (\w+)\s*:\s*\{name: "[^"]+".*?tip: "([^"]*)"', src, flags=re.S))
T = pd.read_pickle("cache/score_all.pkl")
tod = lambda t: (np.asarray(t) % 86400) / 3600
def fmt_ax(ax, t0, t1):
    tk = np.arange(np.ceil(t0 * 4) / 4, t1 + 1e-9, 0.25 if t1 - t0 <= 2 else 0.5)
    ax.set_xticks(tk); ax.set_xticklabels([f"{int(h):02d}:{int(round((h % 1) * 60)):02d}" for h in tk]); ax.set_xlim(t0, t1)
def price(key): s = np.array(L[key]["slots"], float); return s[:, 0] + 5, s[:, 1]
def lamps(key, m): return [(e["t"], e["kind"], S.oc("o", key, e["t"])) for e in L[key]["ev"][m] if e.get("side") == "o" and e.get("kind") in ("exh", "weak")]
def day_fig(key, fn, modes, t0, t1, title):
    ts, px = price(key); ref = L[key]["ref"]; R = S.RLr["o"]; R = R[R.key == key]
    fig = plt.figure(figsize=(10.5, 6.2)); gs = fig.add_gridspec(2, 1, height_ratios=[2.0, 2.0], hspace=0.05)
    ax = fig.add_subplot(gs[0]); bx = fig.add_subplot(gs[1], sharex=ax)
    m = (tod(ts) >= t0) & (tod(ts) <= t1); ax.plot(tod(ts)[m], px[m], color="#333", lw=0.9)
    H = px.max(); tH = tod(ts[int(np.argmax(np.array(L[key]["slots"])[:, 2]))])
    for _, r in R.iterrows():
        a, b = tod(r.t0), tod(r.t1)
        if b < t0 or a > t1: continue
        ax.axvspan(a, b, color="#e74c3c", alpha=0.07, lw=0)
        ax.add_patch(Rectangle((b - 5 / 60, r.p1 - 0.006 * ref), 10 / 60, 0.012 * ref, fc="#f1c40f", ec="#d4a017", alpha=0.35, lw=1))
        bx.axvspan(b - 5 / 60, b + 5 / 60, color="#f1c40f", alpha=0.3, lw=0)
    ax.axvline(tH, color="#8e44ad", lw=0.8, ls=":"); ax.text(tH, ax.get_ylim()[1], " 當天最高", color="#8e44ad", fontsize=7.5, va="top")
    ax.grid(alpha=0.25); ax.set_ylabel("股價"); plt.setp(ax.get_xticklabels(), visible=False); ax.set_title(title, loc="left", fontsize=10.5)
    for i, mo in enumerate(modes):
        y = len(modes) - 1 - i
        for t, kd, o in lamps(key, mo):
            if not t0 <= tod(t) <= t1: continue
            if kd == "weak": bx.scatter(tod(t), y, marker="|", s=55, color="#f39c12", lw=1.4)
            else: bx.scatter(tod(t), y, marker="v", s=46, color="#1e8449" if o["rid"] >= 0 else "#c0392b", ec="#7d3c98" if o["dtop"] else "k", lw=1.4 if o["dtop"] else 0.4, zorder=4)
    bx.set_yticks(range(len(modes))); bx.set_yticklabels([NAMES[m] for m in modes[::-1]], fontsize=7.2); bx.set_ylim(-0.6, len(modes) - 0.4); bx.grid(axis="x", alpha=0.25)
    fmt_ax(bx, t0, t1); bx.text(1.0, -0.13, "▼綠 = 竭盡在段頂　▼紅 = 不在段頂　紫框 = 在當天最高點　｜橘 = 轉弱　黃 = 段頂區", transform=bx.transAxes, ha="right", fontsize=7.5)
    fig.subplots_adjust(left=0.22, right=0.98, top=0.94, bottom=0.08); fig.savefig(f"fig/{fn}.png", dpi=165); plt.close(fig)
MS = ["p21", "p22", "p23", "p26", "p03", "p13", "p31", "p32", "p33", "p36", "p38", "p41", "p43", "p44"]
day_fig("20261214_3105", "n1_wms", MS, 9, 11, "穩懋(3105) 12/14：09:09、09:30 兩個頂（09:30 535 = 當天最高）")
day_fig("20261214_2049", "n2_hiwin", MS, 9, 10.5, "上銀(2049) 12/14：09:08 300 當天最高、09:29 299 不過高的第二頂")
day_fig("20261130_2367", "n3_yh", MS, 9, 13.5, "燿華(2367) 11/30：新訊號抓到當天最高點、推系列沒抓到的例子")
day_fig("20261117_2408", "n4_nanya", MS, 9, 13.5, "南亞科(2408) 11/17：一天七段真拉升")
# 散佈圖
B = T[T.燈 == "買盤竭盡"].copy()
def grp(c): 
    if re.match(r"p(0\d|1\d|20)$", c): return "#c0392b", "推01~20"
    if re.match(r"p(2\d|30)$", c): return "#e67e22", "推21~30（優化）"
    if re.match(r"p(3\d|4\d)$", c): return "#16a085", "推31~45（新訊號）"
    return "#7f8c8d", "舊模式"
for fn, xk, xl in [("n5_scatter", "全抓到", "抓到的段頂 %（242 段真拉升有幾成被抓到）"), ("n6_dtop", "全日頂", "在當天最高點 %（亮的竭盡有幾成就在當天最高點 ±5 分、0.6% 內）")]:
    fig, ax = plt.subplots(figsize=(10.5, 5.6)); seen = set()
    for _, r in B.iterrows():
        if r.全n < 10: continue
        c, g = grp(r.代號); ax.scatter(r[xk] * 100, r.全準 * 100, s=30 + r.全每天 * 50, color=c, alpha=0.65, ec="k", lw=0.4, label=g if g not in seen else None); seen.add(g)
        nm = r.模式.split(" ")[0] if r.模式.startswith("推") else r.模式
        ax.annotate(nm, (r[xk] * 100, r.全準 * 100), (3, 3), textcoords="offset points", fontsize=7)
    if xk == "全抓到": ax.set_xlim(-1, 45)
    ax.set_xlabel(xl); ax.set_ylabel("在段頂 %（越上面越準）"); ax.grid(alpha=0.25); ax.legend(frameon=False, fontsize=8, loc="lower right")
    ax.set_title("買盤竭盡：" + ("準度 vs 抓到多少（平衡、小哥式基本燈抓到 57~78% 在圖外）" if xk == "全抓到" else "在段頂 vs 在當天最高點") + "　圓越大 = 每天越多", loc="left", fontsize=10)
    fig.tight_layout(); fig.savefig(f"fig/{fn}.png", dpi=165); plt.close(fig)

pc = lambda v: "–" if pd.isna(v) else f"{v:.0%}"
img = lambda f: f'<img src="file:///{FIG}/{f}" style="width:100%">'
def row(c):
    e = T[(T.代號 == c) & (T.燈 == "買盤竭盡")]; w = T[(T.代號 == c) & (T.燈 == "買盤轉弱")]
    return (e.iloc[0] if len(e) else None), (w.iloc[0] if len(w) else None)
DESC = {k: v.split("。")[0] for k, v in TIPS.items()}
OLDD = {"now": "連外次數、均量比到門檻點燈，連外被打斷算竭盡", "bal": "每段連外被打斷就亮（最多）", "strict": "門檻較高的基本燈", "xg": "照小哥截圖的基本燈",
        "bals": "基本燈＋波段≥2%、這推≥2% 才亮", "xgs": "小哥式＋夠強才亮", "conf": "竭盡後等量縮確認", "eff": "5 分K 量大價不動", "balt": "平衡燈分轉弱／竭盡", "strictt": "嚴格燈分兩級",
        "xgt": "小哥式燈分兩級", "balp": "這推量大推不動、沒比上一推遠", "balpw": "推比，拿掉「沒比上一推遠」", "strictp": "嚴格切段的推比"}
STAR = {"p21": "★", "p22": "★", "p23": "★", "p03": "★", "p02": "★", "p24": "★", "p25": "☆", "p13": "☆", "p26": "☆", "p06": "☆", "p10": "☆", "p32": "◎", "p31": "◎", "p41": "▲", "balp": "☆", "p01": "☆"}
def lazy():
    order = ["now", "bal", "strict", "xg", "bals", "xgs", "conf", "eff", "balt", "strictt", "xgt", "balp", "balpw", "strictp"] + [f"p{i:02d}" for i in range(1, 46)]
    h = ["<table class='xs'><tr><th></th><th class='l'>模式</th><th class='l'>竭盡怎麼亮</th><th>竭盡<br>每天</th><th>段頂<br>前段</th><th>段頂<br>後段</th><th>段頂<br>全部</th><th>抓到<br>段頂</th><th>當天<br>最高</th><th>再創高</th><th>先跌1%<br>勝率</th><th>轉弱<br>每天</th><th>轉弱<br>在頂</th></tr>"]
    bl = T[T.燈 == "買盤亂猜"].iloc[0]
    h.append(f"<tr class='base'><td></td><td class='l'>亂猜基準</td><td class='l'>每分鐘隨便亮一顆</td><td>–</td><td>{pc(bl.前段準)}</td><td>{pc(bl.後段準)}</td><td>{pc(bl.全準)}</td><td>–</td><td>{pc(bl.全日頂)}</td><td>{pc(bl.全再創)}</td><td>{pc(bl.全勝)}</td><td>–</td><td>–</td></tr>")
    for c in order:
        e, w = row(c)
        if e is None: continue
        sec = "g1" if re.match(r"p(2\d|30)$", c) else "g2" if re.match(r"p(3\d|4\d)$", c) else ""
        hi = " hi" if e.全準 >= 0.58 else ""
        h.append(f"<tr class='{sec}{hi}'><td>{STAR.get(c, '')}</td><td class='l'><b>{html.escape(NAMES[c])}</b></td><td class='l'>{html.escape(DESC.get(c, OLDD.get(c, '')))[:60]}</td><td>{e.全每天:.2f}</td><td>{pc(e.前段準)}</td><td>{pc(e.後段準)}</td><td><b>{pc(e.全準)}</b></td><td>{pc(e.全抓到)}</td><td>{pc(e.全日頂)}</td><td>{pc(e.全再創)}</td><td>{pc(e.全勝)}</td>"
                 + (f"<td>{w.全每天:.1f}</td><td>{pc(w.全準)}</td></tr>" if w is not None else "<td>–</td><td>–</td></tr>"))
    return "".join(h) + "</table>"
def tab(codes):
    h = ["<table class='sm'><tr><th class='l'>模式</th><th class='l'>規則（白話）</th><th>竭盡每天</th><th>段頂 前段／後段</th><th>段頂 全部</th><th>抓到段頂</th><th>當天最高</th><th>再創高</th><th>勝率</th><th>轉弱每天／在頂</th></tr>"]
    for c in codes:
        e, w = row(c)
        h.append(f"<tr><td class='l'><b>{html.escape(NAMES[c])}</b></td><td class='l'>{html.escape(DESC[c])}</td><td>{e.全每天:.2f}</td><td>{pc(e.前段準)}／{pc(e.後段準)}</td><td><b>{pc(e.全準)}</b></td><td>{pc(e.全抓到)}</td><td>{pc(e.全日頂)}</td><td>{pc(e.全再創)}</td><td>{pc(e.全勝)}</td><td>{w.全每天:.1f}／{pc(w.全準)}</td></tr>")
    return "".join(h) + "</table>"
g = lambda c: row(c)[0]
CSS = open(os.path.join(HERE, "build_pdf.py"), encoding="utf-8").read().split('CSS = """')[1].split('"""')[0] + """
table.xs { font-size: 7.1pt; page-break-inside: auto; } table.xs tr { page-break-inside: avoid; } table.xs td, table.xs th { padding: 1.5px 3px; } tr.g1 td { background: #fff4e8; } tr.g2 td { background: #eaf7f4; } tr.hi td:nth-child(7) { background: #ffe08a; }
table.sm td { vertical-align: top; } .star { color: #c0392b; }
"""
H = f"""<html><head><meta charset="utf-8"><style>{CSS}</style></head><body>
<h1>當沖神器：新 25 個模式（推21～推45）＋全部模式懶人包</h1>
<div class="sub">2026/12/15　錄影 99 個檔日（11/02～12/14），用網頁上的 daytrade.js 原封不動重播。舊的 34 個模式一顆燈都沒改（重播比對 0 差異），新 25 個在網頁裡的燈號跟回推逐顆相同。</div>
<div class="box key"><b>先看這裡</b><ul>
<li><b>推21～推30（用舊條件優化）</b>：比之前最好的又往上一點。推21、推22、推23 兩段都六成多在段頂（亂猜 4%），而且之後先跌 1% 的勝率 64～68%。主要改進有三個：
  <ul><li>「高潮推」改成先上膛，等回落確認才亮，不在最急的那一刻直接亮。</li>
  <li>同種燈 10 分鐘只跳一次。</li>
  <li>轉弱改用「背離寬」，轉弱在頂從 39～42% 提高到 47～48%（推26、推30）。</li></ul></li>
<li><b>推31～推45（新訊號，不用連外段）</b>：用 1 分K MACD、布林、外盤比、成交筆數、外盤／內盤大單、爆量K、假突破、結構破壞、漲停打開等。<b>整體比推系列差</b>：段頂大約 16～47%，比亂猜高很多，但不到推系列的五六成。
  <ul><li>它們比較常亮在<b>當天最高點</b>：推32 假突破→MACD 有 43% 的竭盡就在當天最高點，推系列只有 10～26%。</li>
  <li>推41 結構破壞亮得比較晚，但亮完 15 分鐘平均跌 0.74%，適合當「放空確認」。</li></ul></li>
<li><b>明天建議先看</b>（懶人包第一欄有記號）：
  <ul><li>★ 推21、推22、推23、推24、推03、推02：最準的一群。</li>
  <li>☆ 推25、推26、推13、推06、推10、平衡・推比、推01：準度和次數之間。</li>
  <li>◎ 推32、推31：想抓「當天最高點」。</li>
  <li>▲ 推41：放空確認。</li></ul></li>
<li>新增一個成績：<b>當天最高</b> = 亮的竭盡有幾成就在當天最高點前後 5 分鐘、0.6% 內。亂猜是 1%。</li>
</ul></div>

<h2>1. 推21～推30：用前面做好的條件組合優化</h2>
<p>只用以前就有的條件，包括推幅比較、背離、雙頂、減速、高潮、評分，以及「轉弱後回落確認」。改的是組合方式和參數，以前的模式一個都沒動。</p>
{tab([f"p{i}" for i in range(21, 31)])}
<ul>
<li><b>推21</b>：就是推03（嚴格・轉弱後確認），只是同種燈 10 分鐘只跳一次。段頂從 61% 提高到 64%，次數少一點。</li>
<li><b>推22、推27、推28</b>：把「高潮推」（最大最急的那一推）當上膛，等回落 0.5～0.6% 才亮。原本推17 高潮直接亮，之後再創高 52%；改成確認後是 41～48%，在頂 63%。</li>
<li><b>推23</b>：背離嚴選、雙頂、減速、高潮任一種都可以上膛，所以抓到的段頂比推22 多（26%），準度差不多。</li>
<li><b>推26、推30</b>：把轉弱換成「背離寬」（第 2 推以後、量大推不動）。轉弱本身變準了，在頂 47～48%，舊的轉弱是 39～42%，可以當成準備放空的前置訊號。</li>
</ul>

<h2 class="pb">2. 推31～推45：新的訊號條件</h2>
<p>這 15 個的買盤燈完全不看連外段、推幅比較或回落確認，全部改用新的指標。賣盤燈都照平衡・分級。每個模式都有兩級：「轉弱」是第一階段（先警告），「竭盡」是第二階段。</p>
{tab([f"p{i}" for i in range(31, 46)])}
<h3>新訊號學到的事</h3>
<ul>
<li><b>單獨的指標在每個小高點都會亮</b>：MACD 背離、布林上軌、外盤比崩落、K線反轉等單獨用，段頂只有 15～25%。加上「離今日最高 0.6% 內」或「兩種訊號 3～5 分鐘內共振」後，才提高到 35～45%。</li>
<li><b>適合抓當天最高點</b>：推32（假突破→MACD）43%、推34 布林 28%、推40 最大量K→量縮新高 28%、推44 高點內盤大單 27%。推系列大多只有 10～20%。</li>
<li><b>穩懋看到的「高點內盤大單＋外盤退潮」</b>（推44）：在穩懋當天很明顯，但 99 個檔日回推只有 33% 在段頂，算普通。</li>
<li><b>結構破壞（推41）</b>：亮得比較晚（離高點超過 0.6%，所以「段頂」低），但亮完 15 分平均跌 0.74%、先跌 1% 勝率 50%，是新訊號裡最適合「確認可以空」的。</li>
<li><b>漲停打開（推42）</b>：只有會碰漲停的股票會亮。亮完再創高 0%，但多半已經離最高點有一段距離。</li>
<li><b>試過但效果太差沒放進來</b>：RSI 鈍化回落（段頂 12～23%）、均價線乖離（幾乎不亮或 20%）、高檔箱型跌破（7～12%）、高檔換手區（亮的時候都已經離頂太遠）、多次攻高失敗（17～33%）。單獨的外盤比崩落、新高量縮、內盤大單只有 20% 左右，所以改成共振或加今日高點過濾後才放進來。全部的網格在 analysis/weak_exh/out/grid_new25.csv。</li>
</ul>

<h2 class="pb">3. 盤中走勢對照</h2>
<p>下半每一行是一個模式（推03、推13 是之前的模式，拿來對照）。<span style="color:#1e8449">▼綠</span> = 竭盡在段頂；<span style="color:#c0392b">▼紅</span> = 不在段頂；紫色外框 = 剛好在當天最高點；<span style="color:#e67e22">｜</span> = 轉弱。</p>
{img("n1_wms.png")}
<div class="note">穩懋：09:09～09:10 第一頂，推21、推26、推03 在 522 亮竭盡（在段頂）。09:31 當天最高點（535），只有推13（還有之前的推09、推14）亮竭盡；推21～推23 在 09:25～09:26 拉到一半就亮了，之後沒再亮。新訊號推36、推41、推43 在 09:30 當天最高點亮了轉弱（紫框），但沒有接著亮竭盡。這天新訊號沒有比較好。</div>
{img("n2_hiwin.png")}
<div class="note">上銀：09:08 當天最高，推21、推26、推03、推13 都亮竭盡。推22、推23 那時只亮轉弱，竭盡在 09:31 第二頂（298.5，也在段頂）。新訊號這天幾乎只有轉弱。</div>
{img("n3_yh.png")}
<div class="note">燿華：推系列在 09:04～09:06 開盤急拉時就亮了竭盡（太早），當天最高點在 09:16～09:18（37.5）。新訊號推31、推32、推33 剛好在 09:18 亮竭盡，而且就在當天最高點。這是新訊號的優點：比較會等到真正的高點。</div>
{img("n4_nanya.png")}
<h3>準度 vs 抓到多少、段頂 vs 當天最高點</h3>
{img("n5_scatter.png")}
{img("n6_dtop.png")}
<div class="note">第二張圖：越右邊越常亮在當天最高點。新訊號（綠）整體偏右下，比較常亮在當天最高點，但段頂比例較低。推系列（紅、橘）偏左上。</div>

<h2 class="pb">4. 懶人包：全部 59 個模式</h2>
<div class="note">★ 先看（最準）　☆ 準度和次數之間　◎ 抓當天最高點　▲ 放空確認。橘底 = 推21～30（優化），綠底 = 推31～45（新訊號），黃格 = 段頂全部 ≥58%。
「段頂」= 竭盡亮在真拉升（漲≥2%、之後跌≥1.5%）頂的前後 5 分、0.6% 內；「當天最高」= 亮在當天最高點前後 5 分、0.6% 內；每天 = 每檔每天幾顆；再創高 = 亮完 15 分又比波段高再高 0.5%（越低越好）；勝率 = 亮完 30 分內先跌 1% 才漲 0.5%。</div>
{lazy()}
<div class="box warn"><b>限制</b>：
<ul><li>新的 25 個都是在同樣 99 個檔日上挑出來的，前段、後段都還可以的比較可信。</li>
<li>新訊號模式大多每天只有 0.2～0.5 顆，樣本只有十幾到幾十顆，數字可能晃動很大。</li>
<li>新訊號用到成交筆數。重播可以直接用，盤中要重開一次網站（app.py），群益報價才會帶筆數；沒重開時，速度類的推36、推43 不會亮，其他不受影響。</li></ul></div>
<div class="note">程式：static/daytrade.js（dtSig／DT_SIG 新訊號、DT_MODES p21~p45）、analysis/weak_exh/gen4.py、gen_sig*.py、gridjs.js、score.py、score_all.py、emit25.py、pdf25.py。</div>
</body></html>"""
out_html = os.path.join(HERE, "cache", "new25.html"); open(out_html, "w", encoding="utf-8").write(H)
pdf = os.path.abspath(os.path.join(HERE, "..", "當沖神器_新25模式_20261215.pdf"))
chrome = next(p for p in [r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"] if os.path.exists(p))
subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--allow-file-access-from-files", f"--print-to-pdf={pdf}", "file:///" + out_html.replace("\\", "/")], check=True, capture_output=True)
print("ok", pdf)
