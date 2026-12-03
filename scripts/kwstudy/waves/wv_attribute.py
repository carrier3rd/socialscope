"""Wave attribution, server step 4 of 4 (design 9.6): wave threads, triggers, roamers, labels, aggregate report.
Dec 1 2026. Description only: no label says anyone searched, coordinated or automated anything.

  python -I wv_attribute.py WORK_DIR PASS_DIR CLUSTERS_DIR STREAMS_DIR FIRSTSEEN_PREV_DIR FIRSTSEEN_CUR_DIR OUT_DIR MONTH

STREAMS_DIR holds wv_streams.py output (one folder per source); a missing source means "not covered".
Each wave (wv_waves.py) gets exactly one label, the first that applies (constants LABELS):
  insufficient data      t0 within 12 h of the start of the usable data, or no burst (below); or an hour from
                         t0 - 12 h to the wave's end fails the completeness check (or lies outside the month)
t0 (constants v2) = the thread-level burst start: the earliest time >= the post's creation at which the wave thread
gets >= 5 distinct outsider accounts within 30 minutes. The sub-wide onset is reported as information only.
  link-traced            a Reddit pointer to the thread (link map) in [t0 - 12 h, t0]
  stream-traced          no pointer, but a chat or transcript mention in [t0 - 12 h, t0 + 120 s / 600 s]
  search-reachable only  no trigger; a search-visible name token in the thread post (written before t0); and at least
                         half of the wave's outsider accounts are roamers for that name
  untraced               none of the above
A wave whose busiest thread has fewer than 5 outsider accounts is "spread over threads" and not labelled.

Outputs (OUT_DIR):
  report.json                 aggregate tables only, every account count under 5 shown as "under 5", target beside
                              placebo everywhere; safe to quote after checking
  waves_detail_PRIVATE.json   one row per wave (sub, thread id, hours, label, flags, timing statistics, account
                              counts as cells); no account hashes; private: names subs and threads
  title_check_PRIVATE.json    the seeded sample of title matches for the hand check
"""
import hashlib, json, math, os, sys, time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wvcommon as W  # noqa: E402
import wv_clusters  # noqa: E402
import wv_streams  # noqa: E402
from wv_waves import usable_hours  # noqa: E402
from wv_outsiders import check_index  # noqa: E402

LBL_INS, LBL_LINK, LBL_STREAM, LBL_SEARCH, LBL_UNTR = range(5)


def before(C, t, t0, tol):
    """Design 9.6 "What before means": in [t0 - 12 h, t0 + tol] (tol: Reddit 0 s, chat 120 s, transcript 600 s)."""
    t = np.asarray(t, np.float64)
    return (t >= t0 - C.TRIGGER_WINDOW_S) & (t <= t0 + tol)


def wave_start(C, t, a, created):
    """t0 (constants v2, the brigade deep dive's rule): the earliest t >= the post's created_utc at which at least
    BURST_MIN_ACCOUNTS distinct outsider accounts comment in the thread within [t, t + BURST_S); t is taken at a comment
    (the burst's first). -> (t0, accounts in that window) or (None, best count in any window)."""
    t = np.asarray(t, np.int64); a = np.asarray(a)
    if created is not None:
        m = t >= int(created); t, a = t[m], a[m]
    o = np.argsort(t, kind="stable"); t, a = t[o], a[o]
    best, j = 0, 0
    for i in range(len(t)):
        while j < len(t) and t[j] < t[i] + C.BURST_S:
            j += 1
        n = len(set(a[i:j].tolist()))
        if n >= C.BURST_MIN_ACCOUNTS:
            return int(t[i]), n
        best = max(best, n)
    return None, best


def choose_label(edge, comp_ok, link_t, stream_t, search_names):
    """The first label that applies, in the fixed order."""
    if edge or not comp_ok:
        return LBL_INS
    if link_t is not None:
        return LBL_LINK
    if stream_t is not None:
        return LBL_STREAM
    if search_names:
        return LBL_SEARCH
    return LBL_UNTR


def home_cluster(C, clusters, items):
    """Fine cluster with the most items (>= HOME_MIN_ITEMS items, that cluster >= 2/5 of them); 0 = none.
    clusters: fine cluster per (account, sub) row (0 = unclustered); items: items in that sub."""
    clusters = np.asarray(clusters, np.int64); items = np.asarray(items, np.int64)
    tot = int(items.sum())
    if tot < C.HOME_MIN_ITEMS:
        return 0
    cc = np.bincount(clusters, weights=items); cc[0] = 0
    if cc.max() <= 0:
        return 0
    hc = int(np.argmax(cc))                     # ties -> lowest cluster number
    num, den = C.HOME_MIN_SHARE
    return hc if cc[hc] * den >= num * tot else 0


def roamer_flags(C, arr_cluster, named, home):
    """Roamer per name: arrivals in >= 3 fine clusters other than the home cluster (unclustered subs not counted),
    and >= 2/3 of THOSE arrivals in threads where the name was already written. named: (arrivals x names) bool."""
    arr_cluster = np.asarray(arr_cluster, np.int64)
    other = (arr_cluster > 0) & (arr_cluster != home)
    n_other = int(other.sum())
    if len(np.unique(arr_cluster[other])) < C.ROAMER_MIN_OTHER_CLUSTERS or not n_other:
        return np.zeros(named.shape[1], bool)
    num, den = C.ROAMER_MIN_NAMED_SHARE
    return named[other].sum(axis=0) * den >= num * n_other


def load_name_groups(folder=None):
    """The hash-checked name-group rules (name_groups.py)."""
    NG, have = W.load_checked(folder or os.path.dirname(os.path.abspath(__file__)), "name_groups.py",
                              "name_groups_lock.py", "name_groups")
    NG.SHA256 = have
    return NG


