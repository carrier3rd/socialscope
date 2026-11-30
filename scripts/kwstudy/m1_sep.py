"""M1 literal-string contrast, September 2026 sitewide dump: DEVELOPMENT look, not a registered test.

Runs on the server against the kwfilter output (read-only):
    ~/socialscope_data/dumps/kwstudy/2026-09/  (or $KW_BASE)
Writes aggregates only (no usernames, no texts, no per-account rows) to
    ~/socialscope_data/kwstudy_results/2026-09/m1/  (or $KW_OUT)

What it does, per name (8 targets, 4 placebo names):
  * Classifies every kept trigger item (posts: title+selftext; comments: body) by Reddit-search visibility of the
    name's assumed search token, using the step-zero rules (Nov 30 2026, post search): case-insensitive, splits on
    any non-alphanumeric character (so possessives, `_` and `-` split), no fuzzy, no substring. Forms not settled
    by step zero (plural `name+s`, camelCase glue) are AMBIGUOUS and left out of both arms.
      visible   = the token appears as a whole word
      invisible = only glued handles / misspellings / dodge spellings / other words for the same person
  * Sub exclusion: Hasan uses S1's four excluded subs; every other name uses the eight feud subs (design 6.3:
    "generic query, feud subs excluded").
  * Topic tier (design 6.2, simplified): on-topic = an anchor tag of the name, or a bare form plus a streamer
    context word with no lookalike flag. Wrong-person proxy = visible bare form with a lookalike flag (tier X).
  * Outcome: direct replies (posts: top-level comments; comments: direct replies) within 7 days, by other
    accounts, minus [deleted], AutoModerator, mod-distinguished and *bot-suffixed accounts. An OUTSIDER reply is
    one whose author has no earlier row of any kind in that sub anywhere in this filtered September data.
  * Rates with 95% intervals (item bootstrap; Wilson for proportions), reachable/unreachable ratios, the ratio
    against the pooled placebo names, a within-sub Mantel-Haenszel ratio (sub-cluster bootstrap), and the S1
    avoidance pattern (where replies land vs where mentions are, plus an account-level permutation check).

Usernames exist only in memory (as Python hashes) and are never written.
"""
import collections, datetime, glob, io, json, math, os, re, sys, time
import numpy as np
import zstandard

BASE = os.environ.get("KW_BASE", os.path.expanduser("~/socialscope_data/dumps/kwstudy/2026-09"))
OUT = os.environ.get("KW_OUT", os.path.expanduser("~/socialscope_data/kwstudy_results/2026-09/m1"))
SEED = 20260930
NBOOT = 2000
FOLLOW_H = 168                      # replies counted within 7 days of the item
T0 = int(datetime.datetime(2026, 9, 1, tzinfo=datetime.timezone.utc).timestamp())
ITEM_END = int(datetime.datetime(2026, 9, 24, tzinfo=datetime.timezone.utc).timestamp())   # items Sep 1-23 (UTC)
LB14_START = int(datetime.datetime(2026, 9, 15, tzinfo=datetime.timezone.utc).timestamp())  # look-back >= 14 days

S1_EXCL = {"destiny", "asmongold", "livestreamfail", "h3h3productions"}
FEUD = S1_EXCL | {"hasan_piker", "leftoversh3", "dggsnark", "fearand"}

TARGETS = ["hasan", "destiny", "ethan", "pakman", "profdave", "asmon", "hutch", "lonerbox"]
PLACEBOS = ["ludwig", "xqc", "pokimane", "atrioc"]

