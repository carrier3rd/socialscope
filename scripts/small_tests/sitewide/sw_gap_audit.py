"""Edison sitewide dump gap audit (design section 19A item 5, Dec 8 2026; Gaffney & Matias 2018 found about 1% of
comments missing per month in the 2016-17 Pushshift corpus). Runs on a raw monthly comments file (RC_YYYY-MM.zst,
ndjson, zstandard with a long window) before the file is deleted. Context for a scoring run, not a test: nothing is
dropped from any run because of it.

  python -I sw_gap_audit.py RC_YYYY-MM.zst WORK_DIR OUT_JSON YYYY-MM

Reads only two fields of each line, "id" (base 36; Reddit gives comment IDs out in rising order) and "created_utc".
Each line is parsed with orjson and only those two keys are accessed: the author field is never accessed, kept or
written. Per clock hour (UTC, by created_utc) of the month:
  present     comments in the file (a repeated ID counts once; repeats are reported)
  id_min/max  lowest and highest ID
  missing     IDs absent between consecutive present in-month IDs, in ID order, each gap assigned to the hour of the
              lower ID
Comments created outside the month are counted and left out of the table and of the gap sequence.
An hour is a flagged outage if (constants V31_GAP_*, exact in fractions, strict):
  missing / (present + missing) > max(0.05, 3 x the month's median hourly missing share), or
  present < 0.5 x the median present count of the same UTC hour of week in the month (Monday 00:00 = 0).
Reports the share of the month's comments in flagged hours (forecast U5), every hour and every flagged hour, the
month's missing-ID share and the ten largest gaps (ties to the lower ID). Interpretation notes: design section 19A, "Implementation notes
(v3.1)".

Memory: one uint16 per ID in the ID range (hour + 1, 0 = absent), held in 2**24-ID chunks that exist only where IDs
do: about 32 MB per 16.8 million IDs, so about 0.8 GB for a month of ~400 million IDs. No sort of all IDs is needed.
Half-run protection: WORK_DIR/state.json plus a checkpoint folder of chunk files, written every CKPT_BYTES of
decompressed text; a rerun skips the bytes already counted and continues. When the pass is done the state says so
and a rerun only redoes the (fast) summary. Progress: STATUS.txt next to OUT_JSON (stage, compressed bytes read of
total, ETA). OUT_JSON: aggregate numbers only (counts and comment IDs per hour; no author, subreddit or text).
"""
import concurrent.futures as cf
import json
import multiprocessing as mp
import os
import shutil
import sys
import time
from fractions import Fraction

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from swcommon import load_constants, check_month, month_bounds, save_json, Refused  # noqa: E402

BLOCK = 32 << 20            # engineering: decompressed bytes per work unit
CHUNK_BITS = 24             # engineering: IDs per chunk = 2**24 (32 MB of uint16)
CKPT_BYTES = 32 << 30       # engineering: decompressed bytes between checkpoints
POOL_MIN_BYTES = 64 << 20   # engineering: smaller files are parsed in this process
TOP_GAPS = 10
G = {}


class _Stop(Exception):
    """Raised by the tests' stop hook after a checkpoint (simulates a killed run)."""


# ---------------------------------------------------------------- parsing (worker side)
def parse_block(block):
    """ndjson block -> (ids int64, created_utc int64, bad lines). Only "id" and "created_utc" are accessed."""
    import orjson
    ids, ts = [], []
    bad = 0
    for line in block.split(b"\n"):
        if not line.strip():
            continue
        try:
            d = orjson.loads(line)
            i = d["id"]
            c = d["created_utc"]
            if not (isinstance(i, str) and i.isascii() and i.isalnum()):
                raise ValueError("id")
            t = c if (isinstance(c, int) and not isinstance(c, bool)) else int(float(c))
            v = int(i, 36)
        except Exception:
            bad += 1
            continue
        ids.append(v)
        ts.append(t)
    return np.array(ids, np.int64), np.array(ts, np.int64), bad


def _init_worker():
    pass


