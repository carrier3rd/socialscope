#!/usr/bin/env python3
"""Hash r/BotBouncer ban-list posts into a set of hashed account ids.

Usage: python3 -I load_bb.py <out_npz> <salt_file> <zip> [<zip> ...]
Only posts flaired 'banned' count. Usernames are hashed on load and never printed.

Changed Dec 21 2026 (Regent bug list B10): the zips are no longer deleted after reading (they were the only copy of
the Bot Bouncer pulls), and listings created inside a locked window (locks.py, e.g. Bot Bouncer rules Dec 1-31 2026)
are skipped, counted under "_locked", never read for flair or name. Only the Bot Bouncer lock applies here: the other
locks seal Reddit comment windows, and earlier ban lists were built from Bot Bouncer listings inside them.
"""
import sys, os, json, zipfile, hashlib, io, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import locks  # noqa: E402
BB_LOCKS = [l for l in locks.LOCKS if l.name == "Bot Bouncer rules"]
assert BB_LOCKS, "locks.py has no 'Bot Bouncer rules' lock"
from collections import Counter
import numpy as np

out, salt_file = sys.argv[1:3]
salt = open(salt_file, "rb").read().strip()
flairs = Counter()
banned = set()
for zp in sys.argv[3:]:
    zf = zipfile.ZipFile(zp)
    for name in zf.namelist():
        if not name.endswith(".jsonl"):
            continue
        for line in io.TextIOWrapper(zf.open(name), encoding="utf-8", errors="replace"):
            try:
                d = json.loads(line)
            except Exception:
                continue
            t = d.get("created_utc")
            try:
                t = int(float(t))
            except (TypeError, ValueError):
                flairs["_no_time"] += 1     # no creation time: its window cannot be checked, so skip it
                continue
            if locks.closed(t, t + 1, BB_LOCKS):
                flairs["_locked"] += 1
                continue
            fl = (d.get("link_flair_text") or "").lower()
            flairs[fl] += 1
            m = re.match(r"Overview for (\S+)", d.get("title") or "")
            if not m:
                flairs["_notitle"] += 1
                continue
            if fl == "banned":
                h = hashlib.sha256(salt + m.group(1).encode("utf-8")).digest()[:8]
                banned.add(int.from_bytes(h, "big"))
    zf.close()  # Dec 21 2026: no os.remove here any more (B10); the pulls are kept.
np.save(out, np.array(sorted(banned), dtype=np.uint64))
print("flairs:", dict([kv for kv in flairs.most_common() if kv[0] not in ("_locked", "_no_time")][:8]), "locked skipped:", flairs["_locked"], "no time:", flairs["_no_time"],
      "banned accounts:", len(banned))
