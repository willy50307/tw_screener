// node sigday.js key '{"fn":..}' [until]：印一天新訊號的燈
const fs = require("fs"), vm = require("vm"), path = require("path");
const hm = t => { const s = t % 86400; return [s / 3600 | 0, (s % 3600) / 60 | 0, s % 60].map(x => String(x).padStart(2, "0")).join(":"); };
const ctx = {console, localStorage: {getItem: () => null, setItem() {}}, document: {addEventListener() {}, querySelector: () => null, getElementById: () => null}, window: {addEventListener() {}}, addEventListener() {}, $: () => null, qHM: hm, qNum: x => String(+(+x).toFixed(2))};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(path.join(__dirname, "../../static/daytrade.js"), "utf8") + "\n;this.__dt = {dtSlots, dtCalc, DT_DEF, dtEvTxt, DT_MODES};", ctx);
const X = ctx.__dt, day = JSON.parse(fs.readFileSync(path.join(__dirname, "cache/ticks.json"), "utf8"));
const [key, sig, until = "13:30"] = process.argv.slice(2), v = day[key], sl = X.dtSlots(v.ticks), [uh, um] = until.split(":").map(Number);
X.DT_MODES.tst = {name: "測", seg: 50, o: {n: 5, vp: 0.5, mv: 0.6, ps: 0.5}, i: {n: 3, vp: 0, mv: 1.0, ps: 0}, tier: {w: 45, a: 2, b: 2, e: 1, W: 10}, sig: JSON.parse(sig)};
const r = X.dtCalc(sl, sl[sl.length - 1][0] + 10, {...X.DT_DEF, lamp: true, mode: "tst"}, v.ref);
for (const e of r.ev) if (e.side === "o" && e.t % 86400 <= uh * 3600 + um * 60) console.log(X.dtEvTxt(e, ""));
