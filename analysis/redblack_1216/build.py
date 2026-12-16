"""台指收紅 vs 收黑、盤中怎麼判斷做不做 → analysis/推13a放空_台指收紅收黑與盤中判斷_20261217.pdf"""
import os, sys, subprocess, numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
sys.stdout.reconfigure(encoding="utf-8")
plt.rcParams["font.family"] = "Microsoft JhengHei"; plt.rcParams["axes.unicode_minus"] = False
HERE = os.path.dirname(os.path.abspath(__file__))
CSS = open(os.path.join(HERE, "..", "exh_cmp", "build_extra.py"), encoding="utf-8").read().split('CSS = """')[1].split('"""')[0]
T = pd.read_pickle(os.path.join(HERE, "cache", "trades.pkl")).sort_values("t")
R9 = pd.read_pickle(os.path.join(HERE, "cache", "daycut.pkl"))
PO = ["自選池 11–12月", "強勢股池 9–10月", "強勢股池 5月"]
T["p"] = np.where(T.d >= "20261025", PO[0], np.where(T.d < "20260601", PO[2], PO[1]))
T["red"] = np.where(T.oc > 0, "收紅", "收黑")
f = lambda x, d=2: "–" if x is None or not np.isfinite(x) else f"{x:.{d}f}"
md = lambda d: f"{int(d[4:6])}/{int(d[6:])}"
def tab(head, rows, hl=(), bad=()):
    h = "<table><tr>" + "".join(f"<th>{x}</th>" for x in head) + "</tr>"
    for i, r in enumerate(rows):
        c = " class=hl" if i in hl else (' style="background:#fde2e2"' if i in bad else "")
        h += f"<tr{c}>" + "".join(f'<td{" class=l" if j == 0 else ""}>{x}</td>' for j, x in enumerate(r)) + "</tr>"
    return h + "</table>"
def st(g, tp=3.0):
    x = g[f"net{tp}"].values
    if not len(x): return None
    dm = g.groupby("d")[f"net{tp}"].mean(); w, l = x[x > 0].sum(), -x[x < 0].sum()
    return dict(天=g.d.nunique(), 賺天=int((dm > 0).sum()), 燈=len(x), 勝率=(x > 0).mean() * 100, 平均=x.mean(), PF=w / l if l else np.inf, 停利=(g[f"how{tp}"] == "停利").mean() * 100)
cell = lambda g: (lambda s: "–" if s is None else f"{s['燈']}／{f(s['勝率'],0)}%／{f(s['平均'])}")(st(g) if len(g) else None)
# 1 收紅收黑
rows, hl, bad = [], [], []
for p in PO:
    for rd in ["收紅", "收黑"]:
        for tp in (2.5, 3.0, 3.5):
            s = st(T[(T.p == p) & (T.red == rd)], tp)
            rows.append([f"{p}　台指{rd}（停利{tp}%）", s["天"], f"{s['賺天']}/{s['天']}", s["燈"], f(s["勝率"], 0), f(s["平均"]), f(s["PF"]), f(s["停利"], 0)])
            (hl if s["平均"] > 0 else bad if s["平均"] < -0.7 else []).append(len(rows) - 1)
T1 = tab(["分組", "天", "每天平均賺的天", "燈", "勝率%", "每筆%", "獲利因子", "停利%"], rows, hl, bad)
T["ocb"] = pd.cut(T.oc, [-9, -2, -1, -0.3, 0, 0.3, 1, 2, 9])
rows = []
for q, g in T.groupby("ocb", observed=True):
    rows.append([f"{q.left:+.1f} ~ {q.right:+.1f}%"] + [cell(g[g.p == p]) for p in PO])
T1b = tab(["台指日盤 收−開", *PO], rows)
# 圖：每天平均 vs 台指收−開
dd = T.groupby("d").agg(oc=("oc", "first"), m=("net3.0", "mean"), n=("net3.0", "size"), p=("p", "first"))
fig, ax = plt.subplots(figsize=(10, 3.6))
for p, c in zip(PO, ["#d03b3b", "#257de0", "#8fb8ec"]):
    x = dd[dd.p == p]; ax.scatter(x.oc, x.m, s=np.clip(x.n, 10, 300) / 2, color=c, alpha=.75, label=p)