# name -> visible token, regexes on the lower-cased alnum token for each invisible kind, glued-exception regex
#   glued  : token contains the visible token but is not it (and is not an ambiguous plural/camelCase form)
#   other kinds: token (or, for "phrase", the whole text) matches
#   Dodge spellings / nicknames are NOT in this public file (some are insults; design 6.1 keeps them in the private
#   keyword file). They are loaded at run time from PRIVATE_TERMS: {"dodge": {name: regex}, "anchor_extra": {name: regex}}.
PRIVATE_TERMS = os.environ.get("KW_PRIVATE_TERMS", os.path.expanduser("~/kwstudy/m1_private_terms.json"))
CFG = {
    "hasan":    dict(v="hasan", misspell=r"^(?:hass+an|hasaan|hassaan)$", other=r"^(?:piker|pikers|pikerchu)$"),
    "destiny":  dict(v="destiny", other=r"^(?:dgg|bonnell?|omniliberal)$"),
    "ethan":    dict(v="ethan", other=r"^(?:h3h3\w*|h3pod\w*|teddyfresh)$"),
    "pakman":   dict(v="pakman", glue_any=True),
    "profdave": dict(v="dave", other=r"^farina$", glue_any=True),
    "asmon":    dict(v="asmongold", other=r"^(?:asmon|asmons|asmond|asmondgold|zackrawrr)$"),
    "hutch":    dict(v="hutch", glued_skip=r"^hutchins"),
    "lonerbox": dict(v="lonerbox", misspell=r"^lonrbox$", phrase=r"\blone?r\s+box\b"),
    "ludwig":   dict(v="ludwig", other=r"^ahgren$"),
    "xqc":      dict(v="xqc", other=r"^lengyel$"),
    "pokimane": dict(v="pokimane", other=r"^(?:poki|imane)$"),
    "atrioc":   dict(v="atrioc"),
}
if os.path.exists(PRIVATE_TERMS):
    with open(PRIVATE_TERMS, encoding="utf-8") as _fh:
        _P = json.load(_fh)
else:
    _P = {"dodge": {}, "anchor_extra": {}}
    print("WARNING: private terms file missing; dodge arms will be empty", file=sys.stderr)
for _n, _rx in _P.get("dodge", {}).items():
    CFG[_n]["dodge"] = _rx
for c in CFG.values():
    for k in ("misspell", "dodge", "other", "glued_skip", "phrase"):
        if k in c:
            c[k] = re.compile(c[k])

# anchor regexes (from kwfilter.py PATTERNS, tags NAME.A*, minus private nicknames), used to ask whether a REPLY
# names the target. Note: the Hasan entry includes the bare token, so it cannot separate the target from namesakes.
ANCHOR = {
    "hasan": r"\bhasan[\s_-]*(?:piker|abi)\b|\bhasanabi\w*|\bpiker\b|\bpikerchu\b|\bhasan\b",
    "destiny": r"\bdgg\b|\bdestiny\.?\s?gg\b|\bbonnell?\b|\bomni\s?liberal\b|\bdestinyhq\w*",
    "ethan": r"\bethan\s+klein\b|\bh3h3\w*|\bh3\s*pod(?:cast)?\b|\bhila\s+klein\b|\bteddy\s*fresh\b",
    "pakman": r"pakman",
    "profdave": r"\bprofessor\s*dave\b|\bdave\s+farina\b|\bprofessordave\w*",
    "asmon": r"\basmon\w*|\bzackrawrr\b",
    "hutch": r"\bhutchpol\b",
    "lonerbox": r"\blone?r\s?box\b",
    "ludwig": r"\bahgren\b|\bludwig\b",
    "xqc": r"\bxqc\w*|\bfelix\s+lengyel\b",
    "pokimane": r"\bpokimane\b|\bimane\s+anys\b",
    "atrioc": r"\batrioc\w*|\bbrandon\s+ewing\b",
}
for _n, _rx in _P.get("anchor_extra", {}).items():
    ANCHOR[_n] = ANCHOR[_n] + "|" + _rx
ANCHOR = {k: re.compile(v, re.I) for k, v in ANCHOR.items()}

TOKEN = re.compile(r"[A-Za-z0-9]+")
URL = re.compile(r"\]\([^)]*\)|https?://\S+|www\.\S+", re.I)


def glued_ok(c, low):
    """A glued handle: alphabetic, contains the token, starts with it (or anywhere for names whose handle ends with it)."""
    v = c["v"]
    if not low.isalpha() or v not in low or low == v:
        return False
    if c.get("glued_skip") and c["glued_skip"].search(low):
        return False
    return c.get("glue_any") or low.startswith(v)
