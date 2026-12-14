// ---------- 當沖神器（五格看盤每格上面那條）----------
// 仿權證小哥「當沖飆股神手」的想法（2026-11-29）：
//   每 5 秒一格，比這 5 秒的外盤量（成交在賣價以上 = 買方主動）跟內盤量（成交在買價以下 = 賣方主動），
//   多的那邊算這格的方向；同方向連著出現 → 連外次／連內次 +1，連量 = 這段連續期間的總成交量。
//   紅 = 外盤、綠 = 內盤（不是漲跌）。外內一樣多、或這 5 秒沒成交的格子不算，也不會打斷連續。
//   反方向的零星插單不會打斷（量打斷，見 dtCalc）。
//   2026-11-29 改：主角是即時原始數字（連次／連量分子分母、均量比、週轉率）跟每一段的紀錄（可匯出 CSV 自己統計）；
//   下面的點燈／竭盡改成輔助，預設關（最上面那列「點燈提醒」打勾才有）。
//   點燈：連次 ≥ N 而且 均量比 ≥ M（這段每格平均量 ÷ 這檔今天到目前每 5 秒平均量）→ 連次、連量一起框起來。
//         只有爆量、連次還不夠 → 連量畫圈圈。
//   竭盡：亮著的紅燈被一格內盤打斷 = 買盤竭盡（多單出場／找空點）；綠燈被外盤打斷 = 賣盤竭盡。
//   收盤集合競價那筆自己算一格。只是提醒工具，不會下單。
// 2026-12-04 加（willy 錄的小哥 7/11 直播確認原版定義）：
//   原版：連次有正負，每 5 秒外盤多 +1、內盤多 −1，只要一格反方向贏就翻號（= 打斷門檻 0%），勾「原版」就是這套。
//   三個提早警示（點燈提醒打勾才有）：
//     （大單、漲不動都只在已經點燈的段提醒；沒點燈的段照樣記在紀錄表／CSV）
//     大單：連外期間某一筆內盤成交 ≥ max(大單張數, 這段每格平均量 × 倍數)，就算那格外盤還是贏也提醒（拉上去有人倒大單）；連內期間反過來看外盤大單（有人承接）。
//     漲不動／跌不動：這段已經連到點燈的次數，主動方還在贏，但連續 N 格沒創新高（連內 = 沒創新低）。
//     竭盡強度：翻號那幾格的量 ÷ 這段每格平均量，越大越像真的竭盡（環宇-KY(4991) 7/11 −1 次 390 張那種）。
// 2026-12-14 加「竭盡模式」（willy：現行／平衡／嚴格／小哥式自己切換；回推報告 analysis/竭盡燈號回推_連次連量與五檔_20261214.pdf）：
//   現行 = 上面那套（連次 ≥ N 且 均量比 ≥ M 點燈，亮著的段翻號 = 竭盡）。
//   其他三種：這段每出現一格反方向格就檢查（只用那一刻以前的數字）——
//     連次 ≥ n、連量占今日 ≥ vp%（這段連量 ÷ 今天到現在總量，扣開盤集合競價那格）、
//     推幅 ≥ mv%（這段從起點推到最高／最低，以昨收算）、竭盡強度 ≥ ps（這格起累積的反向量 ÷ 這段每格平均量）→ 竭盡。
//     同一段亮過以後要再創新高（連內 = 新低）才會再亮。條件裡除了竭盡強度都到了 = 點燈框起來（不叫）。
//   切段：平衡 = 量打斷 50%；嚴格、小哥式 = 原版一格就翻號（這時「原版」「打斷%」的設定不作用）。
// 只算「已經走完」的 5 秒格，正在跑的那 5 秒不算，燈號才不會一下亮一下滅。
const DT_SEC = 5;
const DT_WAVE_N = 5;   // 連次至少這麼多才算一波（第幾波、量比上波用）
const DT_DEF = {n: 10, m: 3, sound: true, on: true, lamp: false, minN: 3, brk: 50, win: 30, orig: false, bigQ: 50, bigX: 1, stall: 6, mode: "now"};   // brk/win = 反方向累積到最近 win 秒量的 brk% 才打斷   // lamp = 點燈／竭盡提醒（輔助，預設關）；minN = 下面紀錄只列連次 ≥ 幾的段
// 竭盡模式：seg = 切段的打斷 %（null = 用畫面上的原版／打斷設定）；o = 買盤竭盡（連外被打斷）、i = 賣盤竭盡（連內被打斷）的門檻
const DT_SCORE_BAL = {"F": ["leg", "k", "effR", "volR", "newhi", "lastR", "mv", "vp", "str", "minute", "chg", "pb", "gapHi", "dayHi", "vwap", "speed", "tleg", "volX", "runR", "n"], "L": ["k", "effR", "volR", "lastR", "vp", "str", "speed", "volX", "n"], "fill": [3.1914893617021227, 4.0, 1.0, 1.0, 0.4098360655737666, 1.0, 1.107011070110701, 2.7275246427299, 1.153846153846154, 45.0, 0.6968641114982579, 1.3440860215053763, -0.4098360655737666, 1.7571884984025559, 0.48645720547401805, 0.5714285714285714, 18.5, 0.775, 0.375, 15.0], "mu": [3.9174953985391183, 1.293890543212773, 0.15304082252191378, -0.39430157016217227, 0.7877174099851924, 0.3438975767284536, 1.4270030316099904, 1.2261176216949319, 0.37312728245723786, 34.57606679035249, 0.9307773703230554, 1.5855804907791566, -0.4496064793229897, 2.5710962799464077, 0.520416049961243, -0.5707776168201688, 22.564471243042675, -0.23711316573245667, 0.40685691716266953, 2.787296167174796], "sd": [1.7240849683891444, 0.7815626543030801, 0.6443515655639275, 1.0700659958328, 1.0400647523263336, 0.7331479368762978, 0.8287469427387316, 1.306725957698211, 0.7604540062106093, 17.756276782814766, 4.631232190140331, 1.0862682719107073, 1.4678815635396727, 2.9717242962320833, 2.081035062205519, 0.6971884935778783, 15.214428992586935, 0.6125736217953536, 0.21431563735515827, 0.6208186445832771], "w": [0.08373989007327681, 0.22494417591688243, -0.12707368696971533, 0.3855514362747794, -0.19475904434468774, -0.08941992291446588, 0.21008355089247793, -0.03752538961058043, -0.05666936128952623, -0.180793996864427, -0.16702906414780683, 0.10749866745242168, -0.4280478837625906, 0.2675556232223467, 0.35663988510155215, 0.2542508529098068, -0.16052051506088266, -0.06333493462326352, -0.2434595338353577, 0.1376362284923043], "b": -1.312328563986842};   // 推比評分模式的 logistic 權重（analysis/weak_exh/fitjs.py）
const DT_MODES = {
  now:    {name: "現行", seg: null, tip: "連次≥N 且 均量比≥M 點燈，亮著的段翻號 = 竭盡（原本的做法）"},
  bal:    {name: "平衡", seg: 50, o: {n: 5, vp: 0.5, mv: 0.6, ps: 0.5}, i: {n: 3, vp: 0, mv: 1.0, ps: 0},
           tip: "量打斷50%切段。買盤竭盡：連外≥5、占今日≥0.5%、推幅≥0.6%、竭盡強度≥0.5；賣盤竭盡：連內≥3、推幅≥1%。回推：精準約46%、抓到大轉折約70%，每檔每天約13次"},
  strict: {name: "嚴格", seg: 0, o: {n: 5, vp: 0.5, mv: 0.8, ps: 0.5}, i: {n: 5, vp: 1, mv: 0.6, ps: 0},
           tip: "一格翻號切段。買盤竭盡：連外≥5、占今日≥0.5%、推幅≥0.8%、竭盡強度≥0.5；賣盤竭盡：連內≥5、占今日≥1%、推幅≥0.6%。回推：精準約63%、每檔每天約2次"},
  xg:     {name: "小哥式", seg: 0, o: {n: 5, vp: 1, mv: 0, ps: 0}, i: {n: 5, vp: 1, mv: 0, ps: 0},
           tip: "一格翻號切段，不看推幅：連次≥5、占今日≥1% 的段被一格反方向打斷就亮（富喬1815 12/10 9:07、華邦電2344 12/11 9:08 都會亮）。回推：精準約37~44%、每檔每天約9~15次"},
  // 12/14 第二批（willy：上漲中途休息就跳買盤竭盡、下跌途中一直跳賣盤竭盡不實用 → 要推了好幾段、真的推不動才亮）
  bals:   {name: "平衡・強", seg: 50, o: {n: 5, vp: 0.5, mv: 0.6, ps: 0.5}, i: {n: 3, vp: 0, mv: 1.0, ps: 0}, strong: {w: 45, a: 2, b: 2, e: 1},
           tip: "平衡模式亮的燈再篩：過去45分鐘波段已經推了≥2%、中間至少推了2段（每段回檔≥0.5%），而且同方向上一個強燈之後價格要再往前推≥1%才再亮（下跌途中不會一直跳）。回推：買盤竭盡精準約40%（平衡原本約15%，以2%大轉折算）、每檔每天約1~2次"},
  xgs:    {name: "小哥式・強", seg: 0, o: {n: 5, vp: 1, mv: 0, ps: 0}, i: {n: 5, vp: 1, mv: 0, ps: 0}, strong: {w: 45, a: 2, b: 2, e: 1},
           tip: "小哥式亮的燈再用同樣的波段條件篩（波段≥2%、推了≥2段、同方向要再推≥1%才再亮）"},
  eff:    {name: "量價背離", seg: 50, bar: "eff", tip: "看5分K（willy 思路，富喬1815 11/12）：前面幾根紅K用一定的量就推了好幾%，這根量≥前面推升K的平均量，漲幅卻不到它們的一半（收黑也算）、高點還在波段高附近 = 買盤竭盡（費力沒結果）。賣盤竭盡鏡像。5分K收盤才判斷。另外推升≥2根後第一根黑K會跳黃色「轉弱警告」"},
  conf:   {name: "量縮確認", seg: 50, bar: "conf", tip: "看1分K：45分鐘內波段≥3%、高點（低點）之後5分鐘以上沒再創高（新低），這段時間每分鐘量不到波段平均的一半、價格還在高（低）點1.5%內 = 推不動／跌不動。比較晚亮，但比較少假訊號"},
  // 12/14 第三批（willy：第一次跳先當休息／轉弱，有量價背離確認才算竭盡，避免盤中洗盤就去空）
  balt:   {name: "平衡・分級", seg: 50, o: {n: 5, vp: 0.5, mv: 0.6, ps: 0.5}, i: {n: 3, vp: 0, mv: 1.0, ps: 0}, tier: {w: 45, a: 2, b: 2, e: 1, W: 10},
           tip: "平衡模式的燈分兩級：黃「轉弱」= 平衡的燈，且波段已推≥2%、推了≥2段；紅綠「竭盡」= 平衡的燈（不論有沒有到轉弱）和量價背離（5分K費力沒結果）在10分鐘內都出現，在晚亮的那一刻跳。只有平衡的燈、沒到轉弱的不顯示。回推（買盤）：竭盡之後15分鐘內再創高0.5%的只有15~24%（沒升成竭盡的基本燈是35~44%），先跌1%勝率47~50%"},
  strictt:{name: "嚴格・分級", seg: 0, o: {n: 5, vp: 0.5, mv: 0.8, ps: 0.5}, i: {n: 5, vp: 1, mv: 0.6, ps: 0}, tier: {w: 45, a: 2, b: 2, e: 1, W: 10},
           tip: "嚴格模式的燈分兩級（轉弱／竭盡，規則同平衡・分級）。竭盡很少（每檔每天約0.2~0.4次），回推買盤竭盡勝率52~69%、之後再創高只有14~15%"},
  xgt:    {name: "小哥式・分級", seg: 0, o: {n: 5, vp: 1, mv: 0, ps: 0}, i: {n: 5, vp: 1, mv: 0, ps: 0}, tier: {w: 45, a: 2, b: 2, e: 1, W: 10},
           tip: "小哥式的燈分兩級（轉弱／竭盡，規則同平衡・分級）。回推買盤竭盡之後再創高 14~19%（沒升成竭盡的基本燈 28~43%）"},
  // 12/14 第四批（willy：分級的買盤轉弱第一次跳常常不是轉折點 → 一段拉升裡每一推跟前面推比；回推 analysis/weak_exh/）
  //   波段 = 過去 45 分最低點起；前面的推 = 波段裡已經結束的連外段（推幅 ≥0.3%）；最大推 = 前面推幅最大的那推
  //   效率比 = (這推推幅 ÷ 連量) ÷ (最大推的)；量比 = 這推連量 ÷ 最大推連量；上一推比 = 這推推幅 ÷ 上一推推幅；這推有創波段新高
  //   核心 = 波段 ≥L%、第 ≥K 推、效率比 ≤E、量比 ≥V、有創新高 → 量大推不動
  //   竭盡 = 核心（last 有設：而且這推推得沒比上一推遠）；轉弱 = 不是竭盡，但「平衡・強」那種強燈、或核心（第 ≥wk 推）
  //   買盤才用這套；賣盤照原本的分級模式（base）。同一種燈 5 分鐘內只跳一次。
  balp:   {name: "平衡・推比", seg: 50, o: {n: 5, vp: 0.5, mv: 0.6, ps: 0.5}, i: {n: 3, vp: 0, mv: 1.0, ps: 0}, tier: {w: 45, a: 2, b: 2, e: 1, W: 10},
           push: {exh: [{leg: [2.5], k: [2], effR: [null, 0.7], volR: [0.5], newhi: [0.0501], lastR: [null, 1]}], weak: {strong: true, any: [{leg: [2.5], k: [2], effR: [null, 0.7], volR: [0.5], newhi: [0.0501]}]}},
           tip: "買盤：一段拉升裡這一推跟前面推比。竭盡 = 波段≥2.5%、第≥2推、量是最大推的≥0.5倍但效率（推幅÷量）≤0.7倍、有創新高、而且推得沒比上一推遠（大單打下去拉得比上次少）；轉弱 = 其他效率變差的推、或平衡・強的燈。回推買盤竭盡在真頂附近 58~77%（平衡・分級竭盡 15~20%），之後15分再創高只 8~17%，每檔每天約0.3次。賣盤同平衡・分級"},
  balpw:  {name: "平衡・推比寬", seg: 50, o: {n: 5, vp: 0.5, mv: 0.6, ps: 0.5}, i: {n: 3, vp: 0, mv: 1.0, ps: 0}, tier: {w: 45, a: 2, b: 2, e: 1, W: 10},
           push: {exh: [{leg: [2.5], k: [2], effR: [null, 0.7], volR: [0.5], newhi: [0.0501]}], weak: {strong: true}},
           tip: "平衡・推比的寬鬆版：竭盡不看「有沒有比上一推推得遠」（較多、每檔每天約1次）；轉弱 = 平衡・強的燈但不是竭盡。回推買盤竭盡在真頂附近 43~50%、抓到真拉升頂約17%。賣盤同平衡・分級"},
  strictp:{name: "嚴格・推比", seg: 0, o: {n: 5, vp: 0.5, mv: 0.8, ps: 0.5}, i: {n: 5, vp: 1, mv: 0.6, ps: 0}, tier: {w: 45, a: 2, b: 2, e: 1, W: 10},
           push: {exh: [{leg: [2], k: [3], effR: [null, 0.7], volR: [0], newhi: [0.0501]}], weak: {strong: true, any: [{leg: [2], k: [2], effR: [null, 0.7], volR: [0], newhi: [0.0501]}]}},
           tip: "嚴格模式切段，買盤：竭盡 = 波段≥2%、第≥3推、效率≤最大推的0.7倍、有創新高；轉弱 = 嚴格・分級的轉弱燈、或第2推就效率變差的。回推買盤竭盡在真頂附近 54~65%（嚴格・分級竭盡 14~29%），每檔每天約0.5次。賣盤同嚴格・分級"},
  // 12/14 第五批：20 個推比模式（willy 要多一點模式自己篩）。回推 analysis/weak_exh/報告.md 第 6 節；燈號成績用同一套評分：
  //   頂 = 在真拉升（漲≥2% 後跌≥1.5%）的頂 ±5 分、0.6% 內；抓到 = 242 段真拉升頂被抓到幾成；前段 ≤11/13、後段 11/16~12/11。賣盤同各自的分級模式
  //   評分 = logistic（前段資料訓練），權重在 DT_SCORE_BAL
  p01: {name: "推01 平衡・背離嚴選", seg: 50, o: {n: 5, vp: 0.5, mv: 0.6, ps: 0.5}, i: {n: 3, vp: 0, mv: 1.0, ps: 0}, tier: {w: 45, a: 2, b: 2, e: 1, W: 10},
         push: {"weak": {"strong": true}, "reHi": 0.3, "exh": [{"leg": [2.5], "k": [2], "effR": [null, 0.7], "volR": [0], "newhi": [0.0501], "lastR": [null, 1]}]},
         tip: "平衡 背離嚴選：波段≥2.5 效率≤0.7 這推≤上一推。竭盡在頂：前段 62%、後段 64%；抓到真拉升頂 8%；每檔每天 0.3 次；之後15分再創高 26%、先跌1%勝率 65%、離頂中位 0.24%。轉弱 = 平衡・強那種強燈（每檔每天 1.5 次）"},
  p02: {name: "推02 平衡・評分前10%", seg: 50, o: {n: 5, vp: 0.5, mv: 0.6, ps: 0.5}, i: {n: 3, vp: 0, mv: 1.0, ps: 0}, tier: {w: 45, a: 2, b: 2, e: 1, W: 10},
         push: {"weak": {"strong": true}, "reHi": 0.3, "score": DT_SCORE_BAL, "exh": [{"leg": [2], "k": [2], "score": [0.405445172840743]}]},
         tip: "平衡 評分前10%。竭盡在頂：前段 56%、後段 69%；抓到真拉升頂 17%；每檔每天 0.8 次；之後15分再創高 43%、先跌1%勝率 64%、離頂中位 0.35%。轉弱 = 平衡・強那種強燈（每檔每天 1.1 次）"},
  p03: {name: "推03 嚴格・轉弱後確認", seg: 0, o: {n: 5, vp: 0.5, mv: 0.8, ps: 0.5}, i: {n: 5, vp: 1, mv: 0.6, ps: 0}, tier: {w: 45, a: 2, b: 2, e: 1, W: 10},
         push: {"weak": {"strong": true}, "reHi": 0.3, "conf": {"arm": "weak", "hi": "arm", "D": 0.6, "T": 3, "W": 30}},
         tip: "嚴格 確認：轉弱後回落0.6%。竭盡在頂：前段 54%、後段 74%；抓到真拉升頂 17%；每檔每天 0.7 次；之後15分再創高 36%、先跌1%勝率 59%、離頂中位 0.51%。轉弱 = 平衡・強那種強燈（每檔每天 0.7 次）"},
  p04: {name: "推04 小哥式・減速", seg: 0, o: {n: 5, vp: 1, mv: 0, ps: 0}, i: {n: 5, vp: 1, mv: 0, ps: 0}, tier: {w: 45, a: 2, b: 2, e: 1, W: 10},
         push: {"weak": {"strong": true}, "reHi": 0.3, "exh": [{"leg": [3], "k": [2], "lastR": [null, 0.7], "volR": [0.3], "newhi": [0.0501]}]},
         tip: "小哥式 減速。竭盡在頂：前段 52%、後段 56%；抓到真拉升頂 9%；每檔每天 0.4 次；之後15分再創高 37%、先跌1%勝率 61%、離頂中位 0.35%。轉弱 = 平衡・強那種強燈（每檔每天 1.2 次）"},
  p05: {name: "推05 嚴格・背離或減速", seg: 0, o: {n: 5, vp: 0.5, mv: 0.8, ps: 0.5}, i: {n: 5, vp: 1, mv: 0.6, ps: 0}, tier: {w: 45, a: 2, b: 2, e: 1, W: 10},
         push: {"weak": {"strong": true}, "reHi": 0.3, "exh": [{"leg": [2.5], "k": [2], "effR": [null, 0.7], "volR": [0], "newhi": [0.0501]}, {"leg": [2.5], "k": [2], "lastR": [null, 0.5], "volR": [0], "newhi": [0.0501]}]},
         tip: "嚴格 背離或減速。竭盡在頂：前段 50%、後段 59%；抓到真拉升頂 10%；每檔每天 0.5 次；之後15分再創高 42%、先跌1%勝率 60%、離頂中位 0.40%。轉弱 = 平衡・強那種強燈（每檔每天 0.5 次）"},
  p06: {name: "推06 嚴格・確認寬", seg: 0, o: {n: 5, vp: 0.5, mv: 0.8, ps: 0.5}, i: {n: 5, vp: 1, mv: 0.6, ps: 0}, tier: {w: 45, a: 2, b: 2, e: 1, W: 10},
         push: {"weak": {"strong": true}, "reHi": 0.3, "conf": {"arm": [{"leg": [2], "k": [2]}], "hi": "arm", "D": 0.6, "T": 3, "W": 20}},
         tip: "嚴格 確認：波段≥2第≥2推後回落0.6%。竭盡在頂：前段 59%、後段 58%；抓到真拉升頂 27%；每檔每天 1.1 次；之後15分再創高 33%、先跌1%勝率 58%、離頂中位 0.50%。轉弱 = 平衡・強那種強燈（每檔每天 0.7 次）"},
  p07: {name: "推07 平衡・評分前20%", seg: 50, o: {n: 5, vp: 0.5, mv: 0.6, ps: 0.5}, i: {n: 3, vp: 0, mv: 1.0, ps: 0}, tier: {w: 45, a: 2, b: 2, e: 1, W: 10},
         push: {"weak": {"strong": true}, "reHi": 0.3, "score": DT_SCORE_BAL, "exh": [{"leg": [2], "k": [2], "score": [0.3139695950743928]}]},
         tip: "平衡 評分前20%。竭盡在頂：前段 55%、後段 59%；抓到真拉升頂 28%；每檔每天 1.5 次；之後15分再創高 40%、先跌1%勝率 62%、離頂中位 0.38%。轉弱 = 平衡・強那種強燈（每檔每天 1.0 次）"},
  p08: {name: "推08 平衡・評分＋雙頂減速", seg: 50, o: {n: 5, vp: 0.5, mv: 0.6, ps: 0.5}, i: {n: 3, vp: 0, mv: 1.0, ps: 0}, tier: {w: 45, a: 2, b: 2, e: 1, W: 10},
         push: {"weak": {"strong": true}, "reHi": 0.3, "score": DT_SCORE_BAL, "exh": [{"leg": [2], "k": [2], "score": [0.3139695950743928]}, {"pb": [2], "mv": [1.5], "gapHi": [-0.05, 0.8], "leg": [2]}, {"leg": [2.5], "k": [2], "lastR": [null, 0.5], "volR": [0.3], "newhi": [0.0501]}]},
         tip: "平衡 評分前20%／雙頂／減速。竭盡在頂：前段 55%、後段 58%；抓到真拉升頂 31%；每檔每天 1.6 次；之後15分再創高 38%、先跌1%勝率 63%、離頂中位 0.38%。轉弱 = 平衡・強那種強燈（每檔每天 1.0 次）"},
  p09: {name: "推09 平衡・轉弱後確認", seg: 50, o: {n: 5, vp: 0.5, mv: 0.6, ps: 0.5}, i: {n: 3, vp: 0, mv: 1.0, ps: 0}, tier: {w: 45, a: 2, b: 2, e: 1, W: 10},
         push: {"weak": {"strong": true}, "reHi": 0.3, "conf": {"arm": "weak", "hi": "arm", "D": 0.5, "T": 3, "W": 30}},
         tip: "平衡 確認：轉弱後回落0.5%。竭盡在頂：前段 51%、後段 59%；抓到真拉升頂 30%；每檔每天 1.3 次；之後15分再創高 36%、先跌1%勝率 57%、離頂中位 0.44%。轉弱 = 平衡・強那種強燈（每檔每天 1.5 次）"},
  p10: {name: "推10 平衡・背離嚴選＋確認", seg: 50, o: {n: 5, vp: 0.5, mv: 0.6, ps: 0.5}, i: {n: 3, vp: 0, mv: 1.0, ps: 0}, tier: {w: 45, a: 2, b: 2, e: 1, W: 10},
         push: {"weak": {"strong": true}, "reHi": 0.3, "exh": [{"leg": [2.5], "k": [2], "effR": [null, 0.7], "volR": [0], "newhi": [0.0501], "lastR": [null, 1]}, {"pb": [2], "mv": [1.5], "gapHi": [-0.05, 0.8], "leg": [2]}], "conf": {"arm": "weak", "hi": "arm", "D": 0.6, "T": 3, "W": 30}},
         tip: "平衡 背離嚴選／雙頂＋轉弱後回落0.6%。竭盡在頂：前段 53%、後段 60%；抓到真拉升頂 36%；每檔每天 1.6 次；之後15分再創高 34%、先跌1%勝率 62%、離頂中位 0.47%。轉弱 = 平衡・強那種強燈（每檔每天 1.5 次）"},
  p11: {name: "推11 平衡・背離減速雙頂", seg: 50, o: {n: 5, vp: 0.5, mv: 0.6, ps: 0.5}, i: {n: 3, vp: 0, mv: 1.0, ps: 0}, tier: {w: 45, a: 2, b: 2, e: 1, W: 10},
         push: {"weak": {"strong": true}, "reHi": 0.3, "exh": [{"leg": [2.5], "k": [2], "effR": [null, 0.7], "volR": [0.5], "newhi": [0.0501]}, {"leg": [2.5], "k": [2], "lastR": [null, 0.5], "volR": [0.3], "newhi": [0.0501]}, {"pb": [2], "mv": [1.5], "gapHi": [-0.05, 0.8], "leg": [2]}]},
         tip: "平衡 背離／減速／雙頂。竭盡在頂：前段 53%、後段 45%；抓到真拉升頂 22%；每檔每天 1.2 次；之後15分再創高 36%、先跌1%勝率 59%、離頂中位 0.38%。轉弱 = 平衡・強那種強燈（每檔每天 1.3 次）"},
  p12: {name: "推12 嚴格・背離", seg: 0, o: {n: 5, vp: 0.5, mv: 0.8, ps: 0.5}, i: {n: 5, vp: 1, mv: 0.6, ps: 0}, tier: {w: 45, a: 2, b: 2, e: 1, W: 10},
         push: {"weak": {"strong": true}, "reHi": 0.3, "exh": [{"leg": [2.5], "k": [2], "effR": [null, 1.0], "volR": [0.5], "newhi": [0.0501]}]},
         tip: "嚴格 背離：波段≥2.5 效率≤1 量≥0.5。竭盡在頂：前段 49%、後段 57%；抓到真拉升頂 14%；每檔每天 0.7 次；之後15分再創高 42%、先跌1%勝率 55%、離頂中位 0.45%。轉弱 = 平衡・強那種強燈（每檔每天 0.4 次）"},
  p13: {name: "推13 小哥式・轉弱後確認", seg: 0, o: {n: 5, vp: 1, mv: 0, ps: 0}, i: {n: 5, vp: 1, mv: 0, ps: 0}, tier: {w: 45, a: 2, b: 2, e: 1, W: 10},
         push: {"weak": {"strong": true}, "reHi": 0.3, "conf": {"arm": "weak", "hi": "arm", "D": 0.5, "T": 3, "W": 30}},
         tip: "小哥式 確認：轉弱後回落0.5%。竭盡在頂：前段 49%、後段 63%；抓到真拉升頂 26%；每檔每天 1.2 次；之後15分再創高 34%、先跌1%勝率 60%、離頂中位 0.44%。轉弱 = 平衡・強那種強燈（每檔每天 1.3 次）"},
  p14: {name: "推14 平衡・評分後確認", seg: 50, o: {n: 5, vp: 0.5, mv: 0.6, ps: 0.5}, i: {n: 3, vp: 0, mv: 1.0, ps: 0}, tier: {w: 45, a: 2, b: 2, e: 1, W: 10},
         push: {"weak": {"strong": true}, "reHi": 0.3, "score": DT_SCORE_BAL, "conf": {"arm": [{"leg": [2], "k": [2], "score": [0.27539622269587727]}], "hi": "arm", "D": 0.5, "T": 3, "W": 20}},
         tip: "平衡 確認：評分前30%的燈後回落0.5%。竭盡在頂：前段 45%、後段 57%；抓到真拉升頂 25%；每檔每天 1.2 次；之後15分再創高 38%、先跌1%勝率 58%、離頂中位 0.45%。轉弱 = 平衡・強那種強燈（每檔每天 1.5 次）"},
  p15: {name: "推15 平衡・評分＋確認", seg: 50, o: {n: 5, vp: 0.5, mv: 0.6, ps: 0.5}, i: {n: 3, vp: 0, mv: 1.0, ps: 0}, tier: {w: 45, a: 2, b: 2, e: 1, W: 10},
         push: {"weak": {"strong": true}, "reHi": 0.3, "score": DT_SCORE_BAL, "exh": [{"leg": [2], "k": [2], "score": [0.405445172840743]}], "conf": {"arm": "weak", "hi": "arm", "D": 0.5, "T": 3, "W": 30}},
         tip: "平衡 評分前10%＋轉弱後回落。竭盡在頂：前段 51%、後段 59%；抓到真拉升頂 38%；每檔每天 1.9 次；之後15分再創高 39%、先跌1%勝率 58%、離頂中位 0.44%。轉弱 = 平衡・強那種強燈（每檔每天 1.1 次）"},
  p16: {name: "推16 嚴格・背離＋確認", seg: 0, o: {n: 5, vp: 0.5, mv: 0.8, ps: 0.5}, i: {n: 5, vp: 1, mv: 0.6, ps: 0}, tier: {w: 45, a: 2, b: 2, e: 1, W: 10},
         push: {"weak": {"strong": true}, "reHi": 0.3, "exh": [{"leg": [2.5], "k": [2], "effR": [null, 1.0], "volR": [0.5], "newhi": [0.0501]}], "conf": {"arm": [{"leg": [2], "k": [2]}], "hi": "arm", "D": 0.6, "T": 3, "W": 20}},
         tip: "嚴格 背離＋確認。竭盡在頂：前段 51%、後段 57%；抓到真拉升頂 29%；每檔每天 1.4 次；之後15分再創高 36%、先跌1%勝率 54%、離頂中位 0.50%。轉弱 = 平衡・強那種強燈（每檔每天 0.4 次）"},
  p17: {name: "推17 平衡・高潮", seg: 50, o: {n: 5, vp: 0.5, mv: 0.6, ps: 0.5}, i: {n: 3, vp: 0, mv: 1.0, ps: 0}, tier: {w: 45, a: 2, b: 2, e: 1, W: 10},
         push: {"weak": {"strong": true}, "reHi": 0.3, "exh": [{"leg": [3.5], "mv": [2], "big": [1]}]},
         tip: "平衡 高潮：波段≥3.5 這推≥2%且最大推。竭盡在頂：前段 48%、後段 50%；抓到真拉升頂 16%；每檔每天 0.9 次；之後15分再創高 52%、先跌1%勝率 55%、離頂中位 0.51%。轉弱 = 平衡・強那種強燈（每檔每天 1.1 次）"},
  p18: {name: "推18 小哥式・背離或減速", seg: 0, o: {n: 5, vp: 1, mv: 0, ps: 0}, i: {n: 5, vp: 1, mv: 0, ps: 0}, tier: {w: 45, a: 2, b: 2, e: 1, W: 10},
         push: {"weak": {"strong": true}, "reHi": 0.3, "exh": [{"leg": [3], "k": [2], "effR": [null, 0.7], "volR": [0.5], "newhi": [0.0501]}, {"leg": [3], "k": [2], "lastR": [null, 0.5], "volR": [0.3], "newhi": [0.0501]}]},
         tip: "小哥式 背離或減速。竭盡在頂：前段 44%、後段 53%；抓到真拉升頂 22%；每檔每天 1.2 次；之後15分再創高 45%、先跌1%勝率 59%、離頂中位 0.50%。轉弱 = 平衡・強那種強燈（每檔每天 0.9 次）"},
  p19: {name: "推19 平衡・背離或高潮", seg: 50, o: {n: 5, vp: 0.5, mv: 0.6, ps: 0.5}, i: {n: 3, vp: 0, mv: 1.0, ps: 0}, tier: {w: 45, a: 2, b: 2, e: 1, W: 10},
         push: {"weak": {"strong": true}, "reHi": 0.3, "exh": [{"leg": [2.5], "k": [2], "effR": [null, 0.7], "volR": [0.5], "newhi": [0.0501]}, {"leg": [3.5], "mv": [2], "big": [1]}]},
         tip: "平衡 背離或高潮。竭盡在頂：前段 48%、後段 44%；抓到真拉升頂 31%；每檔每天 1.8 次；之後15分再創高 45%、先跌1%勝率 54%、離頂中位 0.51%。轉弱 = 平衡・強那種強燈（每檔每天 0.9 次）"},
  p20: {name: "推20 平衡・背離高潮雙頂", seg: 50, o: {n: 5, vp: 0.5, mv: 0.6, ps: 0.5}, i: {n: 3, vp: 0, mv: 1.0, ps: 0}, tier: {w: 45, a: 2, b: 2, e: 1, W: 10},
         push: {"weak": {"strong": true}, "reHi": 0.3, "exh": [{"leg": [2.5], "k": [2], "effR": [null, 0.7], "volR": [0.5], "newhi": [0.0501]}, {"leg": [3.5], "mv": [2], "big": [1]}, {"pb": [2], "mv": [1.5], "gapHi": [-0.05, 0.8], "leg": [2]}]},
         tip: "平衡 背離／高潮／雙頂。竭盡在頂：前段 47%、後段 45%；抓到真拉升頂 33%；每檔每天 1.9 次；之後15分再創高 44%、先跌1%勝率 55%、離頂中位 0.51%。轉弱 = 平衡・強那種強燈（每檔每天 0.9 次）"},
};
// 量價背離、量縮確認的參數（回推結果，見 analysis/exhaust_lamp/effort.py、confirm.py）
const DT_EFF = {o: {A: 2, P: 1, V: 1.0, RR: 0.5, LB: 12}, i: {A: 2, P: 2, V: 1.0, RR: 0.5, LB: 12}};
const DT_CONF = {o: {A: 3, M: 5, R: 0.5, P: 1, N: 1.5}, i: {A: 3, M: 12, R: 0.4, P: 1, N: 1.5}};
const dtMode = (opt = dtOpt) => DT_MODES[opt.mode] || DT_MODES.now;
const dtRuns = {};   // 代號 -> {name, runs}：最近算出來的每一段，匯出 CSV 用
let dtOpt = (() => { try { return {...DT_DEF, ...JSON.parse(localStorage.getItem("dtOpt") || "{}")}; } catch(e) { return {...DT_DEF}; } })();
const dtSave = () => { try { localStorage.setItem("dtOpt", JSON.stringify(dtOpt)); } catch(e) {} };
const dtSeen = {};   // 代號 -> Set（已經提醒過的事件），第一次畫的時候舊事件全部當作看過
let dtLog = [];      // 最近的提醒（最上面那列顯示）

