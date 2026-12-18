"""Aggregates for the context-mismatch feasibility pass (dev week Nov 10-16 2026). Prints counts/quantiles only.
Sections: counts by sub and tier (b), lateness (d), data gaps (f), and - if scores.csv exists - score distributions,
hand-label separation (c) and repetition (e).
  python analyze.py [labels_file]
"""
import csv, json, math, os, sys, collections
import numpy as np

DATA = os.path.expanduser(os.environ.get("SOCIALSCOPE_DATA", "~/socialscope_data"))  # Dec 3 2026: was a written-in server path
OUT = os.path.join(DATA, "coordination", "context_mismatch_dev")
HIT = set("ABCD")
FIELDS = ("sub", "home", "acct", "created", "parent_kind", "parent_in_data", "parent_removed", "parent_created",
          "post_in_data", "post_created", "body_removed", "kw_tier", "parent_tier", "post_tier", "triggered")


class Row:  # compact row (691k of them): slots + interned strings instead of dicts
    __slots__ = FIELDS

    def __getitem__(self, k):
        return getattr(self, k)


def load_rows():
    out = []
    rd = csv.reader(open(os.path.join(OUT, "all_comments.csv"), encoding="utf-8"))
    hdr = next(rd); ix = {k: i for i, k in enumerate(hdr)}
    for v in rd:
        if v[ix["excluded"]] != "0":
            continue
        r = Row()
        for k in FIELDS:
            x = v[ix[k]]
            setattr(r, k, sys.intern(x) if k not in ("created", "parent_created", "post_created") else x)
        out.append(r)
    return out


rows = load_rows()
print("comments (non-mod, non-AutoModerator):", len(rows))


def q(a, ps=(10, 25, 50, 75, 90)):
    a = np.asarray([x for x in a if x is not None and not (isinstance(x, float) and math.isnan(x))], float)
    if len(a) == 0:
        return "n=0"
    return f"n={len(a)} " + " ".join(f"p{p}={np.percentile(a, p):.2f}" for p in ps)


# ---------------- (b) counts
print("\n== (b) keyword comments by sub (own unquoted text) ==")
print(f"{'sub':22s} {'home':>4s} {'all':>7s} {'A':>5s} {'B':>5s} {'C':>5s} {'D':>5s} {'X':>4s} {'hitsAD':>6s} {'trigAD':>6s} {'hitsAC':>6s} {'trigAC':>6s} {'per1k':>6s}")
by = collections.defaultdict(collections.Counter)
for r in rows:
    c = by[r["sub"]]; c["all"] += 1; c["home"] = int(r["home"])
    t = r["kw_tier"]
    if t:
        c[t] += 1
    if t in HIT:
        c["hitsAD"] += 1; c["trigAD"] += int(r["triggered"])
        if t != "D":
            c["hitsAC"] += 1; c["trigAC"] += int(r["triggered"])
tot = {0: collections.Counter(), 1: collections.Counter()}
for s, c in sorted(by.items(), key=lambda x: (-x[1]["home"], x[0].lower())):
    print(f"{s:22s} {c['home']:4d} {c['all']:7d} {c['A']:5d} {c['B']:5d} {c['C']:5d} {c['D']:5d} {c['X']:4d} {c['hitsAD']:6d} "
          f"{c['trigAD']:6d} {c['hitsAC']:6d} {c['trigAC']:6d} {1000*c['hitsAD']/c['all']:6.1f}")
    for k, v in c.items():
        if k != "home":
            tot[c["home"]][k] += v
for h in (1, 0):
    c = tot[h]
    print(f"{'TOTAL home' if h else 'TOTAL non-home':22s} {h:4d} {c['all']:7d} {c['A']:5d} {c['B']:5d} {c['C']:5d} {c['D']:5d} {c['X']:4d} "
          f"{c['hitsAD']:6d} {c['trigAD']:6d} {c['hitsAC']:6d} {c['trigAC']:6d} {1000*c['hitsAD']/c['all']:6.1f}")
allh = tot[0]["hitsAD"] + tot[1]["hitsAD"]
print(f"home share of A-D hits: {tot[1]['hitsAD']/allh:.1%}; of triggered A-D: {tot[1]['trigAD']/(tot[0]['trigAD']+tot[1]['trigAD']):.1%}")
# triggered via parent vs via post only
for h in (1, 0):
    k = collections.Counter()
    for r in rows:
        if r["home"] == str(h) and r["kw_tier"] in HIT:
            pk = r["parent_tier"] in HIT; po = r["post_tier"] in HIT
            k["parent_hit" if pk else ("post_only" if po else "none")] += 1
            k["toplevel" if r["parent_kind"] == "t3" else "reply"] += 1
    print(("home" if h else "non-home"), dict(k))

