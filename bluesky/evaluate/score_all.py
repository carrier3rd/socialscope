#!/usr/bin/env python3
"""One command for the pending scorecard lines of docs/bluesky-politics-results.md:
1, 1 (thread size), 2a, 2b, 2c, 3a, 3b, 4a, 4b, 5, 7, 8, 9 and 10 (docs/bluesky-politics-predictions.md).

Written and committed Nov 30 2026, before the test window (Nov 27 to Dec 17 2026 UTC) ended. No window row was read
to write or test it: the tests use planted data, and the one real run was --dev on the days before the window.

    python bluesky/evaluate/score_all.py --dev      the same code on the development days (everything before the
                                                    window start). Not results: the output file says so.
    python bluesky/evaluate/score_all.py --final    the scored run on the registered window. Refuses before the
                                                    labels-settle date (window end + 7 days = Dec 25 2026 UTC) and
                                                    until both label replays have been run after that date.
    --start / --end (dates, UTC)                    another range for --dev. Any range that reaches the window start
                                                    or later is refused: only --final may read the window.

Run it in the scoring venv (bluesky/requirements-eval.txt, scikit-learn 1.9.1), without -I or -E: it restarts itself
with PYTHONHASHSEED=0 so that like_farm's grouping (Python string hashes) gives the same groups on every run.
Before --final: run bluesky/collect/labels.py for both labelers after Dec 25 00:00 UTC, then normalize.

What a run does:
  1. snapshot.py builds a dated copy of the tables in <work>/snapshot: the data as it stood at the snapshot time,
     which is the range end for --dev and the label cutoff (window end + 7 days) for --final. Inputs are chosen by
     date before they are opened, so a --dev run never reads a window row. Removed when the run ends.
  2. The frozen detectors (bluesky/detect: like_farm, dormant_hijack, block_surge), unchanged, on the range.
  3. The scorers, unchanged: score_window.score (1, 2a-2c, 3a-3b, 5, 7), score_transfer (4a, 4b, 9) with the frozen
     model (a) and the model (b) saved on Nov 28 2026, score_labels.score (10), score_takedowns.score (8).
  4. One verdict per line (hit / miss / partial / not testable), written with its numbers to
     <work>/scorecard_<dev|final>.json and .md. Counts, shares and intervals only: no DID, handle or text.

How each verdict is decided is in VERDICTS below and, in words, in docs/bluesky-politics-results.md ("Interpretations
fixed before computing (Nov 30 2026)"). The definitions themselves are the scorers' (fixed Nov 27 and Nov 28).

block_surge periods: the baseline is the first third of the range and alarms are counted in the rest. For the
registered 21-day window that is exactly week 1 and weeks 2-3 (checked); for --dev it is a plumbing split only.
"""
import argparse
import datetime as dt
import json
import os
import pickle
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import score_window as sw  # noqa: E402  (puts bluesky/detect on the path and imports its common as cm)
import score_labels as sl  # noqa: E402
import score_takedowns as s8  # noqa: E402
import score_transfer as st  # noqa: E402
import snapshot  # noqa: E402
import block_surge  # noqa: E402
import dormant_hijack  # noqa: E402
import like_farm  # noqa: E402

cm = sw.cm
B = 2000
LABEL_LAG_DAYS = 7
DEV_START = "2026-11-19"          # the first day the recorder ran (run_detectors.DEV_START)
MODEL_B_SHA256 = "3bc5ce26f4347676a902fd643dbcbb7975ec9affe48fc5fd67229c1f26eb5c28"   # results file, Nov 28 2026
LINES = ("1", "1, thread size", "2a", "2b", "2c", "3a", "3b", "4a", "4b", "5", "7", "8", "9", "10")
PRED = {"1": "Labeled share higher in progressive threads; shares and ratio in range",
        "1, thread size": "Same direction in threads with 20 to 500 replies",
        "2a": "3 to 25 block-surge alarms in weeks 2-3",
        "2b": "At least 70% of alarms within 6 h after a top-10% post",
        "2c": "Labeled share of blockers in alarm hours no more than 1 point higher",
        "3a": "At least one like-farm group of 50+",
        "3b": "Largest group under 2,000",
        "4a": "Frozen model's recall at the 5% line lower by 10+ points for reply-only labeled accounts",
        "4b": "A reply-latency feature ranks first among features the Reddit model does not use",
        "5": "Dormant hijacks: 10 to 99 accounts, under 1% of in-thread repliers",
        "7": "10 to 150 in-thread Tier A accounts with a history",
        "8": "At least 80% of takedown / unresolving accounts have no history outside our recording",
        "9": "AUC (a) 0.50-0.65, (b) 0.58-0.75, (b) above (a)",
        "10": "Over 50% of Skywatch label volume outside the behavioral whitelist"}


