// static/daytrade.js 原封不動算 p13a 燈 → cache/lamps.json、cache/slots.json（5 秒 [t,價,高,低]）
const fs = require("fs"), vm = require("vm"), path = require("path");
const ctx = {console, localStorage: {getItem: () => null, setItem() {}}, document: {addEventListener() {}, querySelector: () => null, getElementById: () => null},
             window: {addEventListener() {}}, addEventListener() {}, $: () => null};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(path.join(__dirname, "../../static/daytrade.js"), "utf8") + "\n;this.__dt = {dtSlots, dtCalc, DT_DEF, DT_MODES};", ctx);
const X = ctx.__dt, day = JSON.parse(fs.readFileSync(path.join(__dirname, "cache/ticks.json"), "utf8"));
const out = {}, sl = {}; let i = 0;
for (const [key, v] of Object.entries(day)) {
  const slots = X.dtSlots(v.ticks), now = slots[slots.length - 1][0] + 10;
  sl[key] = {ref: v.ref, name: v.name, slots: slots.map(s => [s[0], s[4], s[7], s[8]])};
  const r = X.dtCalc(slots, now, {...X.DT_DEF, lamp: true, mode: "p13a"}, v.ref);
  out[key] = r.ev.filter(e => e.side === "o" && e.kind === "exh").map(e => [e.t, e.p]);
  if (++i % 50 === 0) console.log(i);
}
fs.writeFileSync(path.join(__dirname, "cache/lamps.json"), JSON.stringify(out));
fs.writeFileSync(path.join(__dirname, "cache/slots.json"), JSON.stringify(sl));
console.log("done", Object.values(out).reduce((a, b) => a + b.length, 0));