def load_name_check(NG, work, month):
    """Name-check answers for a month: {thread id (int): person key}, only answers that name a listed person.
    A month with no pinned file runs as version 2 (empty dict). A pinned file that is missing or does not hash to
    the recorded value stops the run."""
    want = NG.NAME_CHECK_SHA256.get(month)
    if want is None:
        return {}, None
    path = os.path.join(work, NG.NAME_CHECK_FILE.format(month=month))
    if not os.path.isfile(path):
        sys.exit(f"name check: {path} is missing (name groups version {NG.VERSION} pins one for {month})")
    raw = open(path, "rb").read()
    have = hashlib.sha256(raw).hexdigest()
    if have != want:
        sys.exit(f"name check: {path} hashes to {have}, not the recorded {want}")
    out, n = {}, 0
    for line in raw.decode("utf-8").splitlines():
        if line.strip():
            j = json.loads(line); n += 1
            out[int(j["id"], 36)] = j["about"]
    return out, {"file_sha256": have, "answers": n}


def name_group(C, tok, NG=None, about=None):
    """Thread post -> a group of NG.ORDER (name groups version 2, owner decision Dec 3 2026). A name counts for
    "target" / "placebo" only in an unambiguous form: an invisible or other-word form, the bare token of a name not
    in NG.AMBIGUOUS_BARE, or both bare tokens of NG.TIER_B_PAIR together. A post whose only form is the bare token
    of an ambiguous name is "bare name only". Version 1 counted any form, and most "target" threads were about
    something else (Dave Filoni, the Destiny game, Mehdi Hasan)."""
    NG = NG or load_name_groups()
    tok = int(tok)
    nt = len(C.TARGETS)
    bit = lambda i, k: (tok >> (4 * i + C.TOK_BITS[k])) & 1
    strict = lambda i: bool(bit(i, "invisible") or bit(i, "other")
                            or (bit(i, "visible") and C.NAMES[i] not in NG.AMBIGUOUS_BARE))
    pair = all(bit(C.NAMES.index(n), "visible") for n in NG.TIER_B_PAIR)
    if pair or any(strict(i) for i in range(nt)):
        return "target"
    if any(strict(i) for i in range(nt, len(C.NAMES))):
        return "placebo"
    if any(bit(i, "visible") for i in range(len(C.NAMES))):
        if about in C.TARGETS:                 # version 3: the name check says the thread is about this person
            return "target"
        if about in C.PLACEBOS:
            return "placebo"
        return "bare name only"
    if any(bit(i, "wrong") for i in range(len(C.NAMES))):
        return "wrong-person"
    return "no listed name"


def completeness_ok(C, hour_comments, m0):
    """Per hour of the month: count >= ratio x median of the same hour of the week in the month's other weeks."""
    hc = np.asarray(hour_comments, np.float64)
    n = len(hc)
    ok = np.zeros(n, bool)
    num, den = C.COMPLETENESS_MIN_RATIO, 1.0
    for h in range(n):
        others = [hc[h + 168 * k] for k in range(-5, 6) if k and 0 <= h + 168 * k < n]
        ok[h] = bool(others) and hc[h] >= num * float(np.median(others)) / den
    return ok


def timing_stats(C, arr_t, post_t):
    """TS1 folded into 9.6: delays post -> arrival (median, IQR), gaps between consecutive arrivals (median, smallest,
    share under GAP_SHORT_S, burstiness (s - m) / (s + m))."""
    t = np.sort(np.asarray(arr_t, np.float64))
    out = dict.fromkeys(C.TIMING_STATS)
    if post_t is not None and len(t):
        d = t - float(post_t)
        out["delay_median_s"] = float(np.median(d))
        out["delay_iqr_s"] = float(np.percentile(d, 75) - np.percentile(d, 25))
    if len(t) >= 2:
        g = np.diff(t)
        m, s = float(g.mean()), float(g.std())
        out["gap_median_s"] = float(np.median(g)); out["gap_min_s"] = float(g.min())
        out["gap_share_under_600s"] = float((g < C.GAP_SHORT_S).mean())
        out["burstiness"] = (s - m) / (s + m) if (s + m) > 0 else None
    return out


def busiest_flags(C, thr):
    """Top 1% of each sub's threads by comments in the month (ceil; ties at the cut flagged)."""
    s, n = thr["s"], thr["comments"]
    o = np.lexsort((-n, s))
    flag = np.zeros(len(s), bool)
    ss, nn = s[o], n[o]
    starts = np.flatnonzero(np.r_[True, ss[1:] != ss[:-1]])
    ends = np.r_[starts[1:], len(ss)]
    num, den = C.BUSIEST_TOP_SHARE
    for a, b in zip(starts, ends):
        k = max(1, math.ceil((b - a) * num / den))
        cutv = nn[a + k - 1]
        flag[o[a:b][nn[a:b] >= cutv]] = True
    return flag


def summarize(vals):
    v = np.array([x for x in vals if x is not None and not (isinstance(x, float) and math.isnan(x))], np.float64)
    if not len(v):
        return {"n": 0}
    return {"n": int(len(v)), "median": float(np.median(v)), "q25": float(np.percentile(v, 25)), "q75": float(np.percentile(v, 75))}