def iso(us):
    return dt.datetime.fromtimestamp(us / 1e6, dt.timezone.utc).isoformat(timespec="seconds")


# ------------------------------------------------------------------------------------------------- the date guard

def window_us(cfg):
    return cm.day_us(cfg["window"]["start"]), cm.day_us(cfg["window"]["end"])


def settle_us(cfg):
    """Labels are read as they stand 7 days after the window ends: the first instant the scored run may start."""
    return window_us(cfg)[1] + LABEL_LAG_DAYS * cm.DAY_US


def check_range(cfg, start_us, end_us, final, now_us):
    """'dev' or 'final', or SystemExit. No data is opened before this has passed."""
    ws, we = window_us(cfg)
    settle = settle_us(cfg)
    if end_us <= start_us:
        sys.exit("refused: the range is empty")
    if final:
        if (start_us, end_us) != (ws, we):
            sys.exit("refused: --final scores the registered window and nothing else "
                     f"({iso(ws)[:10]} to {iso(we)[:10]}, end exclusive)")
        if now_us < settle:
            sys.exit("refused: labels are scored as they stand 7 days after the window ends; "
                     f"--final runs on or after {iso(settle)[:10]} UTC")
        return "final"
    if end_us > ws:
        sys.exit(f"refused: the range reaches the test window ({iso(ws)[:10]} to {iso(we)[:10]}) or later. A "
                 "development run reads only data from before the window start; the window is scored once, with "
                 f"--final, on or after {iso(settle)[:10]} UTC")
    return "dev"


# ------------------------------------------------------------------------------------------------- verdicts

def pc(x, nd=1):
    return "n/a" if x is None else f"{100 * x:.{nd}f}%"


def num(x, nd=2):
    return "n/a" if x is None else f"{x:.{nd}f}"


def rng(c, f=pc):
    return "n/a" if not c or c[0] is None else f"{f(c[0])} to {f(c[1])}"


def both(a, b):
    """Two registered parts: hit when both hold, partial when one does, miss when neither (predictions, Scoring)."""
    return "hit" if a and b else "partial" if a or b else "miss"


def v_1(p):
    n, k, s = p["repliers"], p["labeled"], p["share"]
    P, G = "progressive", "government_right"
    res = (f"Progressive {pc(s[P], 2)} ({k[P]} of {n[P]}; 95% CI {rng(p['share_ci95'][P], lambda x: pc(x, 2))}); "
           f"government/right {pc(s[G], 2)} ({k[G]} of {n[G]}; CI {rng(p['share_ci95'][G], lambda x: pc(x, 2))}); "
           f"ratio {num(p['ratio'])} (CI {rng(p['ratio_ci95'], num)})")
    return res, n[P], n[G]


def line_1(w):
    p = w["p1"]
    res, a, b = v_1(p)
    if not a or not b:
        return "not testable", res + ". A side has no in-thread repliers."
    return both(p["direction_hit"], p["range_hit"]), res


def line_1_size(w):
    p = w["p1_threads_20_to_500"]
    res, a, b = v_1(p)
    if not a or not b:
        return "not testable", res + ". A side has no repliers in threads of 20 to 500 replies."
    return ("hit" if p["direction_hit"] else "miss"), res


def line_2a(w):
    a = w["p2"]["2a"]
    return ("hit" if a["hit"] else "miss"), f"{a['alarms']} alarms"


def line_2b(w):
    b, n = w["p2"]["2b"], w["p2"]["2a"]["alarms"]
    if not n:
        return "not testable", "No alarms, so there is no share to compute."
    return ("hit" if b["hit"] else "miss"), f"{b['organic']} of {n} alarms ({pc(b['share'])})"


