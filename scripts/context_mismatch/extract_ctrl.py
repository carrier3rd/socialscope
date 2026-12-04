"""Comparison sample for the off-context score: random NON-keyword comments (tier '' i.e. no hit and no excluded name)
from the same subs, with their parent and post text. Up to N per sub, chosen by a fixed seed. DEV week only.
Writes OUT/ctrl_items.jsonl (private: holds authors). Prints counts only.
"""
import csv, json, os, random, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extract as E

N = int(sys.argv[1]) if len(sys.argv) > 1 else 800
rows = collections.defaultdict(list)
for r in csv.DictReader(open(os.path.join(E.OUT, "all_comments.csv"), encoding="utf-8")):
    if r["kw_tier"] == "" and r["excluded"] == "0" and r["body_removed"] == "0" and r["acct"]:
        rows[r["sub"]].append(r["cid"])
rnd = random.Random(1130)
want = {s: set(rnd.sample(v, min(N, len(v)))) for s, v in rows.items()}
fo = open(os.path.join(E.OUT, "ctrl_items.jsonl"), "w", encoding="utf-8")
for sub, (fc, fpst) in sorted(E.subs().items()):
    posts = {}
    for r in E.recs(fpst):
        posts[r.get("id")] = dict(created=float(r.get("created_utc") or 0), title=r.get("title") or "",
                                  selftext=(r.get("selftext") or "")[:2000], author=r.get("author") or "")
    comments = {}
    for r in E.recs(fc):
        comments.setdefault(r.get("id"), r)
    k = 0
    for cid in want.get(sub, ()):
        r = comments[cid]
        pk, _, pid = (r.get("parent_id") or "").partition("_")
        post = posts.get((r.get("link_id") or "").partition("_")[2])
        if pk == "t1":
            par = comments.get(pid)
            ptext = (par.get("body") or "")[:3000] if par else None
        else:
            ptext = (post["title"] + "\n" + post["selftext"]) if post else (r.get("link_title") or "")
        fo.write(json.dumps(dict(cid=cid, sub=sub, home=int(sub.lower() in E.HOME), author=r.get("author"),
                                 body=(r.get("body") or "")[:4000], parent_kind=pk, parent_text=ptext,
                                 post_title=post["title"] if post else (r.get("link_title") or ""),
                                 post_selftext=post["selftext"][:1500] if post else ""), ensure_ascii=False) + "\n")
        k += 1
    print(sub, k, flush=True)
    del comments, posts
fo.close()
