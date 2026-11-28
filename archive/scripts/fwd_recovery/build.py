"""Rebuild of archive/scripts/insub_run/build.py for the forward-test recovery (Nov 28, 2026).

build.py read five cohort files written by the cloud session (insub/train/augpanel/sep_test/round4 groups.csv), its
Bot Bouncer inventory (bbinv/private_all.csv, bbnov/private_nov.csv) and seen_all.pkl. All are lost. This script
rebuilds them the way scripts/repull_run/groups.py did on Nov 5 (user lists, block order of the panel lists, and
the Bot Bouncer posts pulls), then applies the rules of build.py in the same order. Differences that cannot be
removed:
  - listings of Oct 20-27 come from a pull made Nov 5, so their flair is as of Nov 5, not Oct 28;
  - flair_oct28 for the 480 in-sub accounts is read from the same rebuilt inventory;
  - the seen_all.pkl check is not applied (every panel account was drawn from a pulled week);
  - the "random" group of the train list is taken as "not in the inventory", as groups.py did.
No Bot Bouncer file ending on or after Nov 3 is opened (common.bb_path refuses), and the forward cohort's user list
is never read here. Prints counts only, never a username.

Usage (cwd = a private work folder): python build.py
Writes data.pkl and oldest_all.json there, like the original.
"""
import collections, csv, importlib.util, json, os, pickle, re, sys, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

spec = importlib.util.spec_from_file_location("bb_inventory", os.environ["FWD_BB_INVENTORY"])
bi = importlib.util.module_from_spec(spec)
sys.modules["bb_inventory"] = bi
spec.loader.exec_module(bi)

PANEL_BLOCKS = {"augpanel": [("bot", 32), ("control", 1000)],
                "septest": [("later_bot", 53), ("known_bot", 17), ("control", 400)],
                "round4": [("shortlist", 300), ("control", 300), ("known_bot", 17)]}
LISTS = {"insub": "users_to_pull_insub.txt", "train": "train/users_to_pull_train.txt",
         "augpanel": "augpanel/users_to_pull_augpanel.txt", "septest": "septest/users_to_pull_septest.txt",
         "round4": "round4/users_to_pull_round4.txt"}
KEEP = ('id', 'created_utc', 'subreddit', 'body', 'title', 'selftext', 'score', 'link_id', 'parent_id', 'url',
        'author_fullname', 'distinguished')


def read_names(path):
    return [re.sub(r"^/?u/", "", l.strip()) for l in open(path, encoding="utf-8") if l.strip() and not l.startswith("#")]


def latest(files):
    """lowercase name -> dict(flair, listed_utc, src); the latest listing wins, as bb_inventory does."""
    inv = {}
    for rel in files:
        lat, _ = bi.build_inventory(bi.iter_records([C.bb_path(rel)]))
        for key, (_u, flair, ts) in lat.items():
            assert float(ts) < C.CUTOFF, "a listing dated Nov 3 or later was found; stop"
            if key not in inv or ts >= inv[key]["listed_utc"]:
                inv[key] = dict(flair=flair, listed_utc=ts, src=rel.split("/")[0])
    return inv


def sorted_blocks(names):
    runs, start = [], 0
    for i in range(1, len(names) + 1):
        if i == len(names) or names[i] < names[i - 1]:
            runs.append(i - start)
            start = i
    return runs


def cohorts():
    base = latest(C.BB_BASE)                         # stands in for bbinv/private_all.csv
    nov = latest([C.BB_NOV])                         # stands in for insub/bbnov/private_nov.csv
    inv = dict(base)
    for k, v in nov.items():
        inv.setdefault(k, v)                         # build.py: inv.setdefault(...)
    lists = {k: read_names(os.path.join(C.DATA, p)) for k, p in LISTS.items()}
    G = {}
    for u in lists["insub"]:                         # build.py: flair_oct28 and listed_utc from insub/groups.csv
        v = base.get(u.lower()) or inv.get(u.lower())
        f = v["flair"] if v else None
        G[u] = ("test_pos" if f == "banned" else "test_pending" if f == "pending" else None,
                float(v["listed_utc"]) if v else None)
    for u in lists["train"]:                         # build.py: group == 'random' and not in inv
        if u.lower() not in inv:
            G[u] = ("test_ctl" if int(C.H(u)[-1], 16) % 2 else "train_ctl", None)
    for panel in ("augpanel", "septest", "round4"):
        names = lists[panel]
        assert sorted_blocks(names) == [n for _, n in PANEL_BLOCKS[panel]], panel + ": block lengths differ"
        role, i = {}, 0
        for r, n in PANEL_BLOCKS[panel]:
            for u in names[i:i + n]:
                role[u] = r
            i += n
        for u in names:
            l = u.lower()
            if u in G:
                continue
            if l in inv and inv[l]["flair"] == "banned":
                G[u] = ("train_pos", float(inv[l]["listed_utc"]))
            elif l not in inv and role[u] == "control":
                G[u] = ("train_ctl", None)
    return {u: v for u, v in G.items() if v[0]}, lists, base, nov, inv


def it(f):
    z = zipfile.ZipFile(f)
    for n in z.namelist():
        for l in z.open(n):
            yield json.loads(l)


def main():
    G = cohorts()[0]
    print(collections.Counter(v[0] for v in G.values()))
    items = collections.defaultdict(dict)
    # build.py's order: insub, augpanel, septest, round4, then the train histories
    for n in ("insub", "augpanel", "septest", "round4", "train"):
        for kind in ("posts", "comments"):
            for r in it(f"{C.HIST}/{n}_{kind}.zip"):
                a = r.get('author')
                if a not in G:
                    continue
                d = {k: r[k] for k in KEEP if k in r}
                for k in ('body', 'selftext'):
                    if k in d and d[k]:
                        d[k] = d[k][:1500]
                d['author'] = a
                items[a][r.get('id')] = d
    oldest = {}
    for n in ("insub", "augpanel", "septest", "round4", "train"):
        for k, v in json.load(open(f"{C.HIST}/{n}_oldest.json")).items():
            oldest.setdefault(k, v)
    json.dump(oldest, open('oldest_all.json', 'w'))
    print('accounts with history:', collections.Counter(G[a][0] for a in items))
    pickle.dump((G, {a: list(v.values()) for a, v in items.items()}), open('data.pkl', 'wb'))


if __name__ == "__main__":
    main()
