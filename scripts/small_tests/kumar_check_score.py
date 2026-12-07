#!/usr/bin/env python3
"""Edison Kumar check: score K1-K9 from the run outputs (Dec 6 2026, draft 3; written before any result exists).

Reads R/<arm>_<group>/ (v3.json, v4c/meta.json, v4c/sweep.json, st01.json, min2.json, st02.json) for arm H and C,
group mob and ctl, and writes R/score.json (counts only; no names). Standard library only.

Per test and arm, rate = flagged / accounts, for the mobilizer folder (m) and the control folder (c):
  test       flagged                                   accounts (loaded by the script)  grouped?
  ST-13 v3   v3_real_only.accounts_flagged             v3.json accounts                 yes (top-10 sizes)
  ST-13 v4c  grid row at the SHARED cut, real.flagged  v4c/meta.json accounts           yes (top-5 sizes)
  ST-01 SEC  real.SEC                                  st01.json accounts_eligible      no
  ST-01 MIN2 real_min2                                 min2.json accounts_eligible      no
SHARED cut (v4c, and ST-02 reported beside): the stricter (smaller) of the two folders' chosen cuts, so both groups
are scored at one cut; if either folder has no chosen cut the line is not scorable.
A line MISSES only if BOTH (owner, Dec 6 2026): rate(m) - rate(c) >= 0.01 AND one-sided Fisher exact p < 0.01 for
"mobilizers flagged more often". For grouped tests the Fisher table counts each flagged group once: units =
accounts - flagged + groups. Groups are known from the size list; if the list is full and its sizes add up to less
than the flagged count, the rest is counted as ceil(rest / smallest listed size) groups (the fewest possible).
Otherwise HIT. Both folders flagging nobody is a HIT.
K1 v3 H, K2 v3 C, K3 v4c H, K4 v4c C, K5 SEC H, K6 SEC C, K7 MIN2 H, K8 MIN2 C;
K9 precondition: v4c has a chosen cut in all four folders.
ST-02 v2 is run and reported beside with the same arithmetic, not scored (owner, Dec 6 2026: its thread background
is computed from the folder's own people, which is unequal between the groups).
usage: python -I kumar_check_score.py R
"""
import json, math, sys
from pathlib import Path

MARGIN = 0.01
ALPHA = 0.01


def fisher_greater(a, n1, b, n2):
    """P(X >= a), X hypergeometric: a of n1 flagged in m, b of n2 in c, margins fixed."""
    k, n = a + b, n1 + n2
    den = math.comb(n, k)
    return min(1.0, sum(math.comb(n1, x) * math.comb(n2, k - x) for x in range(a, min(k, n1) + 1)) / den)


def groups(flagged, sizes, listed_max):
    if not flagged:
        return 0
    rest = flagged - sum(sizes)
    g = len(sizes)
    if rest > 0 and len(sizes) >= listed_max and sizes:
        g += math.ceil(rest / min(sizes))
    return g


def line(m, c, grouped):
    """m, c: dict flagged, accounts, (sizes, listed_max)."""
    out = {"m": m, "c": c}
    if not m["accounts"] or not c["accounts"]:
        return {**out, "result": "not scorable", "why": "no accounts"}
    rm, rc = m["flagged"] / m["accounts"], c["flagged"] / c["accounts"]
    if grouped:
        gm, gc = groups(m["flagged"], m["sizes"], m["listed_max"]), groups(c["flagged"], c["sizes"], c["listed_max"])
        um, uc = m["accounts"] - m["flagged"] + gm, c["accounts"] - c["flagged"] + gc
    else:
        gm, gc, um, uc = m["flagged"], c["flagged"], m["accounts"], c["accounts"]
    p = fisher_greater(gm, um, gc, uc)
    # exact integer form of rate(m) - rate(c) >= 0.01 (second review, Dec 6 2026: float subtraction can fall
    # just under 0.01 at the boundary)
    big = 100 * (m["flagged"] * c["accounts"] - c["flagged"] * m["accounts"]) >= m["accounts"] * c["accounts"]
    miss = big and (p < ALPHA)
    return {**out, "rate_m": round(rm, 5), "rate_c": round(rc, 5), "diff": round(rm - rc, 5),
            "units_m": [gm, um], "units_c": [gc, uc], "fisher_p": p, "result": "MISS" if miss else "HIT"}


