"""Three thread-level measures for the keyword study (design section 9.5, owner approval Nov 30 2026, items R4-1 to
R4-3 of section 22): TS1 reply-timing shape, RS1 within-thread reply similarity, P1 same-poster contrast.

Source of the ideas (design section 24):
    Pote, Elmas, Flammini, Menczer (2025). Coordinated Reply Attacks in Influence Operations: Characterization and
    Detection. Proceedings of the International AAAI Conference on Web and Social Media (ICWSM) 19.
    https://doi.org/10.1609/icwsm.v19i1.35889 ; arXiv:2410.19272.
That study's code repository carries no licence. NOTHING here is copied or adapted from it: this file is written
from the design text only. The three ideas used are the same-author control (P1), reply-delay features (TS1) and
reply-similarity features (RS1).

None of these measures is evidence of coordination or automation, none is a kind of evidence in design 10.4, and
none is in the Holm-corrected primary set. TS1 and RS1 are DESCRIPTION ONLY: they report distributions and matched
exceedance probabilities with intervals, and never a p-value, a hit/miss or a verdict. P1 is a secondary.

Input: the kwfilter output for one or more months (read-only), exactly as scripts/kwstudy/m1_sep.py reads it. This
module imports m1_sep's helpers read-only (classification of visible / invisible spellings, tiers, bot list, the
pluggable new-to-sub index, the seal rules) and rebuilds M1's two main arms itself:
    vis_on   the item's own text has the bare search token, tier A/C, and the thread post shows the token
             (post-exposed: the version step zero confirmed)
    inv_on   the item's text has only a search-invisible spelling (glued, misspelled, dodge, split), tier A/C, and
             neither the post nor an earlier comment showed the token (M1's strict invisible arm)
with M1 v3's unit rule: ONE counted item per thread (the earliest item of the arm in that thread). Feud subs
(design 7.1, all eight) are left out for every name. The placebo names are pooled as in M1.

MATCHING. The comparison groups of design 8.2. The similar-sub groups (mention-rate bin x activity band x topic
group) need a frozen topic table that does not exist yet, so this version uses M1 v3's SAME-SUB strata
(sub x item type x item age x thread size) and labels every comparison "matching: same-sub". Thread size at item
time is "na" unless the index provides thread_size_at (the first-seen index does not), so for comments a labelled
size-proxy version is also given, as in M1. A matched comparison uses only groups that hold both arms.

    TS1 (design 9.5): a counted item with >= 5 direct replies within 7 days. Six per-thread statistics: median
        delay item -> reply, IQR of the delay, median gap between consecutive replies, smallest gap, share of gaps
        under 600 s, burstiness (s - m) / (s + m) of the gaps (s = population standard deviation, m = mean). The
        two delay statistics again for outsider replies alone (computed when the thread has >= 2 outsider
        replies; this threshold is set here, the design does not give one). Uses every kept direct reply: id-only
        rows carry the time. Replies dropped: AutoModerator, the utility-bot list, mod-distinguished, the item's
        own author. [deleted] authors and removed bodies are KEPT for timing (the reply happened at that time, and
        removal is visible only on full-text rows, which would make the drop differ by arm); their outsider flag
        is unknown.
    RS1 (design 9.5): direct replies with text (full=1), cleaned as in design 7.3 (quoted lines, links and markup
        removed; every target and placebo name masked), 8 or more words, the first reply of each account only
        ([deleted] and removed bodies out). Eligible: >= 5 such replies from >= 5 accounts. At most 50 replies per
        thread, drawn with the frozen seed. Cosine similarity of every pair (all-MiniLM-L6-v2, the claim-index
        model of design 10.1, on which the 0.85 co-text cutoff was set; L2-normalised embeddings, the model's own
        maximum length, as scripts/tp_embed.py; design e769cdb replaced bge-small-en-v1.5 here).
        Four per-thread statistics: median, IQR, 90th percentile, share of pairs above the co-text
        cutoff (0.85 inherited, PROVISIONAL until the co-text calibration of section 22 exists). Each is also given
        as a difference from a same-sub baseline: up to 2,000 random pairs of scored replies from two DIFFERENT
        threads of the same sub (all arms and names pooled; a sub with fewer than 2 scored threads has no
        baseline). Within threads: outsider pairs against regular pairs (threads with >= 2 of each).
    Comparisons (TS1, RS1): visible against invisible inside the matching groups, and target against the pooled
        placebo names (vis_on against vis_on, inv_on against inv_on). For each statistic: both distributions and
        the chance that a value from the first arm exceeds one from a matched second-arm thread (ties count half),
        combined over groups with weights n1 n0 / (n1 + n0), with a 95% interval from resampling whole subs. Only
        when each arm has >= 30 eligible threads AND >= 30 threads inside groups holding both arms (design 16);
        below that, counts only. Eligible shares per arm.
    P1 (design 9.5): same-poster contrast. CANNOT RUN ON THE CURRENT FILTER OUTPUT: control posts (posts naming
        nobody on the lists) and the top-level comments on them are not kept. It needs the extra pod pass
        (socialscope-private runpod/kwstudy/kwp1.py, owner go-ahead with a price first, design 23 item 8). The code
        and its synthetic tests are here; run_p1 stops with P1InputMissing when the pass output is absent.

Outputs (aggregates only: no usernames, no texts, no sub names, no per-account rows) in --out:
    pote_ts1.json, pote_rs1.json, run.log; rs1_embcache_PRIVATE.npz (reply ids and embeddings: server only, never
    commit). Sealed window: m1_sep's rules (refuses sealed/ and _stage/ folders, stops on a sealed row, leaves out
    items whose [t - 28 d, t + 7 d) touches Oct 6-19 2026).
"""
import argparse, collections, datetime, hashlib, json, math, os, re, sys, time, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import numpy as np
import m1_sep as m1   # read-only use of its helpers

SEED = 20261130
NBOOT = 2000
MIN_ARM = 30                      # design 16: 30 eligible threads in each arm for a comparison
TS1_MIN_REPLIES = 5
TS1_FAST_GAP = 600                # "share of gaps under 10 minutes"
TS1_MIN_OUTSIDERS = 2             # set here (design gives none): outsider delay statistics need 2 outsider replies
RS1_MIN_WORDS = 8
RS1_MIN_REPLIES = 5
RS1_MAX_REPLIES = 50
RS1_BASELINE_PAIRS = 2000
COTEXT_CUT = 0.85                 # inherited; PROVISIONAL until the co-text calibration (design 22) exists
MODEL = "sentence-transformers/all-MiniLM-L6-v2"   # design 9.5 as of e769cdb: the claim-index model (10.1)
MATCHING_LABEL = ("same-sub (M1 v3 strata: sub x item type x item age x thread size); the similar-sub groups of "
                  "design 8.2 need the frozen topic table, not available yet")
TS1_STATS = ("delay_median", "delay_iqr", "gap_median", "gap_min", "gap_share_under_600s", "burstiness",
             "outsider_delay_median", "outsider_delay_iqr")
RS1_STATS = ("sim_median", "sim_iqr", "sim_p90", "sim_share_above_cut")
RS1_ALL = RS1_STATS + tuple("diff_" + s for s in RS1_STATS)

# reply drops for both measures; "deleted" and "removed_body" are kept for TS1 timing (see the docstring)
DROP_ALWAYS = {"automoderator", "utility_bot", "bot_suffix_fallback", "mod_distinguished", "self_reply"}

PRIMARY_TARGETS = ("hasan", "destiny")
P1_WINDOW0 = 1780358400           # 2026-06-02 00:00 UTC, start of design window E1; windows are 14 days
P1_WINDOW = 14 * 86400
P1_MAX_PER_KIND = 5
P1_MIN_POSTERS = 30
P1_MIN_THREADS = 100
P1_TIERS = ("A", "C")             # on-topic; PROVISIONAL stand-in for "primary tier cell" until 6.2's precision table


class P1InputMissing(RuntimeError):
    pass


P1_MISSING_MSG = (
    "P1 cannot run: its input is not in the filter output. P1 needs every post by the eligible posters (including "
    "control posts that name nobody on the lists) and the top-level comments on those posts; kwfilter keeps only "
    "keyword items and replies to them. Run the extra pass first (socialscope-private runpod/kwstudy/kwp1.py, design "
    "23 item 8: needs the owner's priced go-ahead), then pass its folder with --p1-base. Missing: {what}")


