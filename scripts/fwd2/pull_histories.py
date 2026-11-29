#!/usr/bin/env python3
"""Second forward test, step 2: pull the drawn accounts' histories from Arctic Shift.

Same pull as the Nov 10 bot check and the re-pull: newest first, up to 1,000 posts and 1,000 comments per account,
ending before Nov 28, 2026 00:00 ET for every account (the data cutoff), plus each account's oldest item time.
Output: <data>/forward_test_2/histories/fwd2_{posts,comments}.zip, fwd2_oldest.json and _parts/ (one file per
account and kind; this is what makes a rerun continue where the last one stopped).

Made to be started again and again by a scheduled task until it is done:
  - one copy at a time (lock file); a second copy exits at once;
  - exits at once when histories/fwd2.complete exists;
  - stops between pages when its time budget is used up or a planned shutdown is announced (arctic.stop_reason),
    and the next start continues;
  - writes start/end to the run ledger the job watchdog reads, if --runlog-dir points at runlog.py;
  - when every account is finished it checks the zips, writes SHA256SUMS.txt and fwd2.complete, copies the folder
    to Google Drive if --rclone is given (rclone copy, then rclone check), and disables its own task if --task
    names it.

Usage: python -I scripts/fwd2/pull_histories.py [--budget-minutes 340] [--runlog-dir DIR] [--rclone EXE]
                                               [--drive drive:socialscope_data/forward_test_2] [--task NAME]
Progress goes to <data>/forward_test_2/pull_log.txt. No username is written to that log by this script; the pull's
own progress lines name the account being pulled, so the log stays private with the rest of the folder.
"""
import argparse, json, os, subprocess, sys, time, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fwd2 as F
from socialscope import arctic  # noqa: E402

LOG = os.path.join(F.DIR, "pull_log.txt")
DONE = os.path.join(F.HIST, "fwd2.complete")


def say(msg):
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")


def take_lock():
    """Exclusive lock for the life of the process; None if another copy holds it."""
    fh = open(os.path.join(F.DIR, "pull.lock"), "a+")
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


def _oldest():
    try:
        return json.load(open(os.path.join(F.HIST, "fwd2_oldest.json")))
    except (OSError, ValueError):
        return {}


def is_finished(u, old=None):
    tmp = os.path.join(F.HIST, "_parts")
    old = _oldest() if old is None else old
    return u in old and all(os.path.exists(os.path.join(tmp, f"{u}_{k}.jsonl.done")) for k in ("posts", "comments"))


def finished(users):
    old = _oldest()
    return sum(1 for u in users if is_finished(u, old))


def write_sums():
    with open(os.path.join(F.HIST, "SHA256SUMS.txt"), "w", encoding="utf-8", newline="\n") as fh:
        for f in ("fwd2_posts.zip", "fwd2_comments.zip", "fwd2_oldest.json"):
            fh.write(f"{F.sha256_file(os.path.join(F.HIST, f))}  {f}\n")


