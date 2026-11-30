"""Shared code for the weekly bot check (scripts/weekly_botcheck). Written Nov 30, 2026.

The Nov 10-16 bot check (docs/nov10-botcheck-predictions.md, scripts/nov10_botcheck_score.py) was run by hand. These
scripts run the same frozen steps for any Tuesday-to-Monday panel week (Eastern days, the weeks the Thursday panel
pull makes) and score them against predictions that were committed first.

What is here:
  Week        the dates and folders of one week
  Guard       the lock on Bot Bouncer listings that are another study's outcome data (see LOCKS). Every read of a
              Bot Bouncer file in this folder goes through Guard.iter_listings; nothing else opens one.
  helpers     week authors, the memory-light loader for screen.shortlist, Wilson intervals, file hashes

Privacy: everything with usernames stays under <data>/weekly_botcheck/<week>/ and is never committed. Nothing here
prints a username or the salt.
"""
import glob, hashlib, io, json, math, os, re, subprocess, sys, time, zipfile
from datetime import date, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "repull_run"))
import common as C  # noqa: E402  (also puts the repo on sys.path)
sys.path.insert(0, os.path.dirname(HERE))
import reddit_io  # noqa: E402
from socialscope import arctic  # noqa: E402

# The 18 panel subs, spelled as the pull's file names spell them (scripts/pull_week.py SUBS; importing that file
# would start a pull).
SUBS = ["Asmongold", "Conservative", "Destiny", "Hasan_Piker", "IsraelPalestine", "LeftoversH3", "LivestreamFail",
        "Palestine", "PoliticalCompassMemes", "TankieTheDeprogram", "atrioc", "dsa", "h3h3productions", "neoliberal",
        "samharris", "thebulwark", "thedavidpakmanshow", "ukraine"]
KINDS = ("posts", "comments")
NOT_ACCOUNTS = ("[deleted]", "AutoModerator")
MODEL_SHA256 = "ed30f5b1a21a67b74ef0c96a1e20267e0b90117a50f3fbb385882a9ec449335d"   # frozen v7.1, model.json
# The username rule of the Nov 10 check (scripts/nov10_botcheck_score.py, scripts/analyze.py), kept as it was.
USER_RX = re.compile(r"/(?:user|u)/([A-Za-z0-9_-]{3,20})|^Overview for ([A-Za-z0-9_-]{3,20})")
LABEL_RX = re.compile(r"(\d{4}-\d{2}-\d{2})_to_(\d{4}-\d{2}-\d{2})")
FIRST_STANDING_WEEK = "2026-11-24"


def ts(day):
    """Unix time of 00:00 US Eastern on a YYYY-MM-DD day (arctic's rule, daylight time included)."""
    return arctic.to_ts(str(day))


def et_day(t):
    return C.et_day(t)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def wilson(k, n, z=1.96):
    """95% Wilson interval [low, high], or [None, None] when n is 0 (the Nov 10 scorer's formula)."""
    if not n:
        return [None, None]
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [(c - h) / d, (c + h) / d]