def line_2c(w):
    c = w["p2"]["2c"]
    if c["hit"] is None:
        return "not testable", (f"No share to compare: {c['blockers_alarm_hours']} blockers in alarm hours, "
                                f"{c['blockers_other_hours']} in the same targets' other hours.")
    return ("hit" if c["hit"] else "miss"), (
        f"Alarm hours {pc(c['labeled_share_alarm_hours'], 2)} of {c['blockers_alarm_hours']} blockers; other hours "
        f"{pc(c['labeled_share_other_hours'], 2)} of {c['blockers_other_hours']}; difference "
        f"{100 * c['difference']:+.2f} points")


def line_3a(w):
    a = w["p3"]["3a"]
    return ("hit" if a["hit"] else "miss"), f"{a['groups']} groups; largest {a['largest_group']} accounts"


def line_3b(w):
    b = w["p3"]["3b"]
    return ("hit" if b["hit"] else "miss"), (f"Largest group {b['largest_group']} accounts" if b["largest_group"]
                                             else "No group found (true by default, as registered)")


def line_4a(t):
    a = t["4a"]
    if a["verdict"] is None:
        return "not testable", (f"{t['reply_only_positives']} reply-only and {t['other_positives']} other labeled "
                                "accounts with a history: a group is empty.")
    c = a["ci95"]
    return a["verdict"], (
        f"Reply-only {pc(a['recall_5pct_reply_only'])} ({t['reply_only_positives']} accounts; 95% CI {rng(c['ro'])}); "
        f"the rest {pc(a['recall_5pct_rest'])} ({t['other_positives']}; CI {rng(c['rest'])}); lower by "
        f"{100 * a['rest_minus_reply_only']:.1f} points (CI {rng(c['diff'], lambda x: f'{100 * x:.1f}')})")


def line_4b(t):
    b = t["4b"]
    if not b.get("testable"):
        return "not testable", f"{t['positives']} positives, {t['controls']} controls: {b.get('reason', 'too few')}."
    r = b["latency_ranks"]
    return ("hit" if b["hit"] else "miss"), (
        f"Top new feature: {b['top_new_feature']} (of {b['new_features']}); median_reply_minutes rank "
        f"{r.get('bs_median_reply_minutes')}, share_replies_under_10min rank "
        f"{r.get('bs_share_replies_under_10min')}; cross-fitted AUC {num(b['cv_auc'])}")


def line_5(w):
    p = w["p5"]
    if not p["in_thread_repliers"]:
        return "not testable", "No in-thread repliers."
    return both(p["range_hit"], p["under_1pct_hit"]), (
        f"{p['matched']} accounts, {pc(p['share'], 3)} of {p['in_thread_repliers']} in-thread repliers")


def line_7(w):
    p = w["p7"]
    n = p["tier_a_with_history"]
    return ("hit" if p["range_hit"] else "miss"), (
        f"{n} accounts" + (" (under 30: no Tier A-only recall or AUC is reported)" if p["under_30"] else ""))


def line_8(p):
    a, d = p["after_event"], p["on_disk"]
    res = (f"{p['accounts']} accounts ({p['through_takedown']} through !takedown, {p['stopped_resolving']} stopped "
           f"resolving, {p['both']} both). Tried after the event: {a['nothing']} of {a['tested']} had nothing "
           f"({pc(a['share'])}); {a['untested']} not tried. No pull at any time holds a record: {d['nothing']} of "
           f"{d['counted']} ({pc(d['share'])}). Verdict uses the '{p['rule']}' reading.")
    return p["verdict"], res


def line_9(t):
    n = t["9"]
    if n["verdict"] is None:
        return "not testable", f"{t['positives']} positives, {t['controls']} controls: no AUC."
    c = n["ci95"]
    return n["verdict"], (f"(a) {num(n['auc_a'], 3)} (95% CI {rng(c['a'], lambda x: num(x, 3))}); (b) "
                          f"{num(n['auc_b'], 3)} (CI {rng(c['b'], lambda x: num(x, 3))}); (b) minus (a) CI "
                          f"{rng(c['diff'], lambda x: num(x, 3))}; {t['positives']} labeled, {t['controls']} controls")


def line_10(p):
    if p["hit"] is None:
        return "not testable", "No Skywatch label events counted."
    return ("hit" if p["hit"] else "miss"), (
        f"{p['other_events']} of {p['label_events']} label events ({pc(p['share_outside_whitelist'])}) across "
        f"{p['values']} values, through {p['through_month']}")