for d, r in dd[dd.p == PO[0]].iterrows(): ax.annotate(md(d), (r.oc, r.m), fontsize=7, xytext=(3, 3), textcoords="offset points")
ax.axhline(0, color="#999", lw=.8); ax.axvline(0, color="#999", lw=.8); ax.set_xlabel("台指期日盤 收−開 %"); ax.set_ylabel("當天推13a 每筆平均 %"); ax.legend(fontsize=8); ax.grid(alpha=.3)
plt.tight_layout(); plt.savefig(os.path.join(HERE, "fig", "day_scatter.png"), dpi=130); plt.close()
# 2 收紅日：哪種股票空得到（漲幅區間）
R = T[T.red == "收紅"].copy()
R["cb"] = pd.cut(R.chg, [-11, -3, -1, 1, 3, 5, 7, 8.5, 9.3, 11])
rows, hl = [], []
for q, g in R.groupby("cb", observed=True):
    rows.append([f"{q.left:+.1f} ~ {q.right:+.1f}%"] + [cell(g[g.p == p]) for p in PO])
T2 = tab(["燈亮時個股漲幅（收紅日）", *PO], rows, (7, 8))
def qrow(c, nm):
    out = []
    for p in PO:
        g = R[R.p == p].copy(); g["q"] = pd.qcut(g[c], 4, labels=False, duplicates="drop")
        out.append(" ｜ ".join(f(g[g.q == i]["net3.0"].mean()) for i in range(4)))
    return [nm] + out
T2b = tab(["特徵（收紅日，四分位 低→高 的每筆%）", *PO], [qrow("chg", "燈亮時漲幅"), qrow("pos_open", "比自己開盤"), qrow("obr", "今日外盤比"), qrow("gapO", "開盤跳空"),
                                                         qrow("vwap_dev", "離今日均價"), qrow("from_hi", "離今日最高")])
# 收紅日 停利股清單（自選池全部 + 強勢池每天前幾）
W = R[R["how3.0"] == "停利"]
rows = []
for _, r in W[W.p == PO[0]].iterrows():
    rows.append([f"{r['name']}({r.code})", md(r.d), r.hm, f(r.chg), f(r.pos_open), f(r.obr, 0), f(r.vwap_dev), f(r.get('tx_vs_open', np.nan)), f(r["net3.0"])])
T2c = tab(["股票", "日", "燈亮", "漲幅%", "比開盤%", "外盤比%", "離均價%", "台指vs開盤%", "淨%"], rows)
cnt = R.groupby(["p", "d"]).apply(lambda g: pd.Series(dict(檔=g.key.nunique(), 燈=len(g), 停利燈=(g["how3.0"] == "停利").sum(), 停利檔=g[g["how3.0"] == "停利"].key.nunique()))).reset_index()
rows = [[md(r.d), r.p, f(T[T.d == r.d].oc.iloc[0]), r.檔, r.燈, r.停利燈, r.停利檔] for _, r in cnt.sort_values("d").iterrows()]
T2d = tab(["收紅日", "池", "台指收−開%", "有燈檔數", "燈", "停利燈", "停利檔數"], rows)
# 3 盤中量化（有台指 5 分 K 的天：9/18 起）
X = T[T.tx_er.notna()].copy(); P2 = PO[:2]
ORD = ["開高SOPX", "開高SOP1", "開高SOP2", "無跳空", "開低SOPX", "開低SOP1", "開低SOP2"]
DESC = {"開高SOPX": "開高、一直沒跌破開盤", "開高SOP1": "開高、跌破開盤", "開高SOP2": "開高、跌破後又站回", "無跳空": "平開（±0.3%內）",
        "開低SOPX": "開低、一直沒站上開盤", "開低SOP1": "開低、站上開盤", "開低SOP2": "開低、站上後又跌回"}
base = {p: X[X.p == p]["net3.0"].mean() for p in P2}
rows, hl, bad = [], [], []
for s in ORD:
    g = X[X.sop_now == s]; gx = g[g.d != "20261216"]
    a, b = g[g.p == P2[0]], gx[gx.p == P2[0]]; c = g[g.p == P2[1]]
    rel = c["net3.0"].mean() - base[P2[1]] if len(c) else np.nan
    rows.append([f"{s}　{DESC[s]}", cell(a), cell(b), cell(c), f(rel)])
    if s in ("開高SOP1", "開低SOPX", "無跳空"): hl.append(len(rows) - 1)
    if s in ("開高SOPX", "開低SOP2", "開低SOP1"): bad.append(len(rows) - 1)
