// a 版：cache/daytrade_a.js（研究副本）＋ 8 個基底模式 × 變化 → cache/lamps_a.json
const fs = require("fs"), vm = require("vm"), path = require("path");
const ctx = {console, localStorage: {getItem: () => null, setItem() {}}, document: {addEventListener() {}, querySelector: () => null, getElementById: () => null},
             window: {addEventListener() {}}, addEventListener() {}, $: () => null};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(path.join(__dirname, "cache/daytrade_a.js"), "utf8") + "\n;this.__dt = {dtSlots, dtCalc, DT_DEF, DT_MODES};", ctx);
const X = ctx.__dt, day = JSON.parse(fs.readFileSync(path.join(__dirname, "cache/ticks.json"), "utf8"));
const BASE = ["p15", "p10", "p19", "p28", "p03", "p13", "p09", "p25"];
const VARS = JSON.parse(fs.readFileSync(path.join(__dirname, "cache/vars_a.json"), "utf8"));   // [{id, rs, a2, vpf, rearm}]
const modes = [...BASE];
for (const b of BASE) for (const v of VARS) {
  const m = JSON.parse(JSON.stringify(X.DT_MODES[b], (k, val) => val));
  if (X.DT_MODES[b].push && X.DT_MODES[b].push.score) m.push.score = X.DT_MODES[b].push.score;
  m.tier = {...m.tier}; if (v.rs != null) m.tier.rs = v.rs; if (v.a2 != null) m.tier.a2 = v.a2; if (v.vpf != null) m.vpf = v.vpf;
  if (v.vwg != null) m.tier.vwg = v.vwg;
  if (v.rx && m.push.exh) m.push.exh = [...m.push.exh, {dayHi: [1.5, null], leg: [v.a2 || 2.5, null], k: [2, null], vwap: [v.vwg != null ? -v.vwg : null, null], newhi: [0.0501, null]}];
  if (v.armx && m.push.conf && Array.isArray(m.push.conf.arm)) {
    const c = {dayHi: [1.5, null], leg: [v.armx.L, null], vwap: [v.armx.g != null ? -v.armx.g : null, null]};
    if (b === "p28") Object.assign(c, {mv: [v.armx.mv, null], big: [1, null]}); else Object.assign(c, {k: [2, null]});
    m.push.conf = {...m.push.conf, arm: [...m.push.conf.arm, c]};
  }
  if (m.push.conf && v.rearm != null) m.push.conf = {...m.push.conf, rearm: v.rearm};
  m.name = b + "a_" + v.id; X.DT_MODES[m.name] = m; modes.push(m.name);
}
const only = process.argv[2] ? new Set(process.argv[2].split(",")) : null;
const out = {}; let i = 0; const t0 = Date.now();
for (const [key, v] of Object.entries(day)) {
  const slots = X.dtSlots(v.ticks), now = slots[slots.length - 1][0] + 10, o = out[key] = {};
  for (const m of modes) {
    if (only && !only.has(m)) continue;
    const r = X.dtCalc(slots, now, {...X.DT_DEF, lamp: true, mode: m}, v.ref);
    o[m] = r.ev.filter(e => e.side === "o" && (e.kind === "exh" || e.kind === "weak")).map(e => [e.kind, e.side, e.t, e.p, 0]);
  }
  if (++i % 40 === 0) console.log(i, ((Date.now() - t0) / 1000).toFixed(0) + "s");
}
fs.writeFileSync(path.join(__dirname, process.argv[3] || "cache/lamps_a.json"), JSON.stringify({ev: out}));
console.log("done", modes.length);