// 逐筆 [[秒,價,量,買,賣,…]] → 5 秒格 [[格開始秒, 外盤量, 內盤量, 總量, 最後價, 外盤最大單筆, 內盤最大單筆, 最高, 最低]]（跟 capital.slots5 一樣，重播時用）
function dtSlots(ticks){
  const by = new Map();
  for (const t of ticks) {
    const s = t[0] - t[0] % DT_SEC, [, p, q, b, a] = t;
    let o = by.get(s); if (!o) by.set(s, o = [s, 0, 0, 0, p, 0, 0, p, p]);
    if (a > 0 && p >= a) { o[1] += q; o[5] = Math.max(o[5], q); } else if (b > 0 && p <= b) { o[2] += q; o[6] = Math.max(o[6], q); }
    o[3] += q; o[4] = p; o[7] = Math.max(o[7], p); o[8] = Math.min(o[8], p);
  }
  return [...by.values()].sort((x, y) => x[0] - y[0]);
}

// 現在時間（台北時間當作 UTC 的秒數，跟逐筆一樣）
const dtNow = () => Math.floor(Date.now() / 1000 - new Date().getTimezoneOffset() * 60);

// 從 5 秒格算連次、連量、燈號、竭盡事件；now 之前走完的格子才算
// 打斷規則（2026-11-29 willy 確認「先這樣做看看」）：反方向的格子要累積到「這段最近 win/5 格（預設 6 格 = 30 秒）算進連次的量 × brk」以上才算翻轉；
// 沒到就當零星插單：這段不歸零、不加連次，插單量另外記（ins）。一路下殺時零星買單不會把綠的連次洗掉。
// 每段另外算：占比（這段裡主動方的量占幾成，含插單）、量縮比（最近 1 分鐘量 ÷ 這段平均每分鐘量）、
//            第幾波（同方向上一段被這段破低／過高就 +1，不然從 1 重算）、量比上波（這段連量 ÷ 同方向上一段連量）
function dtCalc(slots, now, opt = dtOpt, ref = null){
  const ev = [], last = {o: null, i: null}, runs = [], prev = {o: null, i: null};
  const M = dtMode(opt), MX = M.seg != null ? M : null;   // MX = 新的竭盡模式（平衡／嚴格／小哥式）
  const quiet = !!(MX && (MX.strong || MX.bar || MX.tier));   // 12/14 第二批模式：只跳竭盡（和轉弱警告），不跳大單、漲不動／跌不動
  const W = Math.max(DT_SEC, opt.win || 30), B = MX ? MX.seg / 100 : opt.orig ? 0 : (opt.brk ?? 50) / 100;   // 原版：一格反方向就翻
  let cum = 0, run = null, avg5 = null, pend = [], vOpen = null;
  const hs = [], strongLast = {o: null, i: null}, pushLast = {};
  const PX = MX && MX.push, cx = {cumV: 0, cumPV: 0, nS: 0, dayHi: -Infinity}, cf = {until: -1, H: null, tH: null, fired: false};   // 推比模式：均價線／今日高、確認型竭盡的狀態
  let prevX = null;   // hs = 走完的格子 [秒, 最高, 最低]（強弱篩選用）
  const refP = ref || (slots.length ? slots[0][4] : 0);
  const cumEx = () => cum - (vOpen || 0);   // 今天到現在總量，扣開盤集合競價那格
  const mvOf = r => refP ? (r.side === "o" ? r.hh - r.p0 : r.p0 - r.ll) / refP * 100 : 0;   // 推幅 %
  const vpOf = r => cumEx() > 0 ? r.vol / cumEx() * 100 : 0;                                // 連量占今日 %
  const mk = (side, s, p) => ({side, n: 0, vol: 0, ov: 0, iv: 0, ins: 0, insN: 0, start: s, p0: p, lo: p, hi: p, lit: false, spike: false,
                               maxRatio: null, cs: [], prevSame: prev[side], ext2: null, stallN: 0, stalled: false, big: 0, bigMax: 0});
  const add = (r, x, counted) => {   // x = [秒, 外, 內, 量, 價, 當時5秒均量, 外盤最大單筆, 內盤最大單筆, 最高, 最低]
    r.ov += x[1]; r.iv += x[2]; r.p = x[4]; r.lo = Math.min(r.lo, x[4]); r.hi = Math.max(r.hi, x[4]);
    r.hh = Math.max(r.hh ?? -Infinity, x[8] ?? x[4]); r.ll = Math.min(r.ll ?? Infinity, x[9] ?? x[4]);   // 含 5 秒內最高最低（推幅用）
    if (!counted) return;
    // 大單警示：主動方這格還是贏，但裡面有反方向的單筆大單（連外看內盤大單 = 有人倒貨；連內看外盤大單 = 有人承接）
    const opp = r.side === "o" ? x[7] : x[6], per = r.n ? r.vol / r.n : 0;
    if (opp && r.n >= Math.ceil(opt.n / 2) && opp >= Math.max(opt.bigQ, opt.bigX * per)) {
      r.big++; r.bigMax = Math.max(r.bigMax, opp);
      if (opt.lamp && !quiet && (r.lit || r.n >= opt.n)) ev.push({t: x[0], kind: "big", side: r.side, n: r.n, vol: r.vol, p: x[4], q: opp, per});
    }
    // 漲不動／跌不動：主動方還在贏，但連續幾格沒創新高（連內 = 新低）
    const hw = x[8] ?? x[4], lw = x[9] ?? x[4];
    if (r.ext2 == null || (r.side === "o" ? hw > r.ext2 : lw < r.ext2)) { r.ext2 = r.side === "o" ? hw : lw; r.stallN = 0; r.stalled = false; }
    else r.stallN++;
    r.n++; r.vol += x[3]; r.t = x[0]; r.pc = x[4]; r.avg5 = x[5]; r.cs.push([x[0], x[3]]);
    r.ratio = x[5] ? r.vol / r.n / x[5] : null;
    if (r.ratio != null) r.maxRatio = Math.max(r.maxRatio ?? 0, r.ratio);
    r.spike = r.ratio != null && r.ratio >= opt.m;
    if (MX && MX.o) {   // 新模式：反方向格以外的條件都到了 = 點燈框起來（不叫）
      const c = MX[r.side];
      r.mv = mvOf(r); r.vp = vpOf(r);
      if (opt.lamp && !r.lit && r.n >= c.n && r.vp >= c.vp && r.mv >= c.mv) r.lit = true;
    } else if (!MX && opt.lamp && !r.lit && r.n >= opt.n && r.spike) { r.lit = true; ev.push({t: x[0], kind: "lit", side: r.side, n: r.n, vol: r.vol, p: x[4], ratio: r.ratio}); }
    if (!r.stalled && r.lit && r.stallN >= opt.stall) {   // 爆量（點燈）之後才算「爆量漲不動」
      r.stalled = true;
      if (opt.lamp && !quiet) ev.push({t: x[0], kind: "stall", side: r.side, n: r.n, vol: r.vol, p: x[4], k: r.stallN, ext: r.ext2});
    }
  };
  const close = r => { dtFin(r); runs.push(r); last[r.side] = r; if (r.n >= DT_WAVE_N) prev[r.side] = r; };   // 太短的段不當「上一波」
  for (const [s, o, i, v, p, bo, bi, hw, lw] of slots) {
    if (s + DT_SEC > now) break;
    // 今天到上一格為止每 5 秒平均量：09:00 開盤到現在經過幾格（13:25~13:30 收盤集合競價前沒有成交，最多算到 13:25 再加收盤那格）
    const d9 = s - s % 86400 + 9 * 3600, el = Math.floor((Math.min(s, d9 + 16500) - d9) / DT_SEC);
    avg5 = el >= 12 && cum > 0 ? cum / el : null;   // 開盤第一分鐘還沒有基準
    if (vOpen == null) vOpen = s % 86400 <= 9 * 3600 + 5 ? v : 0;   // 開盤集合競價那格
    cum += v;
    if (MX && (MX.strong || MX.tier)) hs.push([s, hw ?? p, lw ?? p]);
    if (PX) {
      if (prevX && PX.conf && opt.lamp) dtConfStep(prevX, hs, cf, PX, refP, ev, pushLast, M.name);   // 上一格走完：確認型竭盡
      cx.cumV += v; cx.cumPV += v * p; cx.nS++; cx.dayHi = Math.max(cx.dayHi, hw ?? p); prevX = [s, p, hw ?? p, lw ?? p];
    }
    const side = o > i ? "o" : i > o ? "i" : null, x = [s, o, i, v, p, avg5, bo || 0, bi || 0, hw ?? p, lw ?? p];
    if (!side) { if (run) add(run, x, false); continue; }
    if (!run) { run = mk(side, s, p); add(run, x, true); continue; }
    if (side === run.side) {   // 同方向：前面的反方向格子沒到門檻 = 零星插單，併進這段
      for (const y of pend) { run.ins += y[3]; run.insN++; }
      pend = []; add(run, x, true); continue;
    }
    pend.push(x); add(run, x, false);
    if (MX && MX.o && opt.lamp) {   // 新模式：每一格反方向格都檢查竭盡
      const c = MX[run.side], pv = pend.reduce((a, y) => a + y[3], 0), ps = run.n && run.vol ? pv / (run.vol / run.n) : 0;
      const mv = mvOf(run), vp = vpOf(run), ext = run.side === "o" ? run.hh : run.ll;
      if (run.n >= c.n && vp >= c.vp && mv >= c.mv && ps >= c.ps && (run.exhExt == null || (run.side === "o" ? ext > run.exhExt : ext < run.exhExt))) {
        run.exhExt = ext; run.exhN = (run.exhN || 0) + 1;
        const SC = MX.strong || MX.tier, sg = SC ? dtStrong(hs, x[0], run.side, ext, refP, SC) : null;
        let emit = true, strong = false;
        if (sg) {   // 強篩選：波段幅度、推了幾段、同方向上一個強燈之後要再往前推 e%
          const q = strongLast[run.side], fwd = q == null ? Infinity : (x[4] - q) / q * 100 * (run.side === "o" ? 1 : -1);
          strong = sg.ok && fwd >= SC.e;
          if (strong) strongLast[run.side] = x[4];
          if (MX.strong) emit = strong;
        }
        if (PX && run.side === "o") {   // 推比模式（買盤）：這一推跟前面推比，決定竭盡／轉弱（條件見 DT_MODES 上面的說明）
          const f = dtPush(hs, runs, run, x[0], refP, mv, {...cx, vp, ps, n: run.n, p: x[4], strong: strong ? 1 : 0});
          if (PX.score) f.score = dtScore(f, PX.score);
          const exh = dtAny(f, PX.exh), arm = PX.conf && (PX.conf.arm === "weak" ? null : dtAny(f, PX.conf.arm));
          const kd = exh ? "exh" : (PX.weak.strong && strong) || dtAny(f, PX.weak.any) ? "weak" : null;
          if (PX.conf && (arm || (PX.conf.arm === "weak" && kd === "weak") || kd === "exh")) dtConfArm(cf, hs, x[0], PX.conf, refP);
          const pl = pushLast[kd], dd = PX.dd ?? 300;   // 同一種燈 dd 秒內只跳一次；reHi：比上一顆同種燈再高 reHi% 就可以再跳
          if (kd && !(pl != null && x[0] - pl.t <= dd && !(PX.reHi != null && x[4] >= pl.p * (1 + PX.reHi / 100)))) {
            pushLast[kd] = {t: x[0], p: x[4]};
            ev.push({kind: kd, pushX: f, leg: f.leg, push: f.k, t: x[0], side: run.side, n: run.n, vol: run.vol, p: x[4], from: run.start, fv: pv, str: ps, mv, vp, mode: M.name});
          }
        } else if (emit) ev.push({kind: MX.tier ? (strong ? "weak" : "rest") : "exh", leg: sg && sg.leg, push: sg && sg.push,t: x[0], side: run.side, n: run.n, vol: run.vol, p: x[4], from: run.start, fv: pv, str: ps, mv, vp, mode: M.name, again: run.exhN > 1});
      }
    }
    const recent = run.cs.slice(-Math.round(W / DT_SEC)).reduce((a, c) => a + c[1], 0);   // 這段最近 6 格（30 秒）算進連次的量
    if (pend.reduce((a, y) => a + y[3], 0) >= B * recent) {   // 反方向量夠大：真的翻轉
      run.ov -= pend.reduce((a, y) => a + y[1], 0); run.iv -= pend.reduce((a, y) => a + y[2], 0);   // 這幾格算給新的一段
      const pv = pend.reduce((a, y) => a + y[3], 0);
      run.flipVol = pv; run.flipStr = run.n ? pv / (run.vol / run.n) : null;   // 竭盡強度：翻號那幾格量 ÷ 這段每格平均量
      if (run.lit && !MX) ev.push({t: pend[0][0], kind: "exh", side: run.side, n: run.n, vol: run.vol, p: pend[0][4], from: run.start, fv: pv, str: run.flipStr});
      run.p = run.pc; close(run);
      run = mk(side, pend[0][0], pend[0][4]);
      for (const y of pend) add(run, y, true);
      pend = [];
    }
  }
  if (PX && prevX && PX.conf && opt.lamp) dtConfStep(prevX, hs, cf, PX, refP, ev, pushLast, M.name);
  if (run) { dtFin(run); last[run.side] = run; run.pend = pend.reduce((a, y) => a + y[3], 0); }
  if (MX && MX.tier && opt.lamp && refP) dtTier(ev, dtEffort(dtMinBars(slots, now), refP, DT_EFF).filter(e => e.kind === "exh"), MX.tier.W * 60, M.name, MX.push ? ["i"] : ["o", "i"]);   // 推比模式：買盤不走量價背離配對
  // 12/14 willy：分級模式取消「休息」這一級，只留轉弱、竭盡。休息燈內部照算（配量價背離升成竭盡要用，竭盡時間不變），只是不顯示
  if (MX && MX.tier) for (let j = ev.length - 1; j >= 0; j--) if (ev[j].kind === "rest") ev.splice(j, 1);
  if (MX && opt.lamp && opt.xgate && opt.xgate !== "none") dtGate(ev, slots, now, opt.xgate, refP);
  if (M.bar && opt.lamp && refP) {   // 看 K 棒的模式：竭盡事件另外算
    const mb = dtMinBars(slots, now);
    ev.push(...(M.bar === "eff" ? dtEffort(mb, refP, DT_EFF) : dtConfirm(mb, refP, DT_CONF)));
    ev.sort((a, b) => a.t - b.t);
  }
  return {run, last, ev, avg5, cum, runs};
}
// 強篩選：過去 w 分鐘波段幅度（極值離波段起點幾 %，以昨收算）、波段裡推了幾段（中間回檔 ≥0.5% 算新的一段）
// 分級：基本燈（休息／轉弱）跟量價背離燈 W 秒內都出現 → 竭盡（在晚亮的那一刻跳；附近 5 分鐘內的基本燈併進去不另外顯示）
function dtTier(ev, effs, W, name, sides = ["o", "i"]){
  const base = ev.filter(e => e.kind === "rest" || e.kind === "weak"), add = [], drop = new Set();
  for (const side of sides) {
    const B = base.filter(e => e.side === side), F = effs.filter(e => e.side === side), c = [];
    for (const f of F) { const b = B.filter(e => e.t + DT_SEC >= f.t - W && e.t + DT_SEC <= f.t).pop(); if (b) c.push({t: f.t, b, f}); }
    for (const b of B) { const f = F.filter(e => e.t >= b.t + DT_SEC - W && e.t < b.t + DT_SEC).pop(); if (f) c.push({t: b.t + DT_SEC, b, f}); }
    c.sort((a, b) => a.t - b.t);
    const keep = [];
    const ub = new Set(), uf = new Set();   // 每個休息／轉弱燈、每個量價背離燈只能用一次
    for (const x of c) if ((!keep.length || x.t - keep[keep.length - 1].t > 300) && !ub.has(x.b) && !uf.has(x.f)) { keep.push(x); ub.add(x.b); uf.add(x.f); }
    for (const b of B) if (keep.some(k => Math.abs(b.t + DT_SEC - k.t) <= 300)) drop.add(b);
    for (const k of keep) add.push({kind: "exh", tierX: true, side, t: k.t, p: k.t === k.f.t ? k.f.p : k.b.p, b: k.b, f: k.f, mode: name});
  }
  for (let j = ev.length - 1; j >= 0; j--) if (drop.has(ev[j])) ev.splice(j, 1);
  ev.push(...add); ev.sort((a, b) => a.t - b.t);
}
// 12/14 willy：買賣燈不要一直交叉（回推 analysis/weak_exh/gate*.py）。被擋的燈不刪，標 muted：灰字記一筆、不叫不閃
//   h2／h3 = 換邊門檻：上一顆（沒被擋的）是買盤燈，要從那之後的最高跌 ≥2%（3%）才放賣盤燈；反過來同理
//   open = 順勢：價在開盤價之上擋賣盤燈、之下擋買盤燈；openh2 = 兩個都用
const DT_XGATE = {none: "不過濾", h2: "換邊門檻2%", h3: "換邊門檻3%", open: "順勢(開盤價)", openh2: "順勢＋換邊2%"};
function dtGate(ev, slots, now, g, refP){
  const L = ev.filter(e => (e.kind === "weak" || e.kind === "exh") && (e.side === "o" || e.side === "i")).sort((a, b) => a.t - b.t);
  if (!L.length || !slots.length) return;
  const open = slots[0][4], X = g === "h3" ? 3 : g === "h2" || g === "openh2" ? 2 : null, useOpen = g === "open" || g === "openh2";
  let j = 0, hi = -Infinity, lo = Infinity, lastSide = null;
  const ref = refP || slots[0][4];
  for (const e of L) {
    while (j < slots.length && slots[j][0] <= e.t) { hi = Math.max(hi, slots[j][7] ?? slots[j][4]); lo = Math.min(lo, slots[j][8] ?? slots[j][4]); j++; }
    const p = e.p; let why = null;
    if (useOpen && ((e.side === "i" && p > open) || (e.side === "o" && p < open))) why = e.side === "i" ? "開盤價之上" : "開盤價之下";
    if (!why && X != null && lastSide && e.side !== lastSide) {
      const moved = e.side === "i" ? (hi - p) / ref * 100 : (p - lo) / ref * 100;
      if (moved < X) why = `換邊不到${X}%`;
    }
    if (why) { e.muted = why; continue; }
    lastSide = e.side; hi = p; lo = p;   // 從這顆燈起重新量
  }
}
// 推比（買盤）：波段 = 過去 45 分最低點起（同 dtStrong）；前面的推 = 波段起點之後開始、已經結束的連外段，推幅 ≥0.3%
// 回傳 leg 波段%、k 第幾推、effR 效率比、volR 量比（對最大推）、lastR 推幅比（對上一推）、newhi 這推比之前波段最高多推幾%
function dtPush(hs, runs, run, t, ref, mv, cx){
  let j0 = hs.length; while (j0 > 0 && hs[j0 - 1][0] >= t - 45 * 60) j0--;
  let a = j0; for (let j = j0; j < hs.length; j++) if (hs[j][2] < hs[a][2]) a = j;
  const low = hs[a][2], tLow = hs[a][0];
  let hh = -Infinity, pre = low, ipre = a, hrun = -Infinity;
  for (let j = a; j < hs.length; j++) { hh = Math.max(hh, hs[j][1]); if (hs[j][0] < run.start) { if (hs[j][1] > pre) { pre = hs[j][1]; ipre = j; } } else hrun = Math.max(hrun, hs[j][1]); }
  let lpb = pre; for (let j = ipre; j < hs.length && hs[j][0] <= run.start; j++) lpb = Math.min(lpb, hs[j][2]);
  if (ipre === a && !(hs[a][0] < run.start)) lpb = low;
  const P = runs.filter(r => r.side === "o" && r.start >= tLow - DT_SEC && r.t < run.start).map(r => ({mv: (r.hh - r.p0) / ref * 100, vol: r.vol})).filter(r => r.mv >= 0.3);
  const f = {leg: (hh - low) / ref * 100, k: P.length + 1, newhi: (hh - pre) / ref * 100, effR: Infinity, volR: 0, lastR: Infinity, mv, big: 1};
  if (cx) {   // 其他特徵：回檔深度、離前高、離今日高、離均價線、推升速度、波段幾分鐘、這推每格量 ÷ 今天每格平均量、這推占波段比例、開盤後幾分、漲幅
    const vw = cx.cumV > 0 ? cx.cumPV / cx.cumV : cx.p;
    Object.assign(f, {pb: (pre - lpb) / ref * 100, gapHi: (pre - hrun) / ref * 100, dayHi: (cx.dayHi - hrun) / ref * 100, vwap: (cx.p - vw) / ref * 100,
      speed: mv / Math.max((t - run.start) / 60, 0.5), tleg: (t - tLow) / 60, volX: (run.vol / Math.max(cx.n, 1)) / Math.max(cx.cumV / Math.max(cx.nS, 1), 1e-9),
      runR: mv / Math.max(f.leg, 0.1), minute: (t % 86400 - 9 * 3600) / 60, chg: (cx.p - ref) / ref * 100, vp: cx.vp, str: cx.ps, n: cx.n, strong: cx.strong});
  }
  if (P.length) {
    const big = P.reduce((m, r) => r.mv > m.mv ? r : m), last = P[P.length - 1];
    Object.assign(f, {effR: (mv / run.vol) / (big.mv / big.vol), volR: run.vol / big.vol, lastR: mv / last.mv, bigMv: big.mv, lastMv: last.mv, big: mv >= big.mv ? 1 : 0});
  }
  return f;
}
// 條件：clauses = [{特徵: [下限, 上限]}, ...]，任一條全部符合就算（下限/上限 null = 不限）
function dtAny(f, clauses){
  if (!clauses) return false;
  return clauses.some(c => Object.entries(c).every(([k, [lo, hi]]) => { const v = f[k]; return v != null && !Number.isNaN(v) && (lo == null || v >= lo) && (hi == null || v <= hi); }));
}
// 評分：logistic（前段資料訓練），特徵先取 log（L 裡的）、標準化，回傳 0~1
function dtScore(f, S){
  let z = S.b;
  S.F.forEach((k, i) => { let v = f[k]; if (v == null || !Number.isFinite(v) || (f.k === 1 && (k === "effR" || k === "volR" || k === "lastR"))) v = S.fill[i]; if (S.L.includes(k)) v = Math.log(Math.max(v, 1e-3)); v = Math.max(-50, Math.min(50, v)); z += S.w[i] * (v - S.mu[i]) / S.sd[i]; });
  return 1 / (1 + Math.exp(-z));
}
// 確認型竭盡：上膛（轉弱或指定的燈）之後 W 分鐘內，價格從高點 H 回落 D%，而且 H 是最近 T 分鐘內的高（H 之後沒再過高）→ 竭盡
//   hi: "arm" = H 從上膛那刻（前 10 分最高）起算，之後創高就跟著換；"recent" = H = 最近 T 分最高，且 H 離 45 分波段高 ≤ G%（不過高也算）
function dtConfArm(cf, hs, t, C, ref){
  cf.until = t + C.W * 60;
  if (C.hi === "recent") { cf.fired = false; return; }
  if (cf.H == null || cf.fired) { let H = -Infinity, tH = t; for (let j = hs.length - 1; j >= 0 && hs[j][0] >= t - 600; j--) if (hs[j][1] > H) { H = hs[j][1]; tH = hs[j][0]; } cf.H = H; cf.tH = tH; cf.fired = false; }
}
function dtConfStep(x, hs, cf, PX, ref, ev, pushLast, name){
  const C = PX.conf, [s, p, hw] = x;
  if (s > cf.until) { cf.H = null; return; }
  let H = cf.H, tH = cf.tH;
  if (C.hi === "recent") {
    H = -Infinity; let L = -Infinity;
    for (let j = hs.length - 1; j >= 0 && hs[j][0] >= s - 45 * 60; j--) { L = Math.max(L, hs[j][1]); if (hs[j][0] >= s - C.T * 60 && hs[j][1] > H) { H = hs[j][1]; tH = hs[j][0]; } }
    if (H < L - C.G * ref / 100) return;
  } else {
    if (H == null) return;
    if (hw > H) { cf.H = H = hw; cf.tH = tH = s; cf.fired = false; }
    if (s - tH > C.T * 60) return;
  }
  if (cf.fired || p > H - C.D * ref / 100) return;
  cf.fired = true;
  if (pushLast.exh != null && s - pushLast.exh.t <= (PX.dd ?? 300)) return;
  pushLast.exh = {t: s, p};
  ev.push({kind: "exh", confX: {H, tH, D: C.D}, t: s, side: "o", p, mode: name});
}
function dtStrong(hs, t, side, ext, ref, c){
  let j0 = hs.length; while (j0 > 0 && hs[j0 - 1][0] >= t - c.w * 60) j0--;
  if (j0 >= hs.length) return {ok: false};
  let k0 = j0;
  for (let j = j0; j < hs.length; j++) if (side === "o" ? hs[j][2] < hs[k0][2] : hs[j][1] > hs[k0][1]) k0 = j;
  const base = side === "o" ? hs[k0][2] : hs[k0][1], leg = (side === "o" ? ext - base : base - ext) / ref * 100;
  const sg = side === "o" ? 1 : -1, px = [base, ...hs.slice(k0).map(h => side === "o" ? h[1] : h[2])];
  let n = 1, e = px[0] * sg, la = null;
  for (const v0 of px.slice(1)) {
    const v = v0 * sg;
    if (v > e) { if (la != null && e - la >= Math.abs(e) * 0.5 / 100) n++; e = v; la = null; }
    else la = la == null ? v : Math.min(la, v);
  }
  return {ok: leg >= c.a && n >= c.b, leg, push: n};
}
// 5 秒格 → 1 分 K（09:00:05 起、缺的分鐘用上一分收盤補）：[分鐘序號, 高, 低, 收, 量]
function dtMinBars(slots, now){
  const by = new Map();
  for (const x of slots) {
    const s = x[0], d = s % 86400;
    if (s + DT_SEC > now) break;
    if (d < 9 * 3600 + 5 || d > 13 * 3600 + 25 * 60) continue;
    const m = Math.floor(s / 60); let b = by.get(m);
    if (!b) by.set(m, b = [m, x[7] ?? x[4], x[8] ?? x[4], x[4], 0]);
    b[1] = Math.max(b[1], x[7] ?? x[4]); b[2] = Math.min(b[2], x[8] ?? x[4]); b[3] = x[4]; b[4] += x[3];
  }
  const ms = [...by.keys()].sort((a, b) => a - b), out = [];
  if (!ms.length) return out;
  const lastDone = Math.floor(now / 60) - 1;   // 走完的分鐘才算
  for (let m = ms[0]; m <= Math.min(ms[ms.length - 1], lastDone); m++) {
    const b = by.get(m), pc = out.length ? out[out.length - 1][3] : null;
    out.push(b ? b : [m, pc, pc, pc, 0]);
  }
  return out;
}
const dtArgExt = (a, i0, i1, max) => { let k = i0; for (let j = i0; j <= i1; j++) if (max ? a[j] > a[k] : a[j] < a[k]) k = j; return k; };
const dtPushes = (x, step) => { let n = 0, lv = x[0]; for (const v of x.slice(1)) if (v >= lv + step) { const q = Math.floor((v - lv) / step); n += q; lv += q * step; } return n; };
// 量價背離（5 分 K）：前面推升 K（漲 ≥0.5%）≥P 根，這根量 ≥ V×推升K均量、漲幅 ≤ RR×推升K均漲幅、高點還在波段高 0.3% 內 → 竭盡
function dtEffort(mb, ref, C){
  const day0 = mb.length ? mb[0][0] - mb[0][0] % 1440 : 0, by = new Map();
  for (const b of mb) {
    const k = Math.floor((b[0] - day0 - 540) / 5); let o = by.get(k);
    if (!o) by.set(k, o = {m0: b[0], h: b[1], l: b[2], c: b[3], v: 0, n: 0});
    o.h = Math.max(o.h, b[1]); o.l = Math.min(o.l, b[2]); o.c = b[3]; o.v += b[4]; o.n++;
  }
  const K = [...by.values()].filter(o => o.n === 5);   // 走完的 5 分 K 才算
  const h = K.map(o => o.h), l = K.map(o => o.l), cc = K.map(o => o.c), v = K.map(o => o.v), ev = [];
  for (const side of ["o", "i"]) {
    const c = C[side], sg = side === "o" ? 1 : -1, chg = cc.map((x, k) => (x - (k ? cc[k - 1] : ref)) / ref * 100 * sg), used = new Set(), wused = new Set();
    for (let k = 2; k < K.length; k++) {
      const j0 = Math.max(0, k - c.LB), a = dtArgExt(side === "o" ? l : h, j0, k, side !== "o");
      let top = side === "o" ? -Infinity : Infinity;
      for (let j = a; j <= k; j++) top = side === "o" ? Math.max(top, h[j]) : Math.min(top, l[j]);
      const leg = (side === "o" ? top - l[a] : h[a] - top) / ref * 100, atx = side === "o" ? h[k] >= top - ref * 0.003 : l[k] <= top + ref * 0.003;
      if (leg < c.A || !atx || k - a < 2) continue;
      const pb = []; for (let j = a + 1; j < k; j++) if (chg[j] >= 0.5) pb.push(j);
      if (pb.length < c.P) continue;
      const PV = pb.reduce((s, j) => s + v[j], 0) / pb.length, PC = pb.reduce((s, j) => s + chg[j], 0) / pb.length;
      const t = (K[k].m0 + 5) * 60 - 1, base = {side, n: pb.length, p: cc[k], ext: top, leg, bar: "eff"};
      if (chg[k] < 0 && !wused.has(a)) { wused.add(a); ev.push({...base, t: t - 1, kind: "warn5", vr: v[k] / PV, cr: chg[k]}); }   // 推升後第一根反向K：轉弱警告
      if (used.has(a) || v[k] < c.V * PV || chg[k] > c.RR * PC) continue;
      used.add(a);
      ev.push({...base, t, kind: "exh", mode: "量價背離", vr: v[k] / PV, cr: chg[k] / PC, vol: v[k], pv: PV, pc: PC, chg: chg[k]});
    }
  }
  return ev;
}
// 量縮確認（1 分 K）：45 分鐘內波段 ≥A%、極值後 ≥M 分鐘沒再創、這段每分鐘量 ≤ R×波段每分鐘量、價格離極值 ≤N%
function dtConfirm(mb, ref, C){
  const h = mb.map(b => b[1]), l = mb.map(b => b[2]), cc = mb.map(b => b[3]), v = mb.map(b => b[4]), ev = [];
  for (const side of ["o", "i"]) {
    const used = new Set(), c = C[side];
    for (let m = 15; m < mb.length; m++) {
      const j0 = Math.max(0, m - 45);
      let a, b, ext, near, pp;
      if (side === "i") { a = dtArgExt(h, j0, m, true); b = dtArgExt(l, a, m, false); ext = l[b]; near = (cc[m] - ext) / ref * 100; pp = dtPushes(l.slice(a, b + 1).map(x => -x), ref * 0.005); }
      else { a = dtArgExt(l, j0, m, false); b = dtArgExt(h, a, m, true); ext = h[b]; near = (ext - cc[m]) / ref * 100; pp = dtPushes(h.slice(a, b + 1), ref * 0.005); }
      const dm = m - b, leg = (side === "i" ? h[a] - l[b] : h[b] - l[a]) / ref * 100;
      if (dm < Math.max(3, c.M) || dm > c.M + 15 || b - a < 3 || leg < c.A || near > c.N || pp < c.P || used.has(b)) continue;
      let lv = 0; for (let j = a; j <= b; j++) lv += v[j]; lv /= (b - a + 1);
      let rv = 0; for (let j = b + 1; j <= m; j++) rv += v[j]; rv /= dm;
      if (!(lv > 0) || rv / lv > c.R) continue;
      used.add(b);
      ev.push({side, t: mb[m][0] * 60 + 59, kind: "exh", mode: "量縮確認", p: cc[m], ext, leg, push: pp, vr: rv / lv, dm, bar: "conf"});
    }
  }
  return ev;
}
// 一段的衍生數字：占比、量縮比、第幾波、量比上波
function dtFin(r){
  const tot = r.ov + r.iv;
  r.share = tot ? (r.side === "o" ? r.ov : r.iv) / tot : null;
  const dur = (r.t ?? r.start) - r.start + DT_SEC;
  const rec = r.cs.filter(c => c[0] > (r.t ?? r.start) - 60).reduce((a, c) => a + c[1], 0);
  r.shrink = dur >= 120 && r.vol ? rec / (r.vol / dur * 60) : null;   // 這段至少 2 分鐘才算
  const ps = r.prevSame;
  r.ext = r.side === "i" ? r.lo : r.hi;
  r.wave = ps && (r.side === "i" ? r.lo < ps.ext : r.hi > ps.ext) ? ps.wave + 1 : 1;
  r.vsPrev = ps && ps.vol ? r.vol / ps.vol : null;
}

