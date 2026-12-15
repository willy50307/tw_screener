"""前五名 ＋ 推10／平衡・推比寬／推15／推19 加比 → analysis/當沖神器_竭盡模式加比_20261215.pdf"""
import os, json, subprocess, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
P = pd.read_csv(os.path.join(OUT, "modes_o.csv"), index_col=0)
L = pd.read_pickle(os.path.join(HERE, "cache", "lamp_out.pkl")); L = L[(L.side == "o") & (L.kind == "exh")]
T = pd.read_pickle(os.path.join(HERE, "cache", "tops.pkl")); T = T[T.side == "o"]
TIPS = json.load(open(os.path.join(HERE, "cache", "tips.json"), encoding="utf-8"))
M = ["p28", "p03", "p13", "p09", "p25", "p10", "balpw", "p15", "p19"]; T5 = M[:5]
v = L[L.seg == "驗證"]; nt = (T.seg == "驗證").sum()
caught = {m: set(map(tuple, v[(v["mode"] == m) & v.top][["key", "top_id"]].values)) for m in M}
u5 = set().union(*[caught[m] for m in T5])
def near(a, b, w=120):
    A = v[v["mode"] == a]; g = v[v["mode"] == b].groupby("key").t.apply(np.array)
    return np.mean([(k in g and (abs(g[k] - t) <= w).any()) for k, t in zip(A.key, A.t)]) * 100
X = []
for m in M:
    x = v[v["mode"] == m]; it = x[x.top]
    X.append(dict(mode=m, name=TIPS[m]["name"], lead=((it.t - it.top_id) / 60).median(), early=(x.tmin < 60).mean() * 100,
                  r5=x.r5.mean(), r30=x.r30.mean(), dtop=x.dtop.mean() * 100, extra=len(caught[m] - u5),
                  add=len(u5 | caught[m]) / nt * 100 if m not in T5 else np.nan, ov9=near(m, "p09")))
X = pd.DataFrame(X).set_index("mode"); Q = P.loc[M].join(X.drop(columns="name"))
Q["rk_v"] = Q.rk_v.astype(int).astype(str); Q["rk_t"] = Q.rk_t.astype(int).astype(str)
Q["grp"] = ["前五名"] * 5 + ["加比"] * 4


def fmt(x, d=1):
    if isinstance(x, str): return x
    if x is None or not np.isfinite(x): return "–"
    return f"{int(x):,}" if float(x).is_integer() and abs(x) >= 10 else f"{x:.{d}f}"
def tbl(cols, heads, dd={}):
    h = "<table><tr>" + "".join(f"<th>{x}</th>" for x in heads) + "</tr>"
    for m, r in Q.iterrows():
        h += f'<tr{" class=hl" if r.grp == "加比" else ""}>' + "".join(f'<td{" class=l" if i == 0 else ""}>{fmt(r[c], dd.get(c, 1))}</td>' for i, c in enumerate(cols)) + "</tr>"
    return h + "</table>"
A = tbl(["name", "rk_v", "n_驗證", "perday_驗證", "top_驗證", "catch_驗證", "dtop", "gap_驗證", "r5", "r15x_驗證", "r30", "win_驗證", "wash_驗證", "cont_驗證"],
        ["模式", "總排名", "顆數", "每檔每天", "在頂%", "抓頂%", "在日頂%", "離頂%", "5分跌", "15分跌 扣基準", "30分跌", "勝率%", "被洗%", "再創高%"],
        {"perday_驗證": 2, "gap_驗證": 2, "r5": 2, "r15x_驗證": 2, "r30": 2})
Bt = tbl(["name", "top_調參", "top_驗證1209-11", "top_驗證1215", "top_驗證", "win_調參", "win_驗證", "rk_t", "rk_v"],
         ["模式", "調參 在頂%", "驗證 12/09~11 在頂%", "驗證 12/15 在頂%", "驗證合計 在頂%", "調參 勝率%", "驗證 勝率%", "調參排名", "驗證排名"])
Ct = tbl(["name", "lead", "early", "ov9", "extra", "add"],
         ["模式", "在頂的燈 比頂晚幾分（中位）", "10點前亮%", "跟推09 2分內一起亮%", "前五名都沒抓到、它抓到的頂", "加進前五名後 合計抓頂%"], {"lead": 2})