VERDICTS = (("1", "window", line_1), ("1, thread size", "window", line_1_size), ("2a", "window", line_2a),
            ("2b", "window", line_2b), ("2c", "window", line_2c), ("3a", "window", line_3a), ("3b", "window", line_3b),
            ("4a", "transfer", line_4a), ("4b", "transfer", line_4b), ("5", "window", line_5), ("7", "window", line_7),
            ("8", "takedowns", line_8), ("9", "transfer", line_9), ("10", "labels", line_10))


def scorecard(parts, errors):
    """[{line, prediction, verdict, result}] in the results file's order. parts: {step: its output}."""
    card = []
    for line, step, fn in VERDICTS:
        if step not in parts:
            verdict, res = "not scored", f"The {step} step failed ({errors.get(step, 'did not run')})."
        else:
            verdict, res = fn(parts[step])
        card.append({"line": line, "prediction": PRED[line], "verdict": verdict, "result": res})
    return card


def markdown(card, head):
    out = [head, "", "| # | Prediction | Result | Verdict |", "|---|---|---|---|"]
    for c in card:
        v = c["verdict"]
        out.append(f"| {c['line']} | {c['prediction']} | {c['result']} | **{v[0].upper() + v[1:]}.** |")
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------------------------------------- the steps

def alarm_start(start_us, end_us):
    """block_surge: the baseline is the first third of the range (whole hours); alarms are counted after it."""
    return start_us + (end_us - start_us) // 3 // cm.HOUR_US * cm.HOUR_US


def load_models(folder):
    """Model (a), checked against its frozen sha256 and its committed tree export, and the model (b) saved Nov 28."""
    d = Path(folder)
    v = st.verify_model(d / "model_repull.pkl")
    if not v["ok"]:
        raise RuntimeError("model (a) failed verification: " + json.dumps({k: v[k] for k in v if k != "file"}))
    if st.sha256(d / "model_shared_b.pkl") != MODEL_B_SHA256:
        raise RuntimeError("model_shared_b.pkl is not the model (b) saved on Nov 28 2026 (sha256 in the results file)")
    with open(d / "model_shared_b.pkl", "rb") as f:
        Pb = pickle.load(f)
    oof = cm.bc.load_json(d / "transfer_oof_full.json", {})["oof_train_ctl"]
    return {"P": st.load_model_a(d / "model_repull.pkl"), "Pb": Pb, "oof_full": oof}


def transfer(data, cfg, start_us, end_us, cutoff_us, M, boot=B, use_extra=True, tag="dev"):
    """4a, 4b and 9, with score_transfer's own functions in the order its --window run calls them."""
    import numpy as np
    quiet = lambda *a, **k: None                                          # noqa: E731
    pop = st.bluesky_population(data, cfg, start_us, end_us, cutoff_us, start_us, log=quiet)
    rows, cut, ronly, n = st.bluesky_features(data, cfg, pop, log=quiet)
    scores = st.score_rows(rows, M["P"], M["Pb"])
    tier_a_ok = pop["counts"]["tier_a_in_thread_with_history"] >= 30
    pos = [d for d in pop["pos"] if d in rows]
    ctl = [d for d in pop["ctl"] if d in rows]
    out = {"counts": {**pop["counts"], **n}, "tier_a_testable": tier_a_ok}
    out.update(st.bluesky_score(pos, ctl, scores, ronly, tier_a_ok, pop["tier_a"], float(M["P"]["threshold_5pct"]),
                                M["oof_full"], boot=boot))
    if len(pos) >= 5 and len(ctl) >= 5:
        dids, cols, X = st.bsky_matrix(data, cfg, {d: rows[d] for d in pos + ctl}, cut, M["Pb"],
                                       use_extra=use_extra, tag=tag)
        is_pos = set(pos)
        out["4b"] = st.importance_4b(X, np.array([d in is_pos for d in dids], dtype=bool), cols)
    else:
        out["4b"] = {"testable": False, "reason": "fewer than 5 positives or controls"}
    return out


def month_before(us):
    d = dt.datetime.fromtimestamp(us / 1e6, dt.timezone.utc).replace(day=1)
    return (d - dt.timedelta(days=1)).strftime("%Y-%m")


