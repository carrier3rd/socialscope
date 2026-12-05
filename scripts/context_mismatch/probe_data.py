"""Probe the dev-week (Nov 10-16) zips: field names, row counts, time range. Prints no usernames or text."""
import glob, json, os, sys, zipfile, collections, time

DATA = os.path.expanduser(os.environ.get("SOCIALSCOPE_DATA", "~/socialscope_data"))  # Dec 3 2026: was a written-in server path
BASE = os.path.join(DATA, "reddit_pulls")
DIRS = [os.path.join(BASE, "nov10", "2026-11-10_to_2026-11-16"), os.path.join(BASE, "broad", "2026-11-10_to_2026-11-16")]

for d in DIRS:
    for f in sorted(glob.glob(os.path.join(d, "*.zip"))):
        z = zipfile.ZipFile(f)
        raw = sum(i.file_size for i in z.infolist())
        n = 0; keys = collections.Counter(); tmin = tmax = None; t0 = time.time()
        for name in z.namelist():
            with z.open(name) as fh:
                for line in fh:
                    try:
                        r = json.loads(line)
                    except Exception:
                        continue
                    n += 1
                    if n <= 200:
                        keys.update(r.keys())
                    t = r.get("created_utc")
                    if t is not None:
                        t = float(t); tmin = t if tmin is None else min(tmin, t); tmax = t if tmax is None else max(tmax, t)
        print(os.path.basename(f), z.namelist()[:2], f"raw={raw/1e6:.0f}MB n={n} t=[{tmin},{tmax}] {time.time()-t0:.1f}s")
        if "Destiny_comments" in f or "Destiny_posts" in f:
            print("   keys:", sorted(keys))
