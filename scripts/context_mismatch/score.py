"""Off-context scores for keyword comments (kw_items, tiers A-D) and a non-keyword comparison sample (ctrl_items).

For each comment: reply = own (unquoted) text; parent = parent comment body, or post title+body for top-level comments;
post = post title + first 500 chars of body. Streamer names are masked to a neutral word in all texts (kw.mask) so a
shared name cannot make two texts look related; unmasked variants are kept for comparison.

Scores (higher = more related):
  emb_parent, emb_post   cosine of bge-small-en-v1.5 embeddings (masked)
  emb_ctx                max(emb_parent, emb_post)          <- primary score, fixed before any hand-check
  emb_ctx_unmasked       same without masking
  lex_overlap            share of the reply's content words found in parent+post (masked, stopwords out)
  tfidf_ctx              TF-IDF cosine reply vs parent+post (fit on all texts here)
  emb_shuffled           cosine of the reply with a random other parent in the same sub (what "unrelated" looks like)
Writes OUT/scores.csv (cid, group, sub, home, tier, triggered, acct hash, scores); no names, no text.
Run with the ctxm venv python (torch CPU, sentence-transformers). Keeps threads and batch small for the server.
"""
import csv, json, os, random, re, sys, time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kw

DATA = os.path.expanduser(os.environ.get("SOCIALSCOPE_DATA", "~/socialscope_data"))  # Dec 3 2026: was a written-in server path
OUT = os.path.join(DATA, "coordination", "context_mismatch_dev")
URLRX = re.compile(r"https?://\S+")
MDLINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
WORD = re.compile(r"[a-z][a-z']+")
STOP = set("""a about above after again against all am an and any are aren't as at be because been before being below
between both but by can can't cannot could couldn't did didn't do does doesn't doing don't down during each few for from
further had hadn't has hasn't have haven't having he he'd he'll he's her here here's hers herself him himself his how how's
i i'd i'll i'm i've if in into is isn't it it's its itself let's me more most mustn't my myself no nor not of off on once
only or other ought our ours ourselves out over own same shan't she she'd she'll she's should shouldn't so some such than
that that's the their theirs them themselves then there there's these they they'd they'll they're they've this those
through to too under until up very was wasn't we we'd we'll we're we've were weren't what what's when when's where where's
which while who who's whom why why's with won't would wouldn't you you'd you'll you're you've your yours yourself
yourselves just like get got also really even still yeah lol im dont thats people think know one would much well
someone go going say said""".split())


def clean(t):
    t = kw.own_text(t or "")
    t = MDLINK.sub(lambda m: m.group(1), t)
    t = URLRX.sub(" ", t)
    return " ".join(t.split())


def cwords(t):
    return {w for w in WORD.findall(t.lower()) if w not in STOP and len(w) > 2}


