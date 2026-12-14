// 用 static/daytrade.js 原封不動算燈號（整天一次算；燈只用當下以前的資料，跟盤中逐格算結果相同）
// node dump.js [daytrade.js 路徑] → cache/lamps.json
const fs = require("fs"), vm = require("vm"), path = require("path");
const src = process.argv[2] || path.join(__dirname, "../../static/daytrade.js");
const ctx = {console, localStorage: {getItem: () => null, setItem() {}}, document: {addEventListener() {}, querySelector: () => null, getElementById: () => null},
             window: {addEventListener() {}}, addEventListener() {}, $: () => null};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(src, "utf8") + "\n;this.__dt = {dtSlots, dtCalc, DT_DEF, DT_MODES, dtEffort, dtMinBars, DT_EFF};", ctx);
const X = ctx.__dt, day = JSON.parse(fs.readFileSync(path.join(__dirname, "cache/ticks.json"), "utf8"));
const modes = (process.argv[3] || "bal,strict,balt,strictt,bals").split(","), out = {};
for (const [key, v] of Object.entries(day)) {
  const slots = X.dtSlots(v.ticks), now = slots[slots.length - 1][0] + 10, o = out[key] = {ref: v.ref, name: v.name, slots: slots.map(s => [s[0], s[4], s[7], s[8], s[3], s[1], s[2]]), ev: {}};
  for (const m of modes) {
    const r = X.dtCalc(slots, now, {...X.DT_DEF, lamp: true, mode: m}, v.ref);
    o.ev[m] = r.ev.map(e => ({kind: e.kind, side: e.side, t: e.t, p: e.p, n: e.n, vol: e.vol, from: e.from, fv: e.fv, str: e.str, mv: e.mv, vp: e.vp, leg: e.leg, push: e.push, again: e.again,
                              bt: e.b && e.b.t, bk: e.b && e.b.kind, ft: e.f && e.f.t}));
    if (m === "bal" || m === "strict") o["runs_" + m] = r.runs.map(q => [q.side, q.start, q.t, q.p0, q.hh, q.ll, q.n, q.vol, q.pc]);
  }
  const eff = X.dtEffort(X.dtMinBars(slots, now), v.ref, X.DT_EFF);
  o.ev.eff = eff.map(e => ({kind: e.kind, side: e.side, t: e.t, p: e.p, vr: e.vr, chg: e.chg, leg: e.leg}));
}
fs.writeFileSync(path.join(__dirname, "cache/lamps.json"), JSON.stringify(out));
const c = {}; for (const o of Object.values(out)) for (const [m, ev] of Object.entries(o.ev)) for (const e of ev) { const k = m + " " + e.kind + e.side; c[k] = (c[k] || 0) + 1; }
console.log(Object.keys(out).length, c);
