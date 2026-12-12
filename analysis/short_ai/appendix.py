"""附錄：把所有回測輸出轉成表格（line() 格式自動轉表，其他格式用等寬文字原樣呈現）"""
import re, html as H, pandas as pd, numpy as np
from common import BASE
import os

PAT = re.compile(r"^(?P<name>.*?)\s*n=\s*(?P<n>\d+) 勝率\s*(?P<win>[\d.]+)% 均(?P<avg>[+-]?[\d.]+|nan)% RR(?P<rr>[\d.]+|nan) PF(?P<pf>[\d.]+|nan) 超額(?P<ex>[+-]?[\d.]+|nan) "
                 r"\| 日:(?P<days>\d+)天 日勝(?P<dwin>\d+)% 日均(?P<davg>[+-]?[\d.]+)% 日MDD(?P<dmdd>[-\d.]+)% 連虧(?P<ml>\d+) "
                 r"\| 前(?P<n1>\d+) (?P<a1>[+-]?[\d.]+|\+?nan)/(?P<w1>[\d.]+|nan)% 後(?P<n2>\d+) (?P<a2>[+-]?[\d.]+|\+?nan)/(?P<w2>[\d.]+|nan)%(?P<rest>.*)$")
PAT_LU = re.compile(r"^(?P<ent>\S+)\s+(?P<stp>\S+)\s+(?P<ex>\S+)\s+n=\s*(?P<n>\d+) 勝(?P<win>[\d.]+)% 均(?P<avg>[+-][\d.]+)% RR(?P<rr>[\d.]+) PF(?P<pf>[\d.]+) 日MDD\s*(?P<dmdd>[-\d.]+)% 連虧\s*(?P<ml>\d+) \|\| 2~8月多頭 n(?P<n1>\d+) (?P<a1>[+-][\d.]+)%/(?P<w1>\d+)%(?: \| 9~12月空頭 n(?P<n2>\d+) (?P<a2>[+-][\d.]+)%/(?P<w2>\d+)%)?")
PAT_N0 = re.compile(r"^(?P<name>.*?):\s*n=0\s*$")

def c(v):
    try: x = float(v)
    except: return ""
    return "pos" if x > 0 else "neg" if x < 0 else ""

def fmt_table(rows, split_label, extra):
    th = ("<tr><th>條件／規則</th><th>筆數</th><th>勝率</th><th>每筆平均</th><th>RR</th><th>PF</th><th>超額</th><th>天數</th><th>日勝率</th><th>日均</th><th>日MDD</th><th>連虧</th>"
          + (f"<th>{split_label[0]}</th><th>{split_label[1]}</th>" if split_label else "") + ("<th>分期</th>" if extra else "") + "</tr>")
    body = []
    for m in rows:
        if m is None: continue
        d = m.groupdict()
        sp = ""
        if split_label:
            a1 = "—" if "nan" in d["a1"] or d["n1"] == "0" else f"{float(d['a1']):+.2f}%／{float(d['w1']):.0f}%（{d['n1']}）"
            a2 = "—" if "nan" in d["a2"] or d["n2"] == "0" else f"{float(d['a2']):+.2f}%／{float(d['w2']):.0f}%（{d['n2']}）"
            sp = f"<td class='{c(d['a1'])}'>{a1}</td><td class='{c(d['a2'])}'>{a2}</td>"
        ex = f"<td class='sm'>{H.escape(d['rest'].replace('||', '').strip())}</td>" if extra else ""
        body.append(f"<tr><td>{H.escape(d['name'].strip())}</td><td>{d['n']}</td><td>{float(d['win']):.1f}%</td><td class='{c(d['avg'])}'><b>{float(d['avg']):+.2f}%</b></td>"
                    f"<td>{d['rr']}</td><td>{d['pf']}</td><td class='{c(d['ex'])}'>{d['ex']}</td><td>{d['days']}</td><td>{d['dwin']}%</td>"
                    f"<td class='{c(d['davg'])}'>{d['davg']}%</td><td>{d['dmdd']}%</td><td>{d['ml']}</td>{sp}{ex}</tr>")
    return "<table class='ap'><thead>" + th + "</thead>" + "".join(body) + "</table>"

