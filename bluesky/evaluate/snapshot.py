#!/usr/bin/env python3
"""A dated copy of the Phase 2 tables for scoring: the data as it stood at one instant, built in a scratch folder.

Written Nov 30 2026, before the test window ended. Used by score_all.py; nothing here computes a result.

Why: the live tables (processed/tables) hold everything recorded so far, the test window included. A development
run must never read a window row, and the scored run must read labels "as they stand 7 days after the window ends"
whatever day it is run. So every scorer reads a snapshot instead: build(src, dst, cfg, snap_us) writes the same five
tables under dst, from inputs chosen by date BEFORE they are opened wherever the files are dated:

  Jetstream hours   processed/staging/jetstream/<hour>/ is one folder per recorded hour (filed by event time). Only
                    hours that ended at or before snap_us are linked into the snapshot; later hours are never opened.
                    These files carry all recorded activity: replies, likes, follows, blocks, deletes, account events.
  histories         raw/histories/<aa>/<did>.done.json says when a listRecords pull was fetched. Only pulls fetched
                    before snap_us are linked and staged (normalize's own stage_histories). A pull ends at its fetch
                    time, so it holds nothing later. Pulls fetched later are never opened.
  threads           raw/threads/index.jsonl says when each getPostThread file was last fetched. Only files last
                    fetched before snap_us are staged (normalize's own stage_threads).
Three inputs are not filed by date and are filtered row by row as they are parsed, before anything is counted:
  PLC operations    raw/plc/<aa>/<did>.json (one audit log per account): operations created at or after snap_us,
                    and operations without a time, are dropped.
  labels            raw/labels/<labeler>/labels.jsonl.gz: an event is kept when its cts is before snap_us, its
                    subject is an account (a DID, not a post) and that account is in the snapshot's own tables. The
                    newest kept event per (labeler, subject, value) wins, exactly as normalize does it, so the table
                    is the label state AT snap_us: a removal or re-label made after snap_us cannot hide a label that
                    stood at snap_us. (The live table keeps the newest event of all time; see score_window.py.)
  pull ledger       state/history_daily/pulls.jsonl: lines dated before snap_us (prediction 8's fetch attempts).
Profiles are left out: no scorer reads a handle, a display name or a profile count.

The tables are built by normalize's own build_tables (bluesky/normalize/to_parquet.py), unchanged: same SQL, same
duplicate and delete rules. Deletes: with deletes_through_now (the scored run) the delete and account events of the
hours after snap_us are linked too, so a record deleted after the cutoff is still dropped (spec section 3, "honor
firehose delete events"); a development run links nothing after snap_us.

Files are hard-linked (copied when a link is not possible); nothing under src is opened for writing, and dst must
be outside src. The snapshot is private (it holds DIDs and text): score_all.py removes it when the run ends.
"""
import datetime as dt
import gzip
import json
import os
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "collect"))
sys.path.insert(0, str(HERE.parent / "normalize"))
import bsky_common as bc  # noqa: E402
import to_parquet as tp  # noqa: E402

HOUR_US = 3_600_000_000
JET_TABLES = ("posts", "interactions", "deletes", "account_events")
LABELERS = ("bluesky_mod", "skywatch")


def hour_us(name):
    """'2026-11-27T05' -> microseconds, or None for a folder that is not an hour."""
    try:
        return bc.iso_to_us(name + ":00:00+00:00")
    except ValueError:
        return None


def link(a, b):
    b.parent.mkdir(parents=True, exist_ok=True)
    if b.exists():
        b.unlink()
    try:
        os.link(a, b)
    except OSError:
        shutil.copy2(a, b)


def _inside(child, parent):
    try:
        Path(child).resolve().relative_to(Path(parent).resolve())
        return True
    except ValueError:
        return False


