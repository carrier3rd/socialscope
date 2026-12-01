# Brigade alarm v2: addendum, Nov 30 2026 (alarm rule changed after registration)

This file is added after `brigade-alarm-v2-predictions.md` was registered (Nov 5 2026). That file is not edited.

## 1. The owner's decision (Nov 30 2026, night)

"Make the brigade alarm whatever that other study threshold was, skip the 5 outsider accounts." The "other study
threshold" is the Kumar et al. 2018 mobilization rule the owner approved for `scripts/crosslinks.py` the same day
(commit `654d31f`): mobilized when after > 1.6 x before.

## 2. The new rule, as implemented

`scripts/brigade_alarm/brigade_alarm.py`, `--alarm-rule kumar` (now the default):

- **Alarm** when a sub's outsider ACCOUNTS in an hour > 1.6 x "before". No +1 and no minimum count: the
  registered floor of 5 outsider accounts is gone, and so is the negative binomial 99.9th percentile spike rule.
- **"before"** (the alarm has no link event, so Kumar's before/after windows had to be adapted): the baseline
  model's expected outsider accounts for that sub and hour, the same expectation v2 already uses (hour-of-week
  profile from the baseline weeks, scaled by the sub's total comments that hour). Reason: a plain "previous hours"
  window rises every morning with the daily cycle, which Kumar's matched control threads (the source of the 1.6)
  are meant to remove. The literal window is kept as an option, `--kumar-before prev` (mean of the previous 12
  hours, the window length crosslinks.py uses; the first hour of each file is not evaluated).
- **Accounts, not comments.** v2 already counted outsider accounts because comment spikes were mostly one to
  three people arguing; Kumar counts members who arrive, so accounts are the closer match.
- **before = 0** (no outsider accounts expected): any outsider account alarms, as in crosslinks.py. These rows
  carry `before_zero` and the run prints how many there are, so they can be dropped or reported separately.
- Ratio 1.6 (`--kumar-ratio`). Homes, exposure and the baseline weeks are unchanged from v2.

What to expect: with no floor, the rule fires far more often than v2 (on synthetic test data, about 4% of
baseline hours against 0% for v2). The leave-one-week-out baseline rate under the new rule is now written to
`false_alarm_lowo_kumar_rule` so the real rate is on record before anyone reads the test week.

## 3. A bug in the registered rule's code, found before any v2 result

An independent review (finding 2.3, verified) found that the script never applied the registered floor of 5
outsider accounts to test-week alarms: `alarms_nb` held every hour where outsider comments OR accounts crossed the
NB cut, and the "argument" flags were not separated. Only the baseline false-alarm rate used the floor. This is
now fixed: the registered v2 rule is computed exactly as written (accounts over the NB 99.9th percentile AND
>= 5 accounts; argument flags = comment spike, not a v2 alarm, <= 3 accounts). `alarms_nb` and every other output
key the script wrote before is unchanged (old and new script compared key by key on synthetic data: identical).

## 4. How v2 will be reported

Both, labelled, side by side in `brigade-alarm-v2-results.md`:

1. **As registered** (`rules.v2` in the results JSON): the Nov 5 rule with the 5-account floor applied as
   registered, and argument flags from `rules.v2.argument_flags`. Predictions 1-6 are scored hit / miss / partial
   on this set. This is the score of record for v2.
2. **Under the new rule** (`rules.kumar`): the same predictions computed on the Kumar alarm set, marked as a
   post-registration rule that the predictions were not written for. It cannot turn a v2 miss into a hit.

The script writes all rule sets (`v1`, `v2`, `kumar`) on every run, so neither can be quietly left out.

## 5. Have any v2 results been read?

No v2 result was found. Checked Nov 30 2026: no `brigade-alarm-v2-results.md` or brigade results file on any branch
of the public or private repo, and no brigade alarm output found in the home folder of the PC this was done on. Not checked: other machines (the laptops) and their
`out/` folders. The Nov 3-9 comments were pulled for other studies; nothing found shows the alarm was run on them.
If a run turns up, its date and what was read go in the results file.

## 6. Nothing published changes

v1 (`brigade-alarm-results.md`, Oct 27 week) was scored with the v1 rule and stays as published. No number in any
published file was changed.

---

## 7. Second section, Nov 30 2026 (later that night): reversal after a development rerun

Sections 1-6 above are kept as written. This section supersedes sections 2 and 4 where they differ.

**Decided before the Nov 3-9 test week was read.** The rerun below used development weeks only; nov03 (v2's
registered test week) was not opened, nor oct13, anything Oct 6-19, anything from Nov 17 on, aug25 or Bot Bouncer
files.

### The development rerun (script at `9857a1f`, defaults, nothing tuned)

Weeks aug18, sep08, sep22, oct20 (5 subs only), oct27 (the full re-pull) and nov10, each in turn the test week with
the other five as baseline. Sub-hours = covered hours summed over subs.

| | Sub-hours | v1 | v2 as registered (floor applied) | v2 argument flags | Kumar hourly | Kumar hourly, prev 12h |
|---|---|---|---|---|---|---|
| All six weeks | 15,785 | 121 (0.77%) | 24 (0.15%) | 46 | 3,149 (19.9%) | 3,959 (25.1%) |

- Baseline leave-one-week-out rate, pooled: v2 0.15% (1.5x nominal), Kumar 20.7%, Kumar prev 25.4%. Test weeks
  and baseline weeks look the same under Kumar, so it does not separate unusual hours.
- Half the Kumar alarms (51%) were hours with 1 or 2 outsider accounts; median "before" 1.0 account. Kumar alarms
  with before = 0: 15 of 3,149.
- The two known Oct 27 events: Kumar caught both and ranked them 1st and 7th of 594 by excess accounts that week.
  v2 caught the neoliberal hour but missed the LivestreamFail hour in this setup (expected accounts 19.7, against
  16.8 in the Nov 5 development run, so 40 no longer cleared the NB cut): v2's cut is sensitive to which
  baseline weeks are used. This was found on development data.
- The synthetic estimate in section 2 (about 4%) was about five times too low.
- Full summary: private repo `docs/drafts/brigade-kumar-dev-2026-11-30.md`; outputs on the server in
  `socialscope_data/brigade_alarm_dev/2026-11-30_kumar/`. The rerun's working copies (compacted weeks hashed with a
  salt that was then deleted) were deleted on Nov 30 2026; the results folder is kept.

