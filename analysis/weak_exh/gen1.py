"""第一批網格：即時型（推比寬／高潮／不過高）＋確認型（上膛→回落）"""
import json, itertools
C = {}
def add(i, base, push, desc): C[i] = dict(base=base, push=push, desc=desc)
W = {"strong": True}
for base in ("bal", "strict"):
    for L, E, V, last in itertools.product((2, 2.5, 3), (0.5, 0.7, 1.0), (0, 0.5), (None, 1, 1.5)):
        cl = {"leg": [L], "k": [2], "effR": [None, E], "volR": [V], "newhi": [0.0501]}
        if last: cl["lastR"] = [None, last]
        add(f"{base}_div_L{L}_E{E}_V{V}_last{last}", base, {"exh": [cl], "weak": W}, f"{base} 背離 波段≥{L} 效率≤{E} 量≥{V} 上一推≤{last}")
    for L, M, dh in itertools.product((2.5, 3.5), (1, 1.5, 2), (None, 0.05)):
        cl = {"leg": [L], "mv": [M], "big": [1]}
        if dh is not None: cl["dayHi"] = [None, dh]
        add(f"{base}_clx_L{L}_M{M}_dh{dh}", base, {"exh": [cl], "weak": W}, f"{base} 高潮 波段≥{L} 推≥{M} 最大推 今日高≤{dh}")
    for pb, g, M in itertools.product((0.8, 1.2), (0.3, 0.6), (0.6, 1.0)):
        add(f"{base}_lh_pb{pb}_g{g}_M{M}", base, {"exh": [{"pb": [pb], "gapHi": [-0.05, g], "mv": [M], "leg": [2]}], "weak": W}, f"{base} 不過高 回檔≥{pb} 離前高≤{g} 推≥{M}")
    for D, T, Wm in itertools.product((0.4, 0.5, 0.6), (3, 5), (20, 30)):
        add(f"{base}_cfw_D{D}_T{T}_W{Wm}", base, {"weak": W, "conf": {"arm": "weak", "hi": "arm", "D": D, "T": T, "W": Wm}}, f"{base} 確認 轉弱上膛 回落{D} {T}分內高 有效{Wm}分")
        add(f"{base}_cfa_D{D}_T{T}_W{Wm}", base, {"weak": W, "conf": {"arm": [{"leg": [2], "k": [2]}], "hi": "arm", "D": D, "T": T, "W": Wm}}, f"{base} 確認 波段≥2第≥2推上膛 回落{D} {T}分 {Wm}分")
    for D, T, G, armk in itertools.product((0.4, 0.5, 0.6), (5, 8), (0.3, 0.6), ("weak", "leg2")):
        arm = "weak" if armk == "weak" else [{"leg": [2]}]
        add(f"{base}_cfr_{armk}_D{D}_T{T}_G{G}", base, {"weak": W, "conf": {"arm": arm, "hi": "recent", "D": D, "T": T, "G": G, "W": 30}}, f"{base} 確認(最近高) {armk}上膛 回落{D} 近{T}分高 離波段高≤{G}")
json.dump(C, open("cache/cfg1.json", "w", encoding="utf-8"), ensure_ascii=False)
print(len(C))
