#!/usr/bin/env python3
"""One-off backfill of the tracked accounts' public repos, 2026-06-01 00:00 UTC up to 2026-11-27 00:00 UTC (exclusive).

    python -I backfill.py --plan        account counts per tier only: no request is made
    python -I backfill.py               run (resumes where the last run stopped)
    python -I backfill.py --selftest    the window guard on synthetic records; no network, nothing written

Written Nov 30 2026 at the owner's request. The Bluesky test window is Nov 27 - Dec 17 2026
(docs/bluesky-politics-predictions.md, Nov 26 addendum). NOTHING from inside the window may be read, stored, counted or
looked at, so the guard sits at the earliest possible point:

  1. The request itself: com.atproto.repo.listRecords walks a collection newest first by record key, and the first
     cursor is the TID of the cutoff, so the server returns only keys below it (TID keys encode their creation time).
  2. keep(): every record that comes back is checked in memory before anything else touches it. It is kept only if
     its createdAt parses and lies in [START, CUTOFF), AND (when its key is a TID) the key time lies in [START, CUTOFF).
     createdAt can be backdated and a key can be chosen by the client, so a record is kept only if both are before
     the cutoff. A record without a parseable createdAt is dropped.
  3. Dropped records are never written, printed or logged. The only trace is ONE total of dropped records per
     account (window and pre-June drops together), kept in that account's private progress file.

Tracked accounts (snapshot taken at the first start, state/accounts.json, private):
  targets_<side>    every target in targets.yaml, per side (list)
  pilot_repliers    state/thread_repliers.txt (the pilot's thread repliers, Nov 19-20), targets excluded
  recorder_repliers state/repliers.txt (the recorder's replier set as it stood at the snapshot), minus the above.
                    This list was partly formed by test-window activity (accounts join it when they reply in a
                    target thread, also during the window): exclude it for clean pre-window analyses (owner, Nov 30).

Per account: the PDS from the DID document (plc.directory or did:web; read in memory, not stored), then
com.atproto.sync.getRepoStatus (gone / deactivated / takendown / suspended accounts are counted and skipped), then
listRecords for each collection the recorder records (targets.yaml collect.wanted_collections), at most
`--max-pages` pages of 100 per collection (a capped collection is counted).

Resumable: kept records are appended page by page to accounts/<aa>/<did>/<collection>.jsonl.part, and the account's
progress file (progress/<aa>/<did>.json: cursor, bytes, counts per collection) is updated after each page. A restart
truncates each .part to the bytes the progress file vouches for and continues from its cursor. A finished collection
is gzipped to <collection>.jsonl.gz (.tmp, then rename).

Rate: per host (targets.yaml collect.rate) plus a minimum gap between any two requests: --gap seconds, doubled
01:00-07:00 local while the nightly history pull runs. 429/5xx back off inside bsky_common.Http; after 3 accounts in a
row a host kept refusing, the job pauses 15 minutes. An account that failed is retried up to 3 times.

Stops between pages when the run ledger's time budget (RUNGUARD_DEADLINE) is used up or a planned shutdown is
announced (job-status/stop-request.json); the next start continues.

Status (counts only, no DID, handle or text): bluesky_status/backfill.json. Log: --log (counts only).
"""
import argparse
import datetime as dt
import gzip
import json
import os
import re
import shutil
import sys
import time
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bsky_common as bc  # noqa: E402

START_ISO, CUTOFF_ISO = "2026-06-01T00:00:00+00:00", "2026-11-27T00:00:00+00:00"
START_US, CUTOFF_US = bc.iso_to_us(START_ISO), bc.iso_to_us(CUTOFF_ISO)
FOLDER = "backfill_2026-06_to_2026-11-26"
INACTIVE = ("gone", "deactivated", "takendown", "suspended", "inactive_other")
MAX_TRIES = 3
# Owner, Nov 30 2026 22:15: likes are no longer fetched (most of the requests). Likes already stored are kept; an
# account whose likes were in progress keeps the pages it has (its like collection is marked "stopped": true).
SKIP_COLLECTIONS = ("app.bsky.feed.like",)
TIER_NOTES = {"recorder_repliers": "list partly formed by test-window activity; exclude for clean pre-window analyses"}

