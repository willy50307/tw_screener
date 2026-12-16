"""推13a 放空 × 台指期日盤四種 SOP → analysis/推13a放空_台指期SOP回測_20261216.pdf"""
import os, sys, subprocess, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); O = os.path.join(HERE, "out")
CSS = open(os.path.join(HERE, "..", "exh_cmp", "build_extra.py"), encoding="utf-8").read().split('CSS = """')[1].split('"""')[0]
T = pd.read_pickle(os.path.join(HERE, "cache", "trades.pkl")).sort_values("t"); T["first"] = ~T.duplicated("key")
D = pd.read_csv(os.path.join(O, "tx_days.csv"), dtype={"d": str}).set_index("d")
f = lambda x, d=2: "–" if x is None or not np.isfinite(x) else f"{x:.{d}f}"
def tab(head, rows, hl=()):
    h = "<table><tr>" + "".join(f"<th>{x}</th>" for x in head) + "</tr>"
    for i, r in enumerate(rows): h += f'<tr{" class=hl" if i in hl else ""}>' + "".join(f'<td{" class=l" if j == 0 else ""}>{x}</td>' for j, x in enumerate(r)) + "</tr>"
    return h + "</table>"
def mdd(x): c = np.cumsum(x); return (np.maximum.accumulate(np.r_[0, c])[1:] - c).max()
def st(g, tp):
    x = g[f"net{tp}"].values; w, l = x[x > 0].sum(), -x[x < 0].sum()
    return dict(天=g.d.nunique(), 檔日=g.key.nunique(), 筆=len(g), 勝率=(x > 0).mean() * 100, 平均=x.mean(), PF=w / l if l else np.inf, 累計=x.sum(), MDD=mdd(x),
                停利=(g[f"how{tp}"] == "停利").mean() * 100, 停損=(g[f"how{tp}"] == "停損").mean() * 100, 賺天=(g.groupby("d")[f"net{tp}"].mean() > 0).sum())
SOPS = ["趨勢空", "拉高回落", "趨勢多", "破底翻"]; GOOD = {"趨勢空", "拉高回落", "開低走低", "開高走低"}
def sop_tab(sub, col, keys, tps=(2.5, 3.0, 3.5)):
    rows, hl = [], []
    for s in keys + ["全部"]:
        g = sub if s == "全部" else sub[sub[col] == s]
        if not len(g): continue
        for tp in tps:
            r = st(g, tp); rows.append([f"{s}（停利 {tp}%）", r["天"], f"{r['賺天']}/{r['天']}", r["筆"], f(r["勝率"], 0), f(r["平均"]), f(r["PF"]), f(r["累計"], 1), f(r["MDD"], 1), f(r["停利"], 0), f(r["停損"], 0)])
            if s in GOOD: hl.append(len(rows) - 1)
    return tab(["SOP", "天", "賺錢天", "筆", "勝率%", "每筆平均%", "獲利因子", "累計%", "最大回撤%", "停利%", "停損%"], rows, hl)
T1 = sop_tab(T, "sop", SOPS); T1b = sop_tab(T[T.d != "20261216"], "sop", SOPS, (3.0,)); T1c = sop_tab(T[T["first"]], "sop", SOPS, (3.0,))
T2 = sop_tab(T, "sop2", ["開低走低", "開高走低", "開高走高", "開低走高"], (3.0,))
# 每天
rows = []
for d, g in T.groupby("d"):
    x = D.loc[d]; r = st(g, 3.0)
    rows.append([f"{d[4:6]}/{d[6:]}", x.sop, x.sop2, f(x.oc), f(x.rng), f"{x.t_lo}／{x.t_hi}", g.key.nunique(), r["筆"], f(r["勝率"], 0), f(r["平均"]), f(g[g['first']]['net3.0'].mean())])
T3 = tab(["日期", "SOP", "跳空版", "台指日盤 收−開%", "振幅%", "低點／高點時間", "檔", "燈", "勝率%", "每筆平均%", "第一顆平均%"], rows,
         [i for i, r in enumerate(rows) if r[1] in ("趨勢多", "破底翻")])
