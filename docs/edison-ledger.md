# Edison ledger (started Dec 5 2026)

**Name (Dec 5 2026, owner):** this program is **Edison** (was "small tests"): Edison tried thousands of filaments and kept
the one that worked; Theranos named its machine Edison. Test IDs stay ST-nn; code stays in scripts/small_tests/ and
data in socialscope_data\small_tests\ so existing paths keep working.

One list of every pattern test tried in the Edison program, kills included, so the number of attempts is
always visible. A test is "kept" only if it holds on a month it never touched. Nothing here is a prediction; each
test gets its own `*-predictions.md` file, committed before its scoring month is read.

## Rules
- **Develop on old months, score on a fresh one.** Building, tuning and planted-campaign checks use months already
  read. The scoring month is one no test in this ledger has read, outside the keyword study's test window (or used
  only after that study is scored).
- **Every try gets a row**, including abandoned and failed ones. Rows are never deleted; a killed test says why.
- **Clues and leads.** Population ("shape") tests are clues. One clue is a coincidence; two independent clues on
  the same place and time are a lead. Leads narrow to accounts, which get account-level tests.
- **Guardrail.** An account-level check must use evidence, or a time period, not used to pick the accounts.
  Otherwise it re-finds the selection.
- **Circular labels.** Each row names its label sources and says where a label was made from the same trait the
  test measures (e.g. Bot Bouncer group rules use account-age windows and comment length; brigade studies that
  found brigades by arrival timing).
- **Privacy.** Results are published in aggregate only. No per-account human, paid or harassment labels are
  published. The only per-account label that can ever go public is "listed as a bot by Bot Bouncer", under the
  existing bot-publishing rule.

## Tags: what each test can catch
Every row carries one or more of these:
- **bot**: automated accounts.
- **human**: real people coordinating on their own (brigades, raids, pile-ons, fandom campaigns).
- **paid**: real people coordinating as a job (troll farms, paid campaigns). Published work separates these
  from organic groups mainly by office-hours/weekday rhythm, batch-created accounts and tight co-action
  (see the reference list below).

A test tagged for one kind can still fire on another; the tag says what it is built and validated for.

## Ledger

