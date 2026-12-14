// 印某檔某天所有平衡基本燈（買盤）的推比特徵：node feat_at.js 20261214_3105 9:20 9:35 [base]
const fs = require("fs"), vm = require("vm"), path = require("path");
const ctx = {console, localStorage: {getItem: () => null, setItem() {}}, document: {addEventListener() {}, querySelector: () => null, getElementById: () => null}, window: {addEventListener() {}}, addEventListener() {}, $: () => null};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(path.join(__dirname, "../../static/daytrade.js"), "utf8") + "\n;this.__dt = {dtSlots, dtCalc, DT_DEF, DT_MODES};", ctx);
const X = ctx.__dt, day = JSON.parse(fs.readFileSync(path.join(__dirname, "cache/ticks.json"), "utf8"));
const [key, a, b, base = "balpw"] = process.argv.slice(2), tm = s => { const [h, m] = s.split(":"); return h * 3600 + m * 60; };
X.DT_MODES.dbg = {...X.DT_MODES[base], name: "dbg", push: {exh: [{leg: [-99]}], weak: {}, dd: 0}};
const v = day[key], sl = X.dtSlots(v.ticks), hm = t => { const s = t % 86400; return `${s / 3600 | 0}:${String((s % 3600) / 60 | 0).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`; };
const r = X.dtCalc(sl, sl[sl.length - 1][0] + 10, {...X.DT_DEF, lamp: true, mode: "dbg"}, v.ref);
for (const e of r.ev) if (e.pushX && e.t % 86400 >= tm(a) && e.t % 86400 <= tm(b)) {
  const f = e.pushX; console.log(hm(e.t), e.p, Object.fromEntries(["leg", "k", "mv", "bigMv", "lastMv", "effR", "volR", "lastR", "newhi", "gapHi", "pb", "dayHi", "vwap", "speed", "strong"].map(k => [k, typeof f[k] === "number" ? +f[k].toFixed(2) : f[k]])), "vol", e.vol);
}
