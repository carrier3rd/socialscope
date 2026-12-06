#!/usr/bin/env python3
"""Brigade deep dive: after the brigade alarm, queue the posts that carried the outsider wave and look for public
traces of outside interest in each one. Written Nov 30 2026 (owner request that night). README: same folder.

Owner's request: "if something looks super brigaded, pull whatever that post was and add it to a separate file to do
a deep dive on whether there was outside interest in the post that led to the increased traffic."

Steps (subcommands):
  enqueue RESULTS.json   v2 alarm hours -> candidate posts -> the private queue (trigger below)
  add                    put one post in the queue by hand (source "manual"; for test cases the trigger did not pick)
  run                    deep dive every "queued" entry (or --post ID): one dossier folder per post, summary.md inside
  list                   queue counts and verdicts (no usernames anywhere, so safe to print)

TRIGGER (fixed Nov 30 2026, before any test week was read):
  Every v2 alarm hour (rules.v2.alarms of brigade_alarm.py) gives candidates: the thread(s) in that sub-hour carrying
  the most distinct outsider accounts (ties all count), plus any other thread with >= 5 outsider accounts in that
  hour. A candidate is SUPER when its alarm hour has strength_ratio >= 2 AND strength_excess >= 10 (Kumar strength
  score, brigade_alarm.py). Not-super candidates are still queued and dived; "super" only marks them.
  One queue entry per post: a post picked in several alarm hours keeps every hour; super if any hour is.

LOCKS: locks.py. Nothing in a locked window is read: enqueue refuses a locked week before opening its results file
(--as-locked queues it with status "locked" instead, never dived); run refuses a locked entry, a locked week and a
locked compact dir, and cuts the +-48 h search window around locked days (said in the dossier).

PRIVACY: no usernames or Bluesky DIDs are written anywhere. Accounts appear only as short hashes of the alarm's
salted hashes; home communities appear by sub name. Queue and dossiers live on the server, never in git.

VERDICT (fixed categories only, never a claim about who organised anything):
  "traced link found before the wave" / "traced link found after the wave" / "no public link found (untraced)" /
  "insufficient data". Rules in verdict() below and the README.
"""
import argparse, csv, glob, gzip, hashlib, io, json, os, re, sys, time, zipfile
from collections import Counter, defaultdict
from datetime import datetime, timezone

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import locks  # noqa: E402  (also puts the repo root on sys.path)
from locks import Locked  # noqa: E402

SUPER_RATIO, SUPER_EXCESS = 2.0, 10.0   # fixed Nov 30 2026
CANDIDATE_MIN_ACC = 5                   # other threads with >= this many outsider accounts in the hour
WINDOW_H = 48                           # search window: first alarm hour - 48 h .. last alarm hour end + 48 h
BIN_S = 900                             # timeline bins: 15 minutes
ONSET_MAX_H = 12                        # sub-wide rise (information only since Dec 1): 12-hour look-back
BURST_ACC = 5                           # wave start: >= 5 distinct outsider accounts ...
BURST_S = 1800                          # ... within 30 minutes, in the thread (owner, Dec 1 2026)
PAUSE_S = 1.5                           # between Arctic Shift requests

BEFORE = "traced link found before the wave"
AFTER = "traced link found after the wave"
UNTRACED = "no public link found (untraced)"
INSUFFICIENT = "insufficient data"
VERDICTS = (BEFORE, AFTER, UNTRACED, INSUFFICIENT)

# Dec 6 2026 (audit): was a hard-coded Windows account path; the home folder gives the same place on the server.
SERVER_DATA = os.environ.get("SOCIALSCOPE_DATA", os.path.join(os.path.expanduser("~"), "socialscope_data"))
DEFAULT_QUEUE = os.path.join(SERVER_DATA, "brigade_deepdive", "queue.jsonl")
QUEUE_KEYS = {"post_id", "sub", "week", "week_start", "alarm_hour", "alarm_hours", "strength_ratio",
              "strength_excess", "super", "status", "source", "note", "baseline_weeks", "results_file",
              "queued_utc", "updated_utc", "verdict", "dossier", "error"}
STATUSES = ("queued", "locked", "done", "error")
REQUIRED_SEARCHES = ("arctic_post", "arctic_crossposts", "arctic_url_links", "raw_pulls")


