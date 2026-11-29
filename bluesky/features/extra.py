"""Phase 3 features that waited on owner decisions (decided Nov 28 2026), cut at each account's anchor.

Written Nov 28 2026, before any of these features was computed on any data. The rules below are frozen here; a
change needs a dated note in this docstring and in bluesky/VERIFIED.md (private) before the window is scored.

1. low-credibility domain share  (owner: Lin et al. 2023 domain quality ratings, the open PC1 file)
   Source:   Lin, H., Lasser, J., Lewandowsky, S., Cole, R., Gully, A., Rand, D. G., & Pennycook, G. (2023). High
             level of correspondence across different news domain quality rating sets. PNAS Nexus 2(9), pgad286.
             https://doi.org/10.1093/pnasnexus/pgad286
   File:     data/domain_pc1.csv from https://github.com/hauselin/domain-quality-ratings (upstream commit 6b23c59,
             "Add pc1 only file", 2023-08-24), fetched Nov 28 2026: 11,520 domains, columns domain, pc1 (0 lowest
             quality, 1 highest). sha256 below; load_ratings() refuses any other file. The repository states no
             license, so the file is kept in the data folder (<data>/ref/domain_pc1.csv), not committed.
   Rule:     a domain is low-credibility when pc1 < 0.5, the midpoint of the published 0-1 scale. Chosen from the
             scale's definition, not from any Bluesky or Reddit data (only the file's own column description was read).
   Matching: each link (facet links and link cards, the posts table's facet_links) -> lower-cased host without
             "www." and port, plus path. The rating used is the longest list entry that matches: an entry with a
             path ("theguardian.com/observer", 46 such entries) matches when host + path starts with it; a bare
             entry matches the host or any parent domain of it (news.example.com -> example.com). Unrated -> no rating.
   Feature:  lowcred_link_share = posts at or before the anchor with at least one low-credibility link / all posts
             at or before the anchor (same denominator as reddit_x_link_share). None for an account with no posts.

2. declared-langs mismatch  (owner: Lingua, lingua-language-detector, offline)
   Package:  lingua-language-detector==2.2.0 (bluesky/requirements.txt), LanguageDetectorBuilder.from_all_languages()
             with default (high) accuracy.
   Eligible: a post at or before the anchor with a non-empty declared `langs` and at least MIN_CHARS = 30 characters
             left after removing URLs, @mentions, #hashtags and whitespace runs.
   Mismatch: Lingua's top language has confidence >= MIN_CONF = 0.90 and its ISO 639-1 code is not the primary subtag
             of any declared language ("en-US" -> "en"). A top confidence below 0.90 is "unsure" and is neither.
   Feature:  langs_mismatch_share = mismatches / eligible posts; None when there are no eligible posts.
             langs_eligible (the count) is recorded for the volume check, not modelled.

3. follower counts  (owner: never, anywhere). Profile follower/following counts are fetched once, after the anchor,
   so they leak. FORBIDDEN lists the column names; score_transfer.py refuses a feature matrix that contains any.

4. starter packs: approved Nov 28 2026, recorded from the recorder restart of Nov 29 03:20 UTC (collect/jetstream.py);
   used by detect/follow_burst.py, not here.
"""
import csv
import hashlib
import re
from pathlib import Path

LIN_SHA256 = "18221d8c4ce30e25ceab4ce3d1c9a7babaf9e935bd42ed2c89e3c52fc19d5e1a"
LIN_URL = "https://raw.githubusercontent.com/hauselin/domain-quality-ratings/main/data/domain_pc1.csv"
LIN_UPSTREAM_COMMIT = "6b23c59003c6bca6e0a077256d8cd0b446b49339"
LOWCRED_PC1_BELOW = 0.5
LINGUA_VERSION = "2.2.0"
MIN_CHARS, MIN_CONF = 30, 0.90
# Profile follower/following counts and anything built from them, matched by exact column name (after a "bs_"
# prefix is removed). Follows the account itself made before its anchor (follows_given, max_follows_per_hour,
# share_follows_in_bursts) are recorded activity, not profile counts, and stay allowed. Fixed Nov 28 2026: a
# substring check refused those too (found by the first --dev run).
FORBIDDEN = ("followers_count", "follows_count", "followerscount", "followscount", "follower_following_ratio",
             "replies_to_higher_follower_share")


def forbidden(col):
    c = col[3:] if col.startswith("bs_") else col
    return c.lower() in FORBIDDEN


COLUMNS = ("lowcred_link_share", "langs_mismatch_share")
DAY_US = 86_400_000_000


def ratings_path(data):
    return Path(data) / "ref" / "domain_pc1.csv"


def load_ratings(path, sha=LIN_SHA256):
    """{entry: pc1} from the Lin et al. file; refuses a file whose sha256 is not the frozen one."""
    raw = Path(path).read_bytes()
    got = hashlib.sha256(raw).hexdigest()
    if got != sha:
        raise ValueError(f"domain rating file sha256 {got} is not the frozen {sha}")
    out = {}
    for r in csv.DictReader(raw.decode("utf-8").splitlines()):
        try:
            out[r["domain"].strip().lower()] = float(r["pc1"])
        except (KeyError, ValueError):
            continue
    return out


