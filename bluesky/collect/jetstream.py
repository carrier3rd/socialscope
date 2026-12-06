#!/usr/bin/env python3
"""Bounded Jetstream recorder for the Bluesky politics module (read-only; it never posts, likes or follows).

Connects to Jetstream, receives every event in the collections listed in targets.yaml, and keeps only events
that touch the target accounts or the people replying to them:

  kept if   the author is a target or a known replier
       or   the event points at one (reply to, quote of, like or repost of their post; follow, block or
            list entry naming them)
  repliers  an account joins the replier set the first time it replies in a thread a target started, or
            directly to a target. The set only grows, up to limits.max_replier_set.
  deletes   kept for any account that authored a kept record, so the normalize step can drop deleted records.
  identity / account events (handle changes, deactivations, takedowns): kept for the same accounts.
  starter packs (added Nov 28 2026; the owner approved recording app.bsky.graph.starterpack for follow_burst's
            control): every starter-pack record, whoever made it, and the list entries (app.bsky.graph.listitem) of
            the lists those packs point at. The app writes a new pack's list entries before the pack record, so list
            entries of lists not yet known are held in memory for SP_HOLD_US of event time; when a pack naming that
            list arrives they are written to the open hour file (so such a line can sit in the hour its pack was
            made, at most SP_HOLD_US after its own time). Entries held at a restart are not written. Pack lists are
            remembered in state/starterpack_lists.txt. Recording began at the restart of Nov 29 2026 03:20 UTC;
            packs made before then are not known.

Files under <data>/raw/jetstream/:
  YYYY-MM-DDTHH.jsonl       the open hour, raw Jetstream lines, filed by the event's own time
  YYYY-MM-DDTHH.jsonl.gz    finished hours
  sessions.jsonl            one line per connection: host, start, end, reason, cursor asked for, first and last
                            event time, counts. A gap is a session whose first event is later than its cursor.
Files under <data>/state/:
  cursor.json               time_us of the last event handled, saved every minute
  repliers.txt, seen_authors.txt   one DID per line, append-only
  jetstream.pid
Status (<data>/../bluesky_status/status.json): counts only. No DID, handle or text ever goes there.

Resume: on start, and after every drop, it reconnects with cursor = saved cursor minus 5 seconds, so nothing
is lost. Replayed events it already wrote are not written again (Nov 27 2026): it remembers the lines written in the
last DEDUP_WINDOW_US of event time, seeded at start from the newest hour files, and skips byte-identical ones
(counted as dup_skipped). A different host sends the same event with its own time_us, so a host switch can still
repeat an event; normalize dedups on did/collection/rkey/rev for that. A lock file stops a second copy from running. Jetstream replayed
about 37 hours on Nov 19 2026 (both hosts); an outage longer than the buffer is a real gap and shows up in
sessions.jsonl.

Patterned on the DGG live logger (scripts/dgg_live_logger.py, which moved to the dgg-chat-site repo on
Nov 19 2026), including its two fixes: a connection that goes silent is dropped after IDLE_S seconds instead of
waited on forever, and every drop is logged with a reason.

Needs: websockets, PyYAML (bluesky/requirements.txt).
"""
import argparse
import asyncio
import collections
import datetime as dt
import gzip
import hashlib
import json
import os
import shutil
import signal
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # python -I leaves the script's folder off sys.path
import bsky_common as bc  # noqa: E402

IDLE_S = 60        # the full network is never silent this long
REWIND_US = 5_000_000
DEDUP_WINDOW_US = 300_000_000   # 5 min of event time: covers the rewind plus up to a minute since the last cursor save
BUFFER_HOURS = 36  # measured replay depth was about 37 h on Nov 19 2026
STARTERPACK, LISTITEM = "app.bsky.graph.starterpack", "app.bsky.graph.listitem"
SP_HOLD_US = 600_000_000   # 10 min of event time: list entries waiting for their starter pack record
SP_HOLD_MAX = 50_000       # never hold more than this many lines (about 20 MB)


def hour_of(time_us):
    return dt.datetime.fromtimestamp(time_us / 1e6, dt.timezone.utc).strftime("%Y-%m-%dT%H")


