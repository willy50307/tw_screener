// 全部模式 × 99 檔日：各種訊號出現次數（交叉 = 不過濾，另算 換邊門檻2% 擋掉幾顆）→ out/signal_counts.json
const fs = require("fs"), vm = require("vm"), path = require("path");
const ctx = {console, localStorage: {getItem: () => null, setItem() {}}, document: {addEventListener() {}, querySelector: () => null, getElementById: () => null}, window: {addEventListener() {}}, addEventListener() {}, $: () => null};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(path.join(__dirname, "../../static/daytrade.js"), "utf8") + "\n;this.__dt = {dtSlots, dtCalc, DT_DEF, DT_MODES};", ctx);
const X = ctx.__dt, day = JSON.parse(fs.readFileSync(path.join(__dirname, "cache/ticks.json"), "utf8"));
const SL = Object.fromEntries(Object.entries(day).map(([k, v]) => [k, X.dtSlots(v.ticks)])), out = {};
for (const [m, M] of Object.entries(X.DT_MODES)) {
  const c = {name: M.name, days: 0}, add = k => c[k] = (c[k] || 0) + 1;
  for (const [key, v] of Object.entries(day)) {
    const sl = SL[key], now = sl[sl.length - 1][0] + 10; c.days++;
    for (const e of X.dtCalc(sl, now, {...X.DT_DEF, lamp: true, mode: m}, v.ref).ev) add((e.side || "-") + ":" + (e.kind || (e.bar ? e.bar : "?")));
    if (M.seg != null) for (const e of X.dtCalc(sl, now, {...X.DT_DEF, lamp: true, mode: m, xgate: "h2"}, v.ref).ev) if (e.muted) add("muted");
  }
  out[m] = c; console.log(m, JSON.stringify(c));
}
fs.writeFileSync(path.join(__dirname, "out/signal_counts.json"), JSON.stringify(out, null, 1));