_DT = re.compile(r"^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2}):(\d{2})(?:[.,](\d+))?(Z|z|[+-]\d{2}:?\d{2})?$")


# ------------------------------------------------------------------------------------------------ the window guard
def created_us(s):
    """createdAt in microseconds (UTC), or None if it does not parse. No time zone is read as UTC."""
    if not isinstance(s, str):
        return None
    m = _DT.match(s.strip())
    if not m:
        return None
    y, mo, d, h, mi, se, frac, tz = m.groups()
    try:
        t = dt.datetime(int(y), int(mo), int(d), int(h), int(mi), int(se), tzinfo=dt.timezone.utc)
    except ValueError:
        return None
    us = int(t.timestamp()) * 1_000_000 + (int((frac or "0")[:6].ljust(6, "0")))
    if tz and tz not in ("Z", "z"):
        sign = 1 if tz[0] == "+" else -1
        hh, mm = int(tz[1:3]), int(tz[-2:])
        us -= sign * (hh * 3600 + mm * 60) * 1_000_000
    return us


def keep(rec):
    """True only if the record is provably inside [START, CUTOFF) by createdAt and, when its key is a TID, by key."""
    try:
        rkey = str(rec["uri"]).rsplit("/", 1)[1]
    except (KeyError, IndexError, TypeError):
        return False
    t_key = bc.tid_to_us(rkey)
    if t_key is not None and not START_US <= t_key < CUTOFF_US:
        return False
    v = rec.get("value")
    t_ca = created_us(v.get("createdAt")) if isinstance(v, dict) else None
    if t_ca is None or not START_US <= t_ca < CUTOFF_US:
        return False
    return True


def guard_page(records):
    """(kept records, number dropped, the oldest key time seen or None). Only `kept` may go anywhere near the disk."""
    kept, dropped, oldest = [], 0, None
    for rec in records or []:
        try:
            t = bc.tid_to_us(str(rec["uri"]).rsplit("/", 1)[1])
        except (KeyError, IndexError, TypeError):
            t = None
        if t is not None and (oldest is None or t < oldest):
            oldest = t
        if keep(rec):
            kept.append({"uri": rec.get("uri"), "cid": rec.get("cid"), "value": rec.get("value")})
        else:
            dropped += 1
    return kept, dropped, oldest


# ------------------------------------------------------------------------------------------------ helpers
def _key(did):
    return did.replace(":", "_").replace("%", "_")


def _iso(t=None):
    return dt.datetime.fromtimestamp(time.time() if t is None else t, dt.timezone.utc).isoformat(timespec="seconds")


def _err_name(e):
    """The XRPC error name of an HTTPError body ('RepoNotFound', 'RepoDeactivated', ...), or ''."""
    try:
        return str(json.loads(e.read() or b"{}").get("error") or "")
    except Exception:
        return ""


def _status_of_error(name):
    n = name.lower()
    if "takendown" in n:
        return "takendown"
    if "deactivated" in n:
        return "deactivated"
    if "suspended" in n:
        return "suspended"
    if "notfound" in n or "deleted" in n:
        return "gone"
    return None


class StopNow(Exception):
    """Time budget used up or a planned shutdown announced: stop between pages."""


STOP_FILE = None     # set in run(): <backfill>/state/stop-now asks the job to stop at the next page (then removed)


def stop_reason():
    if STOP_FILE is not None and STOP_FILE.exists():
        return "stop-now file"
    dl = os.environ.get("RUNGUARD_DEADLINE")
    if dl and time.time() >= float(dl):
        return "time budget used up"
    d = os.environ.get("RUNGUARD_DIR") or str(Path.home() / "job-status")
    p = Path(d) / "stop-request.json"
    try:
        st = p.stat()
        req = bc.load_json(p, {})
        if time.time() < (req.get("until_ts") or st.st_mtime + 7200):
            return "planned shutdown announced"
    except OSError:
        pass
    return None


class Gap:
    """A minimum gap between any two requests (all hosts), doubled 01:00-07:00 local (the nightly history pull)."""

    def __init__(self, gap, night_factor=2.0, sleep=time.sleep, clock=time.time):
        self.gap, self.night = gap, night_factor
        self.sleep, self.clock = sleep, clock
        self.last, self.used = None, 0

    def opener(self, req, timeout=None):
        import urllib.request
        g = self.gap * (self.night if 1 <= time.localtime(self.clock()).tm_hour < 7 else 1.0)
        if self.last is not None:
            w = self.last + g - self.clock()
            if w > 0:
                self.sleep(w)
        self.last = self.clock()
        self.used += 1
        return urllib.request.urlopen(req, timeout=timeout)