def render_text(path, split_label=("前段 ≤10/31", "後段 >10/31"), extra=False, skip=()):
    """line() 格式轉表；===== 開頭當小標；其他連續行放 <pre>"""
    out, rows, pre = [], [], []
    def flush():
        nonlocal rows, pre
        if rows: out.append(fmt_table(rows, split_label, extra)); rows = []
        if pre: out.append("<pre>" + H.escape("\n".join(pre)) + "</pre>"); pre = []
    for ln in open(path, encoding="utf-8", errors="replace").read().splitlines():
        if any(s in ln for s in skip) or "Warning" in ln or "warnings.warn" in ln or ln.strip().startswith(("mm =", "  mm")): continue
        if not ln.strip(): continue
        if ln.startswith("=") or ln.startswith("#"):
            flush(); out.append(f"<h4>{H.escape(ln.strip('=# ').strip())}</h4>"); continue
        m = PAT.match(ln)
        if m:
            if pre: flush()
            rows.append(m); continue
        if PAT_N0.match(ln): continue
        if rows: flush()
        pre.append(ln)
    flush()
    return "".join(out)

def render_lu(path):
    out, rows, pre = [], [], []
    th = "<thead><tr><th>進場</th><th>停損</th><th>出場</th><th>筆數</th><th>勝率</th><th>每筆平均</th><th>RR</th><th>PF</th><th>日MDD</th><th>連虧</th><th>2~8月多頭</th><th>9~12月空頭</th></tr></thead>"
    def flush():
        nonlocal rows, pre
        if rows: out.append("<table class='ap'>" + th + "".join(rows) + "</table>"); rows = []
        if pre: out.append("<pre>" + H.escape("\n".join(pre)) + "</pre>"); pre = []
    for ln in open(path, encoding="utf-8").read().splitlines():
        if not ln.strip(): continue
        if ln.startswith("===="): flush(); out.append(f"<h4>{H.escape(ln.strip('= '))}</h4>"); continue
        m = PAT_LU.match(ln)
        if m:
            if pre: flush()
            d = m.groupdict()
            p2 = f"{float(d['a2']):+.2f}%／{d['w2']}%（{d['n2']}）" if d["a2"] else "—"
            rows.append(f"<tr><td>{d['ent']}</td><td>{d['stp']}</td><td>{d['ex']}</td><td>{d['n']}</td><td>{d['win']}%</td><td class='{c(d['avg'])}'><b>{d['avg']}%</b></td>"
                        f"<td>{d['rr']}</td><td>{d['pf']}</td><td>{d['dmdd']}%</td><td>{d['ml']}</td><td class='{c(d['a1'])}'>{float(d['a1']):+.2f}%／{d['w1']}%（{d['n1']}）</td>"
                        f"<td class='{c(d['a2'])}'>{p2}</td></tr>"); continue
        if rows: flush()
        pre.append(ln)
    flush(); return "".join(out)

