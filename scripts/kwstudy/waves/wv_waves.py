"""Wave attribution, server step 3 of 4 (design 9.6 "What a wave is"): expectation, peak hours, waves. Dec 1 2026.

  python -I wv_waves.py WORK_DIR MONTH

For each sub with >= 1,000 comments in the month, over its USABLE hours (inside the month; the 28-day look-back
lies inside the two indexed months; neither the hour nor its look-back touches a sealed or locked window):
  expectation  mu(h) = mean of the sub's distinct outsider accounts over the usable hours of the same cell (UTC hour
               of day x weekday/weekend) on the month's OTHER days (closed form of the alarm's level x profile model
               with one level per sub)
  dispersion   alpha(day) = max(0, sum((y - mu)^2 - mu) / sum(mu^2)) over the other days' usable hours
  peak hour    y >= 5 and y > the 99.9% point of NB(mu, alpha) (Poisson when alpha = 0): the brigade alarm v2 rule
  onset, end   walk back (forward) from the peak at most 12 hours while each usable hour's y > mu
  merging      a peak inside an earlier wave's span joins it (counted); a later wave's onset starts after the
               earlier wave's end
Chance: the expected number of peak hours under the model, sum P(Y > q and Y >= 5), and the design's rough figure
(1 in 1,000 eligible sub-hours) are both written beside the counts.
Writes WORK_DIR/waves.npz.zst (wave, s, onset_h, peak_h, end_h as epoch hours; y, mu, q at the peak) and waves.json.
"""
import os, sys, time
import numpy as np
from scipy import stats

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wvcommon as W  # noqa: E402


