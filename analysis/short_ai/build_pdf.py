"""產生 PDF：analysis/當沖放空策略研究_20261213.pdf（HTML → Chrome headless）"""
import json, subprocess, html as H
import numpy as np, pandas as pd
from common import *
from final import card_stats

OUT_HTML = os.path.join(BASE, "report.html")
OUT_PDF = os.path.abspath(os.path.join(BASE, "..", "當沖放空策略研究_20261213.pdf"))
R = json.load(open(os.path.join(BASE, "cache", "final_cards.json"), encoding="utf-8"))
LU = json.load(open(os.path.join(BASE, "cache", "lu_daily.json"), encoding="utf-8"))
IO = json.load(open(os.path.join(BASE, "cache", "ideas_oos.json"), encoding="utf-8"))
PER_OOS, PER_RES = "樣本外(2~8月多頭)", "研究期(9~12月空頭)"

def f(v, d=2, sign=True, pct=True):
    if v is None or (isinstance(v, float) and np.isnan(v)): return "—"
    return (f"{v:+.{d}f}" if sign else f"{v:.{d}f}") + ("%" if pct else "")

def cls(v):
    return "pos" if v is not None and v == v and v > 0 else "neg" if v is not None and v == v and v < 0 else ""

HEAD = ("<tr><th>期間／條件</th><th>筆數</th><th>勝率</th><th>每筆平均</th><th>平均賺</th><th>平均賠</th><th>風報比</th><th>PF</th>"
        "<th>日勝率</th><th>日MDD</th><th>最大連虧</th><th>最差一筆</th></tr>")

def srow(label, s, strong=False):
    if not s or not s.get("n"): return f"<tr><td>{label}</td>" + "<td>—</td>" * 11 + "</tr>"
    b = " class='hl'" if strong else ""
    return (f"<tr{b}><td>{label}</td><td>{int(s['n'])}</td><td>{s['win']:.1f}%</td><td class='{cls(s['avg'])}'><b>{f(s['avg'])}</b></td>"
            f"<td>{f(s['avgw'])}</td><td>{f(s['avgl'])}</td><td>{s['rr']:.2f}</td><td>{s['pf']:.2f}</td>"
            f"<td>{s.get('dwin', np.nan):.0f}%</td><td class='neg'>{f(s.get('dmdd'), 1)}</td><td>{int(s.get('maxlose', 0))}</td><td>{f(s.get('worst'), 1)}</td></tr>")

def table(rows):
    return "<table class='st'>" + HEAD + "".join(rows) + "</table>"

def card_table(key, extra=()):
    st = R[key]["stats"]
    rows = [srow("研究期 9/1~12/11（空頭）", st.get(PER_RES)), srow("樣本外 2/2~8/28（多頭）", st.get(PER_OOS)), srow("合計", st.get("全部"), True)]
    return table(rows + list(extra))

def img(name, w=100):
    return f"<img src='fig/{name}' style='width:{w}%'>"

def ex_table(key, picks=None):
    ex = R[key]["examples"]
    rows = []
    for e in ex:
        stop = "不設（收盤補）" if e["stop"] != e["stop"] or e["stop"] is None else f"{e['stop']:g}"
        rows.append(f"<tr><td>{e['date_t']}</td><td>{e['name']}（{e['code']}）</td><td>{e['why_hot']}；前5日 {e['ret5']:+.1f}%、乖離 {e['bias20']:+.1f}%</td>"
                    f"<td>{e['gap_t']:+.1f}%</td><td>{e['et']} @ {e['epx']:g}</td><td>{stop}</td><td>{'收盤' if e['why']=='close' else '停損'} {e['xpx']:g}</td>"
                    f"<td class='{cls(e['r'])}'>{e['r']:+.1f}%</td></tr>")
    return ("<table class='ex'><tr><th>日期</th><th>個股</th><th>為什麼入選（前一天）</th><th>今天開盤</th><th>進場</th><th>停損</th><th>出場</th><th>報酬(未扣成本)</th></tr>"
            + "".join(rows) + "</table>")