# ------------------------------------------------------------------------------------------------ accounts
def build_accounts(cfg, state_dir):
    """[{did, tier}] in pull order: targets, pilot repliers, recorder repliers. Each DID once (first tier wins)."""
    out, seen = [], set()

    def add(did, tier):
        did = did.strip()
        if did.startswith("did:") and did not in seen:
            seen.add(did)
            out.append({"did": did, "tier": tier})

    for side, rows in cfg["sides"].items():
        for t in rows:
            add(t["did"], f"targets_{side}")
    for name, tier in (("thread_repliers.txt", "pilot_repliers"), ("repliers.txt", "recorder_repliers")):
        p = Path(state_dir) / name
        if p.exists():
            with open(p, encoding="utf-8") as f:
                for line in f:
                    add(line, tier)
    return out


# ------------------------------------------------------------------------------------------------ one account
class Puller:
    def __init__(self, cfg, root, collections, max_pages, gap, log=print, pds_rate=None):
        c = cfg["collect"]
        self.root, self.collections, self.max_pages, self.log = Path(root), collections, max_pages, log
        self.ua, self.rates = c["user_agent"], dict(c["rate"])
        if pds_rate:
            self.rates["pds"] = pds_rate
        self.plc_base = c["plc"]
        self.gap = gap
        self.clients = {}
        self.log_dir = self.root / "logs"

    def http(self, name, base, rate):
        if base not in self.clients:
            self.clients[base] = bc.Http(name, base, rate, self.ua, self.log_dir, opener=self.gap.opener)
        return self.clients[base]

    def pds_of(self, did):
        """(PDS endpoint or None, 'gone' if the DID itself is gone). The DID document is read in memory only."""
        if did.startswith("did:plc:"):
            h = self.http("plc", self.plc_base, self.rates["plc"])
            try:
                doc = h.get(did)
            except urllib.error.HTTPError as e:
                if e.code in (404, 410):
                    return None, "gone"
                raise
        elif did.startswith("did:web:"):
            host = did[len("did:web:"):].replace("%3A", ":")
            h = self.http("didweb", f"https://{host}", 0.5)
            try:
                doc = h.get(".well-known/did.json")
            except urllib.error.HTTPError:
                return None, "gone"
        else:
            return None, "gone"
        for s in (doc or {}).get("service") or []:
            if str(s.get("id", "")).endswith("#atproto_pds") and s.get("serviceEndpoint"):
                return str(s["serviceEndpoint"]).rstrip("/"), None
        return None, "gone"

    def paths(self, did):
        k = _key(did)
        return self.root / "accounts" / k[-2:] / k, self.root / "progress" / k[-2:] / (k + ".json")

    def pull(self, did, prog, should_stop):
        """Pull one account into its folder, updating prog (saved after every page). Returns prog."""
        out_dir, prog_path = self.paths(did)
        prog.setdefault("collections", {})
        prog.setdefault("dropped_total", 0)
        prog["last_try"] = _iso()
        pds, why = self.pds_of(did)
        if not pds:
            prog["status"] = why or "gone"
            bc.atomic_json(prog_path, prog)
            return prog
        h = self.http("pds", pds, self.rates["pds"])
        try:
            st = h.get("xrpc/com.atproto.sync.getRepoStatus", {"did": did})
            if st.get("active") is False:
                s = str(st.get("status") or "")
                prog["status"] = _status_of_error(s) or ("inactive_other" if s else "deactivated")
                bc.atomic_json(prog_path, prog)
                return prog
        except urllib.error.HTTPError as e:
            if e.code in (400, 404):
                name = _err_name(e)
                s = _status_of_error(name)
                if s:
                    prog["status"] = s
                    bc.atomic_json(prog_path, prog)
                    return prog
                if "MethodNotImplemented" not in name and e.code != 404:
                    raise
            else:
                raise
        for coll in self.collections:
            c = prog["collections"].setdefault(coll, {"cursor": bc.tid_from_us(CUTOFF_US), "bytes": 0, "kept": 0,
                                                       "pages": 0, "done": False, "capped": False})
            if c["done"]:
                continue
            part = out_dir / f"{coll}.jsonl.part"
            final = out_dir / f"{coll}.jsonl.gz"
            out_dir.mkdir(parents=True, exist_ok=True)
            if part.exists() and part.stat().st_size > c["bytes"]:
                with open(part, "r+b") as f:             # a crash after a write and before the progress update
                    f.truncate(c["bytes"])
            elif not part.exists() and c["bytes"]:
                c.update(cursor=bc.tid_from_us(CUTOFF_US), bytes=0, kept=0, pages=0)   # part file lost: redo
            while True:
                why = should_stop()
                if why:
                    bc.atomic_json(prog_path, prog)
                    raise StopNow(why)
                if c["pages"] >= self.max_pages:
                    c["capped"] = True
                    break
                try:
                    r = h.get("xrpc/com.atproto.repo.listRecords",
                              {"repo": did, "collection": coll, "limit": 100, "cursor": c["cursor"]})
                except urllib.error.HTTPError as e:
                    s = _status_of_error(_err_name(e)) if e.code == 400 else None
                    if s:
                        prog["status"] = s
                        bc.atomic_json(prog_path, prog)
                        return prog
                    raise
                c["pages"] += 1
                r = r if isinstance(r, dict) else {}
                batch = r.pop("records", None) or []
                n_batch = len(batch)
                kept, dropped, oldest = guard_page(batch)      # nothing else ever sees `batch`
                del batch
                if kept:
                    data = "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in kept).encode("utf-8")
                    with open(part, "ab") as f:
                        f.write(data)
                        f.flush()
                        os.fsync(f.fileno())
                    c["bytes"] += len(data)
                    c["kept"] += len(kept)
                prog["dropped_total"] += dropped
                nxt = r.get("cursor")
                nt = bc.tid_to_us(nxt) if nxt else None
                # newest first: once a key older than June 1 shows up, the rest of the collection is older still
                end = not nxt or n_batch == 0 or (oldest is not None and oldest < START_US) or \
                    (nt is not None and nt < START_US)
                if nxt:
                    c["cursor"] = nxt
                if end:
                    c["done"] = True
                    bc.atomic_json(prog_path, prog)
                    break
                bc.atomic_json(prog_path, prog)
            if c["capped"] or c["done"]:
                c["done"] = True
                if part.exists():
                    tmp = final.with_name(final.name + ".tmp")
                    with open(part, "rb") as src, gzip.open(tmp, "wb") as dst:
                        shutil.copyfileobj(src, dst)
                    os.replace(tmp, final)
                    part.unlink()
                bc.atomic_json(prog_path, prog)
        for coll in SKIP_COLLECTIONS:          # in progress when likes were dropped: keep what was fetched
            c = prog["collections"].get(coll)
            if c and not c.get("done"):
                part, final = out_dir / f"{coll}.jsonl.part", out_dir / f"{coll}.jsonl.gz"
                if part.exists():
                    with open(part, "r+b") as f:
                        f.truncate(c["bytes"])
                    tmp = final.with_name(final.name + ".tmp")
                    with open(part, "rb") as src, gzip.open(tmp, "wb") as dst:
                        shutil.copyfileobj(src, dst)
                    os.replace(tmp, final)
                    part.unlink()
                c.update(done=True, stopped=True)
        prog["status"] = "fetched"
        prog["finished"] = _iso()
        bc.atomic_json(prog_path, prog)
        return prog