def usable_hours(C, month, index_start):
    m0, m1 = W.month_bounds(month)
    hs = np.arange(m0 // 3600, m1 // 3600, dtype=np.int64)
    ok = hs * 3600 - C.LOOKBACK_S >= index_start
    for _, a, b in tuple(C.SEALED_WINDOWS) + tuple(C.LOCKED_WINDOWS):
        b = np.inf if b is None else b
        ok &= ~((hs * 3600 - C.LOOKBACK_S < b) & (a < hs * 3600 + 3600))
    return hs, ok


def expectation(C, y, hours, ok):
    """Leave-one-day-out cell means and NB alpha for one sub. y, hours: all hours of the month; ok: usable mask.
    -> mu (nan where not estimable), alpha per hour."""
    cells = W.cell_of(hours, C)
    days = (hours - hours[0]) // 24
    nd = int(days[-1]) + 1
    yf = np.where(ok, y, 0).astype(np.float64)
    w = ok.astype(np.float64)
    S = np.bincount(cells, weights=yf, minlength=48); N = np.bincount(cells, weights=w, minlength=48)
    dc = days * 48 + cells
    Sd = np.bincount(dc, weights=yf, minlength=nd * 48); Nd = np.bincount(dc, weights=w, minlength=nd * 48)
    num = S[cells] - Sd[dc]; den = N[cells] - Nd[dc]
    mu = np.where(den > 0, num / np.maximum(den, 1), np.nan)
    good = ok & np.isfinite(mu)
    r = np.where(good, (y - mu) ** 2 - mu, 0.0); q = np.where(good, mu ** 2, 0.0)
    R = np.bincount(days, weights=r, minlength=nd); Q = np.bincount(days, weights=q, minlength=nd)
    Rr, Qr = R.sum() - R[days], Q.sum() - Q[days]
    alpha = np.where(Qr > 0, np.maximum(Rr / np.where(Qr > 0, Qr, 1), 0.0), 0.0)
    return mu, alpha


def ppf_sf(C, mu, alpha, y_floor):
    """-> (q = 99.9% point, P(Y > q and Y >= floor)) per hour."""
    mu = np.maximum(mu, 1e-9)
    q = np.empty(len(mu)); p = np.empty(len(mu))
    po = alpha <= 1e-9
    if po.any():
        q[po] = stats.poisson.ppf(C.PEAK_QUANTILE, mu[po])
        p[po] = stats.poisson.sf(np.maximum(q[po], y_floor - 1), mu[po])
    nb = ~po
    if nb.any():
        n = 1.0 / alpha[nb]; pr = n / (n + mu[nb])
        q[nb] = stats.nbinom.ppf(C.PEAK_QUANTILE, n, pr)
        p[nb] = stats.nbinom.sf(np.maximum(q[nb], y_floor - 1), n, pr)
    return q, p


def find_waves(C, y, mu, q, ok):
    """Peak hours, onset/end walks and merging for one sub (indices into the month's hours)."""
    elig = ok & np.isfinite(mu)
    peaks = np.flatnonzero(elig & (y >= C.PEAK_MIN_ACCOUNTS) & (y > q))
    above = elig & (y > np.nan_to_num(mu, nan=np.inf))
    waves, merged = [], 0
    for p in peaks:
        if waves and p <= waves[-1][2]:
            merged += 1
            continue
        on = p
        for k in range(1, C.ONSET_MAX_HOURS + 1):
            if p - k < 0 or not above[p - k] or (waves and p - k <= waves[-1][2]):
                break
            on = p - k
        end = p
        for k in range(1, C.END_MAX_HOURS + 1):
            if p + k >= len(y) or not above[p + k]:
                break
            end = p + k
        waves.append((on, p, end))
    return waves, merged


def main(argv):
    if len(argv) != 2:
        sys.exit("usage: python -I wv_waves.py WORK_DIR MONTH")
    work, month = argv
    C = W.load_constants()
    W.check_month(C, month)
    t0 = time.time()
    meta = W.load_json(os.path.join(work, "outsiders.json"), C)
    if meta["month"] != month:
        raise W.Refused(f"outsiders step is for {meta['month']}")
    d = W.read_cols(os.path.join(work, "oa.npz.zst"), C)
    hours, ok = usable_hours(C, month, meta["index_start"])
    rows = []
    elig_hours = 0; chance = 0.0; npeaks = 0; nmerged = 0
    for i, s in enumerate(d["s"]):
        y = d["oa"][i].astype(np.float64)
        mu, alpha = expectation(C, y, hours, ok)
        good = ok & np.isfinite(mu)
        q = np.full(len(y), np.inf); pch = np.zeros(len(y))
        if good.any():
            q[good], pch[good] = ppf_sf(C, mu[good], alpha[good], C.PEAK_MIN_ACCOUNTS)
        elig_hours += int(good.sum()); chance += float(pch[good].sum())
        ws, merged = find_waves(C, y, mu, q, ok)
        nmerged += merged
        npeaks += int((good & (y >= C.PEAK_MIN_ACCOUNTS) & (y > q)).sum())
        for on, p, end in ws:
            rows.append((s, hours[on], hours[p], hours[end], y[p], mu[p], q[p]))
    cols = {"wave": np.arange(len(rows), dtype=np.int32),
            "s": np.array([r[0] for r in rows], "<u8"), "onset_h": np.array([r[1] for r in rows], np.int64),
            "peak_h": np.array([r[2] for r in rows], np.int64), "end_h": np.array([r[3] for r in rows], np.int64),
            "y": np.array([r[4] for r in rows]), "mu": np.array([r[5] for r in rows]), "q": np.array([r[6] for r in rows])}
    W.write_cols(os.path.join(work, "waves.npz.zst"), cols, C)
    usable = hours[ok]
    W.save_json(os.path.join(work, "waves.json"), {
        "month": month, "eligible_subs": int(len(d["s"])), "eligible_sub_hours": elig_hours,
        "peak_hours": npeaks, "peaks_merged_into_earlier_wave": nmerged, "waves": len(rows),
        "chance_peak_hours_model": round(chance, 2), "chance_peak_hours_1_in_1000": round(elig_hours * (1 - C.PEAK_QUANTILE), 2),
        "usable_from_h": int(usable[0]) if len(usable) else None, "usable_to_h": int(usable[-1]) if len(usable) else None,
        "usable_hours": int(ok.sum()), "seconds": round(time.time() - t0)}, C)
    print(f"waves: {len(rows)} from {npeaks} peak hours over {elig_hours:,} eligible sub-hours "
          f"(chance: {chance:.1f} model, {elig_hours / 1000:.1f} at 1 in 1,000), {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main(sys.argv[1:])
