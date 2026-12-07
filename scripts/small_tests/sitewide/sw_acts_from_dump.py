"""Slim acts converter for Edison sitewide (Dec 6 2026): one Arctic Shift monthly comments dump (RC_YYYY-MM.zst) ->
acts/YYYY-MM-DD.npz.zst day files that sw_run.py reads, without the keyword study's terms file (kwwaves.py needs it).

  python -I sw_acts_from_dump.py RC_YYYY-MM.zst OUTDIR YYYY-MM

Columns (same names, types, hashing and sort as kwwaves.py's acts tables, so sw_run.py treats them alike):
  t  u4 created_utc
  a  u8 author hash = blake2b-64(author, key = study salt), exactly kwwaves.py / firstseen.py; 0 for "[...]" names
        and AutoModerator
  s  u8 subreddit key = wvcommon.sub_hash (unsalted, lower case)
  th u8 thread = link_id's base-36 post id as an integer
  fl u2 only two of kwwaves.py's FLAGS bits: toplevel (2) and author_gone (4). No post rows (comments dump only), no
        removal bits, no tok column (sw_run.py uses none of them).
  rows sorted by (s, th, t); only rows created inside MONTH (UTC) are kept.
Salt: env KW_SALT, 64 hex (the study salt; the runner reads it from the server into memory). Never written, printed
or logged; manifest.json carries kwwaves.py's salt_check instead.

Half-run protection: the pass writes compressed row chunks to OUTDIR/_tmp/<day>.zst and marks the end with
OUTDIR/_tmp/PASS_DONE. A rerun without that mark wipes _tmp and redoes the pass; with it, only days not yet written
are finished. A day file is written to a temporary name and renamed, then its chunk file is deleted.
Disk guard: the pass stops (exit 3) if the disk holding OUTDIR drops below MIN_FREE_GB.
Status: OUTDIR/STATUS.txt (stage, done/total, ETA), OUTDIR/run.log. Output counts only (rows per day, lines skipped).
"""
import concurrent.futures as cf
import hashlib
import io
import json
import multiprocessing as mp
import os
import shutil
import sys
import time

import numpy as np
import orjson
import zstandard

HERE = os.path.dirname(os.path.abspath(__file__))
WAVES = os.path.join(os.path.dirname(HERE), "..", "kwstudy", "waves")
sys.path.insert(0, os.path.abspath(WAVES))
import wvcommon as W  # noqa: E402

VERSION = "sw_acts_from_dump v1 (Dec 6 2026)"
ROW = np.dtype([("t", "<u4"), ("a", "<u8"), ("s", "<u8"), ("th", "<u8"), ("fl", "<u2")])
FL_TOPLEVEL, FL_AUTHOR_GONE = 2, 4          # kwwaves.py FLAGS["toplevel"], FLAGS["author_gone"]
SKIP_AUTHORS = ("AutoModerator",)           # as wave_constants.SKIP_AUTHORS, plus every name starting "["
BLOCK = 32 << 20                            # engineering: bytes of decompressed text per work unit
FLUSH_ROWS = 2_000_000                      # engineering: rows buffered per day before a compressed chunk is written
MIN_FREE_GB = 2.0
DAY = 86400
G = {}


def salt_bytes():
    s = os.environ.get("KW_SALT", "")
    try:
        b = bytes.fromhex(s)
    except ValueError:
        b = b""
    if len(b) != 32:
        raise SystemExit("KW_SALT missing or not 64 hex chars (value not shown)")
    return b


def salt_check(salt):
    return hashlib.blake2b(b"kwstudy-firstseen-salt-check", key=salt, digest_size=8).hexdigest()


def blocks(src):
    """Whole lines, about BLOCK bytes at a time, from a .zst dump (Arctic Shift needs the long window)."""
    with open(src, "rb") as fh:
        rd = zstandard.ZstdDecompressor(max_window_size=1 << 31).stream_reader(fh)
        rest = b""
        while True:
            chunk = rd.read(BLOCK)
            if not chunk:
                break
            buf = rest + chunk
            cut = buf.rfind(b"\n")
            if cut < 0:
                rest = buf
                continue
            yield buf[:cut + 1], fh.tell()
            rest = buf[cut + 1:]
        if rest.strip():
            yield rest, fh.tell()


def init_worker(salt, m0, m1):
    G.update(salt=salt, m0=m0, m1=m1)


