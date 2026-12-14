"""把挑好的 20 組設定寫成 daytrade.js 的 DT_MODES 項目（名稱、說明附回推成績）"""
import json, pandas as pd
cfg = json.load(open("cache/cfg3.json", encoding="utf-8")); R = pd.read_pickle("cache/sc3.pkl").set_index("id")
PICK = ["A01", "A06", "B15", "A12", "A10", "B16", "A07", "A08", "B13", "C24", "A03", "A09", "B19", "B20", "C21", "C22", "A04", "A11", "A05", "C23"]
NAME = {"A01": "背離嚴選", "A06": "評分前10%", "B15": "轉弱後確認", "A12": "減速", "A10": "背離或減速", "B16": "確認寬", "A07": "評分前20%", "A08": "評分＋雙頂減速",
        "B13": "轉弱後確認", "C24": "背離嚴選＋確認", "A03": "背離減速雙頂", "A09": "背離", "B19": "轉弱後確認", "B20": "評分後確認", "C21": "評分＋確認",
        "C22": "背離＋確認", "A04": "高潮", "A11": "背離或減速", "A05": "背離或高潮", "C23": "背離高潮雙頂"}
BASE = {"bal": 'seg: 50, o: {n: 5, vp: 0.5, mv: 0.6, ps: 0.5}, i: {n: 3, vp: 0, mv: 1.0, ps: 0}',
        "strict": 'seg: 0, o: {n: 5, vp: 0.5, mv: 0.8, ps: 0.5}, i: {n: 5, vp: 1, mv: 0.6, ps: 0}',
        "xg": 'seg: 0, o: {n: 5, vp: 1, mv: 0, ps: 0}, i: {n: 5, vp: 1, mv: 0, ps: 0}'}
BN = {"bal": "平衡", "strict": "嚴格", "xg": "小哥式"}
SC = json.load(open("cache/score_js.json"))["balpw"]
lines = ["  // 12/14 第五批：20 個推比模式（willy 要多一點模式自己篩）。回推 analysis/weak_exh/報告.md 第 6 節；燈號成績用同一套評分：",
         "  //   頂 = 在真拉升（漲≥2% 後跌≥1.5%）的頂 ±5 分、0.6% 內；抓到 = 242 段真拉升頂被抓到幾成；前段 ≤11/13、後段 11/16~12/11。賣盤同各自的分級模式",
         f"  //   評分 = logistic（前段資料訓練），權重在 DT_SCORE_BAL"]
for i, k in enumerate(PICK, 1):
    c = cfg[k]; r = R.loc[k]; push = dict(c["push"])
    if "score" in push: push["score"] = "__SC__"
    js = json.dumps(push, ensure_ascii=False).replace('"__SC__"', "DT_SCORE_BAL")
    tip = (f"{c['desc']}。竭盡在頂：前段 {r['竭前段頂']:.0%}、後段 {r['竭後段頂']:.0%}；抓到真拉升頂 {r['竭全抓到']:.0%}；每檔每天 {r['竭全每天']:.1f} 次；"
           f"之後15分再創高 {r['竭全再創高']:.0%}、先跌1%勝率 {r['竭全勝']:.0%}、離頂中位 {r['竭全離頂']:.2f}%。轉弱 = 平衡・強那種強燈（每檔每天 {r['弱全每天']:.1f} 次）")
    lines.append(f'  p{i:02d}: {{name: "推{i:02d} {BN[c["base"]]}・{NAME[k]}", {BASE[c["base"]]}, tier: {{w: 45, a: 2, b: 2, e: 1, W: 10}},')
    lines.append(f'         push: {js},')
    lines.append(f'         tip: {json.dumps(tip, ensure_ascii=False)}}},')
open("cache/modes20.js", "w", encoding="utf-8").write("\n".join(lines) + "\n")
sc = "const DT_SCORE_BAL = " + json.dumps({k: SC[k] for k in ("F", "L", "fill", "mu", "sd", "w", "b")}) + ";   // 推比評分模式的 logistic 權重（analysis/weak_exh/fitjs.py）\n"
open("cache/score_bal.js", "w", encoding="utf-8").write(sc)
json.dump({f"p{i:02d}": k for i, k in enumerate(PICK, 1)}, open("cache/pick_map.json", "w"))
print("\n".join(lines[:8]))
