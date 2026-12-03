#!/usr/bin/env python3
"""Moth: Lamp on Bluesky (development look). Design: socialscope-private docs/drafts/moth-bluesky.md.
Constants: moth_constants.py (hash pinned in moth_constants_lock.py).

Units: top-level posts in the window that name Hasan Piker in a searchable spelling (arm "vis") or only in a
misspelled one that keeps the surname (arm "inv"). Outcome per unit, within FOLLOW_H hours of direct replies (the
poster's own left out): any OUTSIDER reply (no reply to that poster in the LOOKBACK_DAYS before, no follow of the
poster seen in the data) and any REGULAR reply (a reply to that poster in the look-back). Mantel-Haenszel risk ratio
vis over inv per outcome, strata = poster activity band x weekday x hour band; bootstrap by poster.

Reads the tiagozip parquet files read-only. Writes OUT/moth_v1_<window>.json (aggregates; cells under 5 hidden),
OUT/units_private.jsonl (post URIs and arm, for hand checks; never committed) and OUT/status.txt. Account DIDs
exist only in memory. Data from tiago.zip/datasets.
usage: python -I moth_run.py --data DIR --out DIR --window development
"""
import argparse, bisect, collections, hashlib, json, os, sys, time
from datetime import datetime, timezone

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import moth_constants as C  # noqa: E402
import moth_constants_lock as L  # noqa: E402

T0 = time.time()
STATUS = None