def labels_10(src, cfg, mode, snap_us):
    """Prediction 10 from the Skywatch replay's monthly per-value counts (no subjects). --final: through the cutoff's
    month, as fixed Nov 28. --dev: only whole months that ended before the snapshot; later months and undated events
    are dropped before anything is summed."""
    sky = cfg["calibration"]["labelers"]["skywatch"]
    vals, prefixes = tuple(sky.get("keep_vals") or ()), tuple(sky.get("keep_prefixes") or ())
    if (tuple(sorted(vals)), tuple(sorted(prefixes))) != tuple(tuple(sorted(x)) for x in sl.WHITELIST_AT_START):
        raise RuntimeError("the Skywatch whitelist in targets.yaml is not the one committed at the window start")
    counts = cm.bc.load_json(Path(src) / "raw" / "labels" / "skywatch" / "counts.json", None)
    if counts is None:
        raise RuntimeError("no Skywatch counts.json: run collect/labels.py first")
    if mode == "final":
        last = dt.datetime.fromtimestamp(snap_us / 1e6, dt.timezone.utc).strftime("%Y-%m")
    else:
        last = month_before(snap_us)
        counts = {k: {m: c for m, c in by.items() if m and len(m) >= 7 and m <= last} for k, by in counts.items()}
    return {**sl.score(counts, last, vals, prefixes), "through_month": last}


def where(e):
    """Where an exception was raised, without its message (a message can carry a path with a DID in it)."""
    tb = traceback.extract_tb(e.__traceback__)
    f = tb[-1] if tb else None
    return f"{type(e).__name__} at {Path(f.filename).name}:{f.lineno}" if f else type(e).__name__


def get_snapshot(src, snap, cfg, snap_us, deletes_through_now, reuse=False):
    """Build the dated copy of the tables, or (reuse) take the one a stopped run left, if it is for the same instant
    and the same delete rule. A reused copy knows the deletes recorded up to the time it was built."""
    if reuse:
        m = cm.bc.load_json(Path(snap) / "snapshot.json", None)
        if (m and m.get("snapshot_us") == snap_us and m.get("deletes_through_now") == bool(deletes_through_now)
                and (Path(snap) / "processed" / "tables" / "posts.parquet").exists()):
            return {**m, "reused": True}
    return snapshot.build(src, snap, cfg, snap_us, log=lambda *a, **k: None, deletes_through_now=deletes_through_now)