T3 = tab(["燈亮當下台指 SOP 狀態", "自選池", "自選池（不含 12/16）", "強勢股池 9–10月", "強勢股池 比池平均"], rows, hl, bad)
X["vo"] = np.where(X.tx_vs_open > 0.1, "台指在開盤上", np.where(X.tx_vs_open < -0.1, "台指在開盤下", "開盤附近"))
X["shape"] = np.where(X.tx_er >= 0.5, "單邊", "來回")
G = X[X.tx_gap >= 0.3]; rows = []
for vo in ["台指在開盤上", "開盤附近", "台指在開盤下"]:
    for sh in ["單邊", "來回"]:
        g = G[(G.vo == vo) & (G["shape"] == sh)]
        if not len(g): continue
        c = g[g.p == P2[1]]
        rows.append([f"開高日：{vo}・{sh}", cell(g[g.p == P2[0]]), cell(c), f(c["net3.0"].mean() - base[P2[1]]) if len(c) else "–"])
T3b = tab(["開高日拆開看", "自選池", "強勢股池 9–10月", "強勢股池 比池平均"], rows, (5,), (0,))
X["fl"] = pd.cut(X.tx_from_lo, [-1, 0.3, 0.7, 1.2, 2, 9]); rows = []
for q, g in X.groupby("fl", observed=True):
    rows.append([f"{q.left:.1f} ~ {q.right:.1f}%", cell(g[g.p == P2[0]]), cell(g[(g.p == P2[0]) & (g.d != "20261216")]), cell(g[g.p == P2[1]])])
T3c = tab(["台指離今日低點", "自選池", "自選池（不含 12/16）", "強勢股池 9–10月"], rows, (), (4,))
rows = []
for cut in (930, 1000):
    x = R9[R9.cut == cut]
    for s in ORD:
        y = x[x.state == s]
        if not len(y): continue
        rr = [f"{cut // 100}:{cut % 100:02d} 判斷：{s}"]
        for p in ["自選11-12", "強勢池9-10"]:
            z = y[y.p == p]; rr.append("–" if not len(z) else f"{len(z)} 天／賺 {(z.m > 0).sum()} 天／日均 {f(z.m.mean())}")
        rows.append(rr)