// 最上面那列：設定（連次、爆量倍數、聲音）＋最新一則提醒
function dtCfgHTML(){
  return `<label title="當沖神器：每 5 秒比外盤量、內盤量，同方向連續就累計連次、連量">
      <input type="checkbox" id="dtOn" ${dtOpt.on ? "checked" : ""}> 當沖神器</label>
    <label title="每格下面的紀錄只列連次到這個數字以上的段（只影響顯示，匯出 CSV 是全部）">紀錄列連次≥<input type="number" id="dtMinN" min="1" max="99" value="${dtOpt.minN}"></label>
    <label title="小哥原版：每 5 秒只要反方向贏一格，連次就翻號（紅 +N 變綠 −1）。不勾 = 用右邊的打斷門檻，零星插單不打斷"><input type="checkbox" id="dtOrig" ${dtOpt.orig ? "checked" : ""}> 原版</label>
    <label title="買賣燈不要一直交叉：被擋的燈灰字記一筆、不叫不閃。換邊門檻 = 上一顆是另一邊的燈，價格要反向走 X% 才放；順勢 = 開盤價之上擋賣盤燈、之下擋買盤燈（回推：換邊門檻2% 擋掉的多半是準度低的燈；順勢擋掉的不比留下來的差，只是少吵）">交叉<select id="dtXgate">${Object.entries(DT_XGATE).map(([k, v]) => `<option value="${k}" ${(dtOpt.xgate || "none") === k ? "selected" : ""}>${v}</option>`).join("")}</select></label>
    <label title="${Object.values(DT_MODES).map(m => m.name + "：" + m.tip).join("\n")}">竭盡模式<select id="dtMode">${Object.entries(DT_MODES).map(([k, m]) => `<option value="${k}" ${dtOpt.mode === k ? "selected" : ""}>${m.name}</option>`).join("")}</select></label>
    <label class="dt-brk" title="反方向的量要累積到「這段最近 6 格（30 秒）算進連次的量」的幾 % 才算翻轉；沒到就當零星插單，連次不歸零">打斷≥<input type="number" id="dtBrk" min="5" max="500" step="5" value="${dtOpt.brk}">%</label>
    <button class="btn ghost" id="dtCsv" title="把這組每一段連續（方向、時間、連次、連量、均量比、價格、下一段）存成 CSV，用 Excel 統計">📥 匯出連次紀錄</button>
    <label title="輔助提醒（預設關）：連次、均量比到門檻就框起來；框起來的段被反方向打斷就叫一聲「竭盡」"><input type="checkbox" id="dtLamp" ${dtOpt.lamp ? "checked" : ""}> 點燈提醒</label>
    <span class="dt-lampcfg"><label class="dt-nowcfg" title="（現行模式）連續幾格同方向才點燈">連次≥<input type="number" id="dtN" min="2" max="99" value="${dtOpt.n}"></label>
    <label class="dt-nowcfg" title="（現行模式）這段每 5 秒平均量是今天平均的幾倍才算爆量">爆量≥<input type="number" id="dtM" min="1" max="50" step="0.5" value="${dtOpt.m}">倍</label>
    <label title="大單警示：連外期間出現單筆內盤成交（連內期間看外盤）≥ 這個張數，而且 ≥ 這段每格平均量 × 右邊倍數，就算那格主動方還是贏也提醒">大單≥<input type="number" id="dtBigQ" min="1" max="99999" value="${dtOpt.bigQ}">張且≥<input type="number" id="dtBigX" min="0" max="50" step="0.5" value="${dtOpt.bigX}">倍</label>
    <label title="漲不動／跌不動：連次到點燈門檻以上、主動方還在贏，但連續幾格沒創新高（連內 = 新低）就提醒">漲不動≥<input type="number" id="dtStall" min="2" max="99" value="${dtOpt.stall}">格</label>
    <button class="btn ghost" id="dtSnd" title="點燈、竭盡時發出聲音">${dtOpt.sound ? "🔔" : "🔕"}</button></span>
    <span class="dt-log" id="dtLog" title="最近的提醒（滑鼠移上去看更多）"></span>`;
}
function dtCfgBind(){
  const re = () => { dtSave(); for (const k in dtSeen) delete dtSeen[k];   // 門檻改了重新算，舊事件不再叫
    if (qSub === "replay" && qRep) qRepRender(); };
  $("dtOn").onchange = e => { dtOpt.on = e.target.checked; document.body.classList.toggle("dt-off", !dtOpt.on); re(); };
  $("dtN").onchange = e => { dtOpt.n = Math.max(2, +e.target.value || DT_DEF.n); re(); };
  $("dtM").onchange = e => { dtOpt.m = Math.max(1, +e.target.value || DT_DEF.m); re(); };
  $("dtBrk").onchange = e => { dtOpt.brk = Math.max(1, +e.target.value || DT_DEF.brk); re(); };
  $("dtOrig").onchange = e => { dtOpt.orig = e.target.checked; dtModeCls(); re(); };
  $("dtMode").onchange = e => { dtOpt.mode = e.target.value in DT_MODES ? e.target.value : "now"; e.target.title = dtMode().tip; dtModeCls(); re(); };
  $("dtMode").title = dtMode().tip;
  $("dtXgate").onchange = e => { dtOpt.xgate = e.target.value in DT_XGATE ? e.target.value : "none"; re(); };
  $("dtBigQ").onchange = e => { dtOpt.bigQ = Math.max(1, +e.target.value || DT_DEF.bigQ); re(); };
  $("dtBigX").onchange = e => { dtOpt.bigX = Math.max(0, +e.target.value || 0); re(); };
  $("dtStall").onchange = e => { dtOpt.stall = Math.max(2, +e.target.value || DT_DEF.stall); re(); };
  $("dtMinN").onchange = e => { dtOpt.minN = Math.max(1, +e.target.value || 1); re(); };
  $("dtLamp").onchange = e => { dtOpt.lamp = e.target.checked; document.body.classList.toggle("dt-lamp", dtOpt.lamp); re(); };
  $("dtCsv").onclick = dtCsv;
  $("dtSnd").onclick = e => { dtOpt.sound = !dtOpt.sound; e.target.textContent = dtOpt.sound ? "🔔" : "🔕"; dtSave(); if (dtOpt.sound) dtBeep("lit"); };
  document.body.classList.toggle("dt-off", !dtOpt.on);
  document.body.classList.toggle("dt-lamp", dtOpt.lamp);
  dtModeCls();
  dtLogShow();
}
// 竭盡模式不是「現行」時，切段由模式決定：原版／打斷% 變灰、現行的連次/爆量門檻變灰
function dtModeCls(){
  const M = dtMode();
  document.body.classList.toggle("dt-orig", M.seg == null ? dtOpt.orig : M.seg === 0);
  document.body.classList.toggle("dt-modex", M.seg != null);
}
function dtLogShow(){
  const el = $("dtLog");
  if (!el) return;
  el.innerHTML = dtLog.slice(0, 1).map(x => `<span class="${x.cls}">${x.txt}</span>`).join("");
  el.title = dtLog.length ? dtLog.slice(0, 15).map(x => x.txt).join("\n") : "最近的提醒";
}

