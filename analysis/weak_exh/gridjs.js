// node gridjs.js configs.json out.json：把一批模式設定塞進 DT_MODES，全部檔日跑一遍，只留買盤 轉弱/竭盡
const fs = require("fs"), vm = require("vm"), path = require("path");
const ctx = {console, localStorage: {getItem: () => null, setItem() {}}, document: {addEventListener() {}, querySelector: () => null, getElementById: () => null},
             window: {addEventListener() {}}, addEventListener() {}, $: () => null};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(path.join(__dirname, "../../static/daytrade.js"), "utf8") + "\n;this.__dt = {dtSlots, dtCalc, DT_DEF, DT_MODES};", ctx);
const X = ctx.__dt, day = JSON.parse(fs.readFileSync(path.join(__dirname, "cache/ticks.json"), "utf8"));
const cfgs = JSON.parse(fs.readFileSync(process.argv[2], "utf8")), out = {};
const BASE = {bal: {seg: 50, o: {n: 5, vp: 0.5, mv: 0.6, ps: 0.5}, i: {n: 3, vp: 0, mv: 1.0, ps: 0}},
              strict: {seg: 0, o: {n: 5, vp: 0.5, mv: 0.8, ps: 0.5}, i: {n: 5, vp: 1, mv: 0.6, ps: 0}},
              xg: {seg: 0, o: {n: 5, vp: 1, mv: 0, ps: 0}, i: {n: 5, vp: 1, mv: 0, ps: 0}}};
const SL = Object.fromEntries(Object.entries(day).map(([k, v]) => [k, X.dtSlots(v.ticks)]));
for (const [id, c] of Object.entries(cfgs)) {
  X.DT_MODES["g_" + id] = {name: id, ...BASE[c.base], tier: {w: 45, a: 2, b: 2, e: 1, W: 10}, ...(c.sig ? {sig: c.sig} : {push: c.push})};
  const ev = [];
  for (const [key, v] of Object.entries(day)) {
    const slots = SL[key], now = slots[slots.length - 1][0] + 10;
    for (const e of X.dtCalc(slots, now, {...X.DT_DEF, lamp: true, mode: "g_" + id}, v.ref).ev)
      if (e.side === "o" && (e.kind === "exh" || e.kind === "weak")) ev.push([key, e.kind, e.t, e.confX ? 1 : 0]);
  }
  out[id] = ev;
}
fs.writeFileSync(process.argv[3], JSON.stringify(out));
console.log(Object.keys(out).length, "configs");
