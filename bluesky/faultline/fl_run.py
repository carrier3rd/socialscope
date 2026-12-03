#!/usr/bin/env python3
"""Fault Line on Bluesky, version 1 (description only). Design: socialscope-private
docs/drafts/fault-line-bluesky.md, section 7. Constants: fl_constants.py (hash pinned in fl_constants_lock.py).

Landfall: a top-level post by one of the target accounts (bluesky/config/targets.yaml), created in the landfall
window. Arrival: an account's first direct reply to that post within FOLLOW_H hours (the target itself excluded).
Passport (Bluesky form): the arrival is an OUTSIDER when the account made no direct reply to any post of that
target in the LOOKBACK_DAYS before it. Wave: the first post-age hour in which the post's outsider accounts exceed
the PEAK_QUANTILE point of a negative binomial fitted to the same account's OTHER landfalls at that hour, with at least PEAK_MIN_ACCOUNTS. Epicentre:
"quote-traced" when a quote of the post was created in the QUOTE_WINDOW_S before the wave's first outsider arrival
(quotes read from Bluesky's public API, app.bsky.feed.getQuotes); else "untraced".

Reads the tiagozip parquet files (read-only, local). Writes aggregates to OUT/faultline_bsky_v1.json (counts and
shares only, under-5 cells hidden) and a PRIVATE per-wave file OUT/waves_private.jsonl (post URIs, for hand checks;
never committed). Account DIDs exist only in memory. Progress lines on stdout.
usage: python -I fl_run.py --posts-dir DIR --out DIR
"""
import argparse, bisect, collections, hashlib, json, math, os, sys, time, urllib.parse, urllib.request
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fl_constants as C  # noqa: E402
import fl_constants_lock as L  # noqa: E402

T0 = time.time()


def say(m):
    print(f"[{time.time() - T0:6.0f} s] {m}", flush=True)


def check_constants():
    raw = open(os.path.join(HERE, "fl_constants.py"), "rb").read().replace(bytes([13, 10]), bytes([10]))
    h = hashlib.sha256(raw).hexdigest()    # line endings ignored (a Windows checkout may write CRLF)
    if h != L.CONSTANTS_SHA256:
        sys.exit(f"fl_constants.py sha256 {h} is not the pinned {L.CONSTANTS_SHA256}; stopping")
    return h


def epoch(day):
    return int(datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp())


# ---------------------------------------------------------------- pure steps (tested on synthetic data)
def arrivals(replies, posts):
    """replies: iterable of (replier, post_uri, t); posts: {uri: (target, t_post)} landfalls. -> list of
    (uri, replier, t) first replies within FOLLOW_H, the target's own replies left out."""
    first = {}
    for a, u, t in replies:
        p = posts.get(u)
        if p is None or a == p[0] or not (0 <= t - p[1] < C.FOLLOW_H * 3600):
            continue
        k = (u, a)
        if k not in first or t < first[k]:
            first[k] = t
    return [(u, a, t) for (u, a), t in first.items()]


def outsider_flags(arr, history, post_target):
    """history: {(replier, target): sorted reply times to ANY post of that target}. An arrival is an outsider when
    the replier has no reply to that target in [t - LOOKBACK, t)."""
    lb = C.LOOKBACK_DAYS * 86400
    out = []
    for u, a, t in arr:
        ts = history.get((a, post_target[u]), [])
        i = bisect.bisect_left(ts, t - lb)
        out.append(not (i < len(ts) and ts[i] < t))
    return out


def nb_ppf(mean, var, q):
    """Smallest y with P(Y <= y) >= q for a negative binomial with this mean and variance (method of moments);
    Poisson when var <= mean. Summed pmf; counts here are small."""
    if mean <= 0:
        return 0
    if var <= mean:
        lp = lambda y: -mean + y * math.log(mean) - math.lgamma(y + 1)
    else:
        r = mean * mean / (var - mean)
        pr = r / (r + mean)
        lp = lambda y: math.lgamma(y + r) - math.lgamma(r) - math.lgamma(y + 1) + r * math.log(pr) + y * math.log1p(-pr)
    c, y = 0.0, 0
    while y < 100000:
        c += math.exp(lp(y))
        if c >= q:
            return y
        y += 1
    return y