def w_block(block):
    salt, m0, m1 = G["salt"], G["m0"], G["m1"]
    bl = hashlib.blake2b
    ah, sh = {}, {}
    rows = []
    bad = out = nothread = nosub = 0
    for line in block.split(b"\n"):
        if not line:
            continue
        try:
            d = orjson.loads(line)
            t = int(float(d.get("created_utc")))
        except Exception:
            bad += 1
            continue
        if t < m0 or t >= m1:
            out += 1
            continue
        sr = d.get("subreddit")
        if not sr or not isinstance(sr, str):
            nosub += 1
            continue
        lk = d.get("link_id") or ""
        try:
            th = int(lk[3:], 36) if isinstance(lk, str) and lk.startswith("t3_") else 0
        except ValueError:
            th = 0
        if not th:
            nothread += 1
            continue
        au = d.get("author")
        fl = 0
        if not au or not isinstance(au, str) or au.startswith("[") or au in SKIP_AUTHORS:
            a = 0
            if not au or not isinstance(au, str) or au.startswith("["):
                fl |= FL_AUTHOR_GONE
        else:
            a = ah.get(au)
            if a is None:
                a = ah[au] = int.from_bytes(bl(au.encode("utf-8"), key=salt, digest_size=8).digest(), "big")
        s = sh.get(sr)
        if s is None:
            s = sh[sr] = W.sub_hash(sr)
        pid = d.get("parent_id")
        if isinstance(pid, str) and pid.startswith("t3_"):
            fl |= FL_TOPLEVEL
        rows.append((t, a, s, th, fl))
    return np.array(rows, dtype=ROW), dict(bad=bad, out_of_month=out, no_thread=nothread, no_sub=nosub)


class Status:
    def __init__(self, out, month):
        self.out, self.month, self.t0 = out, month, time.time()

    def log(self, msg):
        line = f"{time.strftime('%H:%M:%S')} [{int((time.time() - self.t0) / 60)} min] {msg}"
        print(line, flush=True)
        with open(os.path.join(self.out, "run.log"), "a", encoding="utf-8") as fh:
            fh.write(line + "\n")

    def set(self, stage, done=None, total=None, **kw):
        eta = ""
        if done and total and done < total:
            el = time.time() - self.t0
            eta = f"ETA ~{(el / done * (total - done)) / 60:.0f} min"
        txt = (f"sw_acts_from_dump {self.month}  stage: {stage}\nupdated: {time.strftime('%Y-%m-%d %H:%M:%S')}"
               f"   pid: {os.getpid()}\n" + (f"progress: {done}/{total} {eta}\n" if total else "")
               + "".join(f"{k}: {v}\n" for k, v in kw.items())
               + "unit: comments; output aggregate counts only\n")
        p = os.path.join(self.out, "STATUS.txt")
        with open(p + ".tmp", "w", encoding="utf-8") as fh:
            fh.write(txt)
        os.replace(p + ".tmp", p)


def free_gb(path):
    return shutil.disk_usage(path).free / 1e9