### The owner's decision

1. **The registered v2 rule is the default hourly alarm again** (`--alarm-rule v2`): outsider accounts above the
   NB 99.9th percentile AND at least 5 outsider accounts, argument flags listed apart.
2. **Kumar's 1.6x rule is kept in two roles only:**
   - **After a detected cross-link into the sub** (`rules.kumar_crosslink`, needs `--crosslinks crosslinks.csv`
     from `scripts/crosslinks.py`, which now writes a `link_utc` column). For a link from S into H: distinct
     accounts whose home is S commenting anywhere in H in the 12 hours from the link's hour, against the 12 hours
     before; mobilized when after > 1.6 x before, no floor, `before_zero` marked, `window_short` when a window runs
     past the week's covered hours. Sub-level, in the alarm's hourly setting; crosslinks.py itself does the
     thread-level version.
   - **As a strength score for v2 alarms:** `strength_ratio` = outsider accounts / expected and
     `strength_excess` = outsider accounts - expected, with `rules.v2.ranked_by_strength` ranking v2 alarms by
     excess, then ratio. It ranks alarms; it never adds or removes one.
3. The hourly Kumar set is still written, labelled "NOT AN ALARM", so the Nov 30 runs can be reproduced
   (`--alarm-rule kumar`).

### How v2 will be reported (replaces section 4)

- **Score of record:** v2 as registered (`rules.v2`), predictions 1-6 scored hit / miss / partial on it. This is
  also the default alarm now, so there is no switch to hide a miss behind.
- **Shown beside it, labelled:** the strength ranking of the v2 alarms, the cross-link check if crosslinks.py was
  run on the Nov 3-9 pulls, and the hourly Kumar count, each marked as post-registration and descriptive.
