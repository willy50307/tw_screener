"""第二批：減速（這推 ≤ 上一推一半且創新高）、評分（logistic）、或組合、再創高可再亮、小哥式切段"""
import json, itertools
S = json.load(open("cache/score_js.json"))
C = {}
def add(i, base, push, desc): C[i] = dict(base=base, push=push, desc=desc)
W = {"strong": True}
div = lambda L=2.5, E=0.7, V=0.5: {"leg": [L], "k": [2], "effR": [None, E], "volR": [V], "newhi": [0.0501]}
for base in ("bal", "strict", "xg"):
    for L, R, V in itertools.product((2.5, 3, 4), (0.4, 0.5, 0.7), (0, 0.3)):
        add(f"{base}_slow_L{L}_R{R}_V{V}", base, {"exh": [{"leg": [L], "k": [2], "lastR": [None, R], "volR": [V], "newhi": [0.0501]}], "weak": W, "reHi": 0.3}, f"{base} 減速 波段≥{L} 這推≤上一推×{R} 量≥{V}")
    for L, R in itertools.product((2.5, 3), (0.5, 0.7)):
        add(f"{base}_divslow_L{L}_R{R}", base, {"exh": [div(), {"leg": [L], "k": [2], "lastR": [None, R], "volR": [0.3], "newhi": [0.0501]}], "weak": W, "reHi": 0.3}, f"{base} 背離或減速 波段≥{L} 上一推×{R}")
    add(f"{base}_div_reHi", base, {"exh": [div()], "weak": W, "reHi": 0.3}, f"{base} 背離(推比寬)＋再創高0.3%可再亮")
for q in ("0.7", "0.8", "0.85", "0.9"):
    sc = {k: S["balpw"][k] for k in ("F", "L", "fill", "mu", "sd", "w", "b")}
    th = S["balpw"]["q"][q]
    add(f"bal_score_q{q}", "bal", {"score": sc, "exh": [{"leg": [1.5], "score": [th]}], "weak": W, "reHi": 0.3}, f"bal 評分 前段前{round((1-float(q))*100)}%")
    add(f"bal_score_q{q}_L2", "bal", {"score": sc, "exh": [{"leg": [2], "k": [2], "score": [th]}], "weak": W, "reHi": 0.3}, f"bal 評分 前{round((1-float(q))*100)}% 波段≥2 第≥2推")
json.dump(C, open("cache/cfg2.json", "w", encoding="utf-8"), ensure_ascii=False)
print(len(C))