class Week:
    """One panel week: Tuesday 00:00 ET up to, not including, the next Tuesday 00:00 ET."""

    def __init__(self, start, data=None):
        self.start = start if isinstance(start, date) else date.fromisoformat(start)
        if self.start.weekday() != 1:
            raise ValueError(f"{self.start} is not a Tuesday; panel weeks run Tuesday to Monday")
        self.end = self.start + timedelta(days=7)            # exclusive
        self.t0, self.t1 = ts(self.start), ts(self.end)
        self.data = data or C.DATA
        self.label = f"{self.start.isoformat()}_to_{(self.start + timedelta(days=6)).isoformat()}"
        self.pull_dir = os.path.join(self.data, "reddit_pulls", self.start.strftime("%b%d").lower(), self.label)
        self.work = os.path.join(self.data, "weekly_botcheck", self.start.isoformat())   # private

    def path(self, *parts):
        return os.path.join(self.work, *parts)

    def zips(self):
        return sorted(glob.glob(os.path.join(self.pull_dir, "*.zip")))

    def state(self):
        try:
            return json.load(open(self.path("state.json"), encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def mark(self, step, **info):
        s = self.state()
        s[step] = dict(info, at=time.strftime("%Y-%m-%d %H:%M:%S"))
        os.makedirs(self.work, exist_ok=True)
        tmp = self.path("state.json.tmp")
        json.dump(s, open(tmp, "w", encoding="utf-8"), indent=1)
        os.replace(tmp, self.path("state.json"))


def last_complete_week(today):
    """The newest Tuesday-to-Monday week the Thursday panel pull has had time to make (ops/reddit_weekly_pc.py)."""
    d = today - timedelta(days=2)
    d -= timedelta(days=(d.weekday() - 1) % 7)
    return d - timedelta(days=7)


# ---------------------------------------------------------------------------------------------------------------
# The lock on Bot Bouncer listings
# ---------------------------------------------------------------------------------------------------------------
class Locked(Exception):
    """A Bot Bouncer read was refused: the listings asked for are another study's outcome data and still locked."""


class Lock:
    def __init__(self, name, start, end, opens, results, scope):
        self.name, self.results, self.scope = name, results, scope
        self.start, self.end, self.opens = start, end, opens          # YYYY-MM-DD, Eastern; end exclusive
        self.t0, self.t1, self.t_open = ts(start), ts(end), ts(opens)

    def covers(self, t):
        return self.t0 <= t < self.t1


# Listings created inside a lock's window may not be read until BOTH hold: the date `opens` has come (Eastern) and
# the study's results file is committed in the repo. scope "all": nobody's listings in the window are read.
# scope "cohort": only the listings of the second forward test's drawn accounts are dropped (its longer window,
# prediction 6, runs to Feb 28, 2027); every other account's listings are read as usual.
LOCKS = (
    Lock("forward test 1", "2026-11-03", "2026-12-01", "2026-12-01", "docs/forward-test-results.md", "all"),
    Lock("forward test 2", "2026-12-01", "2027-01-01", "2027-01-01", "docs/forward-test-2-results.md", "all"),
    Lock("forward test 2, longer window", "2027-01-01", "2027-03-01", "2027-03-01", "docs/forward-test-2-results.md",
         "cohort"),
)
FWD2_HOLD_UNTIL = "2027-01-01"     # drawn accounts stay out of the review queue until this day (Eastern)


def git_committed(repo, rel):
    """True if `rel` exists in the repo, has a commit and has no uncommitted change. False on any doubt."""
    if not os.path.exists(os.path.join(repo, rel)):
        return False
    try:
        log = subprocess.run(["git", "-C", repo, "log", "-1", "--format=%H", "--", rel], capture_output=True, text=True)
        st = subprocess.run(["git", "-C", repo, "status", "--porcelain", "--", rel], capture_output=True, text=True)
    except OSError:
        return False
    return log.returncode == 0 and bool(log.stdout.strip()) and st.returncode == 0 and not st.stdout.strip()


def git_commit_of(repo, rel):
    r = subprocess.run(["git", "-C", repo, "log", "-1", "--format=%H", "--", rel], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


class Guard:
    """Decides which Bot Bouncer listings may be read right now, and is the only reader of Bot Bouncer files.

    now        unix time (tests pass it; the scripts never do, so the clock cannot be argued with from a command line)
    committed  function(rel path) -> bool, default: git_committed in the repo
    cohort     lower-cased names of the second forward test's drawn accounts, or None if the list was not found
    """

    def __init__(self, repo=None, now=None, committed=None, cohort=None, locks=LOCKS):
        self.repo = repo or C.REPO
        self.now = time.time() if now is None else now
        self._committed = committed or (lambda rel: git_committed(self.repo, rel))
        self.cohort = cohort
        self.locks = locks
        self._closed = [l for l in locks if not (self.now >= l.t_open and self._committed(l.results))]

    def closed(self, scope=None):
        return [l for l in self._closed if scope is None or l.scope == scope]

    def is_closed(self, name):
        return any(l.name == name for l in self._closed)

    def why(self, lock):
        if self.now < lock.t_open:
            return f"{lock.name}: listings of {lock.start} up to {lock.end} are locked until {lock.opens}"
        return f"{lock.name}: listings of {lock.start} up to {lock.end} stay locked until {lock.results} is committed"

    def require_open(self, t0, t1, what):
        """Raise Locked if any listing created in [t0, t1) is locked for everyone."""
        for l in self.closed("all"):
            if t0 < l.t1 and l.t0 < t1:
                raise Locked(f"{what} needs locked Bot Bouncer listings. {self.why(l)}")

    def known_cutoff(self, week_start_t):
        """Listings used for "known bots" are those created before this time: the week's start, or, when listings
        before the week's start are locked, the start of the earliest locked window (so December weeks all use
        listings created before Dec 1, 2026)."""
        cut = week_start_t
        for l in self.closed("all"):
            if l.t0 < cut:
                cut = min(cut, l.t0)
        return cut

    def need_cohort(self):
        """The drawn list is needed whenever its accounts are treated differently; without it, stop."""
        if self.cohort is None and (self.closed("cohort") or self.is_closed("forward test 2")
                                    or self.now < ts(FWD2_HOLD_UNTIL)):
            raise Locked("the second forward test's drawn list (forward_test_2/users_to_pull_fwd2.txt) was not found; "
                         "it is needed to keep that study's accounts apart")
        return self.cohort or frozenset()

    def record_ok(self, t, name=None):
        """May a listing created at t (for account `name`, lower case) be read? Decided on the time alone for the
        locks that cover everyone; the cohort lock also needs the name."""
        for l in self._closed:
            if l.covers(t):
                if l.scope == "all":
                    return False
                if name is None or name in self.need_cohort():
                    return False
        return True

    def file_ok(self, path):
        """Raise Locked unless the file may be opened. Its name must carry the pull's dates
        (r_BotBouncer_posts_<first day>_to_<last day>.zip). While a lock that covers everyone is closed, a file is
        refused if any of its days lies in the locked window, or if its name has no dates. So a pull that mixes
        open and locked days (the Monday botfinds pulls in December) is not opened at all until the lock opens."""
        if not self.closed("all"):
            return
        m = LABEL_RX.search(os.path.basename(path))
        if not m:
            raise Locked(f"{os.path.basename(path)}: no dates in the file name, and a lock is closed")
        d, last = date.fromisoformat(m.group(1)), date.fromisoformat(m.group(2))
        while d <= last:
            t = ts(d)
            for l in self.closed("all"):
                if l.covers(t):
                    raise Locked(f"{os.path.basename(path)} holds {d}. {self.why(l)}")
            d += timedelta(days=1)

    def readable(self, files):
        """The files that may be opened now (the others are left alone, unopened)."""
        out = []
        for p in files:
            try:
                self.file_ok(p)
            except Locked:
                continue
            out.append(p)
        return out

    def iter_listings(self, files):
        """(account name lower case, listing time, flair text) for every listing that may be read. A record in a
        locked window is dropped on its created_utc alone: its account and flair are never looked at, and it is
        not counted. A record with no readable time is dropped too."""
        for u, t, r in self.iter_records(files):
            yield u, t, r.get("link_flair_text")

    def iter_records(self, files, name_of=None):
        """(account name lower case, listing time, whole record) for every listing that may be read, with the same
        rules as iter_listings (which is built on this). Added Nov 30, 2026 so the Monday botfinds check
        (scripts/botfinds/weekly_check.py) reads through the lock too; it needs the permalink, and passes its own
        name rule (bb_inventory.extract_username) as `name_of` so its matching stays as it was. name_of(record)
        returns a name or None; it is only called for a record whose time is outside every lock for everyone."""
        for p in files:
            self.file_ok(p)
        for p in files:
            for r in _bb_records(p):
                try:
                    t = float(r.get("created_utc"))
                except (TypeError, ValueError):
                    continue
                if any(l.scope == "all" and l.covers(t) for l in self._closed):
                    continue
                u = (name_of or _listing_name)(r)
                if not u:
                    continue
                u = u.lower()
                if not self.record_ok(t, u):
                    continue
                yield u, t, r


def _listing_name(r):
    m = USER_RX.search(r.get("url") or "") or USER_RX.search(r.get("title") or "")
    return (m.group(1) or m.group(2)) if m else None


def _bb_records(path):
    if path.endswith(".zip"):
        with zipfile.ZipFile(path) as z:
            for n in z.namelist():
                with z.open(n) as fh:
                    for line in io.TextIOWrapper(fh, encoding="utf-8", errors="replace"):
                        try:
                            r = json.loads(line)
                        except json.JSONDecodeError:
                            continue
                        if isinstance(r, dict):
                            yield r
    else:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(r, dict):
                    yield r


def bb_files(data=None):
    return sorted(glob.glob(os.path.join(data or C.DATA, "reddit_pulls", "bb_*", "*", "r_BotBouncer_posts_*.zip")))


def bb_days(files):
    """(set of days covered, newest last day) read from the file names only; no file is opened."""
    days, newest = set(), None
    for p in files:
        m = LABEL_RX.search(os.path.basename(p))
        if not m:
            continue
        d, last = date.fromisoformat(m.group(1)), date.fromisoformat(m.group(2))
        newest = last if newest is None or last > newest else newest
        while d <= last:
            days.add(d)
            d += timedelta(days=1)
    return days, newest


def bb_missing_days(files, upto):
    """Days before `upto` (a date) that no pull's file name covers, from the first covered day on."""
    days, _ = bb_days(files)
    if not days:
        return ["no Bot Bouncer pull found"]
    d, out = min(days), []
    while d < upto:
        if d not in days:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def bb_whole_before(files, cutoff_t):
    """True if some pull whose name covers the day before the cutoff was written at or after the cutoff, so that
    day is whole in it (a Monday botfinds pull ends part-way through its own last day)."""
    day = date.fromisoformat(et_day(cutoff_t - 3600))
    for p in files:
        m = LABEL_RX.search(os.path.basename(p))
        if (m and date.fromisoformat(m.group(1)) <= day <= date.fromisoformat(m.group(2))
                and os.path.getmtime(p) >= cutoff_t):
            return True
    return False


def listing_table(guard, files):
    """{name: earliest listing time}, {name: earliest *banned* listing time}, over every listing the guard lets
    through. The flair is the verdict at pull time; a listing counts as banned if any pull saw it banned (the
    Nov 10 check's rule)."""
    first, first_banned = {}, {}
    for u, t, flair in guard.iter_listings(files):
        first[u] = min(first.get(u, t), t)
        if flair == "banned":
            first_banned[u] = min(first_banned.get(u, t), t)
    return first, first_banned


def read_cohort(data=None):
    """Lower-cased names of the second forward test's 2,100 drawn accounts, or None if the list is not there."""
    p = os.path.join(data or C.DATA, "forward_test_2", "users_to_pull_fwd2.txt")
    try:
        return frozenset(l.strip().lower() for l in open(p, encoding="utf-8") if l.strip())
    except OSError:
        return None


# ---------------------------------------------------------------------------------------------------------------
# The week's own data
# ---------------------------------------------------------------------------------------------------------------
def week_authors(week):
    """{lower-cased name: name as Reddit spells it} for every account with an item inside the week (the Nov 10
    scorer's count: "[deleted]" and AutoModerator left out)."""
    seen = {}
    for p in week.zips():
        for r in C.iter_jsonl(p):
            a = r.get("author")
            if not a or a in NOT_ACCOUNTS:
                continue
            try:
                t = float(r.get("created_utc") or 0)
            except (TypeError, ValueError):
                continue
            if week.t0 <= t < week.t1:
                seen.setdefault(a.lower(), a)
    return seen


def slim_load_reddit(paths, skip_authors=()):
    """scripts/reddit_io.load_reddit with only the fields screen.shortlist reads (author, author_id, is_post,
    removed, score, and the body of comments that are not removed). Same rows in the same order, so the shortlist
    comes out the same (test_weekly_botcheck.TestShortlistParity); a week of 18 subs then fits in the server's
    memory. Why: the stock loader keeps every title, URL and post text, about 2 GB for a busy week."""
    skip = reddit_io.SKIP | set(skip_authors)
    rows = []
    for r in reddit_io.iter_records(paths):
        if r.get("author") in skip or r.get("distinguished") in ("moderator", "admin"):
            continue
        is_post = "title" in r
        body = (r.get("selftext") if is_post else r.get("body")) or ""
        removed = body in ("[removed]", "[deleted]") or bool(r.get("removed_by_category"))
        rows.append({"author": sys.intern(r["author"]), "author_id": r.get("author_fullname"), "is_post": is_post,
                     "removed": removed, "score": r.get("score") or 0,
                     "body": "" if (is_post or removed) else body})
    return rows
