# Keyword-hunting study: proposed changes to the design, round 2 (DRAFT, for owner approval)

**Approved Nov 30 2026; applied (item 3 adopted against recommendation).** The owner approved items 1, 2a, 2b, 4a
and 5 as recommended, agreed not to adopt 4b, and adopted item 3 as a secondary measure: votes are counted for the
sanction measure only. See the design's section 22. The text below is kept as proposed.

Drafted Nov 30, 2026 (evening).

**What this is.** Five more proposed edits to `docs/drafts/keyword-bot-study-design.md`. They come from a second
set of paper notes made with another assistant (private repo). Those notes are mostly partial reads. Every number
used below was checked against our own literature review and its reading notes. Where it could not be checked,
this file says so.

**Nothing in the design has been changed.** Each item is a proposal. The owner approves or rejects each one.
The predictions are still not frozen.

The design text quoted here is the design as it stood after the evening commits of Nov 30: section 10.3 with the
per-pair step fixed (Benjamini-Yekutieli, all pairs, pinned versions), and the co-text decisions in section 22.

Format as in round 1: **Touches**, **Now**, **Proposed**, **Why**, **Source** (with read level: [F] full, [P]
part, [A] abstract), **Cost**, **Check**, **Recommend**.

---

## 1. A data-derived co-arrival window

**Touches.** Section 10.3, "Four windows" (about line 812). Section 14, item 4. Section 15, row C1 (unchanged).

**Now.** "The sub rule is reported at 6 hours, 24 hours (**primary**), 72 hours and 7 days. C1 is scored on model
A at 24 hours only; the other eleven numbers are description."

**The method in one line.** Look at the items that got their second arrival fastest (the quickest 10%), and take
the typical time those items needed to collect half of all their arrivals. Use that as the window.

**Proposed** (add to the "Four windows" bullet):

> **A fifth, data-derived window (description only).** On the development months, for each target: take every
> rare-bin sub with two or more untraced hunting arrivals; rank them by the gap between the first and second
> arrival; keep the fastest 10%; the window is the median time those subs take to reach half of their arrivals.
> It is computed once, on development data, written into the frozen file, and never recomputed on test data. It
> needs at least 100 such subs (so that the fastest 10% is at least 10); otherwise it is recorded as "not
> computable" and not used. The DCI at this window is reported beside the four fixed windows. C1 is still scored
> on model A at 24 hours.

**Why a sensitivity check and not the primary window.** Four reasons.
- The published rule was built for fast link sharing. It picks the *fastest* items by construction, so it returns
  a short window. Short windows find bursts, which in this design are mostly swarms. The behavior studied here is
  slow: the origin reply came about 16 days late.
- Counts are small. Most threads and subs will have one arrival. With 40 qualifying subs in a month, the "fastest
  10%" is 4 subs, and a median of 4 numbers is not a stable setting.
- The shuffle already makes any fixed window valid. The window changes how much the test can see, not whether its
  error rate holds. So there is no error to repair by deriving the window from data.
- The owner approved 24 hours as primary, and C1 is one of seven Holm-corrected primaries. A window that depends
  on the data adds a choice to the primary. A frozen, development-only fifth window does not.

**Source.** Giglietto, Righetti, Rossi, Marino 2020 [P]: "10% URLs with the shortest time span between the first
and second share", then "the median time in seconds used by 10% of the quickest URLs to reach 50% of their total
number of shares" (checked in our notes). Weber & Neumann 2021 [P]: different windows find different accounts.
The published window values and the "Gini" cluster profile mentioned in the outside notes were not checked and
are not used.

**Cost.** One more DCI run per chance model on the server. No money. No effect on the power of C1.

**Check. Disagree with adopting it as the primary window; agree as a sensitivity check.**

**Recommend: yes, as a fifth descriptive window. No as the way the primary window is set.**

---

## 2. Two controls from the standard Reddit conflict study

