// 每天 cache/tk/<day>.json → cache/lp/<day>.json {key:{lamps:[[t,p]], slots:[[t,價,高,低]]}}，燈＝推13a（static/daytrade.js 原封不動）
const fs = require("fs"), vm = require("vm"), path = require("path");
const ctx = {console, localStorage: {getItem: () => null, setItem() {}}, document: {addEventListener() {}, querySelector: () => null, getElementById: () => null},
             window: {addEventListener() {}}, addEventListener() {}, $: () => null};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(path.join(__dirname, "../../static/daytrade.js"), "utf8") + "\n;this.__dt = {dtSlots, dtCalc, DT_DEF};", ctx);
const X = ctx.__dt, TK = path.join(__dirname, "cache/tk"), LP = path.join(__dirname, "cache/lp");
for (const f of fs.readdirSync(TK).sort()) {
  const fo = path.join(LP, f);
  if (fs.existsSync(fo) && f < "20261216") continue;
  const day = JSON.parse(fs.readFileSync(path.join(TK, f), "utf8")), out = {};
  for (const [key, v] of Object.entries(day)) {
    const slots = X.dtSlots(v.ticks), now = slots[slots.length - 1][0] + 10;
    const r = X.dtCalc(slots, now, {...X.DT_DEF, lamp: true, mode: "p13a"}, v.ref);
    out[key] = {ref: v.ref, name: v.name, lamps: r.ev.filter(e => e.side === "o" && e.kind === "exh").map(e => [e.t, e.p]),
                slots: slots.map(s => [s[0], s[4], s[7], s[8], s[1], s[2], s[3]])};
  }
  fs.writeFileSync(fo, JSON.stringify(out));
  console.log(f, Object.keys(out).length, Object.values(out).reduce((a, b) => a + b.lamps.length, 0));
}