# 係數
C = pd.read_csv(os.path.join(O, "coef.csv"))
def cr(s, m, v): x = C[(C.樣本 == s) & (C.模型.str.startswith(m)) & (C.變數 == v)].iloc[0]; return x.係數, x.t, x.R2
rows = []
for v, lab in [("截距", "趨勢空（基準）"), ("拉高回落", "拉高回落"), ("趨勢多", "趨勢多"), ("破底翻", "破底翻")]:
    a = cr("全部燈", "SOP", v); b = cr("不含12/16", "SOP", v)
    rows.append([lab, f"{a[0]:+.2f}（t={a[1]:.1f}）", f"{b[0]:+.2f}（t={b[1]:.1f}）"])
r2a, r2b = cr("全部燈", "SOP", "截距")[2], cr("不含12/16", "SOP", "截距")[2]
rows.append(["R²（SOP 能解釋每筆損益變異的比例）", f(r2a * 100, 1) + "%", f(r2b * 100, 1) + "%"])
for m, v, lab in [("台指日盤", "oc", "台指日盤 收−開 每 +1%"), ("燈後到收盤", "tx_rest", "燈後到收盤台指 每 +1%"), ("持有期間", "tx_hold", "持有期間台指 每 +1%")]:
    a = cr("全部燈", m, v); b = cr("不含12/16", m, v)
    rows.append([lab, f"{a[0]:+.2f}（t={a[1]:.1f}，R² {a[2]*100:.0f}%）", f"{b[0]:+.2f}（t={b[1]:.1f}，R² {b[2]*100:.0f}%）"])
T4 = tab(["項目", "全部 17 天", "不含 12/16"], rows, [3])
# 盤中可用：離低反彈
def bk(sub, col, bins, labs):
    rows = []
    for lab, (a, b) in zip(labs, zip(bins[:-1], bins[1:])):
        g = sub[(sub[col] > a) & (sub[col] <= b)]
        if len(g): r = st(g, 3.0); rows.append([lab, r["天"], r["筆"], f(r["勝率"], 0), f(r["平均"]), f(r["PF"])])
    return rows
labs = ["<0.3%", "0.3–0.7%", "0.7–1.2%", "1.2–1.5%", "1.5–2%", "≥2%"]; bins = [-1, 0.3, 0.7, 1.2, 1.5, 2, 99]
ra, rb = bk(T, "tx_from_lo", bins, labs), bk(T[T.d != "20261216"], "tx_from_lo", bins, labs)
T5 = tab(["燈亮時台指離今日低點", "天", "筆", "勝率%", "每筆平均%", "獲利因子", "｜不含12/16：天", "筆", "勝率%", "每筆平均%", "獲利因子"],
         [a + b[1:] for a, b in zip(ra, rb)], [4, 5])
rule = T.tx_from_lo >= 1.5
rows = []
for nm, sub in [("全部 17 天", T), ("不含 12/16", T[T.d != "20261216"]), ("只有 12/16", T[T.d == "20261216"])]:
    a, b = st(sub, 3.0), st(sub[~rule.loc[sub.index]], 3.0)
    rows.append([nm, f"{a['筆']}／{f(a['勝率'],0)}%／{f(a['平均'])}／{f(a['PF'])}／{f(a['累計'],0)}", f"{b['筆']}／{f(b['勝率'],0)}%／{f(b['平均'])}／{f(b['PF'])}／{f(b['累計'],0)}"])
