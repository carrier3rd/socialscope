"""Wave attribution, server step 1 of 4 (design 9.6): stage the pod's acts table for the later steps. Dec 1 2026.

  python -I wv_stage.py PASS_DIR WORK_DIR MONTH

PASS_DIR = the pod pass output for MONTH (kwwaves.py: acts/, links/, threads/, manifest.json). Reads one day file at
a time (RAM: about 40 bytes x the busiest day's rows x 2.5, ~1.3 GB for May 2026) and writes to WORK_DIR:
  ab/bNN.bin      rows with a known author, split into 64 buckets by author hash (a >> 58, as the first-seen index):
                  t u4 | a u8 | s u8 | th u8 | fl u2 (packed, 30 bytes a row; temporary)
  tb/bNN.bin      per (thread, day) partial counts, 16 buckets by thread id (temporary)
  threads.npz.zst per thread with comments this month: th, s, comments, self-deleted, removed, first comment time
  names.npz.zst   per (thread, name): earliest time the name's search-visible token was written in the thread
                  (thread post or comment; this month's rows and last month's thread posts)
  stage.json      comments per sub (sub key -> count), sitewide comments per UTC hour, row counts, inputs' hashes
Every file carries the constants stamp; the pass's files must carry the same stamp or the step refuses.
"""
import json, os, sys, time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wvcommon as W  # noqa: E402

AB = np.dtype([("t", "<u4"), ("a", "<u8"), ("s", "<u8"), ("th", "<u8"), ("fl", "<u2")])
TB = np.dtype([("th", "<u8"), ("s", "<u8"), ("n", "<i8"), ("dele", "<i8"), ("rem", "<i8"), ("first", "<u4")])
NTB = 16


def selfdel_removed(C, fl):
    F = C.FLAGS
    rem = (fl & (F["body_removed"] | F["meta_removed"])) > 0
    dele = ((fl & (F["body_deleted"] | F["meta_deleted"] | F["deleted_later"])) > 0) & ~rem
    return dele, rem


def vis_mask(C):
    m = 0
    for i in range(len(C.NAMES)):
        m |= 1 << (4 * i + C.TOK_BITS["visible"])
    return m


