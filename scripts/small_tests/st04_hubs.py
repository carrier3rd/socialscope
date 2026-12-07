"""ST-04 few hubs, September 2026 (development only; not a prediction).

Question (Kumar et al. 2018: the top 1% of source subreddits start 74% of hostile mobilizations): are the cross-
subreddit links that start an outsider wave concentrated in fewer source subreddits than ordinary cross-links?

Data: the Fault Line (wave attribution) September 2026 run, already on the server. No new pass, no download.
  - wave-starting links: waves labelled "link-traced" (one per wave, its busiest thread), source = the subreddit of
    the earliest Reddit link to the wave thread in [t0 - 12 h, t0] ("linking_sub"); kept when that subreddit is not
    the wave thread's own.
  - ordinary links: every link in the month's link tables (share links that could not be resolved are left out)
    whose target thread is in the threads table (threads with >= 5 comments in the month, so the same kind of
    thread a wave can happen in), posted from another subreddit, and whose target is not a link-traced wave
    thread. One per (source subreddit, target thread).
Measures (constants below, fixed before the run):
  A. Kumar's form: share of each group's links from that group's own top 1% of source subreddits.
  B. Size-matched: the same share in N_DRAWS random draws of ordinary links, each the size of the wave group (a
     smaller group is more concentrated by chance alone; this is the fair comparison for A).
  C. Fixed hubs: the top 1% of source subreddits by ordinary-link count; share of wave-starting links vs share of
     ordinary links that come from them.
Output: aggregate counts and shares only. No subreddit, thread or account names are written.
Unit: links (one per source subreddit and target thread), not posts or comments.

Usage (server): python -I st04_hubs.py WAVES_DETAIL.json PASS_DIR WAVES_CODE_DIR OUT.json
"""
import json
import os
import random
import sys

import numpy as np

TOP_FRAC = 0.01
N_DRAWS = 1000
SEED = 1
LINK_LABEL = "link-traced"


def top_share(counts, frac=TOP_FRAC):
    """Share of all links that come from the top frac of sources (at least one source)."""
    c = sorted(counts, reverse=True)
    if not c:
        return None
    k = max(1, int(round(len(c) * frac)))
    return sum(c[:k]) / sum(c)


def main():
    detail, pass_dir, code_dir, out = sys.argv[1:5]
    sys.path.insert(0, code_dir)
    import wvcommon as W  # the waves pipeline's own reader and sub key

    waves = json.load(open(detail, encoding="utf-8"))["waves"]
    link_rows = [w for w in waves if w.get("label") == LINK_LABEL]  # rows without a label (e.g. spread over threads) are not link-traced
    wave_threads = {int(w["thread"], 36) for w in link_rows}
    busiest = [w for w in link_rows if w["busiest"]]
    wave_src = [W.sub_hash(w["linking_sub"]) for w in busiest
                if w["linking_sub"] and w["linking_sub"].lower() != w["sub"].lower()]
    n_same_sub = sum(1 for w in busiest if w["linking_sub"] and w["linking_sub"].lower() == w["sub"].lower())

    thr = W.read_cols(os.path.join(pass_dir, "threads", "cur.npz.zst"))
    th_ids, th_sub = thr["th"], thr["s"]
    order = np.argsort(th_ids)
    th_ids, th_sub = th_ids[order], th_sub[order]
    wave_arr = np.array(sorted(wave_threads), dtype=np.uint64)

    pairs = set()
    n_links = n_kept = 0
    for f in sorted(os.listdir(os.path.join(pass_dir, "links"))):
        d = W.read_cols(os.path.join(pass_dir, "links", f))
        n_links += len(d["tgt"])
        tgt, s = d["tgt"], d["s"]
        idx = np.searchsorted(th_ids, tgt)
        idx[idx >= len(th_ids)] = 0
        known = th_ids[idx] == tgt
        cross = known & (th_sub[idx] != s) & (tgt != 0)
        cross &= ~np.isin(tgt, wave_arr)
        n_kept += int(cross.sum())
        pairs.update(zip(s[cross].tolist(), tgt[cross].tolist()))
        print(f, len(d["tgt"]), int(cross.sum()), flush=True)

    ordinary = [s for s, _ in pairs]
    ord_counts = {}
    for s in ordinary:
        ord_counts[s] = ord_counts.get(s, 0) + 1
    wave_counts = {}
    for s in wave_src:
        wave_counts[s] = wave_counts.get(s, 0) + 1

    rnd = random.Random(SEED)
    n = len(wave_src)
    draws = []
    for _ in range(N_DRAWS):
        cnt = {}
        for s in rnd.sample(ordinary, n):
            cnt[s] = cnt.get(s, 0) + 1
        draws.append(top_share(cnt.values()))
    draws.sort()

    k = max(1, int(round(len(ord_counts) * TOP_FRAC)))
    hubs = set(sorted(ord_counts, key=ord_counts.get, reverse=True)[:k])
    res = {
        "month": "2026-09", "unit": "links, one per (source subreddit, target thread)",
        "constants": {"TOP_FRAC": TOP_FRAC, "N_DRAWS": N_DRAWS, "SEED": SEED},
        "waves_link_traced_rows": len(link_rows), "waves_link_traced": len(busiest),
        "wave_links_cross_sub": n, "wave_links_same_sub_dropped": n_same_sub,
        "wave_source_subs": len(wave_counts),
        # join check: a wave source sub never seen among ordinary sources would hint at a key mismatch
        "wave_source_subs_seen_in_ordinary": sum(1 for s in wave_counts if s in ord_counts),
        "link_rows_read": n_links, "ordinary_link_rows_kept": n_kept, "ordinary_links": len(ordinary),
        "ordinary_source_subs": len(ord_counts),
        "A_top1pct_share": {"wave": top_share(wave_counts.values()), "ordinary": top_share(ord_counts.values())},
        "B_ordinary_size_matched": {"median": draws[N_DRAWS // 2], "p2_5": draws[int(N_DRAWS * 0.025)],
                                    "p97_5": draws[int(N_DRAWS * 0.975) - 1],
                                    "share_of_draws_at_or_above_wave": sum(x >= top_share(wave_counts.values())
                                                                           for x in draws) / N_DRAWS},
        "C_fixed_hubs": {"hubs": k, "wave_share_from_hubs": sum(1 for s in wave_src if s in hubs) / n,
                         "ordinary_share_from_hubs": sum(ord_counts[s] for s in hubs) / len(ordinary)},
    }
    json.dump(res, open(out, "w", encoding="utf-8"), indent=1)
    print(json.dumps(res, indent=1))
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