# ---------- 1 分K：全市場連板開高 ----------
def lu1m_section():
    f_ = os.path.join(BASE, "cache", "trades_lu1m.pkl")
    if not os.path.exists(f_): return "<p>（1 分K 資料未完成）</p>"
    T = pd.read_pickle(f_); T = T[(T.val >= 1) & (T.gap >= 3)]
    T["板"] = np.where(T.n_prev >= 2, "≥2板", "1板")
    combos = [("開盤空", "無停損", "收盤"), ("開盤空", "回漲停停損", "收盤"), ("開盤空", "+3%停損", "收盤"), ("開盤空", "無停損", "11:00"),
              ("開盤空", "回漲停停損", "11:00"), ("首5分收黑空", "當日高停損", "收盤"), ("首5分收黑空", "回漲停停損", "收盤"),
              ("跌破開盤價", "當日高停損", "收盤"), ("拉高2%跌回VWAP", "回漲停停損", "收盤"), ("拉高2%跌回VWAP", "無停損", "11:00")]
    out = []
    for b in ["1板", "≥2板"]:
        rows = []
        for en, sp, ex in combos:
            x = T[(T["板"] == b) & (T.ent == en) & (T.stp == sp) & (T.ex == ex)]
            if len(x) < 15: continue
            s_all = card_stats(x); p = {k: card_stats(g) for k, g in x.groupby("per")}
            lab = f"{en}／{sp}／{ex}出"
            a, o = p.get("2~8月多頭", {}), p.get("9~12月空頭", {})
            rows.append(f"<tr><td>{lab}</td><td>{int(s_all['n'])}</td><td>{s_all['win']:.1f}%</td><td class='{cls(s_all['avg'])}'><b>{f(s_all['avg'])}</b></td>"
                        f"<td>{s_all['rr']:.2f}</td><td>{s_all['pf']:.2f}</td><td class='neg'>{f(s_all['dmdd'],1)}</td><td>{int(s_all['maxlose'])}</td>"
                        f"<td class='{cls(a.get('avg'))}'>{f(a.get('avg'))}（{int(a.get('n',0))}）</td><td class='{cls(o.get('avg'))}'>{f(o.get('avg'))}（{int(o.get('n',0))}）</td></tr>")
        out.append(f"<h4>前日 {b}、今天開高 ≥3% 沒鎖漲停（成交值 ≥1 億），2026/2/2~12/11 群益 1 分K</h4>"
                   "<table class='st'><tr><th>進場／停損／出場</th><th>筆數</th><th>勝率</th><th>每筆平均</th><th>風報比</th><th>PF</th><th>日MDD</th><th>最大連虧</th><th>2~8月（筆）</th><th>9~12月（筆）</th></tr>"
                   + "".join(rows) + "</table>")
    base = T[(T.ent == "開盤空") & (T.stp == "無停損") & (T.ex == "收盤")]
    st = f"<p class='note'>這批事件裡：盤中又摸到漲停 {base.touch.mean()*100:.0f}%、收盤鎖回漲停 {base.locked.mean()*100:.0f}%；最高點出現在 09:00~09:02 的占 {(base.hod_t<=2).mean()*100:.0f}%、09:30 前 {(base.hod_t<30).mean()*100:.0f}%。</p>"
    return st + "".join(out)

# ---------- 1 分K：大盤開低 ----------
def _gd():
    A = pd.read_pickle(os.path.join(BASE, "cache", "trades_gapdown.pkl")); A["per"] = "研究期(09:04定義)"
    P_ = pd.read_pickle(os.path.join(BASE, "cache", "trades_gapdown_px.pkl"))
    P_["per"] = np.where(P_.per == "研究期", "研究期(替代定義)", "樣本外(替代定義)")
    return pd.concat([A, P_], ignore_index=True)
PERS_GD = ["研究期(09:04定義)", "研究期(替代定義)", "樣本外(替代定義)"]