# ---------------- (d) lateness
print("\n== (d) reply delay in hours: triggered keyword replies vs other comments, same sub group ==")
def delays(rs, field):
    out = []
    for r in rs:
        if r[field]:
            out.append((int(r["created"]) - int(r[field])) / 3600)
    return out
for h in (1, 0):
    grp = [r for r in rows if r["home"] == str(h) and r["body_removed"] == "0"]
    subs_with_trig = {r["sub"] for r in grp if r["triggered"] == "1"}
    trig = [r for r in grp if r["triggered"] == "1"]
    kw_nt = [r for r in grp if r["kw_tier"] in HIT and r["triggered"] == "0"]
    other = [r for r in grp if r["kw_tier"] == "" and r["sub"] in subs_with_trig]
    for name, rs in (("triggered kw", trig), ("non-triggered kw", kw_nt), ("other (no kw)", other)):
        dp = delays(rs, "post_created"); dpa = delays([r for r in rs if r["parent_kind"] == "t1"], "parent_created")
        late24 = np.mean([d > 24 for d in dp]) if dp else float("nan")
        late72 = np.mean([d > 72 for d in dp]) if dp else float("nan")
        print(f"[{'home' if h else 'non-home'}] {name:17s} after post: {q(dp)} >24h={late24:.1%} >72h={late72:.1%}")
        print(f"[{'home' if h else 'non-home'}] {name:17s} after parent comment: {q(dpa)}")
    # sub-weighted: per-sub medians for triggered vs other
    meds = []
    for s in sorted(subs_with_trig):
        a = delays([r for r in trig if r["sub"] == s], "post_created"); b = delays([r for r in other if r["sub"] == s], "post_created")
        if len(a) >= 5:
            meds.append((s, len(a), np.median(a), np.median(b) if b else float("nan")))
    print("   per-sub median hours after post (sub, n_trig, trig, other):", "; ".join(f"{s} {n} {a:.1f}/{b:.1f}" for s, n, a, b in meds))

# ---------------- (f) data gaps
print("\n== (f) data gaps ==")
for h in (1, 0):
    grp = [r for r in rows if r["home"] == str(h)]
    kwr = [r for r in grp if r["kw_tier"] in HIT]
    def share(rs, cond):
        return f"{sum(cond(r) for r in rs)}/{len(rs)} ({sum(cond(r) for r in rs)/max(1,len(rs)):.1%})"
    print(f"[{'home' if h else 'non-home'}] all comments: body removed/deleted {share(grp, lambda r: r['body_removed']=='1')}; "
          f"post not in week's posts {share(grp, lambda r: r['post_in_data']=='0')}; "
          f"parent comment not in data {share([r for r in grp if r['parent_kind']=='t1'], lambda r: r['parent_in_data']=='0')}; "
          f"parent removed {share(grp, lambda r: r['parent_removed']=='1')}")
    print(f"[{'home' if h else 'non-home'}] kw A-D comments: post not in data {share(kwr, lambda r: r['post_in_data']=='0')}; "
          f"parent comment not in data {share([r for r in kwr if r['parent_kind']=='t1'], lambda r: r['parent_in_data']=='0')}; "
          f"parent removed {share(kwr, lambda r: r['parent_removed']=='1')}; no account (deleted) {share(kwr, lambda r: r['acct']=='')}")

# ---------------- scores
sp = os.path.join(OUT, "scores.csv")
if not os.path.exists(sp):
    sys.exit(0)
S = list(csv.DictReader(open(sp, encoding="utf-8")))
f = lambda r, k: float(r[k]) if r[k] not in ("", "nan") else float("nan")
print("\n== score distributions (emb_ctx = max cosine to parent / post, names masked) ==")
cols = ["emb_ctx", "emb_ctx_unmasked", "lex_overlap", "tfidf_ctx", "emb_shuffled"]
for h in ("1", "0"):
    for name, sel in (("ctrl (no kw)", lambda r: r["group"] == "ctrl"),
                      ("kw triggered", lambda r: r["group"] == "kw" and r["triggered"] == "1"),
                      ("kw not trig.", lambda r: r["group"] == "kw" and r["triggered"] == "0")):
        rs = [r for r in S if r["home"] == h and sel(r)]
        for c in cols:
            print(f"[{'home' if h == '1' else 'non-home'}] {name:13s} {c:17s} {q([f(r, c) for r in rs])}")
