# Bot check of the Nov 17-23 week: addendum, Dec 17 2026 (before the run)

Added after `nov17-botcheck-predictions.md` and its spec `nov17-botcheck-predictions.json` were registered (commit
4bb8120 on branch `lamp-freeze-fixes`, Dec 3 2026). Neither is edited. Written before step 2 of the run; up to this
commit no shortlist, history, score or Bot Bouncer listing dated Nov 3 2026 or later had been made or read for this
check.

1. **The two registered files are copied to main unchanged** (same git blob, `1f675a57...` for the .md), so the run
   can use main's code. The registration time is the Dec 3 commit on `lamp-freeze-fixes`, not this copy.
2. **Code differs from Dec 3 in one place:** `socialscope/arctic.py` carries the Dec 6 2026 page-edge fix (commit
   64e7066: Arctic Shift's `after` is exclusive, so pulls lost the first second and items sharing a page's last
   second). The stage-2 history pulls use it, so they can hold slightly more items than the Dec 3 code would have
   pulled. The Nov 10 check's histories were pulled before the fix. Nothing else in `scripts/weekly_botcheck/`,
   `socialscope/lookup_core.py`, `socialscope/screen.py` or the lookup model differs between the two branches.
3. **The week's pull is the original Nov 26 pull.** The autumn gap-fill (Dec 11-17 2026) wrote items missing from
   the Nov 17-23 comment pulls to side files; those are not used. The results file states how many items it found.
4. The run uses the Bot Bouncer pulls on hand at the run date; the code's own guard decides which listings may be
   read (none dated Dec 1 2026 or later; the second forward test's cohort held out of the review queue).
