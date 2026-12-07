#!/usr/bin/env python3
"""Edison Kumar check: build the four comment folders the frozen tests run on (Dec 6 2026; draft 3 after the
independent review: activity-matched controls, subreddit names made safe, skip accounts dropped, fresh OUT only).

Reads (private, on the PC; nothing here is published):
  refdata/kumar_reference/people_matched.tsv   key, arm, role (mobilizer / control_matched), rule, author, s30, s14,
                                       partner (from kumar_rematch.py; each mobilizer with one control matched on
                                       activity in the source subreddit before the link; unmatched mobilizers have
                                       no partner and are left out)
  refdata/kumar_dump/links.json        link time per key
  refdata/kumar_people/comments/*.parquet and refdata/kumar_people2/comments/*.parquet
                                       every comment by the people, 2013-12..2017-04 (no text)
Writes OUT/<arm>_<group>/kumar_<arm>_<group>/r_<sub>_comments_kumar.zip, one JSONL zip per subreddit, the format the
frozen Edison scripts load (fields id, author, subreddit, created_utc, link_id, parent_id), for
  arm  H (hostile mobilizations) and C (friendly)
  group mob (MAIN-rule mobilizers with a matched control) and ctl (those controls)
Each person contributes their comments in [link - WINDOW_BEFORE_S, link + WINDOW_AFTER_S) for every link where they
have that role; a comment that falls in two of their windows is written once. Controls are never a mobilizer anywhere
in the sample (kumar_rematch.py), so nobody has two roles; the build stops if that ever fails.
Subreddit names are lower-cased (one file per subreddit whatever the spelling in the data) and any character outside
[a-z0-9] becomes "-", underscores included, so no name can contain "_comments_" (the loaders split file names on it;
second review, Dec 6 2026: "comments", "comments_x" and "x_comments" still split wrongly with "_" kept). Reddit
names never contain "-", so no two real names meet; a missing name becomes "-none-". The record's "subreddit" field
gets the same name. Comments by [deleted] / AutoModerator, or missing id or time, are
dropped (the frozen scripts drop them too). OUT must not exist yet.
Also writes OUT/counts.json: people and comments per folder (aggregate only).
Unit: comments. Standard library + duckdb.
usage: python -I kumar_check_build.py OUT_DIR
"""
import collections, csv, glob, json, os, re, sys, zipfile

import duckdb

# Dec 6 2026, after the run: the frozen copy (57e5138) named the folder by its full local path; this resolves to the
# same folder on the machine that ran it (see the dated addendum in docs/edison-kumar-check-predictions.md).
REF = os.path.join(os.path.expanduser("~"), "socialscope_data", "refdata")
PEOPLE = os.path.join(REF, "kumar_reference", "people_matched.tsv")
LINKS = os.path.join(REF, "kumar_dump", "links.json")
HIST = [os.path.join(REF, "kumar_people", "comments"), os.path.join(REF, "kumar_people2", "comments")]
SKIP = {"[deleted]", "AutoModerator"}
WINDOW_BEFORE_S = 14 * 86400
WINDOW_AFTER_S = 14 * 86400
COLS = ("id", "author", "subreddit", "created_utc", "link_id", "parent_id")


def q(p):
    return p.replace("\\", "/")


def safe_sub(sub):
    if sub is None:
        return "-none-"
    s = re.sub(r"[^a-z0-9]", "-", str(sub).lower()) or "-empty-"
    return "comments-" if s == "comments" else s   # r_comments_comments_kumar would split to "r"


def main(out):
    if os.path.exists(out):
        sys.exit(f"{out} exists; give a new folder")
    t_of = {str(l["key"]): int(l["link_utc"]) for l in json.load(open(LINKS, encoding="utf-8"))}
    rows = [r for r in csv.DictReader(open(PEOPLE, encoding="utf-8"), delimiter="\t")
            if r["rule"] == "main" and r["partner"] and r["author"] not in SKIP and r["partner"] not in SKIP]
    bad = {r["role"] for r in rows} - {"mobilizer", "control_matched"}
    if bad:
        sys.exit(f"unexpected roles {sorted(bad)}")
    roles = collections.defaultdict(set)
    for r in rows:
        roles[r["author"]].add(r["role"])
    dual = {a for a, s in roles.items() if len(s) > 1}
    if dual:
        sys.exit(f"{len(dual)} people have two roles; kumar_rematch.py should prevent this")
    win = []   # (folder, author, lo, hi)
    for r in rows:
        t = t_of[r["key"]]
        win.append((f"{r['arm']}_{'mob' if r['role'] == 'mobilizer' else 'ctl'}", r["author"],
                    t - WINDOW_BEFORE_S, t + WINDOW_AFTER_S))
    con = duckdb.connect()
    con.execute("SET threads TO 2"); con.execute("SET memory_limit = '1500MB'")
    con.execute("SET preserve_insertion_order = false")
    con.execute("CREATE TABLE win(folder VARCHAR, author VARCHAR, lo BIGINT, hi BIGINT)")
    con.executemany("INSERT INTO win VALUES (?,?,?,?)", win)
    got = collections.defaultdict(dict)   # folder -> comment id -> row
    files = sorted(f for h in HIST for f in glob.glob(os.path.join(h, "*.parquet")))
    for h in HIST:   # second review, Dec 6 2026: each history folder must be there, not just one of them
        if not glob.glob(os.path.join(h, "*.parquet")):
            sys.exit(f"no history files in {h}")
    for n, f in enumerate(files, 1):
        for folder, *row in con.execute(
                f"SELECT DISTINCT w.folder, {', '.join('c.' + c for c in COLS)} FROM read_parquet('{q(f)}') c "
                "JOIN win w ON c.author = w.author AND c.created_utc >= w.lo AND c.created_utc < w.hi").fetchall():
            if row[0] is None or row[3] is None or row[1] in SKIP:
                continue
            row[2] = safe_sub(row[2])
            got[folder][row[0]] = tuple(row)
        if n % 1000 == 0:
            print(f"  {n}/{len(files)} files", flush=True)
    counts = {"pairs_listed": sum(1 for r in rows if r["role"] == "mobilizer"), "window_s": [WINDOW_BEFORE_S, WINDOW_AFTER_S], "folders": {}}
    for folder in sorted({w[0] for w in win}):
        d = os.path.join(out, folder, f"kumar_{folder}")
        os.makedirs(d, exist_ok=True)
        by_sub = collections.defaultdict(list)
        for row in got[folder].values():
            by_sub[row[2]].append(dict(zip(COLS, row)))
        for sub, recs in by_sub.items():
            recs.sort(key=lambda x: (x["created_utc"], x["id"]))
            name = f"r_{sub}_comments_kumar"
            with zipfile.ZipFile(os.path.join(d, name + ".zip"), "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr(name + ".jsonl", "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in recs))
        people_listed = {w[1] for w in win if w[0] == folder}
        counts["folders"][folder] = {"people_listed": len(people_listed),
                                     "people_with_comments": len({r[1] for r in got[folder].values()}),
                                     "comments": len(got[folder]), "subreddits": len(by_sub)}
    json.dump(counts, open(os.path.join(out, "counts.json"), "w"), indent=1)
    print(json.dumps(counts, indent=1))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