def say(m):
    line = f"[{time.time() - T0:6.0f} s] {m}"
    print(line, flush=True)
    if STATUS:
        with open(STATUS, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")


def check_constants():
    raw = open(os.path.join(HERE, "moth_constants.py"), "rb").read().replace(bytes([13, 10]), bytes([10]))
    h = hashlib.sha256(raw).hexdigest()
    if h != L.CONSTANTS_SHA256:
        sys.exit(f"moth_constants.py sha256 {h} is not the pinned {L.CONSTANTS_SHA256}; stopping")
    return h


def epoch(day):
    return int(datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp())


def did_of(uri):
    """at://did:plc:x/app.bsky.feed.post/rkey -> did:plc:x"""
    return uri.split("/")[2] if uri and uri.startswith("at://") else None


# ---------------------------------------------------------------- pure steps (tested on synthetic data)
def band(x, edges):
    return sum(x >= e for e in edges) - 1


def stratum(t, n_prior, n_replies=None):
    """v1 strata: activity band x weekday x hour band; v2 adds the band of replies the poster drew before."""
    d = datetime.fromtimestamp(t, timezone.utc)
    s = (band(n_prior, C.ACTIVITY_BANDS), d.weekday(), band(d.hour, C.HOUR_BANDS))
    return s if n_replies is None else s + (band(n_replies, C.PRIOR_REPLY_BANDS),)


def outcomes(units, replies, reply_hist, follows):
    """units: {uri: (poster, t)}; replies: iterable of (replier, parent_uri, t); reply_hist: {(replier, poster): sorted
    reply times}; follows: {(follower, poster): first follow time}. -> {uri: (has_outsider, has_regular)}.
    v3 (review Dec 3 2026): a replier's group is fixed at the UNIT's time, not at each reply: regular = a reply to
    that poster in [t_unit - LOOKBACK, t_unit); follower = a follow of the poster seen before t_unit (neither
    group); else outsider. Replies after the unit (to it or elsewhere) and follows after it never change the group."""
    lb, fh = C.LOOKBACK_DAYS * 86400, C.FOLLOW_H * 3600
    out = {u: [False, False] for u in units}
    for a, pu, t in replies:
        u = units.get(pu)
        if u is None or a == u[0] or not (0 <= t - u[1] < fh):
            continue
        tu = u[1]
        ts = reply_hist.get((a, u[0]), [])
        i = bisect.bisect_left(ts, tu - lb)
        regular = i < len(ts) and ts[i] < tu
        if regular:
            out[pu][1] = True
            continue
        ft = follows.get((a, u[0]))
        if ft is not None and ft < tu:
            continue                       # followed the poster before the post, no recent reply: neither group
        out[pu][0] = True
    return {u: tuple(v) for u, v in out.items()}


def mh_rr(rows):
    """rows: list of (stratum, arm 'vis'|'inv', event 0/1). -> (rr, strata used). Strata with both arms only."""
    s = collections.defaultdict(lambda: np.zeros(4))      # a (vis events), n1 (vis), c (inv events), n0 (inv)
    for st, arm, ev in rows:
        k = s[st]
        if arm == "vis":
            k[0] += ev; k[1] += 1
        else:
            k[2] += ev; k[3] += 1
    num = den = 0.0
    used = 0
    for a, n1, c, n0 in s.values():
        if n1 and n0:
            used += 1
            num += a * n0 / (n1 + n0); den += c * n1 / (n1 + n0)
    return (num / den if den else None), used


def mh_boot(units_rows, nboot, seed):
    """units_rows: list of (poster, stratum, arm, ev_out, ev_reg). Bootstrap by poster. -> dict per outcome of draws
    (array of RR, nan where undefined), paired (same poster draws for both outcomes)."""
    posters = sorted({r[0] for r in units_rows})
    pi = {p: i for i, p in enumerate(posters)}
    strata = sorted({r[1] for r in units_rows})
    si = {s: i for i, s in enumerate(strata)}
    S = len(strata)
    M = np.zeros((len(posters), S * 6))           # per stratum: vis n, vis out, vis reg, inv n, inv out, inv reg
    for p, st, arm, eo, er in units_rows:
        b = si[st] * 6 + (0 if arm == "vis" else 3)
        M[pi[p], b] += 1; M[pi[p], b + 1] += eo; M[pi[p], b + 2] += er
    rng = np.random.default_rng(seed)
    res = {"out": [], "reg": []}
    P = len(posters)
    for start in range(0, nboot, 250):
        B = min(250, nboot - start)
        W = rng.multinomial(P, np.full(P, 1.0 / P), size=B).astype(float)
        X = (W @ M).reshape(B, S, 6)
        n1, n0 = X[:, :, 0], X[:, :, 3]
        N = n1 + n0
        ok = (n1 > 0) & (n0 > 0)
        with np.errstate(divide="ignore", invalid="ignore"):
            for name, j in (("out", 1), ("reg", 2)):
                num = np.where(ok, X[:, :, j] * n0 / N, 0).sum(1)
                den = np.where(ok, X[:, :, 3 + j] * n1 / N, 0).sum(1)
                res[name].append(np.where(den > 0, num / den, np.nan))
    return {k: np.concatenate(v) for k, v in res.items()}


def ci(draws):
    d = draws[np.isfinite(draws)]
    if len(draws) == 0 or len(d) < 0.95 * len(draws):
        return None
    return {"lo": round(float(np.percentile(d, 2.5)), 4), "hi": round(float(np.percentile(d, 97.5)), 4),
            "nonfinite_share": round(1 - len(d) / len(draws), 4)}


def cell(n):
    return n if n >= 5 or n == 0 else "under 5"


# ---------------------------------------------------------------- data
def month_files(data, lo, hi):
    fs = []
    for f in sorted(os.listdir(os.path.join(data, "posts"))):
        m = f[:7]
        a = epoch(m + "-01")
        y, mo = int(m[:4]), int(m[5:7])
        b = epoch(f"{y + (mo == 12)}-{(mo % 12) + 1:02d}-01")
        if a < hi and b > lo:
            fs.append(m)
    return fs


def main(argv=None):
    global STATUS
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--window", required=True, choices=sorted(C.WINDOWS))
    a = ap.parse_args(argv)
    sha = check_constants()
    if a.window == "heldout" and not C.FROZEN:
        sys.exit("the held-out window runs only after Moth is frozen (moth_constants.FROZEN); stopping")
    os.makedirs(a.out, exist_ok=True)
    res_path = os.path.join(a.out, f"moth_v{C.VERSION}_{a.window}.json")
    if os.path.exists(res_path):
        sys.exit(f"{res_path} exists; new results go to a new folder")
    STATUS = os.path.join(a.out, "status.txt")
    open(STATUS, "w").close()
    say(f"started: Moth v{C.VERSION}, window {a.window}, constants {sha[:12]}")
    import duckdb
    con = duckdb.connect()
    con.execute("SET memory_limit='3GB'; SET threads=4; SET TimeZone='UTC'")
    lo, hi = (epoch(x) for x in C.WINDOWS[a.window])
    hist_lo = max(epoch(C.DATA_FROM), lo - C.LOOKBACK_DAYS * 86400)
    rep_hi = hi + C.FOLLOW_H * 3600
    months = month_files(a.data, hist_lo, rep_hi)
    pf = lambda m: os.path.join(a.data, "posts", m + ".parquet").replace("\\", "/")
    B, E = r"(^|[^a-z0-9])", r"([^a-z0-9]|$)"

    # 1. units
    units = {}
    for m in month_files(a.data, lo, hi):
        rows = con.execute(f"""SELECT uri, did, epoch(created_at)::BIGINT t,
              regexp_matches(x, '{B}({C.SEARCHABLE}){E}') v, regexp_matches(x, '{B}({C.UNSEARCHABLE}){E}') i,
              regexp_matches(x, '{C.TAG}') tag
            FROM (SELECT uri, did, created_at, lower(text) x FROM read_parquet('{pf(m)}')
                  WHERE reply_to IS NULL AND (text ILIKE '%piker%' OR text ILIKE '%pikk%' OR text ILIKE '%pyker%' OR text ILIKE '%hasanabi%' OR text ILIKE '%hassanabi%'))
            WHERE epoch(created_at) >= {lo} AND epoch(created_at) < {hi}""").fetchall()
        for uri, did, t, v, i, tag in rows:
            if v or i:
                units[uri] = dict(p=did, t=int(t), arm="vis" if v else "inv", tag=bool(tag))
        say(f"1/5 units: {m} read, {len(units):,} units so far")
    posters = sorted({u["p"] for u in units.values()})
    con.execute("CREATE TABLE P(did VARCHAR)")
    con.executemany("INSERT INTO P VALUES (?)", [(p,) for p in posters])

    # 2. poster activity (their own posts) and 3. replies to posters (history and outcomes)
    own = collections.defaultdict(list)
    reps, hist = [], collections.defaultdict(list)
    for k, m in enumerate(months):
        for did, t in con.execute(f"""SELECT did, epoch(created_at)::BIGINT FROM read_parquet('{pf(m)}')
                                     WHERE did IN (SELECT did FROM P)""").fetchall():
            own[did].append(int(t))
        for did, parent, t in con.execute(f"""SELECT did, reply_to, epoch(created_at)::BIGINT FROM read_parquet('{pf(m)}')
                 WHERE reply_to IS NOT NULL AND split_part(reply_to, '/', 3) IN (SELECT did FROM P)""").fetchall():
            t = int(t)
            hist[(did, did_of(parent))].append(t)
            if parent in units:
                reps.append((did, parent, t))
        say(f"2-3/5 activity and replies: {m} read ({k + 1}/{len(months)}), {len(reps):,} replies to units")
    for v in own.values():
        v.sort()
    for v in hist.values():
        v.sort()
    got = collections.defaultdict(list)                  # poster -> times of replies from others
    for (r, p), ts in hist.items():
        if r != p and p is not None:
            got[p].extend(ts)
    for v in got.values():
        v.sort()

    # 4. follows of posters (create events), first time per (follower, poster)
    follows = {}
    for m in month_files(a.data, epoch(C.DATA_FROM), rep_hi):     # every follows file from the data's start
        f = os.path.join(a.data, "follows", m + ".parquet").replace("\\", "/")
        if not os.path.exists(f):
            continue
        for fo, su, t in con.execute(f"""SELECT follower, subject, min(epoch(created_at))::BIGINT FROM read_parquet('{f}')
                 WHERE op = 'create' AND subject IN (SELECT did FROM P) GROUP BY 1, 2""").fetchall():
            k = (fo, su)
            if k not in follows or t < follows[k]:
                follows[k] = int(t)
        say(f"4/5 follows: {m} read, {len(follows):,} follower-poster pairs")

    # 5. outcomes, strata, comparison
    oc = outcomes({u: (d["p"], d["t"]) for u, d in units.items()}, reps, hist, follows)
    rows = []
    for u, d in units.items():
        ts = own.get(d["p"], [])
        n_prior = bisect.bisect_left(ts, d["t"]) - bisect.bisect_left(ts, d["t"] - C.LOOKBACK_DAYS * 86400)
        g = got.get(d["p"], [])
        n_rep = bisect.bisect_left(g, d["t"]) - bisect.bisect_left(g, d["t"] - C.LOOKBACK_DAYS * 86400)
        d["st"] = stratum(d["t"], n_prior, n_rep)
        d["st1"] = stratum(d["t"], n_prior)
        rows.append((d["p"], d["st"], d["arm"], int(oc[u][0]), int(oc[u][1])))
    say(f"5/5 comparing: {len(rows):,} units, {len(posters):,} posters, bootstrap {C.NBOOT:,}")

    arms_of = collections.defaultdict(set)
    for r in rows:
        arms_of[r[0]].add(r[2])
    both_arm_posters = {p for p, s in arms_of.items() if s == {"vis", "inv"}}

    def block(rs):
        n = collections.Counter(r[2] for r in rs)
        desc = {arm: {"units": cell(n[arm]), "posters": cell(len({r[0] for r in rs if r[2] == arm})),
                      "share_with_outsider": round(sum(r[3] for r in rs if r[2] == arm) / n[arm], 4) if n[arm] else None,
                      "share_with_regular": round(sum(r[4] for r in rs if r[2] == arm) / n[arm], 4) if n[arm] else None}
                for arm in ("vis", "inv")}
        if n["inv"] < C.MIN_ARM:
            return {"arms": desc, "note": f"counts only: under {C.MIN_ARM} unsearchable units"}
        ro, so = mh_rr([(r[1], r[2], r[3]) for r in rs])
        rg, _ = mh_rr([(r[1], r[2], r[4]) for r in rs])
        dr = mh_boot(rs, C.NBOOT, C.SEED)
        with np.errstate(divide="ignore", invalid="ignore"):
            ratio = dr["out"] / dr["reg"]
        both = [r for r in rs if r[1] in {x[1] for x in rs if x[2] == "vis"} & {x[1] for x in rs if x[2] == "inv"}]
        return {"arms": desc, "strata_used": so,
                "units_in_strata_with_both_arms": {arm: cell(sum(1 for r in both if r[2] == arm)) for arm in ("vis", "inv")},
                "outsiders": {"rr_mh": round(ro, 4) if ro else None, "ci": ci(dr["out"]),
                              "p_one_sided_above_1": round(float(np.mean(dr["out"][np.isfinite(dr["out"])] <= 1)), 4)},
                "regulars": {"rr_mh": round(rg, 4) if rg else None, "ci": ci(dr["reg"])},
                "outsider_rr_over_regular_rr": {"est": round(ro / rg, 4) if (ro and rg) else None, "ci": ci(ratio)}}

    report = {
        "study": "Moth (Lamp on Bluesky), development look; description only, nothing frozen",
        "credit": "Data from tiago.zip/datasets",
        "constants_version": C.VERSION, "constants_sha256": sha, "window": a.window, "window_utc": C.WINDOWS[a.window],
        "months_read": months,
        "all_units": block(rows),
        "v1_strata_for_comparison": block([(r[0], d["st1"]) + r[2:] for r, d in zip(rows, units.values())]),
        "within_poster": block([(r[0], ("poster", r[0])) + r[2:] for r in rows if r[0] in both_arm_posters]),
        "without_hashtag_units": block([r for r, (u, d) in zip(rows, units.items()) if not d["tag"]]),
        "hashtag_units": {arm: cell(sum(1 for d in units.values() if d["tag"] and d["arm"] == arm)) for arm in ("vis", "inv")},
        "posters_with_both_arms": cell(len(both_arm_posters)),
        "limits": ["follows made before 2026-07-01 are not in the data: some outsiders are old followers",
                   "a search for the surname alone finds both arms",
                   "keyword feeds and keyword search cannot be told apart"],
        "generated": datetime.now(timezone.utc).isoformat(), "seconds": round(time.time() - T0)}
    with open(os.path.join(a.out, "units_private.jsonl"), "w", encoding="utf-8", newline="\n") as fh:
        for u, d in sorted(units.items()):
            fh.write(json.dumps({"uri": u, "arm": d["arm"], "tag": d["tag"], "out": oc[u][0], "reg": oc[u][1]}) + "\n")
    tmp = res_path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=1)
    os.replace(tmp, res_path)
    say(f"finished: {res_path}")


if __name__ == "__main__":
    main()