// 聲音：瀏覽器自己合成（不用下載音效檔）；竭盡兩聲、點燈一聲
let dtAC = null;
function dtBeep(kind){
  try {
    dtAC = dtAC || new (window.AudioContext || window.webkitAudioContext)();
    const n = kind === "exh" ? 2 : kind === "big" ? 3 : 1;
    for (let k = 0; k < n; k++) {
      const o = dtAC.createOscillator(), g = dtAC.createGain(), t = dtAC.currentTime + k * 0.22;
      o.frequency.value = kind === "exh" ? 520 : kind === "big" ? 700 : kind === "stall" ? 400 : 880;
      g.gain.setValueAtTime(0.15, t); g.gain.exponentialRampToValueAtTime(0.001, t + 0.18);
      o.connect(g).connect(dtAC.destination); o.start(t); o.stop(t + 0.2);
    }
  } catch(e) {}
}

const dtV = v => v == null ? "–" : v >= 10000 ? (v / 10000).toFixed(1) + "萬" : Math.round(v).toLocaleString();
const dtEvTxt = (e, nm) => {
  const side = e.side === "o" ? "連外" : "連內";
  if (e.confX) return `${qHM(e.t, true)} ${nm} 買盤竭盡［${e.mode}］：轉弱之後從 ${qNum(e.confX.H)}（${qHM(e.confX.tH, true)}）回落 ${e.confX.D}% 沒再過高 @${qNum(e.p)}`;
  if (e.pushX) { const f = e.pushX; return `${qHM(e.t, true)} ${nm} 買盤${e.kind === "exh" ? "竭盡" : "轉弱"}［${e.mode}］：波段 ${f.leg.toFixed(1)}%、第 ${f.k} 推，這推 ${e.mv.toFixed(1)}%／${dtV(e.vol)} 張${f.k > 1 ? `（最大推 ${f.bigMv.toFixed(1)}%、上一推 ${f.lastMv.toFixed(1)}%；量是最大推的 ${f.volR.toFixed(1)} 倍、效率 ${f.effR.toFixed(2)} 倍）` : ""}，反向 ${dtV(e.fv)} 張 @${qNum(e.p)}`; }
  if (e.kind === "lit") return `${qHM(e.t, true)} ${nm} ${e.side === "o" ? "紅燈亮" : "綠燈亮"}：${side} ${e.n} 次 ${dtV(e.vol)} 張，均量比 ${e.ratio.toFixed(1)} 倍 @${qNum(e.p)}`;
  if (e.kind === "big") return `${qHM(e.t, true)} ${nm} ${e.side === "o" ? "連外中有內盤大單" : "連內中有外盤大單"} ${dtV(e.q)} 張（這段每格平均 ${dtV(e.per)} 張）：${side} ${e.n} 次 @${qNum(e.p)}`;
  if (e.kind === "stall") return `${qHM(e.t, true)} ${nm} ${e.side === "o" ? "漲不動" : "跌不動"}：${side} ${e.n} 次 ${dtV(e.vol)} 張，${e.k} 格沒${e.side === "o" ? "過高" : "破低"} ${qNum(e.ext)} @${qNum(e.p)}`;
  if (e.kind === "rest" || e.kind === "weak") return `${qHM(e.t, true)} ${nm} ${e.side === "o" ? "買盤" : "賣盤"}${e.kind === "rest" ? "休息" : "轉弱"}［${e.mode}］：${e.side === "o" ? "連外" : "連內"} ${e.n} 次 ${dtV(e.vol)} 張（推幅 ${e.mv.toFixed(1)}%），反向 ${dtV(e.fv)} 張${e.leg != null ? `，波段 ${e.leg.toFixed(1)}%、第 ${e.push} 段` : ""} @${qNum(e.p)}`;
  if (e.tierX) return `${qHM(e.t, true)} ${nm} ${e.side === "o" ? "買盤竭盡" : "賣盤竭盡"}［${e.mode}］：${e.b.kind === "weak" ? "轉弱燈" : "連次燈"} ${qHM(e.b.t, true)} ＋ 量價背離 ${qHM(e.f.t, true)}（5分K量是推升K的 ${e.f.vr.toFixed(1)} 倍，${e.f.chg > 0.05 ? (e.side === "o" ? "只漲 " : "只跌 ") + e.f.chg.toFixed(1) + "%" : e.side === "o" ? "沒再漲" : "沒再跌"}），波段 ${e.f.leg.toFixed(1)}% @${qNum(e.p)}`;
  if (e.kind === "warn5") return `${qHM(e.t, true)} ${nm} ${e.side === "o" ? "買盤轉弱警告" : "賣盤轉弱警告"}：推了 ${e.n} 根之後第一根${e.side === "o" ? "黑" : "紅"}K（量是推升K的 ${e.vr.toFixed(1)} 倍） @${qNum(e.p)}`;
  if (e.bar === "eff") return `${qHM(e.t, true)} ${nm} ${e.side === "o" ? "買盤竭盡" : "賣盤竭盡"}［量價背離］：這根5分K量 ${dtV(e.vol)} 張＝推升K的 ${e.vr.toFixed(1)} 倍，${e.chg > 0.05 ? `${e.side === "o" ? "漲" : "跌"}幅只有 ${e.chg.toFixed(1)}%` : `沒再${e.side === "o" ? "漲" : "跌"}（收${e.side === "o" ? "黑" : "紅"} ${Math.abs(e.chg).toFixed(1)}%）`}（推升K平均 ${e.pc.toFixed(1)}%），波段 ${e.leg.toFixed(1)}% @${qNum(e.p)}`;
  if (e.bar === "conf") return `${qHM(e.t, true)} ${nm} ${e.side === "o" ? "推不動" : "跌不動"}［量縮確認］：波段 ${e.leg.toFixed(1)}%，${qNum(e.ext)} 之後 ${e.dm} 分鐘沒${e.side === "o" ? "過高" : "破低"}、量只有波段的 ${(e.vr * 100).toFixed(0)}% @${qNum(e.p)}`;
  if (e.mode) return `${qHM(e.t, true)} ${nm} ${e.side === "o" ? "買盤竭盡" : "賣盤竭盡"}［${e.mode}${e.again ? "・再創" + (e.side === "o" ? "高" : "低") : ""}］：${side} ${e.n} 次 ${dtV(e.vol)} 張（占今日 ${e.vp.toFixed(1)}%、推幅 ${e.mv.toFixed(1)}%），反向 ${dtV(e.fv)} 張（強度 ${e.str.toFixed(1)} 倍）${e.leg != null ? `，波段 ${e.leg.toFixed(1)}%、第 ${e.push} 段` : ""} @${qNum(e.p)}`;
  return `${qHM(e.t, true)} ${nm} ${e.side === "o" ? "買盤竭盡" : "賣盤竭盡"}：${side} ${e.n} 次 ${dtV(e.vol)} 張結束，翻號 ${dtV(e.fv)} 張${e.str != null ? `（強度 ${e.str.toFixed(1)} 倍${e.str >= 2 ? "，強" : "，弱"}）` : ""} @${qNum(e.p)}`;
};
const dtEvCls = e => e.muted ? "dt-rest" : e.kind === "exh" ? (e.side === "o" ? "dt-exh-o" : "dt-exh-i") : e.kind === "big" || e.kind === "stall" || e.kind === "warn5" || e.kind === "weak" ? "dt-warn" : e.kind === "rest" ? "dt-rest" : (e.side === "o" ? "up" : "down");