# ------------------------------------------------------------------------------------------------ the run
def summarize(accounts, root, collections):
    """Counts per tier from the progress files. No DID leaves this function; no dropped count is aggregated."""
    tiers = {}
    for a in accounts:
        k = _key(a["did"])
        p = bc.load_json(Path(root) / "progress" / k[-2:] / (k + ".json"), {})
        t = tiers.setdefault(a["tier"], {"accounts": 0, "attempted": 0, "fetched": 0, **{s: 0 for s in INACTIVE},
                                         "failed": 0, "pending": 0, "records_kept": 0, "collections_capped": 0,
                                         "accounts_with_records": 0, "kept_by_collection": {}})
        t["accounts"] += 1
        st = p.get("status")
        if p.get("last_try"):
            t["attempted"] += 1
        if st in ("fetched",) + INACTIVE + ("failed",):
            t[st] += 1
        else:
            t["pending"] += 1
        n = 0
        for coll, c in (p.get("collections") or {}).items():
            n += c.get("kept", 0)
            t["kept_by_collection"][coll] = t["kept_by_collection"].get(coll, 0) + c.get("kept", 0)
            t["collections_capped"] += bool(c.get("capped"))
            t["collections_stopped_by_skip"] = t.get("collections_stopped_by_skip", 0) + bool(c.get("stopped"))
        t["records_kept"] += n
        t["accounts_with_records"] += n > 0
    return tiers


