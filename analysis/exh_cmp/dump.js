// 用 static/daytrade.js 原封不動算全部模式的燈號（整天一次算；燈只用當下以前的資料，跟盤中逐格算相同）
// node dump.js → cache/lamps.json（ev）、cache/slots.json（5 秒價）
const fs = require("fs"), vm = require("vm"), path = require("path");
const src = path.join(__dirname, "../../static/daytrade.js");
const ctx = {console, localStorage: {getItem: () => null, setItem() {}}, document: {addEventListener() {}, querySelector: () => null, getElementById: () => null},
             window: {addEventListener() {}}, addEventListener() {}, $: () => null};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(src, "utf8") + "\n;this.__dt = {dtSlots, dtCalc, DT_DEF, DT_MODES};", ctx);
const X = ctx.__dt, day = JSON.parse(fs.readFileSync(path.join(__dirname, "cache/ticks.json"), "utf8"));
const modes = Object.keys(X.DT_MODES), out = {}, sl = {}, names = {};
for (const m of modes) names[m] = X.DT_MODES[m].name;
let i = 0; const t0 = Date.now();
for (const [key, v] of Object.entries(day)) {
  const slots = X.dtSlots(v.ticks), now = slots[slots.length - 1][0] + 10;
  sl[key] = {ref: v.ref, name: v.name, slots: slots.map(s => [s[0], s[4], s[7], s[8]])};
  const o = out[key] = {};
  for (const m of modes) {
    const r = X.dtCalc(slots, now, {...X.DT_DEF, lamp: true, mode: m}, v.ref);
    o[m] = r.ev.filter(e => e.side === "o" || e.side === "i").map(e => [e.kind, e.side, e.t, e.p, e.muted ? 1 : 0]);
  }
  if (++i % 20 === 0) console.log(i, Object.keys(day).length, ((Date.now() - t0) / 1000).toFixed(0) + "s");
}
fs.writeFileSync(path.join(__dirname, "cache/lamps.json"), JSON.stringify({names, ev: out}));
fs.writeFileSync(path.join(__dirname, "cache/slots.json"), JSON.stringify(sl));
const c = {}; for (const o of Object.values(out)) for (const [m, ev] of Object.entries(o)) for (const e of ev) { const k = e[0] + e[1]; c[k] = (c[k] || 0) + 1; }
console.log("done", c);