def run(src, work, cfg, start_us, end_us, final=False, now_us=None, models=None, boot=B, use_extra=True,
        deletes_at_cutoff=False, keep_snapshot=False, reuse_snapshot=False, log=print):
    """Score every pending line on [start_us, end_us). Returns the output dict; writes it under work."""
    now_us = int(time.time() * 1e6) if now_us is None else now_us
    mode = check_range(cfg, start_us, end_us, final, now_us)          # before any data is opened
    ws, we = window_us(cfg)
    snap_us = settle_us(cfg) if mode == "final" else end_us           # also the label cutoff
    src, work = Path(src), Path(work)
    t0 = time.time()
    out = {"mode": mode, "range": [iso(start_us), iso(end_us)], "snapshot_and_label_cutoff": iso(snap_us),
           "run": cm.bc.now_iso(), "warnings": [], "errors": {}, "seconds": {}}
    if mode == "dev":
        out["note"] = ("DEVELOPMENT RUN on days before the test window. These numbers are not results and must not "
                       "be written into docs/bluesky-politics-results.md.")
    saved = snapshot.replay_saved(src)
    stale = sorted(k for k, v in saved.items() if not v or v < snap_us)
    if stale and mode == "final":
        sys.exit(f"refused: the label replay of {', '.join(stale)} has not been run since the label cutoff "
                 f"({iso(snap_us)}): run bluesky/collect/labels.py for each, then normalize, then --final again")
    if stale:
        out["warnings"].append(f"label replay of {', '.join(stale)} was last saved before the snapshot time: "
                               "labels made after that save are missing")
    alarm_lo = alarm_start(start_us, end_us)
    if mode == "final" and alarm_lo != ws + 7 * cm.DAY_US:
        sys.exit("the window is not 21 days: block_surge's week 1 / weeks 2-3 split does not apply")
    snap = work / "snapshot"
    work.mkdir(parents=True, exist_ok=True)
    parts, private = {}, {}

    def write():
        out["scorecard"] = scorecard(parts, out["errors"])
        out["details"] = parts
        out["seconds"]["total"] = round(time.time() - t0, 1)
        out["peak_memory_mb"] = memory_mb(peak=True)
        cm.bc.atomic_json(work / f"scorecard_{mode}.json", out)

    def step(name, fn):
        t = time.time()
        try:
            parts[name] = fn()
        except Exception as e:                       # one failed step must not lose the others
            out["errors"][name] = where(e)
            with open(work / "errors_private.txt", "a", encoding="utf-8") as f:     # the full traceback, kept
                f.write("\n".join(["--- " + name + " " + cm.bc.now_iso(), traceback.format_exc(), ""]))  # private
        out["seconds"][name] = round(time.time() - t, 1)
        write()                                      # after every step: a run that is stopped keeps what it has
        log(f"{name}: {'failed' if name in out['errors'] else 'done'} in {out['seconds'][name]} s", flush=True)

    try:
        t = time.time()
        out["snapshot"] = get_snapshot(src, snap, cfg, snap_us, mode == "final" and not deletes_at_cutoff,
                                       reuse=reuse_snapshot)
        out["seconds"]["snapshot"] = round(time.time() - t, 1)
        log(f"snapshot: done in {out['seconds']['snapshot']} s", flush=True)

        def detect():
            like_s, private["like_farm"] = like_farm.run(snap, cfg, start_us, end_us)
            dorm_s, private["dormant_hijack"] = dormant_hijack.run(snap, cfg, start_us, end_us)
            surge_s, private["block_surge"] = block_surge.run(snap, cfg, alarm_lo, end_us, start_us, alarm_lo)
            return {"like_farm": like_s, "dormant_hijack": dorm_s, "block_surge": surge_s}
        step("detect", detect)
        if "detect" in parts:
            step("window", lambda: sw.score(snap, cfg, start_us, end_us, snap_us, alarm_lo, end_us,
                                            parts["detect"]["like_farm"], private["block_surge"],
                                            private["dormant_hijack"]))
        step("takedowns", lambda: s8.score(snap, cfg, start_us, end_us, snap_us))
        step("labels", lambda: labels_10(src, cfg, mode, snap_us))

        def do_transfer():
            M = models or load_models(st.repull_out())
            return transfer(snap, cfg, start_us, end_us, snap_us, M, boot=boot, use_extra=use_extra, tag=mode)
        step("transfer", do_transfer)                # last: the slowest step, and the one that needs the most memory
    finally:
        if not keep_snapshot and snap.exists():
            snapshot.clear(snap)
    write()
    head = (f"Scored run, window {iso(start_us)[:10]} to {iso(end_us)[:10]} (end exclusive), labels as of "
            f"{iso(snap_us)[:10]}. Run {out['run']}." if mode == "final" else
            f"DEVELOPMENT RUN ({iso(start_us)[:10]} to {iso(end_us)[:10]}, before the test window). NOT RESULTS. "
            f"Run {out['run']}.")
    (work / f"scorecard_{mode}.md").write_text(markdown(out["scorecard"], head), encoding="utf-8", newline="\n")
    if mode == "final":                              # per-account details for review: private, never published
        for name, obj in private.items():
            cm.bc.atomic_json(work / "private" / f"{name}_final.json", obj)
    return out


# ------------------------------------------------------------------------------------------------- memory

def memory_mb(peak=False):
    """This process's working set (or its peak) in MB; None where it cannot be read."""
    try:
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes

            class PMC(ctypes.Structure):
                _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
                    (k, ctypes.c_size_t) for k in ("PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
                                                   "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage",
                                                   "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]
            k32, psapi = ctypes.WinDLL("kernel32"), ctypes.WinDLL("psapi")
            k32.GetCurrentProcess.restype = wintypes.HANDLE
            psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
            pmc = PMC()
            pmc.cb = ctypes.sizeof(PMC)
            if not psapi.GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb):
                return None
            return round((pmc.PeakWorkingSetSize if peak else pmc.WorkingSetSize) / 2 ** 20)
        import resource
        r = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return round(r / (2 ** 20 if sys.platform == "darwin" else 1024))
    except Exception:
        return None


