"""Context-mismatch feasibility pass, step 1: extract keyword comments and per-comment timing for the DEV week only.

Reads ONLY the Nov 10-16 2026 panel (nov10/) and broad (broad/2026-11-10_to_2026-11-16/) zips. Never opens later weeks
or Bot Bouncer files. Processes one subreddit at a time (parents and posts are always in the same sub).

Writes to OUT (private; this folder may hold usernames):
  all_comments.csv  every comment, hashed account only: timing, depth, parent/post availability, keyword tiers
  kw_items.jsonl    every non-mod comment whose own (unquoted) text is tier A-D or X, with parent and post text
  posts_kw.csv      per-sub post counts and post keyword tiers
Prints aggregates only.
"""
import csv, glob, json, os, sys, time, zipfile, collections

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "repull_run"))
import kw
import common as C  # C.H(name) -> salted hash; the salt is never printed

DATA = os.path.expanduser(os.environ.get("SOCIALSCOPE_DATA", "~/socialscope_data"))  # Dec 3 2026: was a written-in server path
BASE = os.path.join(DATA, "reddit_pulls")
WEEK = "2026-11-10_to_2026-11-16"
DIRS = [os.path.join(BASE, "nov10", WEEK), os.path.join(BASE, "broad", WEEK)]
OUT = os.path.join(DATA, "coordination", "context_mismatch_dev")
HOME = {"destiny", "hasan_piker", "livestreamfail", "h3h3productions", "leftoversh3"}
REMOVED = {"[removed]", "[deleted]", "[ Removed by Reddit ]"}

for d in DIRS:
    assert WEEK in d and "nov17" not in d and "bb_" not in d


def recs(path):
    z = zipfile.ZipFile(path)
    for n in z.namelist():
        with z.open(n) as fh:
            for line in fh:
                try:
                    yield json.loads(line)
                except Exception:
                    continue


def subs():
    out = {}
    for d in DIRS:
        for f in glob.glob(os.path.join(d, "r_*_comments_" + WEEK + ".zip")):
            s = os.path.basename(f)[2:].split("_comments_")[0]
            out[s] = (f, f.replace("_comments_", "_posts_"))
    return out


def ctx_tier(*tiers):
    return "A" if "A" in tiers else ("B" if "B" in tiers else None)