class Progress:
    """Progress lines on stdout while the run goes (owner rule, Dec 1 2026: every job reports progress as it runs).
    A line at the start of each stage and at most once a minute inside it: items done / total, elapsed, rough ETA.
    Counts only; never an account, sub or thread."""

    def __init__(self):
        self.t0 = self.last = time.time()
        self.stage, self.n, self.i, self.ts = "", 0, 0, self.t0

    def _say(self, msg):
        print(f"[{time.time() - self.t0:7.0f} s] {msg}", flush=True)

    def start(self, stage, n):
        if self.stage:
            self._say(f"{self.stage}: done in {time.time() - self.ts:.0f} s")
        self.stage, self.n, self.i, self.ts = stage, int(n), 0, time.time()
        self.last = self.ts
        self._say(f"{stage}: start, {self.n:,} items")

    def step(self):
        self.i += 1
        now = time.time()
        if now - self.last >= 60:
            done = self.i - 1
            eta = (now - self.ts) / done * (self.n - done) if done else float("nan")
            self._say(f"{self.stage}: {done:,}/{self.n:,} ({100 * done / max(self.n, 1):.0f}%), ETA {eta / 60:.0f} min")
            self.last = now

    def finish(self):
        if self.stage:
            self._say(f"{self.stage}: done in {time.time() - self.ts:.0f} s")
            self.stage = ""


