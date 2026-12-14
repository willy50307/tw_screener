// node examples2.js key mode xgate：印這檔這天 買／賣 轉弱竭盡的文字（被交叉過濾擋掉的會標出）
const fs = require("fs"), vm = require("vm"), path = require("path");
const hm = t => { const s = t % 86400; return [s / 3600 | 0, (s % 3600) / 60 | 0, s % 60].map(x => String(x).padStart(2, "0")).join(":"); };
const ctx = {console, localStorage: {getItem: () => null, setItem() {}}, document: {addEventListener() {}, querySelector: () => null, getElementById: () => null}, window: {addEventListener() {}}, addEventListener() {}, $: () => null, qHM: hm, qNum: x => String(x)};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(path.join(__dirname, "../../static/daytrade.js"), "utf8") + "\n;this.__dt = {dtSlots, dtCalc, DT_DEF, dtEvTxt, DT_MODES};", ctx);
const X = ctx.__dt, day = JSON.parse(fs.readFileSync(path.join(__dirname, "cache/ticks.json"), "utf8"));
const [key, mode, xg = "none", until = "10:00"] = process.argv.slice(2), v = day[key], sl = X.dtSlots(v.ticks);
const [uh, um] = until.split(":").map(Number);
const r = X.dtCalc(sl, sl[sl.length - 1][0] + 10, {...X.DT_DEF, lamp: true, mode, xgate: xg}, v.ref);
console.log("==", key, X.DT_MODES[mode].name, "交叉:", xg);
for (const e of r.ev) if ((e.kind === "exh" || e.kind === "weak") && e.t % 86400 <= uh * 3600 + um * 60) console.log(X.dtEvTxt(e, "") + (e.muted ? `（${e.muted}・不叫）` : ""));