# ---------------------------------------------------------------- ID table
class IdTable:
    """uint16 per ID (hour index + 1; 0 = absent) in chunks of 2**CHUNK_BITS IDs. The first row seen for an ID wins;
    later rows with the same ID are counted in dups."""

    def __init__(self):
        self.chunks = {}
        self.dups = 0

    def add(self, ids, codes):
        if ids.size == 0:
            return
        key = ids >> CHUNK_BITS
        o = np.argsort(key, kind="stable")
        ids, codes, key = ids[o], codes[o], key[o]
        uk, starts = np.unique(key, return_index=True)
        ends = np.append(starts[1:], ids.size)
        mask = (1 << CHUNK_BITS) - 1
        for k, a, b in zip(uk.tolist(), starts.tolist(), ends.tolist()):
            arr = self.chunks.get(k)
            if arr is None:
                arr = self.chunks[k] = np.zeros(1 << CHUNK_BITS, np.uint16)
            pos = ids[a:b] & mask
            upos, first = np.unique(pos, return_index=True)
            self.dups += (b - a) - upos.size
            new = arr[upos] == 0
            self.dups += int((~new).sum())
            arr[upos[new]] = codes[a:b][first[new]]

    def save(self, folder):
        os.makedirs(folder, exist_ok=True)
        for k, arr in self.chunks.items():
            np.save(os.path.join(folder, f"c{k}.npy"), arr)

    @classmethod
    def load(cls, folder, keys, dups):
        t = cls()
        for k in keys:
            t.chunks[int(k)] = np.load(os.path.join(folder, f"c{k}.npy"))
        t.dups = dups
        return t


# ---------------------------------------------------------------- stream
def stream(src, skip, block):
    """Whole lines of the decompressed file, about `block` bytes at a time, after skipping `skip` decompressed bytes
    (a line boundary saved by an earlier run). -> (lines, decompressed offset after them, compressed bytes read)."""
    import zstandard
    with open(src, "rb") as fh:
        rd = zstandard.ZstdDecompressor(max_window_size=1 << 31).stream_reader(fh)
        left = skip
        while left > 0:
            x = rd.read(min(left, block))
            if not x:
                raise Refused("the file is shorter than the saved state: not the same file")
            left -= len(x)
        rest = b""
        off = skip
        while True:
            chunk = rd.read(block)
            if not chunk:
                break
            buf = rest + chunk
            cut = buf.rfind(b"\n")
            if cut < 0:
                rest = buf
                continue
            off += cut + 1
            yield buf[:cut + 1], off, fh.tell()
            rest = buf[cut + 1:]
        if rest.strip():
            off += len(rest)
            yield rest, off, fh.tell()


# ---------------------------------------------------------------- status
class Status:
    def __init__(self, path, month, size):
        self.path, self.month, self.size, self.t0 = path, month, size, time.time()
        self.pos0 = None

    def set(self, stage, pos=None, **kw):
        line = ""
        if pos is not None and self.size:
            if self.pos0 is None:
                self.pos0 = (pos, time.time())
            p0, t0 = self.pos0
            eta = ""
            if pos > p0 and pos < self.size:
                eta = f" ETA ~{(time.time() - t0) / (pos - p0) * (self.size - pos) / 60:.0f} min"
            line = f"progress: {pos / 1e9:.2f} / {self.size / 1e9:.2f} GB compressed ({pos / self.size:.1%}){eta}\n"
        txt = (f"sw_gap_audit {self.month}  stage: {stage}\nupdated: {time.strftime('%Y-%m-%d %H:%M:%S')}"
               f"   pid: {os.getpid()}   elapsed: {time.time() - self.t0:.0f}s\n" + line
               + "".join(f"{k}: {v}\n" for k, v in kw.items())
               + "unit: comments; reads id and created_utc only; output aggregate counts only\n")
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        with open(self.path + ".tmp", "w", encoding="utf-8") as fh:
            fh.write(txt)
        os.replace(self.path + ".tmp", self.path)


