"""研究用：複製 static/daytrade.js → cache/daytrade_a.js，加 a 版選項（不改原檔）。沒設選項時跟原版完全一樣。
  tier.rs   = 上一顆強燈之後價格回落 ≥rs%（昨收 %），就不用再「比上一顆強燈高 1%」——反彈可以重新算強燈
  tier.a2   = 價格比今日最高低 ≥1.5% 時（反彈段），45 分波段門檻改成 a2%（原本 a = 2%）
  vpf       = 反彈段，連量占今日% 門檻乘上 vpf（今天累計量大，反彈的量占比自然小）
  tier.vwg  = 反彈段的強燈要價格 ≥ 均價線 −vwg%（接近或站上均價線才算）
  push.exh 加 rebound 子句 = {dayHi: [1.5], leg: [L], k: [2], vwap: [-g], newhi: [0.0501]}（dump_a.js 加）
  conf.rearm= 確認型：新的上膛時，如果最近 10 分最高比舊的高點低 ≥rearm%，高點改用新的（反彈有自己的高點）"""
import os
HERE = os.path.dirname(os.path.abspath(__file__))
s = open(os.path.join(HERE, "..", "..", "static", "daytrade.js"), encoding="utf-8").read()
R = [
 ("const hs = [], strongLast = {o: null, i: null}, pushLast = {};",
  "const hs = [], strongLast = {o: null, i: null}, pushLast = {}; const strongLow = {o: Infinity, i: -Infinity}; let dayHiA = -Infinity;"),
 ("    cum += v;\n", "    cum += v; dayHiA = Math.max(dayHiA, hw ?? p); strongLow.o = Math.min(strongLow.o, lw ?? p); strongLow.i = Math.max(strongLow.i, hw ?? p);\n"),
 ("if (run.n >= c.n && vp >= c.vp && mv >= c.mv",
  "const reb = run.side === \"o\" && refP && (dayHiA - ext) / refP * 100 >= 1.5;\n      if (run.n >= c.n && vp >= c.vp * (reb && MX.vpf != null ? MX.vpf : 1) && mv >= c.mv"),
 ("const SC = MX.strong || MX.tier, sg = SC ? dtStrong(hs, x[0], run.side, ext, refP, SC) : null;",
  "const SC = MX.strong || MX.tier, SCx = SC && SC.a2 != null && reb ? {...SC, a: SC.a2} : SC, sg = SC ? dtStrong(hs, x[0], run.side, ext, refP, SCx) : null;"),
 ("const q = strongLast[run.side], fwd = q == null ? Infinity",
  "let q = strongLast[run.side]; if (SC.rs != null && q != null && (run.side === \"o\" ? q - strongLow.o : strongLow.i - q) / refP * 100 >= SC.rs) q = null;\n          const fwd = q == null ? Infinity"),
 ("strong = sg.ok && fwd >= SC.e;",
  "strong = sg.ok && fwd >= SC.e && !(reb && SC.vwg != null && cx.cumV > 0 && (x[4] - cx.cumPV / cx.cumV) / refP * 100 < -SC.vwg);"),
 ("if (strong) strongLast[run.side] = x[4];", "if (strong) { strongLast[run.side] = x[4]; strongLow[run.side] = x[4]; }"),
 ("  if (cf.H == null || cf.fired) {",
  "  let H10 = -Infinity; for (let j = hs.length - 1; j >= 0 && hs[j][0] >= t - 600; j--) H10 = Math.max(H10, hs[j][1]);\n  if (cf.H == null || cf.fired || (C.rearm != null && H10 < cf.H - C.rearm * ref / 100)) {"),
]
for a, b in R:
    assert s.count(a) == 1, a
    s = s.replace(a, b)
open(os.path.join(HERE, "cache", "daytrade_a.js"), "w", encoding="utf-8").write(s)
print("ok")