| ID | Test | Catches | Level | Status | Label sources / circularity | Notes |
|---|---|---|---|---|---|---|
| ST-01 | Timing rhythm: posting evenly across the seconds of a minute; office-hours, weekday rhythm in one time zone | bot, paid | clue + account | paid-side reference check passed Dec 5; account-level dev run Dec 5: SEC works (schedulers 100%, real at chance), MIN works but needs a session null (most real flags are bursty humans; MIN2 with the session null: 7 real vs 2-3 chance, schedulers 50-85%), SLEEP killed as built, OFFICE misses Keller-like accounts (group level only) (dev notes) | Bot Bouncer bans (rhythm is not one of its rules: fair); Reddit 2018 troll-farm list for "paid" | Best-supported shape test (Zhang & Paxson 2011). Office-hours part from Zannettou 2019, Keller 2020 / Schoch 2022. |
| ST-02 | Co-reply: the same accounts repeatedly replying to the same comments within a window | bot, human, paid | clue + account | dev run Dec 5: planted ops 90-100% (sparse hit or miss, 30-min spread missed), shuffled copies 0, but one real false group: 33 r/neoliberal megathread regulars; v2 (groups must span 2 subreddits): 0 real flags, planted cross-subreddit ops unchanged; one-subreddit ops missed (also by v1). Group office check separates office-hours groups (p 0.01-0.02) (dev notes) | Kumar 2018 mobilizations (not circular for co-reply); troll-farm list | Cima et al. 2024 co-actions [corrected Dec 7 2026, see note below]. Recurs in 3+ studies as "the group talks inward". |
| ST-03 | Trigger → arrival: a link or callout elsewhere, then a wave of outsiders in the target thread | human | clue | queued | Kumar 2018 **circular** (arrival is its label); test against independently labelled groups only | Builds on the brigade alarm (v1 scored Nov 5; v2 predictions Nov 5). Strongest recurring trait across studies. |
| ST-04 | Few hubs: a small set of accounts or communities starts most mobilizations | human, paid | clue | **parked** Dec 5: on Sep 2026 Fault Line waves, wave-starting links are no more concentrated than ordinary links once size-matched (3.0% vs 3.4%); needs a hostility label to retest (dev notes) | Kumar 2018 (sources, not timing: fair); Datta & Adar 2019 (votes) | 1% of sources start 74% of hostile mobilizations (Kumar). |
| ST-05 | Pile-on concentration: many unrelated accounts hitting one person's comments in a short window | human | clue | queued | Kumar, Hancock, Thomas, Durumeric 2023 (toxicity label) | Aggregate only. |
| ST-06 | Shared talking points across accounts at the same time | bot, human, paid | clue | queued | earlier talking-points v2 work | See talking-points-v2-predictions.md. |
| ST-07 | Account-age mix: a spike of new accounts among participants | bot, paid | clue | build with caution | Bot Bouncer group rules **circular** (age windows) | Contradicts across studies for humans (troll farm made in one burst; Gamergate accounts older than average). Not a human test. |
| ST-08 | Burst shape: how fast activity rises and decays | bot, human, paid | clue | build with caution | Varol 2017 (Twitter labels) | News days and r/popular make the same shape. |
| ST-09 | Hostile-language rise in the target thread | human | clue | queued | partly circular in Kumar and Hine (hostility in the label) | Aggregate only. |
| ST-10 | Sockpuppets: one person, several accounts (style, shared hours, never active at the same moment) | human | account | later | none yet | Account-level only; private. |
| ST-11 | Comment length | bot | clue | weak / caution | Bot Bouncer group rules **circular** (body length) | Direction inconsistent across studies. |
| ST-12 | Heavy tails / Benford | bot | context | data check only | none | Weak evidence; use as a data-quality check. |
| ST-13 | Same-second co-posting: posts landing in the same second as another account in the group | paid, bot | clue + account | proposed Dec 5; Reddit baseline Dec 5: ratio ~1.0 (dev notes) | Keller 2020 court-confirmed accounts: 47.6% of posts vs 6.7% baseline (dev notes) | Found in the ST-01 reference check, not planned. Pair/cluster version v3 (dev Dec 5): 90-100% of a 10-account planted op, 0 real flags; misses sparse ops and +-5 s jitter. Three-week window: 90-100% of every exact-second op incl. sparse, 0 real flags of ~97k; jitter still 0%. v4 +-5 s window failed (minute-level chance too generous). v4b (hour-level chance, Dec 5): finds every planted op incl. sparse and +-10 s jitter at W = 10, but its own null flags 123 accounts (real 31), so not calibrated; W = 30 unusable. v4c (>= 3 co-postings per pair, cut from shuffled data, Dec 5): 0 real and 0 shuffled flags; busy ops found 97-100% exact, 73-100% with +-5/10 s jitter; sparse op 1 of 3 seeds; +-30 s 0%. Candidate for a frozen fresh-month test alongside v3. |
| ST-14 | Dormant, then suddenly active: a long silence, then a burst in different subreddits (bought or hijacked accounts) | bot, paid | clue + account | queued Dec 5 (owner) | Bot Bouncer bans: check first whether its reviews use dormancy (would be **circular**); real returners as the human control | Account histories from Arctic Shift (pull before Jan 12 2027 risk); Passport sees silence only May-Oct 2026. Matches the publishing rule's "takeover break". Pitfalls: ordinary returners with new interests; deleted comments fake a silence. |
| ST-15 | Later suspended or deleted: share of a flagged group gone 4-8 weeks later vs matched ordinary accounts | bot, human, paid | outside label for other tests | **dropped** Dec 6 2026 (owner): not feasible without Reddit's official API | partly circular: suspensions follow reports of the same behaviour; deletions are often privacy | Feasibility check Dec 6: Arctic Shift reads each item when posted and once ~36 h later, has no account-status field, and never rewrote an author to [deleted] in 961 items from banned accounts; a suspended account just goes quiet, like any other. Monthly dumps show the same. Details in the dev notes on branch edison-st14-st15. |
| BK-01 | Bucketing: put accounts that reach the account stage into bot / paid / human / unclear | bot, human, paid | account | **design draft below** | see below | The program's last step. |

