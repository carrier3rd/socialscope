#!/usr/bin/env python3
"""Weekly bot check, the scheduled entry point (standing design: docs/weekly-botcheck-design.md). Written Nov 30, 2026.

  python -I scripts/weekly_botcheck/weekly.py            every standing week that still has work
  python -I scripts/weekly_botcheck/weekly.py --status   print each week's state and exit

Standing weeks are the Tuesday-to-Monday panel weeks from Nov 24-30, 2026 on. In week order, oldest first:
  1. part 1 (run_week.py) for every week whose pull is in and that is not scored yet;
  2. part 2 (score_week.py) for every week with part 1 done whose results are missing or still have deferred
     verdicts.
Safe to start again and again: one copy at a time, every step is done once, and a stop (time budget, planned
shutdown, Arctic Shift busy) is picked up by the next start. Before the first forward test is scored it does nothing.

Exit code 0: nothing left to do right now. 2: stopped with work left (start it again). 3: refused by the lock.
4: stopped by an input check (reason in STATUS.txt). 1: crashed (error type in STATUS.txt).
A line per run goes to <data>/weekly_botcheck/STATUS.txt (counts only).
"""
import os, sys, time
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wbc as W
import run_week, score_week
C = W.C
from socialscope import arctic  # noqa: E402

SPEC = "docs/weekly-botcheck-predictions.json"


def standing_weeks(today, data=None):
    d, last, out = date.fromisoformat(W.FIRST_STANDING_WEEK), W.last_complete_week(today), []
    while d <= last:
        out.append(W.Week(d, data))
        d += timedelta(days=7)
    return out


def take_lock(folder):
    os.makedirs(folder, exist_ok=True)
    fh = open(os.path.join(folder, "weekly.lock"), "a+")
    try:
        if os.name == "nt":
            import msvcrt
            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        fh.close()
        return None
    return fh


def status(weeks):
    for w in weeks:
        s = w.state()
        done = [k for k in ("completeness", "known", "shortlist", "histories", "score", "later", "results") if k in s]
        left = s.get("results", {}).get("deferred")
        print(f"{w.label}: {', '.join(done) or 'not started'}" + (f"; {left} verdict(s) deferred" if left else ""))


def work(weeks, repo=None, guard=None, pull=None, committed=None, bb_pull=None):
    """Returns (exit code, one-line summary)."""
    notes, rc = [], 0
    for w in weeks:
        if "score" in w.state():
            continue
        if not os.path.isdir(w.pull_dir):
            notes.append(f"{w.start}: no pull yet")
            continue
        res = run_week.run(w, SPEC, repo=repo, guard=guard, pull=pull, committed=committed)
        notes.append(f"{w.start}: part 1 {res}")
        if res != "done":
            rc = 2
        if arctic.stop_reason():
            return 2, "; ".join(notes)
    for w in weeks:
        s = w.state()
        if "score" not in s or ("results" in s and not s["results"].get("deferred")):
            continue
        res, note = score_week.score(w, SPEC, repo=repo, guard=guard, pull=pull, bb_pull=bb_pull)
        left = sum(p["verdict"] == "deferred" for p in res["predictions"].values())
        notes.append(f"{w.start}: results written" + (f", {left} deferred" if left else ""))
        if arctic.stop_reason():
            return 2, "; ".join(notes)
    return rc, "; ".join(notes) or "nothing to do"


def main():
    weeks = standing_weeks(date.today())
    if "--status" in sys.argv:
        status(weeks)
        return 0
    root = os.path.join(C.DATA, "weekly_botcheck")
    lock = take_lock(root)
    if lock is None:
        print("another copy is running")
        return 0
    # Fixed Dec 21 2026 (Regent bug list B8): a step that stops with sys.exit("<reason>") (run_week.py's input checks,
    # e.g. no readable Bot Bouncer pull) raised SystemExit past this block, so no STATUS line was written. Now the
    # reason goes to STATUS with rc=4, and any other crash writes rc=1 with the error type before re-raising.
    try:
        rc, line = work(weeks)
    except W.Locked as e:
        rc, line = 3, f"refused: {e}"
    except SystemExit as e:
        if isinstance(e.code, int) or e.code is None:
            raise
        rc, line = 4, f"stopped: {e.code}"
    except Exception as e:
        _status(root, 1, f"crashed: {type(e).__name__}")
        raise
    _status(root, rc, line)
    return rc


def _status(root, rc, line):
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + f"rc={rc} {line}"
    print(line, flush=True)
    with open(os.path.join(root, "STATUS.txt"), "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


if __name__ == "__main__":
    sys.exit(main())
