#!/usr/bin/env python3
"""Prediction 8: "Takedowns leave nothing" (docs/bluesky-politics-predictions.md).

Written Nov 30 2026, before the test window ended and before this was computed on any data. Run by score_all.py on a
dated snapshot (snapshot.py); it has no command line of its own.

Registered text: "Of in-thread accounts that become Tier A through `!takedown` or stop resolving, the share with no
retrievable history outside our own recording. At least 80%."

Terms, from the registered text and the frozen definitions:
  in-thread          the frozen in-thread replier definition (score_window.in_thread_repliers), any side.
  through !takedown  a Bluesky moderation `!takedown` label on the account, standing at the cutoff (not negated, not
                     expired), as score_window.tiers reads labels.
  stop resolving     the account's newest account event in the recording says it is not active (deactivated,
                     takendown, suspended): accounts.status <> 'active', the same test as score_window.inactive. An
                     account whose newest event is "deleted" has no records left (spec section 3), so it is not in
                     the in-thread set and cannot be counted here.
  history outside our own recording   a com.atproto.repo.listRecords pull from the account's PDS (raw/histories and
                     the history_daily ledger). The Jetstream recording is "our own recording".
  an attempt         one listRecords pull that got an answer: a .done.json or a ledger line that did not fail. It
                     found NOTHING when the host answered "gone" (400/404), or when a first pull returned no record.
  event time         the later of the account's `!takedown` label time and its newest account-event time.

The registered text does not say WHEN the history must be unretrievable. Two readings are computed; RULE picks the
one the scorecard verdict uses. This is a judgment call that waits for the owner (see the Nov 30 2026 notes in
docs/bluesky-politics-results.md); both numbers are always in the output.
  after_event  (RULE, recommended) only accounts with an attempt made at or after their event time are counted; the
               share is those whose newest such attempt found nothing. Accounts never tried after the event are
               reported as untested and are in neither part of the fraction.
  on_disk      every account in the set is counted; it has "no retrievable history" when no pull, at any time,
               holds a record for it (a history pulled before the takedown counts as retrievable).
Verdict: hit when the share is at least 0.80 (unrounded), miss below; not testable when nothing can be counted.
Output: counts and shares only.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import score_window as sw  # noqa: E402

cm = sw.cm
RULE = "after_event"
THRESHOLD = 0.80
TAKEDOWN = "!takedown"


def takedown_times(con, data, cfg, cutoff_us):
    """{did: label time} for accounts with a standing moderation !takedown label at the cutoff."""
    L = cfg["calibration"]["labelers"]["bluesky_mod"]
    if TAKEDOWN not in (L.get("keep_vals") or []):
        return {}
    rows = con.execute(f"""
        SELECT uri_or_did, min(epoch_us(cts)) FROM read_parquet('{cm.table(data, 'labels')}')
        WHERE src = ? AND val = ? AND starts_with(uri_or_did, 'did:') AND NOT coalesce(neg, false)
          AND epoch_us(cts) < ? AND (exp IS NULL OR epoch_us(exp) > ?) GROUP BY 1""",
                       [L["did"], TAKEDOWN, cutoff_us, cutoff_us]).fetchall()
    return {d: int(t) for d, t in rows}


def status_times(con, data, dids):
    """{did: time of its newest account event} from the recorded account events."""
    files = sorted(str(p) for p in (Path(data) / "processed" / "staging" / "jetstream").glob("*/account_events.parquet"))
    if not files or not dids:
        return {}
    rows = con.execute("SELECT did, max(time_us) FROM read_parquet(?, union_by_name = true) GROUP BY did",
                       [files]).fetchall()
    return {d: int(t) for d, t in rows if d in dids and t is not None}


def attempts(data, dids):
    """{did: [(time_us, found_nothing)]} for every answered listRecords pull of the accounts in dids."""
    data = Path(data)
    out = {}
    root = data / "raw" / "histories"
    for p in root.glob("*/*.done.json") if root.is_dir() else []:
        stem = p.name[:-len(".done.json")]
        did = stem.replace("_", ":", 2)
        if did not in dids:
            continue
        j = cm.bc.load_json(p, {})
        try:
            t = cm.bc.iso_to_us(j["fetched"])
        except (KeyError, TypeError, ValueError):
            t = j.get("anchor_us") if isinstance(j.get("anchor_us"), int) else None
        if t is None:
            continue
        nothing = bool(j.get("gone")) or not p.with_name(stem + ".jsonl.gz").exists()
        out.setdefault(did, []).append((t, nothing))
    ledger = data / "state" / "history_daily" / "pulls.jsonl"
    if ledger.exists():
        with open(ledger, encoding="utf-8") as f:
            for line in f:
                try:
                    j = json.loads(line)
                    did, t = j["did"], cm.bc.iso_to_us(j["at"])
                except (ValueError, KeyError, TypeError):
                    continue
                if did not in dids or j.get("failed"):
                    continue
                nothing = bool(j.get("gone")) or (j.get("kind") == "first" and not j.get("records"))
                out.setdefault(did, []).append((t, nothing))
    return out


def tally(group, event_us, tries):
    """Both readings for one set of accounts. event_us: {did: time}; tries: {did: [(time, found_nothing)]}."""
    tested = nothing = 0
    held = 0
    for d in group:
        ts = tries.get(d, [])
        if any(not n for _, n in ts):
            held += 1
        after = [x for x in ts if x[0] >= event_us[d]]
        if after:
            tested += 1
            nothing += _newest_nothing(after)
    n = len(group)
    return {"accounts": n,
            "after_event": {"tested": tested, "nothing": nothing, "untested": n - tested,
                            "share": nothing / tested if tested else None},
            "on_disk": {"counted": n, "nothing": n - held, "share": (n - held) / n if n else None}}


def _newest_nothing(after):
    """Two records of one pull share a time (its .done.json and its ledger line): nothing only if every one says so."""
    t = max(x[0] for x in after)
    return all(n for tt, n in after if tt == t)


def verdict(share):
    if share is None:
        return "not testable"
    return "hit" if share >= THRESHOLD else "miss"


def score(data, cfg, start_us, end_us, cutoff_us):
    con = cm.connect(Path(data))
    cm.register_targets(con, cfg)
    everyone = set().union(*sw.in_thread_repliers(con, Path(data), start_us, end_us).values())
    td = {d: t for d, t in takedown_times(con, data, cfg, cutoff_us).items() if d in everyone}
    stopped = sw.inactive(con, Path(data)) & everyone
    st = status_times(con, data, stopped)
    con.close()
    group = set(td) | stopped
    event = {d: max(td.get(d, 0), st.get(d, 0)) for d in group}
    out = tally(group, event, attempts(data, group))
    out.update(in_thread_repliers=len(everyone), through_takedown=len(td), stopped_resolving=len(stopped),
               both=len(set(td) & stopped), rule=RULE, share=out[RULE]["share"], threshold=THRESHOLD)
    out["verdict"] = verdict(out["share"])
    out["verdict_other_reading"] = {k: verdict(out[k]["share"]) for k in ("after_event", "on_disk") if k != RULE}
    return out