u5p = len(u5) / nt * 100
q = lambda m, c: Q.loc[m, c]
CSS = """@page { size: A4 landscape; margin: 11mm; } body { font-family:"Microsoft JhengHei",sans-serif; color:#191919; font-size:10pt; line-height:1.55; }
h1 { font-size:16pt; margin:0 0 4px; } h2 { font-size:12.5pt; border-bottom:2px solid #257de0; padding-bottom:2px; margin-top:14px; } .sub { color:#666; font-size:9pt; }
.box { background:#f3f7fd; border-left:4px solid #257de0; padding:6px 12px; margin:8px 0; } .warn { background:#fff6ee; border-left:4px solid #f47230; padding:6px 12px; margin:8px 0; }
table { border-collapse:collapse; margin:4px 0; font-size:8.3pt; width:100%; } th,td { border:1px solid #ddd; padding:1px 4px; text-align:center; } th { background:#f4f4f4; }
td.l { text-align:left; } tr.hl td { background:#fff3e6; } .pb { page-break-before:always; } li { margin:2px 0; } .small { font-size:8.4pt; color:#555; }"""
H = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>
<h1>竭盡模式加比：前五名 vs 推10、平衡・推比寬、推15、推19（買盤竭盡）</h1>
<div class="sub">2026-12-15｜接續《當沖神器_竭盡模式總比較_20261215.pdf》，同一批錄影、同一套評分、同一個排名法｜驗證段 245 檔日為主（模式都沒看過），調參段 99 檔日對照｜只回測，沒改程式｜橘底 = 這次加比的四個</div>
<div class="box"><b>重點</b><ol>
<li><b>推10、推15 是「前五名的近親」</b>：一樣是轉弱後回落確認，所以準度只比推09 低 2~3 個百分點（在頂 {q('p10','top_驗證'):.0f}%／{q('p15','top_驗證'):.0f}%），但燈多 3 成（每檔每天 {q('p10','perday_驗證'):.2f}／{q('p15','perday_驗證'):.2f} 顆），抓頂最多（{q('p10','catch_驗證'):.0f}%／{q('p15','catch_驗證'):.0f}%）。總排名第 {q('p10','rk_v')}、{q('p15','rk_v')}。</li>
<li><b>推15 跟推09 幾乎重複</b>：推15 的燈有 {q('p15','ov9'):.0f}% 在推09 前後 2 分鐘內一起亮，前五名都沒抓到、它多抓到的頂只有 {int(q('p15','extra'))} 個；再創高 {q('p15','cont_驗證'):.0f}% 是九個裡最高。已經用推09 就不用再加推15。</li>
<li><b>推10 比推15 有用</b>：跟推09 只有 {q('p10','ov9'):.0f}% 重疊，多抓到 {int(q('p10','extra'))} 個前五名沒抓到的頂；調參段排名第 {q('p10','rk_t')}，兩段都穩。缺點是 15 分跌扣基準只有 +{q('p10','r15x_驗證'):.2f}%（前五名 +0.72~1.12%）。</li>
<li><b>平衡・推比寬、推19 是「不等確認、直接亮」</b>：在頂的燈中位數就亮在頂的那一分鐘（比頂晚 {q('p19','lead'):.2f} 分，確認型要晚 0.5~0.8 分），而且一半以上亮在 10 點後；但沒有確認，在頂只剩 {q('balpw','top_驗證'):.0f}%／{q('p19','top_驗證'):.0f}%，被洗 {q('balpw','wash_驗證'):.0f}~{q('p19','wash_驗證'):.0f}%，15 分跌扣基準只有 +{q('balpw','r15x_驗證'):.2f}／+{q('p19','r15x_驗證'):.2f}%。總排名第 {q('balpw','rk_v')}、{q('p19','rk_v')}（共 46 個）。</li>
<li><b>推19 是最好的「補漏提醒」</b>：前五名合起來抓到 {u5p:.0f}% 的頂，加上推19 變 {q('p19','add'):.0f}%（多 {int(q('p19','extra'))} 個頂），比加推10（{q('p10','add'):.0f}%）、平衡・推比寬（{q('balpw','add'):.0f}%）、推15（{q('p15','add'):.0f}%）都多，因為它跟推09 只有 {q('p19','ov9'):.0f}% 重疊。代價是每檔每天 {q('p19','perday_驗證'):.2f} 顆，6 成不是頂。</li>
<li><b>平衡・推比寬從調參段掉最多</b>（在頂 {q('balpw','top_調參'):.0f}% → {q('balpw','top_驗證'):.0f}%），12/09~11 只有 {q('balpw','top_驗證1209-11'):.0f}%，不建議單獨用。</li>
</ol></div>
<h2>1. 驗證段成績</h2>
{A}
<p class="small">5分跌、30分跌是原始平均（驗證段亂猜 5/15/30 分是 +0.06／+0.16／+0.22%）；15 分跌已扣亂猜。總排名 = 46 個顆數 ≥60 的模式裡，在頂、勝率、15 分跌、被洗四個名次平均。</p>
<h2>2. 調參段 vs 驗證段（穩不穩）</h2>
{Bt}
<h2 class="pb">3. 亮的時機、跟前五名重不重複</h2>
{Ct}
<p class="small">「比頂晚幾分」只看在頂的燈：0 = 亮在頂那一刻，正 = 頂之後。前五名合計抓到 {u5p:.0f}% 的真拉升頂（驗證段 486 個）。</p>
<h2>4. 各自的優缺點和用途</h2>
<table><tr><th>模式</th><th>怎麼亮</th><th>優點</th><th>缺點</th><th>適合</th></tr>
<tr class=hl><td class=l>推10 平衡・背離嚴選＋確認</td><td class=l>背離嚴選（波段≥2.5%、效率≤0.7、這推沒比上一推遠）或雙頂先上膛／轉弱，之後回落 0.6% 才亮</td><td class=l>抓頂 {q('p10','catch_驗證'):.0f}% 九個裡最多；兩段都穩（調參 {q('p10','top_調參'):.0f}% → 驗證 {q('p10','top_驗證'):.0f}%）；跟推09 重疊少，能補到別的頂</td><td class=l>亮完跌得比前五名少（15 分扣基準 +{q('p10','r15x_驗證'):.2f}%）；離頂 {q('p10','gap_驗證'):.2f}%</td><td class=l><b>提醒用</b>，可以跟推09 二選一或一起開</td></tr>
<tr class=hl><td class=l>推15 平衡・評分＋確認</td><td class=l>評分前 10% 的燈或轉弱，之後回落確認</td><td class=l>抓頂 {q('p15','catch_驗證'):.0f}%、每天 {q('p15','perday_驗證'):.2f} 顆、7 成 10 點前亮</td><td class=l>{q('p15','ov9'):.0f}% 跟推09 一起亮，幾乎是推09 的加量版；再創高 {q('p15','cont_驗證'):.0f}% 最高</td><td class=l><b>提醒用</b>；有推09 就不需要</td></tr>
<tr class=hl><td class=l>推19 平衡・背離或高潮</td><td class=l>背離或高潮推（波段≥3.5%、這推≥2% 且最大推）直接亮，不等確認</td><td class=l>最早（亮在頂那一刻）；補漏最多，加進前五名合計抓頂 {u5p:.0f}% → {q('p19','add'):.0f}%</td><td class=l>在頂 {q('p19','top_驗證'):.0f}%、被洗 {q('p19','wash_驗證'):.0f}%；每天 {q('p19','perday_驗證'):.2f} 顆；兩段排名都在後段</td><td class=l><b>提醒用</b>（「可能到頂了，盯一下」），不要直接進場</td></tr>
<tr class=hl><td class=l>平衡・推比寬</td><td class=l>一段拉升裡第≥2推、量大但效率變差（不看有沒有比上一推遠）直接亮</td><td class=l>亮在頂那一刻；跟推09 重疊只有 {q('balpw','ov9'):.0f}%</td><td class=l>在頂 {q('balpw','top_驗證'):.0f}%、15 分跌扣基準 +{q('balpw','r15x_驗證'):.2f}%（九個最低）；調參段→驗證段掉最多</td><td class=l>都不建議；要「早」的提醒選推19</td></tr>
</table>
<div class="warn"><b>怎麼搭</b>：進場用前五名（推28／推03／推13／推25，選一兩個）；提醒用推09 或推10（擇一），想要更早、少漏就再加推19，但推19 亮了要等確認型（推09／推13）跟上再進場。賣盤竭盡這四個跟各自的基底一樣（平衡・分級那一組），在底 21%、勝率 30%，跟總比較的結論一樣偏弱。<br>
限制同總比較：驗證段大多是 12/15 一天（偏弱，所以 15 分跌看扣基準）；12/09~11 每個模式只有 8~52 顆。</div>
</body></html>"""
open(os.path.join(HERE, "report_extra.html"), "w", encoding="utf-8").write(H)
out = os.path.abspath(os.path.join(HERE, "..", "當沖神器_竭盡模式加比_20261215.pdf"))
chrome = next(p for p in [r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"] if os.path.exists(p))
subprocess.run([chrome, "--headless", "--disable-gpu", "--allow-file-access-from-files", "--no-pdf-header-footer", f"--print-to-pdf={out}",
                "file:///" + os.path.join(HERE, "report_extra.html").replace("\\", "/")], check=True, capture_output=True)
print(out, os.path.getsize(out)); print(Q[["name", "lead", "early", "ov9", "extra", "add"]].round(1).to_string())