def iso(t):
    return datetime.fromtimestamp(int(t), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def short_hash(x, n=10):
    return hashlib.sha256(str(x).encode()).hexdigest()[:n]


# ----------------------------------------------------------------------------------------------------------------
# 1. Trigger
# ----------------------------------------------------------------------------------------------------------------
def is_super(ratio, excess, expected=None):
    """SUPER: strength_ratio >= 2 AND strength_excess >= 10. brigade_alarm.py leaves the ratio empty when the hour's
    expectation is 0; any ratio over 0 expected is unbounded, so it passes (the excess still has to reach 10).
    None when the alarm row has no strength score (results from before Nov 30 2026)."""
    if ratio is None and expected is not None and expected <= 0 and excess is not None:
        ratio = float("inf")
    if ratio is None or excess is None:
        return None
    return bool(ratio >= SUPER_RATIO and excess >= SUPER_EXCESS)


def candidates_from_alarm(al):
    """Candidate threads of one v2 alarm row: [(post_id, n_outsider_accounts, reason)]."""
    th = al.get("threads_outsider_accounts")
    if th is None:
        raise ValueError("alarm row has no threads_outsider_accounts: rerun brigade_alarm.py (added Nov 30 2026)")
    if not th:
        return []
    top = max(n for _, n in th)
    out = []
    for tid, n in th:
        pid = tid[3:] if tid.startswith("t3_") else tid
        if n == top:
            out.append((pid, int(n), "top thread"))
        elif n >= CANDIDATE_MIN_ACC:
            out.append((pid, int(n), f">= {CANDIDATE_MIN_ACC} outsider accounts"))
    return out


def candidates_from_results(R):
    """All candidates of a results JSON's v2 alarms, one dict per (post, alarm hour)."""
    out = []
    for al in R["rules"]["v2"]["alarms"]:
        for pid, n, reason in candidates_from_alarm(al):
            out.append(dict(post_id=pid, sub=al["sub"], hour_utc=int(al["hour_utc"]), hour_iso=al["hour_iso"],
                            thread_outsider_accounts=n, reason=reason, lookback_hours=al.get("lookback_hours"),
                            outsider_accounts_hour=al["outsider_accounts"], expected_accounts=al.get("expected_accounts"),
                            strength_ratio=al.get("strength_ratio"), strength_excess=al.get("strength_excess"),
                            super=is_super(al.get("strength_ratio"), al.get("strength_excess"), al.get("expected_accounts"))))
    return out


# ----------------------------------------------------------------------------------------------------------------
# 2. Queue (jsonl, one entry per post; rewritten whole through a temp file so a crash never leaves half a file)
# ----------------------------------------------------------------------------------------------------------------
def read_queue(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        return [json.loads(l) for l in fh if l.strip()]


def write_queue(path, entries):
    for e in entries:
        bad = set(e) - QUEUE_KEYS
        if bad:
            raise ValueError(f"queue entry has keys outside the allowed set: {sorted(bad)}")
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        for e in entries:
            fh.write(json.dumps(e, sort_keys=True) + "\n")
    os.replace(tmp, path)


def _summarise_hours(e):
    hs = sorted(e["alarm_hours"], key=lambda h: h["hour_utc"])
    e["alarm_hour"] = hs[0]["hour_iso"]
    rs = [h["strength_ratio"] for h in hs if h.get("strength_ratio") is not None]
    xs = [h["strength_excess"] for h in hs if h.get("strength_excess") is not None]
    e["strength_ratio"] = max(rs) if rs else None
    e["strength_excess"] = max(xs) if xs else None
    sup = [h.get("super") for h in hs]
    e["super"] = True if any(s is True for s in sup) else (None if all(s is None for s in sup) else False)
    e["alarm_hours"] = hs


def merge(queue, week, cands, status, source, extra=None):
    """Add candidates to the queue entries (keyed by post id). Returns the post ids added or extended."""
    by = {e["post_id"]: e for e in queue}
    touched = []
    for c in cands:
        e = by.get(c["post_id"])
        hour = {k: c[k] for k in ("hour_utc", "hour_iso", "thread_outsider_accounts", "reason", "outsider_accounts_hour",
                                  "expected_accounts", "strength_ratio", "strength_excess", "super", "lookback_hours")
                if k in c}
        if e is None:
            e = dict(post_id=c["post_id"], sub=c["sub"], week=week, alarm_hours=[], status=status, source=source,
                     queued_utc=now_iso())
            e.update(extra or {})
            queue.append(e); by[c["post_id"]] = e
        if any(h["hour_utc"] == hour["hour_utc"] for h in e["alarm_hours"]):
            continue
        e["alarm_hours"].append(hour)
        if status == "locked":
            e["status"] = "locked"
        e["updated_utc"] = now_iso()
        _summarise_hours(e)
        touched.append(c["post_id"])
    return touched


RESULTS_RX = re.compile(r"^results_(.+?)_(?:all|baseline)_(?:hours|total)_ex")


def week_bounds(week, week_start=None):
    if week_start:
        return locks.week_window(week_start)
    return locks.week_window(week)


def enqueue(results_path, queue_path, week=None, week_start=None, as_locked=False):
    """Queue the candidates of one alarm run. The week is checked against the locks from the file NAME first:
    a locked week is refused before its results file is opened (unless as_locked)."""
    if week is None:
        m = RESULTS_RX.match(os.path.basename(results_path))
        if not m:
            raise Locked(f"refused: cannot tell the week from {os.path.basename(results_path)}; pass --week")
        week = m.group(1)
    win = week_bounds(week, week_start)
    if win is None:
        raise Locked(f"refused: week {week!r} carries no dates; pass --week-start YYYY-MM-DD")
    hit = locks.closed(*win)
    if hit and not as_locked:
        raise Locked(f"refused: week {week} touches a locked window ("
                     + "; ".join(l.describe() for l in hit) + "). Its results were not opened.")
    with open(results_path, encoding="utf-8") as fh:
        R = json.load(fh)
    if R.get("test_week") != week:
        raise ValueError(f"{results_path} is for test week {R.get('test_week')!r}, not {week!r}")
    cands = candidates_from_results(R)
    for c in cands:   # belt and braces: an alarm hour outside the named week can still be locked
        if locks.closed(c["hour_utc"] * 3600, c["hour_utc"] * 3600 + 3600):
            hit = hit or ["hour"]
    status = "locked" if hit else "queued"
    q = read_queue(queue_path)
    extra = dict(baseline_weeks=R.get("baseline_weeks"), results_file=os.path.basename(results_path))
    if week_start:
        extra["week_start"] = week_start
    touched = merge(q, week, cands, status, "v2 alarm", extra)
    write_queue(queue_path, q)
    return dict(week=week, status=status, candidates=len(cands), posts=len(set(c["post_id"] for c in cands)),
                touched=touched, super=sum(1 for c in cands if c["super"]))


def alarm_row(results_path, sub, hour_utc):
    """The results file's row for (sub, epoch hour) under any rule (v2, v1, hourly kumar, argument flags), or None.
    Used by add_manual to take the hour's look-back for the wave onset."""
    with open(results_path, encoding="utf-8") as fh:
        R = json.load(fh)
    rows = list(R.get("alarms_nb", []))
    for v in R.get("rules", {}).values():
        rows += v.get("alarms", []) + v.get("argument_flags", [])
    return next((r for r in rows if r.get("sub") == sub and r.get("hour_utc") == hour_utc and "lookback_hours" in r), None)


def add_manual(queue_path, post_id, sub, hour_iso, week, note="", baseline_weeks=None, week_start=None, results=None):
    pid = post_id[3:] if post_id.startswith("t3_") else post_id
    t = int(datetime.fromisoformat(hour_iso.replace("Z", "")).replace(tzinfo=timezone.utc).timestamp())
    win = week_bounds(week, week_start)
    status = "locked" if (win is None or locks.closed(*win) or locks.closed(t, t + 3600)) else "queued"
    q = read_queue(queue_path)
    c = dict(post_id=pid, sub=sub, hour_utc=t // 3600, hour_iso=iso(t)[:-1], reason="manual", super=None,
             strength_ratio=None, strength_excess=None)
    if results and status == "queued":
        row = alarm_row(results, sub, t // 3600)
        if row:
            c.update(lookback_hours=row["lookback_hours"], outsider_accounts_hour=row.get("outsider_accounts"),
                     expected_accounts=row.get("expected_accounts"))
    extra = dict(note=note)
    if baseline_weeks:
        extra["baseline_weeks"] = baseline_weeks
    if week_start:
        extra["week_start"] = week_start
    merge(q, week, [c], status, "manual", extra)
    write_queue(queue_path, q)
    return status


# ----------------------------------------------------------------------------------------------------------------
# 3. Thread data (compact weeks from load_week.py; homes exactly as brigade_alarm.py computes them)
# ----------------------------------------------------------------------------------------------------------------
def thread_comments(compact, entry, exclude_weeks=("aug25",)):
    """-> dict(t, acc, home) for the post's comments in its week (arrays), or raises. Refuses a locked compact dir."""
    import brigade_alarm as BA
    locks.check_compact_dir(compact)
    weeks = BA.load(compact)
    week = entry["week"]
    if week not in weeks:
        raise FileNotFoundError(f"week {week} is not in {compact}")
    base = entry.get("baseline_weeks") or [w for w in weeks if w != week and w not in exclude_weeks]
    missing = [w for w in base if w not in weeks]
    if missing:
        raise FileNotFoundError(f"baseline weeks missing from {compact}: {missing}")
    _, _, _, _, home_map = BA.home_communities(weeks, base)
    d = weeks[week]
    s = BA.SUBS.index(entry["sub"])
    sel = (d["sub"] == s) & (d["link"].astype(np.uint64) == np.uint64(int(entry["post_id"], 36)))
    t = d["t"][sel].astype(np.int64)
    acc = d["ah"][sel]
    home = np.array([home_map.get(x, -1) for x in acc.tolist()], dtype=np.int64)
    order = np.argsort(t, kind="stable")
    return dict(t=t[order], acc=acc[order], home=home[order], sub_code=s, subs=BA.SUBS)


def wave_onset(hour_rec):
    """Sub-wide rise (INFORMATION ONLY since Dec 1 2026; it was the wave start from Nov 30 22:15 to Dec 1). From the alarm run's
    look-back for the first alarm hour H (the sub's outsider accounts and the alarm's own expectation for each of
    the 12 covered hours before H): walk back from H-1 while the hour's outsider accounts are ABOVE its expected
    outsider accounts, at most 12 hours. The onset is the earliest hour of that unbroken run; if H-1 is not above
    expectation, the onset is H itself. An hour missing from the look-back (start of the pull) ends the run.
    Returns the onset's epoch hour, or None when the entry has no look-back (results from before this change, or a
    manual entry added without --results)."""
    lb = hour_rec.get("lookback_hours")
    if lb is None:
        return None
    m = {int(h): (oa, ex) for h, oa, ex in lb}
    H = int(hour_rec["hour_utc"])
    onset = H
    for k in range(1, ONSET_MAX_H + 1):
        v = m.get(H - k)
        if v is None or not v[0] > v[1]:
            break
        onset = H - k
    return onset


def wave_start(td, created_utc):
    """Thread-level wave start (owner decision Dec 1 2026; fixed before any test week was read). The earliest time
    t >= the post's created_utc such that at least 5 distinct outsider accounts (outsider as the alarm defines it:
    home sub is another tracked sub) comment in the thread within the 30 minutes starting at t, i.e. in [t, t+1800 s).
    t is taken at an outsider comment: the burst's first comment (a window that holds 5 accounts still holds them
    when slid forward to its first comment, so this is the earliest burst; a comment at exactly t + 1800 s is
    outside). Returns (t, accounts in that window), or (None, best count in any 30 minutes) when no burst exists."""
    out = (td["home"] >= 0) & (td["home"] != td["sub_code"])
    if created_utc is not None:
        out &= td["t"] >= int(created_utc)
    t = td["t"][out].astype(np.int64); a = td["acc"][out]
    order = np.argsort(t, kind="stable"); t = t[order]; a = a[order]
    best, j = 0, 0
    for i in range(len(t)):
        while j < len(t) and t[j] < t[i] + BURST_S:
            j += 1
        n = len(set(a[i:j].tolist()))
        if n >= BURST_ACC:
            return int(t[i]), n
        best = max(best, n)
    return None, best


def timeline(td):
    """15-minute rows over the thread's comments in the week."""
    if len(td["t"]) == 0:
        return []
    out = (td["home"] >= 0) & (td["home"] != td["sub_code"])
    b0 = int(td["t"][0]) // BIN_S * BIN_S
    nb = (int(td["t"][-1]) - b0) // BIN_S + 1
    idx = (td["t"] - b0) // BIN_S
    tot = np.bincount(idx, minlength=nb); oc = np.bincount(idx[out], minlength=nb)
    seen, new = set(), np.zeros(nb, int)
    for i, a, o in zip(idx.tolist(), td["acc"].tolist(), out.tolist()):
        if o and a not in seen:
            seen.add(a); new[i] += 1
    cum = np.cumsum(new)
    return [dict(bin_start=iso(b0 + i * BIN_S), comments=int(tot[i]), outsider_comments=int(oc[i]),
                 outsider_share=round(oc[i] / tot[i], 3) if tot[i] else None, new_outsider_accounts=int(new[i]),
                 cumulative_outsider_accounts=int(cum[i])) for i in range(nb)]


def arrivals(td, ws, alarm_hours):
    out = (td["home"] >= 0) & (td["home"] != td["sub_code"])
    first, n = {}, Counter()
    for a, t, h in zip(td["acc"][out].tolist(), td["t"][out].tolist(), td["home"][out].tolist()):
        n[a] += 1
        first.setdefault(a, (t, h))
    in_alarm = set()
    for hu in alarm_hours:
        sel = out & (td["t"] >= hu * 3600) & (td["t"] < hu * 3600 + 3600)
        in_alarm |= set(td["acc"][sel].tolist())
    rows = [dict(account=short_hash(a), first_comment_utc=iso(t),
                 minutes_from_wave_start=None if ws is None else round((t - ws) / 60, 1),
                 home_sub=td["subs"][h], comments_in_thread=n[a], active_in_alarm_hour=a in in_alarm)
            for a, (t, h) in first.items()]
    return sorted(rows, key=lambda r: r["first_comment_utc"])


def home_table(td, t0=None, t1=None):
    out = (td["home"] >= 0) & (td["home"] != td["sub_code"])
    if t0 is not None:
        out &= (td["t"] >= t0) & (td["t"] < t1)
    accs = {}
    for a, h in zip(td["acc"][out].tolist(), td["home"][out].tolist()):
        accs[a] = h
    c = Counter(td["subs"][h] for h in accs.values())
    n = sum(c.values())
    return [(s, k, round(k / n, 3)) for s, k in c.most_common()], n


# ----------------------------------------------------------------------------------------------------------------
# 4. Traced links
# ----------------------------------------------------------------------------------------------------------------
def url_variants(sub, pid):
    """Prefixes for Arctic Shift's posts/search url filter (a prefix match from the scheme; 14-500 characters)."""
    out = []
    for host in ("https://www.reddit.com", "https://reddit.com", "https://old.reddit.com", "https://np.reddit.com",
                 "https://new.reddit.com", "http://www.reddit.com"):
        out.append(f"{host}/r/{sub}/comments/{pid}")
        if sub != sub.lower():
            out.append(f"{host}/r/{sub.lower()}/comments/{pid}")
    out += [f"https://www.reddit.com/comments/{pid}", f"https://redd.it/{pid}", f"http://redd.it/{pid}"]
    return out


def arctic_fetch(endpoint, params):
    from socialscope import arctic
    return arctic._get(endpoint, params, tries=6) or []


def _link(kind, where, item_id, t, post_sub, counted=True, note=""):
    other = where is None or where.lower() != post_sub.lower()
    return dict(kind=kind, where=where, item_id=item_id, utc=iso(t), t=int(t),
                counted=bool(counted and other), note=note or ("" if other else "same sub: not outside interest"))


def search_arctic(pid, sub, parts, fetch, pause, log):
    """Arctic Shift searches. Returns (post_meta, links, same_link_posts, status per search)."""
    st, links, dup = {}, [], []
    meta = None
    try:
        got = fetch("posts/ids", {"ids": pid, "fields": "id,subreddit,created_utc,title,url,crosspost_parent,num_comments,score"})
        meta = got[0] if got else None
        st["arctic_post"] = "ok" if meta else "ok (post not in Arctic Shift)"
    except Exception as e:   # noqa: BLE001 (any failure is reported, never hidden)
        st["arctic_post"] = f"failed: {type(e).__name__}: {str(e)[:120]}"
    time.sleep(pause)

    def window_search(name, base):
        found, errs = [], []
        for a, b in parts:
            q = dict(base, after=int(a), before=int(b), limit=100, fields="id,subreddit,created_utc,url,crosspost_parent")
            try:
                found += fetch("posts/search", q) or []
            except Exception as e:   # noqa: BLE001
                errs.append(f"{type(e).__name__}: {str(e)[:120]}")
            time.sleep(pause)
        return found, errs

    xs, errs = window_search("crossposts", {"crosspost_parent_id": pid})
    st["arctic_crossposts"] = "ok" if not errs else "failed: " + errs[0]
    for p in xs:
        if p.get("id") != pid:
            links.append(_link("crosspost", p.get("subreddit"), "t3_" + p["id"], p["created_utc"], sub))
    errs_all, seen = [], set()
    for u in url_variants(sub, pid):
        ps, errs = window_search("url", {"url": u})
        errs_all += errs
        for p in ps:
            if p.get("id") == pid or p.get("id") in seen:
                continue
            seen.add(p["id"])
            links.append(_link("link post (url)", p.get("subreddit"), "t3_" + p["id"], p["created_utc"], sub))
    st["arctic_url_links"] = "ok" if not errs_all else f"failed ({len(errs_all)} requests): " + errs_all[0]
    ext = (meta or {}).get("url") or ""
    if ext and "reddit.com" not in ext and "redd.it" not in ext and 14 <= len(ext) <= 500:
        ps, errs = window_search("same url", {"url": ext})
        st["arctic_same_link_posts"] = "ok" if not errs else "failed: " + errs[0]
        for p in ps:
            if p.get("id") != pid:
                dup.append(dict(where=p.get("subreddit"), item_id="t3_" + p["id"], utc=iso(p["created_utc"]),
                                t=int(p["created_utc"]), crosspost_of=p.get("crosspost_parent")))
    else:
        st["arctic_same_link_posts"] = "not run: the post links no outside URL (self or Reddit-hosted post)"
    log(f"arctic: {len(links)} links, {len(dup)} same-link posts")
    return meta, links, dup, st


def pull_files(dirs):
    fs = []
    for d in dirs:
        for f in sorted(glob.glob(os.path.join(d, "r_*_*_*.zip")) + glob.glob(os.path.join(d, "r_*_*_*.jsonl"))):
            if re.search(r"_(comments|posts)_", os.path.basename(f)):
                fs.append(f)
    return fs


def _iter_lines(path):
    if path.endswith(".zip"):
        with zipfile.ZipFile(path) as zf:
            for n in zf.namelist():
                if n.endswith(".jsonl"):
                    with zf.open(n) as fh:
                        for line in io.TextIOWrapper(fh, encoding="utf-8", errors="replace"):
                            yield line
    else:
        with open(path, encoding="utf-8", errors="replace") as fh:
            yield from fh


def scan_pulls(pid, sub, parts, dirs):
    """Posts and comments in the tracked subs' raw pulls whose text or URL contains the post id (as a whole token).
    Files whose dates touch a lock are not opened. Items inside the thread itself are counted apart."""
    rx = re.compile(r"(?<![A-Za-z0-9])" + re.escape(pid) + r"(?![A-Za-z0-9])", re.I)
    links, skipped, opened, inside = [], [], 0, 0
    files = pull_files(dirs)
    for f in files:
        if not locks.file_ok(f):
            skipped.append(os.path.basename(f)); continue
        opened += 1
        kind = "comment" if "_comments_" in os.path.basename(f) else "post"
        for line in _iter_lines(f):
            if pid not in line.lower():
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            text = " ".join(str(d.get(k) or "") for k in ("body", "selftext", "url"))
            if not rx.search(text):
                continue
            t = int(d.get("created_utc") or 0)
            if not any(a <= t < b for a, b in parts):
                continue
            if kind == "post" and d.get("id") == pid:
                continue
            if kind == "comment" and (d.get("link_id") or "").endswith("_" + pid):
                inside += 1; continue
            pre = "t1_" if kind == "comment" else "t3_"
            links.append(_link(f"{kind} in tracked-sub pull", d.get("subreddit"), pre + str(d.get("id")), t, sub))
    if not files:
        status = "not run: no pull files given"
    else:
        status = f"ok ({opened} files read" + (f", {len(skipped)} left unopened by a lock" if skipped else "") + ")"
    return links, status, inside, skipped


def scan_crosslinks(pid, sub, parts, path):
    if not path:
        return [], "not run: no crosslinks.csv given"
    if not os.path.exists(path):
        return [], f"not run: {path} not found"
    out = []
    with open(path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            th = (r.get("thread") or "").split("_")[-1]
            if th != pid or not r.get("link_utc"):
                continue
            t = int(float(r["link_utc"]))
            if any(a <= t < b for a, b in parts):
                out.append(_link("crosslinks.py link", r.get("from"), "crosslinks row", t, sub,
                                 note=f"mobilized={r.get('mobilized')}"))
    return out, "ok"


def scan_bluesky(pid, sub, parts, folder):
    """Bluesky recorder hours (raw/jetstream/YYYY-MM-DDTHH.jsonl[.gz], UTC) in the window: records whose text, facets
    or embeds contain the post id. Only the window's hours are opened, none in a locked window. The recorder keeps
    only events around its tracked accounts, so this is a narrow check."""
    if not folder:
        return [], "not run: no recorder folder given"
    if not os.path.isdir(folder):
        return [], f"not run: {folder} not found"
    rx = re.compile(r"(?<![A-Za-z0-9])" + re.escape(pid) + r"(?![A-Za-z0-9])", re.I)
    out, n_hours, n_files = [], 0, 0
    for a, b in parts:
        for h in range(int(a) // 3600, -(-int(b) // 3600)):
            if locks.closed(h * 3600, h * 3600 + 3600):
                continue
            n_hours += 1
            name = datetime.fromtimestamp(h * 3600, timezone.utc).strftime("%Y-%m-%dT%H")
            for p, op in ((os.path.join(folder, name + ".jsonl.gz"), gzip.open), (os.path.join(folder, name + ".jsonl"), open)):
                if not os.path.exists(p):
                    continue
                n_files += 1
                with op(p, "rt", encoding="utf-8", errors="replace") as fh:
                    for line in fh:
                        if pid not in line.lower():
                            continue
                        try:
                            ev = json.loads(line)
                        except ValueError:
                            continue
                        c = ev.get("commit") or {}
                        if not rx.search(json.dumps(c.get("record") or {})):
                            continue
                        t = int(ev.get("time_us", 0)) // 1_000_000
                        out.append(_link("bluesky " + str(c.get("collection")), "bluesky", "rkey " + str(c.get("rkey")),
                                         t, sub, note="author " + short_hash(ev.get("did"))))
                break
    if n_files == 0:
        return out, f"no recorder files for the window's {n_hours} open hours (the recorder began 2026-11-19T17 UTC)"
    return out, f"ok ({n_files} of {n_hours} open hours had a file; recorder keeps tracked-account events only)"


# ----------------------------------------------------------------------------------------------------------------
# 5. Verdict (fixed rules)
# ----------------------------------------------------------------------------------------------------------------
def verdict(links, ws, searches, clipped_before_wave, have_thread, burst_best=None):
    """(category, evidence). Categories fixed Nov 30 2026; wave start rule from Dec 1 2026 (wave_start):
      - no thread data for the post                                                         -> insufficient data
      - any counted link (points at this post, from outside its sub): the earliest one decides, but only if the
        thread has a wave start (a 30-minute burst of >= 5 outsider accounts from the post's creation on);
        otherwise insufficient data, with the links still listed:
            earlier than the wave start -> before the wave; at or after it -> after the wave
      - no counted link: untraced only if every required search ran cleanly (Arctic post lookup, crossposts, URL
        link posts, tracked-sub pulls) and no part of the window before the wave start was cut by a lock;
        otherwise insufficient data."""
    if not have_thread:
        return INSUFFICIENT, "no thread data (compact week missing or no comments of this thread in it)"
    counted = sorted((l for l in links if l["counted"]), key=lambda l: l["t"])
    if counted:
        L = counted[0]
        if ws is None:
            return INSUFFICIENT, (f"{len(counted)} counted link(s), earliest {L['utc']}, but no wave start: the thread never "
                                  f"had {BURST_ACC} outsider accounts within {BURST_S // 60} minutes (at most {burst_best}; "
                                  f"fewer than {BURST_ACC})")
        mins = round((L["t"] - ws) / 60, 1)
        cat = BEFORE if L["t"] < ws else AFTER
        return cat, (f"earliest: {L['kind']} in {L['where']} ({L['item_id']}) at {L['utc']}, {abs(mins)} min "
                     f"{'before' if mins < 0 else 'after'} the wave start {iso(ws)}; {len(counted)} counted link(s) in all")
    bad = [k for k in REQUIRED_SEARCHES if not str(searches.get(k, "")).startswith("ok")]
    if bad:
        return INSUFFICIENT, "no link found, but these searches did not run cleanly: " + ", ".join(
            f"{k} ({searches.get(k, 'missing')})" for k in bad)
    if clipped_before_wave:
        return INSUFFICIENT, "no link found, but part of the window before the wave lies in a locked window and was not searched"
    return UNTRACED, "every required search ran; none found a post, comment or crosspost pointing at this post from outside its sub"


# ----------------------------------------------------------------------------------------------------------------
# 6. Manual queries
# ----------------------------------------------------------------------------------------------------------------
def manual_queries(pid, sub, title, url, t0, t1):
    d0 = datetime.fromtimestamp(t0, timezone.utc).strftime("%Y-%m-%d")
    d1 = datetime.fromtimestamp(t1, timezone.utc).strftime("%Y-%m-%d")
    q = [f'"{pid}"', f'"reddit.com/r/{sub}/comments/{pid}"', f'"redd.it/{pid}"',
         f'"{pid}" -site:reddit.com', f'site:x.com "{pid}"', f'site:bsky.app "{pid}"',
         f'X search: "{pid}" since:{d0} until:{d1}', f"Bluesky search: https://bsky.app/search?q={pid}"]
    if title:
        q += [f'"{title}"', f'"{title}" -site:reddit.com']
    if url and "reddit.com" not in url and "redd.it" not in url:
        q += [f'"{url}"', f"https://web.archive.org/web/*/{url}*"]
    q.append(f"Date range for every search: {d0} to {d1} (the dossier's window, UTC)")
    return q


# ----------------------------------------------------------------------------------------------------------------
# 7. One dossier
# ----------------------------------------------------------------------------------------------------------------
ARCTIC_NOTES = """Arctic Shift: what can and cannot find a link to a post (tested Nov 30 2026)
- CAN: `posts/ids?ids=<id>` gives the post itself (title, url, crosspost_parent, created_utc).
- CAN: `posts/search?crosspost_parent_id=<id>` finds crossposts of the post anywhere on Reddit (no subreddit needed).
- CAN: `posts/search?url=<prefix>` finds link posts anywhere on Reddit whose URL starts with the prefix (a prefix
  match from the scheme, 14-500 characters). The dossier tries the www/old/np/new/plain reddit.com, /comments/<id>
  and redd.it forms. The same filter with the post's own outside URL finds other posts of the same link (what Reddit
  calls "other discussions"); those are listed but not counted as links to this post.
- CANNOT: comments anywhere on Reddit. `comments/search?body=` needs author, subreddit, link_id or parent_id, and its
  full-text index does not match a post id inside a URL (a comment linking /comments/1xlappu/ was not found by
  body=1xlappu, body=comments/1xlappu or the URL slug, even with the subreddit given). So comment links are found only
  by scanning pulled comments: the 18 tracked subs' raw pulls (and crosslinks.py's output, which does the same).
- CANNOT: posts' `query`/`title`/`selftext` search needs author or subreddit; it is not used.
- CANNOT: Reddit share links (/r/<sub>/s/<code>) do not carry the post id; posts or comments using them are missed.
- NOT USED: Reddit's own /duplicates/<id>.json answered 403 to an unauthenticated client (Nov 30 2026).
- Off Reddit (X, Discord, Twitch or Kick chat, streams, group chats): not searchable here; see the manual queries."""


def _md_table(rows, cols):
    if not rows:
        return "_none_\n"
    s = "| " + " | ".join(cols) + " |\n|" + "---|" * len(cols) + "\n"
    for r in rows:
        s += "| " + " | ".join("" if r.get(c) is None else str(r.get(c)) for c in cols) + " |\n"
    return s


def deep_dive(entry, out_root, compact=None, pulls=(), crosslinks=None, bluesky=None, fetch=arctic_fetch,
              pause=PAUSE_S, offline=False, log=print):
    """Write <out_root>/<post_id>/ (summary.md, timeline.csv, arrivals.csv, links.json). Returns (verdict, evidence).
    Raises Locked, before reading anything, for a locked entry, week or alarm hour."""
    pid, sub = entry["post_id"], entry["sub"]
    if entry.get("status") == "locked":
        raise Locked(f"refused: queue entry {pid} has status 'locked'; the owner must unlock its window first")
    win = week_bounds(entry["week"], entry.get("week_start"))
    if win is None:
        raise Locked(f"refused: week {entry['week']!r} carries no dates and the entry has no week_start")
    locks.require_open(win[0], win[1], f"week {entry['week']}")
    hours = sorted(h["hour_utc"] for h in entry["alarm_hours"])
    for h in hours:
        locks.require_open(h * 3600, h * 3600 + 3600, f"alarm hour {iso(h * 3600)}")
    w0, w1 = hours[0] * 3600 - WINDOW_H * 3600, hours[-1] * 3600 + 3600 + WINDOW_H * 3600
    parts, cut = locks.clip(w0, w1)

    td, thread_err = None, None
    if compact:
        try:
            td = thread_comments(compact, entry)
        except Locked:
            raise
        except Exception as e:   # noqa: BLE001
            thread_err = f"{type(e).__name__}: {e}"
    else:
        thread_err = "no compact dir given"
    have_thread = td is not None and len(td["t"]) > 0
    first = min(entry["alarm_hours"], key=lambda h: h["hour_utc"])
    onset = wave_onset(first)            # sub-wide rise: information only

    if offline:
        meta, alinks, dup = None, [], []
        st = {k: "not run: --offline" for k in ("arctic_post", "arctic_crossposts", "arctic_url_links", "arctic_same_link_posts")}
    else:
        meta, alinks, dup, st = search_arctic(pid, sub, parts, fetch, pause, log)
    # created_utc from Arctic Shift; without it, the thread's first comment in the pull (no comment predates its post)
    created = (meta or {}).get("created_utc") or (int(td["t"][0]) if have_thread else None)
    ws, burst_n = wave_start(td, created) if have_thread else (None, None)
    ref = ws if ws is not None else hours[0] * 3600      # without a wave start, judge the clip against the alarm hour
    clipped_before = any(l.t0 < ref and l.t1 > w0 for l in cut)
    plinks, st["raw_pulls"], inside, skipped = scan_pulls(pid, sub, parts, pulls)
    clinks, st["crosslinks"] = scan_crosslinks(pid, sub, parts, crosslinks)
    blinks, st["bluesky"] = scan_bluesky(pid, sub, parts, bluesky)
    links = sorted(alinks + plinks + clinks + blinks, key=lambda l: l["t"])
    for l in links:
        l["minutes_from_wave_start"] = None if ws is None else round((l["t"] - ws) / 60, 1)
    cat, ev = verdict(links, ws, st, clipped_before, have_thread, burst_n)

    d = os.path.join(out_root, pid)
    os.makedirs(d, exist_ok=True)
    tl = timeline(td) if have_thread else []
    ar = arrivals(td, ws, hours) if have_thread else []
    if tl:
        with open(os.path.join(d, "timeline.csv"), "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(tl[0])); w.writeheader(); w.writerows(tl)
    if ar:
        with open(os.path.join(d, "arrivals.csv"), "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(ar[0])); w.writeheader(); w.writerows(ar)
    with open(os.path.join(d, "links.json"), "w", encoding="utf-8") as fh:
        json.dump(dict(post_id=pid, sub=sub, window=[iso(w0), iso(w1)], searched=[[iso(a), iso(b)] for a, b in parts],
                       cut_by_locks=[l.describe() for l in cut], searches=st, links=links, same_link_posts=dup,
                       comments_inside_thread_mentioning_it=inside, pull_files_unopened=skipped,
                       verdict=cat, evidence=ev), fh, indent=1)

    title = (meta or {}).get("title")
    url = (meta or {}).get("url")
    L = []
    L.append(f"# Brigade deep dive: t3_{pid} (r/{sub})\n")
    L.append(f"Written {now_iso()} by scripts/brigade_alarm/deepdive.py. Private: stays on the server. No usernames; "
             "accounts appear only as short hashes, home communities by sub name.\n")
    L.append(f"**Verdict: {cat}.** {ev}\n")
    L.append("Verdict categories are fixed (README); none of them says who, if anyone, organised anything.\n")
    L.append("## The post\n")
    L.append(f"- Post: https://www.reddit.com/r/{sub}/comments/{pid}/ (week {entry['week']}, queued from: {entry.get('source')})")
    if meta:
        L.append(f"- Title: {title}\n- Created: {iso(meta['created_utc'])}; comments (Arctic Shift): {meta.get('num_comments')}; "
                 f"links to: {url}" + (f"; is itself a crosspost of {meta['crosspost_parent']}" if meta.get("crosspost_parent") else ""))
    else:
        L.append(f"- Arctic Shift post lookup: {st.get('arctic_post')}")
    L.append(f"- Super: {entry.get('super')} (strength_ratio >= {SUPER_RATIO:g} and strength_excess >= {SUPER_EXCESS:g}); "
             f"max strength_ratio {entry.get('strength_ratio')}, max strength_excess {entry.get('strength_excess')}")
    L.append("- Alarm hours (UTC):")
    for h in entry["alarm_hours"]:
        L.append(f"  - {h['hour_iso']}: {h.get('thread_outsider_accounts')} outsider accounts in this thread "
                 f"({h.get('reason')}); sub-hour {h.get('outsider_accounts_hour')} vs expected {h.get('expected_accounts')}, "
                 f"ratio {h.get('strength_ratio')}, excess {h.get('strength_excess')}")
    if entry.get("note"):
        L.append(f"- Note: {entry['note']}")
    L.append("")
    L.append("## Thread timeline\n")
    if not have_thread:
        L.append(f"_No thread data: {thread_err or 'no comments of this thread in the compact week'}._\n")
    else:
        out = (td["home"] >= 0) & (td["home"] != td["sub_code"])
        L.append(f"- Comments in the week's pull: {len(td['t'])} (first {iso(td['t'][0])}, last {iso(td['t'][-1])}); "
                 f"distinct outsider accounts: {len(set(td['acc'][out].tolist()))}. Outsider = home sub is another "
                 "tracked sub (homes from the alarm run's baseline weeks, as brigade_alarm.py).")
        L.append(f"- Wave start (thread): {iso(ws) if ws is not None else 'none'}; first alarm hour: "
                 f"{iso(hours[0] * 3600)}; post created {iso(created) if created else 'unknown'}. Wave start = the "
                 f"earliest time from the post's creation at which {BURST_ACC} or more distinct outsider accounts "
                 f"comment in the thread within {BURST_S // 60} minutes (the burst's first comment); "
                 + (f"{burst_n} outsider accounts in that burst." if ws is not None else
                    f"no such burst (at most {burst_n} in any {BURST_S // 60} minutes): before/after is not judged."))
        L.append(f"- Sub-wide rise, not used for the verdict: "
                 + (f"{iso(onset * 3600)} (earliest hour of the unbroken run, up to {ONSET_MAX_H} h before the alarm "
                    "hour, in which the whole sub's outsider accounts were above the alarm's expectation)."
                    if onset is not None else "unknown (no look-back from the alarm run)."))
        lb = first.get("lookback_hours")
        if lb:
            L.append("- Look-back, whole sub (sub-wide rise, not used for the verdict):\n")
            L.append(_md_table([dict(hour=iso(h * 3600), outsider_accounts=oa, expected=ex, above="yes" if oa > ex else "")
                                for h, oa, ex in lb], ["hour", "outsider_accounts", "expected", "above"]))
        L.append("- 15-minute bins from the wave start (or 3 h before the first alarm hour, if earlier) to 3 h after the "
                 "alarm hour (all bins: timeline.csv):\n")
        lo = min(hours[0] * 3600 - 3 * 3600, ws if ws is not None else hours[0] * 3600)
        hi = hours[0] * 3600 + 4 * 3600
        rows = [r for r in tl if lo <= datetime.fromisoformat(r["bin_start"].replace("Z", "+00:00")).timestamp() < hi]
        L.append(_md_table(rows, ["bin_start", "comments", "outsider_comments", "outsider_share", "new_outsider_accounts",
                                  "cumulative_outsider_accounts"]))
        L.append("### First arrivals of outsiders (first 40; all: arrivals.csv)\n")
        L.append(_md_table(ar[:40], ["first_comment_utc", "minutes_from_wave_start", "account", "home_sub",
                                     "comments_in_thread", "active_in_alarm_hour"]))
        L.append("## Where the outsiders came from\n")
        allh, n_all = home_table(td)
        alh, n_al = home_table(td, hours[0] * 3600, hours[0] * 3600 + 3600)
        L.append(f"Whole thread ({n_all} outsider accounts):\n")
        L.append(_md_table([dict(home_sub=s, accounts=k, share=f) for s, k, f in allh], ["home_sub", "accounts", "share"]))
        L.append(f"First alarm hour ({n_al} outsider accounts):\n")
        L.append(_md_table([dict(home_sub=s, accounts=k, share=f) for s, k, f in alh], ["home_sub", "accounts", "share"]))
    L.append("## Traced links\n")
    L.append(f"Window: {iso(w0)} to {iso(w1)} (first alarm hour - {WINDOW_H} h to last alarm hour end + {WINDOW_H} h).")
    if cut:
        L.append("Cut by locks (not searched): " + "; ".join(l.describe() for l in cut)
                 + f". Searched: {', '.join(iso(a) + ' to ' + iso(b) for a, b in parts)}.")
    L.append("\nSearches:\n")
    for k, v in st.items():
        L.append(f"- {k}: {v}")
    L.append(f"- comments inside the thread itself mentioning its id (not links in): {inside}")
    L.append("\nCounted = points at this post from outside its sub. Same-sub items are listed, not counted.\n")
    L.append(_md_table(links, ["utc", "minutes_from_wave_start", "kind", "where", "item_id", "counted", "note"]))
    if dup:
        L.append("Other posts of the same outside link (not links to this post; listed for context):\n")
        L.append(_md_table(dup, ["utc", "where", "item_id", "crosspost_of"]))
    L.append("## Manual searches for the owner\n")
    for q in manual_queries(pid, sub, title, url, w0, w1):
        L.append(f"- {q}")
    L.append("\n## Method notes\n")
    L.append(ARCTIC_NOTES)
    L.append("\n- Tracked-sub pulls cover only the weeks whose folders were given; a window reaching past them is not "
             "covered there (Arctic Shift's post searches are not limited that way).")
    with open(os.path.join(d, "summary.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(L) + "\n")
    return cat, ev


# ----------------------------------------------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    e = sp.add_parser("enqueue"); e.add_argument("results"); e.add_argument("--queue", default=DEFAULT_QUEUE)
    e.add_argument("--week"); e.add_argument("--week-start"); e.add_argument("--as-locked", action="store_true")
    m = sp.add_parser("add"); m.add_argument("--post", required=True); m.add_argument("--sub", required=True)
    m.add_argument("--hour", required=True, help="alarm hour, UTC, e.g. 2026-11-01T22:00:00")
    m.add_argument("--week", required=True); m.add_argument("--week-start"); m.add_argument("--note", default="")
    m.add_argument("--results", help="the week's alarm results file: takes the hour's look-back for the wave onset")
    m.add_argument("--baseline-weeks", default=None, help="comma-separated; default: all other weeks except aug25")
    m.add_argument("--queue", default=DEFAULT_QUEUE)
    r = sp.add_parser("run"); r.add_argument("--queue", default=DEFAULT_QUEUE); r.add_argument("--out-root")
    r.add_argument("--compact"); r.add_argument("--pulls", nargs="*", default=[]); r.add_argument("--crosslinks")
    r.add_argument("--bluesky", default=os.path.join(SERVER_DATA, "bluesky", "raw", "jetstream"))
    r.add_argument("--post"); r.add_argument("--offline", action="store_true"); r.add_argument("--redo", action="store_true")
    li = sp.add_parser("list"); li.add_argument("--queue", default=DEFAULT_QUEUE)
    a = ap.parse_args(argv)

    if a.cmd == "enqueue":
        try:
            print(json.dumps(enqueue(a.results, a.queue, a.week, a.week_start, a.as_locked)))
        except Locked as ex:
            print(ex); return 2
    elif a.cmd == "add":
        bw = a.baseline_weeks.split(",") if a.baseline_weeks else None
        print("queued with status", add_manual(a.queue, a.post, a.sub, a.hour, a.week, a.note, bw, a.week_start,
                                                    a.results))
    elif a.cmd == "list":
        q = read_queue(a.queue)
        print(f"{len(q)} posts:", dict(Counter(x["status"] for x in q)))
        for x in q:
            print(f"  {x['post_id']:>9} r/{x['sub']:<22} {x['week']:<6} {x['alarm_hour']} super={x.get('super')} "
                  f"{x['status']:<6} {x.get('verdict') or ''}")
    elif a.cmd == "run":
        q = read_queue(a.queue)
        out_root = a.out_root or os.path.dirname(os.path.abspath(a.queue))
        todo = [x for x in q if (x["post_id"] == a.post if a.post else (x["status"] == "queued" or (a.redo and x["status"] in ("done", "error"))))]
        rc = 0
        for x in todo:
            try:
                cat, ev = deep_dive(x, out_root, a.compact, a.pulls, a.crosslinks, a.bluesky, offline=a.offline)
                x.update(status="done", verdict=cat, dossier=os.path.join(out_root, x["post_id"]), updated_utc=now_iso())
                x.pop("error", None)
                print(f"{x['post_id']}: {cat}. {ev}")
            except Locked as ex:
                print(f"{x['post_id']}: {ex}"); rc = 2
            except Exception as ex:   # noqa: BLE001
                x.update(status="error", error=f"{type(ex).__name__}: {str(ex)[:200]}", updated_utc=now_iso())
                print(f"{x['post_id']}: error {ex}"); rc = 1
            write_queue(a.queue, q)
        return rc
    return 0


if __name__ == "__main__":
    sys.exit(main())
