// 每顆買盤基本燈的推比特徵（JS 算的）→ cache/feat_<base>.json
const fs = require("fs"), vm = require("vm"), path = require("path");
const ctx = {console, localStorage: {getItem: () => null, setItem() {}}, document: {addEventListener() {}, querySelector: () => null, getElementById: () => null}, window: {addEventListener() {}}, addEventListener() {}, $: () => null};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(path.join(__dirname, "../../static/daytrade.js"), "utf8") + "\n;this.__dt = {dtSlots, dtCalc, DT_DEF, DT_MODES};", ctx);
const X = ctx.__dt, day = JSON.parse(fs.readFileSync(path.join(__dirname, "cache/ticks.json"), "utf8"));
for (const base of ["balpw", "strictp"]) {
  X.DT_MODES.dbg = {...X.DT_MODES[base], name: "dbg", push: {exh: [{leg: [-99]}], weak: {}, dd: 0}};
  const out = [];
  for (const [key, v] of Object.entries(day)) {
    const sl = X.dtSlots(v.ticks), r = X.dtCalc(sl, sl[sl.length - 1][0] + 10, {...X.DT_DEF, lamp: true, mode: "dbg"}, v.ref);
    for (const e of r.ev) if (e.pushX) out.push({key, t: e.t, p: e.p, ...Object.fromEntries(Object.entries(e.pushX).map(([k, x]) => [k, Number.isFinite(x) ? x : null]))});
  }
  fs.writeFileSync(path.join(__dirname, `cache/feat_${base}.json`), JSON.stringify(out)); console.log(base, out.length);
}