def find_waves(counts, post_account):
    """counts: {uri: [outsider accounts per post-age hour, FOLLOW_H long]}. -> {uri: onset hour}. A wave hour has
    at least PEAK_MIN_ACCOUNTS outsider accounts and more than the PEAK_QUANTILE point of a negative binomial fitted
    (method of moments) to the same account's OTHER landfalls at the same post-age hour."""
    by_acct = collections.defaultdict(list)
    for u, c in counts.items():
        by_acct[post_account[u]].append(u)
    waves = {}
    for acct, us in by_acct.items():
        n = len(us)
        if n < C.MIN_ACCOUNT_LANDFALLS:
            continue
        S = [sum(counts[u][h] for u in us) for h in range(C.FOLLOW_H)]
        S2 = [sum(counts[u][h] ** 2 for u in us) for h in range(C.FOLLOW_H)]
        for u in us:
            for h in range(C.FOLLOW_H):
                y = counts[u][h]
                if y < C.PEAK_MIN_ACCOUNTS:
                    continue
                m = (S[h] - y) / (n - 1)
                v = max(0.0, (S2[h] - y * y) / (n - 1) - m * m) * (n - 1) / max(n - 2, 1)
                if y > nb_ppf(m, v, C.PEAK_QUANTILE):
                    waves[u] = h
                    break
    return waves


def label(t_first, quote_times):
    """quote-traced when a quote was created in [t_first - QUOTE_WINDOW_S, t_first]."""
    return C.LABELS[0] if any(t_first - C.QUOTE_WINDOW_S <= q <= t_first for q in quote_times) else C.LABELS[1]


def cell(n):
    return n if n >= C.MIN_CELL else "under 5"


# ---------------------------------------------------------------- data and API
def load(posts_dir, targets):
    import duckdb
    files = [os.path.join(posts_dir, f"{m}.parquet").replace("\\", "/") for m in ("2026-09", "2026-10")]
    for f in files:
        if not os.path.exists(f):
            sys.exit(f"missing {f}")
    src = "read_parquet([" + ",".join(f"'{f}'" for f in files) + "])"
    con = duckdb.connect()
    con.execute("create temp table tgt(did varchar, side varchar)")
    con.executemany("insert into tgt values (?, ?)", list(targets.items()))
    say("reading target posts")
    tp = con.execute(f"""select distinct uri, did, epoch(created_at)::bigint, reply_to is null from {src}
                         where did in (select did from tgt) and created_at is not null""").fetchall()
    say(f"target posts (Sep-Oct): {len(tp):,}")
    con.execute("create temp table tpu(uri varchar, did varchar)")
    con.executemany("insert into tpu values (?, ?)", [(u, d) for u, d, _, _ in tp])
    say("reading direct replies to target posts")
    rep = con.execute(f"""select distinct r.uri, r.did, t.uri, t.did, epoch(r.created_at)::bigint from {src} r
                          join tpu t on r.reply_to = t.uri where r.created_at is not null""").fetchall()
    say(f"direct replies to target posts: {len(rep):,}")
    return tp, rep