def main(argv):
    if len(argv) != 8:
        sys.exit("usage: python -I wv_attribute.py WORK_DIR PASS_DIR CLUSTERS_DIR STREAMS_DIR FIRSTSEEN_PREV_DIR "
                 "FIRSTSEEN_CUR_DIR OUT_DIR MONTH")
    work, pdir, cdir, sdir, fs_prev, fs_cur, out, month = argv
    C = W.load_constants()
    NG = load_name_groups()
    W.check_month(C, month)
    name_check, name_check_meta = load_name_check(NG, work, month)
    t_start = time.time()
    prog = Progress()
    prog._say("attribute: loading inputs")
    m0, m1 = W.month_bounds(month)
    st = W.load_json(os.path.join(work, "stage.json"), C)
    om = W.load_json(os.path.join(work, "outsiders.json"), C)
    wm = W.load_json(os.path.join(work, "waves.json"), C)
    if not (st["month"] == om["month"] == wm["month"] == month):
        raise W.Refused("work dir steps are for another month")
    # the other input folders must be the ones the work dir was built from (review finding 3, Dec 2 2026)
    if W.file_sha256(os.path.join(pdir, "manifest.json")) != st["pass_manifest_sha256"]:
        raise W.Refused("PASS_DIR is not the pass this work dir was staged from")
    check_index(C, fs_cur, month, st["pass_salt_check"], "this month's")
    check_index(C, fs_prev, W.prev_month(month), st["pass_salt_check"], "previous month's")
    clus, cmeta = wv_clusters.load_frozen(C, cdir)
    fine_of = dict(zip(clus["sub_hash"].tolist(), clus["fine"].tolist()))
    subname = dict(zip(clus["sub_hash"].tolist(), clus["name"].tolist()))
    names_all = W.read_subs_tsv(os.path.join(fs_cur, "firstseen", "subs.tsv.zst"))
    waves = W.read_cols(os.path.join(work, "waves.npz.zst"), C)
    thr = W.read_cols(os.path.join(work, "threads.npz.zst"), C)
    nm = W.read_cols(os.path.join(work, "names.npz.zst"), C)
    streams = wv_streams.load(C, sdir)
    hours, ok_h = usable_hours(C, month, om["index_start"])
    usable_start = int(hours[ok_h][0]) * 3600 if ok_h.any() else None
    comp = completeness_ok(C, st["hour_comments"], m0)
    nw = len(waves["wave"])
    wsubs = np.unique(waves["s"])

    # ---- loop A: wave participants (arrivals in the wave's sub during the wave)
    ws_idx = {int(s): i for i, s in enumerate(wsubs.tolist())}
    wkey = np.array([ws_idx[int(s)] for s in waves["s"]], np.int64) * (1 << 32) + waves["onset_h"] * 3600
    wo = np.argsort(wkey); wkey_s = wkey[wo]
    P = {"w": [], "a": [], "th": [], "t": [], "fsl": []}
    prog.start("1/8 wave participants (arrival buckets)", 64)
    for k in range(64):
        prog.step()
        ar = W.read_cols(os.path.join(work, "arr", f"b{k:02d}.npz.zst"), C)
        m = np.isin(ar["s"], wsubs)
        if not m.any():
            continue
        sidx = np.array([ws_idx[int(x)] for x in ar["s"][m]], np.int64)
        key = sidx * (1 << 32) + ar["t"][m].astype(np.int64)
        j = np.searchsorted(wkey_s, key, side="right") - 1
        jj = np.maximum(j, 0)
        wi = wo[jj]
        inw = (j >= 0) & (waves["s"][wi] == ar["s"][m]) & (ar["t"][m].astype(np.int64) < (waves["end_h"][wi] + 1) * 3600)
        for c, v in (("w", wi[inw]), ("a", ar["a"][m][inw]), ("th", ar["th"][m][inw]), ("t", ar["t"][m][inw]), ("fsl", ar["fsl"][m][inw])):
            P[c].append(v)
    P = {c: (np.concatenate(v) if v else np.empty(0)) for c, v in P.items()}

    # ---- wave threads and t0
    W_ = []
    # participants grouped by wave once (stable sort keeps each wave's rows in their original order); the Dec 1 2026
    # September run scanned all participant rows once per wave (47,055 waves). Same rows, same order, same results.
    po = np.argsort(P["w"], kind="stable") if len(P["w"]) else np.empty(0, np.int64)
    pw_s = P["w"][po] if len(P["w"]) else np.empty(0, np.int64)
    prog.start("2/8 wave threads", nw)
    for w in range(nw):
        prog.step()
        lo, hi = np.searchsorted(pw_s, w, "left"), np.searchsorted(pw_s, w, "right")
        m = po[lo:hi]
        accs = np.unique(P["a"][m])
        rec = {"wave": w, "s": int(waves["s"][w]), "onset_h": int(waves["onset_h"][w]), "peak_h": int(waves["peak_h"][w]),
               "end_h": int(waves["end_h"][w]), "accounts": accs, "thread": None}
        if len(m):
            th, a, t = P["th"][m], P["a"][m], P["t"][m]
            best = None
            for x in np.unique(th):
                mx = th == x
                na = len(np.unique(a[mx])); first = int(t[mx].min())
                cand = (-na, first, int(x))
                if best is None or cand < best:
                    best = cand
            if -best[0] >= C.WAVE_THREAD_MIN_ACCOUNTS:
                x = best[2]
                mx = th == x
                rec.update(thread=x, first_arrival=int(t[mx].min()), thread_accounts=np.unique(a[mx]), arr_t=np.sort(t[mx]))
        W_.append(rec)
    wthreads = np.array(sorted({r["thread"] for r in W_ if r["thread"] is not None}), "<u8")
    # thread posts (titles' window hashes and tokens) of the wave threads only
    tposts = {}
    for f in ("prev", "cur"):                         # cur wins over prev for the same thread
        p = os.path.join(pdir, "threads", f"{f}.npz.zst")
        if os.path.exists(p):
            d = W.read_cols(p, C)
            off = np.concatenate([[0], np.cumsum(d["sh_n"].astype(np.int64))])
            for i in np.flatnonzero(np.isin(d["th"], wthreads)).tolist():
                th = int(d["th"][i])
                tposts[th] = {"t": int(d["t"][i]), "tok": int(d["tok"][i]), "sh": set(d["sh"][off[i]:off[i + 1]].tolist()), "src": f}

    # ---- t0: the thread-level burst start (constants v2); the sub-wide onset stays as information only
    OC = {"th": [], "t": [], "a": []}
    prog.start("3/8 thread-level burst start (comment buckets)", 64)
    for k in range(64):
        prog.step()
        oc = W.read_cols(os.path.join(work, "oc", f"b{k:02d}.npz.zst"), C)
        m = np.isin(oc["th"], wthreads)
        for c in OC:
            OC[c].append(oc[c][m])
    OC = {c: (np.concatenate(v) if v else np.empty(0)) for c, v in OC.items()}
    # grouped by thread once, original order kept within a thread (review finding 9: was one full scan per wave)
    oco = np.argsort(OC["th"], kind="stable"); oc_th = OC["th"][oco]
    for r in W_:
        if r["thread"] is None:
            continue
        q = np.array([r["thread"]], OC["th"].dtype)
        m = oco[np.searchsorted(oc_th, q, "left")[0]:np.searchsorted(oc_th, q, "right")[0]]
        tp = tposts.get(r["thread"])
        r["t0"], r["burst_accounts"] = wave_start(C, OC["t"][m], OC["a"][m], tp["t"] if tp else None)

    # ---- links to the wave threads
    L = {"tgt": [], "t": [], "s": [], "th": []}
    share_unresolved = 0
    prog.start("4/8 links to wave threads (link files)", len(os.listdir(os.path.join(pdir, "links"))))
    for f in sorted(os.listdir(os.path.join(pdir, "links"))):
        prog.step()
        d = W.read_cols(os.path.join(pdir, "links", f), C)
        share_unresolved += int((d["kind"] == C.LINK_KIND["share_unresolved"]).sum())
        m = np.isin(d["tgt"], wthreads) & (d["th"] != d["tgt"])
        for c in L:
            L[c].append(d[c][m])
    L = {c: (np.concatenate(v) if v else np.empty(0, np.int64)) for c, v in L.items()}
    lo_o = np.argsort(L["tgt"], kind="stable"); l_tgt = L["tgt"][lo_o]     # grouped by target once (finding 9)

    # ---- per wave: triggers. Stream inputs are indexed once: thread id -> message times; title-window hash ->
    #      (time, chatter) for the hashes that occur in some wave thread's title only
    want_sh = set()
    for r in W_:
        if r["thread"] is not None and r["thread"] in tposts:
            want_sh |= tposts[r["thread"]]["sh"]
    want_th = set(int(x) for x in wthreads.tolist())
    sidx_streams = {}
    prog.start("5/8 stream indexes (sources)", len(streams))
    for src, S in streams.items():
        prog.step()
        ch, tr = S["chat"], S["transcript"]
        addr_map, sh_map, tr_map = {}, {}, {}
        rep = np.repeat(np.arange(len(ch["t"])), ch["addr_n"].astype(np.int64))
        for i, x in zip(rep.tolist(), ch["addr"].tolist()):
            if x in want_th:
                addr_map.setdefault(x, []).append(float(ch["t"][i]))
        rep = np.repeat(np.arange(len(ch["t"])), ch["sh_n"].astype(np.int64))
        for i, x in zip(rep.tolist(), ch["sh"].tolist()):
            if x in want_sh:
                sh_map.setdefault(x, set()).add((float(ch["t"][i]), int(ch["chatter"][i])))
        rep = np.repeat(np.arange(len(tr["t"])), tr["sh_n"].astype(np.int64))
        for i, x in zip(rep.tolist(), tr["sh"].tolist()):
            if x in want_sh:
                tr_map.setdefault(x, set()).add(float(tr["t"][i]))
        sidx_streams[src] = (addr_map, sh_map, tr_map)

    def chat_mentions(src, w):
        addr_map, sh_map, _ = sidx_streams[src]
        th, t0 = w["thread"], w["t0"]
        lo = t0 - C.TRIGGER_WINDOW_S
        tp = tposts.get(th)
        ev = set()
        for h in (tp["sh"] if tp else ()):
            ev |= sh_map.get(h, set())
        title_ev = sorted(e for e in ev if e[0] >= lo)
        seen, made = set(), None
        for tt, who in title_ev:
            if who not in seen:
                seen.add(who)
                if len(seen) == C.CHAT_TITLE_MIN_CHATTERS:
                    made = tt; break
        addr_in = [x for x in addr_map.get(th, []) if x >= lo]
        return (min(addr_in) if addr_in else None), made, len(title_ev)

    def transcript_mention(src, w):
        tr_map = sidx_streams[src][2]
        tp = tposts.get(w["thread"])
        lo = w["t0"] - C.TRIGGER_WINDOW_S
        ts = set()
        for h in (tp["sh"] if tp else ()):
            ts |= tr_map.get(h, set())
        ts = [x for x in ts if x >= lo]
        return min(ts) if ts else None

    def day_covered(src, kind, t):
        if src not in streams:
            return False
        d0 = t // 86400 * 86400
        # coverage intervals end exclusive: a log day [midnight, next midnight) does not cover the next day
        # (review finding 4, Dec 2 2026)
        return any(a < d0 + 86400 and d0 < b for a, b in streams[src]["cov"].get(kind, []))

    title_matches = []
    prog.start("6/8 triggers per wave", len(W_))
    for w in W_:
        prog.step()
        w.update(link_t=None, link_sub=None, link_reactive=False, stream_t=None, stream_reactive=False, live=False,
                 covered={})
        if w["thread"] is None or w["t0"] is None:
            continue
        th, t0 = w["thread"], w["t0"]
        q = np.array([th], l_tgt.dtype)
        m = lo_o[np.searchsorted(l_tgt, q, "left")[0]:np.searchsorted(l_tgt, q, "right")[0]]
        lt, ls = L["t"][m].astype(np.int64), L["s"][m]
        bef = before(C, lt, t0, C.TOL_REDDIT_S)
        w["link_t"] = int(lt[bef].min()) if bef.any() else None
        w["link_sub"] = int(ls[bef][np.argmin(lt[bef])]) if bef.any() else None
        w["link_reactive"] = bool((lt > t0 + C.TOL_REDDIT_S).any() and not bef.any())
        stream_t, w["stream_reactive"], w["live"], w["covered"] = None, False, False, {}
        for src in C.STREAM_SOURCES:
            w["covered"][src] = {k: day_covered(src, k, t0) for k in C.STREAM_KINDS}
            if src not in streams:
                continue
            lv = streams[src]["live"]
            if len(lv["start"]) and ((lv["start"] <= t0) & (t0 < lv["end"])).any():
                w["live"] = True
            addr_t, title_t, n_title = chat_mentions(src, w)
            tr_t = transcript_mention(src, w)
            for tt, tol, kind in ((addr_t, C.TOL_CHAT_S, "chat address"), (title_t, C.TOL_CHAT_S, "chat title"),
                                  (tr_t, C.TOL_TRANSCRIPT_S, "transcript title")):
                if tt is None:
                    continue
                if before(C, tt, t0, tol):
                    stream_t = tt if stream_t is None else min(stream_t, tt)
                    if "title" in kind:
                        title_matches.append({"wave": w["wave"], "thread": np.base_repr(th, 36).lower(), "source": src,
                                              "kind": kind, "t": tt})
                else:
                    w["stream_reactive"] = True
        w["stream_t"] = stream_t

    # ---- loop B: participant accounts' home cluster, roamer status per name, activity in the linking sub
    pacc = np.unique(P["a"]) if len(P["a"]) else np.empty(0, "<u8")
    nk = len(C.NAMES)
    nmkey = nm["th"].astype(np.uint64) * np.uint64(64) + nm["name"].astype(np.uint64)
    nmo = np.argsort(nmkey); nmkey_s = nmkey[nmo]; nmt_s = nm["t"][nmo].astype(np.int64)
    roamer = {}            # account -> bool array over names
    home = {}              # account -> (fine cluster or 0, items)
    link_need = {}         # (account, sub) -> list of t0
    for w in W_:
        if w.get("link_sub") is not None and w.get("t0") is not None:
            for a in w["accounts"].tolist():
                link_need.setdefault((a, w["link_sub"]), []).append((w["wave"], w["t0"]))
    linked_active = {}     # (wave, account) -> bool
    prog.start("7/8 home clusters, roamers, linking-sub activity (account buckets)", 64)
    for k in range(64):
        prog.step()
        ar = W.read_cols(os.path.join(work, "arr", f"b{k:02d}.npz.zst"), C)
        fp = W.read_cols(os.path.join(work, "fp", f"b{k:02d}.npz.zst"), C)
        mine = pacc[(pacc >> np.uint64(58)) == np.uint64(k)]
        if not len(mine):
            continue
        # home cluster
        mf = np.isin(fp["a"], mine)
        fa, fs_, fn = fp["a"][mf], fp["s"][mf], fp["n"][mf].astype(np.int64)
        fc = np.array([fine_of.get(int(x), 0) for x in fs_], np.int64)
        go = np.argsort(fa, kind="stable"); fa_s = fa[go]       # group rows by account once (order kept)
        ua = np.unique(fa)
        # one vectorized lookup for all accounts: searchsorted with a Python int on a uint64 array converts the whole
        # array to float64 on every call (the Dec 1 2026 stage-7 slowdown)
        lo_, hi_ = np.searchsorted(fa_s, ua, "left").tolist(), np.searchsorted(fa_s, ua, "right").tolist()
        for a, l_, h_ in zip(ua.tolist(), lo_, hi_):
            mm = go[l_:h_]
            home[a] = (home_cluster(C, fc[mm], fn[mm]), int(fn[mm].sum()))
        # roamers: all of the account's arrivals in the month
        ma = np.isin(ar["a"], mine)
        aa, as_, ath, at = ar["a"][ma], ar["s"][ma], ar["th"][ma], ar["t"][ma].astype(np.int64)
        ac = np.array([fine_of.get(int(x), 0) for x in as_], np.int64)
        named = np.zeros((len(aa), nk), bool)
        for i in (range(nk) if len(nmkey_s) else ()):      # no searchable name anywhere: nothing is named (finding 6)
            q = ath.astype(np.uint64) * np.uint64(64) + np.uint64(i)
            j = np.searchsorted(nmkey_s, q); jj = np.minimum(j, len(nmkey_s) - 1)
            hit = (j < len(nmkey_s)) & (nmkey_s[jj] == q)
            named[:, i] = hit & (nmt_s[jj] < at)
        go = np.argsort(aa, kind="stable"); aa_s = aa[go]
        lo_, hi_ = np.searchsorted(aa_s, mine, "left").tolist(), np.searchsorted(aa_s, mine, "right").tolist()
        for a, l_, h_ in zip(mine.tolist(), lo_, hi_):
            mm = go[l_:h_]
            roamer[a] = roamer_flags(C, ac[mm], named[mm], home.get(a, (0, 0))[0])
        # active in the linking sub in the 28 days before t0 (first-seen query)
        need = [(a, s) for (a, s) in link_need if (a >> 58) == k]
        if need:
            ia, is_, it0, it1 = [], [], [], []
            for d in (fs_prev, fs_cur):
                x = W.read_fsx(os.path.join(d, "firstseen", f"b{k:02d}.fsx.zst"))
                ia.append(x[0]); is_.append(x[1]); it0.append(x[2]); it1.append(x[3])
            ia, is_, it0, it1 = (np.concatenate(x) for x in (ia, is_, it0, it1))
            # sort the index rows by (account, sub) once, then look each pair up; the Dec 1 2026 run scanned every
            # index row once per pair. Only .any() is taken over the rows, so their order does not matter.
            io = np.lexsort((is_, ia)); ia, is_, it0, it1 = ia[io], is_[io], it0[io], it1[io]
            for a, s in need:
                lo, hi = np.searchsorted(ia, np.uint64(a), "left"), np.searchsorted(ia, np.uint64(a), "right")
                mm = lo + np.flatnonzero(is_[lo:hi] == np.uint64(s))
                for wv, t0 in link_need[(a, s)]:
                    linked_active[(wv, a)] = bool(((it0[mm].astype(np.int64) < t0) &
                                                  (it1[mm].astype(np.int64) >= t0 - C.LOOKBACK_S)).any())

    # ---- labels
    if len(thr.get("th", [])):
        o = np.argsort(thr["th"], kind="stable")
        thr = {k: v[o] for k, v in thr.items()}
    busy = busiest_flags(C, thr) if len(thr.get("th", [])) else np.zeros(0, bool)

    def thr_i(th):
        if not len(thr.get("th", [])):
            return None
        j = int(np.searchsorted(thr["th"], np.uint64(th)))
        return j if j < len(thr["th"]) and int(thr["th"][j]) == th else None
    wave_thread_set = set(int(x) for x in wthreads.tolist())
    s_num, s_den = C.SEARCH_MIN_ROAMER_SHARE

    def first_seen_lb(wv):
        """Distinct participants of wave wv first seen in the look-back; uses the grouping made for stage 2 (review
        finding 9: was one full scan of all participant rows per wave)."""
        m = po[np.searchsorted(pw_s, wv, "left"):np.searchsorted(pw_s, wv, "right")]
        return int(len(np.unique(P["a"][m][P["fsl"][m].astype(bool)])))
    prog.start("8/8 labels per wave", len(W_))
    for w in W_:
        prog.step()
        w["label"] = None
        if w["thread"] is None:
            continue
        th, t0 = w["thread"], w["t0"]
        tp = tposts.get(th)
        if t0 is None:                         # no burst: before/after cannot be judged
            t0 = w["first_arrival"]
        w["post_found"] = tp["src"] if tp else "missing"
        w["name_group"] = name_group(C, tp["tok"], NG, name_check.get(int(th))) if tp else "post not found"
        w["name_group_v2"] = name_group(C, tp["tok"], NG) if tp else "post not found"
        ti = thr_i(th)
        w["busiest"] = bool(busy[ti]) if ti is not None else False
        # every hour from t0 - 12 h to the later of the wave's end and t0 must be in the month, complete, and usable
        # (look-back clear of sealed and locked windows). Review findings 1 and 2, Dec 2 2026: with t0 after the
        # wave's end the range was empty and passed; usable hours were checked only through the edge rule.
        h_lo, h_hi = (t0 - C.TRIGGER_WINDOW_S) // 3600, max(w["end_h"], t0 // 3600)
        comp_ok = all(m0 // 3600 <= h < m1 // 3600 and comp[h - m0 // 3600] and ok_h[h - m0 // 3600]
                      for h in range(h_lo, h_hi + 1))
        no_burst = w["t0"] is None
        edge = usable_start is None or t0 < usable_start + C.INSUFFICIENT_EDGE_HOURS * 3600
        accs = w["accounts"].tolist()
        rshare = np.array([roamer.get(a, np.zeros(len(C.NAMES), bool)) for a in accs]).mean(axis=0) if accs else np.zeros(len(C.NAMES))
        tacc = w["thread_accounts"].tolist()
        rshare_thread = np.array([roamer.get(a, np.zeros(len(C.NAMES), bool)) for a in tacc]).mean(axis=0)
        vis = [i for i in range(len(C.NAMES)) if (tp["tok"] >> (4 * i + C.TOK_BITS["visible"])) & 1] if tp and tp["t"] < t0 else []
        search_names = [i for i in vis if len(accs) and rshare[i] * s_den >= s_num]
        lab = choose_label(edge or no_burst, comp_ok, w["link_t"], w["stream_t"], search_names)
        w["label"] = lab
        w["insufficient_why"] = ("edge" if edge else "") + (" no-burst" if no_burst else "") + (" completeness" if not comp_ok else "")
        w["search_name"] = C.NAMES[max(search_names, key=lambda i: (rshare[i], -i))] if search_names else None
        w["roamer_share"] = {C.NAMES[i]: float(rshare[i]) for i in range(len(C.NAMES))}
        w["roamer_share_thread"] = {C.NAMES[i]: float(rshare_thread[i]) for i in range(len(C.NAMES))}
        w["stream_also"] = lab == LBL_LINK and w["stream_t"] is not None
        trig = w["link_t"] if lab == LBL_LINK else (w["stream_t"] if lab == LBL_STREAM else None)
        w["delay_s"] = (t0 - trig) if trig is not None else None
        if w.get("link_sub") is not None and lab == LBL_LINK:
            act = [linked_active.get((w["wave"], a), False) for a in accs]
            w["linking_sub_active_share"] = float(np.mean(act)) if act else None
        w["stream_not_covered"] = not any(v["chat"] or v["transcript"] for v in w["covered"].values())
        w["timing"] = timing_stats(C, w["arr_t"], tp["t"] if tp else None)
        w["n_accounts"] = len(accs); w["n_thread_accounts"] = len(tacc)
        hcw = fine_of.get(w["s"], 0)
        w["types"] = {
            "roamer for a target": sum(bool(roamer.get(a, np.zeros(len(C.NAMES), bool))[:len(C.TARGETS)].any()) for a in accs),
            "roamer for a placebo name": sum(bool(roamer.get(a, np.zeros(len(C.NAMES), bool))[len(C.TARGETS):].any()) for a in accs),
            "home cluster elsewhere": sum(1 for a in accs if home.get(a, (0, 0))[0] not in (0, hcw)),
            "too little history": sum(1 for a in accs if home.get(a, (0, 0))[1] < C.HOME_MIN_ITEMS),
            "first seen in the look-back": first_seen_lb(w["wave"]),
        }
        w["home_clusters"] = {}
        for a in accs:
            hc = home.get(a, (0, 0))[0]
            w["home_clusters"][hc] = w["home_clusters"].get(hc, 0) + 1

    # ---- deletion/removal against matched threads with no wave
    thr_by_sub = {}
    if len(thr.get("th", [])):
        for i in np.flatnonzero(np.isin(thr["s"], wsubs)).tolist():      # wave subs only (RAM)
            thr_by_sub.setdefault(int(thr["s"][i]), []).append(i)
    prog.start("deletion/removal vs matched threads", len(W_))     # was silent for minutes (owner rule, Dec 2 2026)
    for w in W_:
        prog.step()
        if w.get("label") is None:
            continue
        ti = thr_i(w["thread"])
        if ti is None:
            w["del_rem"] = None; continue
        cands = [i for i in thr_by_sub.get(w["s"], []) if int(thr["th"][i]) not in wave_thread_set]
        n0 = int(thr["comments"][ti])
        cands.sort(key=lambda i: (abs(int(thr["comments"][i]) - n0), int(thr["th"][i])))
        mt = cands[:C.MATCHED_THREADS_PER_WAVE]
        w["del_rem"] = {"comments": n0, "deleted": int(thr["deleted"][ti]), "removed": int(thr["removed"][ti]),
                        "m_comments": int(sum(int(thr["comments"][i]) for i in mt)),
                        "m_deleted": int(sum(int(thr["deleted"][i]) for i in mt)),
                        "m_removed": int(sum(int(thr["removed"][i]) for i in mt)), "m_threads": len(mt)}

    prog.finish()
    prog._say("writing reports")
    write_reports(C, W_, wm, om, st, cmeta, streams, share_unresolved, title_matches, subname, names_all, out, month, t_start, name_check_meta)