T6 = tab(["樣本", "原本 筆／勝率／每筆％／獲利因子／累計％", "加「台指離低 ≥1.5% 不空」"], rows)
t16 = T[T.d == "20261216"]; s16 = st(t16, 3.0); sp = st(T[T.sop == "趨勢空"], 3.0); sp35 = st(T[T.sop == "趨勢空"], 3.5); sp25 = st(T[T.sop == "趨勢空"], 2.5)
bad = st(T[T.sop.isin(["趨勢多", "破底翻"]) & (T.d != "20261216")], 3.0)
x16 = D.loc["20261216"]
H = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>
<h1>推13a 買盤竭盡放空 × 台指期日盤四種 SOP 回測</h1>
<div class="sub">2026-12-16｜錄影 17 天、507 檔日（含今天 163 檔），用 static/daytrade.js 原封不動算推13a 燈，共 {len(T)} 顆（13:00 後不做）｜燈後 5 秒進場放空，停損 1%、停利 2.5／3.0／3.5%，沒碰到就 13:25 平倉｜每筆扣成本 0.25%｜台指期用日盤 5 分 K（08:45–13:45）</div>
<div class="box"><b>重點</b><ol>
<li><b>今天（12/16）是標準的破底翻</b>：台指日盤開 {x16.O:.0f}、{x16.t_lo} 殺到 {x16.L:.0f}（−{x16.dn:.1f}%），之後一路拉到收 {x16.C:.0f}（收−開 +{x16.oc:.1f}%）。推13a 在 154 檔亮了 {s16['筆']} 顆，<b>勝率只有 {f(s16['勝率'],0)}%、停損 {f(s16['停損'],0)}%、每筆 {f(s16['平均'])}%</b>。不是燈壞掉，是整個盤往上，空什麼都被拉。</li>
<li><b>適合用：趨勢空（一路殺）</b>。11 天、{sp['筆']} 筆，勝率 {f(sp['勝率'],0)}%、每筆 +{f(sp['平均'])}%、獲利因子 {f(sp['PF'])}，11 天裡 {sp['賺天']} 天賺錢。<b>拉高回落</b>也是正的（2 天 20 筆、獲利因子約 1.5），但樣本太少。</li>
<li><b>不能用：趨勢多、破底翻</b>。台指只要當天是往上收的型態，推13a 放空每筆約 −0.6~−1.0%、獲利因子 0.13~0.38，一天都沒賺。扣掉今天，其他 3 個多方日也一樣虧（{bad['筆']} 筆、每筆 {f(bad['平均'])}%）。</li>
<li><b>影響係數</b>：以趨勢空日為基準（每筆 +0.45%），<b>破底翻日每筆少 1.28%（t=−5.1）、趨勢多日少 1.13%（t=−4.6）</b>，拉高回落差不多（+0.08，不顯著）。也就是同一個燈，碰到多方日會從賺 0.45% 變成賠 0.7~0.8%。換個說法：燈亮後到收盤台指每多漲 1%，每筆放空少賺約 0.3%。</li>
<li><b>停利 3.5% 在趨勢空日最好</b>（每筆 2.5%：+{f(sp25['平均'])}、3.0%：+{f(sp['平均'])}、3.5%：+{f(sp35['平均'])}；獲利因子 {f(sp25['PF'])}→{f(sp['PF'])}→{f(sp35['PF'])}），但最大回撤也較大。多方日停利放多少都沒差，因為 8~9 成先打到停損。</li>
<li><b>問題是 SOP 要收盤才知道</b>。盤中能用的近似：<b>台指離今日低點已反彈 ≥1.5% 就不要再空</b>。這條規則在今天可以擋掉 {int(rule[T.d=='20261216'].sum())} 顆燈（大約 10:05 以後），其他日子幾乎沒影響、甚至略好（見第 4 節）。但今天 09:50 低點前的燈一樣是虧的，這條只能少虧，不能變賺。</li>
</ol></div>
<h2>0. 四種 SOP 怎麼分（程式和之前的對話裡找不到你的四種 SOP 定義，先用這個；如果你的 SOP 不一樣，給我定義我重跑）</h2>
<table><tr><th>SOP</th><th>白話</th></tr>
<tr><td class=l>趨勢空</td><td class=l>日盤先出高點、後出低點，開盤後往上拉不到 0.5%（或不到全日振幅 30%）就一路往下＝一路殺。</td></tr>
<tr><td class=l>拉高回落</td><td class=l>先出高點後出低點，但開盤後先拉 ≥0.5% 且占全日振幅 ≥30%，再殺下來＝假突破、開高走低。</td></tr>
<tr><td class=l>趨勢多</td><td class=l>先出低點、後出高點，開盤後往下殺不到 0.5%（或不到振幅 30%）就一路往上＝一路拉。</td></tr>
<tr><td class=l>破底翻</td><td class=l>先出低點後出高點，開盤後先殺 ≥0.5% 且占振幅 ≥30%，再拉上去＝今天這種。</td></tr>
<tr><td class=l>跳空版（附表）</td><td class=l>開高／開低（開盤 vs 昨日日盤收）× 走高／走低（收 vs 開），另一種常見的四分法。</td></tr></table>
<h2 class="pb">1. 各 SOP 成績（全部燈；停損 1%）</h2>
{T1}
<p class="small">橘底＝適合用。最大回撤＝依時間順序把每筆 % 加起來，從高點往下掉最多多少（%，每筆一樣大）。今天 761 筆占破底翻幾乎全部，所以下面另外列「不含 12/16」和「每檔每天只做第一顆燈」。</p>
<h3>不含 12/16（停利 3%）</h3>{T1b}
<h3>每檔每天只做第一顆燈（停利 3%）</h3>{T1c}
<h3>跳空版四分法（停利 3%）</h3>{T2}
<p class="small">跳空版一樣：收盤走低的兩種（開低走低、開高走低）賺，走高的兩種虧。決定好壞的是「當天收盤往哪走」，不是開高或開低。</p>
<h2 class="pb">2. 每天明細（停利 3%）</h2>
{T3}
<p class="small">橘底＝多方日（趨勢多、破底翻），4 天全虧。11/02 破底翻只有 5 檔，第一顆燈還小賺，因為那天拉得小（收−開 +0.57%）。</p>
<h2>3. 影響係數（每筆淨損益 % 對 SOP／台指漲跌做迴歸，標準誤用「同一天」叢集，每天權重相同）</h2>
{T4}
<p class="small">t 的絕對值 &gt;2 大致算顯著。R² 不高是正常的：同一天裡每檔股票各走各的，SOP 只決定「整體偏多或偏空」，但這個偏移量（約 1.1~1.3%）比策略本身每筆的優勢（+0.45%）還大，所以會整個翻成虧。</p>
<h2 class="pb">4. 盤中能用的濾網：燈亮時台指離今日低點多遠（停利 3%）</h2>
{T5}
{T6}
<p class="small">「離低」＝燈亮當下台指期價格比今日日盤到當下的最低點高幾 %。不含今天時，離低 1.2~2% 反而是好的（拉高回落日的反彈高點）；≥2% 兩段都差。取 1.5% 當停空線是折衷。</p>
<div class="warn"><b>怎麼用</b>：開盤先照做推13a 放空；盤中看台指期，<b>離今日低點反彈 ≥1.5%（今天大約 35,340 以上）就停止新空單</b>，已經在場內的照停損走。如果盤前就有理由認為是多方日（夜盤／美股大漲、昨天大跌後開低），推13a 部位減半或不做。停利用 3%～3.5%。<br>
<b>限制</b>：17 天裡 11 天是趨勢空（11、12 月本來就是跌勢），多方日只有 4 天、拉高回落 2 天，<b>趨勢多／拉高回落的數字只能看方向</b>；今天一天就占 6 成的燈。損益用 5 秒格最後成交價進場、沒算滑價；同一檔一天可能連空好幾筆（另有只做第一顆燈的版本）。SOP 分類是收盤後才知道的，實盤只能用第 4 節的近似。</div>
</body></html>"""
open(os.path.join(HERE, "report.html"), "w", encoding="utf-8").write(H)
out = os.path.abspath(os.path.join(HERE, "..", "推13a放空_台指期SOP回測_20261216.pdf"))
chrome = next(p for p in [r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"] if os.path.exists(p))
subprocess.run([chrome, "--headless", "--disable-gpu", "--allow-file-access-from-files", "--no-pdf-header-footer", f"--print-to-pdf={out}",
                "file:///" + os.path.join(HERE, "report.html").replace("\\", "/")], check=True, capture_output=True)
print(out, os.path.getsize(out))