# ---------------------------------------------------------------- small statistics
def quantiles(x):
    x = np.asarray([v for v in x if v is not None and not (isinstance(v, float) and math.isnan(v))], dtype=float)
    if len(x) == 0:
        return {"n": 0}
    q = np.quantile(x, [0.1, 0.25, 0.5, 0.75, 0.9])
    return {"n": int(len(x)), "p10": round(float(q[0]), 4), "p25": round(float(q[1]), 4),
            "p50": round(float(q[2]), 4), "p75": round(float(q[3]), 4), "p90": round(float(q[4]), 4),
            "mean": round(float(x.mean()), 4)}


def iqr(x):
    q1, q3 = np.quantile(np.asarray(x, dtype=float), [0.25, 0.75])
    return float(q3 - q1)


def burstiness(gaps):
    """(s - m) / (s + m) of the gaps; s = population sd, m = mean. -1 even spacing, ~0 random, toward 1 bursts.
    None when every gap is 0 (undefined)."""
    g = np.asarray(gaps, dtype=float)
    if len(g) == 0:
        return None
    m, s = float(g.mean()), float(g.std())
    return None if s + m == 0 else (s - m) / (s + m)


def rng_for(*key):
    return np.random.default_rng([SEED, zlib.crc32("|".join(map(str, key)).encode())])