def main():
    os.makedirs(OUT, exist_ok=True)
    t0 = time.time()
    fa = open(os.path.join(OUT, "all_comments.csv"), "w", newline="", encoding="utf-8")
    wa = csv.writer(fa)
    wa.writerow(["cid", "sub", "home", "acct", "excluded", "created", "depth", "parent_kind", "parent_in_data",
                 "parent_removed", "parent_created", "post_in_data", "post_created", "body_removed", "kw_tier",
                 "kw_streamers", "parent_tier", "post_tier", "triggered", "nwords", "score"])
    fk = open(os.path.join(OUT, "kw_items.jsonl"), "w", encoding="utf-8")
    fp = open(os.path.join(OUT, "posts_kw.csv"), "w", newline="", encoding="utf-8")
    wp = csv.writer(fp); wp.writerow(["sub", "n_posts", "A", "B", "C", "D", "X"])
    hcache = {}

    def H(a):
        if not a or a == "[deleted]":
            return ""
        h = hcache.get(a)
        if h is None:
            h = hcache[a] = C.H(a)
        return h

    for sub, (fc, fpst) in sorted(subs().items(), key=lambda x: x[0].lower()):
        posts = {}
        ptc = collections.Counter()
        if os.path.exists(fpst):
            for r in recs(fpst):
                pid = r.get("id")
                if not pid:
                    continue
                text = (r.get("title") or "") + "\n" + (r.get("selftext") or "")
                pt = kw.tier(kw.scan(text))
                ptc[pt] += 1
                posts[pid] = dict(created=float(r.get("created_utc") or 0), title=r.get("title") or "",
                                  selftext=(r.get("selftext") or "")[:2000], author=r.get("author") or "",
                                  tier=pt, num_comments=r.get("num_comments"),
                                  removed=(r.get("selftext") or "") in REMOVED or bool(r.get("removed_by_category")))
        wp.writerow([sub, len(posts)] + [ptc[k] for k in "ABCDX"])
        comments = {}
        for r in recs(fc):
            cid = r.get("id")
            if cid and cid not in comments:
                comments[cid] = (float(r.get("created_utc") or 0), r.get("author") or "", r.get("body") or "",
                                 r.get("parent_id") or "", r.get("link_id") or "", r.get("depth"), r.get("link_title") or "",
                                 r.get("distinguished"), r.get("score"), r.get("link_author") or "")
        home = int(sub.lower() in HOME)
        full_tier = {}  # cid -> tier of the comment's full body (as a parent), no context rule

        def ftier(cid):
            if cid not in full_tier:
                b = comments[cid][2]
                full_tier[cid] = kw.tier(kw.scan(b)) if b not in REMOVED else ""
            return full_tier[cid]

        tc = collections.Counter()
        for cid, c in comments.items():
            created, author, body, parent_id, link_id, depth, link_title, dist, score, link_author = c
            excl = int(author == "AutoModerator" or dist in ("moderator", "admin"))
            pk, _, pid = parent_id.partition("_")
            post_id = link_id.partition("_")[2]
            post = posts.get(post_id)
            body_removed = int(body in REMOVED)
            post_tier = post["tier"] if post is not None else kw.tier(kw.scan(link_title))
            if pk == "t1":
                par = comments.get(pid)
                p_in = par is not None
                p_removed = int(p_in and par[2] in REMOVED)
                p_created = par[0] if p_in else ""
                parent_tier = ftier(pid) if p_in else ""
            else:
                par = None
                p_in = post is not None
                p_removed = int(p_in and post["removed"])
                p_created = post["created"] if p_in else ""
                parent_tier = post_tier
            if body_removed:
                s = None; t = ""
            else:
                s = kw.scan(kw.own_text(body))
                t = kw.tier(s, ctx_tier(parent_tier, post_tier))
            trig = int(kw.is_hit(t) and (kw.is_hit(parent_tier) or kw.is_hit(post_tier)))
            wa.writerow([cid, sub, home, H(author), excl, int(created), depth if depth is not None else "", pk, int(p_in),
                         p_removed, int(p_created) if p_created != "" else "", int(post is not None),
                         int(post["created"]) if post is not None else "", body_removed, t,
                         "|".join(kw.streamers(s)) if s else "", parent_tier, post_tier, trig, len(body.split()),
                         score if score is not None else ""])
            if t and not excl:
                tc[t] += 1
                rec = dict(cid=cid, sub=sub, home=home, author=author, acct=H(author), created=int(created), depth=depth,
                           score=score, body=body[:4000], tier=t, streamers=kw.streamers(s), scan=s, link_id=link_id,
                           parent_id=parent_id, parent_kind=pk, parent_in_data=int(p_in), parent_removed=p_removed,
                           parent_created=int(p_created) if p_created != "" else None,
                           parent_text=(par[2][:3000] if par is not None else (post["title"] + "\n" + post["selftext"]
                                                                                 if post is not None else link_title)),
                           parent_acct=H(par[1]) if par is not None else (H(post["author"]) if post is not None else H(link_author)),
                           parent_tier=parent_tier, post_in_data=int(post is not None),
                           post_title=post["title"] if post is not None else link_title,
                           post_selftext=post["selftext"][:1500] if post is not None else "",
                           post_created=int(post["created"]) if post is not None else None,
                           post_tier=post_tier, post_num_comments=post["num_comments"] if post is not None else None,
                           triggered=trig)
                fk.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(f"{sub:24s} posts={len(posts):6d} posts_hit={sum(ptc[k] for k in 'ABCD'):4d} comments={len(comments):7d} "
              + " ".join(f"{k}={tc[k]}" for k in "ABCDX") + f" t={time.time()-t0:.0f}s", flush=True)
        del comments, posts, full_tier
    fa.close(); fk.close(); fp.close()
    print("done", f"{time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