CAMEL = re.compile(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|[0-9]+")

LOG_PATH = os.path.join(OUT, "run.log")
FORMS = collections.Counter()


def log(msg):
    line = f"{datetime.datetime.now().strftime('%H:%M:%S')} {msg}"
    print(line, flush=True)
    with open(LOG_PATH, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def rows(sub):
    for f in sorted(glob.glob(os.path.join(BASE, sub, "*.jsonl.zst"))):
        with open(f, "rb") as fh:   # read-only
            r = io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8")
            for line in r:
                if line.strip():
                    yield json.loads(line)


def classify(name, text):
    """-> ('visible'|'ambiguous'|'invisible'|None, set of invisible kinds)."""
    c = CFG[name]; v = c["v"]
    vis = amb = False; kinds = set()
    for m in TOKEN.finditer(text):
        raw = m.group(0); low = raw.lower()
        if low == v:
            vis = True; break
        if glued_ok(c, low):
            if low in (v + "s", v + "es"):
                amb = True; continue                       # plural: untested in step zero
            parts = [p.lower() for p in CAMEL.findall(raw)]
            if len(parts) > 1 and v in parts:
                amb = True; continue                       # camelCase glue: untested
            kinds.add("glued"); continue
        for k in ("misspell", "dodge", "other"):
            if c.get(k) and c[k].search(low):
                kinds.add(k)
    if vis:
        return "visible", set()
    if c.get("phrase") and c["phrase"].search(text):
        kinds.add("split")
    if amb:
        return "ambiguous", kinds
    if kinds:
        return "invisible", kinds
    return None, set()


def tier(name, tags):
    """A/C = on-topic; X = lookalike-flagged bare form; D = bare form alone."""
    if any(t.startswith(name + ".A") for t in tags):
        return "A"
    xflag = any(t.startswith(name + ".x_") for t in tags)
    if xflag:
        return "X"
    if "co.context" in tags:
        return "C"
    return "D"


def is_bot(a):
    al = a.lower()
    return al in ("[deleted]", "automoderator") or al.endswith("bot") or al.endswith("_bot") or al.endswith("-bot")


def wilson(k, n, z=1.96):
    if n == 0:
        return [None, None, None]
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(p, 5), round(max(0, c - h), 5), round(min(1, c + h), 5)]


def boot_means(x, rng, nboot=NBOOT):
    x = np.asarray(x, dtype=float); n = len(x)
    if n == 0:
        return np.full(nboot, np.nan)
    out = np.empty(nboot)
    step = max(1, min(nboot, int(2e7 // n)))
    for b in range(0, nboot, step):
        m = min(step, nboot - b)
        out[b:b + m] = x[rng.integers(0, n, (m, n))].mean(axis=1)
    return out


def ci(arr):
    a = np.asarray(arr); a = a[np.isfinite(a)]
    if len(a) == 0:
        return [None, None]
    return [round(float(np.percentile(a, 2.5)), 4), round(float(np.percentile(a, 97.5)), 4)]


def safe_ratio(a, b):
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.asarray(a, dtype=float) / np.asarray(b, dtype=float)
    r[~np.isfinite(r)] = np.nan
    return r


def main():
    os.makedirs(OUT, exist_ok=True)
    t_start = time.time()
    log("m1_sep start (development look; read-only on dumps)")
    names = TARGETS + PLACEBOS

    # ---------------------------------------------------------------- 1. items
    # items[key] = dict(sub, t, a(hash), unit, per-name info)
    items = {}
    s1_check = collections.Counter()
    for unit, sub in (("post", "posts/trig"), ("comment", "comments/trig")):
        n = 0
        for d in rows(sub):
            n += 1
            tags = d.get("kw") or []
            prefixes = {t.split(".")[0] for t in tags if not t.startswith(("co.", "phr.")) and ".x_" not in t}
            if unit == "post":
                text = (d.get("title") or "") + "\n" + (d.get("selftext") or "")
                key = "t3_" + d["id"]
            else:
                text = d.get("body") or ""
                key = "t1_" + d["id"]
            sr = (d.get("subreddit") or "").lower()
            text = URL.sub(" ", text)                  # link targets and bare URLs are not classified
            per = {}
            for nm in names:
                if nm not in prefixes:
                    continue                           # only items the matcher kept for this name
                cls, kinds = classify(nm, text)
                if cls is None:
                    continue
                per[nm] = (cls, tuple(sorted(kinds)), tier(nm, tags))
                if cls == "invisible" and per[nm][2] in ("A", "C"):
                    c = CFG[nm]
                    for m in TOKEN.finditer(text):
                        low = m.group(0).lower()
                        if glued_ok(c, low):
                            FORMS[(unit, nm, "glued", per[nm][2], low)] += 1
                        for k in ("misspell", "dodge", "other"):
                            if c.get(k) and c[k].search(low):
                                FORMS[(unit, nm, k, per[nm][2], low)] += 1
            # S1 cross-check against the filter's own flag (\bhasan\b outside the four subs)
            hv = per.get("hasan", (None,))[0] == "visible"
            s1_check[(unit, "mine_s1" if (hv and sr not in S1_EXCL) else "mine_not", "filter_s1" if d.get("s1") else "filter_not")] += 1
            if not per:
                continue
            items[key] = dict(sub=sr, t=int(d.get("created_utc") or 0), a=hash(d.get("author") or ""),
                              unit=unit, per=per, dist=d.get("distinguished"))
        log(f"items {unit}: {n:,} rows read, {sum(1 for v in items.values() if v['unit'] == unit):,} carry a name")

    # ---------------------------------------------------------------- 2. activity index + replies
    first = {}                                         # hash((author, sub)) -> earliest created_utc in the data
    seen_ids = set()

    def act(d, prefix):
        fid = prefix + str(d.get("id"))
        if fid in seen_ids:
            return
        seen_ids.add(fid)
        a = d.get("author")
        if not a or a == "[deleted]":
            return
        k = hash((a, (d.get("subreddit") or "").lower()))
        t = int(d.get("created_utc") or 0)
        if k not in first or t < first[k]:
            first[k] = t

    for sub, pre in (("posts/trig", "t3_"), ("posts/threads", "t3_"), ("comments/trig", "t1_"), ("comments/parents", "t1_")):
        n = 0
        for d in rows(sub):
            act(d, pre); n += 1
        log(f"activity {sub}: {n:,} rows; index {len(first):,} account-sub pairs")

    replies = []                                       # (item_key, author_hash, sub, t, mentions-bitmask or -1)
    drop = collections.Counter()
    n = 0
    for d in rows("comments/replies"):
        n += 1
        act(d, "t1_")
        it = items.get(d.get("parent_id"))
        if it is None:
            continue
        a = d.get("author") or ""
        if is_bot(a):
            drop["bot_or_deleted"] += 1; continue
        if d.get("distinguished") == "moderator":
            drop["mod_distinguished"] += 1; continue
        if hash(a) == it["a"]:
            drop["self_reply"] += 1; continue
        body = d.get("body") if d.get("full") else None
        mask = -1
        if body is not None:
            mask = 0
            for i, nm in enumerate(names):
                if nm in it["per"] and ANCHOR[nm].search(body):
                    mask |= 1 << i
        replies.append((d["parent_id"], hash(a), hash((a, (d.get("subreddit") or "").lower())),
                        int(d.get("created_utc") or 0), mask))
        if n % 500000 == 0:
            log(f"replies: {n:,} read, {len(replies):,} kept")
    log(f"replies: {n:,} read, {len(replies):,} eligible replies to name-carrying items; dropped {dict(drop)}")
    del seen_ids

    # per item: list of reply records with outsider flag
    per_item = collections.defaultdict(list)
    for key, ah, ask, t, mask in replies:
        it = items[key]
        dt = t - it["t"]
        out = first.get(ask, t) >= t                  # no earlier row by this account in this sub
        per_item[key].append((ah, out, dt, mask))
    del replies

    # ---------------------------------------------------------------- 3. arm statistics
    rng = np.random.default_rng(SEED)
    results = {"label": "DEVELOPMENT DATA - not a test of any registered prediction",
               "generated": datetime.datetime.now().isoformat(timespec="seconds"),
               "params": {"follow_hours": FOLLOW_H, "items_created": "2026-09-01..2026-09-23 UTC",
                          "lb14_items_created": "2026-09-15..2026-09-23 UTC", "nboot": NBOOT, "seed": SEED,
                          "s1_excluded": sorted(S1_EXCL), "feud_subs": sorted(FEUD)},
               "s1_crosscheck": {"|".join(k): v for k, v in s1_check.items()},
               "drops": dict(drop)}

    def excluded(nm, sub, mode):
        if mode == "s1":
            return sub in S1_EXCL
        return sub in FEUD

    def arm_members(nm, unit, window, mode):
        """Return dict arm -> list of item keys. Arms: vis_on (A/C), vis_D, vis_X, vis_excl_on, inv_on,
        inv_on:<kind> (items whose only invisible kinds include kind), amb."""
        lo = LB14_START if window == "lb14" else T0
        arms = collections.defaultdict(list)
        for key, it in items.items():
            if it["unit"] != unit or not (lo <= it["t"] < ITEM_END):
                continue
            p = it["per"].get(nm)
            if p is None:
                continue
            cls, kinds, tr = p
            on = tr in ("A", "C")
            ex = excluded(nm, it["sub"], mode)
            if cls == "ambiguous":
                arms["ambiguous"].append(key); continue
            if ex:
                if cls == "visible" and on:
                    arms["excluded_sub_visible_on"].append(key)
                elif cls == "invisible" and on:
                    arms["excluded_sub_invisible_on"].append(key)
                continue
            if cls == "visible":
                arms["vis_on" if on else ("vis_X" if tr == "X" else "vis_D")].append(key)
                if tr == "A":
                    arms["vis_A"].append(key)
            elif on:
                arms["inv_on"].append(key)
                for k in kinds:
                    arms["inv_on:" + k].append(key)
                if tr == "A":
                    arms["inv_A"].append(key)
        return arms

    def item_vecs(keys, nm_bit=None):
        """per item: n replies, n outsider replies, n late (>=24h) outsider replies, n outsider replies naming."""
        nrep, nout, nlate, nname, nbody = [], [], [], [], []
        acc_out = collections.Counter(); acc_all = set()
        sub_of = []
        for key in keys:
            r = [x for x in per_item.get(key, ()) if 0 <= x[2] <= FOLLOW_H * 3600]
            o = [x for x in r if x[1]]
            nrep.append(len(r)); nout.append(len(o))
            nlate.append(sum(1 for x in o if x[2] >= 24 * 3600))
            if nm_bit is not None:
                nb = [x for x in o if x[3] >= 0]
                nbody.append(len(nb)); nname.append(sum(1 for x in nb if x[3] & nm_bit))
            for x in r:
                acc_all.add(x[0])
            for x in o:
                acc_out[x[0]] += 1
            sub_of.append(items[key]["sub"])
        return dict(nrep=np.array(nrep), nout=np.array(nout), nlate=np.array(nlate),
                    nname=np.array(nname), nbody=np.array(nbody), acc_out=acc_out, acc_all=acc_all, subs=sub_of)

    def summarize(v, boots_store=None, tag=None):
        n = len(v["nrep"])
        if n == 0:
            return {"items": 0}
        bo = boot_means(v["nout"], rng)
        if boots_store is not None:
            boots_store[tag] = bo
        tot_out = int(v["nout"].sum()); tot_rep = int(v["nrep"].sum())
        top10 = sum(c for _, c in v["acc_out"].most_common(10))
        s = {"items": n, "items_with_reply": int((v["nrep"] > 0).sum()),
             "replies": tot_rep, "reply_accounts": len(v["acc_all"]),
             "outsider_replies": tot_out, "outsider_accounts": len(v["acc_out"]),
             "outsider_accounts_2plus_replies": sum(1 for c in v["acc_out"].values() if c >= 2),
             "outsider_per_100_items": round(100 * tot_out / n, 3),
             "outsider_per_100_items_ci": [None if x is None else round(100 * x, 3) for x in ci(bo)],
             "items_with_outsider_reply": wilson(int((v["nout"] > 0).sum()), n),
             "outsider_share_of_replies": wilson(tot_out, tot_rep),
             "outsider_accounts_per_100_items": round(100 * len(v["acc_out"]) / n, 3),
             "late_outsider_replies_24h_plus": int(v["nlate"].sum()),
             "top10_accounts_share_of_outsider_replies": round(top10 / tot_out, 4) if tot_out else None,
             "subs": len(set(v["subs"])),
             "usable": bool(n >= 30 and tot_out >= 20),
             "top5_subs_share_of_items": round(sum(c for _, c in collections.Counter(v["subs"]).most_common(5)) / n, 4),
             "top5_subs": collections.Counter(v["subs"]).most_common(5)}
        if len(v["nbody"]):
            s["outsider_replies_with_body"] = int(v["nbody"].sum())
            s["outsider_replies_naming_target"] = int(v["nname"].sum())
        return s

    def mh(vv, vu, store=None):
        """Mantel-Haenszel rate ratio over subs that have items in both arms; sub-cluster bootstrap."""
        st = collections.defaultdict(lambda: [0, 0, 0, 0])   # a (vis outsider), n1, b (inv outsider), n0
        for s, o in zip(vv["subs"], vv["nout"]):
            st[s][0] += int(o); st[s][1] += 1
        for s, o in zip(vu["subs"], vu["nout"]):
            st[s][2] += int(o); st[s][3] += 1
        S = [x for x in st.values() if x[1] > 0 and x[3] > 0]
        if not S:
            return {"strata": 0}
        S = np.array(S, dtype=float); N = S[:, 1] + S[:, 3]
        num = S[:, 0] * S[:, 3] / N; den = S[:, 2] * S[:, 1] / N
        est = num.sum() / den.sum() if den.sum() > 0 else None
        bs = []
        for _ in range(NBOOT):
            i = rng.integers(0, len(S), len(S))
            d = den[i].sum()
            bs.append(num[i].sum() / d if d > 0 else np.nan)
        if store is not None:
            store.append(np.array(bs))
        return {"strata": len(S), "vis_items": int(S[:, 1].sum()), "inv_items": int(S[:, 3].sum()),
                "usable": bool(len(S) >= 10 and S[:, 0].sum() >= 20 and S[:, 2].sum() >= 20),
                "vis_outsider": int(S[:, 0].sum()), "inv_outsider": int(S[:, 2].sum()),
                "rr_mh": None if est is None else round(float(est), 4), "ci_subcluster": ci(bs)}

    bit = {nm: 1 << i for i, nm in enumerate(names)}
    tables = {}
    boots = {}
    mh_boots = {}
    for window in ("main", "lb14"):
        for unit in ("post", "comment"):
            for nm in names:
                for mode in (("s1", "feud8") if nm == "hasan" else ("feud8",)):
                    arms = arm_members(nm, unit, window, mode)
                    row = {"arms": {}}
                    vecs = {}
                    for arm, keys in sorted(arms.items()):
                        vecs[arm] = item_vecs(keys, bit[nm])
                        row["arms"][arm] = summarize(vecs[arm], boots, (window, unit, nm, mode, arm))
                    bv, bu = boots.get((window, unit, nm, mode, "vis_on")), boots.get((window, unit, nm, mode, "inv_on"))
                    if bv is not None and bu is not None:
                        r = safe_ratio(bv, bu)
                        sv, su = row["arms"]["vis_on"], row["arms"]["inv_on"]
                        pt = (sv["outsider_replies"] / sv["items"]) / (su["outsider_replies"] / su["items"]) \
                            if su["outsider_replies"] else None
                        row["ratio_vis_on_over_inv_on"] = {"est": None if pt is None else round(pt, 4), "ci": ci(r)}
                        if "vis_A" in vecs and "inv_A" in vecs:
                            sA, uA = row["arms"]["vis_A"], row["arms"]["inv_A"]
                            ba, bb = boots[(window, unit, nm, mode, "vis_A")], boots[(window, unit, nm, mode, "inv_A")]
                            pA = (sA["outsider_replies"] / sA["items"]) / (uA["outsider_replies"] / uA["items"]) \
                                if uA["outsider_replies"] else None
                            row["ratio_tierA_only"] = {"est": None if pA is None else round(pA, 4), "ci": ci(safe_ratio(ba, bb))}
                            row["mh_within_sub_tierA_only"] = mh(vecs["vis_A"], vecs["inv_A"])
                        mhb = []
                        row["mh_within_sub"] = mh(vecs["vis_on"], vecs["inv_on"], mhb)
                        if mhb:
                            mh_boots[(window, unit, nm, mode)] = mhb[0]
                        for arm in arms:
                            if arm.startswith("inv_on:"):
                                ba = boots[(window, unit, nm, mode, arm)]
                                sa = row["arms"][arm]
                                pa = (sv["outsider_replies"] / sv["items"]) / (sa["outsider_replies"] / sa["items"]) \
                                    if sa.get("outsider_replies") else None
                                row["ratio_vis_on_over_" + arm] = {"est": None if pa is None else round(pa, 4),
                                                                   "ci": ci(safe_ratio(bv, ba))}
                    tables["|".join((window, unit, nm, mode))] = row
            # pooled placebo arms (an item visible for any placebo goes to visible)
            pv, pu = [], []
            for key, it in items.items():
                if it["unit"] != unit or not ((LB14_START if window == "lb14" else T0) <= it["t"] < ITEM_END):
                    continue
                if it["sub"] in FEUD:
                    continue
                ps = [it["per"][p] for p in PLACEBOS if p in it["per"]]
                if not ps:
                    continue
                if any(c == "ambiguous" for c, _, _ in ps):
                    continue
                if any(c == "visible" and t in ("A", "C") for c, _, t in ps):
                    pv.append(key)
                elif any(c == "invisible" and t in ("A", "C") for c, _, t in ps) and not any(c == "visible" for c, _, _ in ps):
                    pu.append(key)
            vpv, vpu = item_vecs(pv), item_vecs(pu)
            row = {"arms": {"vis_on": summarize(vpv, boots, (window, unit, "placebo_pool", "feud8", "vis_on")),
                            "inv_on": summarize(vpu, boots, (window, unit, "placebo_pool", "feud8", "inv_on"))}}
            bv, bu = boots[(window, unit, "placebo_pool", "feud8", "vis_on")], boots[(window, unit, "placebo_pool", "feud8", "inv_on")]
            sv, su = row["arms"]["vis_on"], row["arms"]["inv_on"]
            pr = (sv["outsider_replies"] / sv["items"]) / (su["outsider_replies"] / su["items"]) \
                if su.get("outsider_replies") else None
            row["ratio_vis_on_over_inv_on"] = {"est": None if pr is None else round(pr, 4), "ci": ci(safe_ratio(bv, bu))}
            mhb = []
            row["mh_within_sub"] = mh(vpv, vpu, mhb)
            pmh = mhb[0] if mhb else None
            pmh_est = row["mh_within_sub"].get("rr_mh")
            tables["|".join((window, unit, "placebo_pool", "feud8"))] = row
            for nm in TARGETS:
                for mode in (("s1", "feud8") if nm == "hasan" else ("feud8",)):
                    k = (window, unit, nm, mode)
                    t = tables.get("|".join(k), {})
                    te = t.get("mh_within_sub", {}).get("rr_mh")
                    if k in mh_boots and pmh is not None and te is not None and pmh_est:
                        t["mh_ratio_vs_placebo_pool_mh"] = {"est": round(te / pmh_est, 4),
                                                            "ci": ci(safe_ratio(mh_boots[k], pmh))}
            # ratio of ratios: each target against the pooled placebo ratio
            rp = safe_ratio(bv, bu)
            for nm in TARGETS:
                for mode in (("s1", "feud8") if nm == "hasan" else ("feud8",)):
                    k = (window, unit, nm, mode)
                    if (k + ("vis_on",)) in boots and (k + ("inv_on",)) in boots:
                        rt = safe_ratio(boots[k + ("vis_on",)], boots[k + ("inv_on",)])
                        t = tables["|".join(k)]
                        est = t.get("ratio_vis_on_over_inv_on", {}).get("est")
                        t["ratio_of_ratios_vs_placebo_pool"] = {
                            "est": None if (est is None or pr is None) else round(est / pr, 4),
                            "ci": ci(safe_ratio(rt, rp))}
            log(f"tables done: {window} {unit}")
    results["tables"] = tables

    # ---------------------------------------------------------------- 4. S1 avoidance
    def avoidance(nm_list, unit):
        """Where visible mentions are vs where (outsider / regular) replies to them land, S1's four subs."""
        mention_in = mention_out = 0
        rep = collections.Counter()
        acc = collections.defaultdict(lambda: [0, 0])          # account -> [in excl, outside]
        for key, it in items.items():
            if it["unit"] != unit or not (T0 <= it["t"] < ITEM_END):
                continue
            if not any(nm in it["per"] and it["per"][nm][0] == "visible" for nm in nm_list):
                continue
            ex = it["sub"] in S1_EXCL
            if ex:
                mention_in += 1
            else:
                mention_out += 1
            for ah, out, dt, _ in per_item.get(key, ()):
                if not (0 <= dt <= FOLLOW_H * 3600):
                    continue
                rep[("out" if out else "reg", "in" if ex else "outside")] += 1
                if out:
                    acc[ah][0 if ex else 1] += 1
        r = {"visible_items_in_s1_subs": wilson(mention_in, mention_in + mention_out)}
        for g in ("out", "reg"):
            r[f"{'outsider' if g == 'out' else 'regular'}_replies_in_s1_subs"] = wilson(rep[(g, "in")], rep[(g, "in")] + rep[(g, "outside")])
        # account level: accounts with >= 3 outsider replies; how many have none in the four subs, vs permutation
        ks = [(a, b) for a, b in acc.values() if a + b >= 3]
        tot_in = sum(a for a, b in acc.values()); tot = sum(a + b for a, b in acc.values())
        obs = sum(1 for a, b in ks if a == 0)
        if ks and tot:
            pool = np.array([1] * tot_in + [0] * (tot - tot_in))
            sims = []
            sizes = [a + b for a, b in ks]
            for _ in range(500):
                rng.shuffle(pool)
                pos = 0; c = 0
                for sz in sizes:
                    if pool[pos:pos + sz].sum() == 0:
                        c += 1
                    pos += sz
                sims.append(c)
            r["accounts_3plus_outsider_replies"] = len(ks)
            r["of_them_none_in_s1_subs"] = obs
            r["expected_none_if_location_random"] = round(float(np.mean(sims)), 2)
            r["expected_ci"] = [float(np.percentile(sims, 2.5)), float(np.percentile(sims, 97.5))]
        else:
            r["accounts_3plus_outsider_replies"] = len(ks)
        return r

    av = {}
    for unit in ("post", "comment"):
        for label, lst in (("hasan", ["hasan"]), ("destiny", ["destiny"]), ("placebo_pool", PLACEBOS),
                           ("ludwig", ["ludwig"]), ("xqc", ["xqc"]), ("pokimane", ["pokimane"]), ("atrioc", ["atrioc"])):
            av[f"{unit}|{label}"] = avoidance(lst, unit)
    results["s1_avoidance"] = av
    log("avoidance done")

    # ---------------------------------------------------------------- 5. descriptives
    desc = collections.Counter()
    for it in items.values():
        for nm, (cls, kinds, tr) in it["per"].items():
            desc[f"{it['unit']}|{nm}|{cls}|{tr}"] += 1
            for k in kinds:
                desc[f"{it['unit']}|{nm}|{cls}|kind:{k}"] += 1
    results["item_classes_all_september"] = dict(sorted(desc.items()))
    # invisible token forms on on-topic items (word forms only; top 12 per unit/name/kind/tier)
    grp = collections.defaultdict(list)
    for (unit, nm, k, tr, low), c in FORMS.items():
        grp[f"{unit}|{nm}|{k}|tier{tr}"].append((low, c))
    results["invisible_forms_on_topic"] = {g: sorted(v, key=lambda x: -x[1])[:12] for g, v in sorted(grp.items())}
    # how weak is "outsider": share of all eligible replies (any item) flagged outsider, by reply date
    by_day = collections.defaultdict(lambda: [0, 0])
    for key, lst in per_item.items():
        for ah, out, dt, _ in lst:
            day = datetime.datetime.fromtimestamp(items[key]["t"] + dt, datetime.timezone.utc).day
            by_day[day][0] += int(out); by_day[day][1] += 1
    results["outsider_share_by_reply_day"] = {d: round(a / b, 4) for d, (a, b) in sorted(by_day.items())}
    results["seconds"] = round(time.time() - t_start)
    with open(os.path.join(OUT, "m1_results.json"), "w", encoding="utf-8") as fh:
        json.dump(results, fh, indent=1, default=str)
    log(f"done in {results['seconds']} s; wrote m1_results.json")


if __name__ == "__main__":
    main()
