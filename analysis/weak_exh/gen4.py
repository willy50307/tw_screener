"""前 10 個：用前面做好的條件組合優化（推比框架）→ cache/cfg4.json"""
import json
S = json.load(open("cache/score_js.json")); sc = {k: S["balpw"][k] for k in ("F", "L", "fill", "mu", "sd", "w", "b")}; q = S["balpw"]["q"]
div = lambda L=2.5, E=0.7, V=0.5, last=None: {**{"leg": [L], "k": [2], "effR": [None, E], "volR": [V], "newhi": [0.0501]}, **({"lastR": [None, last]} if last else {})}
slow = lambda L=2.5, R=0.5, V=0.3: {"leg": [L], "k": [2], "lastR": [None, R], "volR": [V], "newhi": [0.0501]}
dtop = {"pb": [2], "mv": [1.5], "gapHi": [-0.05, 0.8], "leg": [2]}
clx = lambda L=3.5, M=2: {"leg": [L], "mv": [M], "big": [1]}
scr = lambda th, L=2: {"leg": [L], "k": [2], "score": [th]}
cf = lambda arm="weak", D=0.5, T=3, W=30: {"arm": arm, "hi": "arm", "D": D, "T": T, "W": W}
SW = {"strong": True}
C = {}
def add(k, base, push, desc, weak=SW): C[k] = dict(base=base, push={"weak": weak, "reHi": 0.3, **push}, desc=desc)
for D in (0.4, 0.5, 0.7): add(f"s_cfw{D}", "strict", {"conf": cf("weak", D)}, f"嚴格 轉弱後回落{D}%")
for D in (0.5, 0.6): add(f"x_cfa{D}", "xg", {"conf": cf([{"leg": [2], "k": [2]}], D)}, f"小哥式 波段≥2第≥2推後回落{D}%")
for D in (0.4, 0.6): add(f"x_cfw{D}_L3", "xg", {"conf": cf([{"leg": [3], "k": [2]}], D)}, f"小哥式 波段≥3第≥2推後回落{D}%")
for D in (0.4, 0.5, 0.6): add(f"b_cfclx{D}", "bal", {"conf": cf([clx()], D)}, f"平衡 高潮後回落{D}%")
for D in (0.4, 0.6): add(f"s_cfclx{D}", "strict", {"conf": cf([clx(2.5, 1.5)], D)}, f"嚴格 高潮後回落{D}%")
for D in (0.5, 0.6): add(f"b_cfdiv{D}", "bal", {"conf": cf([div(2.5, 0.7, 0, 1), dtop, slow()], D)}, f"平衡 背離／雙頂／減速後回落{D}%")
for D in (0.4, 0.6): add(f"b_cfsc8_{D}", "bal", {"score": sc, "conf": cf([scr(q["0.8"])], D)}, f"平衡 評分前20%後回落{D}%")
add("b_sc9_or_cfL3", "bal", {"score": sc, "exh": [scr(q["0.9"])], "conf": cf([{"leg": [3], "k": [2]}], 0.6)}, "平衡 評分前10%，或波段≥3後回落0.6%")
for D in (0.5, 0.6): add(f"s_div_cfclx{D}", "strict", {"exh": [div(2.5, 0.7, 0)], "conf": cf([clx(2.5, 1.5)], D)}, f"嚴格 背離，或高潮後回落{D}%")
for D in (0.4, 0.5, 0.6): add(f"b_cfL3T5_{D}", "bal", {"conf": {"arm": [{"leg": [3], "k": [2]}], "hi": "arm", "D": D, "T": 5, "W": 20}}, f"平衡 波段≥3第≥2推後回落{D}%（5分內高）")
add("b_cfw0.5_dd600", "bal", {"dd": 600, "conf": cf("weak", 0.5)}, "平衡 轉弱後回落0.5%（10分內只跳一次）")
add("s_cfw0.6_dd600", "strict", {"dd": 600, "conf": cf("weak", 0.6)}, "嚴格 轉弱後回落0.6%（10分內只跳一次）")
add("x_slow_cfw0.5", "xg", {"exh": [slow(3, 0.5, 0.3)], "conf": cf("weak", 0.5)}, "小哥式 減速，或轉弱後回落0.5%")
add("b_div1dtop_cfsc7", "bal", {"score": sc, "exh": [div(2.5, 0.7, 0, 1), dtop], "conf": cf([scr(q["0.7"])], 0.5)}, "平衡 背離嚴選／雙頂，或評分前30%後回落0.5%")
add("s_div_cfw0.6", "strict", {"exh": [div(2.5, 1.0, 0.5)], "conf": cf("weak", 0.6)}, "嚴格 背離，或轉弱後回落0.6%")
add("s_div_cfw0.5", "strict", {"exh": [div(2.5, 0.7, 0)], "conf": cf("weak", 0.5)}, "嚴格 背離嚴，或轉弱後回落0.5%")
# 轉弱改成「前置訊號」：第2推以後的燈（較早、較多），竭盡＝之後回落確認
for D in (0.5, 0.6): add(f"b_wk2_cf{D}", "bal", {"conf": cf("weak", D)}, f"平衡 轉弱=波段≥2第≥2推 → 回落{D}%", weak={"strong": False, "any": [{"leg": [2], "k": [2]}]})
for D in (0.5, 0.6): add(f"s_wk2_cf{D}", "strict", {"conf": cf("weak", D)}, f"嚴格 轉弱=波段≥2第≥2推 → 回落{D}%", weak={"strong": False, "any": [{"leg": [2], "k": [2]}]})
add("x_wk2_cf0.5", "xg", {"conf": cf("weak", 0.5)}, "小哥式 轉弱=波段≥2第≥2推 → 回落0.5%", weak={"strong": False, "any": [{"leg": [2], "k": [2]}]})
add("b_wkdiv_cf0.5", "bal", {"conf": cf("weak", 0.5)}, "平衡 轉弱=背離寬 → 回落0.5%", weak={"strong": False, "any": [div(2, 1.0, 0)]})
json.dump(C, open("cache/cfg4.json", "w", encoding="utf-8"), ensure_ascii=False); print(len(C))