def at_cut(sweep, cut):
    return next(r for r in sweep["grid"] if r["cut"] == cut)


def main(R):
    R = Path(R)
    J = lambda f, *p: json.loads((R / f).joinpath(*p).read_text(encoding="utf-8"))
    res, k = {}, 0
    for test in ("v3", "v4c", "SEC", "MIN2"):
        for arm in ("H", "C"):
            k += 1
            d = {}
            for g in ("mob", "ctl"):
                F = f"{arm}_{g}"
                if test == "v3":
                    v = J(F, "v3.json")
                    d[g] = {"flagged": v["v3_real_only"]["accounts_flagged"], "accounts": v["accounts"],
                            "sizes": v["v3_real_only"]["group_sizes_top10"], "listed_max": 10}
                elif test == "SEC":
                    v = J(F, "st01.json")
                    d[g] = {"flagged": v["real"]["SEC"], "accounts": v["accounts_eligible"]}
                elif test == "MIN2":
                    v = J(F, "min2.json")
                    d[g] = {"flagged": v["real_min2"], "accounts": v["accounts_eligible"]}
            if test == "v4c":
                sw = {g: J(f"{arm}_{g}", "v4c", "sweep.json") for g in ("mob", "ctl")}
                cuts = [sw[g]["chosen_cut"] for g in ("mob", "ctl")]
                if None in cuts:
                    res[f"K{k}"] = {"test": test, "arm": arm, "result": "not scorable", "chosen_cuts": cuts,
                                    "why": "no chosen cut in a folder"}
                    continue
                cut = min(cuts)
                for g in ("mob", "ctl"):
                    r = at_cut(sw[g], cut)["real"]
                    d[g] = {"flagged": r["flagged"], "accounts": J(f"{arm}_{g}", "v4c", "meta.json")["accounts"],
                            "sizes": r["groups"], "listed_max": 5}
                res[f"K{k}"] = {"test": test, "arm": arm, "chosen_cuts": cuts, "shared_cut": cut,
                                **line(d["mob"], d["ctl"], True)}
                continue
            res[f"K{k}"] = {"test": test, "arm": arm, **line(d["mob"], d["ctl"], test == "v3")}
    cuts = {F: J(F, "v4c", "sweep.json")["chosen_cut"] for F in ("H_mob", "H_ctl", "C_mob", "C_ctl")}
    res["K9"] = {"test": "precondition: v4c chosen cut in all four folders", "chosen_cuts": cuts,
                 "result": "HIT" if None not in cuts.values() else "MISS"}
    beside = {}
    for arm in ("H", "C"):
        st = {g: J(f"{arm}_{g}", "st02.json") for g in ("mob", "ctl")}
        cuts2 = [st[g]["chosen_cut"] for g in ("mob", "ctl")]
        if None in cuts2:
            beside[arm] = {"result": "not scorable", "chosen_cuts": cuts2}
            continue
        cut = min(cuts2)
        d = {}
        for g in ("mob", "ctl"):
            row = next((r for r in st[g]["grid"] if r["cut"] == cut), None)
            # the ST-02 grid stops early once nothing is flagged at stricter cuts: then 0 flagged
            r = row["real"] if row else {"flagged": 0, "groups": []}
            d[g] = {"flagged": r["flagged"], "accounts": J(f"{arm}_{g}", "v3.json")["accounts"],
                    "sizes": r["groups"], "listed_max": 5}
        beside[arm] = {"chosen_cuts": cuts2, "shared_cut": cut, "accounts_note": "accounts loaded by v3 (all comments)",
                       **line(d["mob"], d["ctl"], True)}
    res["beside_ST02_v2"] = beside
    (R / "score.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps({x: res[x].get("result") for x in res if x.startswith("K")}, indent=1))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
