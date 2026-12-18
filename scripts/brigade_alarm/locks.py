"""Locked data windows for the brigade alarm and the brigade deep dive. Written Nov 30 2026 (owner's rules that night).

No alarm run and no deep dive may read data from a locked window. Every entry point checks its window here BEFORE it
opens any data file (the same style as scripts/weekly_botcheck/wbc.py's Guard): the brigade alarm checks the weeks in
its compact dir from their file names and their *_meta.json time ranges before it opens a single .npz; the deep dive
checks the queue entry's week and every search window before it reads compact data, raw pulls, Bluesky hours or asks
Arctic Shift.

The locks (US Eastern days, end exclusive; end None = open-ended):
  brigade v2 test week   Nov 3-9 2026     the registered v2 test week, not yet scored
  sealed reserve         Oct 6-19 2026    sealed (owner decision Nov 30 2026); never read
  keyword study          Nov 17 2026 on   until the keyword-bot study's test windows are scored
  Bot Bouncer rules      Dec 1-31 2026    second forward test's window; rules unchanged (also inside the one above)

A lock opens only when the owner says so: set unlocked=True on it in this file, in a commit of its own (so the
unlock is on record). Nothing here opens by date. A week whose dates cannot be told (a name like "w4" and no time
range) is refused too, unless the caller passes the dates.
"""
import json, os, re, sys
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from socialscope.arctic import to_ts  # noqa: E402  (00:00 US Eastern of a YYYY-MM-DD day, daylight time included)


class Locked(Exception):
    """Refused: the data asked for lies in a locked window."""


class Lock:
    def __init__(self, name, start, end, why, unlocked=False):
        self.name, self.start, self.end, self.why, self.unlocked = name, start, end, why, unlocked
        self.t0 = to_ts(start)
        self.t1 = float("inf") if end is None else to_ts(end)

    def overlaps(self, t0, t1):
        return not self.unlocked and t0 < self.t1 and self.t0 < t1

    def describe(self):
        return f"{self.name} ({self.start} to {self.end or 'open-ended'}, US Eastern, end exclusive): {self.why}"


LOCKS = (
    # Unlocked Dec 17 2026 by the owner ("unlock nov03") for the v2 score of record; see
    # docs/brigade-alarm-v2-addendum-2026-12-17.md. The sealed reserve stays closed.
    Lock("brigade v2 test week", "2026-11-03", "2026-11-10", "registered v2 test week, unscored", unlocked=True),
    Lock("sealed reserve", "2026-10-06", "2026-10-20", "sealed window, never read"),
    Lock("keyword study", "2026-11-17", None, "locked until the keyword study's test windows are scored"),
    Lock("Bot Bouncer rules", "2026-12-01", "2027-01-01", "Bot Bouncer forward test 2 window; rules unchanged"),
)

MONTHS = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
WEEK_RX = re.compile(r"^([a-z]{3})(\d{1,2})(?:_?(\d{4}))?$")


def week_window(name, days=7):
    """(t0, t1) of a panel week from its name: 'oct27' (Tuesday Oct 27, 7 Eastern days), 'oct27_2026' or
    '2026-10-27'. A name without a year means 2026 for Jun-Dec and 2027 for Jan-May (the panel began in summer 2026).
    None when the name carries no date (synthetic names like 'w4')."""
    n = name.strip().lower()
    m = WEEK_RX.match(n)
    try:
        if m and m.group(1) in MONTHS:
            mo, d = MONTHS[m.group(1)], int(m.group(2))
            y = int(m.group(3)) if m.group(3) else (2026 if mo >= 6 else 2027)
            day = date(y, mo, d)
        elif re.match(r"^\d{4}-\d{2}-\d{2}$", n):
            day = date.fromisoformat(n)
        else:
            return None
    except ValueError:
        return None
    return to_ts(str(day)), to_ts(str(day + timedelta(days=days)))


def closed(t0, t1, locks=LOCKS):
    return [l for l in locks if l.overlaps(t0, t1)]


def require_open(t0, t1, what, locks=LOCKS):
    """Raise Locked if [t0, t1) touches any closed lock."""
    hit = closed(t0, t1, locks)
    if hit:
        raise Locked(f"refused: {what} touches a locked window. " + "; ".join(l.describe() for l in hit))


def clip(t0, t1, locks=LOCKS):
    """The parts of [t0, t1) outside every closed lock, as a list of (a, b), and the locks that cut it."""
    parts, hit = [(t0, t1)], []
    for l in locks:
        if not l.overlaps(t0, t1):
            continue
        hit.append(l)
        nxt = []
        for a, b in parts:
            if b <= l.t0 or a >= l.t1:
                nxt.append((a, b)); continue
            if a < l.t0:
                nxt.append((a, l.t0))
            if b > l.t1:
                nxt.append((l.t1, b))
        parts = nxt
    return parts, hit


def meta_range(meta_path):
    """(tmin, tmax + 1) over all subs of a load_week.py *_meta.json (timestamps only), or None."""
    with open(meta_path, encoding="utf-8") as fh:
        m = json.load(fh)
    lo = [v["tmin"] for v in m.get("coverage", {}).values() if v.get("tmin") is not None]
    hi = [v["tmax"] for v in m.get("coverage", {}).values() if v.get("tmax") is not None]
    return (min(lo), max(hi) + 1) if lo else None


def check_compact_dir(compact, locks=LOCKS):
    """Refuse a compact dir that holds any week touching a lock, judged from the week's name AND its meta time range,
    before any .npz is opened. Every week in the dir counts (brigade_alarm.py opens them all, excluded ones too).
    A week with neither a dated name nor a time range is refused."""
    names = sorted(f[:-len("_meta.json")] for f in os.listdir(compact) if f.endswith("_meta.json"))
    for f in os.listdir(compact):
        if f.endswith(".npz") and f[:-4] not in names:
            raise Locked(f"refused: {f} has no {f[:-4]}_meta.json, so its dates cannot be checked")
    for w in names:
        win = week_window(w)
        rng = meta_range(os.path.join(compact, f"{w}_meta.json"))
        if win is None and rng is None:
            raise Locked(f"refused: week {w!r} has no dates in its name and no time range in its meta file")
        for r in (win, rng):
            if r is not None:
                require_open(r[0], r[1], f"week {w}", locks)
    return names


FILE_DATES_RX = re.compile(r"(\d{4}-\d{2}-\d{2})_to_(\d{4}-\d{2}-\d{2})")


def file_window(path):
    """(t0, t1) of a pull file named ..._<first day>_to_<last day>.zip (Eastern days, last day included), or None."""
    m = FILE_DATES_RX.search(os.path.basename(path))
    if not m:
        return None
    return to_ts(m.group(1)), to_ts(str(date.fromisoformat(m.group(2)) + timedelta(days=1)))


def file_ok(path, locks=LOCKS):
    """May this pull file be opened? Only when its name carries dates and none of its days is locked."""
    w = file_window(path)
    return w is not None and not closed(w[0], w[1], locks)