def write_reports(C, W_, wm, om, st, cmeta, streams, share_unresolved, title_matches, subname, names_all, out, month, t_start, name_check_meta=None):
    cell = lambda n: W.cell(n, C)
    NG = load_name_groups()
    groups = list(NG.ORDER) + ["post not found"]
    lab_w = [w for w in W_ if w.get("label") is not None]
    by = {}
    for lab in range(len(C.LABELS)):
        ws = [w for w in lab_w if w["label"] == lab]
        row = {g: cell(sum(1 for w in ws if w["name_group"] == g)) for g in groups}
        row["all"] = cell(len(ws))
        row["stream not covered"] = cell(sum(1 for w in ws if w["stream_not_covered"]))
        if lab in (LBL_SEARCH, LBL_UNTR):
            row["without busiest-1% threads"] = {g: cell(sum(1 for w in ws if w["name_group"] == g and not w["busiest"])) for g in groups}
        if lab == LBL_LINK:
            row["stream mention also present"] = cell(sum(1 for w in ws if w["stream_also"]))
            row["linking_sub_active_share"] = summarize([w.get("linking_sub_active_share") for w in ws])
        if lab == LBL_SEARCH:
            row["by name"] = {n: cell(sum(1 for w in ws if w["search_name"] == n)) for n in C.NAMES}
        by[C.LABELS[lab]] = row
    types = {C.LABELS[lab]: {g: {t: cell(sum(w["types"][t] for w in lab_w if w["label"] == lab and w["name_group"] == g))
                                 for t in C.ACCOUNT_TYPES if t != "other"} for g in groups} for lab in range(len(C.LABELS))}
    homes = {}
    for lab in range(len(C.LABELS)):
        acc = {}
        for w in lab_w:
            if w["label"] == lab:
                for hc, n in w["home_clusters"].items():
                    acc[hc] = acc.get(hc, 0) + n
        homes[C.LABELS[lab]] = {("no home cluster" if hc == 0 else f"fine {hc}"): cell(n) for hc, n in sorted(acc.items())}
    roam = {}
    for g in groups:
        ws = [w for w in lab_w if w["name_group"] == g]
        tot = sum(w["n_accounts"] for w in ws)
        roam[g] = {n: (round(sum(w["roamer_share"][n] * w["n_accounts"] for w in ws) / tot, 4) if tot >= C.MIN_CELL else cell(tot))
                   for n in C.NAMES}
    delays = {C.LABELS[lab]: {g: summarize([w["delay_s"] for w in lab_w if w["label"] == lab and w["name_group"] == g])
                              for g in groups} for lab in (LBL_LINK, LBL_STREAM)}
    timing = {C.LABELS[lab]: {g: {s: summarize([w["timing"][s] for w in lab_w if w["label"] == lab and w["name_group"] == g])
                                  for s in C.TIMING_STATS} for g in groups} for lab in range(len(C.LABELS))}
    dr = {}
    for lab in range(len(C.LABELS)):
        ws = [w["del_rem"] for w in lab_w if w["label"] == lab and w.get("del_rem")]
        n, m = sum(x["comments"] for x in ws), sum(x["m_comments"] for x in ws)
        dr[C.LABELS[lab]] = {"waves": cell(len(ws)),
                             "self_deleted_share": round(sum(x["deleted"] for x in ws) / n, 4) if n else None,
                             "removed_share": round(sum(x["removed"] for x in ws) / n, 4) if n else None,
                             "matched_self_deleted_share": round(sum(x["m_deleted"] for x in ws) / m, 4) if m else None,
                             "matched_removed_share": round(sum(x["m_removed"] for x in ws) / m, 4) if m else None,
                             "matched_threads": sum(x["m_threads"] for x in ws)}
    cov = {src: ({k: len(streams[src]["cov"].get(k, [])) for k in C.STREAM_KINDS} if src in streams else "not covered")
           for src in C.STREAM_SOURCES}
    report = {
        "month": month, "description_only": "No label says anyone searched, coordinated or automated anything (design 9.6).",
        "waves": {"peak_hours": wm["peak_hours"], "waves": wm["waves"], "peaks_merged": wm["peaks_merged_into_earlier_wave"],
                  "labelled": len(lab_w), "spread over threads": sum(1 for w in W_ if w["thread"] is None),
                  "eligible_sub_hours": wm["eligible_sub_hours"],
                  "expected_chance_peak_hours_model": wm["chance_peak_hours_model"],
                  "expected_chance_peak_hours_1_in_1000": wm["chance_peak_hours_1_in_1000"]},
        "name_groups": {"version": NG.VERSION, "sha256": NG.SHA256, "ambiguous_bare": list(NG.AMBIGUOUS_BARE),
                        "name_check": ({**name_check_meta, "prompt_sha256": NG.NAME_CHECK_PROMPT_SHA256,
                                        "owner_check": NG.OWNER_CHECK,
                                        "labelled_waves_moved_from_bare_name_only": {
                                            g: cell(sum(1 for w in lab_w if w["name_group"] == g
                                                        and w.get("name_group_v2") == "bare name only"))
                                            for g in ("target", "placebo")}}
                                       if name_check_meta else "none for this month: runs as version 2")},
        "by_label_and_name_group": by, "account_types_by_label": types, "home_clusters_by_label": homes,
        "roamer_share_of_wave_accounts_by_thread_group": roam, "trigger_to_t0_delay_s": delays,
        "timing_statistics_by_label": timing, "deletion_removal_by_label": dr,
        "coverage": {"streams_and_chats": cov, "share_links_unresolved": share_unresolved,
                     "wave_thread_posts": {k: sum(1 for w in lab_w if w["post_found"] == k) for k in ("cur", "prev", "missing")},
                     "pass_complete_kinds": st["pass_complete_kinds"], "index_months": om["index_months"],
                     "usable_hours": wm["usable_hours"], "clusters": {"fine_k": cmeta["fine_k"], "table_sha256": cmeta["table_sha256"]}},
        "seconds": round(time.time() - t_start)}
    W.save_json(os.path.join(out, "report.json"), report, C)
    detail = []
    for w in W_:
        r = {"wave": w["wave"], "sub": subname.get(w["s"]) or names_all.get(w["s"]), "onset_h": w["onset_h"], "peak_h": w["peak_h"],
             "end_h": w["end_h"], "accounts": cell(len(w["accounts"])), "thread": None}
        if w["thread"] is not None:
            r.update(thread=np.base_repr(w["thread"], 36).lower(), t0=w["t0"], first_arrival=w["first_arrival"],
                     burst_accounts=cell(w["burst_accounts"]), label=C.LABELS[w["label"]],
                     insufficient_why=w["insufficient_why"].strip() or None, name_group=w["name_group"],
                     search_name=w["search_name"], link_t=w["link_t"], stream_t=w["stream_t"], live=w["live"],
                     link_reactive=w["link_reactive"], stream_reactive=w["stream_reactive"], busiest=w["busiest"],
                     stream_also=w["stream_also"], delay_s=w["delay_s"], stream_not_covered=w["stream_not_covered"],
                     thread_accounts=cell(w["n_thread_accounts"]), timing=w["timing"], post=w["post_found"],
                     linking_sub=(subname.get(w["link_sub"]) or names_all.get(w["link_sub"])) if w.get("link_sub") else None,
                     linking_sub_active_share=w.get("linking_sub_active_share"))
        detail.append(r)
    W.save_json(os.path.join(out, "waves_detail_PRIVATE.json"), {"month": month, "waves": detail}, C)
    rng = np.random.default_rng(C.SEED)
    pick = sorted(rng.choice(len(title_matches), size=min(C.TITLE_CHECK_SAMPLE, len(title_matches)), replace=False).tolist()) \
        if title_matches else []
    W.save_json(os.path.join(out, "title_check_PRIVATE.json"), {"month": month, "matches": len(title_matches),
                                                               "sample": [title_matches[i] for i in pick]}, C)
    print(f"attribute: {len(lab_w)} labelled waves; {time.time() - t_start:.0f} s")


if __name__ == "__main__":
    main(sys.argv[1:])
