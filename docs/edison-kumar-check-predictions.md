# Edison: do the kept tests flag ordinary human brigaders? (Kumar 2018 check) — predictions (FROZEN)

Status: FROZEN Dec 6 2026, owner OK ("ok", ~20:30 EST), before any of the data it predicts was read: the people's
comment histories are fetched but unread, and the four folders are not built. This is draft 3 of
docs/drafts/edison-kumar-check-predictions-DRAFT.md (edison bf772a7) after two independent reviews (of 074f3af and
158347e); every finding was checked against the code, and the changes are listed at the end. Never edited after this
commit; anything later goes in dated addenda below. Results go in docs/edison-kumar-check-results.md, misses included.

## Question
The kept Edison tests (ST-13 v3 and v4c, ST-01 SEC and MIN2, ST-02 v2) were built to find bots and paid operations,
and so far have only been checked on planted operations and on 2026 weeks with no known brigade. Kumar et al. 2018
gives real human mobilizations: people from a source subreddit who come to a target thread after a cross-link. If the
tests flag those people more often than comparable people who did not come, the tests confuse ordinary human
piling-on with coordination, and every flag would need that caveat.

## People (fixed before this draft; dev notes Dec 6 2026)
From the 600 sampled cross-links (300 hostile mobilizations H, 300 friendly C; Kumar's "burst" label):
- **mobilizers**: exclusive members of the source subreddit S (>= 1 comment in S in the 30 days before the link,
  none in T; Kumar et al. 2018 Section 2) who comment in the target thread from the link to +72 h.
- **controls, matched on activity** (new in draft 3): per link and mobilizer, one S member (same rule) who never
  commented in the target thread and is not a mobilizer anywhere in the sample, with the same "commented in S in the
  14 days before the link" status (required), and then the nearest number of comments in S over the 30 days before
  the link (log scale); ties and order by a seeded hash. Each control is used once per link. A mobilizer with no
  possible control is left out with no partner. Code: kumar_rematch.py (private tooling; reads only the S and T
  comments already used to find the people, nothing from the histories). Match quality is reported beside.
Unit: comments. Data: every comment by these people anywhere on Reddit, Dec 2013 - Apr 2017 (Arctic Shift archive,
fetched Dec 6 2026; ids, accounts, subreddits, times, thread and parent ids; no text). Nothing from it has been read.

## How the tests are run
1. `python -I scripts/small_tests/kumar_check_build.py OUT` builds four folders, one per arm and group:
   OUT/H_mob/kumar_H_mob, OUT/H_ctl/kumar_H_ctl, OUT/C_mob/kumar_C_mob, OUT/C_ctl/kumar_C_ctl. Each holds one comment
   zip per subreddit with every comment its people wrote in [link - 14 d, link + 14 d) for each link where they have
   that role (window: owner, Dec 6 2026; it includes the mobilization itself, which is the point). A comment that
   falls in two of a person's windows is written once. Subreddit names are lower-cased and made file-safe; comments
   by [deleted] / AutoModerator are dropped. OUT must be a new folder. It also writes OUT/counts.json.
2. `python -I scripts/small_tests/kumar_check_run.py OUT R` runs the frozen Edison scripts unchanged on each folder
   F, exactly the Edison 1 commands with one folder (`same_second_pairs.py`, `same_window_calib.py compute ... 10`
   then `sweep`, `st01_rhythm.py`, `st01_min_session.py`, `st02_coreply_v2.py`), outputs in R/F, then
   `kumar_check_score.py R`, which writes R/score.json. Only real-data outputs are read; the planted runs inside the
   scripts are ignored (they are not calibrated to this data; reported beside with that caveat).
3. Why separate folders: the frozen scripts report how many real accounts they flag, never which. Running mobilizers
   and controls as separate populations gives each group its own count without changing any script.

## What is compared (per test, per arm)
| test | flagged (numerator) | out of (denominator: accounts the script loaded) | flagged in groups? |
|---|---|---|---|
| ST-13 v3 | `v3_real_only.accounts_flagged` in v3.json | `accounts` in v3.json | yes |
| ST-13 v4c | `real.flagged` in the v4c/sweep.json grid row at the shared cut | `accounts` in v4c/meta.json | yes |
| ST-01 SEC | `real.SEC` in st01.json | `accounts_eligible` in st01.json | no |
| ST-01 MIN2 | `real_min2` in min2.json | `accounts_eligible` in min2.json | no |

Rate = flagged / out of, for the mobilizer folder (m) and the control folder (c) of the same arm.
**Shared cut** (v4c): each folder's frozen rule picks its own cut; both folders of an arm are scored at the stricter
(smaller) of the two, read from the grid each sweep.json already holds.

## Expectations, said before the run
- Mobilizers write one comment in the target thread (median) and arrive hours apart (median 4.5 h), so the
  mobilization alone cannot make the repeated same-second (ST-13) co-actions these tests need. Flags should come
  from the rest of a person's activity, which the matched controls share.
- ST-01 looks at one account's own timing; joining a mobilization says nothing about it.
- 2014-17 Reddit had bots too, so a few flags in both groups are expected and are not errors.

## Predictions (owner, Dec 6 2026)
For each test in (ST-13 v3, ST-13 v4c, ST-01 SEC, ST-01 MIN2) and each arm (H, C):
- **K1-K8.** MISS only if both: (a) rate(m) - rate(c) >= 0.01 (one percentage point), and (b) a one-sided Fisher
  exact test of "mobilizers flagged more often than controls" gives p < 0.01. Otherwise HIT. If both folders flag
  nobody, it is a HIT. For v3 and v4c, which flag accounts in groups of 4 or more at once, the Fisher table counts
  each flagged group once (units = accounts - flagged + groups); the group count comes from the size list in the
  output, and if that list is full and adds up to less than the flagged count, the rest counts as
  ceil(rest / smallest listed size) groups. The rate in (a) is always per account.
  Numbering: K1 v3 H, K2 v3 C, K3 v4c H, K4 v4c C, K5 SEC H, K6 SEC C, K7 MIN2 H, K8 MIN2 C.
- **K9 (precondition).** v4c finds a cut (`chosen_cut` not null) in all four folders. Where either folder of an arm
  has none, that arm's v4c line is "not scorable", with the reason.
- **ST-02 v2: run and reported beside, not scored** (owner, Dec 6 2026). Its thread background rate is computed from
  the folder's own people only, so a thin control folder has almost no background and the two groups are not judged
  alike. Reported with the same arithmetic, at the shared cut, out of the accounts v3 loaded.

A MISS is reported as a finding about the test (it confuses human piling-on with coordination), with the counts.

## Scoring rules and limits
- The scorer (`kumar_check_score.py`) is frozen with the rest; its output is the score.
- A run that crashes makes its lines "not scorable"; fixes follow the failed-run rule (only to make code run, as a
  dated addendum with the diff and new hashes, before any result is seen).
- Counts only are published. No account is named or described; the people lists and histories stay private.
- 2014-17 is not 2026: this asks whether the tests mistake human brigaders for coordination in principle, not what
  brigades look like now.
- None of the four tests uses arrival timing in the target thread, the trait Kumar's label selected on.
- Controls are matched on activity in S before the link, not on all of Reddit; a mobilizer still always has at least
  one comment in the window (the mobilization) and a control need not. The "commented in S in the last 14 days"
  match makes both groups present in the window's first half alike.
- What the matching does not cover (second review, Dec 6 2026), said before the run: activity elsewhere on Reddit
  (mobilizers are likely more active sitewide), activity after the link (every mobilizer comments in the 72 h after
  it), and timing (a link's mobilizers are active in the same few hours; their controls are not). These can only push
  mobilizer flags up, so a MISS is read with them in mind; a HIT is not weakened by them. ST-01 SEC should be least
  exposed (second-of-minute is flat for people at any volume), MIN2 more (its power grows with comment count), and
  v4c most: bursts in the mobilizer folder can push its own cut stricter or leave it with none (K9).
- Links in the last 14 days of April 2017 have a shorter after-window (the history stops there); the same for both
  groups of a link.
- Reported beside, not scored: match quality; ST-02 v2; flag counts of the planted runs. The 30 d..4 d membership
  rule promised in draft 2 is dropped (controls are matched for the main rule only).

## Code (sha256 of the committed files)
The ten Edison scripts are byte-identical to the Edison 1 freeze (c1decf9); the last three are new for this check.
| file | sha256 |
|---|---|
| scripts/small_tests/same_second_baseline.py | `6bd71d59f9a922183ad7edb67cee32fb56a028753d5c38a7e8d336ccd876d9e8` |
| scripts/small_tests/same_second_pairs.py | `ccdf0f91709965b37edc4cb36dc4c999bd596ad6548603dd17a17b77380ec097` |
| scripts/small_tests/same_window_pairs.py | `40174c014468df2193c48efe6089a790ec0f5b7b899f35fa460c7795f2a3fa29` |
| scripts/small_tests/same_window_hour.py | `ffc9c560e3b750d90ddcad6d014196544308c9d1f578fc5cb6fc35ac3247ac58` |
| scripts/small_tests/same_window_calib.py | `4c3b729de7e55ad1242bbe2068c24e953d474ef5b0bc4c869d9f7035a48bea5f` |
| scripts/small_tests/rhythm_reference.py | `9831ef366d5d8799bd45c11366d6d394458616b91a30c4ae3c03263cb4c32943` |
| scripts/small_tests/st01_rhythm.py | `c65aae1a77612bd5aa2111e063c8b7dd32725205587dfdf0b74dc92328a9d58a` |
| scripts/small_tests/st01_min_session.py | `6c2625136b27901800053ae4fef8f8ee74a0798289eb50a2bfd1271d8bd17b0c` |
| scripts/small_tests/st02_coreply.py | `453aa08eeaeb6e5dafa99fa6d594e9beae979c61b5d5b9959692d0e638caa80f` |
| scripts/small_tests/st02_coreply_v2.py | `2145fe3c26a0827a9179539e8ecf8bd1c9ea28505a260c9cc73a778b51503313` |
| scripts/small_tests/kumar_check_build.py | `8327d051111cf249f5055e146c16aaf06d52155c7e52f8d706829adb6865adbe` |
| scripts/small_tests/kumar_check_run.py | `3a517fdcd084cbfbceb87de7b655a3e81549b8950f3b91ff7b82c7acb0c61a5a` |
| scripts/small_tests/kumar_check_score.py | `95727df2bd180cac7769f57b9cd28e5054d0319e50cfe06b704e16a905e82559` |

## Owner answers (Dec 6 2026)
1. Window: 28 days around the link, including the mobilization. OK.
2. Margin (draft 2): "1 percentage point and p < 0.01: fine". After the review (draft 3): a MISS needs both, and
   flagged groups count once in the Fisher test: yes.
3. Tests: all five; after the review, ST-02 v2 reported beside, not scored: yes.
4. Match controls on activity across all of Reddit too? No (that would mean reading the histories before the
   freeze); the limit is stated instead. Draft 3 OK to freeze: "ok".

## Changes from draft 2 (independent review of 074f3af, every finding checked against the code)
- Controls were not matched on activity, and the denominators counted people the scripts never load: controls are
  now matched (above) and each rate is out of the accounts the script itself loaded.
- The HIT rule as written missed on either condition and treated group flags as independent: now both are needed
  and groups count once.
- v4c (and ST-02) could score the two groups at different cuts: now one shared cut, the stricter.
- ST-02's background is unequal between groups on people-only folders: reported beside, not scored.
- Builder: subreddit names that differ only in case overwrote each other's file on Windows, and unsafe characters
  could crash it: names are lower-cased and made safe. Skip accounts dropped. OUT must be new (no stale files).
  Output folders are created by the runner. The scoring is now code (kumar_check_score.py), with tests.

## Changes after the second review (of 158347e)
- The runner resolves OUT and R before starting the scripts (relative paths broke, since the scripts run from their
  own folder), removes a half-written v4c file before resuming, and appends to step logs.
- The builder stops if either history folder is empty, drops a pair if either side is a skip account, rejects
  unknown roles, reads links.json as UTF-8, and maps every character outside [a-z0-9] (underscores too) to "-", so
  no subreddit name can break the loaders' "_comments_" split; a bare "comments" becomes "comments-".
- The 1-point margin is checked in exact integers (float subtraction could fall just under it).
- Limits now say what the matching leaves out, and which way it could push.

## Changes from draft 1
- Draft 1's group line ("no flagged group holds 3+ mobilizers of the same link") is dropped: the frozen scripts never
  say which accounts they flag, so it cannot be scored without changing them. Separate folders replace the pooled
  run.

## Addendum, Dec 6 2026, ~21:35 EST (after the run and scoring; changes no prediction or result)
The frozen kumar_check_build.py named its data folder by a full local path that included the machine's user folder.
To keep that out of the public repository, commit 96465e9 replaces that one line with
`REF = os.path.join(os.path.expanduser("~"), "socialscope_data", "refdata")` plus a two-line comment. On the machine
that ran the check this is the same folder (checked: equal strings, files found), so the code does the same thing.
The run itself used the frozen copy, pinned at 57e5138, whose hash above was checked before the build (13/13).
New sha256 of the committed scripts/small_tests/kumar_check_build.py:
`20ae5d79f16f8008a88d9cf5615da6b5f879b254c80a20dca737a996aaa8b664`. The older line stays in git history.