def render_final():
    import json
    R = json.load(open(os.path.join(BASE, "cache", "final_cards.json"), encoding="utf-8"))
    th = "<thead><tr><th>策略／條件</th><th>期間</th><th>筆數</th><th>勝率</th><th>每筆平均</th><th>平均賺</th><th>平均賠</th><th>RR</th><th>PF</th><th>日勝率</th><th>日MDD</th><th>最大連虧</th><th>最差一筆</th><th>最差一天</th></tr></thead>"
    rows = []
    for k, v in R.items():
        if "stats" not in v: continue
        for p, s in v["stats"].items():
            if not s: continue
            rows.append(f"<tr><td>{H.escape(v['name'])}</td><td>{p}</td><td>{s['n']:.0f}</td><td>{s['win']:.1f}%</td><td class='{c(s['avg'])}'><b>{s['avg']:+.2f}%</b></td>"
                        f"<td>{s['avgw']:+.2f}</td><td>{s['avgl']:+.2f}</td><td>{s['rr']:.2f}</td><td>{s['pf']:.2f}</td><td>{s['dwin']:.0f}%</td><td>{s['dmdd']:.1f}%</td>"
                        f"<td>{s['maxlose']:.0f}</td><td>{s['worst']:+.1f}%</td><td>{s.get('wday', float('nan')):+.1f}%</td></tr>")
    return "<table class='ap'>" + th + "".join(rows) + "</table>"

def render_csv(path, cols, rename, pct=("win",), signed=("avg", "ex", "avg1", "avg2", "ex1", "ex2", "mdd", "worst", "best")):
    d = pd.read_csv(path, encoding="utf-8-sig")
    cols = [x for x in cols if x in d.columns]
    th = "<thead><tr>" + "".join(f"<th>{rename.get(x, x)}</th>" for x in cols) + "</tr></thead>"
    body = []
    for _, r in d.iterrows():
        tds = []
        for x in cols:
            v = r[x]
            if isinstance(v, (float, np.floating)):
                if v != v: s = "—"
                elif x in pct: s = f"{v:.1f}%"
                elif x in signed: s = f"{v:+.2f}"
                elif x == "n" or x.startswith("n"): s = f"{v:.0f}"
                else: s = f"{v:.2f}"
                tds.append(f"<td class='{c(v) if x in signed else ''}'>{s}</td>")
            else: tds.append(f"<td>{H.escape(str(v))}</td>")
        body.append("<tr>" + "".join(tds) + "</tr>")
    return "<table class='ap'>" + th + "".join(body) + "</table>"