# ---------------------------------------------------------------- choosing inputs by date (nothing is opened here)
def jetstream_hours(src, snap_us, deletes_through_now=False):
    """[(hour folder, tables to link)] and the raw hours before snap_us that normalize has not staged yet."""
    staged = Path(src) / "processed" / "staging" / "jetstream"
    out = []
    for d in sorted(x for x in staged.iterdir() if x.is_dir()) if staged.is_dir() else []:
        h = hour_us(d.name)
        if h is None:
            continue
        if h + HOUR_US <= snap_us:
            out.append((d, JET_TABLES))
        elif deletes_through_now:
            out.append((d, ("deletes", "account_events")))
    have = {d.name for d, t in out if t == JET_TABLES}
    raw = Path(src) / "raw" / "jetstream"
    missing = []
    for p in sorted(raw.glob("20*.jsonl.gz")) if raw.is_dir() else []:
        name = p.name[:-len(".jsonl.gz")]
        h = hour_us(name)
        if h is not None and h + HOUR_US <= snap_us and name not in have:
            missing.append(name)
    return out, missing


def fetched_us(meta):
    """When a history pull was made: its 'fetched' time, else its anchor. None if neither is usable."""
    try:
        return bc.iso_to_us(meta["fetched"])
    except (KeyError, TypeError, ValueError):
        a = meta.get("anchor_us") if isinstance(meta, dict) else None
        return a if isinstance(a, int) else None


def history_pulls(src, snap_us):
    """{bucket: [done.json paths]} for the pulls fetched before snap_us, and how many were left out."""
    root = Path(src) / "raw" / "histories"
    keep, later = {}, 0
    for p in sorted(root.glob("*/*.done.json")) if root.is_dir() else []:
        t = fetched_us(bc.load_json(p, {}))
        if t is not None and t < snap_us:
            keep.setdefault(p.parent.name, []).append(p)
        else:
            later += 1
    return keep, later


def thread_files(src, snap_us):
    """{target folder: [thread files]} last fetched before snap_us (from the fetch index), and how many were left out."""
    root = Path(src) / "raw" / "threads"
    last = {}
    try:
        with open(root / "index.jsonl", encoding="utf-8") as f:
            for line in f:
                try:
                    j = json.loads(line)
                    t = bc.iso_to_us(j["fetched"])
                except (ValueError, KeyError, TypeError):
                    continue
                did, rkey = bc.did_of(j.get("uri")), str(j.get("uri", "")).rsplit("/", 1)[-1]
                if did:
                    k = (did.replace(":", "_"), rkey)
                    last[k] = max(last.get(k, 0), t)
    except OSError:
        pass
    keep, later = {}, 0
    for d in sorted(x for x in root.iterdir() if x.is_dir()) if root.is_dir() else []:
        for p in sorted(d.glob("*.json.gz")):
            t = last.get((d.name, p.name[:-len(".json.gz")]))
            if t is not None and t < snap_us:
                keep.setdefault(d.name, []).append(p)
            else:
                later += 1                       # fetched later, or not in the index: its date is unknown
    return keep, later


# ---------------------------------------------------------------- inputs filtered row by row
def plc_before(src, snap_us):
    rows = tp.plc_rows(Path(src) / "raw")
    kept = [r for r in rows if r["created_us"] is not None and r["created_us"] < snap_us]
    return kept, len(rows) - len(kept)


def labels_at(src, snap_us, dids):
    """The label state at snap_us for the accounts in dids: one row per (labeler, subject, value), newest event."""
    newest, n = {}, {"events_read": 0, "events_kept": 0}
    root = Path(src) / "raw" / "labels"
    for p in sorted(root.glob("*/labels.jsonl.gz")) if root.is_dir() else []:
        try:
            with gzip.open(p, "rt", encoding="utf-8") as f:
                for line in f:
                    n["events_read"] += 1
                    try:
                        r = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    uri = r.get("uri")
                    if not isinstance(uri, str) or not uri.startswith("did:") or uri not in dids:
                        continue
                    cts = tp._ts(r.get("cts"))
                    if cts is None or cts >= snap_us:
                        continue
                    n["events_kept"] += 1
                    seq = r.get("seq")
                    key = (r.get("src"), uri, r.get("val"))
                    rank = (cts, seq if isinstance(seq, int) else -1)   # normalize: cts DESC, then seq DESC
                    if key not in newest or rank > newest[key][0]:
                        newest[key] = (rank, bool(r.get("neg")), tp._ts(r.get("exp")))
        except (EOFError, OSError):
            n["truncated_files"] = n.get("truncated_files", 0) + 1
    rows = [{"src": k[0], "uri_or_did": k[1], "val": k[2], "neg": v[1], "cts_us": v[0][0], "exp_us": v[2]}
            for k, v in sorted(newest.items(), key=lambda kv: tuple(str(x) for x in kv[0]))]
    return rows, n


