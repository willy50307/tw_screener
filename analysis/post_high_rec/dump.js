// 用 static/daytrade.js 原封不動算燈號 → cache/lamps.json（每檔日：5 秒格＋各模式買盤/賣盤事件）
const fs = require("fs"), vm = require("vm"), path = require("path");
const ctx = {console, localStorage: {getItem: () => null, setItem() {}}, document: {addEventListener() {}, querySelector: () => null, getElementById: () => null},
             window: {addEventListener() {}}, addEventListener() {}, $: () => null};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(path.join(__dirname, "../../static/daytrade.js"), "utf8") + "\n;this.__dt = {dtSlots, dtCalc, DT_DEF, DT_MODES};", ctx);
const X = ctx.__dt, day = JSON.parse(fs.readFileSync(path.join(__dirname, "cache/ticks.json"), "utf8"));
const modes = Object.keys(X.DT_MODES), out = {};
let i = 0;
for (const [key, v] of Object.entries(day)) {
  const slots = X.dtSlots(v.ticks), now = slots[slots.length - 1][0] + 10;
  const o = out[key] = {ref: v.ref, name: v.name, slots: slots.map(s => [s[0], s[4], s[7], s[8], s[3], s[1], s[2]]), ev: {}};
  for (const m of modes) {
    const r = X.dtCalc(slots, now, {...X.DT_DEF, lamp: true, mode: m}, v.ref);
    o.ev[m] = r.ev.filter(e => e.side && (e.kind === "exh" || e.kind === "weak")).map(e => [e.side, e.kind, e.t, e.p, e.muted ? 1 : 0]);
  }
  if (++i % 50 === 0) console.log(i);
}
fs.writeFileSync(path.join(__dirname, "cache/lamps.json"), JSON.stringify(out));
console.log("done", Object.keys(out).length);
