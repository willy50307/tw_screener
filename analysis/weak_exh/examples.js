// 列出新模式在 12/14、12/11 的買盤燈文字（跟畫面上那列一樣），對照舊的平衡・分級
const fs = require("fs"), vm = require("vm"), path = require("path");
const hm = t => { const s = t % 86400; return [s / 3600 | 0, (s % 3600) / 60 | 0, s % 60].map(x => String(x).padStart(2, "0")).join(":"); };
const ctx = {console, localStorage: {getItem: () => null, setItem() {}}, document: {addEventListener() {}, querySelector: () => null, getElementById: () => null},
             window: {addEventListener() {}}, addEventListener() {}, $: () => null, qHM: hm, qNum: x => String(x)};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(path.join(__dirname, "../../static/daytrade.js"), "utf8") + "\n;this.__dt = {dtSlots, dtCalc, DT_DEF, dtEvTxt};", ctx);
const X = ctx.__dt, day = JSON.parse(fs.readFileSync(path.join(__dirname, "cache/ticks.json"), "utf8"));
for (const [key, v] of Object.entries(day)) {
  if (!/^2026121[14]/.test(key)) continue;
  const slots = X.dtSlots(v.ticks), now = slots[slots.length - 1][0] + 10, lines = [];
  for (const m of ["balt", "balp"]) {
    const r = X.dtCalc(slots, now, {...X.DT_DEF, lamp: true, mode: m}, v.ref);
    for (const e of r.ev) if (e.side === "o" && (e.kind === "exh" || e.kind === "weak")) lines.push([e.t, X.dtEvTxt(e, `${v.name}(${key.slice(9)})`)]);
  }
  if (lines.some(l => l[1].includes("買盤竭盡［平衡・推比"))) { console.log("==", key); lines.sort((a, b) => a[0] - b[0]).forEach(l => console.log(l[1])); }
}
