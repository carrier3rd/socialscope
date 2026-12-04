"""Blind sample of TRIGGERED keyword replies for hand-labelling on/off-context. Shows sub, post title, parent text and
the reply (u/ mentions redacted, no authors, NO scores). Writes the key privately.
  python sample_ctx.py <n_nonhome> <n_home> <seed>
"""
import json, os, random, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kw

DATA = os.path.expanduser(os.environ.get("SOCIALSCOPE_DATA", "~/socialscope_data"))  # Dec 3 2026: was a written-in server path
OUT = os.path.join(DATA, "coordination", "context_mismatch_dev")
U = re.compile(r"/?\bu/[A-Za-z0-9_-]+", re.I)
nn, nh, seed = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
mode = sys.argv[4] if len(sys.argv) > 4 else "all"   # "passing": post title/body has no hit (mention only in the parent)
import glob
seen = {k["cid"] for f in glob.glob(os.path.join(OUT, "ctx_label_key_*.json")) for k in json.load(open(f))}
items = [json.loads(l) for l in open(os.path.join(OUT, "kw_items.jsonl"), encoding="utf-8")]
trig = [r for r in items if r["triggered"] and r["tier"] in "ABCD" and r["tier"] and r["cid"] not in seen
        and (mode != "passing" or r["post_tier"] not in ("A", "B", "C", "D"))]
print("pool non-home", sum(1 for r in trig if not r["home"]), "home", sum(1 for r in trig if r["home"]))
rnd = random.Random(seed)
samp = rnd.sample([r for r in trig if not r["home"]], nn) + rnd.sample([r for r in trig if r["home"]], nh)
rnd.shuffle(samp)
f = lambda s, n: (lambda x: x[:n] + ("..." if len(x) > n else ""))(" ".join(U.sub("u/[user]", s or "").split()))
key = []
for i, r in enumerate(samp):
    sid = f"L{seed % 100:02d}{i:02d}"
    key.append(dict(sid=sid, cid=r["cid"], sub=r["sub"], home=r["home"], tier=r["tier"]))
    par = "(post is the parent)" if r["parent_kind"] == "t3" else f(r["parent_text"], 450)
    print(f"[{sid}] r/{r['sub']}\n  TITLE: {f(r['post_title'], 160)}\n  BODY: {f(r['post_selftext'], 200)}\n"
          f"  PARENT: {par}\n  REPLY: {f(kw.own_text(r['body']), 600)}\n")
json.dump(key, open(os.path.join(OUT, f"ctx_label_key_{seed}.json"), "w"))
