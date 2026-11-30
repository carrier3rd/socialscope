#!/usr/bin/env python3
"""Write or check SHA256SUMS.txt in a folder (added Nov 30, 2026, Dec 1 rehearsal: runbook step 4 had only a
PowerShell recipe, which the server's cmd ssh shell can't run as one line).

  python -I -X utf8 scripts/fwd2/sums.py <dir>            writes <dir>/SHA256SUMS.txt for the three frozen files
  python -I -X utf8 scripts/fwd2/sums.py <dir> a b c      ... for the files named
  python -I -X utf8 scripts/fwd2/sums.py <dir> --check    checks every line of <dir>/SHA256SUMS.txt; exit 1 on a mismatch

Format: "<sha256>  <name>" with "\n" line ends, as sha256sum writes it. Prints hashes and file names only.
"""
import hashlib, os, sys

FROZEN = ("scores_frozen.csv", "cohort_private.txt", "freeze_summary.json")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def write(d, names):
    lines = [f"{sha256_file(os.path.join(d, n))}  {n}\n" for n in names]
    with open(os.path.join(d, "SHA256SUMS.txt"), "w", encoding="utf-8", newline="\n") as fh:
        fh.writelines(lines)
    return lines


def check(d):
    bad = 0
    for line in open(os.path.join(d, "SHA256SUMS.txt"), encoding="utf-8"):
        if not line.strip():
            continue
        want, name = line.rstrip("\r\n").split("  ", 1)
        got = sha256_file(os.path.join(d, name))
        print(f"{name}: {'OK' if got == want else 'MISMATCH ' + got}")
        bad += got != want
    return bad


def main(argv):
    if not argv:
        sys.exit(__doc__)
    d, rest = argv[0], argv[1:]
    if rest == ["--check"]:
        return 1 if check(d) else 0
    for line in write(d, rest or FROZEN):
        print(line, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
