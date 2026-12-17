"""永豐 Shioaji「API 測試」一次性腳本（不屬於選股王，選股王本身不下單）。

永豐規定新用戶要先在「模擬環境」完成登入測試＋下單測試，才能用正式環境（官方文件 tutor/prepare/terms）。
- 平日 08:00–20:00 才能測（18:00 後只限台灣 IP），送出後審核約 5 分鐘
- 下單測試要用有勾「交易」權限的金鑰；簽署時間要早於測試時間
- 模擬環境的單不會真的成交，也不用 CA 憑證（這支腳本不會讀憑證、不會 activate_ca）

金鑰從 data/settings.json 讀：先找 sinopac_test_api_key / sinopac_test_secret（測試專用、有交易權限那把），
沒有就用 sinopac_api_key / sinopac_secret。金鑰不會印出來。

用法（在 E:\\claude\\tw_screener 執行）：
  python tools/sinopac_test.py login     模擬環境登入測試
  python tools/sinopac_test.py order     模擬環境下單測試（證券 1 張＋期貨 1 口，都是模擬單）
  python tools/sinopac_test.py check     正式環境登入，看證券／期貨帳戶 signed（審核過了沒）；不下單
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import settings  # noqa: E402


def _keys():
    p = settings.load()
    k = p.get("sinopac_test_api_key") or p.get("sinopac_api_key") or ""
    s = p.get("sinopac_test_secret") or p.get("sinopac_secret") or ""
    if not k or not s:
        sys.exit("data/settings.json 還沒有永豐金鑰（sinopac_api_key / sinopac_secret）")
    return k, s


def _login(simulation):
    import shioaji as sj
    k, s = _keys()
    api = sj.Shioaji(simulation=simulation)
    try:
        accounts = api.login(api_key=k, secret_key=s, subscribe_trade=False)
    except Exception as e:
        m = f"{type(e).__name__}: {e}".replace(k, "********").replace(s, "********")
        sys.exit(f"登入失敗：{m}")
    print(f"{'模擬' if simulation else '正式'}環境登入成功")
    for a in accounts:   # 只印帳戶種類和簽署狀態，不印身分證、帳號
        print(f"  {type(a).__name__:<16} signed={getattr(a, 'signed', '?')}")
    return api


def _price(api, contract, fallback):
    try:
        return float(api.snapshots([contract])[0].close) or fallback
    except Exception:
        return fallback


def _send(api, c, o, label):
    """一筆失敗不影響另一筆（證券、期貨分開審核）"""
    try:
        print(label + "：", api.place_order(c, o).status.status)
    except Exception as e:
        d = str(e)
        hint = "（這個帳戶的 API 下單簽署還沒生效：到簽署中心確認已簽，簽完再等一下重跑）" if "sign" in d.lower() else ""
        print(label + "：失敗", d[d.find("detail"):][:120] if "detail" in d else d[:160], hint)


def order_test():
    import shioaji as sj
    api = _login(simulation=True)
    if api.stock_account is not None:
        c = api.contracts.get("2890")
        o = sj.StockOrder(action=sj.Action.Buy, price=_price(api, c, 28), quantity=1,
                          price_type=sj.StockPriceType.LMT, order_type=sj.OrderType.ROD,
                          order_lot=sj.StockOrderLot.Common, order_cond=sj.StockOrderCond.Cash,
                          account=api.stock_account)
        _send(api, c, o, "證券模擬單（2890 買 1 張）")
    else:
        print("沒有證券帳戶，略過證券下單測試")
    time.sleep(1.5)   # 文件：下單測試之間隔 1 秒以上
    if api.futopt_account is not None:
        c = api.contracts.get("TXFR1")
        o = sj.FuturesOrder(action=sj.Action.Buy, price=_price(api, c, 37000), quantity=1,
                            price_type=sj.FuturesPriceType.LMT, order_type=sj.OrderType.ROD,
                            octype=sj.FuturesOCType.Auto, account=api.futopt_account)
        _send(api, c, o, "期貨模擬單（台指近月 買 1 口）")
    else:
        print("沒有期貨帳戶（或沒簽期貨 API），略過期貨下單測試")
    print("狀態是 PendingSubmit / Submitted 就是成功；約 5 分鐘後用 check 看 signed")
    api.logout()


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "login":
        _login(simulation=True).logout()
    elif cmd == "order":
        order_test()
    elif cmd == "check":
        _login(simulation=False).logout()
    else:
        print(__doc__)
