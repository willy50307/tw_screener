"""第三批：組合候選（最後從這裡挑 20 個）"""
import json
S = json.load(open("cache/score_js.json")); sc = {k: S["balpw"][k] for k in ("F", "L", "fill", "mu", "sd", "w", "b")}; q = S["balpw"]["q"]
W = {"strong": True}
div = lambda L=2.5, E=0.7, V=0.5, last=None: {**{"leg": [L], "k": [2], "effR": [None, E], "volR": [V], "newhi": [0.0501]}, **({"lastR": [None, last]} if last else {})}
slow = lambda L=2.5, R=0.5, V=0.3: {"leg": [L], "k": [2], "lastR": [None, R], "volR": [V], "newhi": [0.0501]}
dtop = {"pb": [2], "mv": [1.5], "gapHi": [-0.05, 0.8], "leg": [2]}
clx = lambda L=3.5, M=2: {"leg": [L], "mv": [M], "big": [1]}
scr = lambda th, L=2: {"leg": [L], "k": [2], "score": [th]}
cfw = lambda D=0.5, T=3, Wm=30: {"arm": "weak", "hi": "arm", "D": D, "T": T, "W": Wm}
cfa = lambda D=0.6, T=3, Wm=20, arm=None: {"arm": arm or [{"leg": [2], "k": [2]}], "hi": "arm", "D": D, "T": T, "W": Wm}
cfr = lambda D=0.5, T=5, G=0.6: {"arm": [{"leg": [2]}], "hi": "recent", "D": D, "T": T, "G": G, "W": 30}
C = {
 "A01": ("bal", {"exh": [div(2.5, 0.7, 0, 1)]}, "平衡 背離嚴選：波段≥2.5 效率≤0.7 這推≤上一推"),
 "A02": ("bal", {"exh": [div()]}, "平衡 背離（推比寬＋再創高可再亮）"),
 "A03": ("bal", {"exh": [div(), slow(), dtop]}, "平衡 背離／減速／雙頂"),
 "A04": ("bal", {"exh": [clx()]}, "平衡 高潮：波段≥3.5 這推≥2%且最大推"),
 "A05": ("bal", {"exh": [div(), clx()]}, "平衡 背離或高潮"),
 "A06": ("bal", {"score": sc, "exh": [scr(q["0.9"])]}, "平衡 評分前10%"),
 "A07": ("bal", {"score": sc, "exh": [scr(q["0.8"])]}, "平衡 評分前20%"),
 "A08": ("bal", {"score": sc, "exh": [scr(q["0.8"]), dtop, slow()]}, "平衡 評分前20%／雙頂／減速"),
 "A09": ("strict", {"exh": [div(2.5, 1.0, 0.5)]}, "嚴格 背離：波段≥2.5 效率≤1 量≥0.5"),
 "A10": ("strict", {"exh": [div(2.5, 0.7, 0), slow(2.5, 0.5, 0)]}, "嚴格 背離或減速"),
 "A11": ("xg", {"exh": [div(3), slow(3, 0.5, 0.3)]}, "小哥式 背離或減速"),
 "A12": ("xg", {"exh": [slow(3, 0.7, 0.3)]}, "小哥式 減速"),
 "B13": ("bal", {"conf": cfw(0.5, 3, 30)}, "平衡 確認：轉弱後回落0.5%"),
 "B14": ("bal", {"conf": cfa(0.6, 3, 20)}, "平衡 確認：波段≥2第≥2推後回落0.6%"),
 "B15": ("strict", {"conf": cfw(0.6, 3, 30)}, "嚴格 確認：轉弱後回落0.6%"),
 "B16": ("strict", {"conf": cfa(0.6, 3, 20)}, "嚴格 確認：波段≥2第≥2推後回落0.6%"),
 "B17": ("bal", {"conf": cfr(0.5, 5, 0.6)}, "平衡 確認(最近高)：可抓不過高"),
 "B18": ("strict", {"conf": cfr(0.6, 5, 0.3)}, "嚴格 確認(最近高)"),
 "B19": ("xg", {"conf": cfw(0.5, 3, 30)}, "小哥式 確認：轉弱後回落0.5%"),
 "B20": ("bal", {"score": sc, "conf": cfa(0.5, 3, 20, [scr(q["0.7"])])}, "平衡 確認：評分前30%的燈後回落0.5%"),
 "C21": ("bal", {"score": sc, "exh": [scr(q["0.9"])], "conf": cfw(0.5, 3, 30)}, "平衡 評分前10%＋轉弱後回落"),
 "C22": ("strict", {"exh": [div(2.5, 1.0, 0.5)], "conf": cfa(0.6, 3, 20)}, "嚴格 背離＋確認"),
 "C23": ("bal", {"exh": [div(), clx(), dtop]}, "平衡 背離／高潮／雙頂"),
 "C24": ("bal", {"exh": [div(2.5, 0.7, 0, 1), dtop], "conf": cfw(0.6, 3, 30)}, "平衡 背離嚴選／雙頂＋轉弱後回落0.6%"),
 "C25": ("strict", {"conf": cfa(0.8, 3, 20)}, "嚴格 確認 回落0.8%（更晚更確定）"),
 "C26": ("bal", {"conf": cfw(0.4, 3, 30)}, "平衡 確認 回落0.4%（更早）"),
}
out = {}
for k, (base, push, desc) in C.items():
    push = {"weak": W, "reHi": 0.3, **push}
    out[k] = dict(base=base, push=push, desc=desc)
json.dump(out, open("cache/cfg3.json", "w", encoding="utf-8"), ensure_ascii=False)
print(len(out))
