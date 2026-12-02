"""Shared helpers for the wave-attribution programs (design 9.6). Also uploaded to the pod next to kwwaves.py.

load_constants() is the gate every program passes before it opens any data: it reads wave_constants.py from THIS
folder, checks its sha256 against wave_constants_lock.py (same folder) and refuses on a mismatch. The constants are
then executed from the very bytes that were hashed, so what runs is what was checked.
"""
import calendar, hashlib, io, json, os, struct, sys, types
import numpy as np
import zstandard

HERE = os.path.dirname(os.path.abspath(__file__))


class Refused(SystemExit):
    """A program refused to run (constants hash, lock, seal, salt or input check). Exit code 2."""
    def __init__(self, msg):
        super().__init__(2)
        self.msg = msg
        print("REFUSED: " + msg, file=sys.stderr, flush=True)


def _load(path, name):
    with open(path, "rb") as fh:
        raw = fh.read()
    mod = types.ModuleType(name)
    mod.__file__ = path
    exec(compile(raw, path, "exec"), mod.__dict__)
    return raw, mod


def load_checked(folder, const_file, lock_file, name):
    """-> (constants module, sha256). The lock file is READ, never executed (two lines are parsed); the constants'
    bytes are hashed and compared BEFORE they are executed, so an edited constants file never runs (review finding
    7, Dec 2 2026). Then the very bytes that were hashed are executed. Refused on any mismatch."""
    import re
    with open(os.path.join(folder, lock_file), encoding="utf-8") as fh:
        lock = fh.read()
    ms = re.findall(r'^EXPECTED_SHA256 = "([0-9a-f]{64})"$', lock, re.M)
    mv = re.findall(r"^VERSION = (\d+)$", lock, re.M)
    if len(ms) != 1 or len(mv) != 1:
        raise Refused(f"{lock_file}: cannot read exactly one EXPECTED_SHA256 and one VERSION")
    path = os.path.join(folder, const_file)
    with open(path, "rb") as fh:
        raw = fh.read()
    have = hashlib.sha256(raw).hexdigest()
    if have != ms[0]:
        raise Refused(f"{const_file} sha256 {have} does not match the recorded {ms[0]} "
                      "(constants are never edited in place: dated design addendum + new version)")
    mod = types.ModuleType(name)
    mod.__file__ = path
    exec(compile(raw, path, "exec"), mod.__dict__)
    if getattr(mod, "VERSION", None) != int(mv[0]):
        raise Refused(f"{const_file} VERSION {getattr(mod, 'VERSION', None)} != lock VERSION {mv[0]}")
    return mod, have


def load_constants(folder=HERE):
    """-> constants module with C.SHA256 and C.STAMP set; Refused when the hash does not match the lock."""
    C, have = load_checked(folder, "wave_constants.py", "wave_constants_lock.py", "wave_constants")
    C.SHA256 = have
    C.STAMP = {"constants_version": C.VERSION, "constants_sha256": have}
    return C


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


# ---------------------------------------------------------------- months, locks, seals
def month_bounds(month):
    y, m = int(month[:4]), int(month[5:7])
    if len(month) != 7 or month[4] != "-" or not 1 <= m <= 12:
        raise Refused(f"month must be YYYY-MM, got {month!r}")
    t0 = calendar.timegm((y, m, 1, 0, 0, 0))
    t1 = calendar.timegm((y + (m == 12), m % 12 + 1, 1, 0, 0, 0))
    return t0, t1


def prev_month(month):
    y, m = int(month[:4]), int(month[5:7])
    return f"{y - (m == 1):04d}-{(m - 2) % 12 + 1:02d}"


def overlaps(a0, a1, b0, b1):
    return a0 < (float("inf") if b1 is None else b1) and b0 < a1


def check_month(C, month):
    """Refuse a month touching a locked window (before any data is opened). -> list of (from, to) sealed windows the
    month touches (the seal goes on automatically; there is no switch)."""
    t0, t1 = month_bounds(month)
    for why, a, b in C.LOCKED_WINDOWS:
        if overlaps(t0, t1, a, b):
            raise Refused(f"month {month} touches a locked window: {why}")
    return [(a, b) for _, a, b in C.SEALED_WINDOWS if overlaps(t0, t1, a, b)]


def check_span(C, t0, t1, what):
    """Refuse reading [t0, t1) when it touches a locked or sealed window."""
    for why, a, b in tuple(C.LOCKED_WINDOWS) + tuple(C.SEALED_WINDOWS):
        if overlaps(t0, t1, a, b):
            raise Refused(f"{what} touches a locked/sealed window: {why}")


# ---------------------------------------------------------------- column files (npz inside zstd), stamped
def write_cols(path, cols, C, level=9):
    buf = io.BytesIO()
    arrs = {k: np.ascontiguousarray(v) for k, v in cols.items()}
    arrs["_stamp"] = np.array(json.dumps(C.STAMP, sort_keys=True))
    np.savez(buf, **arrs)
    tmp = path + ".tmp"
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(tmp, "wb") as fh:
        fh.write(zstandard.ZstdCompressor(level=level, threads=-1).compress(buf.getvalue()))
    os.replace(tmp, path)