def gd_section():
    T = _gd()
    combos = [("開盤直接空(停損5%)", "收盤"), ("開盤直接空(停損5%)", "10:30出"), ("反彈碰VWAP後跌回空", "10:30出"), ("反彈碰VWAP後跌回空", "收盤"),
              ("反彈40%後轉弱空", "10:30出"), ("反彈碰VWAP掛空(停損1.2%)", "10:30出"), ("追空:破前5分低", "10:30出"), ("追空:破前5分低", "收盤"),
              ("追空:爆量下殺K", "10:30出")]
    def block(sub, title):
        rows = []
        for en, ex in combos:
            x = sub[(sub.ent == en) & (sub.ex == ex)]
            if len(x) < 10: continue
            cells = ""
            for p in PERS_GD:
                g = x[x.per == p]; s = card_stats(g) if len(g) else {}
                cells += (f"<td class='{cls(s.get('avg'))}'>{f(s.get('avg'))}／{s.get('win',0):.0f}%<br><span class='note'>{int(s.get('n',0))}筆 {int(s.get('days',0))}天 RR{s.get('rr',0):.2f}</span></td>"
                          if s else "<td>—</td>")
            rows.append(f"<tr><td>{en}／{ex}</td>{cells}</tr>")
        return (f"<h4>{title}</h4><table class='st'><tr><th>進場／出場</th><th>研究期（加權 09:04 定義）</th><th>研究期（替代定義）</th><th>樣本外 2~8 月（替代定義）</th></tr>"
                + "".join(rows) + "</table>")
    return (block(T[T.mkt == "大盤開低"], "大盤開低日、個股開低 ≤-2%")
            + block(T[T.mkt == "大盤沒開低"], "大盤沒開低、個股自己開低 ≤-2%（對照組）")
            + block(T[T.lu], "前日漲停、今天開低 ≤-2%（不分大盤，策略 F）"))

def ideas_row(no, idea, items, verdict):
    cells = "".join(f"<div>{H.escape(a)}：研究期 <b class='{cls(b)}'>{f(b)}</b>／樣本外 <b class='{cls(c)}'>{f(c) if c is not None else '無資料'}</b></div>" for a, b, c in items)
    return f"<tr><td class='no'>{no}</td><td>{idea}</td><td>{cells}</td><td>{verdict}</td></tr>"

def io(k):
    v = IO[k]; return v.get("研究期9~12月", {}).get("avg"), v.get("樣本外2~8月", {}).get("avg")

# 12/2 連板開高群聚的例子
ex2 = pd.DataFrame(LU["examples_2b"]); d2 = ex2[ex2.date == "2026-12-02"]

def lu_year_table():
    rows = []
    for k, lab in [("1板|開高≥3%", "前日 1 板、今開高 ≥3%"), ("1板|開高6~9.5%", "　其中開高 6~9.5%"), ("≥2板|開高≥3%", "前日 ≥2 板、今開高 ≥3%"),
                   ("≥2板|開高6~9.5%", "　其中開高 6~9.5%"), ("1板|開高0~3%", "前日 1 板、今開高 0~3%"), ("1板|開低", "前日 1 板、今開低（對照）"), ("≥2板|開低", "前日 ≥2 板、今開低（對照）")]:
        v = LU[k]; s = v["全部"]
        yrs = "".join(f"<td class='{cls(v[y]['avg'])}'>{f(v[y]['avg'])}</td>" for y in ["2023", "2024", "2025", "2026"])
        rows.append(f"<tr><td>{lab}</td><td>{int(s['n'])}</td><td>{s['win']:.1f}%</td><td class='{cls(s['avg'])}'><b>{f(s['avg'])}</b></td><td>{s['rr']:.2f}</td><td>{s['pf']:.2f}</td>"
                    f"<td class='neg'>{f(s['dmdd'],1)}</td>{yrs}<td>{v['close_lim']:.0f}%</td></tr>")
    return ("<table class='st'><tr><th>條件（全市場、前日成交值≥1億、開盤沒鎖漲停）</th><th>筆數</th><th>勝率</th><th>每筆平均</th><th>風報比</th><th>PF</th><th>日MDD</th>"
            "<th>2023</th><th>2024</th><th>2025</th><th>2026</th><th>收盤又鎖漲停</th></tr>" + "".join(rows) + "</table>")