def do_pass(src, out, month, m0, m1, salt, st):
    tmp = os.path.join(out, "_tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    size = os.path.getsize(src)
    buf, nbuf = {}, {}
    cnt = dict(lines_kept=0, bad=0, out_of_month=0, no_thread=0, no_sub=0)
    cctx = zstandard.ZstdCompressor(level=3)

    def flush(day):
        arr = np.concatenate(buf.pop(day))
        nbuf.pop(day)
        with open(os.path.join(tmp, f"{day}.zst"), "ab") as fh:
            fh.write(cctx.compress(arr.tobytes()))
        if free_gb(out) < MIN_FREE_GB:
            st.log(f"!!! disk below {MIN_FREE_GB} GB free; stopping")
            st.set("failed: disk full guard")
            sys.exit(3)

    nw = max(1, min(6, (os.cpu_count() or 4) - 2))
    st.log(f"pass start: {src} ({size / 1e9:.1f} GB), {nw} workers, month {month}")
    ctx = mp.get_context("spawn")
    with cf.ProcessPoolExecutor(nw, mp_context=ctx, initializer=init_worker, initargs=(salt, m0, m1)) as ex:
        pending, last = [], time.time()
        gen = blocks(src)
        done_bytes = 0

        def take(fut):
            arr, c = fut.result()
            for k, v in c.items():
                cnt[k] += v
            cnt["lines_kept"] += len(arr)
            if not len(arr):
                return
            days = arr["t"] // DAY
            for dd in np.unique(days):
                key = time.strftime("%Y-%m-%d", time.gmtime(int(dd) * DAY))
                part = arr[days == dd]
                buf.setdefault(key, []).append(part)
                nbuf[key] = nbuf.get(key, 0) + len(part)
                if nbuf[key] >= FLUSH_ROWS:
                    flush(key)

        for block, pos in gen:
            pending.append(ex.submit(w_block, block))
            done_bytes = pos
            while len(pending) >= nw * 2:
                take(pending.pop(0))
            if time.time() - last > 60:
                last = time.time()
                st.set("pass", int(done_bytes / 1e6), int(size / 1e6), rows_kept=cnt["lines_kept"],
                       free_disk_gb=f"{free_gb(out):.1f}")
                st.log(f"pass {done_bytes / size:.1%} of the compressed file, {cnt['lines_kept']:,} rows kept")
        for f in pending:
            take(f)
    for key in list(buf):
        flush(key)
    W_ = os.path.join(tmp, "PASS_DONE")
    with open(W_, "w") as fh:
        json.dump(cnt, fh)
    st.log(f"pass done: {json.dumps(cnt)}")
    return cnt


def finish(out, month, st):
    tmp = os.path.join(out, "_tmp")
    acts = os.path.join(out, "acts")
    os.makedirs(acts, exist_ok=True)
    days = sorted(f[:-4] for f in os.listdir(tmp) if f.endswith(".zst"))
    stamp = json.dumps({"converter": VERSION})
    per_day = {}
    for i, day in enumerate(days):
        st.set("finish", i, len(days))
        p = os.path.join(tmp, day + ".zst")
        with open(p, "rb") as fh:
            raw = zstandard.ZstdDecompressor().stream_reader(fh, read_across_frames=True).read()
        arr = np.frombuffer(raw, dtype=ROW)
        arr = arr[np.lexsort((arr["t"], arr["th"], arr["s"]))]
        bio = io.BytesIO()
        np.savez(bio, **{k: np.ascontiguousarray(arr[k]) for k in ROW.names}, _stamp=np.array(stamp))
        dest = os.path.join(acts, f"{day}.npz.zst")
        with open(dest + ".part", "wb") as fh:
            fh.write(zstandard.ZstdCompressor(level=6).compress(bio.getvalue()))
        os.replace(dest + ".part", dest)
        os.remove(p)
        per_day[day] = int(len(arr))
        st.log(f"day {day}: {len(arr):,} rows")
    # days written in an earlier (interrupted) finish keep their counts from the file itself
    for f in sorted(os.listdir(acts)):
        day = f[:10]
        if f.endswith(".npz.zst") and day not in per_day:
            per_day[day] = int(len(W.read_cols(os.path.join(acts, f))["t"]))
    return per_day


def main():
    src, out, month = sys.argv[1], sys.argv[2], sys.argv[3]
    os.makedirs(out, exist_ok=True)
    st = Status(out, month)
    m0, m1 = W.month_bounds(month)
    salt = salt_bytes()
    tmp = os.path.join(out, "_tmp")
    if os.path.exists(os.path.join(tmp, "PASS_DONE")):
        with open(os.path.join(tmp, "PASS_DONE")) as fh:
            cnt = json.load(fh)
        st.log("pass already done; finishing the remaining days")
    else:
        if os.path.isdir(os.path.join(out, "acts")):
            shutil.rmtree(os.path.join(out, "acts"))
        st.set("pass")
        cnt = do_pass(src, out, month, m0, m1, salt, st)
    per_day = finish(out, month, st)
    man = dict(what=f"Edison sitewide acts for {month}, comments only", converter=VERSION,
               code_sha256=hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest(),
               source=os.path.basename(src), source_bytes=os.path.getsize(src), salt_check=salt_check(salt),
               counts=cnt, rows_per_day=per_day, rows_total=sum(per_day.values()),
               finished=time.strftime("%Y-%m-%d %H:%M:%S"))
    with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(man, fh, indent=1)
    shutil.rmtree(tmp, ignore_errors=True)
    st.set("done", rows_total=man["rows_total"], days=len(per_day))
    st.log(f"done: {man['rows_total']:,} rows in {len(per_day)} day files")


if __name__ == "__main__":
    main()
