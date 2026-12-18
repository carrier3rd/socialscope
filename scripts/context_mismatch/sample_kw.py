"""Draw random keyword hits per tier for hand-reading (precision). Prints sub, tier, post title and the comment's own
text with u/ mentions redacted; never prints authors. Writes the sample key (sample no -> cid, tier) privately.
  python sample_kw.py <per_tier> <seed> [tiers]   e.g. 40 1130 ABCDX
"""
import json, os, random, re, sys

DATA = os.path.expanduser(os.environ.get("SOCIALSCOPE_DATA", "~/socialscope_data"))  # Dec 3 2026: was a written-in server path
OUT = os.path.join(DATA, "coordination", "context_mismatch_dev")
U = re.compile(r"/?\bu/[A-Za-z0-9_-]+", re.I)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kw

n, seed = int(sys.argv[1]), int(sys.argv[2])
tiers = sys.argv[3] if len(sys.argv) > 3 else "ABCDX"
scope = sys.argv[4] if len(sys.argv) > 4 else "all"
items = [json.loads(l) for l in open(os.path.join(OUT, "kw_items.jsonl"), encoding="utf-8")]
rnd = random.Random(seed)
key = []
for t in tiers:
    pool = [r for r in items if r["tier"] == t and (scope == "all" or not r["home"])]
    samp = rnd.sample(pool, min(n, len(pool)))
    print(f"\n######## TIER {t}: {len(samp)} of {len(pool)}")
    for i, r in enumerate(samp):
        sid = f"{t}{i:02d}"
        key.append(dict(sid=sid, cid=r["cid"], tier=t, sub=r["sub"]))
        body = U.sub("u/[user]", kw.own_text(r["body"])).replace("\n", " ")
        body = " ".join(body.split())
        # show a window around the first name mention for long comments
        m = kw.NAME_MASK.search(body) or re.search(r"\bhas+an\b|\bdestiny\b", body, re.I)
        if len(body) > 420 and m:
            a = max(0, m.start() - 200); body = ("..." if a else "") + body[a:a + 420] + "..."
        elif len(body) > 420:
            body = body[:420] + "..."
        title = U.sub("u/[user]", r["post_title"] or "")[:120]
        print(f"[{sid}] r/{r['sub']} | title: {title}\n    {body}")
with open(os.path.join(OUT, f"kw_sample_key_{seed}.json"), "w", encoding="utf-8") as fh:
    json.dump(key, fh)