def summary_table():
    def r(name, key=None, s_res=None, s_oos=None, verdict="", scene=""):
        if key: s_res, s_oos = R[key]["stats"].get(PER_RES, {}), R[key]["stats"].get(PER_OOS, {})
        def c(s): return f"<b class='{cls(s.get('avg'))}'>{f(s.get('avg'))}</b>／{s.get('win',0):.0f}%／{int(s.get('n',0))}" if s and s.get("n") else "—"
        return f"<tr><td>{name}</td><td>{c(s_res)}</td><td>{c(s_oos)}</td><td>{verdict}</td><td>{scene}</td></tr>"
    lu2 = LU["≥2板|開高≥3%"]; lu1 = LU["1板|開高≥3%"]
    rows = [r("A 過熱／爆量股、開高 0~4% → 開盤空", "A", verdict="✅ 兩段都賺", scene="天天可用；最主力"),
            r("A1 前日爆量紅K → 開盤空", "A1", verdict="✅ 兩段幾乎一樣", scene="天天可用；隔日沖賣壓"),
            r("B 過熱股開高後跌破平盤 → 空（停損當日高）", "B", verdict="✅ 兩段都賺", scene="想要明確停損時用"),
            r("C 全市場：前日 ≥2 板、今開高 ≥3% 沒鎖 → 開盤空，漲停前一檔停損，11:00 出", None, *lu_pair("≥2板", "開盤空", "回漲停停損", "11:00"),
              verdict="✅ 兩段都正（1 分K）", scene=f"多空皆可；日K 2023~2026 每年都正（不設停損 {f(lu2['全部']['avg'])}）"),
            r("C1 全市場：前日 1 板、今開高 ≥3% → 首根 5 分K 收黑才空，漲停前一檔停損", None, *lu_pair("1板", "首5分收黑空", "回漲停停損", "收盤"),
              verdict="✅ 兩段都正（1 分K）", scene="多空皆可"),
            r("D 大盤開低日：反彈碰 VWAP 跌回 → 空，10:30 出", None, *gd_pair("反彈碰VWAP後跌回空", "10:30出", "大盤開低"), verdict=GD_VERDICT.get("D", ""), scene="大盤跳空大跌日"),
            r("E 大盤開低日：破開盤 5 分鐘低點 → 追空，10:30 出", None, *gd_pair("追空:破前5分低", "10:30出", "大盤開低"), verdict=GD_VERDICT.get("E", ""), scene="大盤跳空大跌日"),
            r("G 過熱股開低也空", "S7", verdict="❌ 只在空頭有效", scene="只在空頭趨勢"),
            r("（基準）AI 股全部開盤空", "BASE", verdict="空頭漂移", scene="—")]
    return ("<table class='st sum'><tr><th>策略</th><th>研究期 9~12月（空頭）<br>平均／勝率／筆數</th><th>樣本外 2~8月（多頭）<br>平均／勝率／筆數</th><th>結論</th><th>適合情境</th></tr>"
            + "".join(rows) + "</table>")

GD_VERDICT = {}
def lu_pair(board, en, sp, ex):
    T = pd.read_pickle(os.path.join(BASE, "cache", "trades_lu1m.pkl")); T = T[(T.val >= 1) & (T.gap >= 3)]
    T = T[(T.n_prev >= 2) if board == "≥2板" else (T.n_prev == 1)]
    x = T[(T.ent == en) & (T.stp == sp) & (T.ex == ex)]
    return card_stats(x[x.per == "9~12月空頭"]), card_stats(x[x.per == "2~8月多頭"])
TEXT = json.load(open(os.path.join(BASE, 'report_text.json'), encoding='utf-8')) if os.path.exists(os.path.join(BASE, 'report_text.json')) else {}
def gd_pair(en, ex, mkt):
    T = _gd(); x = T[(T.ent == en) & (T.ex == ex) & (T.mkt == mkt)]
    return card_stats(x[x.per == PERS_GD[0]]), card_stats(x[x.per == PERS_GD[2]])

