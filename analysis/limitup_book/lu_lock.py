"""碰到漲停之後：鎖得住嗎？打開前五檔有什麼變化？
鎖住段 = 連續鎖住的秒數；打開 = 鎖住後出現低於漲停價的成交。看每個鎖住段結束前 60 秒排隊買漲停的量 qL 怎麼變，
對照：鎖住中、之後 60 秒沒打開的時刻。"""
from common import *
per, seg, samp = [], [], []
for key, df in G.items():
    d = D.loc[key]
    if not d.touch: continue
    lim = d.lim; med = d.med; vol_day = d.vol
    t = df.t.values; L = df.locked.values; q = df.qL.values; lowp = df.lowp.values; px = df.px.values
    j0 = np.searchsorted(t, d.t_touch)
    after = slice(j0, len(t))
    # 鎖住段
    s = None; segs = []
    for j in range(j0, len(t)):
        if L[j] and s is None: s = j
        if not L[j] and s is not None: segs.append((s, j)); s = None
    if s is not None: segs.append((s, len(t)))
    n_open = 0
    for (a, b) in segs:
        dur = b - a
        opened = b < len(t) and (lowp[b:min(len(t), b + 60)] < lim - 1e-6).any()
        n_open += opened
        mx = np.maximum.accumulate(q[a:b])
        seg.append(dict(key=key, name=d["name"], dur=dur, opened=opened, qmax=q[a:b].max(), qend=q[b - 1], q_end_vs_max=q[b - 1] / max(q[a:b].max(), 1),
                        qmax_x_daily=q[a:b].max() / vol_day * 100))
        # 每 10 秒取一點：之後 60 秒會不會打開
        for j in range(a + 30, b, 10):
            k = j + 60
            op = (k > b) and opened and (b - j <= 60)
            q60 = q[max(a, j - 60)]
            samp.append(dict(key=key, rel_end=b - j, open60=op, q_vs_max=q[j] / max(mx[j - a], 1), q_chg60=q[j] / max(q60, 1),
                             q_lots=q[j], q_daily=q[j] / vol_day * 100, sellv60=df.v.values[max(a, j - 60):j + 1].sum() / max(q[j], 1)))
    lock_frac = L[after].mean()
    per.append(dict(key=key, day=d.day, code=d.code, name=d["name"], touch=pd.to_datetime(d.t_touch - d.d0, unit="s").strftime("%H:%M"), close=d.close,
                    lock_frac=lock_frac, n_seg=len(segs), n_open=n_open, closed_lim=d.close >= (lim / d.ref - 1) * 100 - 0.01,
                    first_lock_s=(segs[0][0] - j0) if segs else np.nan, maxq_pct=max([x["qmax_x_daily"] for x in seg if x["key"] == key] or [0])))
P = pd.DataFrame(per); S = pd.DataFrame(seg); X = pd.DataFrame(samp)
P.to_pickle(os.path.join(HERE, "cache", "lock_day.pkl")); S.to_pickle(os.path.join(HERE, "cache", "lock_seg.pkl")); X.to_pickle(os.path.join(HERE, "cache", "lock_samp.pkl"))
pd.set_option("display.width", 250)
print(P.round(2).to_string())
print(S.groupby("opened")[["dur", "qmax", "q_end_vs_max", "qmax_x_daily"]].median().round(2), S.opened.value_counts())
X["b_vs"] = pd.cut(X.q_vs_max, [0, 0.3, 0.5, 0.7, 0.9, 1.01]); X["b_chg"] = pd.cut(X.q_chg60, [0, 0.5, 0.8, 0.95, 1.05, 99])
print(X.groupby("b_vs", observed=True).open60.agg(["mean", "size"]).round(3))
print(X.groupby("b_chg", observed=True).open60.agg(["mean", "size"]).round(3))
X["b_sv"] = pd.cut(X.sellv60, [-1, 0.05, 0.2, 0.5, 1, 999]); print(X.groupby("b_sv", observed=True).open60.agg(["mean", "size"]).round(3))
