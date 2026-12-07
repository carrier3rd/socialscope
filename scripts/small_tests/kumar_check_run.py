#!/usr/bin/env python3
"""Edison Kumar check: run the five frozen Edison scripts on each of the four folders, then the scorer (Dec 6 2026).

For F in H_mob, H_ctl, C_mob, C_ctl (input OUT/F/kumar_F, output R/F, created here), exactly the Edison 1 commands:
  same_second_pairs.py R/F/v3.json IN; same_window_calib.py compute R/F/v4c 10 IN; same_window_calib.py sweep R/F/v4c;
  st01_rhythm.py R/F/st01.json IN; st01_min_session.py R/F/min2.json IN; st02_coreply_v2.py R/F/st02.json IN
each as its own `python -I` process. A step whose output already exists is skipped (rerun resumes; v4c compute
resumes on its own). Progress and the end state go to R/STATUS.txt; each step's output to R/F/<step>.log.
A step that fails stops the run (failed-run rule: no result is read before the fix).
Then kumar_check_score.py R writes R/score.json.
usage: python -I kumar_check_run.py OUT R
"""
import subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
FOLDERS = ("H_mob", "H_ctl", "C_mob", "C_ctl")


def steps(R, F, IN):
    o = R / F
    return [("v3", o / "v3.json", ["same_second_pairs.py", o / "v3.json", IN]),
            ("v4c_compute", o / "v4c" / "progress.txt", ["same_window_calib.py", "compute", o / "v4c", "10", IN]),
            ("v4c_sweep", o / "v4c" / "sweep.json", ["same_window_calib.py", "sweep", o / "v4c"]),
            ("st01", o / "st01.json", ["st01_rhythm.py", o / "st01.json", IN]),
            ("min2", o / "min2.json", ["st01_min_session.py", o / "min2.json", IN]),
            ("st02", o / "st02.json", ["st02_coreply_v2.py", o / "st02.json", IN])]


def is_done(p):
    """v4c compute ends by writing a DONE line to progress.txt; every other step's output file appears at its end."""
    if p.name == "progress.txt":
        return p.exists() and "DONE" in p.read_text(encoding="utf-8").split()
    return p.exists()


def status(R, msg):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(line, flush=True)
    with open(R / "STATUS.txt", "a", encoding="utf-8") as f:
        f.write(line + "\n")


def main(OUT, R):
    OUT, R = Path(OUT).resolve(), Path(R).resolve()   # children run with cwd=HERE (second review, Dec 6 2026)
    R.mkdir(parents=True, exist_ok=True)
    todo = [(F, s) for F in FOLDERS for s in steps(R, F, OUT / F / f"kumar_{F}")]
    status(R, f"start: {len(todo)} steps")
    for n, (F, (name, done_file, cmd)) in enumerate(todo, 1):
        (R / F).mkdir(parents=True, exist_ok=True)
        if is_done(done_file):
            status(R, f"[{n}/{len(todo)}] {F} {name}: already done, skipped")
            continue
        if name == "v4c_compute" and done_file.exists():
            # A kill during pickle.dump leaves a partial .pkl.gz that compute would skip on resume; its "saved <name>"
            # line is written only after the dump, so remove any .pkl.gz without one (second review, Dec 6 2026).
            saved = {l.split(" ", 1)[1] for l in done_file.read_text(encoding="utf-8").splitlines()
                     if l.startswith("saved ")}
            for pk in done_file.parent.glob("*.pkl.gz"):
                if pk.name.split(".")[0] not in saved:
                    pk.unlink()
                    status(R, f"{F} v4c: removed half-written {pk.name}")
        t0 = time.time()
        status(R, f"[{n}/{len(todo)}] {F} {name}: running")
        with open(R / F / f"{name}.log", "a", encoding="utf-8") as log:
            rc = subprocess.call([sys.executable, "-I", str(HERE / cmd[0])] + [str(x) for x in cmd[1:]],
                                 stdout=log, stderr=subprocess.STDOUT, cwd=HERE)
        if rc != 0 or not is_done(done_file):
            status(R, f"FAILED: {F} {name} rc={rc} (log {R / F / (name + '.log')})")
            sys.exit(1)
        status(R, f"[{n}/{len(todo)}] {F} {name}: done in {time.time() - t0:.0f} s")
    rc = subprocess.call([sys.executable, "-I", str(HERE / "kumar_check_score.py"), str(R)], cwd=HERE)
    status(R, "DONE: score.json written" if rc == 0 else f"FAILED: scorer rc={rc}")
    sys.exit(rc)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