def subjects(collection, record):
    """DIDs an event points at, and whether it is a reply (root DID, parent DID)."""
    out, reply = [], None
    if collection == "app.bsky.feed.post":
        r = record.get("reply") or {}
        root = bc.did_of((r.get("root") or {}).get("uri"))
        parent = bc.did_of((r.get("parent") or {}).get("uri"))
        if root or parent:
            reply = (root, parent)
            out += [root, parent]
        emb = record.get("embed") or {}
        rec = emb.get("record") or {}
        # quote post: embed.record.uri; quote with media: embed.record.record.uri
        out.append(bc.did_of(rec.get("uri") or (rec.get("record") or {}).get("uri")))
    elif collection in ("app.bsky.feed.like", "app.bsky.feed.repost"):
        out.append(bc.did_of((record.get("subject") or {}).get("uri")))
    elif collection in ("app.bsky.graph.follow", "app.bsky.graph.block", "app.bsky.graph.listitem"):
        s = record.get("subject")
        out.append(s if isinstance(s, str) and s.startswith("did:") else None)
    return [d for d in out if d], reply


class Recorder:
    def __init__(self, out, state, status, targets, max_repliers=200000, clock=time.time):
        self.out, self.state, self.status_dir = Path(out), Path(state), Path(status)
        for d in (self.out, self.state, self.status_dir):
            d.mkdir(parents=True, exist_ok=True)
        self.targets = set(targets)
        self.max_repliers = max_repliers
        self.clock = clock
        self.repliers = self._load_set("repliers.txt")
        self.seen = self._load_set("seen_authors.txt")
        self._rep_fh = open(self.state / "repliers.txt", "a", buffering=1, encoding="utf-8", newline="\n")
        self._seen_fh = open(self.state / "seen_authors.txt", "a", buffering=1, encoding="utf-8", newline="\n")
        self.sp_lists = self._load_set("starterpack_lists.txt", prefix="at://")
        self._sp_fh = open(self.state / "starterpack_lists.txt", "a", buffering=1, encoding="utf-8", newline="\n")
        self.sp_held = {}                          # list uri -> [(time_us, did, raw line)]: entries of unknown lists
        self.sp_order = collections.deque()        # (time_us, list uri), oldest first, for expiry
        self._sp_flush = None
        self.hour, self.fh = None, None
        self.cursor = bc.load_json(self.state / "cursor.json", {}).get("time_us")
        self.last_us = None
        self.last_save = 0
        self.last_status = 0
        self.counts = collections.Counter()      # since start: seen:<collection>, kept:<collection>, kept:<why>
        self.per_min = collections.Counter()     # minute -> kept, last 3 hours
        self.bytes_in = 0
        self.session = None
        self.started = bc.now_iso()
        self.host = None
        self.recent = {}                         # blake2b of a written line -> its time_us (DEDUP_WINDOW_US)
        self.newest_written = 0
        self._seed_recent()
        self._compress_closed()

    def _load_set(self, name, prefix="did:"):
        try:
            with open(self.state / name, encoding="utf-8") as f:
                return {line.strip() for line in f if line.startswith(prefix)}
        except FileNotFoundError:
            return set()

    # ---- duplicates ----
    @staticmethod
    def _key(raw):
        return hashlib.blake2b(raw.rstrip("\r\n").encode("utf-8"), digest_size=16).digest()

    def _seed_recent(self):
        """The lines already written near the saved cursor, so a replay after a restart is not written twice."""
        if not self.cursor:
            return
        lo = self.cursor - REWIND_US - DEDUP_WINDOW_US
        for h in sorted({hour_of(lo), hour_of(self.cursor)}):
            for p, op in ((self.out / f"{h}.jsonl.gz", gzip.open), (self.out / f"{h}.jsonl", open)):
                if not p.exists():
                    continue
                try:
                    with op(p, "rt", encoding="utf-8") as f:
                        for line in f:
                            try:
                                t = json.loads(line).get("time_us")
                            except json.JSONDecodeError:
                                continue
                            if isinstance(t, int) and t >= lo:
                                self.recent[self._key(line)] = t
                                self.newest_written = max(self.newest_written, t)
                except (OSError, EOFError):       # a file cut off by a crash: what was read still counts
                    pass

    def _seen_before(self, time_us, raw) -> bool:
        k = self._key(raw)
        if k in self.recent:
            return True
        self.recent[k] = time_us
        self.newest_written = max(self.newest_written, time_us)
        if len(self.recent) > 50_000:            # forget lines older than the window
            lo = self.newest_written - DEDUP_WINDOW_US
            self.recent = {x: t for x, t in self.recent.items() if t >= lo}
        return False

    # ---- files ----
    def _compress_closed(self):
        for p in self.out.glob("*.jsonl"):
            if p.name[:4].isdigit() and p.stem != self.hour:
                with open(p, "rb") as a, gzip.open(str(p) + ".gz", "ab") as b:  # "ab": a replayed hour appends
                    shutil.copyfileobj(a, b)
                p.unlink()

    def _write(self, time_us, raw, file_us=None) -> bool:
        """Append one kept event to its hour file (or to file_us's hour: held starter-pack entries). False when that
        exact line was written already (a replay)."""
        if self._seen_before(time_us, raw):
            self.counts["dup_skipped"] += 1
            return False
        h = hour_of(time_us if file_us is None else file_us)
        if h != self.hour:
            if self.fh:
                self.fh.close()
            self.hour = h
            self.fh = open(self.out / f"{h}.jsonl", "a", buffering=1, encoding="utf-8", newline="\n")
            self._compress_closed()
        self.fh.write(raw.rstrip("\n") + "\n")
        return True

    # ---- starter packs (Nov 28 2026) ----
    def _sp_list(self, lst):
        """A starter pack names its list: remember it; the held entries of that list are written by handle()."""
        if not (isinstance(lst, str) and lst.startswith("at://")):
            return
        if lst not in self.sp_lists:
            self.sp_lists.add(lst)
            self._sp_fh.write(lst + "\n")
        self._sp_flush = lst

    def _hold(self, time_us, lst, did, raw):
        self.sp_held.setdefault(lst, []).append((time_us, did, raw))
        self.sp_order.append((time_us, lst))
        lo = time_us - SP_HOLD_US
        while self.sp_order and (self.sp_order[0][0] < lo or len(self.sp_order) > SP_HOLD_MAX):
            _, old = self.sp_order.popleft()
            q = self.sp_held.get(old)
            if q:
                q.pop(0)
                if not q:
                    del self.sp_held[old]

    def _flush_held(self, lst, file_us):
        for t, did, raw in self.sp_held.pop(lst, []):
            if self._write(t, raw, file_us=file_us):
                self.counts["kept:starterpack_member"] += 1
                self.counts["kept:starterpack_member_held"] += 1
                if did not in self.seen and did not in self.repliers and did not in self.targets:
                    self.seen.add(did)
                    self._seen_fh.write(did + "\n")
        self.sp_order = collections.deque((t, x) for t, x in self.sp_order if x != lst)

    # ---- filter ----
    def decide(self, ev, raw=None):
        """Why an event is kept (a short word), or None. Grows the replier and seen-author sets. With raw, a list
        entry of a list not yet known as a starter pack's is held (see the module docstring)."""
        did = ev.get("did")
        kind = ev.get("kind")
        tracked = did in self.targets or did in self.repliers
        if kind in ("identity", "account"):
            return kind if tracked or did in self.seen else None
        if kind != "commit":
            return None
        c = ev.get("commit") or {}
        coll = c.get("collection", "")
        self.counts["seen:" + coll] += 1
        if c.get("operation") == "delete":
            return "delete" if tracked or did in self.seen else None
        rec = c.get("record") or {}
        subs, reply = subjects(coll, rec)
        why = None
        if reply and did not in self.targets and (reply[0] in self.targets or reply[1] in self.targets):
            why = "reply_to_target"
            if did not in self.repliers:
                if len(self.repliers) < self.max_repliers:
                    self.repliers.add(did)
                    self._rep_fh.write(did + "\n")
                else:
                    self.counts["replier_cap_hits"] += 1
        elif tracked:
            why = "author"
        elif any(s in self.targets for s in subs):
            why = "points_at_target"
        elif any(s in self.repliers for s in subs):
            why = "points_at_replier"
        elif coll == STARTERPACK:
            why = "starterpack"
        elif coll == LISTITEM and rec.get("list") in self.sp_lists:
            why = "starterpack_member"
        if coll == STARTERPACK:
            self._sp_list(rec.get("list"))
        elif coll == LISTITEM and why is None and raw is not None and isinstance(rec.get("list"), str):
            self._hold(ev.get("time_us") or 0, rec["list"], did, raw)
        if why and not tracked and did not in self.seen and did not in self.repliers:
            self.seen.add(did)
            self._seen_fh.write(did + "\n")
        if why:
            self.counts["kept:" + coll] += 1
        return why

    def handle(self, raw):
        self.bytes_in += len(raw)
        try:
            ev = json.loads(raw)
        except json.JSONDecodeError:
            self.counts["bad_json"] += 1
            return
        t = ev.get("time_us")
        if not isinstance(t, int):
            return
        if self.session is not None:
            self.session["events"] += 1
            self.session.setdefault("first_time_us", t)
            self.session["last_time_us"] = t
        self._sp_flush = None
        why = self.decide(ev, raw)
        if why and self._write(t, raw):
            self.counts["kept:" + why] += 1
            self.per_min[int(self.clock() // 60)] += 1
            if self.session is not None:
                self.session["kept"] += 1
        if self._sp_flush:
            self._flush_held(self._sp_flush, t)
        self.last_us = t
        now = self.clock()
        if now - self.last_save >= 60:
            self.save_cursor()
        if now - self.last_status >= 5:
            self.write_status()

    # ---- state ----
    def save_cursor(self):
        if self.last_us:
            self.cursor = self.last_us
            bc.atomic_json(self.state / "cursor.json", {"time_us": self.last_us, "saved": bc.now_iso()})
        self.last_save = self.clock()

    def resume_cursor(self):
        return self.cursor - REWIND_US if self.cursor else None

    def open_session(self, host):
        self.host = host
        self.session = {"host": host, "start": bc.now_iso(), "cursor": self.resume_cursor(), "events": 0, "kept": 0}
        if self.cursor and self.clock() - self.cursor / 1e6 > BUFFER_HOURS * 3600:
            self.session["gap_possible"] = "saved cursor is older than the replay buffer"

    def close_session(self, reason):
        if self.session is None:
            return
        s = self.session
        s["end"], s["reason"] = bc.now_iso(), reason
        if s.get("cursor") and s.get("first_time_us"):
            # seconds between the cursor asked for and the first event received; near 0 means no gap
            s["resume_gap_s"] = round((s["first_time_us"] - s["cursor"]) / 1e6, 1)
        with open(self.out / "sessions.jsonl", "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(s) + "\n")
        self.session = None
        self.save_cursor()
        self.write_status()

    def _recent_sessions(self):
        try:
            with open(self.out / "sessions.jsonl", encoding="utf-8") as f:
                return [json.loads(line) for line in f.readlines()[-8:]]
        except Exception:
            return []

    def write_status(self):
        now = self.clock()
        self.last_status = now
        cutoff = int(now // 60) - 180
        for k in [k for k in self.per_min if k < cutoff]:
            del self.per_min[k]
        bc.atomic_json(self.status_dir / "status.json", {
            "updated": bc.now_iso(),
            "started": self.started,
            "connected": self.session is not None,
            "host": self.host,
            "lag_seconds": round(now - self.last_us / 1e6, 1) if self.last_us else None,
            "last_event": dt.datetime.fromtimestamp(self.last_us / 1e6, dt.timezone.utc).isoformat(
                timespec="seconds") if self.last_us else None,
            "counts_since_start": dict(sorted(self.counts.items())),
            "megabytes_received": round(self.bytes_in / 1e6, 1),
            "targets": len(self.targets),
            "repliers": len(self.repliers),
            "other_authors_seen": len(self.seen),
            "kept_per_minute": [[k * 60, self.per_min.get(k, 0)] for k in range(cutoff, int(now // 60) + 1)],
            "recent_sessions": self._recent_sessions(),
        })

    def close(self):
        for fh in (self.fh, self._rep_fh, self._seen_fh, self._sp_fh):
            if fh:
                fh.close()
        self.fh = None


def stream_url(host, collections_, cursor):
    q = "&".join("wantedCollections=" + c for c in collections_)
    return f"wss://{host}/subscribe?{q}" + (f"&cursor={cursor}" if cursor else "")


class Stalled(Exception):
    pass


async def run(rec, hosts, collections_, user_agent, deadline=None):
    import websockets
    delay, i = 5, 0
    while deadline is None or time.time() < deadline:
        host = hosts[i % len(hosts)]
        reason = "closed"
        try:
            url = stream_url(host, collections_, rec.resume_cursor())
            async with websockets.connect(url, additional_headers={"User-Agent": user_agent},
                                          max_size=2**22) as ws:
                rec.open_session(host)
                delay = 5
                while True:
                    left = None if deadline is None else deadline - time.time()
                    if left is not None and left <= 0:
                        reason = "time limit"
                        return
                    try:
                        raw = await asyncio.wait_for(ws.recv(), min(IDLE_S, left) if left else IDLE_S)
                    except asyncio.TimeoutError:
                        if left is not None and deadline - time.time() <= 0:
                            reason = "time limit"
                            return
                        raise Stalled(f"no message for {IDLE_S} s") from None
                    rec.handle(raw if isinstance(raw, str) else raw.decode("utf-8", "replace"))
        except asyncio.CancelledError:
            reason = "stopped"
            raise
        except Exception as e:
            reason = type(e).__name__
            i += 1  # try the other host next
        finally:
            rec.close_session(reason)
        await asyncio.sleep(delay)
        delay = min(delay * 2, 300)


def single_instance(state_dir):
    """Hold state/jetstream.lock for the life of the process; None if another recorder holds it. Two copies once
    wrote every event twice (Nov 27 2026, an orphan left by a killed supervisor)."""
    state_dir.mkdir(parents=True, exist_ok=True)
    f = open(state_dir / "jetstream.lock", "a+")
    try:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        return None
    return f


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(bc.CONFIG))
    ap.add_argument("--hours", type=float, help="stop after this many hours (the pilot uses 24)")
    args = ap.parse_args()
    cfg = bc.load_config(args.config)
    d = bc.data_dir()
    lock = single_instance(d / "state")
    if lock is None:
        print(f"bsky_recorder {bc.now_iso()}: another recorder is running (state/jetstream.lock); exiting", flush=True)
        sys.exit(3)
    rec = Recorder(d / "raw" / "jetstream", d / "state", bc.status_dir(), bc.targets(cfg),
                   cfg["limits"]["max_replier_set"])
    pid = d / "state" / "jetstream.pid"
    pid.write_text(str(os.getpid()))
    deadline = time.time() + args.hours * 3600 if args.hours else None
    print(f"bsky_recorder start {bc.now_iso()} targets={len(rec.targets)} repliers={len(rec.repliers)} "
          f"resume={'yes' if rec.cursor else 'no'}", flush=True)
    loop = asyncio.new_event_loop()
    task = loop.create_task(run(rec, cfg["collect"]["jetstream_hosts"], cfg["collect"]["wanted_collections"],
                                cfg["collect"]["user_agent"], deadline))
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, task.cancel)
        except NotImplementedError:   # Windows (moved to the PC Nov 26 2026): Ctrl-C still stops it via KeyboardInterrupt
            pass
    how = "done: time limit reached"
    try:
        loop.run_until_complete(task)
    except asyncio.CancelledError:
        how = "stopped by signal"
    finally:
        rec.save_cursor()
        rec.write_status()
        rec.close()
        pid.unlink(missing_ok=True)
        print(f"bsky_recorder end {bc.now_iso()} ({how})", flush=True)


if __name__ == "__main__":
    main()