def watchdog(max_mb, every_s=5):
    """End the run if it grows past max_mb (the server's other services need the memory)."""
    def loop():
        while True:
            m = memory_mb()
            if m is not None and m > max_mb:
                sys.stderr.write(f"score_all: stopped itself at {m} MB (limit {max_mb} MB)\n")
                sys.stderr.flush()
                os._exit(3)
            time.sleep(every_s)
    threading.Thread(target=loop, daemon=True).start()


# ------------------------------------------------------------------------------------------------- driver

def main(argv=None, now_us=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dev", action="store_true", help="development days only (before the window start)")
    g.add_argument("--final", action="store_true", help="the scored run on the window; refused before Dec 25 2026")
    ap.add_argument("--start", help="first day of the range (UTC date); default 2026-11-19 for --dev")
    ap.add_argument("--end", help="day after the last day of the range (UTC date); default the window start for --dev")
    ap.add_argument("--config", default=str(cm.bc.CONFIG))
    ap.add_argument("--data", help="the live data folder (default ~/socialscope_data/bluesky)")
    ap.add_argument("--work", help="scratch and output folder (default <data>/../bluesky_scoring_<dev|final>)")
    ap.add_argument("--boot", type=int, default=B)
    ap.add_argument("--no-extra", action="store_true", help="4b without the Nov 28 owner-decision features")
    ap.add_argument("--deletes-at-cutoff", action="store_true",
                    help="--final: ignore deletes recorded after the label cutoff (default: honor every delete)")
    ap.add_argument("--keep-snapshot", action="store_true", help="leave <work>/snapshot in place (private data)")
    ap.add_argument("--reuse-snapshot", action="store_true",
                    help="use the snapshot a stopped run left in <work>, if it is for the same cutoff")
    ap.add_argument("--max-mb", type=int, help="stop if the process grows past this many MB")
    a = ap.parse_args(argv)
    cfg = cm.bc.load_config(a.config)
    ws, we = window_us(cfg)
    start = cm.day_us(a.start) if a.start else (ws if a.final else cm.day_us(DEV_START))
    end = cm.day_us(a.end) if a.end else (we if a.final else ws)
    now_us = int(time.time() * 1e6) if now_us is None else now_us
    check_range(cfg, start, end, a.final, now_us)                  # refuse before touching anything
    for k in ("BSKY_DETECT_MEMORY", "BSKY_NORMALIZE_MEMORY", "BSKY_FEATURES_MEMORY"):
        os.environ.setdefault(k, "1GB")
    if a.max_mb:
        watchdog(a.max_mb)
    data = Path(a.data) if a.data else cm.bc.data_dir()
    work = Path(a.work) if a.work else data.parent / f"bluesky_scoring_{'final' if a.final else 'dev'}"
    out = run(data, work, cfg, start, end, final=a.final, now_us=now_us, boot=a.boot, use_extra=not a.no_extra,
              deletes_at_cutoff=a.deletes_at_cutoff, keep_snapshot=a.keep_snapshot,
              reuse_snapshot=a.reuse_snapshot)
    summary = {"mode": out["mode"], "range": out["range"], "seconds": out["seconds"]["total"],
               "peak_memory_mb": out["peak_memory_mb"], "errors": out["errors"], "warnings": out["warnings"],
               "written": str(work / f"scorecard_{out['mode']}.json")}
    if out["mode"] == "final":
        summary["scorecard"] = out["scorecard"]
    else:       # development days: say which lines produced a verdict, keep the numbers in the file
        summary["lines"] = {c["line"]: ("not scored" if c["verdict"] == "not scored" else
                                        "not testable" if c["verdict"] == "not testable" else "scored")
                            for c in out["scorecard"]}
        summary["note"] = out["note"]
    print(json.dumps(summary, indent=1))
    return 1 if out["errors"] else 0


if __name__ == "__main__":
    if sys.flags.hash_randomization:                 # like_farm's MinHash and grouping order use str hashes
        if os.environ.get("PYTHONHASHSEED") == "0":
            sys.exit("PYTHONHASHSEED=0 is being ignored: run without -I or -E")
        sys.exit(subprocess.call([sys.executable] + sys.orig_argv[1:], env={**os.environ, "PYTHONHASHSEED": "0"}))
    sys.exit(main())