# ---------------------------------------------------------------- pass with checkpoints
def _save_ckpt(work, state, table):
    n = state.get("ckpt_n", 0) + 1
    name = f"ckpt_{n:04d}"
    d = os.path.join(work, name)
    shutil.rmtree(d, ignore_errors=True)
    table.save(d)
    state.update(ckpt_n=n, dir=name, chunks=sorted(table.chunks), dups=table.dups)
    p = os.path.join(work, "state.json")
    with open(p + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(state, fh)
    os.replace(p + ".tmp", p)
    for f in os.listdir(work):
        if f.startswith("ckpt_") and f != name:
            shutil.rmtree(os.path.join(work, f), ignore_errors=True)


def _load_state(work, src, month, size):
    p = os.path.join(work, "state.json")
    if os.path.exists(p):
        with open(p, encoding="utf-8") as fh:
            s = json.load(fh)
        if (s.get("src_name"), s.get("src_bytes"), s.get("month")) == (os.path.basename(src), size, month):
            return s, IdTable.load(os.path.join(work, s["dir"]), s["chunks"], s["dups"])
    for f in os.listdir(work):                    # no usable state: start clean
        if f.startswith("ckpt_") or f.startswith("state.json"):
            q = os.path.join(work, f)
            shutil.rmtree(q, ignore_errors=True) if os.path.isdir(q) else os.remove(q)
    s = {"src_name": os.path.basename(src), "src_bytes": size, "month": month, "consumed": 0, "lines": 0,
         "bad_lines": 0, "outside_month": 0, "in_month_rows": 0, "done": False}
    return s, IdTable()


def run_pass(src, work, month, m0, m1, st, workers=None, block=BLOCK, ckpt=CKPT_BYTES, _stop_after=None):
    size = os.path.getsize(src)
    state, table = _load_state(work, src, month, size)
    if state["done"]:
        return state, table
    if workers is None:
        workers = 0 if size < POOL_MIN_BYTES else max(1, min(6, (os.cpu_count() or 4) - 2))
    last_ckpt = state["consumed"]
    saved = [0]
    last_st = [0.0]

    def take(res, off, cpos):
        nonlocal last_ckpt
        ids, ts, bad = res
        state["lines"] += int(ids.size) + bad
        state["bad_lines"] += bad
        m = (ts >= m0) & (ts < m1)
        state["outside_month"] += int((~m).sum())
        state["in_month_rows"] += int(m.sum())
        table.add(ids[m], ((ts[m] - m0) // 3600 + 1).astype(np.uint16))
        state["consumed"] = off
        if off - last_ckpt >= ckpt:
            _save_ckpt(work, state, table)
            last_ckpt = off
            saved[0] += 1
            if _stop_after is not None and saved[0] >= _stop_after:
                raise _Stop()
        if time.time() - last_st[0] > 60:
            last_st[0] = time.time()
            st.set("pass", cpos, lines=state["lines"], in_month=state["in_month_rows"], chunks=len(table.chunks))

    st.set("pass", 0, resumed_at_decompressed_bytes=state["consumed"])
    gen = stream(src, state["consumed"], block)
    if workers == 0:
        for blk, off, cpos in gen:
            take(parse_block(blk), off, cpos)
    else:
        ctx = mp.get_context("spawn")
        with cf.ProcessPoolExecutor(workers, mp_context=ctx, initializer=_init_worker) as ex:
            pending = []
            for blk, off, cpos in gen:
                pending.append((ex.submit(parse_block, blk), off, cpos))
                while len(pending) >= workers * 2:
                    f, o, c = pending.pop(0)
                    take(f.result(), o, c)
            for f, o, c in pending:
                take(f.result(), o, c)
    state["done"] = True
    _save_ckpt(work, state, table)
    return state, table


# ---------------------------------------------------------------- summary
def _median(vals):
    v = sorted(vals)
    if not v:
        return Fraction(0)
    n = len(v)
    return Fraction(v[n // 2]) if n % 2 else (Fraction(v[n // 2 - 1]) + Fraction(v[n // 2])) / 2


def hour_of_week(hour_epoch):
    """UTC hour of week for an epoch hour index (hours since 1970-01-01 00:00, a Thursday); Monday 00:00 = 0."""
    return ((hour_epoch // 24 + 3) % 7) * 24 + hour_epoch % 24


def summarize(C, table, m0, m1):
    n_h = (m1 - m0) // 3600
    present = np.zeros(n_h, np.int64)
    missing = np.zeros(n_h, np.int64)
    big = np.iinfo(np.int64).max
    idmin = np.full(n_h, big, np.int64)
    idmax = np.full(n_h, -1, np.int64)
    prev = None
    cand = []
    for k in sorted(table.chunks):
        arr = table.chunks[k]
        pos = np.flatnonzero(arr)
        if pos.size == 0:
            continue
        ids = (np.int64(k) << CHUNK_BITS) + pos.astype(np.int64)
        codes = arr[pos].astype(np.int64) - 1
        present += np.bincount(codes, minlength=n_h)
        np.minimum.at(idmin, codes, ids)
        np.maximum.at(idmax, codes, ids)
        if prev is not None:
            ids_e = np.concatenate([[prev[0]], ids])
            codes_e = np.concatenate([[prev[1]], codes])
        else:
            ids_e, codes_e = ids, codes
        gaps = np.diff(ids_e) - 1
        low = codes_e[:-1]
        if gaps.size:
            # exact: each hour's sum stays far below 2**53
            missing += np.rint(np.bincount(low, weights=gaps.astype(np.float64), minlength=n_h)).astype(np.int64)
            # the chunk's ten largest gaps, ties to the lower ID: merged below into the month's exact top ten
            j = np.lexsort((np.arange(gaps.size), -gaps))[:TOP_GAPS]
            cand += [(int(gaps[i]), int(ids_e[i]), int(low[i])) for i in j if gaps[i] > 0]
        prev = (int(ids[-1]), int(codes[-1]))
    floor = Fraction(str(C.V31_GAP_MISSING_FLOOR))
    mult = Fraction(str(C.V31_GAP_MEDIAN_MULT))
    ratio = Fraction(str(C.V31_GAP_HOUR_OF_WEEK_RATIO))
    tot = present + missing
    shares = [Fraction(int(missing[h]), int(tot[h])) if tot[h] else None for h in range(n_h)]
    med_share = _median([s for s in shares if s is not None])
    thr = max(floor, mult * med_share)
    h0 = m0 // 3600
    how = [hour_of_week(h0 + h) for h in range(n_h)]
    by_how = {}
    for h in range(n_h):
        by_how.setdefault(how[h], []).append(int(present[h]))
    med_how = {k: _median(v) for k, v in by_how.items()}
    hours, flagged = [], []
    for h in range(n_h):
        fm = shares[h] is not None and shares[h] > thr
        fc = int(present[h]) < ratio * med_how[how[h]]
        row = {"hour_start_utc": m0 + 3600 * h, "present": int(present[h]),
               "id_min": int(idmin[h]) if present[h] else None, "id_max": int(idmax[h]) if present[h] else None,
               "missing": int(missing[h]), "missing_share": None if shares[h] is None else round(float(shares[h]), 6),
               "hour_of_week": how[h], "same_hour_of_week_median_present": float(med_how[how[h]]),
               "flag_missing_share": bool(fm), "flag_low_count": bool(fc), "flagged": bool(fm or fc)}
        hours.append(row)
        if fm or fc:
            flagged.append({k: row[k] for k in ("hour_start_utc", "present", "missing", "missing_share",
                                                "same_hour_of_week_median_present", "flag_missing_share",
                                                "flag_low_count")})
    n_present = int(present.sum())
    n_missing = int(missing.sum())
    in_flag = int(sum(r["present"] for r in hours if r["flagged"]))
    u5 = Fraction(in_flag, n_present) if n_present else None
    ov = Fraction(n_missing, n_present + n_missing) if n_present + n_missing else None
    cand.sort(key=lambda x: (-x[0], x[1]))           # largest first, ties to the lower ID
    return {"hours_in_month": n_h, "comments_present": n_present, "missing_ids": n_missing,
            "missing_share_overall": None if ov is None else round(float(ov), 6),
            "median_hourly_missing_share": round(float(med_share), 6),
            "missing_share_threshold": round(float(thr), 6),
            "flagged_hour_count": len(flagged), "comments_in_flagged_hours": in_flag,
            "U5_share_of_comments_in_flagged_hours": None if u5 is None else round(float(u5), 6),
            "U5_share_exact": None if u5 is None else f"{u5.numerator}/{u5.denominator}",
            "largest_gaps": [{"size": s, "after_id": i, "hour_start_utc": m0 + 3600 * c} for s, i, c in cand[:TOP_GAPS]],
            "flagged_hours": flagged, "hours": hours}


# ---------------------------------------------------------------- main
def audit(src, work, out, month, workers=None, block=BLOCK, ckpt=CKPT_BYTES, _stop_after=None):
    C = load_constants()
    check_month(C, month)                         # refuses sealed and locked months; any other month is allowed
    m0, m1 = month_bounds(month)
    if not os.path.isfile(src):
        raise Refused(f"no such file: {src}")
    os.makedirs(work, exist_ok=True)
    size = os.path.getsize(src)
    st = Status(os.path.join(os.path.dirname(os.path.abspath(out)), "STATUS.txt"), month, size)
    t0 = time.time()
    state, table = run_pass(src, work, month, m0, m1, st, workers, block, ckpt, _stop_after)
    st.set("summary", size, chunks=len(table.chunks))
    s = summarize(C, table, m0, m1)
    res = {"what": "Edison sitewide dump gap audit (design section 19A item 5)", "unit": "comments",
           "month": month, "source_file": os.path.basename(src), "source_bytes": size,
           "fields_read": ["id", "created_utc"], "lines": state["lines"], "bad_lines": state["bad_lines"],
           "comments_outside_month": state["outside_month"], "in_month_rows": state["in_month_rows"],
           "repeated_ids": table.dups, "rules": {"missing_floor": C.V31_GAP_MISSING_FLOOR,
                                                 "median_mult": C.V31_GAP_MEDIAN_MULT,
                                                 "hour_of_week_ratio": C.V31_GAP_HOUR_OF_WEEK_RATIO},
           **s, "seconds": round(time.time() - t0, 1)}
    save_json(out, res, C)
    st.set("done", size, flagged_hours=s["flagged_hour_count"],
           share_in_flagged_hours=s["U5_share_of_comments_in_flagged_hours"])
    return res


def main(argv):
    if len(argv) != 4:
        sys.exit("usage: python -I sw_gap_audit.py RC_YYYY-MM.zst WORK_DIR OUT_JSON YYYY-MM")
    return audit(*argv)


if __name__ == "__main__":
    main(sys.argv[1:])