**Measured, Dec 7 2026: how many Bot Bouncer listings come from its own automatic rules.** Window Nov 9-23 2026 (UTC). All 68,506 listings posted by u/bot-bouncer were matched with r/BotBouncer comments pulled from Arctic Shift (63,459 comments, through Nov 23 23:58 UTC). Bot Bouncer's source (fsvreddit/bot-bouncer: externalSubmissions.ts, clientSubCore/handleClientPostOrComment.ts, controlSubCore/handleControlSubSubmission.ts) posts a fixed comment on each listing:
- "This user was detected automatically through proactive bot hunting activity": **48,061 (70.2%)**.
- "Automatically reported via a [post/comment] on /r/...": its rules firing on the account's content in a subreddit that runs the app: **11,372 (16.6%)**.
- A person submitted the account and wrote a reason: **685 (1.0%)**.
- No reason comment (mostly people submitting without a reason; possibly a few deleted comments): **8,388 (12.2%)**.

**Automatic rules account for 86.8% of all listings and 90.7% of bans (59,256 of 65,299 "banned" flairs).** Which rule fired is shown only on the moderator-only wiki page statistics/evaluator-accuracy (checked: "may_not_view"), so the share coming from the account-age and comment-length rules cannot be split out. Consequences:
- For ST-07 (account age) and ST-11 (comment length), agreement with Bot Bouncer bans is mostly the same rules agreeing with themselves. Do not use Bot Bouncer bans as their answer key.
- Timing tests (ST-01, ST-13) use no input that Bot Bouncer's rules are known to use; circularity is not shown for them, but bans remain mostly rule-made labels, not human judgements.
Aggregate counts only. The pulled comments contain usernames and stay private.

**Correction, Dec 7 2026 (ST-02 row, Cima citation).** The paper is Cima, Mannocci, Avvenuti, Tesconi, Cresci, "Coordinated Behavior in Information Operations on Twitter", IEEE Access 12 (2024), doi:10.1109/ACCESS.2024.3393482. Its co-action is the co-retweet in 7-day windows, not co-reply within minutes. It supports "the group talks inward" for one of its two operations only: the UAE operators sat in small peripheral groups with little contact with genuine users, while the Honduras operators formed a central group strongly tied to genuine users. Count it as mixed evidence for that trait, not as support. The row is otherwise unchanged.

## Edison 1 (first fresh-month test), scored Dec 6 2026
ST-13 (v3 and v4c), ST-01 (SEC and MIN2) and ST-02 v2 with the group office check were frozen in
`docs/edison-1-predictions.md` and run once on July 2026 (18 subreddits, 1,124,900 comments, 124,480 accounts).
**12 of 12 predictions hit** (`docs/edison-1-results.md`): 0 real accounts flagged by the three group tests, the
two rhythm checks near chance, planted operations found at least as well as in development. Under the ledger's
rule these three tests are now **kept**: they held on a month they never touched. What that does and does not
mean is in `docs/edison-1-implications.md`. Next: a sitewide version, and checks against confirmed real cases.

**Dec 7 2026: three more 10-second designs fail on the development week (design section 17).** v4f (30-s jitter), v4g (DeBot-style alignment) and v4h (disparity backbone) all have planted recall 0 at every cut. Cause: a planted pair co-posts ~2.2 (small) / ~0.6 (medium) times a week, under the variants' minimum of 3 per pair. The 10-second test stays out. A next design must count at group level or develop on a month, and must check that every pass line is reachable before fixing it. Forecast U1 missed (docs/edison-upgrades-results.md).

## Edison sitewide (June 2026, all of Reddit), scored Dec 7 2026
Predictions frozen Dec 7 2026 (`docs/edison-sitewide-predictions.md`, fc775c6); results in `docs/edison-sitewide-results.md`. **6 of 6 HIT.**
- ST-13 v3: planted recall small/medium/sparse exact 1.00 each; real flags 4 (one group) vs 0 in the copy.
- ST-01: SEC 1.13x and MIN2 2.06x of their copies (lines 2x and 3x); MIN2 quarter-hour recall 0.88.
- v4c (10 s) fails sitewide, as on the development week (no cut). Expected misses held: jitter5 and cross-subreddit 0.