def finalize(users):
    """Dec 1 fallback if a few accounts never finished: build the zips from the finished accounts only. The
    unfinished ones have no complete history and so cannot enter the cohort (score_fwd2.py checks the same way)."""
    old = _oldest()
    ok = [u for u in users if is_finished(u, old)]
    for k in ("posts", "comments"):
        jsonl = os.path.join(F.HIST, f"fwd2_{k}.jsonl")
        with open(jsonl, "w", encoding="utf-8") as out:
            for u in ok:
                out.write(open(os.path.join(F.HIST, "_parts", f"{u}_{k}.jsonl"), encoding="utf-8").read())
        arctic._zip(jsonl)
    write_sums()
    open(DONE, "w").write(time.strftime("%Y-%m-%d %H:%M:%S") + f" finalized with {len(ok)}/{len(users)} accounts\n")
    say(f"finalized by hand: zips built from {len(ok)}/{len(users)} finished accounts")
    print(f"finalized: {len(ok)}/{len(users)} accounts")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--finalize", action="store_true", help="stop pulling: build the zips from the finished accounts")
    ap.add_argument("--status", action="store_true", help="print how many accounts are finished and exit")
    ap.add_argument("--budget-minutes", type=float, default=340)
    ap.add_argument("--runlog-dir", default=None)
    ap.add_argument("--rclone", default=None)
    ap.add_argument("--drive", default="drive:socialscope_data/forward_test_2")
    ap.add_argument("--task", default=None)
    a = ap.parse_args()
    users = F.read_users()
    if a.status:
        print(f"{finished(users)}/{len(users)} accounts finished; complete marker: {os.path.exists(DONE)}")
        return 0
    if os.path.exists(DONE):
        return 0
    os.makedirs(F.HIST, exist_ok=True)
    lock = take_lock()
    if lock is None:
        if a.finalize:
            sys.exit("the pull is running; stop its task first")
        return 0
    if a.finalize:
        finalize(users)
        return 0
    run = None
    if a.runlog_dir:
        try:
            sys.path.insert(0, a.runlog_dir)
            import runlog
            run = runlog.Run("ss-fwd2-histories", budget_minutes=a.budget_minutes)
            why = run.blocked()
            if why:
                say(f"not started: {why}")
                return 0
            run.start()
            os.environ.update(run.child_env())
        except Exception as e:  # a ledger problem must never stop the pull
            say(f"run ledger not used: {type(e).__name__}")
            run = None
    if "RUNGUARD_DEADLINE" not in os.environ:
        os.environ["RUNGUARD_DEADLINE"] = str(time.time() + a.budget_minutes * 60)
    n0 = finished(users)
    say(f"start: {n0}/{len(users)} accounts finished; histories end before {F.DATA_END} ET")
    rc, stopped = 0, None
    try:
        with open(LOG, "a", encoding="utf-8") as fh:
            old_out = sys.stdout
            sys.stdout = fh
            try:
                # In batches of 20 unfinished accounts, with a stop check between batches: pull_user_histories
                # itself would keep asking for every remaining account's oldest item after a stop was called.
                tries = 0
                while tries < 3 and not arctic.stop_reason():
                    old = _oldest()
                    todo = [u for u in users if not is_finished(u, old)]
                    if not todo:
                        break
                    before = len(todo)
                    for i in range(0, len(todo), 20):
                        if arctic.stop_reason():
                            break
                        arctic.pull_user_histories(todo[i:i + 20], end=F.DATA_END, max_items=1000, out_dir=F.HIST,
                                                   name="fwd2", oldest=True)
                        print(f"fwd2 histories: {finished(users)}/{len(users)} accounts", flush=True)
                    tries = tries + 1 if finished(users) == len(users) - before else 0
                if finished(users) == len(users):   # everyone is done: this call only writes the full zips
                    arctic.pull_user_histories(users, end=F.DATA_END, max_items=1000, out_dir=F.HIST, name="fwd2", oldest=True)
            finally:
                sys.stdout = old_out
    except Exception as e:
        rc = 1
        say(f"pull raised {type(e).__name__}: {str(e)[:200]}")
    n1 = finished(users)
    stopped = arctic.stop_reason()
    if n1 == len(users) and rc == 0:
        bad = []
        for k in ("posts", "comments"):
            z = zipfile.ZipFile(os.path.join(F.HIST, f"fwd2_{k}.zip"))
            if z.testzip() is not None:
                bad.append(k)
        if bad:
            rc = 1
            say(f"zip check failed for {bad}; not marked complete")
        else:
            with open(os.path.join(F.HIST, "SHA256SUMS.txt"), "w", encoding="utf-8", newline="\n") as fh:
                for f in ("fwd2_posts.zip", "fwd2_comments.zip", "fwd2_oldest.json"):
                    fh.write(f"{F.sha256_file(os.path.join(F.HIST, f))}  {f}\n")
            open(DONE, "w").write(time.strftime("%Y-%m-%d %H:%M:%S\n"))
            say(f"done: {n1}/{len(users)} accounts finished, zips pass their CRC check, SHA256SUMS.txt written")
            if a.rclone:
                keep = ["--exclude", "_parts/**", "--exclude", "pull.lock"]
                c1 = subprocess.run([a.rclone, "copy", F.DIR, a.drive, *keep], capture_output=True, text=True)
                c2 = subprocess.run([a.rclone, "check", F.DIR, a.drive, "--one-way", *keep], capture_output=True, text=True)
                say(f"drive copy rc={c1.returncode}, check rc={c2.returncode}: {(c2.stderr or '').strip().splitlines()[-1:] }")
            if a.task and os.name == "nt":
                d = subprocess.run(["schtasks", "/Change", "/TN", a.task, "/DISABLE"], capture_output=True, text=True)
                say(f"task '{a.task}' disabled rc={d.returncode}")
    else:
        say(f"stopped with {n1}/{len(users)} accounts finished ({n1 - n0} this run); reason: {stopped or 'failed or throttled pulls, will retry'}")
    if run is not None:
        try:
            run.end(rc, stopped=stopped if n1 < len(users) else None)
        except Exception:
            pass
    return rc


if __name__ == "__main__":
    sys.exit(main())