def write_labels(dst, rows):
    import duckdb
    import pyarrow as pa
    out = Path(dst) / "processed" / "tables" / "labels.parquet"
    tmp = out.with_name("labels.parquet.tmp")
    con = duckdb.connect()
    con.execute("SET TimeZone = 'UTC'")
    con.register("lab", pa.Table.from_pylist(rows, schema=pa.schema(
        [("src", pa.string()), ("uri_or_did", pa.string()), ("val", pa.string()), ("neg", pa.bool_()),
         ("cts_us", pa.int64()), ("exp_us", pa.int64())])))
    con.execute(f"COPY (SELECT src, uri_or_did, val, neg, {tp._ts_cols(['cts_us', 'exp_us'])} FROM lab "
                f"ORDER BY src, uri_or_did, val) TO '{tmp.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    con.close()
    os.replace(tmp, out)


def ledger_before(src, dst, snap_us):
    a = Path(src) / "state" / "history_daily" / "pulls.jsonl"
    b = Path(dst) / "state" / "history_daily" / "pulls.jsonl"
    b.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with open(b, "w", encoding="utf-8", newline="\n") as out:
        if a.exists():
            with open(a, encoding="utf-8") as f:
                for line in f:
                    try:
                        if bc.iso_to_us(json.loads(line)["at"]) < snap_us:
                            out.write(line if line.endswith("\n") else line + "\n")
                            n += 1
                    except (ValueError, KeyError, TypeError):
                        continue
    return n


def replay_saved(src):
    """{labeler: when its replay was last saved (us) or None}: the label state is only known up to that time."""
    out = {}
    for name in LABELERS:
        try:
            out[name] = bc.iso_to_us(bc.load_json(Path(src) / "raw" / "labels" / name / "cursor.json", {})["saved"])
        except (KeyError, TypeError, ValueError):
            out[name] = None
    return out


# ---------------------------------------------------------------- the snapshot
def build(src, dst, cfg, snap_us, deletes_through_now=False, log=print):
    """Write the tables as they stood at snap_us under dst. Returns the manifest (counts only)."""
    src, dst = Path(src), Path(dst)
    if _inside(dst, src) or _inside(src, dst):
        raise ValueError("the snapshot folder must be outside the data folder")
    if dst.exists():
        clear(dst)
    hours, missing = jetstream_hours(src, snap_us, deletes_through_now)
    if missing:
        raise RuntimeError(f"{len(missing)} recorded hours before the snapshot time are not staged yet "
                           f"(first {missing[0]}): run bluesky/normalize/to_parquet.py first")
    man = {"snapshot": _iso(snap_us), "snapshot_us": int(snap_us), "deletes_through_now": bool(deletes_through_now),
           "built": bc.now_iso(),
           "jetstream_hours": sum(1 for _, t in hours if t == JET_TABLES),
           "jetstream_hours_deletes_only": sum(1 for _, t in hours if t != JET_TABLES)}
    stg = dst / "processed" / "staging"
    for d, tables in hours:
        for t in tables:
            if (d / f"{t}.parquet").exists():
                link(d / f"{t}.parquet", stg / "jetstream" / d.name / f"{t}.parquet")
    pulls, later = history_pulls(src, snap_us)
    man["history_pulls"], man["history_pulls_after_snapshot"] = sum(len(v) for v in pulls.values()), later
    counts = {}
    for bucket, metas in pulls.items():
        files = []
        for m in metas:
            link(m, dst / "raw" / "histories" / bucket / m.name)
            rec = m.with_name(m.name[:-len(".done.json")] + ".jsonl.gz")
            if rec.exists():
                link(rec, dst / "raw" / "histories" / bucket / rec.name)
                files.append(dst / "raw" / "histories" / bucket / rec.name)
        if files:
            c = tp.stage_histories(files, stg / "histories" / bucket)
            counts["history_posts"] = counts.get("history_posts", 0) + c.get("posts", 0)
    threads, later = thread_files(src, snap_us)
    man["thread_files"], man["thread_files_after_snapshot"] = sum(len(v) for v in threads.values()), later
    for folder, files in threads.items():
        c = tp.stage_threads(files, stg / "threads" / folder)
        counts["thread_posts"] = counts.get("thread_posts", 0) + c.get("posts", 0)
    man.update(counts)
    plc, dropped = plc_before(src, snap_us)
    man["plc_operations"], man["plc_operations_after_snapshot"] = len(plc), dropped
    saved = {"plc_rows": tp.plc_rows, "label_rows": tp.label_rows, "profiles_rows": tp.profiles_rows}
    tp.plc_rows, tp.label_rows, tp.profiles_rows = (lambda raw: plc), (lambda raw: []), (lambda raw: [])
    try:
        man["tables"] = tp.build_tables(dst, cfg, log=log)
    finally:
        tp.plc_rows, tp.label_rows, tp.profiles_rows = saved["plc_rows"], saved["label_rows"], saved["profiles_rows"]
    import duckdb
    con = duckdb.connect()
    acc = (dst / "processed" / "tables" / "accounts.parquet").as_posix()
    dids = {r[0] for r in con.execute(f"SELECT did FROM read_parquet('{acc}')").fetchall()}
    con.close()
    rows, n = labels_at(src, snap_us, dids)
    del dids
    write_labels(dst, rows)
    man["labels"] = {**n, "rows": len(rows)}
    man["tables"]["labels"] = len(rows)
    man["ledger_lines"] = ledger_before(src, dst, snap_us)
    man["label_replay_saved"] = {k: (_iso(v) if v else None) for k, v in replay_saved(src).items()}
    for rel in ((cfg.get("calibration") or {}).get("extra_known_bad"), "ref/domain_pc1.csv"):
        for base in (src, src.parent):
            if rel and (base / rel).is_file():
                link(base / rel, dst / rel)
                break
    man["newest_row"] = check(dst, snap_us, deletes_through_now)
    bc.atomic_json(dst / "snapshot.json", man)
    return man


def check(dst, snap_us, deletes_through_now=False):
    """Refuse a snapshot that holds a recorded row at or after snap_us. Returns the newest times found (ISO)."""
    import duckdb
    con = duckdb.connect()
    con.execute("SET TimeZone = 'UTC'")
    t = Path(dst) / "processed" / "tables"
    newest = {
        "interactions": con.execute(f"SELECT max(time_us) FROM read_parquet('{(t / 'interactions.parquet').as_posix()}')").fetchone()[0],
        "labels": con.execute(f"SELECT max(epoch_us(cts)) FROM read_parquet('{(t / 'labels.parquet').as_posix()}')").fetchone()[0],
        "plc_ops": con.execute(f"SELECT max(epoch_us(created_at)) FROM read_parquet('{(t / 'plc_ops.parquet').as_posix()}')").fetchone()[0]}
    stg = sorted(str(p) for p in (Path(dst) / "processed" / "staging" / "jetstream").glob("*/posts.parquet"))
    newest["jetstream_posts"] = con.execute("SELECT max(time_us) FROM read_parquet(?)", [stg]).fetchone()[0] if stg else None
    con.close()
    bad = {k: _iso(v) for k, v in newest.items() if v is not None and v >= snap_us}
    if bad:
        raise RuntimeError(f"the snapshot holds rows at or after {_iso(snap_us)}: {bad}")
    return {k: (_iso(v) if v is not None else None) for k, v in newest.items()}


def clear(dst):
    """Remove a snapshot's private data (tables, staging, linked raw files). Only ever a folder that has no
    recorder state of its own: a live data folder is refused."""
    dst = Path(dst)
    if (dst / "raw" / "jetstream").exists() or (dst / "state" / "cursor.json").exists():
        raise ValueError(f"{dst} looks like a live data folder, not a snapshot: not removed")
    for name in ("processed", "raw", "state", "known_bad", "ref"):
        if (dst / name).exists():
            shutil.rmtree(dst / name)
    if (dst / "snapshot.json").exists():
        (dst / "snapshot.json").unlink()


def _iso(us):
    return dt.datetime.fromtimestamp(us / 1e6, dt.timezone.utc).isoformat(timespec="seconds")
