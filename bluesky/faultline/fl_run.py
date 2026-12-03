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

Reads the tiagozip parquet files (read-only, local). Writes aggregates to OUT/faultline_bsky_v3.json (counts and
shares only, under-5 cells hidden) and a PRIVATE per-wave file OUT/waves_private.jsonl (post URIs, for hand checks;
never committed). Account DIDs exist only in memory. Progress lines on stdout.
usage: python -I fl_run.py --posts-dir DIR --out DIR
"""
import argparse, bisect, collections, hashlib, json, math, os, random, sys, time, urllib.parse, urllib.request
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


def path_flags(wave_arrivals, quotes, quote_replies):
    """v2. wave_arrivals: [(account, t)]; quotes: [(quote_uri, quoter, t_quote)]; quote_replies: {quote_uri:
    [(account, t)]}. An arrival came through a quote when, within PATH_WINDOW_S before arriving (and not before the
    quote existed), the account made that quote or replied directly to it. -> list of bools."""
    out = []
    for a, t in wave_arrivals:
        lo = t - C.PATH_WINDOW_S
        hit = False
        for qu, qa, qt in quotes:
            if qt >= t:
                continue
            if qa == a and qt >= lo:
                hit = True; break
            if any(ra == a and max(lo, qt) <= rt < t for ra, rt in quote_replies.get(qu, ())):
                hit = True; break
        out.append(hit)
    return out


def path_kinds(acct, t, quotes, quote_replies, likes):
    """Which routes put this arrival on a path: {"made the quote", "replied", "liked"} (description)."""
    lo, out = t - C.PATH_WINDOW_S, set()
    for qu, qa, qt in quotes:
        if qt >= t:
            continue
        if qa == acct and qt >= lo:
            out.add("made the quote")
        if any(a == acct and max(lo, qt) <= x < t for a, x in quote_replies.get(qu, ())):
            out.add("replied")
        if any(a == acct and max(lo, qt) <= x < t for a, x in likes.get(qu, ())):
            out.add("liked")
    return out


def label_v2(n_path, n, quote_nearby):
    if n and n_path / n >= C.PATH_MIN_SHARE:
        return C.LABELS_V2[0]
    return C.LABELS_V2[1] if quote_nearby else C.LABELS_V2[2]


def cell(n):
    return n if n >= C.MIN_CELL else "under 5"


# ---------------------------------------------------------------- data and API
MONTHS = ("2026-09", "2026-10")      # set from the chosen window in main()


def load(posts_dir, targets):
    import duckdb
    files = [os.path.join(posts_dir, f"{m}.parquet").replace("\\", "/") for m in MONTHS]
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


def _src(posts_dir, kind="posts"):
    base = posts_dir if kind == "posts" else os.path.join(os.path.dirname(posts_dir.rstrip("/\\")), "follows")
    files = [os.path.join(base, f"{m}.parquet").replace("\\", "/") for m in MONTHS]
    return "read_parquet([" + ",".join(f"'{f}'" for f in files) + "])"


def load_quote_replies(posts_dir, quote_uris):
    """{quote_uri: [(account, t)]} direct replies to the quotes, from the Sep-Oct posts files."""
    import duckdb
    con = duckdb.connect()
    con.execute("create temp table q(uri varchar)")
    con.executemany("insert into q values (?)", [(u,) for u in quote_uris])
    out = collections.defaultdict(list)
    for qu, acct, t in con.execute(f"""select reply_to, did, epoch(created_at)::bigint from {_src(posts_dir)}
                                       where reply_to in (select uri from q) and created_at is not null""").fetchall():
        out[qu].append((acct, t))
    return out


def load_follows(posts_dir, followers, subjects):
    """{(follower, subject): first follow-create time} for the given accounts, Sep-Oct follow files."""
    import duckdb
    con = duckdb.connect()
    con.execute("create temp table fa(d varchar)"); con.execute("create temp table fs(d varchar)")
    con.executemany("insert into fa values (?)", [(x,) for x in followers])
    con.executemany("insert into fs values (?)", [(x,) for x in subjects])
    rows = con.execute(f"""select follower, subject, min(epoch(created_at))::bigint from {_src(posts_dir, 'follows')}
                           where op = 'create' and follower in (select d from fa) and subject in (select d from fs)
                           group by follower, subject""").fetchall()
    return {(f, s_): t for f, s_, t in rows}


def get_followers(dids, ua):
    out, dids = {}, sorted(dids)
    for i in range(0, len(dids), 25):
        q = urllib.parse.urlencode([("actors", d) for d in dids[i:i + 25]])
        try:
            with urllib.request.urlopen(urllib.request.Request(
                    "https://public.api.bsky.app/xrpc/app.bsky.actor.getProfiles?" + q, headers=ua), timeout=60) as r:
                for p in json.loads(r.read()).get("profiles", []):
                    out[p["did"]] = p.get("followersCount", 0)
        except Exception:
            pass
        time.sleep(0.3)
    return out


def get_likes(uri, ua):
    """[(liker, t)] for a post from the public API (getLikes; like createdAt). None when it could not be read."""
    out, cur = [], None
    for _ in range(200):
        p = {"uri": uri, "limit": 100}
        if cur:
            p["cursor"] = cur
        for k in range(4):
            try:
                req = urllib.request.Request("https://public.api.bsky.app/xrpc/app.bsky.feed.getLikes?" +
                                             urllib.parse.urlencode(p), headers=ua)
                with urllib.request.urlopen(req, timeout=60) as r:
                    d = json.loads(r.read())
                break
            except Exception:
                if k == 3:
                    return None
                time.sleep(3 * (k + 1))
        for x in d.get("likes", []):
            ca = x.get("createdAt")
            if ca and (x.get("actor") or {}).get("did"):
                out.append((x["actor"]["did"], datetime.fromisoformat(ca.replace("Z", "+00:00")).timestamp()))
        cur = d.get("cursor")
        if not cur or not d.get("likes"):
            break
        time.sleep(0.15)
    return out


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
                out.append((x["uri"], (x.get("author") or {}).get("did"),
                            datetime.fromisoformat(ca.replace("Z", "+00:00")).timestamp()))
        cur = d.get("cursor")
        if not cur or not d.get("posts"):
            break
        time.sleep(0.3)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--posts-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--window", default="main", choices=sorted(C.WINDOWS), help="a named window from fl_constants")
    ap.add_argument("--targets", default=os.path.join(HERE, "..", "config", "targets.yaml"))
    a = ap.parse_args(argv)
    if os.path.exists(os.path.join(a.out, "faultline_bsky_v3.json")):
        sys.exit("output exists; not overwriting")
    csha = check_constants()
    global MONTHS
    w_from, w_to, MONTHS = C.WINDOWS[a.window]
    import yaml
    cfg = yaml.safe_load(open(a.targets, encoding="utf-8"))
    targets = {x["did"]: side for side in C.SIDES for x in cfg["sides"][side]}
    say(f"start: {len(targets)} target accounts, constants v{C.VERSION} {csha[:12]}, window {a.window} {w_from} to {w_to}")
    tp, rep = load(a.posts_dir, targets)
    lo, hi = epoch(w_from), epoch(w_to)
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
    # v2: controls (same account, non-wave landfalls, same post-age hour), seeded
    rng = random.Random(C.SEED)
    by_acct = collections.defaultdict(list)
    for u in sorted(land):
        if u not in waves:
            by_acct[land[u][0]].append(u)
    controls = {}
    for u in sorted(waves):
        pool = by_acct[land[u][0]]
        for c in rng.sample(pool, min(C.CONTROLS_PER_WAVE, len(pool))):
            controls[c] = (u, waves[u])
    hour_of = {u: waves[u] for u in waves}
    hour_of.update({c: h for c, (_, h) in controls.items()})
    onset_arr = collections.defaultdict(list)          # post -> [(account, t)] outsiders in its reference hour
    for (u, a_, t), o in zip(arr, flags):
        if o and u in hour_of and (t - land[u][1]) // 3600 == hour_of[u]:
            onset_arr[u].append((a_, t))
    say(f"waves: {len(waves):,}; controls {len(controls):,}; reading quotes (public API)")
    ua = {"User-Agent": "research-faultline/0.1"}
    quotes, qfail = {}, 0
    for i, u in enumerate(sorted(hour_of), 1):
        q = get_quotes(u, ua)
        if q is None:
            qfail += 1
        quotes[u] = q
        if i % 25 == 0:
            say(f"quotes: {i}/{len(hour_of)}")
        time.sleep(0.2)
    qreplies = load_quote_replies(a.posts_dir, {qu for q in quotes.values() if q for qu, _, _ in q})
    say(f"direct replies to those quotes in the files: {sum(len(v) for v in qreplies.values()):,}")
    # v3: likes of the quotes that could matter (made before the end of the reference hour, at most 12 h before it)
    want = set()
    for u, q in quotes.items():
        if not q:
            continue
        h0 = land[u][1] + hour_of[u] * 3600
        want |= {qu for qu, _, qt in q if h0 - C.PATH_WINDOW_S <= qt < h0 + 3600}
    likes, lfail = {}, 0
    for i, qu in enumerate(sorted(want), 1):
        lk = get_likes(qu, ua)
        if lk is None:
            lfail += 1; lk = []
        likes[qu] = lk
        if i % 100 == 0:
            say(f"likes: {i}/{len(want)} quotes, {sum(len(v) for v in likes.values()):,} likes so far")
        time.sleep(0.15)
    say(f"likes read for {len(want):,} quotes ({lfail} failed): {sum(len(v) for v in likes.values()):,} likes")
    touched = collections.defaultdict(list)                  # quote -> [(account, t)]: replies and likes
    for qu, v in qreplies.items():
        touched[qu].extend(v)
    for qu, v in likes.items():
        touched[qu].extend(v)
    by_kind = collections.Counter()
    labs, labs2, private, share = {}, {}, [], {}
    for u in hour_of:
        q = quotes[u]
        if q is None:
            labs[u] = labs2[u] = "quotes not read"; continue
        fl = path_flags(onset_arr[u], q, touched)
        share[u] = (sum(fl), len(fl))
        if u in waves:
            for (acct, t), hit in zip(onset_arr[u], fl):
                if hit:
                    kinds = path_kinds(acct, t, q, qreplies, likes)
                    for k_ in kinds:
                        by_kind[k_] += 1
        if u in waves:
            labs[u] = label(first_out[u], [t for _, _, t in q])
            labs2[u] = label_v2(sum(fl), len(fl), labs[u] == C.LABELS[0])
            private.append({"uri": u, "onset_hour": waves[u], "label_v1": labs[u], "label_v2": labs2[u],
                            "path": sum(fl), "arrivals": len(fl)})
    # description: follower counts of path quoters (read now), follows of path quoters before arriving
    path_quoters = collections.defaultdict(set)
    for u in waves:
        q = quotes[u] or []
        fl = path_flags(onset_arr[u], q, touched)
        for (acct, t), hit in zip(onset_arr[u], fl):
            if hit:
                for qu, qa, qt in q:
                    if qt < t and (qa == acct or any(ra == acct for ra, _ in touched.get(qu, ()))):
                        path_quoters[u].add(qa)
    followers = get_followers({d for v in path_quoters.values() for d in v if d}, ua)
    fol = load_follows(a.posts_dir, {acct for u in waves for acct, _ in onset_arr[u]},
                       {d for v in path_quoters.values() for d in v if d})
    lab_set = C.LABELS_V2 + ("quotes not read",)
    res = {"label": "DEVELOPMENT DATA, description only (Fault Line on Bluesky v3: quote path tracing with likes)",
           "credit": "Data from tiago.zip/datasets",
           "constants_version": C.VERSION, "constants_sha256": csha, "script_sha256":
           hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest(),
           "window": a.window, "landfall_window_utc": [w_from, w_to], "months": list(MONTHS), "quotes_not_read": qfail,
           "like_lists_read": len(want), "like_lists_failed": lfail,
           "wave_path_arrivals_by_route": {k: cell(v) for k, v in by_kind.items()}, "sides": {}}
    for side in C.SIDES:
        us = [u for u in land if targets[land[u][0]] == side]
        ws = [u for u in us if u in waves]
        cs = [c for c in controls if targets[land[c][0]] == side]
        n_arr = sum(1 for (u, _, _) in arr if targets[land[u][0]] == side)
        n_out = sum(1 for (u, _, _), o in zip(arr, flags) if o and targets[land[u][0]] == side)
        late = [u for u in ws if waves[u] >= C.LATE_HOUR]
        pw = [share[u] for u in ws if u in share]; pc = [share[c] for c in cs if c in share]
        pwl = [share[u] for u in late if u in share]
        pcl = [share[c] for c in cs if c in share and controls[c][1] >= C.LATE_HOUR]
        pool = lambda xs: {"path_arrivals": sum(x for x, _ in xs), "arrivals": sum(n for _, n in xs),
                           "share": round(sum(x for x, _ in xs) / sum(n for _, n in xs), 4) if sum(n for _, n in xs) else None}
        fq = sorted(followers[d] for u in ws for d in path_quoters.get(u, ()) if d in followers)
        wave_accts = [(acct, t, u) for u in ws for acct, t in onset_arr[u]]
        nf = sum(1 for acct, t, u in wave_accts if any(fol.get((acct, d), 1e18) < t for d in path_quoters.get(u, ())))
        res["sides"][side] = {
            "accounts": sum(1 for d in targets if targets[d] == side), "landfalls": len(us),
            "arrivals": n_arr, "outsider_share": round(n_out / n_arr, 4) if n_arr else None,
            "waves": cell(len(ws)), "late_waves": cell(len(late)),
            "labels_v2_all": {l: cell(sum(1 for u in ws if labs2.get(u) == l)) for l in lab_set},
            "labels_v2_late": {l: cell(sum(1 for u in late if labs2.get(u) == l)) for l in lab_set},
            "labels_v1_all": {l: cell(sum(1 for u in ws if labs.get(u) == l)) for l in C.LABELS},
            "path_share_waves": pool(pw), "path_share_controls": pool(pc),
            "path_share_late_waves": pool(pwl), "path_share_late_controls": pool(pcl),
            "controls": len(cs),
            "path_quoter_followers_median": fq[len(fq) // 2] if len(fq) >= C.MIN_CELL else "under 5 quoters",
            "path_quoters": cell(len(fq)),
            "wave_arrivals_following_a_path_quoter_before": {"n": cell(nf), "of": len(wave_accts),
                                                              "note": "follow events since July 2026 only: a floor"}}
    os.makedirs(a.out, exist_ok=True)
    json.dump(res, open(os.path.join(a.out, "faultline_bsky_v3.json"), "w"), indent=1)
    with open(os.path.join(a.out, "waves_private.jsonl"), "w") as fh:
        fh.write("".join(json.dumps(r) + "\n" for r in private))
    say("done")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
