# 永豐 Shioaji API 串接交接（2026-12-17，另一個對話做的）

使用者要求：永豐 API **只收報價，不做任何下單／改單**；金鑰由使用者自己放設定檔，**不要讀取或顯示金鑰內容**；要裝套件或取得權限前先問使用者。

## 現況
- 已安裝 `shioaji 1.8.1`（使用者同意過）。使用者已完成永豐簽署＋模擬環境 API 測試（只有證券戶，沒有期貨戶），正式金鑰只勾「行情／資料」＋「正式環境」。
- 12/17 盤中實測可用：逐筆時間正確（「台北時間當 UTC」秒數）、回補今天逐筆正常。
- 相關 commit（分支 claude/project-thread-k1d5e1）：42a094c、148ecf7、407643c、69e05d1、78da613、ebb139c、17e9614。

## 程式
- `sinopac.py`：常駐執行緒，一個程序只登入一次（`subscribe_trade=False`，**不呼叫 activate_ca**）。接手的股票把逐筆／五檔／報價寫進 `capital._ticks / _best5 / _quotes`，所以看盤、當沖神器、走勢圖、錄影都不用改。同一檔只有一個來源（capital 的事件看 `sinopac.owns(code)` 就跳過）。只做股票（代號數字開頭），期貨／選擇權仍是群益或期交所 MIS。
  - 永豐限制：訂閱上限 200（一檔逐筆＋五檔＝2 個，`MAX_CODES=95`）；盤中 `api.ticks` 最多 10 次（接手時回補今天逐筆，`BF_MAX=8`）；每天流量 500MB（08:00 歸零）；login 每天 1000 次、同一人最多 5 條連線。
  - 永豐逐筆沒有成交當下的買賣價，用 tick_type（1 外盤、2 內盤）換算成群益格式 (秒, 價, 量, 買價, 賣價, 毫秒)，讓 `slots5/tick_stats` 的內外盤分類跟永豐一致。
- `capital.py` 分工：
  - `ready_ticks(code)` = 群益或永豐任一連上（股票逐筆用這個判斷，intraday / livebar / dcnotify / app 看盤都改用它）。
  - **有永豐時：群益只給四格看盤 A 組 4 檔（`BOARD_CAP=4`）＋期貨／指數**，其他股票（B~J 組、個股走勢圖、K 線）`subscribe_ticks` 直接 `sinopac.take`。群益剩 6 個名額留給期貨（避免 12/16 台指期亂跳）。群益滿了先退已改由永豐供應的。
  - A 組的股票之前被永豐接走 → `sinopac.give_back` 還給群益。
  - **沒開永豐或斷線時**：照舊，群益訂「正在看的組＋下一組」8 檔。
  - `touch(codes)`：dcnotify 每輪呼叫，看盤頁沒開時永豐接手的股票不會被退訂（永豐 120 秒沒人要才退）。
- 四格看盤 A~J 十組 40 格（`static/quote.js` `Q_GRPS=10`、`app.py` rt_board `ng=10`）；錄影改成 40 格整組錄（`capital.record_start` slots `[:40]`）。
- 設定：`sinopac_enabled / sinopac_api_key / sinopac_secret`（`data/settings.json`，網頁遮成 ********）。設定頁有「永豐 Shioaji API」區塊；上方有「永豐 API」開關按鈕（顯示接手幾檔）；`/api/capital` 回傳 `sinopac` 狀態。
- `tools/sinopac_test.py login|order|check`：永豐規定的模擬環境 API 測試（order 只送模擬單）。已經測過、通過了。

## 補抓過去逐筆（永豐可以抓過去，群益只能抓當天）
- 歷史只有逐筆（每筆附成交當下買一／賣一、內外盤），**沒有過去的五檔**（兩家都沒有）。股票從 2020-03-02 起。
- `tools/sj_backfill.py`：名單＝設定的每日補抓族群 `bf_groups`（19 族群 187 檔），從今天往回抓到 2025-04-01（使用者 12/17 決定；永豐最早可到 2020-03-02），存 `data/recordings/<日期>_backfill_<代號>.jsonl`（跟群益補抓同格式，meta `src: sinopac`），已存在的跳過。盤中（08:30~13:45）不抓；當天的先等群益每日補抓（13:35）跑完，群益沒抓到的才補；流量剩 25MB 就結束。只會跑一個（msvcrt 檔案鎖）。log：`data/CapitalLog/backfill/sj_backfill.log`。
- `app.py` scheduler：每天 13:46 後、群益每日補抓沒在跑時，自動叫 `sj_backfill.py`（pythonw）。關掉「每日補抓」就都不跑。
- 估計一天約抓 13 個交易日份；抓到 8 月約 2 週，使用者 12/17 決定只抓到 2025-04-01 就停（原本全部到 2020 年約 4~6 個月、50~90GB）。

## 還沒驗證／待辦
- 明天盤中確認：A 組走群益、B~J 走永豐、台指期不再亂跳；40 檔錄影檔大小。
- 永豐斷線自動重登（session_down）還沒遇過。
- 補抓：第一天實際流量／每筆大小（估計約 55 bytes/筆）要看 log 校正。
- `capital.py`、`static/chart.js`、`static/quote.js` 裡有使用者其他未 commit 的改動（錄影清單快取、走勢圖固定寬度等），不是永豐的，commit 時要避開。