README = """# Bluesky backfill, 2026-06-01 to 2026-11-26 (development data only)

Fetched on {fetched} and after, AFTER THE FACT, from each tracked account's public repo
(com.atproto.repo.listRecords on the account's PDS) by socialscope bluesky/collect/backfill.py.

- Range: records whose createdAt AND (where the record key is a TID) key time are both in
  [2026-06-01T00:00:00Z, 2026-11-27T00:00:00Z). Everything from 2026-11-27 on (the test window, Nov 27 - Dec 17 2026)
  was dropped in memory before anything was written; only one total of dropped records per account is kept.
- Survivorship: records deleted before the fetch, and every record of accounts that were deleted, deactivated, taken
  down or suspended by the fetch date, are missing. Edits show the current version only.
- Not comparable 1:1 with the live recording (raw/jetstream): different source, different time of capture, no deletes,
  no identity/account events, and collections capped at {max_pages} pages of 100 records per account (capped ones are
  counted in the status file).
- Likes (app.bsky.feed.like) stopped being fetched on 2026-11-30 22:15 ET (owner). Likes of the accounts finished
  before then are kept; later accounts have none. Do not compare like counts across accounts.
- Tier recorder_repliers: the list was partly formed by test-window activity (accounts joined it by replying in a
  target thread, including during the window). EXCLUDE IT FOR CLEAN PRE-WINDOW ANALYSES. Its records are still all
  from before the cutoff. Tiers are in state/accounts.json (each account's "tier", and "tier_notes").
- Request rate: about 2 requests/s until 2026-11-30 22:15 ET, then about 4-5/s (halved 01:00-07:00 local).
- Development data only. Nothing here is test-window data and nothing here may be scored as such.
- Private: holds DIDs and post text. Never publish per-account data; reports carry counts only.

Layout: accounts/<aa>/<did>/<collection>.jsonl.gz (one listRecords record per line: uri, cid, value);
progress/<aa>/<did>.json (resume state and status); state/accounts.json (the tracked-account snapshot and tiers);
logs/ (request counts per minute, no URLs).
"""