def ci95(draws):
    d = np.asarray(draws, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return [None, None]
    lo, hi = np.quantile(d, [0.025, 0.975])
    return [round(float(lo), 4), round(float(hi), 4)]


# ---------------------------------------------------------------- TS1 per thread
def ts1_stats(item_t, replies):
    """replies: list of (t, outsider flag True/False/None). -> dict of the TS1 statistics, or None when the item has
    fewer than 5 direct replies (the caller passes replies already limited to 7 days)."""
    if len(replies) < TS1_MIN_REPLIES:
        return None
    ts = np.sort(np.asarray([t for t, _ in replies], dtype=float))
    delay = ts - item_t
    gaps = np.diff(ts)
    r = {"n_replies": len(ts),
         "delay_median": float(np.median(delay)), "delay_iqr": iqr(delay),
         "gap_median": float(np.median(gaps)), "gap_min": float(gaps.min()),
         "gap_share_under_600s": float(np.mean(gaps < TS1_FAST_GAP)), "burstiness": burstiness(gaps),
         "outsider_delay_median": None, "outsider_delay_iqr": None}
    od = [t - item_t for t, o in replies if o is True]
    r["n_outsider"] = len(od)
    if len(od) >= TS1_MIN_OUTSIDERS:
        r["outsider_delay_median"] = float(np.median(od)); r["outsider_delay_iqr"] = iqr(od)
    return r


# ---------------------------------------------------------------- RS1 text cleaning (design 7.3)
QUOTE = re.compile(r"^\s*(?:>|&gt;).*$", re.M)
MDLINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
BAREURL = re.compile(r"https?://\S+|www\.\S+|\b(?:r|u)/[A-Za-z0-9_]+", re.I)
ENTITY = re.compile(r"&(?:#x?[0-9a-f]+|[a-z]+);", re.I)
MARKUP = re.compile(r"[*_~`#^|\\]+|^\s*[-+]\s+|^\s*\d+\.\s+", re.M)
WORD = re.compile(r"\S*[A-Za-z0-9]\S*")
# bare first names / surnames the filter matches (kwfilter GENERIC and bare patterns) that classify() does not cover
EXTRA_NAME_TOKENS = {"steven", "klein", "david", "farina", "zack", "zach", "hutchinson", "poki", "imane", "hila",
                     "bonnel", "bonnell", "piker", "ahgren", "lengyel", "hassan", "hasaan", "hassaan", "ewing"}
MASK = "NAME"


class Cleaner:
    """Design 7.3 cleaning with every target and placebo name masked: quoted lines, links and markup removed; any
    anchor phrase (full names, handles, private nicknames), any token m1_sep.classify() calls visible, invisible or
    ambiguous for any name, and the filter's bare name forms become NAME."""

    def __init__(self, cfg, anchors):
        self.cfg, self.anchors = cfg, list(anchors.values())
        self._tok = {}

    def _is_name(self, tok):
        low = tok.lower()
        v = self._tok.get(low)
        if v is None:
            v = low in EXTRA_NAME_TOKENS or any(m1.classify(c, tok)[0] is not None for c in self.cfg.values())
            if len(self._tok) < 500_000:
                self._tok[low] = v
        return v

    def clean(self, text):
        t = QUOTE.sub(" ", text or "")
        t = MDLINK.sub(r" \1 ", t)
        t = BAREURL.sub(" ", t)
        t = ENTITY.sub(" ", t)
        t = MARKUP.sub(" ", t)
        for rx in self.anchors:
            t = rx.sub(f" {MASK} ", t)
        for c in self.cfg.values():
            if c.get("phrase"):
                t = c["phrase"].sub(f" {MASK} ", t)
        t = m1.TOKEN.sub(lambda m: MASK if m.group(0) != MASK and self._is_name(m.group(0)) else m.group(0), t)
        return " ".join(t.split())


def n_words(clean_text):
    return len(WORD.findall(clean_text))


# ---------------------------------------------------------------- RS1 per thread
def pair_sims(E):
    """Upper-triangle cosine similarities of row-normalised embeddings."""
    S = E @ E.T
    i, j = np.triu_indices(len(E), 1)
    return S[i, j]


def sim_stats(sims, cut=COTEXT_CUT):
    s = np.asarray(sims, dtype=float)
    if len(s) == 0:
        return None
    q25, q50, q75, q90 = np.quantile(s, [0.25, 0.5, 0.75, 0.9])
    return {"sim_median": float(q50), "sim_iqr": float(q75 - q25), "sim_p90": float(q90),
            "sim_share_above_cut": float(np.mean(s > cut))}


def group_pair_medians(E, flags):
    """Median similarity of outsider-outsider pairs and of regular-regular pairs in one thread (>= 2 of each)."""
    o = [k for k, f in enumerate(flags) if f is True]
    r = [k for k, f in enumerate(flags) if f is False]
    if len(o) < 2 or len(r) < 2:
        return None
    return float(np.median(pair_sims(E[o]))), float(np.median(pair_sims(E[r])))


def sub_baseline(threads, emb_of, rng, npairs=RS1_BASELINE_PAIRS, cut=COTEXT_CUT):
    """threads: list of lists of reply ids (one sub). Random pairs of replies from two different threads."""
    if len(threads) < 2:
        return None
    sizes = np.array([len(t) for t in threads])
    tot = sizes.sum()
    p = sizes / tot
    a = rng.choice(len(threads), npairs, p=p)
    b = rng.choice(len(threads), npairs, p=p)
    keep = a != b
    a, b = a[keep], b[keep]
    if len(a) == 0:
        return None
    sims = np.empty(len(a))
    for k, (x, y) in enumerate(zip(a, b)):
        u = threads[x][rng.integers(len(threads[x]))]; v = threads[y][rng.integers(len(threads[y]))]
        sims[k] = float(emb_of(u) @ emb_of(v))
    st = sim_stats(sims, cut)
    st["pairs"] = int(len(a))
    return st


# ---------------------------------------------------------------- matched exceedance with a sub-resampled interval
def matched_exceedance(a_recs, b_recs, nboot=NBOOT, rng=None):
    """P(value from arm a > value from a matched arm-b thread), ties half. recs: iterables of (group key, sub,
    value); None values are left out. Within a group with n1 a-threads and n0 b-threads, p_g = wins / (n1 n0);
    groups are combined with weights n1 n0 / (n1 + n0). Interval: resample whole subs (a sub drawn k times counts
    k times; groups may span subs). -> dict, or None if no group holds both arms."""
    rng = rng if rng is not None else rng_for("exceed")
    G = collections.defaultdict(lambda: ([], []))
    for g, s, v in a_recs:
        if v is not None:
            G[g][0].append((s, v))
    for g, s, v in b_recs:
        if v is not None:
            G[g][1].append((s, v))
    G = {g: ab for g, ab in G.items() if ab[0] and ab[1]}
    if not G:
        return None
    subs = sorted({s for ab in G.values() for side in ab for s, _ in side})
    si = {s: k for k, s in enumerate(subs)}
    parts, num, den = [], 0.0, 0.0
    na = nb = 0
    for g, (A, B) in G.items():
        sa = np.array([si[s] for s, _ in A]); va = np.array([v for _, v in A], dtype=float)
        sb = np.array([si[s] for s, _ in B]); vb = np.array([v for _, v in B], dtype=float)
        W = (va[:, None] > vb[None, :]) + 0.5 * (va[:, None] == vb[None, :])
        n1, n0 = len(va), len(vb)
        num += W.sum() / (n1 + n0); den += n1 * n0 / (n1 + n0)
        na += n1; nb += n0
        # aggregate by (sub of a, sub of b) for the resampling
        ua, ia = np.unique(sa, return_inverse=True); ub, ib = np.unique(sb, return_inverse=True)
        Wsub = np.zeros((len(ua), len(ub)))
        np.add.at(Wsub, (ia[:, None].repeat(len(vb), 1), ib[None, :].repeat(len(va), 0)), W)
        parts.append((ua, np.bincount(ia, minlength=len(ua)), ub, np.bincount(ib, minlength=len(ub)), Wsub))
    est = num / den
    S = len(subs)
    draws = None
    if nboot:
        M = np.zeros((nboot, S))
        idx = rng.integers(0, S, (nboot, S))
        for b in range(nboot):
            M[b] = np.bincount(idx[b], minlength=S)
        bn = np.zeros(nboot); bd = np.zeros(nboot)
        for ua, ca, ub, cb, Wsub in parts:
            Ma, Mb = M[:, ua], M[:, ub]
            n1 = Ma @ ca; n0 = Mb @ cb
            wins = np.einsum("bi,ij,bj->b", Ma, Wsub, Mb)
            ok = (n1 > 0) & (n0 > 0)
            N = np.where(ok, n1 + n0, 1)
            bn += np.where(ok, wins / N, 0); bd += np.where(ok, n1 * n0 / N, 0)
        with np.errstate(divide="ignore", invalid="ignore"):
            draws = bn / bd
    return {"p_a_exceeds_b": round(float(est), 4), "ci95_subs": ci95(draws) if draws is not None else None,
            "groups": len(G), "subs": S, "a_threads_matched": na, "b_threads_matched": nb}


def compare(a_th, b_th, stats, tag, nboot, key="gkey", min_arm=MIN_ARM):
    """a_th/b_th: lists of per-thread dicts with gkey, sub and the statistics. Counts only below the minimum."""
    out = {"a_threads": len(a_th), "b_threads": len(b_th)}
    if len(a_th) < min_arm or len(b_th) < min_arm:
        out["note"] = f"counts only: an arm has fewer than {min_arm} eligible threads (design 16)"
        return out
    for st in stats:
        r_ = matched_exceedance(((r[key], r["sub"], r.get(st)) for r in a_th),
                                ((r[key], r["sub"], r.get(st)) for r in b_th), nboot, rng_for(tag, st, key))
        # the minimum applies to the threads that are actually compared, i.e. after matching
        if r_ is None:
            r_ = {"note": "no matching group holds both arms"}
        elif r_["a_threads_matched"] < min_arm or r_["b_threads_matched"] < min_arm:
            r_ = {"note": f"counts only: fewer than {min_arm} matched threads in an arm (design 16)",
                  "groups": r_["groups"], "a_threads_matched": r_["a_threads_matched"],
                  "b_threads_matched": r_["b_threads_matched"]}
        out[st] = r_
    return out


def describe(threads, stats):
    return {st: quantiles([r.get(st) for r in threads]) for st in stats}


# ---------------------------------------------------------------- loading the filter output (M1's rules)
class Data:
    """Items, thread posts and direct replies for the months read, built with m1_sep's helpers."""

    def __init__(self):
        self.posts, self.items = {}, {}
        self.first_vis_comment = collections.defaultdict(dict)
        self.replies = collections.defaultdict(list)    # item key -> [dict(t, ah, out, body, why)]
        self.months, self.labels, self.month_log = [], [], {}
        self.has_size = []
        self.biased = False


def load(parts, cfg, botlist=None, log=print, keep_bodies=True):
    """parts: iterable of (month, src, index), as m1_sep.run_months takes them."""
    D = Data()
    names = list(cfg)
    for month, src, index in parts:
        D.months.append(month)
        D.labels.append(f"{month}: {getattr(index, 'label', type(index).__name__)}")
        D.biased = D.biased or bool(getattr(index, "coverage_biased", False))
        if not m1.month_has_items(month):
            D.month_log[month] = "not read: every item time touches the sealed window"
            log(f"{month}: every item touches the sealed window; month not read")
            continue
        T0, ITEM_END, _ = m1.month_bounds(month)
        observe = getattr(index, "observe", None)
        tsa = getattr(index, "thread_size_at", None)
        D.has_size.append(bool(tsa))
        a_names = {}
        new_keys = []

        def add_item(d, unit, tags, text, key, thread, parent):
            per = {}
            pre = m1.name_prefixes(tags)
            for nm in names:
                if nm in pre:
                    cls, kinds = m1.classify(cfg[nm], text)
                    if cls is not None:
                        per[nm] = (cls, tuple(sorted(kinds)), m1.tier(nm, tags))
            if not per:
                return
            t = int(d.get("created_utc") or 0)
            D.items[key] = dict(unit=unit, sub=(d.get("subreddit") or "").lower(), t=t, a=index.author_hash(d.get("author") or ""),
                                thread=thread, parent=parent, month=month,
                                depth="post" if unit == "post" else ("top" if (parent or "").startswith("t3_") else "deep"),
                                per=per, vis=m1.visible_names(cfg, text),
                                elig=T0 <= t < ITEM_END and not m1.touches_seal(t),
                                size=(0 if unit == "post" else tsa(thread, t)) if tsa else None)
            new_keys.append(key)
            an = {x.split(".")[0] for x in tags if ".A" in x}
            if an:
                a_names[key] = an

        for d in m1.guarded(src, "posts/trig"):
            if observe: observe(d, "t3_")
            tags = d.get("kw") or []
            text = m1.URL.sub(" ", (d.get("title") or "") + "\n" + (d.get("selftext") or ""))
            key = "t3_" + d["id"]
            D.posts[key] = dict(t=int(d.get("created_utc") or 0), vis=m1.visible_names(cfg, text),
                                a={x.split(".")[0] for x in tags if ".A" in x}, nc=d.get("num_comments"))
            add_item(d, "post", tags, text, key, key, None)
        for d in m1.guarded(src, "posts/threads"):
            if observe: observe(d, "t3_")
            key = "t3_" + d["id"]
            if key not in D.posts:
                text = m1.URL.sub(" ", (d.get("title") or "") + "\n" + (d.get("selftext") or ""))
                D.posts[key] = dict(t=int(d.get("created_utc") or 0), vis=m1.visible_names(cfg, text), a=set(),
                                    nc=d.get("num_comments"))
        for d in m1.guarded(src, "comments/trig"):
            if observe: observe(d, "t1_")
            tags = d.get("kw") or []
            text = m1.URL.sub(" ", d.get("body") or "")
            th = d.get("link_id") or ""
            t = int(d.get("created_utc") or 0)
            for nm in m1.visible_names(cfg, text):
                if t < D.first_vis_comment[th].get(nm, m1.NEVER):
                    D.first_vis_comment[th][nm] = t
            add_item(d, "comment", tags, text, "t1_" + d["id"], th, d.get("parent_id"))
        for d in m1.guarded(src, "comments/parents"):
            if observe: observe(d, "t1_")
        for key in new_keys:                       # tier D -> C under a tier A post or parent (design 6.2)
            it = D.items[key]
            if it["unit"] != "comment":
                continue
            up = (D.posts.get(it["thread"]) or {}).get("a", set()) | a_names.get(it["parent"], set())
            for nm, (cls, kinds, tr) in list(it["per"].items()):
                if tr == "D" and nm in up:
                    it["per"][nm] = (cls, kinds, "C")
        dropped = [k for k in new_keys if not D.items[k]["elig"]]
        for k in dropped:
            del D.items[k]
        D.month_log[month] = {"items_kept": len(new_keys) - len(dropped), "items_outside_window_or_seal": len(dropped)}
        log(f"{month}: {len(D.posts):,} thread posts, {len(D.items):,} eligible items so far")

        raw = collections.defaultdict(list)
        n = 0
        for d in m1.guarded(src, "comments/replies"):
            if observe: observe(d, "t1_")
            it = D.items.get(d.get("parent_id"))
            if it is None:
                continue
            t = int(d.get("created_utc") or 0)
            if not (0 <= t - it["t"] <= m1.FOLLOW_H * 3600):
                continue
            a = d.get("author") or ""
            why = m1.bot_reason(a, botlist)
            if why is None and d.get("distinguished") == "moderator":
                why = "mod_distinguished"
            body = d.get("body") if d.get("full") else None
            if why is None and body in ("[removed]", "[deleted]"):
                why = "removed_body"
            ah = index.author_hash(a)
            if why is None and ah == it["a"]:
                why = "self_reply"
            if why in DROP_ALWAYS:
                continue
            raw[d["parent_id"]].append((d.get("id"), ah, (d.get("subreddit") or it["sub"]).lower(), t,
                                        body if keep_bodies else None, bool(d.get("full")), why))
            n += 1
        for key, lst in raw.items():
            D.replies[key] = [dict(id=i, ah=ah, t=t, body=b, full=f, why=why,
                                   out=None if why == "deleted" else index.new_to_sub(ah, sub, t))
                              for i, ah, sub, t, b, f, why in lst]
        del raw
        log(f"{month}: {n:,} direct replies to eligible items kept (bots, mod, self-replies out)")
    return D


def arms_for(D, group, unit):
    """M1's vis_on (post-exposed) and inv_on (strict) arms, feud subs out. -> {arm: [item keys]}, drops."""
    arms, drops = {"vis_on": [], "inv_on": []}, collections.Counter()
    for key, it in D.items.items():
        if it["unit"] != unit or not it["elig"]:
            continue
        ps = [(nm, it["per"][nm]) for nm in group if nm in it["per"]]
        if not ps:
            continue
        if any(c == "ambiguous" for _, (c, _, _) in ps):
            drops["ambiguous"] += 1; continue
        post = D.posts.get(it["thread"])
        if post is None:
            drops["thread_post_not_in_data"] += 1; continue
        if it["sub"] in m1.FEUD:
            drops["feud_sub"] += 1; continue
        vis_any = [nm for nm, (c, _, _) in ps if c == "visible"]
        if vis_any:
            vis_on = [nm for nm, (c, _, t) in ps if c == "visible" and t in ("A", "C")]
            if vis_on and any(nm in post["vis"] for nm in vis_any):
                arms["vis_on"].append(key)
            else:
                drops["visible_not_vis_on"] += 1
            continue
        inv_on = [(nm, k) for nm, (c, k, t) in ps if c == "invisible" and t in ("A", "C")]
        if not inv_on:
            continue
        if any(nm in post["vis"] for nm in group):
            drops["invisible_item_in_post_exposed_thread"] += 1; continue
        if (it["vis"] | post["vis"]) - set(group):
            drops["invisible_item_visible_for_another_name"] += 1; continue
        if any(D.first_vis_comment.get(it["thread"], {}).get(nm, m1.NEVER) < it["t"] for nm in group):
            drops["invisible_item_in_comment_exposed_thread"] += 1; continue
        if set().union(*(set(k) for _, k in inv_on)) & m1.HEADLINE_KINDS:
            arms["inv_on"].append(key)
        else:
            drops["invisible_other_words_only"] += 1
    return arms, drops


def counted_items(D, keys):
    """M1 v3: one counted item per thread, the earliest (time, key) of the arm in that thread."""
    first = {}
    for key in keys:
        it = D.items[key]
        cur = first.get(it["thread"])
        if cur is None or (it["t"], key) < (D.items[cur]["t"], cur):
            first[it["thread"]] = key
    return sorted(first.values())


def gkeys(D, key):
    """Matching group keys: M1 v3 same-sub stratum, and the size-proxy version (comments)."""
    it = D.items[key]
    post = D.posts[it["thread"]]
    age = m1.age_bin(it, post["t"])
    main = (it["sub"], it["depth"], age, m1.size_bin(it["size"]))
    proxy = main if it["unit"] == "post" else (it["sub"], it["depth"], age, m1.size_bin(post.get("nc")))
    return main, proxy


def groups_list(include_placebo=True):
    g = [(nm, [nm]) for nm in m1.TARGETS]
    if include_placebo:
        g.append(("placebo_pool", list(m1.PLACEBOS)))
    return g


# ---------------------------------------------------------------- TS1 tables
def ts1_tables(D, nboot=NBOOT, log=print):
    res = {}
    for unit in ("post", "comment"):
        per_group = {}
        for label, group in groups_list():
            arms, drops = arms_for(D, group, unit)
            row = {"item_drops": dict(drops), "arms": {}}
            th = {}
            for arm, keys in arms.items():
                recs, n_rep = [], 0
                ck = counted_items(D, keys)
                for key in ck:
                    reps = D.replies.get(key, [])
                    n_rep += len(reps)
                    st = ts1_stats(D.items[key]["t"], [(r["t"], r["out"]) for r in reps])
                    if st is None:
                        continue
                    g, gp = gkeys(D, key)
                    st.update(gkey=g, gkey_proxy=gp, sub=D.items[key]["sub"])
                    recs.append(st)
                th[arm] = recs
                row["arms"][arm] = {
                    "threads": len(ck), "eligible_threads": len(recs),
                    "eligible_share": round(len(recs) / len(ck), 4) if ck else None,
                    "direct_replies_in_counted_items": n_rep,
                    "replies_in_eligible_threads": int(sum(r["n_replies"] for r in recs)),
                    "eligible_threads_with_outsider_stats": int(sum(r["outsider_delay_median"] is not None for r in recs)),
                    "subs": len({r["sub"] for r in recs}),
                    "top_sub_share_of_eligible_threads": round(collections.Counter(r["sub"] for r in recs).most_common(1)[0][1] / len(recs), 4) if recs else None,
                    "top5_subs_share_of_eligible_threads": round(sum(c for _, c in collections.Counter(r["sub"] for r in recs).most_common(5)) / len(recs), 4) if recs else None,
                    "distributions_seconds_or_share": describe(recs, TS1_STATS)}
            tag = f"ts1|{unit}|{label}"
            row["vis_on_vs_inv_on"] = compare(th["vis_on"], th["inv_on"], TS1_STATS, tag, nboot)
            if unit == "comment":
                row["vis_on_vs_inv_on_size_proxy"] = compare(th["vis_on"], th["inv_on"], TS1_STATS, tag + "|proxy",
                                                             nboot, key="gkey_proxy")
                row["vis_on_vs_inv_on_size_proxy"]["label"] = m1.SIZE_PROXY_NOTE
            per_group[label] = (row, th)
            res[tag] = row
        pth = per_group["placebo_pool"][1]
        for label, _ in groups_list(False):
            row, th = per_group[label]
            for arm in ("vis_on", "inv_on"):
                row[f"{arm}_target_vs_placebo_pool"] = compare(th[arm], pth[arm], TS1_STATS,
                                                               f"ts1|{unit}|{label}|{arm}|vsplacebo", nboot)
        log(f"TS1 tables done: {unit}")
    return res


# ---------------------------------------------------------------- RS1
def rs1_select(D, cleaner, log=print):
    """Per counted item of every arm: the scored replies. -> (selection: item key -> [(reply id, outsider)],
    texts: reply id -> cleaned text, coverage per (unit, label, arm))."""
    sel, texts, cov = {}, {}, {}
    for unit in ("post", "comment"):
        for label, group in groups_list():
            arms, _ = arms_for(D, group, unit)
            for arm, keys in arms.items():
                c = collections.Counter()
                for key in counted_items(D, keys):
                    c["threads"] += 1
                    seen, usable = set(), []
                    for r in sorted(D.replies.get(key, []), key=lambda r: (r["t"], r["id"] or "")):
                        c["direct_replies"] += 1
                        if not r["full"]:
                            c["no_text_id_only_row"] += 1; continue
                        if r["why"] in ("deleted", "removed_body") or r["body"] is None:
                            c["removed_or_deleted"] += 1; continue
                        if r["ah"] in seen:
                            c["not_first_reply_of_account"] += 1; continue
                        seen.add(r["ah"])
                        if r["id"] not in texts:
                            ct = cleaner.clean(r["body"])
                            texts[r["id"]] = ct if n_words(ct) >= RS1_MIN_WORDS else None
                        if texts[r["id"]] is None:
                            c["under_8_words"] += 1; continue
                        c["usable"] += 1
                        usable.append((r["id"], r["out"]))
                    if len(usable) >= RS1_MIN_REPLIES:
                        c["eligible_threads"] += 1
                        if len(usable) > RS1_MAX_REPLIES:
                            pick = rng_for("rs1sample", key).choice(len(usable), RS1_MAX_REPLIES, replace=False)
                            usable = [usable[k] for k in sorted(pick)]
                        sel[key] = usable
                cov[(unit, label, arm)] = c
    texts = {k: v for k, v in texts.items() if v is not None}
    need = {rid for v in sel.values() for rid, _ in v}
    texts = {k: v for k, v in texts.items() if k in need}
    log(f"RS1: {len(sel):,} eligible threads, {len(texts):,} reply texts to embed")
    return sel, texts, cov


class Embedder:
    def __init__(self, model=MODEL, revision=None, threads=None, batch=64, cache=None, log=print):
        import torch
        from huggingface_hub import snapshot_download
        from sentence_transformers import SentenceTransformer
        if threads:
            torch.set_num_threads(threads)
        path = snapshot_download(model, revision=revision,   # PyTorch weights only; skip the ONNX/OpenVINO/TF copies
                                 ignore_patterns=["onnx/*", "openvino/*", "*.h5", "*.msgpack", "*.ot", "rust_model*"])
        self.revision = os.path.basename(os.path.normpath(path))
        self.model_name = model
        self.m = SentenceTransformer(path, device="cpu")
        self.batch = batch
        self.cache = cache
        self.vecs = {}
        if cache and os.path.exists(cache):
            z = np.load(cache, allow_pickle=False)
            if str(z["revision"]) == self.revision and "model" in z.files and str(z["model"]) == model:
                self.vecs = dict(zip(z["ids"].tolist(), z["E"]))
                log(f"embedding cache: {len(self.vecs):,} vectors reused")
        self.log = log
        self.max_seq_length = int(self.m.max_seq_length)

    def encode(self, texts_by_id, save_every=20000):
        todo = [k for k in texts_by_id if k not in self.vecs]
        t0 = time.time()
        for s in range(0, len(todo), save_every):
            chunk = todo[s:s + save_every]
            E = self.m.encode([texts_by_id[k] for k in chunk], batch_size=self.batch, normalize_embeddings=True,
                              convert_to_numpy=True, show_progress_bar=False)
            self.vecs.update(zip(chunk, E.astype(np.float32)))
            self.save()
            el = time.time() - t0
            self.log(f"embedded {s + len(chunk):,}/{len(todo):,} in {el:.0f} s ({(s + len(chunk)) / max(el, 1e-9):.1f} texts/s)")
        return time.time() - t0, len(todo)

    def save(self):
        if not self.cache:
            return
        ids = list(self.vecs)
        tmp = self.cache + ".tmp.npz"
        np.savez(tmp, ids=np.array(ids), E=np.stack([self.vecs[k] for k in ids]) if ids else np.zeros((0, 1), np.float32),
                 revision=np.array(self.revision), model=np.array(self.model_name))
        os.replace(tmp, self.cache)


def rs1_thread_records(D, sel, emb_of, cut=COTEXT_CUT):
    """Per eligible thread: the four statistics and the outsider/regular pair medians (no baseline yet)."""
    rec = {}
    for key, lst in sel.items():
        E = np.stack([emb_of(rid) for rid, _ in lst])
        st = sim_stats(pair_sims(E), cut)
        g, gp = gkeys(D, key)
        st.update(gkey=g, gkey_proxy=gp, sub=D.items[key]["sub"], n_scored=len(lst),
                  n_outsider=sum(1 for _, o in lst if o is True))
        og = group_pair_medians(E, [o for _, o in lst])
        if og:
            st["outsider_pair_median"], st["regular_pair_median"] = og
            st["outsider_minus_regular"] = og[0] - og[1]
        rec[key] = st
    return rec


def rs1_add_baselines(rec, sel, emb_of, D, cut=COTEXT_CUT):
    by_sub = collections.defaultdict(list)
    for key in sorted(sel):
        by_sub[D.items[key]["sub"]].append([rid for rid, _ in sel[key]])
    base = {}
    for sub, ths in by_sub.items():
        base[sub] = sub_baseline(ths, emb_of, rng_for("rs1base", sub), RS1_BASELINE_PAIRS, cut)
    for key, st in rec.items():
        b = base.get(st["sub"])
        for s in RS1_STATS:
            st["diff_" + s] = None if b is None else st[s] - b[s]
    return base


def share_ci_by_sub(recs, field, nboot=NBOOT, tag="share"):
    """Share of threads with field > 0, with a sub-cluster bootstrap interval."""
    vals = [(r["sub"], r[field]) for r in recs if r.get(field) is not None]
    if not vals:
        return {"threads": 0}
    subs = sorted({s for s, _ in vals}); si = {s: k for k, s in enumerate(subs)}
    pos = np.zeros(len(subs)); cnt = np.zeros(len(subs))
    for s, v in vals:
        cnt[si[s]] += 1; pos[si[s]] += (v > 0) + 0.5 * (v == 0)
    rng = rng_for(tag)
    idx = rng.integers(0, len(subs), (nboot, len(subs)))
    with np.errstate(divide="ignore", invalid="ignore"):
        d = pos[idx].sum(1) / cnt[idx].sum(1)
    return {"threads": len(vals), "subs": len(subs), "share_positive": round(float(pos.sum() / cnt.sum()), 4),
            "ci95_subs": ci95(d)}


def rs1_tables(D, sel, rec, cov, nboot=NBOOT, log=print):
    res = {}
    for unit in ("post", "comment"):
        per_group = {}
        for label, group in groups_list():
            arms, _ = arms_for(D, group, unit)
            row = {"arms": {}}
            th = {}
            for arm, keys in arms.items():
                ck = counted_items(D, keys)
                recs = [rec[k] for k in ck if k in rec]
                th[arm] = recs
                c = cov[(unit, label, arm)]
                dr = c["direct_replies"]
                row["arms"][arm] = {
                    "threads": c["threads"], "eligible_threads": c["eligible_threads"],
                    "eligible_share": round(c["eligible_threads"] / c["threads"], 4) if c["threads"] else None,
                    "direct_replies": dr,
                    "share_of_direct_replies_with_usable_text": round(c["usable"] / dr, 4) if dr else None,
                    "reply_drops": {k: c[k] for k in ("no_text_id_only_row", "removed_or_deleted",
                                                      "not_first_reply_of_account", "under_8_words")},
                    "eligible_threads_with_baseline": sum(1 for r in recs if r.get("diff_sim_median") is not None),
                    "subs": len({r["sub"] for r in recs}),
                    "top_sub_share_of_eligible_threads": round(collections.Counter(r["sub"] for r in recs).most_common(1)[0][1] / len(recs), 4) if recs else None,
                    "top5_subs_share_of_eligible_threads": round(sum(c for _, c in collections.Counter(r["sub"] for r in recs).most_common(5)) / len(recs), 4) if recs else None,
                    "distributions": describe(recs, RS1_ALL),
                    "outsider_vs_regular_within_thread": {
                        "outsider_pair_median": quantiles([r.get("outsider_pair_median") for r in recs]),
                        "regular_pair_median": quantiles([r.get("regular_pair_median") for r in recs]),
                        "outsider_minus_regular": quantiles([r.get("outsider_minus_regular") for r in recs]),
                        "share_threads_outsider_pairs_more_alike": share_ci_by_sub(
                            recs, "outsider_minus_regular", nboot, f"rs1|{unit}|{label}|{arm}|ovr")}}
            tag = f"rs1|{unit}|{label}"
            row["vis_on_vs_inv_on"] = compare(th["vis_on"], th["inv_on"], RS1_ALL, tag, nboot)
            if unit == "comment":
                row["vis_on_vs_inv_on_size_proxy"] = compare(th["vis_on"], th["inv_on"], RS1_ALL, tag + "|proxy",
                                                             nboot, key="gkey_proxy")
                row["vis_on_vs_inv_on_size_proxy"]["label"] = m1.SIZE_PROXY_NOTE
            per_group[label] = (row, th)
            res[tag] = row
        pth = per_group["placebo_pool"][1]
        for label, _ in groups_list(False):
            row, th = per_group[label]
            for arm in ("vis_on", "inv_on"):
                row[f"{arm}_target_vs_placebo_pool"] = compare(th[arm], pth[arm], RS1_ALL,
                                                               f"rs1|{unit}|{label}|{arm}|vsplacebo", nboot)
        log(f"RS1 tables done: {unit}")
    return res


# ---------------------------------------------------------------- P1 same-poster contrast (code only; no input yet)
def p1_window(t):
    return (int(t) - P1_WINDOW0) // P1_WINDOW


def p1_kind(row, tiers=P1_TIERS):
    """A P1 pass post row -> ("target", name) | ("placebo", name) | ("control", None) | (None, reason).
    Row fields: kw (kwfilter tags, matched on the pod; no text leaves the pod) and vis (names whose bare search token
    is in title or body, step-zero tokenisation)."""
    tags = row.get("kw") or []
    vis = set(row.get("vis") or [])
    named = (m1.name_prefixes(tags) & set(m1.NAMES)) | (vis & set(m1.NAMES))
    if not named:
        return "control", None
    tg = [nm for nm in m1.TARGETS if nm in vis and m1.tier(nm, tags) in tiers]
    pl = [nm for nm in m1.PLACEBOS if nm in vis and m1.tier(nm, tags) in tiers]
    if tg and not pl:
        return "target", tg[0] if len(tg) == 1 else ",".join(tg)
    if pl and not tg:
        return "placebo", pl[0] if len(pl) == 1 else ",".join(pl)
    return None, "names_both_or_off_tier"


def p1_post_record(p, botlist_hashes=frozenset(), item_range=None, drops=None):
    """One P1 pass post row -> record without the outcome, or None (reason counted in drops)."""
    drops = drops if drops is not None else collections.Counter()
    t = int(p.get("created_utc") or 0)
    sub = (p.get("subreddit") or "").lower()
    ah = p.get("ah")
    if ah in (None, ""):
        drops["deleted_author"] += 1; return None
    if ah in botlist_hashes:
        drops["utility_bot"] += 1; return None
    if p.get("distinguished") == "moderator":
        drops["mod_distinguished"] += 1; return None
    if sub in m1.FEUD:
        drops["feud_sub"] += 1; return None
    if m1.touches_seal(t):
        drops["touches_seal"] += 1; return None
    if item_range and not (item_range[0] <= t < item_range[1]):
        drops["outside_item_range"] += 1; return None
    kind, name = p1_kind(p)
    if kind is None:
        drops[name] += 1; return None
    return dict(id="t3_" + p["id"], poster=ah, sub=sub, t=t, window=p1_window(t), kind=kind, name=name,
                outsider=False, outsider_comments=0, unknown=0, outsider_accounts=set(), comments_checked=0)


def p1_add_outcomes(by_id, comments, index, botlist_hashes=frozenset(), follow_h=m1.FOLLOW_H):
    """Fill the outcome of the records in by_id (post id -> record) from top-level comment rows: at least one
    comment within 7 days by an account new to the sub (index.new_to_sub); the poster's own comments, moderator
    comments and utility bots excluded. -> number of comments checked."""
    n = 0
    for c in comments:
        r = by_id.get(c.get("link_id"))
        if r is None:
            continue
        if c.get("distinguished") == "moderator" or c.get("ah") in (None, "") or c.get("ah") in botlist_hashes:
            continue
        ct = int(c.get("created_utc") or 0)
        if not (0 <= ct - r["t"] <= follow_h * 3600) or c["ah"] == r["poster"]:
            continue
        n += 1
        r["comments_checked"] += 1
        o = index.new_to_sub(c["ah"], (c.get("subreddit") or r["sub"]).lower(), ct)
        if o is None:
            r["unknown"] += 1
        elif o:
            r["outsider_comments"] += 1; r["outsider_accounts"].add(c["ah"]); r["outsider"] = True
    return n


def p1_posts(posts, comments, index, botlist_hashes=frozenset(), follow_h=m1.FOLLOW_H, item_range=None):
    """posts: P1 pass rows {id, created_utc, subreddit, ah, kw, vis, distinguished}; comments: top-level comments
    {created_utc, subreddit, ah, link_id, distinguished}. -> list of post records with the outcome, drops."""
    drops = collections.Counter()
    out = [r for r in (p1_post_record(p, botlist_hashes, item_range, drops) for p in posts) if r is not None]
    p1_add_outcomes({r["id"]: r for r in out}, comments, index, botlist_hashes, follow_h)
    return out, drops


def p1_selected(recs):
    """Ids of every post some P1 comparison uses (each target, and the placebo pool). Selection does not depend on
    the outcome, so outcomes are needed for these posts only."""
    ids = set()
    for nm in m1.TARGETS:
        ids |= {r["id"] for r, _ in p1_select(recs, "target", nm)}
    ids |= {r["id"] for r, _ in p1_select(recs, "placebo", set(m1.PLACEBOS))}
    return ids


def p1_pooled(months, read_posts, read_comments, open_index, botlist=None, log=print):
    """Pool several months for P1 (design 9.5 pools E3-W3). read_posts(month) / read_comments(month) yield that
    month's P1 pass rows (author hash as int); open_index(month) returns that month's new-to-sub index, opened in
    turn and let go, as m1_sep.py --months does. A post counts only when its 7-day follow window ends inside its
    month (its comments are in that month's file). Streaming, in three passes, so that control posts are kept only
    in (poster, window) pairs that also hold a naming post (no other post can be eligible). 14-day windows may span two months. -> (records, drops, per-month
    info)."""
    ranges = {m: m1.month_bounds(m)[:2] for m in months}
    bh = frozenset()
    if botlist:
        ix0 = open_index(months[0])
        bh = frozenset(ix0.author_hash(b) for b in botlist)   # the study salt: the same hash in every month
        del ix0
    info = {m: {} for m in months}
    namers = set()                                    # pass 1: (poster, 14-day window) pairs holding a naming post
    for m in months:
        d0 = collections.Counter()
        for p in read_posts(m):
            r = p1_post_record(p, bh, ranges[m], d0)
            if r is not None and r["kind"] in ("target", "placebo"):
                namers.add((r["poster"], r["window"]))
        info[m]["post_drops_all_posters"] = dict(d0)
    log(f"P1: {len(namers):,} poster-windows with a naming post ({len({p for p, _ in namers}):,} posters)")
    recs, drops = [], collections.Counter()           # pass 2: their naming and control posts
    for m in months:
        n0 = len(recs)
        for p in read_posts(m):
            if (p.get("ah"), p1_window(int(p.get("created_utc") or 0))) not in namers:
                continue                              # no naming post in that window: cannot be eligible
            r = p1_post_record(p, bh, ranges[m], drops)
            if r is not None:
                r["month"] = m
                recs.append(r)
        info[m]["posts_of_naming_posters"] = len(recs) - n0
    sel = p1_selected(recs)
    log(f"P1: {len(recs):,} posts by naming posters, {len(sel):,} used by some comparison")
    for m in months:                                  # pass 3: outcomes, with that month's index
        ix = open_index(m)
        by_id = {r["id"]: r for r in recs if r["month"] == m and r["id"] in sel}
        n = p1_add_outcomes(by_id, read_comments(m), ix, bh)
        info[m].update(selected_posts=len(by_id), comments_checked=n, index=getattr(ix, "label", type(ix).__name__))
        log(f"P1 {m}: {len(by_id):,} selected posts, {n:,} top-level comments checked")
        del ix
    return recs, drops, info


def p1_select(recs, name_kind, name):
    """Eligible posters for one comparison (kind "target"/"placebo", name or a set of names): in some 14-day
    window at least one naming post and at least one control post. Up to 5 naming and 5 control posts per poster,
    drawn with the frozen seed (the control draw is the same whatever the comparison). -> list of (record, arm)."""
    names = {name} if isinstance(name, str) else set(name)
    by_pw = collections.defaultdict(lambda: ([], []))
    for r in recs:
        if r["kind"] == name_kind and r["name"] in names:
            by_pw[(r["poster"], r["window"])][0].append(r)
        elif r["kind"] == "control":
            by_pw[(r["poster"], r["window"])][1].append(r)
    per_poster = collections.defaultdict(lambda: ([], []))
    for (poster, w), (nm_, ct) in by_pw.items():
        if nm_ and ct:
            per_poster[poster][0].extend(nm_); per_poster[poster][1].extend(ct)
    out = []
    for poster in sorted(per_poster, key=str):
        nm_, ct = per_poster[poster]
        nm_ = sorted(nm_, key=lambda r: r["id"]); ct = sorted(ct, key=lambda r: r["id"])
        if len(nm_) > P1_MAX_PER_KIND:
            pick = rng_for("p1name", poster, name_kind).choice(len(nm_), P1_MAX_PER_KIND, replace=False)
            nm_ = [nm_[k] for k in sorted(pick)]
        if len(ct) > P1_MAX_PER_KIND:
            pick = rng_for("p1ctrl", poster).choice(len(ct), P1_MAX_PER_KIND, replace=False)
            ct = [ct[k] for k in sorted(pick)]
        out += [(r, 1) for r in nm_] + [(r, 0) for r in ct]
    return out


def p1_mh(sel, stratum):
    """Per-poster MH pieces. stratum(rec) -> key within the poster (sub, or sub group). -> {poster: [num, den]},
    and the matched counts."""
    st = collections.defaultdict(lambda: [0, 0, 0, 0])
    for r, arm in sel:
        s = st[(r["poster"], stratum(r))]
        if arm:
            s[0] += r["outsider"]; s[1] += 1
        else:
            s[2] += r["outsider"]; s[3] += 1
    per = collections.defaultdict(lambda: [0.0, 0.0])
    m = collections.Counter()
    for (poster, _), (a, n1, b, n0) in st.items():
        if n1 and n0:
            N = n1 + n0
            per[poster][0] += a * n0 / N; per[poster][1] += b * n1 / N
            m["naming_threads"] += n1; m["control_threads"] += n0
            m["naming_with_outsider"] += a; m["control_with_outsider"] += b
        else:
            m["threads_unmatched"] += n1 + n0
    m["posters_matched"] = len(per)
    return dict(per), m


def p1_counts(sel):
    posters = collections.Counter(r["poster"] for r, _ in sel)
    accts = set()
    for r, _ in sel:
        accts |= r["outsider_accounts"]
    n = len(sel)
    return {"posters": len(posters), "threads_naming": sum(1 for _, a in sel if a),
            "threads_control": sum(1 for _, a in sel if not a), "outsider_accounts": len(accts),
            "top_poster_share_of_threads": round(posters.most_common(1)[0][1] / n, 4) if n else None,
            "outsider_flag_unknown_comments": sum(r["unknown"] for r, _ in sel)}


def run_p1(recs, nboot=NBOOT, subgroup=None):
    """recs from p1_posts. Primary: poster x sub strata; second: poster x sub group (needs subgroup(sub))."""
    versions = {"same_sub": lambda r: r["sub"]}
    if subgroup is not None:
        versions["any_sub_by_sub_group"] = lambda r: subgroup(r["sub"])
    pl_sel = p1_select(recs, "placebo", set(m1.PLACEBOS))
    res = {"note": "secondary (design 9.5 P1); a ceiling on the search effect, not a measure of it",
           "tiers_used": list(P1_TIERS), "tiers_note": "on-topic tiers as a PROVISIONAL stand-in for the primary tier "
                                                       "cells of design 6.2 (precision table not frozen yet)",
           "placebo_pool": {"counts": p1_counts(pl_sel)}, "targets": {}}
    if subgroup is None:
        res["any_sub_by_sub_group"] = "not available: similar-sub groups (design 8.2) not frozen"
    for vname, strat in versions.items():
        pper, pm = p1_mh(pl_sel, strat)
        res["placebo_pool"][vname] = dict(pm)
        res["placebo_pool"][vname]["rr_mh"] = (round(sum(v[0] for v in pper.values()) / sum(v[1] for v in pper.values()), 4)
                                               if pper and sum(v[1] for v in pper.values()) > 0 else None)
    for nm in m1.TARGETS:
        sel = p1_select(recs, "target", nm)
        row = {"primary_target": nm in PRIMARY_TARGETS, "counts": p1_counts(sel)}
        enough = (row["counts"]["posters"] >= P1_MIN_POSTERS and row["counts"]["threads_naming"] >= P1_MIN_THREADS
                  and row["counts"]["threads_control"] >= P1_MIN_THREADS)
        pc = res["placebo_pool"]["counts"]
        p_enough = (pc["posters"] >= P1_MIN_POSTERS and pc["threads_naming"] >= P1_MIN_THREADS
                    and pc["threads_control"] >= P1_MIN_THREADS)
        for vname, strat in versions.items():
            tper, tm = p1_mh(sel, strat)
            pper, _ = p1_mh(pl_sel, strat)
            v = {"matched": dict(tm)}
            if not enough:
                v["note"] = (f"counts only: needs {P1_MIN_POSTERS} eligible posters and {P1_MIN_THREADS} threads of "
                             "each kind (design 9.5)")
                row[vname] = v; continue
            posters = sorted(set(tper) | set(pper), key=str)
            pi = {p: k for k, p in enumerate(posters)}
            T = np.zeros((len(posters), 2)); P = np.zeros((len(posters), 2))
            for p, (a, b) in tper.items():
                T[pi[p]] = (a, b)
            for p, (a, b) in pper.items():
                P[pi[p]] = (a, b)
            rr_t = T[:, 0].sum() / T[:, 1].sum() if T[:, 1].sum() > 0 else None
            rr_p = P[:, 0].sum() / P[:, 1].sum() if P[:, 1].sum() > 0 else None
            idx = rng_for("p1", nm, vname).integers(0, len(posters), (nboot, len(posters)))
            with np.errstate(divide="ignore", invalid="ignore"):
                dt = T[idx, 0].sum(1) / T[idx, 1].sum(1)
                dp = P[idx, 0].sum(1) / P[idx, 1].sum(1)
                dr = dt / dp
            v.update(rr_mh=None if rr_t is None else round(float(rr_t), 4), ci95_posters=ci95(dt),
                     placebo_rr_mh=None if rr_p is None else round(float(rr_p), 4))
            if p_enough and rr_t is not None and rr_p:
                v["target_over_placebo"] = round(float(rr_t / rr_p), 4)
                v["target_over_placebo_ci95_posters"] = ci95(dr)
                v["target_over_placebo_one_sided_95_lower"] = (round(float(np.quantile(dr[np.isfinite(dr)], 0.05)), 4)
                                                               if np.isfinite(dr).any() else None)
            else:
                v["target_over_placebo"] = "not available: placebo pool below the minimum or no finite ratio"
            row[vname] = v
        res["targets"][nm] = row
    return res


def p1_folder_check(base):
    """Raise P1InputMissing unless base holds the kwp1.py output (p1/posts and p1/toplevel)."""
    if not base:
        raise P1InputMissing(P1_MISSING_MSG.format(what="no --p1-base given"))
    m1.check_base(base)
    missing = [s for s in ("p1/posts", "p1/toplevel")
               if not os.path.isdir(os.path.join(base, s)) or not any(f.endswith(".jsonl.zst") for f in os.listdir(os.path.join(base, s)))]
    if missing:
        raise P1InputMissing(P1_MISSING_MSG.format(what=", ".join(os.path.join(base, s) for s in missing)))


def p1_rows(base, stream):
    """Rows of one kwp1.py stream, author hash as an int (the first-seen index's form)."""
    for d in m1.guarded(m1.file_source(base), stream):
        d["ah"] = int(d["ah"], 16) if d.get("ah") else None
        yield d


def p1_from_folder(base, index, botlist_hashes=frozenset(), item_range=None):
    """One month's kwp1.py output folder. Raises P1InputMissing."""
    p1_folder_check(base)
    return p1_posts(list(p1_rows(base, "p1/posts")), p1_rows(base, "p1/toplevel"), index, botlist_hashes,
                    item_range=item_range)


# ---------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser(description="TS1 / RS1 / P1 (design 9.5), development look")
    ap.add_argument("--month", default="2026-09")
    ap.add_argument("--base", default=None, help="one month's filter folder")
    ap.add_argument("--out", required=True)
    ap.add_argument("--private-terms", default=os.path.expanduser("~/kwstudy/m1_private_terms.json"))
    ap.add_argument("--index", default=None, help="first-seen index module (FILE.py with open_index)")
    ap.add_argument("--utility-bots", default=None)
    ap.add_argument("--expect-terms-sha256", default=None)
    ap.add_argument("--expect-cfg-sha256", default=None)
    ap.add_argument("--expect-bots-sha256", default=None)
    ap.add_argument("--measure", choices=["ts1", "rs1", "both", "time-embed", "p1"], default="both")
    ap.add_argument("--time-sample", type=int, default=500, help="time-embed: number of RS1 texts to embed")
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--model-revision", default=None, help="Hugging Face revision (commit sha) to pin")
    ap.add_argument("--threads", type=int, default=None)
    ap.add_argument("--batch", type=int, default=64)
    ap.add_argument("--max-embed-hours", type=float, default=6.0,
                    help="rs1/both: time a sample first (--time-sample texts) and skip RS1 if the full run would take longer")
    ap.add_argument("--p1-base", default=None, help="kwp1.py output folder (P1, one month)")
    ap.add_argument("--p1-base-root", default=None, help="folder holding <YYYY-MM> kwp1.py outputs (P1, --months)")
    ap.add_argument("--months", default=None, help="YYYY-MM,YYYY-MM,... (P1 only: pool these months)")
    ap.add_argument("--nboot", type=int, default=NBOOT)
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    log_path = os.path.join(a.out, "run.log")

    def log(msg):
        line = f"{datetime.datetime.now().strftime('%H:%M:%S')} {msg}"
        print(line, flush=True)
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")

    t_start = time.time()
    cfg, anchors, info = m1.load_config(a.private_terms)
    info_cfg = dict(info)
    for want, have, what in ((a.expect_terms_sha256, info["terms_file_sha256"], "private terms file"),
                             (a.expect_cfg_sha256, info["cfg_sha256"], "term configuration")):
        if want and want != have:
            sys.exit(f"{what} sha256 {have} does not match the frozen {want}; stopping")
    botlist, bot_sha = m1.load_bot_list(a.utility_bots)
    if a.expect_bots_sha256 and bot_sha != a.expect_bots_sha256:
        sys.exit(f"utility-bot list sha256 {bot_sha} does not match the frozen {a.expect_bots_sha256}; stopping")
    index = None if a.measure == "p1" else m1.load_index(a.index, a.month)   # P1 opens each month's index itself
    if getattr(index, "coverage_biased", False):
        log("WARNING: no first-seen index; outsider flags are coverage-biased, do not read them")

    if a.measure == "p1":
        months = [m.strip() for m in a.months.split(",")] if a.months else [a.month]
        try:
            if a.months:
                if not a.p1_base_root:
                    raise P1InputMissing(P1_MISSING_MSG.format(what="--months given without --p1-base-root"))
                bases = {m: os.path.join(a.p1_base_root, m) for m in months}
            else:
                bases = {a.month: a.p1_base}
            for m in months:
                p1_folder_check(bases[m])
        except P1InputMissing as e:
            log(str(e))
            sys.exit(2)
        log(f"P1 start: months {','.join(months)}")

        def open_ix(m):
            ix = m1.load_index(a.index, m)
            if getattr(ix, "coverage_biased", False):
                log("WARNING: no first-seen index; outsider flags are coverage-biased, do not read them")
            return ix
        recs, drops, info = p1_pooled(months, lambda m: p1_rows(bases[m], "p1/posts"),
                                      lambda m: p1_rows(bases[m], "p1/toplevel"), open_ix, botlist, log)
        res = run_p1(recs, a.nboot)
        res.update(label="DEVELOPMENT DATA - P1 secondary, not a registered test",
                   source_idea="Pote, Elmas, Flammini, Menczer (2025), ICWSM 19, arXiv:2410.19272 (ideas only; no code used)",
                   months=months, per_month=info, post_drops=dict(drops),
                   outcome="post drew >= 1 top-level comment within 7 days from an account new to the sub (28-day first-seen index)",
                   index=a.index, generated=datetime.datetime.now().isoformat(timespec="seconds"),
                   frozen=dict(info_cfg, utility_bots={"file_sha256": bot_sha} if botlist is not None else "none"))
        with open(os.path.join(a.out, "pote_p1.json"), "w", encoding="utf-8") as fh:
            json.dump(res, fh, indent=1, default=str)
        log(f"P1 done in {time.time() - t_start:.0f} s; wrote pote_p1.json")
        return

    base = a.base or os.path.expanduser(f"~/socialscope_data/dumps/kwstudy/{a.month}")
    m1.check_base(base)
    log(f"pote measures start: {a.measure}, month {a.month} (development look; read-only on dumps)")
    D = load([(a.month, m1.file_source(base), index)], cfg, botlist, log)
    with open(__file__, "rb") as fh:
        script_sha = m1.sha256_bytes(fh.read())
    with open(m1.__file__, "rb") as fh:
        m1_sha = m1.sha256_bytes(fh.read())
    common = {"label": "DEVELOPMENT DATA - description only (design 9.5); no p-value, no verdict",
              "source_idea": "Pote, Elmas, Flammini, Menczer (2025), ICWSM 19, arXiv:2410.19272 (ideas only; no code used)",
              "month": a.month, "months_read": D.month_log, "matching": MATCHING_LABEL,
              "outsider_flag": {"source": "; ".join(D.labels), "coverage_biased": D.biased},
              "arms": "vis_on (post-exposed) and inv_on (strict) as in m1_sep v3; one counted item per thread; feud subs out",
              "frozen": dict(info, script_sha256=script_sha, m1_sep_sha256=m1_sha,
                             utility_bots={"file_sha256": bot_sha} if botlist is not None else "suffix fallback"),
              "params": {"seed": SEED, "nboot": a.nboot, "min_arm": MIN_ARM, "follow_hours": m1.FOLLOW_H}}

    if a.measure in ("ts1", "both"):
        res = dict(common, measure="TS1 reply-timing shape",
                   params=dict(common["params"], min_replies=TS1_MIN_REPLIES, fast_gap_s=TS1_FAST_GAP,
                               min_outsider_replies_for_outsider_stats=TS1_MIN_OUTSIDERS,
                               burstiness="(s - m) / (s + m), s population sd of gaps"),
                   comparisons="p_a_exceeds_b = chance a value from the first arm exceeds a matched second-arm thread's "
                               "(ties half); 95% interval from resampling subs",
                   tables=ts1_tables(D, a.nboot, log))
        res["generated"] = datetime.datetime.now().isoformat(timespec="seconds")
        with open(os.path.join(a.out, "pote_ts1.json"), "w", encoding="utf-8") as fh:
            json.dump(res, fh, indent=1, default=str)
        log("wrote pote_ts1.json")

    if a.measure in ("rs1", "both", "time-embed"):
        cleaner = Cleaner(cfg, anchors)
        sel, texts, cov = rs1_select(D, cleaner, log)
        emb = Embedder(a.model, a.model_revision, a.threads, a.batch,
                       cache=os.path.join(a.out, "rs1_embcache_PRIVATE.npz") if a.measure != "time-embed" else None, log=log)
        if a.measure == "time-embed":
            ids = sorted(texts)
            pick = rng_for("timesample").choice(len(ids), min(a.time_sample, len(ids)), replace=False)
            sample = {ids[k]: texts[ids[k]] for k in pick}
            el, n = emb.encode(sample, save_every=10 ** 9)
            words = [n_words(v) for v in sample.values()]
            rep = {"texts": n, "seconds": round(el, 1), "texts_per_s": round(n / el, 2) if el else None,
                   "texts_to_embed_full_run": len(texts), "eligible_threads": len(sel),
                   "estimated_full_run_hours": round(len(texts) / (n / el) / 3600, 2) if el else None,
                   "words_per_text": quantiles(words), "model": a.model, "revision": emb.revision,
                   "max_seq_length": emb.max_seq_length, "threads": a.threads, "batch": a.batch}
            with open(os.path.join(a.out, "rs1_timing.json"), "w", encoding="utf-8") as fh:
                json.dump(rep, fh, indent=1)
            log(f"timing: {json.dumps(rep)}")
            return
        # time a small sample before the full run; stop RS1 if the estimate is over the limit
        ids = sorted(k for k in texts if k not in emb.vecs)
        if ids:
            pick = rng_for("timesample").choice(len(ids), min(a.time_sample, len(ids)), replace=False)
            sel_s = {ids[k]: texts[ids[k]] for k in pick}
            t_el, t_n = emb.encode(sel_s, save_every=10 ** 9)
            rate = t_n / t_el if t_el else float("inf")
            est_h = (len(ids) - t_n) / rate / 3600
            timing = {"sample_texts": t_n, "seconds": round(t_el, 1), "texts_per_s": round(rate, 2),
                      "texts_left": len(ids) - t_n, "estimated_hours_left": round(est_h, 2), "threads": a.threads,
                      "batch": a.batch, "model": a.model, "revision": emb.revision}
            log(f"RS1 timing sample: {json.dumps(timing)}")
            with open(os.path.join(a.out, "rs1_timing.json"), "w", encoding="utf-8") as fh:
                json.dump(timing, fh, indent=1)
            if est_h > a.max_embed_hours:
                log(f"RS1 skipped: estimated {est_h:.1f} h is over --max-embed-hours {a.max_embed_hours}")
                return
        el, n = emb.encode(texts)
        rec = rs1_thread_records(D, sel, emb.vecs.__getitem__)
        rs1_add_baselines(rec, sel, emb.vecs.__getitem__, D)
        res = dict(common, measure="RS1 within-thread reply similarity",
                   params=dict(common["params"], min_words=RS1_MIN_WORDS, min_replies=RS1_MIN_REPLIES,
                               max_replies=RS1_MAX_REPLIES, baseline_pairs_per_sub=RS1_BASELINE_PAIRS,
                               cotext_cut=COTEXT_CUT, cotext_cut_status="inherited 0.85, PROVISIONAL",
                               model=a.model, model_revision=emb.revision, max_seq_length=emb.max_seq_length,
                               masked_token=MASK),
                   embedding={"texts_embedded_this_run": n, "seconds": round(el), "texts_in_selection": len(texts)},
                   limits="similarity means 'same subject', not same side or same claim; not evidence of coordination",
                   tables=rs1_tables(D, sel, rec, cov, a.nboot, log))
        res["generated"] = datetime.datetime.now().isoformat(timespec="seconds")
        with open(os.path.join(a.out, "pote_rs1.json"), "w", encoding="utf-8") as fh:
            json.dump(res, fh, indent=1, default=str)
        log("wrote pote_rs1.json")
    log(f"done in {time.time() - t_start:.0f} s")


if __name__ == "__main__":
    main()