// 畫一格的當沖神器條：p = 這格資料（slots 或 ticksAll）、now = 算到哪一秒
function dtDraw(i, p, now){
  const el = $("qpDt" + i);
  if (!el) return;
  if (!p || !dtOpt.on) { el.innerHTML = ""; return; }
  const slots = p.slots || dtSlots(p.ticksAll || []);
  // r = 走完的格子（點燈、竭盡、提醒用，不會閃）；rl = 連正在跑的這 5 秒也算進去（顯示用，每秒跟著逐筆跳）
  const r = dtCalc(slots, now, dtOpt, p.ref), rl = dtCalc(slots, Infinity, dtOpt, p.ref), run = rl.run, st = p.st || {};
  const nm = `${p.name || ""}(${p.code})`;
  // 分子分母：上面 = 連次、下面 = 連量（張）；紅 = 外盤連次、綠 = 內盤連次。一邊是正在連的這段，另一邊是上一段（淡一點）
  const pct = v => v == null ? "–" : (v * 100).toFixed(0) + "%", x2 = v => v == null ? "–" : v.toFixed(2);
  const box = side => {
    const x = rl.last[side], cur = run && run.side === side, cls = side === "o" ? "dt-o" : "dt-i";
    const lit = dtOpt.lamp && cur && run.lit, spike = dtOpt.lamp && cur && !run.lit && run.spike;
    return `<span class="dt-box ${cls} ${cur ? "cur" : "old"} ${lit ? "lit" : ""}" title="${side === "o" ? "外盤" : "內盤"}${cur ? "正在連續" : "上一段"}：${x ? x.n : 0} 次、${x ? Math.round(x.vol).toLocaleString() : 0} 張${x ? "，插單 " + x.ins + " 張" : ""}${x && x.ratio ? "，均量比 " + x.ratio.toFixed(1) + " 倍" : ""}">
      <span class="dt-k">${side === "o" ? "連外" : "連內"}${cur ? "" : "<br>上段"}</span>
      <span class="dt-frac"><b class="dt-num">${x && x.n ? (side === "o" ? "+" : "−") + x.n : 0}</b><b class="dt-den dt-vol ${spike ? "spike" : ""}">${x ? dtV(x.vol) : 0}</b></span>
      ${cur && x && (x.big || x.stalled) ? `<span class="dt-warn" title="大單：這段出現 ${x.big} 次反方向大單（最大 ${dtV(x.bigMax)} 張）；${x.stalled ? `已經 ${x.stallN} 格沒${side === "o" ? "過高" : "破低"}` : ""}">${x.big ? "大" + x.big : ""}${x.stalled ? (side === "o" ? "滯漲" : "止跌") : ""}</span>` : ""}
      ${cur && (x.ins || x.pend) ? `<span class="dt-ins" title="插單：這段裡反方向的零星成交，量沒大到算翻轉（+ 後面是正在累積、還沒到門檻的反向量）">插${dtV(x.ins)}${x.pend ? "+" + dtV(x.pend) : ""}</span>` : ""}</span>`;
  };
  const turn = p.shares && st.total ? (st.total * 1000 / p.shares * 100).toFixed(2) + "%" : "–";
  const sc0 = run ? (run.side === "o" ? "up" : "down") : "";
  dtRuns[p.code] = {name: p.name || "", runs: rl.runs, cur: run};
  // 每一段的紀錄（最新在上面）：時間、方向、連次/連量、占比、量縮、第幾波、價格變化（滑鼠移上去看插單、均量比、量比上波）
  const rows = [...(run ? [{...run, live: true}] : []), ...rl.runs.slice().reverse()].filter(x => x.live || x.n >= dtOpt.minN).slice(0, 400);   // 12/14 改：全部列出來，可以往下捲回看
  const runTbl = `<table class="dt-runs"><tr><th>時間</th><th></th><th>次/量</th><th title="這段裡主動方的量占幾成（含插單）">占比</th><th title="最近 1 分鐘量 ÷ 這段平均每分鐘量（2 分鐘以上的段才算）">量縮</th><th title="同方向第幾波：比上一波破低／過高就 +1">波</th><th>價格</th></tr>` + rows.map(x => {
    const d = x.p - x.p0, sc = x.side === "o" ? "up" : "down";
    return `<tr class="${x.live ? "live" : ""}" title="${qHM(x.start, true)}~${qHM(x.t ?? x.start, true)} 插單 ${x.ins} 張（${x.insN} 格）、均量比 ${x2(x.ratio)}、量比上波 ${x2(x.vsPrev)}、反向大單 ${x.big} 次（最大 ${x.bigMax} 張）${x.stalled ? "、有滯漲／止跌" : ""}${x.flipStr != null ? `、翻號量 ${x.flipVol} 張（強度 ${x.flipStr.toFixed(1)} 倍）` : ""}">
      <td>${qHM(x.start, true)}${x.live ? "→" : ""}</td><td class="${sc}">${x.side === "o" ? "外" : "內"}</td>
      <td class="${sc}"><b>${x.n}</b>/${dtV(x.vol)}${x.big || x.stalled ? `<span class="dt-warn">${x.big ? "大" : ""}${x.stalled ? "滯" : ""}</span>` : ""}</td><td>${pct(x.share)}</td><td class="${x.shrink != null && x.shrink < 0.5 ? "yel" : ""}">${x2(x.shrink)}</td>
      <td>${x.wave}${x.vsPrev != null ? `<span class="k">(${x.vsPrev.toFixed(1)})</span>` : ""}</td>
      <td>${qNum(x.p0)}→${qNum(x.p)} <span class="${d > 0 ? "up" : d < 0 ? "down" : "k"}">${d > 0 ? "+" : ""}${+d.toFixed(2)}</span></td></tr>`;
  }).join("") + `</table>`;
  const evs = dtOpt.lamp ? r.ev.slice(-300).reverse() : [];   // 12/14 改：今天全部的提醒（最新在上），可以往下捲回看
  // 每秒重畫會把捲動位置歸零：先記住，畫完還原（往下捲在看舊的時候，新的一筆插在最上面，畫面不跳）
  const keep = [".dt-ev", ".dt-runwrap"].map(q => { const n = el.querySelector(q); return n ? [q, n.scrollTop, n.scrollHeight] : null; });
  el.innerHTML = `<div class="dt-row">${box("o")}${box("i")}</div>
    <div class="dt-row dt-sub">
      <span title="均量比 = 正在連的這段，每 5 秒平均成交量 ÷ 今天開盤到現在每 5 秒平均成交量（今天 5 秒均量 ${rl.avg5 ? rl.avg5.toFixed(1) : "–"} 張）">均量比 <b class="${sc0}">${x2(run && run.ratio)}</b></span>
      <span title="占比 = 這段裡主動方（紅 = 外盤、綠 = 內盤）的量占外＋內盤量幾成，含插單；掉下來代表反方向變強">占比 <b class="${sc0}">${pct(run && run.share)}</b></span>
      <span title="量縮比 = 這段最近 1 分鐘的量 ÷ 這段平均每分鐘量；連次還在加、量縮比低於 0.5 = 越連越沒量（段要 2 分鐘以上才算）">量縮 <b class="${run && run.shrink != null && run.shrink < 0.5 ? "yel" : ""}">${x2(run && run.shrink)}</b></span>
      <span title="同方向第幾波（比上一波破低／過高才 +1），括號 = 這波連量 ÷ 上一波連量">第<b>${run ? run.wave : "–"}</b>波${run && run.vsPrev != null ? ` <b>${run.vsPrev.toFixed(2)}</b>倍` : ""}</span>
      <span title="週轉率 = 今天成交股數 ÷ 發行股數">週轉 <b>${turn}</b></span></div>
    ${dtOpt.lamp ? `<div class="dt-ev">${evs.length ? evs.map(e => `<div class="${dtEvCls(e)}">${dtEvTxt(e, "").replace("  ", " ")}${e.muted ? `（${e.muted}・不叫）` : ""}</div>`).join("")
      : `<div class="k">還沒有${dtMode().seg == null ? `點燈（連次≥${dtOpt.n}、均量比≥${dtOpt.m}倍）` : `竭盡（${dtMode().name}模式）`}</div>`}</div>` : ""}
    <div class="dt-runwrap">${runTbl}</div>`;
  for (const k of keep) {
    if (!k || k[1] <= 0) continue;
    const n = el.querySelector(k[0]);
    if (n) n.scrollTop = k[1] + (n.scrollHeight - k[2]);
  }
  // 新事件：叫一聲、這格閃一下、最上面那列記一筆；第一次畫（或重播拉時間軸跳過去）的舊事件不叫
  let seen = dtSeen[p.code];
  const first = !seen;
  if (first) seen = dtSeen[p.code] = new Set();
  let ring = null;
  for (const e of dtOpt.lamp ? r.ev : []) {
    const k = e.t + e.kind;
    if (seen.has(k)) continue;
    seen.add(k);
    if (first || now - e.t > 20) continue;
    dtLog.unshift({txt: dtEvTxt(e, nm) + (e.muted ? `（${e.muted}・不叫）` : ""), cls: dtEvCls(e)});
    if (e.kind === "rest" || e.muted) continue;   // 休息、被交叉過濾擋掉的：只記一筆，不叫不閃
    const kd = e.kind === "weak" ? "stall" : e.kind;
    ring = ring === "exh" ? ring : ring === "big" && kd !== "exh" ? ring : kd;
  }
  if (ring) {
    dtLog = dtLog.slice(0, 50); dtLogShow();
    if (dtOpt.sound) dtBeep(ring);
    const pane = $("qp" + i);
    if (pane) { pane.classList.remove("dt-flash-exh", "dt-flash-lit"); void pane.offsetWidth; pane.classList.add(ring === "exh" ? "dt-flash-exh" : "dt-flash-lit"); }
  }
}