ctrl = [f(r, "emb_ctx") for r in S if r["group"] == "ctrl" and r["home"] == "0"]
cuts = {"p10": np.nanpercentile(ctrl, 10), "p25": np.nanpercentile(ctrl, 25)}
shuf_ctrl = [f(r, "emb_shuffled") for r in S if r["group"] == "ctrl"]
print("cuts from NON-HOME ordinary replies' emb_ctx:", {k: round(v, 3) for k, v in cuts.items()},
      "| shuffled-pair median:", round(float(np.nanmedian(shuf_ctrl)), 3))
short = [r for r in S if int(r["reply_words"]) < 8]
print("short replies (<8 words) share: kw", f"{np.mean([int(r['reply_words'])<8 for r in S if r['group']=='kw']):.1%}",
      "ctrl", f"{np.mean([int(r['reply_words'])<8 for r in S if r['group']=='ctrl']):.1%}")

# ---------------- (c) hand labels
import glob
keymap = {k["sid"]: k for kf in glob.glob(os.path.join(OUT, "ctx_label_key_*.json")) for k in json.load(open(kf))}
L = []
for lf in glob.glob(os.path.join(OUT, "labels_*.jsonl")):
    for l in open(lf, encoding="utf-8-sig"):
        if l.strip():
            d = json.loads(l); d["cid"] = keymap[d["sid"]]["cid"]; d["sample"] = os.path.basename(lf); L.append(d)
if L:
    from sklearn.metrics import roc_auc_score
    sc = {r["cid"]: r for r in S}
    print("\n== (c) hand labels vs scores ==", collections.Counter(l["label"] for l in L))
    lab = [l for l in L if l["label"] in ("on", "off") and l["cid"] in sc]
    y = np.array([l["label"] == "off" for l in lab])
    for c in ["emb_ctx", "emb_parent", "emb_post", "emb_ctx_unmasked", "lex_overlap", "tfidf_ctx"]:
        x = np.array([f(sc[l["cid"]], c) for l in lab])
        ok = ~np.isnan(x)
        if y[ok].all() or (~y[ok]).all():
            continue
        auc = roc_auc_score(y[ok], -x[ok])
        print(f"{c:18s} AUC(off vs on, lower score = off) = {auc:.3f}  n_off={int(y[ok].sum())} n_on={int((~y[ok]).sum())}"
              f" | off median {np.median(x[ok][y[ok]]):.3f} on median {np.median(x[ok][~y[ok]]):.3f}")
    x = np.array([f(sc[l["cid"]], "emb_ctx") for l in lab])
    for nm, cut in cuts.items():
        below = x < cut
        print(f"emb_ctx < {nm} ({cut:.3f}): off {int((below & y).sum())}/{int(y.sum())} below; on {int((below & ~y).sum())}/{int((~y).sum())} below")
    for l in sorted(lab, key=lambda l: f(sc[l["cid"]], "emb_ctx")):
        print(f"   {l['sid']} {l['label']:3s} home={sc[l['cid']]['home']} emb_ctx={f(sc[l['cid']], 'emb_ctx'):.3f} lex={f(sc[l['cid']], 'lex_overlap'):.2f}")

# ---------------- (e) repetition
print("\n== (e) accounts by number of distinct NON-HOME subs (week) ==")
kwS = [r for r in S if r["group"] == "kw" and r["acct"]]
def nsubs(sel):
    d = collections.defaultdict(set)
    for r in kwS:
        if r["home"] == "0" and sel(r):
            d[r["acct"]].add(r["sub"])
    n = collections.Counter(min(len(v), 3) for v in d.values())
    return f"accts={len(d)} 1 sub={n[1]} 2 subs={n[2]} 3+ subs={n[3]}"
for nm, cut in cuts.items():
    print(f"[cut {nm}={cut:.3f}] triggered OFF-context (emb_ctx<cut), tiers A-D: {nsubs(lambda r: r['triggered']=='1' and f(r,'emb_ctx') < cut)}")
    print(f"[cut {nm}={cut:.3f}] triggered OFF-context, tiers A-C only:   {nsubs(lambda r: r['triggered']=='1' and r['tier']!='D' and f(r,'emb_ctx') < cut)}")
    print(f"[cut {nm}={cut:.3f}] triggered ON-context (emb_ctx>=cut):     {nsubs(lambda r: r['triggered']=='1' and f(r,'emb_ctx') >= cut)}")
print(f"any triggered kw reply:            {nsubs(lambda r: r['triggered']=='1')}")
print(f"any kw comment (A-D):              {nsubs(lambda r: True)}")
d = collections.defaultdict(set)
for r in rows:
    if r["home"] == "0" and r["acct"]:
        d[r["acct"]].add(r["sub"])