def get_quotes(uri, ua):
    out, cur = [], None
    for _ in range(50):
        p = {"uri": uri, "limit": 100}
        if cur:
            p["cursor"] = cur
        for k in range(4):
            try:
                req = urllib.request.Request("https://public.api.bsky.app/xrpc/app.bsky.feed.getQuotes?" +
                                             urllib.parse.urlencode(p), headers=ua)
                with urllib.request.urlopen(req, timeout=60) as r:
                    d = json.loads(r.read())
                break
            except Exception:
                if k == 3:
                    return None
                time.sleep(3 * (k + 1))
        for x in d.get("posts", []):
            ca = (x.get("record") or {}).get("createdAt")
            if ca:
                out.append(datetime.fromisoformat(ca.replace("Z", "+00:00")).timestamp())
        cur = d.get("cursor")
        if not cur or not d.get("posts"):
            break
        time.sleep(0.3)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--posts-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--targets", default=os.path.join(HERE, "..", "config", "targets.yaml"))
    a = ap.parse_args(argv)
    if os.path.exists(os.path.join(a.out, "faultline_bsky_v1.json")):
        sys.exit("output exists; not overwriting")
    csha = check_constants()
    import yaml
    cfg = yaml.safe_load(open(a.targets, encoding="utf-8"))
    targets = {x["did"]: side for side in C.SIDES for x in cfg["sides"][side]}
    say(f"start: {len(targets)} target accounts, constants v{C.VERSION} {csha[:12]}")
    tp, rep = load(a.posts_dir, targets)
    lo, hi = epoch(C.LANDFALL_FROM), epoch(C.LANDFALL_TO)
    post_target = {u: d for u, d, _, _ in tp}
    land = {u: (d, t) for u, d, t, top in tp if top and lo <= t < hi}
    history = collections.defaultdict(list)
    for _, a_, u, d, t in rep:
        history[(a_, d)].append(t)
    for v in history.values():
        v.sort()
    arr = arrivals(((a_, u, t) for _, a_, u, _, t in rep), land)
    flags = outsider_flags(arr, history, post_target)
    say(f"landfalls {len(land):,}; arrivals {len(arr):,}; outsiders {sum(flags):,}")
    counts = {u: [0] * C.FOLLOW_H for u in land}
    first_out = {}
    for (u, a_, t), o in zip(arr, flags):
        if o:
            h = (t - land[u][1]) // 3600
            counts[u][h] += 1
    waves = find_waves(counts, {u: land[u][0] for u in land})
    for (u, a_, t), o in zip(arr, flags):
        if o and u in waves and (t - land[u][1]) // 3600 == waves[u]:
            first_out[u] = min(first_out.get(u, t), t)
    say(f"waves: {len(waves):,}; reading quotes for each wave post (public API)")
    ua = {"User-Agent": "research-faultline/0.1"}
    labs, qfail, private = {}, 0, []
    for i, u in enumerate(sorted(waves), 1):
        q = get_quotes(u, ua)
        if q is None:
            qfail += 1; labs[u] = "quotes not read"
        else:
            labs[u] = label(first_out[u], q)
        private.append({"uri": u, "onset_hour": waves[u], "label": labs[u]})
        if i % 25 == 0:
            say(f"quotes: {i}/{len(waves)}")
        time.sleep(0.2)
    # aggregates by side
    res = {"label": "DEVELOPMENT DATA, description only (Fault Line on Bluesky v1)", "credit": "Data from tiago.zip/datasets",
           "constants_version": C.VERSION, "constants_sha256": csha, "script_sha256":
           hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest(),
           "landfall_window_utc": [C.LANDFALL_FROM, C.LANDFALL_TO], "quotes_not_read": qfail, "sides": {}}
    for side in C.SIDES:
        us = [u for u in land if targets[land[u][0]] == side]
        ws = [u for u in us if u in waves]
        n_arr = sum(1 for (u, _, _) in arr if targets[land[u][0]] == side)
        n_out = sum(1 for (u, _, _), o in zip(arr, flags) if o and targets[land[u][0]] == side)
        late = [u for u in ws if waves[u] >= C.LATE_HOUR]
        res["sides"][side] = {
            "accounts": sum(1 for d in targets if targets[d] == side), "landfalls": len(us),
            "arrivals": n_arr, "outsider_share": round(n_out / n_arr, 4) if n_arr else None,
            "waves": cell(len(ws)), "wave_share_of_landfalls": round(len(ws) / len(us), 4) if us else None,
            "late_waves": cell(len(late)),
            "labels_all": {l: cell(sum(1 for u in ws if labs[u] == l)) for l in C.LABELS + ("quotes not read",)},
            "labels_late": {l: cell(sum(1 for u in late if labs[u] == l)) for l in C.LABELS + ("quotes not read",)},
            "onset_hour_counts": {str(h): cell(n) for h, n in sorted(collections.Counter(waves[u] for u in ws).items())}}
    os.makedirs(a.out, exist_ok=True)
    json.dump(res, open(os.path.join(a.out, "faultline_bsky_v1.json"), "w"), indent=1)
    with open(os.path.join(a.out, "waves_private.jsonl"), "w") as fh:
        fh.write("".join(json.dumps(r) + "\n" for r in private))
    say("done")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