// 匯出這組每一段連續的紀錄（Excel 可以直接開），之後統計「連次、連量、均量比到多少時容易反轉」
function dtCsv(){
  const H = ["代號", "名稱", "方向", "開始", "最後一格", "連次", "連量(張)", "外盤量", "內盤量", "均量比", "最大均量比", "當時5秒均量",
             "開始價", "結束價", "漲跌", "最低", "最高", "插單量", "插單格數", "占比", "量縮比", "第幾波", "量比上波", "下一段方向", "下一段連次", "下一段連量", "下一段結束價", "進行中",
             "反向大單次數", "反向大單最大(張)", "滯漲止跌", "翻號量(張)", "竭盡強度"];
  const out = [H];
  const show = [...Array(Q_N).keys()].map(i => ($("qbIn" + i) || {}).value).filter(c => c && dtRuns[c]);   // 只匯出畫面上這組
  for (const code of show) {
    const {name, runs, cur} = dtRuns[code];
    const all = [...runs, ...(cur ? [cur] : [])];
    all.forEach((x, k) => {
      const nx = all[k + 1], f = v => v == null ? "" : +v.toFixed(3);
      out.push([code, name, x.side === "o" ? "外" : "內", qHM(x.start, true), qHM(x.t, true), x.n, x.vol, x.ov, x.iv, f(x.ratio), f(x.maxRatio), f(x.avg5),
                x.p0, x.p, f(x.p - x.p0), x.lo, x.hi, x.ins, x.insN, f(x.share), f(x.shrink), x.wave, f(x.vsPrev), nx ? (nx.side === "o" ? "外" : "內") : "", nx ? nx.n : "", nx ? nx.vol : "", nx ? nx.p : "", x === cur ? "是" : "",
                x.big, x.bigMax, x.stalled ? "是" : "", x.flipVol ?? "", f(x.flipStr)]);
    });
  }
  if (out.length < 2) return alert("還沒有資料");
  const any = show.map(c => dtRuns[c]).find(v => v.runs.length || v.cur), t0 = any ? (any.runs[0] || any.cur).start : 0;
  const day = new Date(t0 * 1000).toISOString().slice(0, 10).replace(/-/g, "");
  const blob = new Blob(["\ufeff" + out.map(r => r.map(v => /[",\n]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : v).join(",")).join("\r\n")], {type: "text/csv"});
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob); a.download = `連次紀錄_${day}_${show.join("-")}.csv`; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}

// ===== 全螢幕：只留即時報價頁（五格看盤／錄影重播），其他全部藏起來；錄影在後端錄，全螢幕不影響 =====
function qFullToggle(on){
  const pg = $("pageQuote");
  on = on ?? !pg.classList.contains("q-full");
  pg.classList.toggle("q-full", on);
  document.body.classList.toggle("q-full-on", on);
  $("qFullBtn").textContent = on ? "✕ 離開全螢幕" : "⛶ 全螢幕";
  try {
    if (on && !document.fullscreenElement) document.documentElement.requestFullscreen().catch(() => {});
    if (!on && document.fullscreenElement) document.exitFullscreen().catch(() => {});
  } catch(e) {}
}
document.addEventListener("fullscreenchange", () => {   // 按 Esc 離開瀏覽器全螢幕時，版面也一起還原
  if (!document.fullscreenElement && $("pageQuote").classList.contains("q-full")) qFullToggle(false);
});
document.addEventListener("keydown", e => {
  if (e.key === "Escape" && $("pageQuote").classList.contains("q-full") && !document.fullscreenElement && !document.querySelector(".kf")) qFullToggle(false);
});