def read_cols(path, C=None):
    """-> dict of arrays. With C, refuses a file made under another constants version or hash."""
    with open(path, "rb") as fh:
        raw = zstandard.ZstdDecompressor().decompress(fh.read(), max_output_size=1 << 37)
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        d = {k: z[k] for k in z.files}
    st = json.loads(str(d.pop("_stamp")))
    if C is not None and st != C.STAMP:
        raise Refused(f"{path} was made under constants {st}, this run uses {C.STAMP}; versions are never mixed")
    return d


def save_json(path, obj, C):
    obj = dict(obj)
    obj["_stamp"] = C.STAMP
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=1, sort_keys=True, default=_jdefault)
    os.replace(path + ".tmp", path)


def load_json(path, C=None):
    with open(path, encoding="utf-8") as fh:
        d = json.load(fh)
    if C is not None and d.get("_stamp") != C.STAMP:
        raise Refused(f"{path} was made under constants {d.get('_stamp')}, this run uses {C.STAMP}")
    return d


def _jdefault(o):
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(type(o))


# ---------------------------------------------------------------- first-seen index (FSX1, firstseen.py)
def read_fsx(path):
    with open(path, "rb") as fh:
        raw = zstandard.ZstdDecompressor().decompress(fh.read(), max_output_size=1 << 36)
    if raw[:4] != b"FSX1":
        raise ValueError(f"bad magic in {path}")
    n = struct.unpack("<Q", raw[4:12])[0]
    o = 12
    a = np.frombuffer(raw, "<u8", n, o); o += 8 * n
    s = np.frombuffer(raw, "<u8", n, o); o += 8 * n
    t0 = np.frombuffer(raw, "<u4", n, o); o += 4 * n
    t1 = np.frombuffer(raw, "<u4", n, o); o += 4 * n
    if o != len(raw):
        raise ValueError(f"size mismatch in {path}")
    return a, s, t0, t1


def write_fsx(path, a, s, t0, t1):
    raw = b"FSX1" + struct.pack("<Q", len(a)) + np.asarray(a, "<u8").tobytes() + np.asarray(s, "<u8").tobytes() + \
        np.asarray(t0, "<u4").tobytes() + np.asarray(t1, "<u4").tobytes()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(zstandard.ZstdCompressor(level=3).compress(raw))


def sub_hash(name):
    """Unsalted sub key, exactly firstseen.py's."""
    return int.from_bytes(hashlib.blake2b(name.lower().encode("utf-8"), digest_size=8, person=b"kwfs-sub").digest(), "big")


def read_subs_tsv(path):
    """firstseen subs.tsv.zst -> {sub_hash: name}."""
    with open(path, "rb") as fh:
        raw = zstandard.ZstdDecompressor().decompress(fh.read(), max_output_size=1 << 32).decode("utf-8")
    out = {}
    for line in raw.splitlines():
        if line:
            h, n = line.split("\t", 1)
            out[int(h, 16)] = n
    return out


def b36(s):
    return int(s, 36)


def cell_of(hours, C):
    """epoch hour -> 0..47: UTC hour of day + 24 x weekend (Monday = 0), as brigade_alarm.cell_of."""
    hours = np.asarray(hours, np.int64)
    day = (hours // 24 + 3) % 7
    we = np.isin(day, C.WEEKEND_DAYS).astype(np.int64)
    return hours % 24 + 24 * we


def cell(n, C):
    """Reported count: int when >= MIN_CELL, else 'under 5' (zero included, read literally)."""
    n = int(n)
    return n if n >= C.MIN_CELL else f"under {C.MIN_CELL}"


# ---------------------------------------------------------------- text fingerprints (pod and server use these same two)
_RX = {}


def _rx(C):
    k = C.SHA256 if hasattr(C, "SHA256") else id(C)
    if k not in _RX:
        import re
        _RX[k] = {"word": re.compile(C.TITLE_WORD_RE), "tr": str.maketrans("", "", C.TITLE_APOSTROPHES),
                  "links": [re.compile(p, re.I) for p in C.LINK_RES], "share": re.compile(C.SHARE_LINK_RE, re.I),
                  "gate": tuple(C.LINK_GATE)}
    return _RX[k]


def title_hashes(C, text):
    """blake2b-64 of every TITLE_MATCH_WORDS-word window: lower case, apostrophes removed, runs of [a-z0-9]."""
    R = _rx(C)
    words = R["word"].findall((text or "").lower().translate(R["tr"]))
    k = C.TITLE_MATCH_WORDS
    return [int.from_bytes(hashlib.blake2b(" ".join(words[i:i + k]).encode(), digest_size=8,
                                           person=C.TITLE_PERSON).digest(), "big") for i in range(len(words) - k + 1)]


def thread_ids(C, text):
    """-> (sorted thread ids as int found in any address form, number of unresolved share links)."""
    R = _rx(C)
    low = (text or "").lower()
    if not any(g in low for g in R["gate"]):
        return [], 0
    out = set()
    for rx in R["links"]:
        for m in rx.finditer(low):
            out.add(int(m.group(1), 36))
    return sorted(out), len(R["share"].findall(low))
