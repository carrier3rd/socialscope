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