if __name__ == "__main__":
    for k, en in [("D", "反彈碰VWAP後跌回空"), ("E", "追空:破前5分低")]:
        a, b = gd_pair(en, "10:30出", "大盤開低")
        GD_VERDICT[k] = "✅ 兩段都正" if b and b.get("avg", -1) > 0 else "❌ 樣本外虧損"
    TEMPLATE = open(os.path.join(BASE, "report_tpl.html"), encoding="utf-8").read()
    ctx = dict(SUMMARY=summary_table(), CARD_A=card_table("A", [srow("對照：同條件但不限開高幅度", R["S1"]["stats"].get("全部")),
                                                               srow("對照：開盤空＋5% 停損", R["S1b"]["stats"].get("全部"))]),
               CARD_A1=card_table("A1"), CARD_B=card_table("B", [srow("對照：跌破 VWAP 才空", R["S2v"]["stats"].get("全部")),
                                                                  srow("對照：二次不過高才空", R["S2l"]["stats"].get("全部"))]),
               CARD_G=card_table("S7"), CARD_BASE=card_table("BASE"), CARD_AH=card_table("AH"), CARD_AT=card_table("AT"),
               EX_A=ex_table("A"), EX_A1=ex_table("A1"), EX_B=ex_table("B"), EX_G=ex_table("S7"),
               LU_YEAR=lu_year_table(), LU_1M=lu1m_section(), GD=gd_section(),
               LU_1202=f"{len(d2)} 檔，開盤空收盤補平均 {d2.r.mean():+.2f}%（未扣成本），{(d2.r>0).sum()} 檔賺、{(d2.r<=0).sum()} 檔賠；"
                       f"賺最多的是 {d2.sort_values('r').iloc[-1]['name']}（{d2.sort_values('r').iloc[-1]['code']}）{d2.r.max():+.1f}%，"
                       f"賠最多的是 {d2.sort_values('r').iloc[0]['name']}（{d2.sort_values('r').iloc[0]['code']}）{d2.r.min():+.1f}%（收盤又鎖回漲停）",
               GAPB="".join(f"<td class='{cls(R[k]['stats'].get(p,{}).get('avg'))}'>{f(R[k]['stats'].get(p,{}).get('avg'))}（{int(R[k]['stats'].get(p,{}).get('n',0))}）</td>"
                            for k in ["gap_0_2", "gap_2_4", "gap_4_7", "gap_7_10"] for p in [PER_RES]),
               GAPB2="".join(f"<td class='{cls(R[k]['stats'].get(p,{}).get('avg'))}'>{f(R[k]['stats'].get(p,{}).get('avg'))}（{int(R[k]['stats'].get(p,{}).get('n',0))}）</td>"
                             for k in ["gap_0_2", "gap_2_4", "gap_4_7", "gap_7_10"] for p in [PER_OOS]),
               SPLIT="".join(f"<tr><td>{R['split_'+k]['name']}</td>" + "".join(
                   f"<td class='{cls(R['split_'+k]['stats'].get(p,{}).get('avg'))}'>{f(R['split_'+k]['stats'].get(p,{}).get('avg'))}／{R['split_'+k]['stats'].get(p,{}).get('win',0):.0f}%（{int(R['split_'+k]['stats'].get(p,{}).get('n',0))}）</td>"
                   for p in [PER_RES, PER_OOS]) + "</tr>" for k in ["c_ret5", "c_gapblk", "c_shrink"]),
               IDEAS="".join([
                   ideas_row(1, "隔日沖連買 2 天、連兩天大紅K 的隔天", [("前日連兩天大紅K", *io("前日連兩天大紅K")), ("前日爆量（量比≥3）", *io("前日量比≥3")),
                                                                ("隔日沖分點連 2 天買超＋前日漲≥5%", 1.61, None)],
                             "連兩大紅單獨看<b>不穩</b>（樣本外只剩 +0.16%）。真正有用的是<b>前一天爆量</b>：量比 ≥3 兩段都 +0.8% 左右，爆量又收紅更好 → 做成<b>策略 A1</b>。隔日沖分點條件研究期 +1.61%，但扣掉「前日漲 ≥5%」本身的效果只剩 +0.13%，等於主要是漲多在起作用。"),
                   ideas_row(2, "某分點大買、連幾天沒賣，第幾天出大黑K", [("單一分點連買 2 天", 0.35, None), ("連買 3 天", 0.45, None), ("連買 4~5 天", 0.39, None), ("連買 ≥6 天", 0.47, None)],
                             "跟基準（+0.41%）幾乎一樣，<b>連買天數沒有預測力</b>。分點資料只有 8/20 以後（MoneyDJ），無法做樣本外。"),
                   ideas_row(3, "日K型態：碰前波高點、布林上軌、前波低點", [("前日碰20日高、上影≥2%", *io("前日碰20日高、上影≥2%")), ("前日收在布林上軌外", *io("前日收在布林上軌外")),
                                                            ("前日跌破20日低點", *io("前日跌破20日低點"))],
                             "三個型態單獨都<b>贏不了基準</b>。碰前高留上影在空頭期有一點效果，多頭期就消失。型態要配合「漲多」「爆量」才有用。"),
                   ideas_row(4, "MACD373 紅柱縮短 ≥40% 之後幾天", [("紅柱縮 ≥40%（單獨）", *io("前日紅柱縮≥40%")), ("紅柱縮 ≥40% 且乖離 ≥10%", *io("前日紅柱縮≥40%+乖離≥10%"))],
                             "單獨看跟基準差不多；<b>加上乖離 ≥10%</b>（股價離月線夠遠）就兩段都穩，已併入<b>策略 A</b> 的選股條件。紅柱縮第一天就空效果最差，等隔天開高再空。"),
                   ideas_row(5, "主力買超一紅、隔天就一黑", [("前日主力買超 ≥10%", 0.72, None), ("主力一賣一買", 0.68, None), ("前日主力賣超 ≤-10%", -0.22, None)],
                             "前日主力大買的隔天空，研究期比基準好一點（+0.72% vs +0.41%）；<b>主力大賣的隔天不要空</b>（-0.22%，常常是洗完盤要拉）。分點資料不夠做樣本外。"),
                   ideas_row(6, "處置：進處置前一天、出關前一天、出關當天", [("進處置前一天的隔天", 0.46, None), ("處置最後一天→出關日", -0.67, None), ("出關日→隔天", 0.71, None)],
                             "AI 族群樣本只有約 40 筆，<b>不能下結論</b>。方向上：出關日不要空（-0.67%），出關隔天反而可以空。"),
                   ideas_row(7, "自營避險大買超的隔天", [("前日自營避險 ≥5%", *io("前日自營避險≥5%")), ("前日自營自行 ≥3%", *io("前日自營自行≥3%"))],
                             "<b>反指標，不要空</b>：避險大買代表權證被大量買進，隔天常續強，樣本外 -0.82%、勝率只有 38%。"),
                   ideas_row(8, "前一天漲停、隔天開低", [("前日漲停、今開低（開盤空）", *io("前日漲停、今開低"))],
                             "研究期勝率 75%，但樣本外 -0.40%：<b>開低直接空只在空頭有效</b>。要等反彈失敗再空（見第 6 章策略 F 的盤中版本）。"),
                   ideas_row(9, "大黑K 當天怎麼找放空點", [],
                             "大黑K 56% 的最高點就在 09:00 那一分鐘、75% 在 5 分鐘內，所以<b>選股比找點更重要</b>：前一天就要選好（策略 A／A1），開盤直接空。開盤沒空到，用「跌破平盤」（策略 B）補上。"),
               ]),
               IDEA_TBL="".join(f"<tr><td>{k}</td><td class='{cls(v.get('研究期9~12月',{}).get('avg'))}'>{f(v.get('研究期9~12月',{}).get('avg'))}（{int(v.get('研究期9~12月',{}).get('n',0))}）</td>"
                                f"<td class='{cls(v.get('樣本外2~8月',{}).get('avg'))}'>{f(v.get('樣本外2~8月',{}).get('avg'))}（{int(v.get('樣本外2~8月',{}).get('n',0))}）</td></tr>"
                                for k, v in IO.items()),
               )
    ctx.update(IMG_TAIEX=img("taiex.png"), IMG_HOD=img("hod.png"), IMG_EQ=img("eq_main.png"),
               IMG_A=img("ex_s1_5475.png", 80) + img("ex_a_8299.png", 80) + img("ex_s1_3653.png", 80), IMG_A1=img("ex_a1_5475.png", 80),
               IMG_B=img("ex_s2_3037.png", 80) + img("ex_s2_2367.png", 80), IMG_1802=img("ex_gd_1802.png", 88), IMG_3324=img("ex_gd_3324.png", 80),
               IMG_CHASE=img("ex_chase_2355.png", 80), IMG_LUBLACK=img("limitup_black.png", 85), IMG_S7=img("eq_s7.png", 95),
               IMG_LU="".join(img(os.path.basename(p), 80) for p in sorted(__import__("glob").glob(os.path.join(BASE, "fig", "ex_lu_*.png")))),
               LU_1M_TEXT=TEXT.get("LU_1M_TEXT", ""), GD_TEXT=TEXT.get("GD_TEXT", ""))
    import appendix; ctx["APPENDIX"] = appendix.build()
    html = TEMPLATE
    for k, v in ctx.items(): html = html.replace("{{" + k + "}}", v)
    open(OUT_HTML, "w", encoding="utf-8").write(html)
    chrome = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={OUT_PDF}",
                    "file:///" + OUT_HTML.replace("\\", "/")], check=True, timeout=180)
    print("ok", OUT_PDF)