### 2a. Leave out activity close to the arrival when judging an account's history

**Touches.** Section 7.1, "New to sub" (about line 446). Section 9.4, "Outsider = distance" (about line 713).
Section 9.3, "Member of H" (about line 699).

**Now.** "**New to sub.** The account has no post or comment in that sub in the 28 days before the reply."
"An account's home community is where it has the most items in the look-back window".

**Proposed** (add to section 9.4, after the home-community sentence; it also governs "Member of H" in 9.3):

> Items the account made within 3 days before or after the arrival being judged are left out of the look-back
> when its home community is decided. Otherwise a burst of replies around the arrival can itself move the
> account's "home".

**Proposed** (add to section 7.1, "New to sub"):

> This strict rule is the frozen definition. A second version is reported beside it as a sensitivity check: the
> account's own **triggered replies** in that sub in the 3 days before the reply are ignored, so that one visit
> spread over a few days counts as one arrival episode. Ordinary (non-keyword) activity in those 3 days is never
> ignored.

**Why.** Activity right around an event is partly caused by the event. Counting it as history blurs who is a
member and who just arrived.

**Source.** Kumar, Hamilton, Leskovec, Jurafsky 2018 [F]. Our notes: members are those who commented in the
community "in the 30 days prior" and not in the other; comments within 3 days either side of the cross-link are
ignored when user history is examined.

**Cost.** No money, small code change. The home-community change can move a few accounts between distance bands.
The episode version raises arrival counts slightly; it is description, so no primary changes.

**Check. Partly disagree with the outside notes.** They suggest applying the 3-day buffer straight to "no history
in the sub". Taken literally, that loosens the rule: an account that began posting normally in the sub two days
ago would count as new. The buffer belongs first on the home-community rule, where the paper uses it. For
"new to sub" only the account's own keyword replies should be ignored, and only as a second version.

**Recommend: yes** (home-community buffer as a rule change; episode version as a sensitivity check).

### 2b. A stated tolerance for matched threads