n = collections.Counter(min(len(v), 3) for v in d.values())
print(f"ALL commenters (baseline):         accts={len(d)} 1 sub={n[1]} 2 subs={n[2]} 3+ subs={n[3]}")

# ---------------- duplicate keyword texts (repetition of wording) and account-level features
print("\n== (g) repeated wording among keyword comments (own text, normalised, 4+ words) ==")
import re
KW = [json.loads(l) for l in open(os.path.join(OUT, "kw_items.jsonl"), encoding="utf-8") if '"tier": "X"' not in l]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kw as K
norm = lambda t: " ".join(re.findall(r"[a-z0-9']+", K.own_text(t).lower()))
grp = collections.defaultdict(list)
for r in KW:
    n = norm(r["body"])
    if len(n.split()) >= 4:
        grp[n].append(r)
dups = {k: v for k, v in grp.items() if len(v) >= 2}
same_acct_multi_sub = sum(1 for v in dups.values() if any(len({x["sub"] for x in v if x["acct"] == a}) >= 2 for a in {x["acct"] for x in v if x["acct"]}))
print(f"texts repeated 2+ times: {len(dups)}; spanning 2+ subs: {sum(1 for v in dups.values() if len({x['sub'] for x in v}) >= 2)}; "
      f"by 2+ accounts: {sum(1 for v in dups.values() if len({x['acct'] for x in v}) >= 2)}; same account in 2+ subs: {same_acct_multi_sub}")
print("sizes/words (no text):", sorted(((len(v), len(k.split()), len({x['sub'] for x in v}), len({x['acct'] for x in v})) for k, v in dups.items()), reverse=True)[:15])

print("\n== (g) account-level: accounts with 1+ keyword comment in a NON-home sub ==")
tot_c = collections.Counter(); kw_c = collections.Counter(); subs_all = collections.defaultdict(set); nh_kw = set()
trig_nh = collections.Counter()
for r in rows:
    a = r["acct"]
    if not a:
        continue
    tot_c[a] += 1; subs_all[a].add(r["sub"])
    if r["kw_tier"] in HIT:
        kw_c[a] += 1
        if r["home"] == "0":
            nh_kw.add(a); trig_nh[a] += int(r["triggered"])
share = [kw_c[a] / tot_c[a] for a in nh_kw]
print("accounts:", len(nh_kw), "| week comments per account:", q([tot_c[a] for a in nh_kw]),
      "| keyword share of their comments:", q(share), "| subs commented in:", q([len(subs_all[a]) for a in nh_kw]))
print("accounts with 3+ comments and keyword share >= 0.5:", sum(1 for a in nh_kw if tot_c[a] >= 3 and kw_c[a] / tot_c[a] >= 0.5),
      "| >= 0.8:", sum(1 for a in nh_kw if tot_c[a] >= 3 and kw_c[a] / tot_c[a] >= 0.8))
base = [kw_c[a] / tot_c[a] for a in tot_c if tot_c[a] >= 3]
print("all accounts with 3+ comments: keyword share", q(base, (50, 90, 99)), "n with share>=0.5:", sum(1 for x in base if x >= 0.5))
print("\n== (b2) thread concentration of NON-HOME triggered keyword replies ==")
th = collections.Counter(r["link_id"] for r in KW if not r["home"] and r["triggered"] and r["tier"] in HIT)
tot = sum(th.values())
top = th.most_common(10)
print(f"triggered non-home replies={tot} in {len(th)} threads; top1={top[0][1]/tot:.1%} top5={sum(c for _, c in top[:5])/tot:.1%} "
      f"top10={sum(c for _, c in top)/tot:.1%}; threads with 1 such reply: {sum(1 for c in th.values() if c == 1)}")
ths = collections.Counter(r["link_id"] for r in KW if not r["home"] and r["tier"] in HIT)
print(f"all non-home kw comments={sum(ths.values())} in {len(ths)} threads; top5 share={sum(c for _, c in ths.most_common(5))/sum(ths.values()):.1%}")
subs_top = collections.Counter(next(r["sub"] for r in KW if r["link_id"] == l) for l, _ in top)
print("subs of top-10 threads:", dict(subs_top))
# isolated triggered replies: the only keyword comment in its thread (closest panel analogue of the origin case)
iso = [r for r in KW if not r["home"] and r["triggered"] and r["tier"] in HIT and ths[r["link_id"]] == 1]
print("non-home triggered replies that are the ONLY keyword comment in their thread:", len(iso),
      "| their subs:", dict(collections.Counter(r["sub"] for r in iso)))