def main():
    t0 = time.time()
    import torch
    torch.set_num_threads(3)
    from sentence_transformers import SentenceTransformer
    from sklearn.feature_extraction.text import TfidfVectorizer
    model = SentenceTransformer("BAAI/bge-small-en-v1.5", device="cpu")
    model.max_seq_length = 128
    CTRL_PER_SUB = 300
    items = []
    ctrl_n = {}
    for f, g in (("kw_items.jsonl", "kw"), ("ctrl_items.jsonl", "ctrl")):
        for l in open(os.path.join(OUT, f), encoding="utf-8"):
            r = json.loads(l)
            if g == "kw" and r["tier"] not in ("A", "B", "C", "D"):
                continue
            if r.get("parent_text") is None or r["parent_text"] in ("[removed]", "[deleted]"):
                r["parent_text"] = ""
            if g == "ctrl":
                ctrl_n[r["sub"]] = ctrl_n.get(r["sub"], 0) + 1
                if ctrl_n[r["sub"]] > CTRL_PER_SUB:
                    continue
            r["g"] = g
            items.append(r)
    print("items", len(items), flush=True)
    R = [clean(r["body"]) for r in items]
    P = [clean(r["parent_text"]) for r in items]
    T = [clean((r.get("post_title") or "") + ". " + (r.get("post_selftext") or "")[:500]) for r in items]
    cache = os.path.join(OUT, "emb_cache"); os.makedirs(cache, exist_ok=True)

    def enc(xs, name=None):
        p = os.path.join(cache, f"{name}_{len(xs)}.npy") if name else None
        if p and os.path.exists(p):
            return np.load(p)
        E = np.zeros((len(xs), 384), "float32")
        for s0 in range(0, len(xs), 2000):
            E[s0:s0 + 2000] = model.encode(xs[s0:s0 + 2000], batch_size=32, convert_to_numpy=True,
                                           normalize_embeddings=True, show_progress_bar=False)
            print(f"   {name}: {min(s0 + 2000, len(xs))}/{len(xs)} {time.time()-t0:.0f}s", flush=True)
        if p:
            np.save(p, E)
        return E
    # dedupe parent/post texts before encoding (many replies share them)
    def enc_unique(xs, name):
        u = sorted(set(xs)); idx = {x: i for i, x in enumerate(u)}
        E = enc(u, name); return E[[idx[x] for x in xs]]
    Rm, Pm, Tm = [kw.mask(x) for x in R], [kw.mask(x) for x in P], [kw.mask(x) for x in T]
    eR = enc(Rm, "reply_m"); print("enc replies", f"{time.time()-t0:.0f}s", flush=True)
    eP = enc_unique(Pm, "parent_m"); eT = enc_unique(Tm, "post_m"); print("enc ctx", f"{time.time()-t0:.0f}s", flush=True)
    # unmasked variant only for keyword items (ctrl texts have no names, so masked == unmasked there)
    kwi = [i for i, r in enumerate(items) if r["g"] == "kw"]
    eRu, ePu, eTu = eR.copy(), eP.copy(), eT.copy()
    eRu[kwi] = enc([R[i] for i in kwi], "reply_u")
    ePu[kwi] = enc_unique([P[i] for i in kwi], "parent_u"); eTu[kwi] = enc_unique([T[i] for i in kwi], "post_u")
    print("enc unmasked", f"{time.time()-t0:.0f}s", flush=True)
    s_par = (eR * eP).sum(1); s_post = (eR * eT).sum(1)
    s_par_u = (eRu * ePu).sum(1); s_post_u = (eRu * eTu).sum(1)
    has_par = np.array([bool(p.strip()) for p in P])
    s_par = np.where(has_par, s_par, np.nan); s_par_u = np.where(has_par, s_par_u, np.nan)
    # shuffled baseline: a random other item's parent from the same sub
    rnd = random.Random(7); by_sub = {}
    for i, r in enumerate(items):
        by_sub.setdefault(r["sub"], []).append(i)
    shuf = np.array([rnd.choice(by_sub[r["sub"]]) for r in items])
    s_shuf = (eR * eP[shuf]).sum(1)
    tf = TfidfVectorizer(min_df=2, stop_words="english", sublinear_tf=True)
    tf.fit(Rm + [a + " " + b for a, b in zip(Pm, Tm)])
    XR = tf.transform(Rm); XC = tf.transform([a + " " + b for a, b in zip(Pm, Tm)])
    s_tfidf = np.asarray(XR.multiply(XC).sum(1)).ravel()
    with open(os.path.join(OUT, "scores.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["cid", "group", "sub", "home", "tier", "triggered", "parent_kind", "acct", "reply_words", "emb_parent",
                    "emb_post", "emb_ctx", "emb_parent_unmasked", "emb_post_unmasked", "emb_ctx_unmasked", "lex_overlap",
                    "tfidf_ctx", "emb_shuffled"])
        for i, r in enumerate(items):
            rw = cwords(Rm[i]); cw = cwords(Pm[i] + " " + Tm[i])
            lex = len(rw & cw) / len(rw) if rw else float("nan")
            ctx = np.nanmax([s_par[i], s_post[i]]); ctxu = np.nanmax([s_par_u[i], s_post_u[i]])
            w.writerow([r["cid"], r["g"], r["sub"], r["home"], r.get("tier", ""), r.get("triggered", ""), r["parent_kind"],
                        r.get("acct", ""), len(R[i].split())] +
                       [f"{x:.4f}" for x in (s_par[i], s_post[i], ctx, s_par_u[i], s_post_u[i], ctxu, lex, s_tfidf[i], s_shuf[i])])
    print("done", f"{time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