_URL = re.compile(r"^(?:[a-z][a-z0-9+.-]*://)?([^/?#]+)([^?#]*)", re.I)


def rating_of(url, ratings):
    """pc1 of the longest matching entry for one link, or None."""
    if not isinstance(url, str):
        return None
    m = _URL.match(url.strip())
    if not m:
        return None
    host = m.group(1).lower().rsplit("@", 1)[-1].split(":", 1)[0].rstrip(".")
    if host.startswith("www."):
        host = host[4:]
    path = m.group(2).lower().rstrip("/")
    best, best_len = None, -1
    full = host + path
    parts = host.split(".")
    for i in range(len(parts) - 1):                     # bare entries: the host and each parent domain
        d = ".".join(parts[i:])
        if d in ratings and len(d) > best_len:
            best, best_len = ratings[d], len(d)
            break                                       # the first hit is the longest bare match
    for k in _path_entries(ratings):                    # entries with a path beat a bare entry when they match
        if (full == k or full.startswith(k + "/")) and len(k) > best_len:
            best, best_len = ratings[k], len(k)
    return best


_PATHS = {}


def _path_entries(ratings):
    key = id(ratings)
    if key not in _PATHS:
        _PATHS[key] = [k for k in ratings if "/" in k]
    return _PATHS[key]


def is_lowcred(url, ratings):
    r = rating_of(url, ratings)
    return r is not None and r < LOWCRED_PC1_BELOW


_STRIP = re.compile(r"https?://\S+|www\.\S+|@[\w.:-]+|#\w+", re.U)


def clean_text(text):
    return re.sub(r"\s+", " ", _STRIP.sub(" ", text or "")).strip()


def detector():
    from lingua import LanguageDetectorBuilder
    return LanguageDetectorBuilder.from_all_languages().build()


def iso1(lang):
    """Lingua Language -> ISO 639-1 code, lower case."""
    return lang.iso_code_639_1.name.lower()


def langs_verdict(text, declared, det):
    """'mismatch', 'match', 'unsure' or None (not eligible), for one post."""
    decl = {str(x).split("-", 1)[0].lower() for x in (declared or []) if x}
    t = clean_text(text)
    if not decl or len(t) < MIN_CHARS:
        return None
    vals = det.compute_language_confidence_values(t)
    if not vals or vals[0].value < MIN_CONF:
        return "unsure"
    return "match" if iso1(vals[0].language) in decl else "mismatch"


def build(data, anchors, which=COLUMNS, ratings=None, det=None, log=print):
    """{did: {column: value}} for the requested columns, from the posts table, posts at or before each anchor."""
    import duckdb
    import pyarrow as pa
    data = Path(data)
    which = tuple(which)
    if not which:
        return {}
    con = duckdb.connect()
    con.execute("SET TimeZone = 'UTC'")
    con.register("anchors_arrow", pa.Table.from_pylist([{"did": d, "anchor_us": a} for d, a in anchors.items()],
                                                       schema=pa.schema([("did", pa.string()), ("anchor_us", pa.int64())])))
    import os
    con.execute(f"SET memory_limit = '{os.environ.get('BSKY_FEATURES_MEMORY', '2GB')}'")
    posts = (data / "processed" / "tables" / "posts.parquet").as_posix()
    if "lowcred_link_share" in which and ratings is None:
        ratings = load_ratings(ratings_path(data))
    if "langs_mismatch_share" in which and det is None:
        det = detector()
    acc = {d: {"n": 0, "low": 0, "elig": 0, "mis": 0} for d in anchors}
    cur = con.execute(f"""
        SELECT p.did, p.text, p.langs, p.facet_links FROM read_parquet('{posts}') p
        JOIN anchors_arrow a USING (did)
        WHERE p.created_at IS NOT NULL AND epoch_us(p.created_at) <= a.anchor_us""")

    def batches():                                      # streamed, so the posts never sit in memory all at once
        while True:
            chunk = cur.fetchmany(20_000)
            if not chunk:
                return
            yield from chunk
    for did, text, langs, links in batches():
        a = acc[did]
        a["n"] += 1
        if "lowcred_link_share" in which and any(is_lowcred(u, ratings) for u in (links or [])):
            a["low"] += 1
        if "langs_mismatch_share" in which:
            v = langs_verdict(text, langs, det)
            if v is not None:
                a["elig"] += 1
                a["mis"] += v == "mismatch"
    con.close()
    out = {}
    for d, a in acc.items():
        f = {}
        if "lowcred_link_share" in which:
            f["lowcred_link_share"] = a["low"] / a["n"] if a["n"] else None
        if "langs_mismatch_share" in which:
            f["langs_mismatch_share"] = a["mis"] / a["elig"] if a["elig"] else None
            f["langs_eligible"] = a["elig"]
        out[d] = f
    return out