def run(args, cfg, log):
    data = Path(args.data) if args.data else bc.data_dir()
    root = data / FOLDER
    status_path = Path(args.status) if args.status else bc.status_dir() / "backfill.json"
    collections = [c for c in cfg["collect"]["wanted_collections"] if c not in SKIP_COLLECTIONS]
    global STOP_FILE
    STOP_FILE = root / "state" / "stop-now"
    snap = root / "state" / "accounts.json"
    if snap.exists():
        accounts = bc.load_json(snap, {})["accounts"]
    else:
        accounts = build_accounts(cfg, data / "state")
        if not args.plan:
            bc.atomic_json(snap, {"taken": _iso(), "tier_notes": TIER_NOTES, "accounts": accounts})
    by_tier = {}
    for a in accounts:
        by_tier[a["tier"]] = by_tier.get(a["tier"], 0) + 1
    if args.plan:
        log(f"backfill plan: {len(accounts)} accounts, per tier {json.dumps(by_tier)}; collections {len(collections)}")
        return 0
    sj = bc.load_json(snap, {})
    if sj and sj.get("tier_notes") != TIER_NOTES:          # snapshots taken before the note existed
        sj["tier_notes"] = TIER_NOTES
        bc.atomic_json(snap, sj)
    root.mkdir(parents=True, exist_ok=True)                # rewritten each start so later notes reach it
    (root / "README.md").write_text(README.format(fetched=str(sj.get("taken") or _iso())[:10], max_pages=args.max_pages),
                                    encoding="utf-8", newline="\n")
    if STOP_FILE.exists():
        STOP_FILE.unlink()
    gap = Gap(args.gap)
    puller = Puller(cfg, root, collections, args.max_pages, gap, log=log, pds_rate=args.pds_rate)
    t0 = time.time()
    status = {"job": "bsky backfill", "range": [START_ISO, CUTOFF_ISO + " (exclusive)"], "run_started": _iso(t0),
              "state": "running", "accounts_total": len(accounts), "collections": collections,
              "max_pages_per_collection": args.max_pages, "skipped_collections": list(SKIP_COLLECTIONS),
              "tier_notes": TIER_NOTES, "gap_s": args.gap, "pds_rate_per_host": puller.rates["pds"]}

    first = {}

    def write_status():
        tiers = summarize(accounts, root, collections)
        done = sum(t["accounts"] - t["pending"] for t in tiers.values())
        el = time.time() - t0
        first.setdefault("done", done)
        status.update(updated=_iso(), tiers=tiers, accounts_finished=done, requests_this_run=gap.used,
                      seconds_this_run=round(el))
        if el > 600 and done > first["done"]:
            rate = (done - first["done"]) / el
            status["eta_hours"] = round((len(accounts) - done) / rate / 3600, 1)
        bc.atomic_json(status_path, status)
        return done

    write_status()
    last_status = time.time()
    in_a_row, n = 0, 0
    passes = 0
    stopped = None
    while True:
        todo = []
        for a in accounts:
            k = _key(a["did"])
            p = bc.load_json(root / "progress" / k[-2:] / (k + ".json"), {})
            if p.get("status") in (None, "error") and p.get("errors", 0) < MAX_TRIES:
                todo.append((a, p))
        if not todo:
            break
        passes += 1
        for a, p in todo:
            why = stop_reason()
            if why:
                stopped = why
                break
            _, prog_path = puller.paths(a["did"])
            try:
                puller.pull(a["did"], p, stop_reason)
                in_a_row = 0
            except StopNow as e:
                stopped = str(e)
                break
            except bc.Throttled:
                in_a_row += 1
                p["errors"] = p.get("errors", 0) + 1
                p["status"] = "error" if p["errors"] < MAX_TRIES else "failed"
                p["last_error"] = "throttled"
                bc.atomic_json(prog_path, p)
            except Exception as e:     # an unreachable self-hosted PDS must not stop the run
                p["errors"] = p.get("errors", 0) + 1
                p["status"] = "error" if p["errors"] < MAX_TRIES else "failed"
                p["last_error"] = type(e).__name__
                bc.atomic_json(prog_path, p)
            n += 1
            if in_a_row >= 3:
                log(f"backfill {_iso()}: 3 accounts in a row refused (429/5xx); pausing 15 min")
                status["state"] = "paused (throttled)"
                write_status()
                time.sleep(900)
                status["state"] = "running"
                in_a_row = 0
            if time.time() - last_status >= 300:          # summarize reads every progress file: every 5 min
                last_status = time.time()
                d = write_status()
                log(f"backfill {_iso()}: {d}/{len(accounts)} accounts finished, {gap.used} requests this run")
        if stopped:
            break
        if passes >= MAX_TRIES + 1:
            break
    for h in puller.clients.values():
        h.flush()
    # an account still in "error" after MAX_TRIES is final
    if not stopped:
        for a in accounts:
            k = _key(a["did"])
            pp = root / "progress" / k[-2:] / (k + ".json")
            p = bc.load_json(pp, {})
            if p.get("status") == "error":
                p["status"] = "failed"
                bc.atomic_json(pp, p)
    status["state"] = f"stopped: {stopped}" if stopped else "finished"
    if not stopped:
        status["finished"] = _iso()
    d = write_status()
    log(f"backfill {_iso()}: {status['state']}; {d}/{len(accounts)} accounts finished, {gap.used} requests this run")
    return 0 if not stopped else 2