**Touches.** Section 8.2, M1a comparison ("matched threads in the same subs", about line 582) and M1b ("matched
on sub, thread age and size at reply time", about line 590). Section 8.1, search-engine row ("matched on sub,
thread age, depth and size"). Section 16, M1b minimum size.

**Now.** Threads are "matched on sub, thread age and size". No tolerance is stated for size.

**Proposed** (add one paragraph to section 9.1, and point to it from 8.1 and 8.2):

> **Matching tolerance for threads.** A matched thread is in the same sub, has no token (or the other spelling,
> for M1b), and is the closest in creation time among threads whose comment count just before the reply differs
> by at most 5 for threads of up to 25 comments, and by at most 20% above that. A thread with no comments is
> matched only to a thread with no comments. Balance on size, age and depth is reported as standardized
> differences. Threads with no match inside the tolerance are dropped and counted.

**Why.** "Matched on size" with no number can be tightened or loosened after seeing results. A stated tolerance
closes that choice.

**Source.** Kumar et al. 2018 [F]: matched thread in the same community, closest in time, pre-link comment count
within 5 (checked in our notes). The 25-comment switch to a percentage and the zero-to-zero rule are own
inference: most Reddit threads have fewer than 10 comments, where a difference of 5 is large, and an unanswered
post is a different kind of thread.

**Cost.** Tighter matching drops threads. M1b needs 200 threads in the invisible arm after matching; it becomes
more likely to be unscorable. No money.

**Check.** Agree, with the two additions above.

**Recommend: yes.**

---

## 3. A "sanction" test: do host subs downvote outsider replies more than their regulars' replies?

**Touches.** Would add a row to section 15 and a measure to section 11.2. Conflicts with section 2, "Dropped:
votes as a signal" (about line 157), and section 18, "Exposure".

**Now.** "**Dropped: votes as a signal.** One 36-hour snapshot, fuzzed counts...". "The 36-hour score is used only
as an exposure stratifier, never as a signal".

**The test in one line.** Count how many outsider replies ended with a negative score, and ask whether that is
more than you would get by drawing the same number of replies at random from the sub's ordinary replies.

**Proposed, if the owner wants it at all** (section 11.2, description only; no row in section 15):

> **Reception of arrivals (description only, never a signal).** In threads still active when the reply was made
> (reply within 24 hours of the post), the share of arrivals' replies with a score of 0 or less is compared with
> the same share for replies by the sub's regulars **in the same threads**, by exact test, stratified by thread.
> Reported by direction (for and against the target) and by sub. It describes how the host community received
> the replies. It says nothing about search, coordination or authenticity, and it is not one of the kinds of
> evidence in section 10.4. It is reported only if the field check of section 13 shows the score in the kept rows
> is the 36-hour value.

**Why not as a secondary prediction.** Five reasons.
- **It reverses an owner decision.** Votes were dropped on Nov 30 because there is one fuzzed snapshot. The dump
  rows hold a single net score, not upvotes and downvotes.
- **It cannot see the main behavior.** Hunting arrivals are mostly late replies in dead threads. Almost nobody
  votes there, so the score stays at its starting value whatever the reply says.
- **It measures the host community, not the replier.** An off-topic reply gets downvoted for being off-topic. A
  reply against the sub's favorite gets downvoted for its side. The result is tilted by direction for the same
  reason as later platform action (round 1, change 10).
- **A field is missing.** The dump filter keeps `score`, `controversiality` and `collapsed_reason_code`, but not
  the field that says whether the row was re-read at 36 hours. Without it a score of 1 may simply mean "never
  re-read".
- **The baseline is thin.** Regulars' replies are kept only for trigger threads, capped per thread.

**On the 30 draws.** The published test resamples 30 times and keeps results with z above 3. Thirty draws
estimate the spread with a relative error of about 1/sqrt(2 x 29) = 13%, and the mean to within about 0.18 of a
spread. So a measured z of 3 could truly be anywhere from about 2.6 to 3.5. With 1,000 draws the error on the
spread is about 2%. Better still, no simulation is needed: the chance of a count this high can be computed
exactly. The proposed text uses the exact test.

**Source.** Datta & Adar 2019 [F]: each common user's comments are "resampled 30 times" from the sub's own
distribution of upvoted, downvoted and neutral comments; "We only retain conflicts ... where this z-score is
greater than 3"; loosening one threshold from 10 to 5 comments adds "378% more edges" (checked in our notes). Our
review's reading: it needs per-comment votes, "which the dumps give only as one fuzzed 36-hour snapshot, so it is
a description at most".

**Cost.** If run as description: one field check on the first month (already planned), no pod cost, no new
labelling. Adding the missing field needs a filter change before the next month is filtered.

**Check. Disagree with adding it as a secondary measure.**

**Recommend: no as a secondary prediction. Optional yes as the narrow description above**, only if the owner
chooses to reopen the votes decision.

---

## 4. An exact-totals check on the per-pair step; "avoidance" links

### 4a. Exact-totals model as a robustness check

**Touches.** Section 10.3, "How the per-pair step is run" (about line 842), point 3. Section 13 (planted groups).

**Now.** Per-pair p-values come by formula from a model that keeps each account's and each thread's totals **on
average** (`backbone` SDSM, or `bicm`). "Whichever of `bicm` and `backbone` produces the p-values is named in the
frozen file; the other is run on one development month as a check".

**The models in one line.** The formula model lets totals wobble around their real values. The exact model
shuffles the table so every account and thread keeps exactly its real total, and counts how often a pair shares
as much as it really did.

**Proposed** (add a point 4 to "How the per-pair step is run"):

> 4. **Exact-totals check (description, development data only).** On one development month and on the
>    planted-group data, every link the formula model keeps is re-tested under the exact-totals model (FDSM in
>    `backbone`, drawn with its fast shuffle), with 100,000 draws. Reported: how many kept links have an exact
>    p-value above 0.01 (flagged as fragile), and how many links the exact model would keep at an uncorrected 1%
>    that the formula model drops. The exact model cannot replace the formula under the registered correction: it
>    cannot produce p-values small enough (see the arithmetic in the proposals file). The exact call in the
>    pinned version is written into the frozen file once confirmed against that version's manual.

**Why.** The formula is an approximation, and it is least accurate where totals are tiny. Here most accounts have
3 to 10 arrivals. A one-off check on development data shows whether the approximation is safe at this size.

**Arithmetic** (why it cannot replace the formula). Under the all-pairs Benjamini-Yekutieli rule, the first link
needs a p-value below 0.05 / (pairs x H), where H is the sum 1 + 1/2 + ... + 1/pairs.

| Accounts | Pairs | H | p-value needed | Draws needed just to reach it |
|---|---|---|---|---|
| 200 | 19,900 | 10.5 | 2.4 x 10^-7 | about 4 million |
| 500 | 124,750 | 12.3 | 3.3 x 10^-8 | about 31 million |
| 2,000 | 1,999,000 | 15.1 | 1.7 x 10^-9 | about 600 million |

Several times these numbers would be needed for a stable answer. So the exact model is a check, not a test.

**Source.** Neal, Domagalski, Sagan 2021 [P]: the exact model "requires Monte Carlo simulation to estimate each
edge's p value" and is "often impractical"; the formula model is "a statistically conservative but close
approximation"; at the 5% level the two backbones "agree only modestly" (our notes' paraphrase). Neal 2022 [P].
Because the formula model is the conservative one, the informative result is mostly how many links it misses.
The name of the exact-model call in the pinned package version was not verified.

**Cost.** Server time on one development month. No money. No effect on any prediction: it is description, and it
runs before the freeze.

**Check.** Agree as a check. The design's DCI shuffle is already an exact-totals model at the level of the whole
index, so this only adds a link-level look.

**Recommend: yes.**

### 4b. Two-tailed "signed" links (pairs that avoid each other)

**Touches.** Section 10.3, same block. Section 8.3 ("division of labour").

**Now.** The per-pair test is one-tailed: it keeps pairs that share **more** arrivals than chance.

**Proposed.** No change.

**Why.** The idea fits the design: accounts working from one queue may avoid answering the same item. But at these
counts the test cannot see avoidance. A pair is "significantly avoiding" only if sharing nothing is itself
surprising.

**Arithmetic.** Two accounts with 10 arrivals each among 500 threads expect about 10 x 10 / 500 = 0.2 shared
threads. The chance of sharing none is about 82%. Sharing none becomes surprising at even an uncorrected
two-tailed 5% only when the expected number is above 3.7 (because e^-3.7 = 0.025), and under the all-pairs rule
for 500 accounts only above about 17. No pair in this study will come near that. Turning the option on would also
split the error allowance across two tails and make the ordinary links slightly harder to keep.

**Source.** Neal 2022 [P] for the option; the power argument is own inference. Division of labour is already
read at the level of the whole index (the DCI is two-sided).

**Recommend: no.**

---

## 5. Post-hoc corroboration of flagged groups, worded so it cannot be read as proof

**Touches.** Section 11.1 (cohort signals, about line 928). Section 10.4 (kinds D and E). Section 13
(predictions log). Section 17 (wording).

**Now.** Cohort signals and later platform action exist as kinds D and E of the three-kinds rule, as H1 and A3,
and in the predictions log. There is no rule for how a combined "corroboration" figure may be worded.

**Proposed** (new paragraph at the end of section 11.1):

> **Corroboration table (aggregate, never proof).** For accounts in candidate groups and type 3 groups, pooled
> across groups, the results give three rates beside the same rates for matched-volume mentioners and for
> placebo-name arrivals: creation clustering (in ID space, only if the calibration holds), self-deleted replies
> at 36 hours, and later platform listing (through `Guard`, after the locks open, after the hand-check). Rules:
> 1. **Each sign is reported separately**, with the number of accounts it could be measured on. No "share with
>    at least one sign" is published: joining weak signs by OR inflates the figure in any group.
> 2. **Every rate is by direction** (for and against the target), and later platform action never settles a
>    comparison between directions (section 10.4).
> 3. **No double counting.** A sign that was used to qualify a group as type 3 (kind D or E) is not reported
>    again as corroboration of that group.
> 4. **Wording.** The only phrase allowed is "signs consistent with". The table is corroboration at low
>    confidence. It is not confirmation, not validation, and not an accuracy figure. A rate no higher than the
>    matched rate is reported the same way as a higher one.
> 5. No account creation date or account status is looked up for this table. It uses the dump fields, ID space
>    and the listings only. A status pass remains decision 9.

**Why.** The best-known Reddit detector is often quoted as "66% confirmed". That is not what the paper shows.
Sixty-six percent is the share of its 1,248 flagged accounts that met **at least one of four weak signs**:
suspended or deleted (298), deleted some of their own posts (304), created on the same day as a known account
(66, about 5%), or used one of ten typical words that include very common ones (359). None met all four. No
false-positive rate and no rate for ordinary accounts is given. The outside notes repeat the "66% showed signs of
instrumentation" reading; our review corrected it.

**Arithmetic** (why rule 1 matters). If ordinary accounts show each of three unrelated signs 10% of the time,
then 1 - 0.9^3 = 27% of ordinary accounts show at least one. With four signs it is 34%. At 20% each, four signs
give 59%. An "at least one sign" figure means nothing without the same figure for matched accounts.

**Source.** Saeed et al. 2022 [F: data, method, evaluation, limitations], as corrected in our review. Zannettou et
al. 2019 [P]: a creation burst is real in one known case and is not a general signature. Elmas 2023 [P], Thomas
et al. 2013 [P], Hua et al. 2020 [F]: later platform action is weak and tilted by side.

**Cost.** Almost none: the three measures already exist in the design. This adds one pooled table and wording
rules. Groups are small, so the pooled rates will have wide intervals; expect "low confidence" on every line.

**Check. Agree with reporting it; disagree with the outside notes on its value.** They call this the highest-value
addition. It is mostly already in the design as kinds D and E. What is new, and worth having, is the wording
guard, the ban on OR-pooled figures and the no-double-counting rule. The notes also assume account creation
dates and suspension status from the platform's API, which this project does not call.

**Recommend: yes.**

---

## Summary table

| Item | What it changes | Recommend |
|---|---|---|
| 1 | Data-derived co-arrival window | yes as a fifth descriptive window, set on development data and frozen; no as the primary window |
| 2a | 3-day buffer when judging history | yes: on the home-community rule; for "new to sub" only as a second, episode version |
| 2b | Stated tolerance for matched threads (within 5 comments, closest in time) | yes |
| 3 | Downvote "sanction" test | no as a secondary; optional narrow description only if the owner reopens the votes decision |
| 4a | Exact-totals re-test of kept links on development data | yes, as a check; it cannot replace the formula model |
| 4b | Two-tailed "avoidance" links | no: no power at these counts |
| 5 | Corroboration table with wording rules | yes; each sign separate, by direction, no "at least one sign" figure |

Net effect if the recommendations are followed: no added spend, no change to any primary prediction, a few more
server runs on development data, and M1b somewhat more likely to be unscorable because matching is tighter.

Not verified in this round: the published window values and cluster-concentration profile in the link-sharing
paper; the exact call name for the exact-totals model in the pinned package version; and whether the score in the
kept dump rows is the first-seen or the 36-hour value.