P = lambda f: os.path.join(BASE, f)
SECTIONS = [
    ("A", "研究期：前一天條件 × 進場規則（AI 族群、5 分K）", "scan.py；每個前日條件配 23 種盤中進場規則，研究期 8/31~12/11。「超額」＝減掉同一天同規則全股票池平均。前段 ≤10/31、後段 >10/31。",
     lambda: render_csv(P("out_scan.csv"), ["cond", "rule", "n", "win", "avg", "rr", "pf", "ex", "avg1", "avg2", "ex1", "ex2"],
                        {"cond": "前日條件", "rule": "進場規則", "n": "筆數", "win": "勝率", "avg": "每筆平均", "rr": "RR", "pf": "PF", "ex": "超額", "avg1": "前段平均", "avg2": "後段平均", "ex1": "前段超額", "ex2": "後段超額"})),
    ("B", "研究期 vs 樣本外：14 個條件 × 10 種規則", "compare.py；同一套條件在研究期（9~12 月空頭）與樣本外（2~8 月多頭）各跑一次。[研究]/[樣本外] 標在名稱後面。",
     lambda: render_text(P("out_compare.txt"), split_label=None)),
    ("C", "強勢股（HOT）＋大盤／族群開盤濾網 × 進場規則（研究期）", "strat.py；HOT＝前日 5 日漲≥20% 或跳空≥3%收黑 或摸漲停沒鎖 或紅柱縮≥40%+乖離≥10%；HOT2＝擴大版。",
     lambda: render_text(P("out_strat.txt"))),
    ("D", "日開關：前一天族群漲幅（研究期）", "daygate.py；前一天 AI 族群平均漲幅當作當天要不要空的開關。",
     lambda: render_text(P("out_rerun_daygate.txt"))),
    ("E", "日開關與 HOT 的長期樣本外（2023~2026/8，日K）", "oos_daily.py、regime.py；用日K 開盤空收盤補，看研究期找到的日開關在過去三年半是否成立。結果：大多不成立。",
     lambda: render_text(P("out_rerun_oos_daily.txt"), split_label=None) + render_text(P("out_rerun_regime.txt"), split_label=None)),
    ("F", "開盤進場方式比較（研究期）", "open_test.py；開盤空、停損 3%、第一根 5 分K 收黑才空、跌破第一根低點等。stop_rate＝被停損比例。",
     lambda: render_csv(P("out_open.csv"), ["filt", "entry", "n", "win", "avg", "rr", "pf", "ex", "avg1", "avg2", "stop_rate"],
                        {"filt": "篩選", "entry": "進場", "n": "筆數", "win": "勝率", "avg": "每筆平均", "rr": "RR", "pf": "PF", "ex": "超額", "avg1": "前段", "avg2": "後段", "stop_rate": "停損率%"})),
    ("G", "你提的條件清單：當天收黑率與開盤空（研究期）", "cond.py；blk＝隔天收黑率%、bigblk＝隔天大黑K(開→收≤-3%)率%、gapn＝隔天平均跳空%。",
     lambda: render_text(P("out_rerun_cond.txt"))),
    ("H", "單一特徵五分位（研究期）", "quint.py；把一個特徵分成五等分，看各組隔天開盤空的超額報酬（Q5＝最大的 20%），Q5edge＝Q5 的門檻值。",
     lambda: render_text(P("out_rerun_quint.txt"))),
    ("I", "大黑K 解剖（研究期）", "anatomy.py（5 分K）、m1test.py（1 分K）。",
     lambda: render_text(P("out_rerun_anatomy.txt")) + render_text(P("out_rerun_m1test.txt"))),
    ("J", "分點條件（研究期，MoneyDJ 前 15 大）", "brtest.py；隔日沖分點由資料算出（隔天反向比例≥45%、≥15 次、排除外資券商）。",
     lambda: render_text(P("out_br.txt"))),
    ("K", "前一天漲停的隔天（AI 族群、5 分K、研究期）", "lu_next.py；依隔天開盤型態分組，再測盤中進場。",
     lambda: render_text(P("out_rerun_lu_next.txt"))),
    ("L", "開低 ≤-2% 的個股：1 分K 進場 × 出場", "gapdown.py（研究期，大盤開低用加權 09:04 定義）；gapdown_px.py（兩段，大盤開低改用加權日K 開盤跳空 ≤-0.3% 的替代定義，因為沒有 2~8 月加權 1 分K）。",
     lambda: "<h4>研究期（加權 09:04 定義）</h4>" + render_text(P("out_gapdown.txt"))
             + "<h4>兩段（替代定義）：最後一欄是分期結果</h4>" + render_text(P("out_gapdown_px.txt"), split_label=None, extra=True)),
    ("M", "全市場連板：開盤空（日K，2023~2026）與第一根黑K", "limitup_trade.py、limitup_run.py。",
     lambda: render_text(P("out_rerun_limitup_trade.txt"), split_label=None) + render_text(P("out_rerun_limitup_run.txt"), split_label=None)),
    ("N", "全市場連板：1 分K 進場 × 停損 × 出場（2026/2~12）", "lu_intra.py；每列最後是 2~8 月多頭／9~12 月空頭的分期平均。",
     lambda: render_lu(P("out_lu_intra.txt"))),
    ("O", "最終策略卡的計算過程", "final.py；含各策略分期統計、拆條件、開高幅度分組。",
     lambda: render_final()),
]

def build():
    parts = []
    for k, title, desc, fn in SECTIONS:
        try: body = fn()
        except Exception as e: body = f"<p class='note'>（這份輸出讀取失敗：{H.escape(str(e))}）</p>"
        parts.append(f"<h2>附錄 {k}　{title}</h2><p class='note'>{desc}</p>{body}")
    return "".join(parts)

if __name__ == "__main__":
    s = build(); print(len(s))
