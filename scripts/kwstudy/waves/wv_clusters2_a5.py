"""Sub clusters, version 2: score the blind face check A5 and close the acceptance record. Dec 2 2026.

  python -I wv_clusters2_a5.py OUT_DIR RATINGS_1 RATINGS_2

OUT_DIR is wv_clusters2.py's output folder. Each ratings file is one rater's answers to a5_sheet.txt: one line per
item, "<item number> yes" or "<item number> no" (other lines are ignored; every item must be answered exactly once).
The two files must differ (the same file twice, or byte-identical files, is refused: review finding 8, Dec 2 2026).
This is the only program that opens a5_key_DO_NOT_OPEN.json. It writes acceptance_final.json and refuses to
overwrite it. No flags: the pass line is in cluster2_constants.py.

Yes-share of a version = the share of its A5_DRAWS drawn subs whose cluster was rated yes (an item drawn by several
subs counts once per draw). A5 passes when version 2's yes-share is at least A5_MIN_MARGIN_POINTS points above
version 1's for BOTH raters. The candidate passes the acceptance test only if A1-A5 all pass.
"""
import json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wvcommon as W  # noqa: E402
import wv_clusters2 as CL2  # noqa: E402

LINE = re.compile(r"^\s*(\d{1,3})\s*[:.)]?\s*(yes|no)\s*$", re.I)


def read_ratings(path, items):
    got = {}
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            m = LINE.match(line)
            if not m:
                continue
            k = f"{int(m.group(1)):02d}"
            if k not in items:
                raise W.Refused(f"{path}: item {k} is not on the sheet")
            if k in got:
                raise W.Refused(f"{path}: item {k} is answered twice")
            got[k] = m.group(2).lower() == "yes"
    missing = sorted(set(items) - set(got))
    if missing:
        raise W.Refused(f"{path}: no answer for item(s) {', '.join(missing)}")
    return got


def yes_share(items, got, version, draws):
    tot = sum(v["draws"] for v in items.values() if v["version"] == version)
    if tot != draws:
        raise W.Refused(f"key: {version} has {tot} draws, expected {draws}")
    return sum(v["draws"] for k, v in items.items() if v["version"] == version and got[k]) / draws


def main(argv):
    if len(argv) != 3:
        sys.exit("usage: python -I wv_clusters2_a5.py OUT_DIR RATINGS_1 RATINGS_2")
    out, r1, r2 = argv
    C = W.load_constants()
    K = CL2.load_constants2()
    stamp = CL2.Stamp(C, K)
    final = os.path.join(out, "acceptance_final.json")
    if os.path.exists(final):
        raise W.Refused(f"{final} exists; the face check is scored once")
    acc = W.load_json(os.path.join(out, "acceptance.json"), stamp)
    frozen = open(os.path.join(out, "FROZEN.sha256")).read().split()[0]
    if W.file_sha256(os.path.join(out, "clusters.npz.zst")) != frozen or frozen != acc["table_sha256"]:
        raise W.Refused("the cluster table does not match its frozen record")
    key = json.load(open(os.path.join(out, "a5_key_DO_NOT_OPEN.json"), encoding="utf-8"))
    items, draws = key["items"], key["draws_per_version"]
    if os.path.abspath(r1) == os.path.abspath(r2) or W.file_sha256(r1) == W.file_sha256(r2):
        raise W.Refused("the two ratings files are the same file or identical; A5 needs two separate raters")
    raters = []
    for path in (r1, r2):
        got = read_ratings(path, items)
        s2, s1 = yes_share(items, got, "v2", draws), yes_share(items, got, "v1", draws)
        margin = round((s2 - s1) * 100, 6)
        raters.append({"ratings_sha256": W.file_sha256(path), "yes_share_v2": s2, "yes_share_v1": s1,
                       "margin_points": margin, "pass": bool(margin >= K.A5_MIN_MARGIN_POINTS)})
    a5 = {"raters": raters, "pass_line": f"version 2 minus version 1 at least {K.A5_MIN_MARGIN_POINTS} points, both raters",
          "pass": bool(all(r["pass"] for r in raters))}
    acc = {k: v for k, v in acc.items() if k != "_stamp"}
    acc["A5_face_check"] = a5
    acc["all_pass"] = bool(acc["A1_to_A4_all_pass"] and a5["pass"])
    acc["verdict"] = ("candidate passes the acceptance test; use needs a dated owner decision" if acc["all_pass"]
                      else "candidate fails the acceptance test; version 1 stays")
    W.save_json(final, acc, stamp)
    print(f"A5: " + "; ".join(f"rater {i + 1} v2 {r['yes_share_v2']:.0%} vs v1 {r['yes_share_v1']:.0%} "
                              f"({'pass' if r['pass'] else 'FAIL'})" for i, r in enumerate(raters)) + f". {acc['verdict']}")


if __name__ == "__main__":
    main(sys.argv[1:])