T3d = tab(["固定時間判斷 SOP，之後的燈", "自選池", "強勢股池 9–10月"], rows)
H = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>
<h1>推13a 放空：台指收紅 vs 收黑，盤中怎麼判斷今天做不做</h1>
<div class="sub">2026/12/17 ｜ 錄影 52 天、6,333 顆推13a 燈（自選池 11–12月 17 天＋朋友永豐歷史明細 35 天）｜ 停損 1%、停利 3%（另列 2.5／3.5%），13:25 平倉，成本 0.25%，燈後 5 秒進場，13:00 後不做</div>
<div class="warn"><b>先講資料的限制</b>：朋友的歷史明細（5月、9–10月）幾乎都是<b>當天漲幅排行的強勢股</b>，收盤漲幅中位數 +9.8%、6～7 成收漲停（是收盤後才挑出來的名單）。空這種股票不管大盤怎樣都虧，所以<b>這 35 天只能拿來比「哪種盤比較不虧」</b>，不能拿來證明「能賺」。真正能看賺賠的是你自己的自選池（11–12月，17 天），但收紅日只有 4 天。</div>
<div class="box"><b>結論</b><ol>
<li><b>台指收紅 vs 收黑差很多</b>：自選池收黑日每筆 <b>{f(st(T[(T.p==PO[0])&(T.red=='收黑')])['平均'])}%</b>（14 天賺 11 天），收紅日 <b>{f(st(T[(T.p==PO[0])&(T.red=='收紅')])['平均'])}%</b>（4 天全虧）。強勢股池也是收紅比收黑多虧 0.2% 左右。</li>
<li><b>收紅日也有股票空得到，但不是隨便挑</b>：收紅日三個池子都一樣，<b>越強的股票越好空</b>——燈亮時漲幅越大、離自己開盤越高、外盤比越高、開盤跳空越高的，每筆虧得越少；空「當天轉弱、已經在跌」的股票最慘。強勢股池裡<b>燈亮時漲 +8.5% 以上（接近漲停）</b>那一格每筆 +0.3～+1.0%，是唯一能賺的地方（要注意漲停鎖住買不回來的風險）。</li>
<li><b>盤中判斷（兩個池子方向一致的部分）</b>：
<br>✗ <b>開高、而且台指一直站在開盤價上（開高 SOPX）</b>：兩個池都偏差，不要空。
<br>✗ <b>台指離今日低點已經拉了 2% 以上</b>：自選池每筆 −0.95%，正在急拉，不要空。
<br>✗ <b>開低後站上開盤又跌回（開低 SOP2）</b>：兩池都最差。開低站上開盤（開低 SOP1）在自選池很差，但主要是 12/16 那天，強勢股池普通。
<br>✓ <b>開高、但跌破開盤價（開高 SOP1）</b>：強勢股池裡是各狀態中最不虧的，自選池 +0.28%。<b>這就是你說的「開高但來來回回、多空交戰」</b>：開高日拆開看，「台指在開盤下＋來回」最好，「台指在開盤上＋單邊往上」最差。
<br>✓ <b>開低一直站不上開盤（開低 SOPX）、平開</b>：自選池賺（強勢股池相對偏差，樣本只有 4 天，方向還不確定）。</li>
<li><b>建議的盤中 SOP（試用版）</b>：①台指開高後，<b>等台指跌破開盤價</b>才開始找空單；一直站在開盤上就不空。②台指離今日低點拉超過 2% 就停手。③只空當天還強的股票：燈亮時漲幅高、站在自己開盤上、外盤比 ≥ 48%（第一份 PDF 的 A+B+C）。④同一檔停損一次就不再空。</li>
</ol></div>
<h2>1. 台指收紅 vs 收黑</h2>{T1}
<h3>依台指收−開幅度（每格＝燈／勝率／每筆%）</h3>{T1b}
<img src="fig/day_scatter.png" style="width:85%">
<p class="small">每個點是一天，點越大燈越多。紅點是自選池，藍點是強勢股池（整體偏虧是選股偏差，不是策略本身）。</p>
<h2 class="pb">2. 收紅日：哪種股票空得到</h2>{T2}
<h3>收紅日特徵四分位（每筆%，由低到高四組）</h3>{T2b}
<p class="small">三個池子都是越右邊（越強）虧越少。</p>
<h3>每個收紅日有幾檔停利</h3>{T2d}
<h3>自選池收紅日停利的燈</h3>{T2c}
<h2 class="pb">3. 盤中量化：燈亮當下台指的 SOP 狀態（每格＝燈／勝率／每筆%）</h2>{T3}
<p class="small">SOP 定義同 Acer2266 跳空 SOP：跳空基準＝前一天日盤收，|跳空| ≥ 0.3%，越過開盤＝5 分 K 收盤離開盤 ≥ 0.1%。「強勢股池 比池平均」＝這個狀態比強勢股池整體平均好多少（正的＝相對好）。</p>
<h3>開高日拆開看：台指在開盤上/下 × 走勢單邊/來回</h3>{T3b}
<p class="small">單邊＝從開盤到現在的淨漲跌 ÷ 每根 5 分 K 漲跌絕對值加總 ≥ 0.5（走得很直）；小於 0.5 算來回。</p>
<h3>台指離今日低點多遠</h3>{T3c}
<h3>固定時間（09:30、10:00）判斷 SOP，之後的燈</h3>{T3d}
<div class="warn"><b>還需要的資料</b>：要驗證「開高跌破開盤就能空」，需要更多「你自選池」的開高日。現在每天 13:35 自動補抓 187 檔會一直累積；朋友的歷史明細如果有<b>不是只挑漲幅排行</b>的股票（例如 0050 成分股或固定清單），可以補進來把強勢股偏差拿掉。</div>
</body></html>"""
open(os.path.join(HERE, "report.html"), "w", encoding="utf-8").write(H)
out = os.path.abspath(os.path.join(HERE, "..", "推13a放空_台指收紅收黑與盤中判斷_20261217.pdf"))
chrome = next(p for p in [r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"] if os.path.exists(p))
subprocess.run([chrome, "--headless", "--disable-gpu", "--allow-file-access-from-files", "--no-pdf-header-footer", f"--print-to-pdf={out}",
                "file:///" + os.path.join(HERE, "report.html").replace("\\", "/")], check=True, capture_output=True)
print(out, os.path.getsize(out))