def main(argv):
    if len(argv) != 3:
        sys.exit("usage: python -I wv_stage.py PASS_DIR WORK_DIR MONTH")
    src, work, month = argv
    C = W.load_constants()
    W.check_month(C, month)
    m0, m1 = W.month_bounds(month)
    man = W.load_json(os.path.join(src, "manifest.json"), C)
    if man.get("month") != month:
        raise W.Refused(f"pass manifest is for {man.get('month')}, not {month}")
    if not man["complete_kinds"].get("comments") or not man["complete_kinds"].get("posts"):
        raise W.Refused(f"pass is incomplete: {man['complete_kinds']}")
    t0 = time.time()
    os.makedirs(os.path.join(work, "ab"), exist_ok=True)
    os.makedirs(os.path.join(work, "tb"), exist_ok=True)
    for d in ("ab", "tb"):
        for f in os.listdir(os.path.join(work, d)):
            os.remove(os.path.join(work, d, f))
    F = C.FLAGS
    VIS = np.uint64(vis_mask(C))
    nh = (m1 - m0) // 3600
    hour_comments = np.zeros(nh, np.int64)
    sub_parts = []
    name_parts = []
    rows = 0
    days = sorted(f for f in os.listdir(os.path.join(src, "acts")) if f.endswith(".npz.zst"))
    for f in days:
        d = W.read_cols(os.path.join(src, "acts", f), C)
        n = len(d["t"]); rows += n
        is_c = (d["fl"] & F["post"]) == 0
        inm = (d["t"] >= m0) & (d["t"] < m1)
        h = (d["t"][is_c & inm].astype(np.int64) - m0) // 3600
        hour_comments += np.bincount(h, minlength=nh)
        u, c = np.unique(d["s"][is_c & inm], return_counts=True)
        sub_parts.append((u, c))
        vm = (d["tok"] & VIS) > 0
        if vm.any():
            name_parts.append((d["th"][vm], d["t"][vm], d["tok"][vm]))
        # author buckets
        ka = d["a"] != 0
        rec = np.empty(int(ka.sum()), AB)
        for k in ("t", "a", "s", "th", "fl"):
            rec[k] = d[k][ka]
        b = (rec["a"] >> np.uint64(58)).astype(np.int64)
        o = np.argsort(b, kind="stable"); rec, b = rec[o], b[o]
        cuts = np.flatnonzero(np.diff(b)) + 1
        for part in np.split(rec, cuts):
            if len(part):
                with open(os.path.join(work, "ab", f"b{int(part['a'][0] >> np.uint64(58)):02d}.bin"), "ab") as fh:
                    fh.write(part.tobytes())
        # thread partials (comments only)
        th = d["th"][is_c]; s = d["s"][is_c]; tt = d["t"][is_c]
        dele, rem = selfdel_removed(C, d["fl"][is_c])
        o = np.lexsort((tt, th))
        th, s, tt, dele, rem = th[o], s[o], tt[o], dele[o], rem[o]
        g = np.ones(len(th), bool); g[1:] = th[1:] != th[:-1]
        idx = np.flatnonzero(g)
        part = {"th": th[idx], "s": s[idx], "n": np.add.reduceat(np.ones(len(th), np.int64), idx) if len(th) else np.empty(0, np.int64),
                "dele": np.add.reduceat(dele.astype(np.int64), idx) if len(th) else np.empty(0, np.int64),
                "rem": np.add.reduceat(rem.astype(np.int64), idx) if len(th) else np.empty(0, np.int64),
                "first": tt[idx]}
        rec = np.empty(len(part["th"]), TB)
        for x in TB.names:
            rec[x] = part[x]
        tb = (rec["th"] % NTB).astype(np.int64)
        for k in range(NTB):
            m = tb == k
            if m.any():
                with open(os.path.join(work, "tb", f"b{k:02d}.bin"), "ab") as fh:
                    fh.write(rec[m].tobytes())
        del d, rec
    # every author bucket exists, empty or not: wv_outsiders.py refuses a work dir with a missing bucket (review
    # finding 5, Dec 2 2026: a rerun after a crash read deleted buckets as empty and wrote empty outputs)
    for k in range(64):
        open(os.path.join(work, "ab", f"b{k:02d}.bin"), "ab").close()
    # last month's thread posts carry tokens too (old threads)
    pp = os.path.join(src, "threads", "prev.npz.zst")
    if os.path.exists(pp):
        d = W.read_cols(pp, C)
        vm = (d["tok"] & VIS) > 0
        name_parts.append((d["th"][vm], d["t"][vm], d["tok"][vm]))
    # reduce thread partials
    tparts = []
    for k in range(NTB):
        p = os.path.join(work, "tb", f"b{k:02d}.bin")
        if not os.path.exists(p):
            continue
        arr = np.fromfile(p, TB)
        os.remove(p)
        cat = {x: arr[x] for x in TB.names}
        del arr
        o = np.lexsort((cat["first"], cat["th"]))
        cat = {x: v[o] for x, v in cat.items()}
        g = np.ones(len(cat["th"]), bool); g[1:] = cat["th"][1:] != cat["th"][:-1]
        idx = np.flatnonzero(g)
        tparts.append({"th": cat["th"][idx], "s": cat["s"][idx], "comments": np.add.reduceat(cat["n"], idx).astype(np.int32),
                       "deleted": np.add.reduceat(cat["dele"], idx).astype(np.int32),
                       "removed": np.add.reduceat(cat["rem"], idx).astype(np.int32), "first": cat["first"][idx]})
    thr = {x: np.concatenate([p[x] for p in tparts]) for x in tparts[0]} if tparts else {}
    W.write_cols(os.path.join(work, "threads.npz.zst"), thr, C)
    # names: earliest visible time per (thread, name)
    th_l, t_l, nm_l = [], [], []
    for th, tt, tok in name_parts:
        for i in range(len(C.NAMES)):
            m = (tok >> np.uint64(4 * i + C.TOK_BITS["visible"])) & np.uint64(1) > 0
            if m.any():
                th_l.append(th[m]); t_l.append(tt[m]); nm_l.append(np.full(int(m.sum()), i, np.int16))
    if th_l:
        th, tt, nm = np.concatenate(th_l), np.concatenate(t_l), np.concatenate(nm_l)
        o = np.lexsort((tt, nm, th)); th, tt, nm = th[o], tt[o], nm[o]
        g = np.ones(len(th), bool); g[1:] = (th[1:] != th[:-1]) | (nm[1:] != nm[:-1])
        names = {"th": th[g], "name": nm[g], "t": tt[g]}
    else:
        names = {"th": np.empty(0, "<u8"), "name": np.empty(0, np.int16), "t": np.empty(0, "<u4")}
    W.write_cols(os.path.join(work, "names.npz.zst"), names, C)
    us, inv = np.unique(np.concatenate([p[0] for p in sub_parts]), return_inverse=True)
    sc = np.bincount(inv, weights=np.concatenate([p[1] for p in sub_parts])).astype(np.int64)
    W.write_cols(os.path.join(work, "subs.npz.zst"), {"s": us, "comments": sc}, C)
    W.save_json(os.path.join(work, "stage.json"), {
        "month": month, "rows": rows, "days": len(days), "threads_with_comments": int(len(thr.get("th", []))),
        "subs_with_comments": int(len(us)), "subs_eligible": int((sc >= C.MIN_SUB_COMMENTS).sum()),
        "hour_comments": hour_comments.tolist(), "pass_salt_check": man["salt_check"],
        "pass_manifest_sha256": W.file_sha256(os.path.join(src, "manifest.json")),
        "pass_complete_kinds": man["complete_kinds"], "seconds": round(time.time() - t0)}, C)
    print(f"stage: {rows:,} rows, {len(days)} days, {len(us):,} subs, {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main(sys.argv[1:])
