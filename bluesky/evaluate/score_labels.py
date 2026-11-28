#!/usr/bin/env python3
"""Prediction 10: the share of Skywatch label volume whose value is outside the behavioral whitelist.

Written Nov 28 2026, before the window ended and before the share was computed on any data.

    python bluesky/evaluate/score_labels.py --dev      plumbing: distinct values, months covered, total events; the
                                                       whitelisted / other split is not computed for output
    python bluesky/evaluate/score_labels.py --window   the scored run; refuses until 7 days after the window ends, and
                                                       until the Skywatch replay (collect/labels.py) has been run after
                                                       that date

Frozen terms (predictions file, 10: "Of all Skywatch labels in the replay, the share whose value is outside the
behavioral whitelist (counted by value, subjects never stored)"):
  source     <data>/raw/labels/skywatch/counts.json, which collect/labels.py keeps for every value it sees, kept or
             not: {value: {"YYYY-MM": n}} by the label's cts month, negations under "neg:<value>". No subject is in it.
  replay     the subscribeLabels replay from cursor 0, resumed to after the cutoff (window end + 7 days, as the
             predictions file takes labels); --window checks that cursor.json was saved after the cutoff.
  counted    label events (not negations) with a cts month up to and including the cutoff's month (2026-12), plus
             events without a usable cts. counts.json is monthly, so labels from Dec 25-31 are inside: a day cut is
             not possible from the stored counts. Negation events are reported separately and are in neither the
             numerator nor the denominator.
  whitelist  the Skywatch keep_vals and keep_prefixes in bluesky/config/targets.yaml as committed when the window
             started (eight values plus the repetitive-domain-spam- prefix); WHITELIST_AT_START below is that copy, and
             the run refuses if the config no longer matches it.
  verdict    hit if the share outside the whitelist is over 0.50, else miss.
Output: <data>/processed/evaluate/score_labels_<tag>.json (totals per value and the share; no subjects).
"""
import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "detect"))
import common as cm  # noqa: E402

LABEL_LAG_DAYS = 7
WHITELIST_AT_START = (("suspect-inauthentic", "platform-manipulation", "follow-farming", "bulk-following", "amplifier",
                       "engagement-abuse", "inauthentic-fundraising", "spam"), ("repetitive-domain-spam-",))


def whitelisted(val, vals, prefixes):
    return val in vals or any(val.startswith(p) for p in prefixes)


def tally(counts, last_month, vals, prefixes):
    per, neg = {}, 0
    for key, by in counts.items():
        n = sum(c for m, c in by.items() if not m or len(m) < 7 or m <= last_month)
        if key.startswith("neg:"):
            neg += n
            continue
        per[key] = per.get(key, 0) + n
    inside = sum(n for v, n in per.items() if whitelisted(v, vals, prefixes))
    total = sum(per.values())
    return {"values": len(per), "label_events": total, "whitelisted_events": inside, "other_events": total - inside,
            "share_outside_whitelist": (total - inside) / total if total else None, "negation_events": neg,
            "per_value": dict(sorted(per.items(), key=lambda kv: -kv[1]))}


def score(counts, last_month, vals, prefixes):
    t = tally(counts, last_month, vals, prefixes)
    t["hit"] = None if t["share_outside_whitelist"] is None else t["share_outside_whitelist"] > 0.5
    return t


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dev", action="store_true")
    g.add_argument("--window", action="store_true")
    ap.add_argument("--config", default=str(cm.bc.CONFIG))
    a = ap.parse_args()
    cfg = cm.bc.load_config(a.config)
    data = cm.bc.data_dir()
    sky = cfg["calibration"]["labelers"]["skywatch"]
    vals, prefixes = tuple(sky.get("keep_vals") or ()), tuple(sky.get("keep_prefixes") or ())
    if (tuple(sorted(vals)), tuple(sorted(prefixes))) != tuple(tuple(sorted(x)) for x in WHITELIST_AT_START):
        sys.exit("the Skywatch whitelist in targets.yaml is not the one committed at the window start")
    root = data / "raw" / "labels" / "skywatch"
    counts = cm.bc.load_json(root / "counts.json", None)
    cursor = cm.bc.load_json(root / "cursor.json", {})
    if counts is None:
        sys.exit("no Skywatch counts.json: run collect/labels.py first")
    cutoff = cm.day_us(cfg["window"]["end"]) + LABEL_LAG_DAYS * cm.DAY_US
    import datetime as dt
    last_month = dt.datetime.fromtimestamp(cutoff / 1e6, dt.timezone.utc).strftime("%Y-%m")
    if a.window:
        if time.time() * 1e6 < cutoff:
            sys.exit("labels are scored as they stand 7 days after the window ends; too early to run --window")
        try:
            saved = cm.bc.iso_to_us(cursor["saved"])
        except (KeyError, TypeError, ValueError):
            saved = None
        if not saved or saved < cutoff:
            sys.exit("the Skywatch replay has not been resumed since the cutoff: run collect/labels.py first")
        out = score(counts, last_month, vals, prefixes)
        tag = "window"
    else:
        t = tally(counts, last_month, vals, prefixes)
        months = sorted({m for by in counts.values() for m in by if m})
        out = {"values_seen": t["values"], "label_events": t["label_events"], "negation_events": t["negation_events"],
               "months": [months[0], months[-1]] if months else None, "replay_saved": cursor.get("saved"),
               "note": "development check, plumbing only: the whitelisted / other split is not computed for output"}
        tag = "dev"
    out["run"] = cm.bc.now_iso()
    cm.bc.atomic_json(data / "processed" / "evaluate" / f"score_labels_{tag}.json", out)
    print(json.dumps({k: v for k, v in out.items() if k != "per_value"}, indent=1))


if __name__ == "__main__":
    main()