# ------------------------------------------------------------------------------------------------ self-test
def selftest():
    """The guard on synthetic records on both sides of the cutoff. Prints only pass/fail."""
    def tid(iso):
        return bc.tid_from_us(bc.iso_to_us(iso))

    def rec(key, created):
        return {"uri": f"at://did:plc:test/app.bsky.feed.post/{key}", "cid": "x", "value": {"createdAt": created}}

    cases = [
        (rec(tid("2026-11-26T23:59:59Z"), "2026-11-26T23:59:59.999Z"), True, "just before the cutoff"),
        (rec(tid("2026-11-27T00:00:00Z"), "2026-11-27T00:00:00.000Z"), False, "exactly at the cutoff"),
        (rec(tid("2026-11-28T10:00:00Z"), "2026-11-20T10:00:00Z"), False, "window key, backdated createdAt"),
        (rec(tid("2026-11-20T10:00:00Z"), "2026-11-28T10:00:00Z"), False, "pre-window key, window createdAt"),
        (rec(tid("2026-11-26T23:00:00Z"), "2026-11-26T20:30:00-05:00"), False, "offset createdAt = 01:30Z Nov 27"),
        (rec(tid("2026-11-26T23:00:00Z"), "2026-11-27T04:30:00+05:00"), True, "offset createdAt = 23:30Z Nov 26"),
        (rec(tid("2026-05-31T23:59:59Z"), "2026-06-01T00:00:01Z"), False, "pre-June key"),
        (rec(tid("2026-06-01T00:00:01Z"), "2026-05-31T23:59:59Z"), False, "pre-June createdAt"),
        (rec(tid("2026-06-01T00:00:00Z"), "2026-06-01T00:00:00Z"), True, "exactly June 1"),
        (rec("self", "2026-11-20T00:00:00Z"), True, "non-TID key, createdAt before"),
        (rec("self", "2026-12-01T00:00:00Z"), False, "non-TID key, window createdAt"),
        (rec(tid("2026-11-20T00:00:00Z"), None), False, "no createdAt"),
        (rec(tid("2026-11-20T00:00:00Z"), "garbage"), False, "unparseable createdAt"),
        (rec(tid("2026-11-20T00:00:00Z"), "2026-11-26T23:59:59.999999999Z"), True, "nanosecond createdAt"),
        ({"uri": None, "value": {"createdAt": "2026-11-20T00:00:00Z"}}, False, "no uri"),
    ]
    bad = [why for r, want, why in cases if keep(r) is not want]
    kept, dropped, _ = guard_page([r for r, _, _ in cases])
    if len(kept) != sum(w for _, w, _ in cases) or dropped != len(cases) - len(kept):
        bad.append("guard_page counts")
    print("selftest:", "PASS" if not bad else "FAIL " + "; ".join(bad), f"({len(cases)} cases)")
    return 0 if not bad else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--config", help="targets.yaml (default: the repo's)")
    ap.add_argument("--data", help="the bluesky data folder (default: ~/socialscope_data/bluesky)")
    ap.add_argument("--status", help="status file (default: bluesky_status/backfill.json)")
    ap.add_argument("--log", help="append log lines here too")
    # owner, Nov 30 22:15: about 4-5 requests/s (was 0.4 s and the config's 2/s per PDS host)
    ap.add_argument("--gap", type=float, default=0.22, help="minimum seconds between any two requests (doubled 01-07h)")
    ap.add_argument("--pds-rate", type=float, default=5.0, help="requests/s per PDS host (config: collect.rate.pds)")
    ap.add_argument("--max-pages", type=int, default=200, help="listRecords pages of 100 per collection per account")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    cfg = bc.load_config(args.config)
    ws = bc.iso_to_us(str(cfg["window"]["start"]))
    if CUTOFF_US > ws:
        sys.exit("cutoff is after the window start in targets.yaml: refusing")

    def log(msg):
        print(msg, flush=True)
        if args.log:
            with open(args.log, "a", encoding="utf-8", newline="\n") as f:
                f.write(msg + "\n")

    if selftest() != 0:
        sys.exit("window guard self-test failed: refusing to run")
    data = Path(args.data) if args.data else bc.data_dir()
    lockdir = data / FOLDER / "state"
    lockdir.mkdir(parents=True, exist_ok=True)
    f = open(lockdir / "backfill.lock", "a+")
    try:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("backfill: another copy is running; exiting", flush=True)
        return 3
    return run(args, cfg, log)


if __name__ == "__main__":
    sys.exit(main())
