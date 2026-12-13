"""拉漲停前：委賣有多少是掛在「漲停價」那一檔？其他檔位的委賣大單呢？碰漲停那刻漲停價委賣被吃光了嗎？"""
from common import *
E = pd.read_pickle(os.path.join(HERE, "cache", "wave_ev.pkl")); E = E[E.kind == "LU"]
rows, per = [], []
for e in E.itertuples():
    df = G[e.key]; d = D.loc[e.key]; lim, med = d.lim, d.med
    AP = df[[f"ap{k}" for k in range(1, 6)]].values; A = df[[f"a{k}" for k in range(1, 6)]].values
    BP = df[[f"bp{k}" for k in range(1, 6)]].values; B = df[[f"b{k}" for k in range(1, 6)]].values
    atL = np.nansum(np.where(np.abs(AP - lim) < 1e-6, A, 0), 1)
    oth = np.where(np.abs(AP - lim) < 1e-6, 0, A); othmax = np.nanmax(oth, 1)
    inl = (AP > 0) & (np.abs(AP - lim) < 1e-6)
    seen = inl.any(1)
    tk = d.lim - d.lim / 1.0 if False else None
    x = pd.DataFrame({"t": df.t.values, "atL": atL / med, "atL_lots": atL, "othsum": np.nansum(oth, 1) / med, "othmax": othmax / med, "seen": seen,
                      "bsum": np.nansum(B, 1) / med, "px": df.px.values, "locked": df.locked.values, "v": df.v.values, "ov": df.ov.values})
    x["rel"] = x.t - e.te
    w = x[(x.rel >= -900) & (x.rel <= 120)]
    first_seen = w[w.seen & (w.rel <= 0)].rel.min()
    pre = w[(w.rel >= -60) & (w.rel < 0)]
    j = np.searchsorted(x.t.values, e.te)
    locked_after = x.locked.values[j:j + 60].mean()
    peakL = w[w.rel <= 0].atL_lots.max()
    # 碰漲停之前那 60 秒，漲停價委賣最多時 vs 碰的前一秒
    before1 = x.atL_lots.values[max(0, j - 1)]
    vol_to_lim = x.v.values[max(0, j - 60):j + 1].sum()
    per.append(dict(key=e.key, name=d["name"], day=d.day, code=d.code, first_seen_min=first_seen / 60, peakL_lots=peakL, peakL_x=peakL / med, before1_lots=before1,
                    vol60=vol_to_lim, eat_ratio=vol_to_lim / max(peakL, 1), locked60=locked_after,
                    othmax_pre=pre.othmax.max(), othsum_pre=pre.othsum.mean(), atL_pre=pre.atL.mean(), lock_day=G[e.key].locked.iloc[np.searchsorted(G[e.key].t.values, e.te):].mean()))
    w = w.copy(); w["key"] = e.key; rows.append(w)
P = pd.DataFrame(per); W = pd.concat(rows)
P.to_pickle(os.path.join(HERE, "cache", "limq.pkl")); W.to_pickle(os.path.join(HERE, "cache", "limq_w.pkl"))
pd.set_option("display.width", 250)
print(P.round(2).to_string())
W["b"] = pd.cut(W.rel, [-901, -600, -300, -120, -60, -20, 0, 30, 121], labels=["-15~-10分", "-10~-5分", "-5~-2分", "-2~-1分", "-60~-20秒", "最後20秒", "碰後30秒", "碰後30秒~2分"])
print(W.groupby(["b", "key"], observed=True)[["atL", "othsum", "othmax", "bsum"]].mean().groupby("b", observed=True).median().round(2).T)
