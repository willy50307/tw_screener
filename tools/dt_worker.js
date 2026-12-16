// 當沖神器的燈號引擎（static/daytrade.js）搬到後端跑：dcnotify.py 開這支 node 子程序，一行 JSON 進、一行 JSON 出。
// 跟網頁用同一份 daytrade.js（不另外抄一份），網頁改了模式，推播也跟著改。
// 輸入：{"id": 1, "slots": [...], "ref": 昨收, "now": 秒, "modes": ["p13", "p13a"]}
// 輸出：{"id": 1, "ev": {"p13": [{t, kind, side, p, muted}], ...}}；壞掉回 {"id": 1, "error": "..."}
const fs = require("fs"), path = require("path"), vm = require("vm"), readline = require("readline");

const src = fs.readFileSync(path.join(__dirname, "..", "static", "daytrade.js"), "utf8");
const noop = () => {};
const ctx = {console, Math, Date, JSON, Infinity, NaN, Set, Map, Array, Object, Number, String,
             document: {addEventListener: noop, querySelector: () => null, getElementById: () => null}, window: {}};
vm.createContext(ctx);
vm.runInContext(src + "\n;globalThis.__dt = {dtCalc, DT_MODES, DT_DEF};", ctx, {filename: "daytrade.js"});
const {dtCalc, DT_MODES, DT_DEF} = ctx.__dt;

const rl = readline.createInterface({input: process.stdin});
rl.on("line", line => {
  let req;
  try { req = JSON.parse(line); } catch (e) { return; }
  const out = {id: req.id, ev: {}};
  try {
    if (req.cmd === "modes") {
      out.modes = Object.entries(DT_MODES).map(([k, m]) => [k, m.name]);
    } else {
      for (const m of req.modes || []) {
        if (!DT_MODES[m]) continue;
        const r = dtCalc(req.slots || [], req.now, {...DT_DEF, lamp: true, sound: false, mode: m}, req.ref || null);
        out.ev[m] = r.ev.filter(e => e.kind === "exh").map(e => ({t: e.t, kind: e.kind, side: e.side, p: e.p, muted: e.muted || null}));
      }
    }
  } catch (e) { out.error = String(e && e.stack || e); }
  process.stdout.write(JSON.stringify(out) + "\n");
});