## Edison sitewide v3.1 (May 2026, all of Reddit), scored Dec 9 2026
Predictions frozen Dec 9 2026 (`docs/edison-v31-predictions.md`, f89b8e1); results in `docs/edison-v31-results.md`.
**3 of 4** (V1, V2, V4 hit; V3 missed). The same-second test again finds every exact planted operation (sparse 29/30)
with nine copies at 0. The new FDR cut found nothing to loosen to: real and copy flags match wherever anything is
flagged (FDR 0.70-0.95), and 0 real accounts are flagged at 2e-3 and stricter, so the cut came from the fallback.
Forecasts: U5, U6 (narrow), U7 hit; U2, U8 missed; U3, U4 not scorable (`docs/edison-upgrades-results.md`).
Kept: v3 (same second), now on two unseen months. Not shown to help: the FDR cut.

## Sitewide development (not scored), Dec 6-7 2026
On one September 2026 week sitewide (79.3M comments, 8.9M accounts; development-only month), per subreddit:
**v4c fails as built**. Its minute shuffled copies flag accounts down to 1e-12, so its cut rule lands at 1e-13,
where planted recall is 0. A fix, **v4e** (chance per minute instead of per hour; pass criteria committed before it
ran), **failed both criteria**: no usable cut, and planted recall 0 even at 1e-3, because a minute chance model
expects co-posting within the same minute. So the sitewide June 2026 predictions carry **no 10-second test**; v3
(same second) and ST-01 go ahead. Details: docs/drafts/edison-sitewide-design.md sections 15 and its result.

## BK-01 bucketing (design draft, not frozen)
Goal: for accounts that reach the account stage through two or more independent clues, say which kind of
coordination they look like: **bot**, **paid**, **human**, or **unclear**. "Unclear" is a real answer, not a failure,
and covers hybrids (people using bots, hijacked or bought accounts).

Signals that separate the kinds, all from published work:
- *bot vs person:* second-of-minute uniformity, no daily sleep gap, template text, inhuman reply speed.
- *paid vs organic:* office-hours, weekday rhythm with a weekend drop; batch-created accounts; tight co-action
  (same item within about 60 s) with the same group across unrelated topics; posting more than commenting.
- *organic:* activity follows the trigger or event, evenings and weekends; a long ordinary history in a home
  community; an ordinary member elsewhere.

Reference groups for checking it (each a label made independently of these signals, except where noted):
- **bot**: Bot Bouncer bans, leaving out bans made by group rules for the age and length signals.
- **paid**: Reddit's 2018 list of 944 troll-farm accounts (335 posted; 2015-18), rebuilt from the archive. Small
  and old: a weak reference. Twitter campaign data (Keller 2020) for traits only.
- **human**: participants in Kumar 2018 mobilizations rebuilt from their post IDs. Arrival timing must not be a
  bucketing signal when checking against this group, because it is how they were found.

How it is scored: precision and recall per bucket on reference accounts held back from development; the bar each
bucket must clear is set in its predictions file before scoring. A bucket that misses its bar is not used.

Limits stated up front: the paid reference is one state farm from years ago, so a "paid" bucket may only learn what
that farm looked like. There is no public reference list of organic human brigaders; the human group is rebuilt by
us from a study's events.

## Reference data held (private copies; not redistributed)
Downloaded Dec 5 2026 with the owner's yes:
- Kumar, Hamilton, Leskovec, Jurafsky 2018, SNAP Reddit hyperlink network and conflict files (ODC PDDL).
- Cerulli et al. 2026, "The Big Ban Theory" dataset, community-ban and migration parts (CC BY-NC-ND 4.0; hashed
  users; research use, no re-identification).
- Keller, Schoch, Stier, Yang 2020, OSF replication archive (anonymized).

## Before this ledger
Earlier tests of the same kind, counted here so the record of attempts is complete: brigade alarm v1 (scored Nov 5
2026: 3 hits, 1 partial, 2 misses), brigade alarm v2 (predictions Nov 5 2026), talking-points v2 (predictions Nov 2
2026), and the keyword-hunting study's frozen Lamp test (Dec 5 2026).
