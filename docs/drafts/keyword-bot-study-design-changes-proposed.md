# Keyword-hunting study: proposed changes to the design (DRAFT, for owner approval)

**Approved Nov 30 2026; applied.** The owner approved all 17 items as recommended, and they were applied to the
design the same day (see the design's section 22 change log). The text below is kept as proposed.

Drafted Nov 30, 2026. Not committed.

**What this is.** A list of proposed edits to `docs/drafts/keyword-bot-study-design.md` (revision 2). They come
from the literature review finished the same day (private repo, `docs/drafts/coordination-literature-review.md`,
with its reading notes). Each item was checked against the design text and against the review before it was
written here. The arithmetic was redone for this file and is shown briefly.

**Nothing in the design has been changed.** Each item below is a proposal. The owner approves or rejects each one
separately. Only approved items are then edited into the design.

**The predictions are not frozen.** No prediction has numbers yet and no test data has been read. So these are
edits to a draft, not addenda to a frozen prediction.

How to read an item:
- **Touches**: the section of the design, and the approximate line in the draft as it stood on Nov 30.
- **Now**: the current text, quoted short.
- **Proposed**: replacement text, ready to paste.
- **Why**, **Source**, **Cost**.
- Read levels are the review's: [F] full paper read, [P] part read, [A] abstract only, [S2] second-hand.
  "Own inference" means no paper says it; it follows from the design itself.

Items 1 to 12 are the review's ranked list. Items 13 to 17 are text corrections, one flag, and smaller points.
Where this file disagrees with the review, it says so under **Check**.

---

## 1. Reword the rare-count predictions (M1a, U1, K3)

**Touches.** Section 15, rows M1a, U1, K3 (lines 984, 988, 1000). Section 16, scoring rules (lines 1050, 1086).

**Now.** M1a: "at least r times the rate in matched same-sub threads without the token". U1: "at least r times the
placebo-name rate and at least r times the matched non-target late-reply rate". K3: "at least r times the
placebo-name rate". Section 16: "Range ends count as inside."

**The test in one line.** To compare two small counts, ask: given the total number of events, is the share that
fell on the target side bigger than chance would give? (This is the exact test for two counts.)

**Proposed** (replace the "at least r times" clause in each of the three rows):

> ...and the ratio of the target rate to the comparison rate has a lower confidence limit above 1 (exact test for
> two counts, one-sided, Holm-corrected across the seven primaries). The ratio and its exact 95% interval are
> reported as description.

**Proposed** (add to section 16, after "Range ends count as inside"):

> **Ratio predictions have four outcomes.** *Hit*: the lower limit of the ratio is above 1. *Miss*: the upper
> limit is below the smallest ratio worth caring about (r0, fixed in the predictions file from the development
> months). *Undetermined*: the interval contains both 1 and r0, so the data cannot tell. *Unscorable*: as defined
> below. A count range ("between m and n") is scored on the estimate only and is labelled descriptive: it has no
> error control. When a comparison arm has zero events in n units, the result states the upper bound (about 3/n)
> and never an infinite ratio. Before the freeze, the power of each ratio prediction is computed from the
> development rates and printed in the predictions file. If power to detect a true ratio of 3 is under 0.5, the
> windows or targets are pooled as already allowed for M1a, and the file says so.

**Why.** The design does not say what "at least r times" means when the counts are tiny. Read as a plain
comparison of two observed rates, it is easy to hit by luck. Read as something to be shown statistically, it
needs far more events than the design expects.

**Arithmetic** (redone here; equal exposure in both arms; first Holm step, one-sided 0.05/7 = 0.0071):

| Comparison-arm events | Target events needed to show "more than" | Needed to show "at least 2 times" |
|---|---|---|
| 0 | 8 | n/a |
| 2 | 12 | 21 |
| 5 | 18 | 32 |
| 10 | 26 | 47 |
| 20 | 40 | 75 |

- Check on the 5-event row: 18 against 5 gives p = 0.0053 (passes 0.0071); 17 against 5 gives 0.0085 (fails).
  For "at least 2 times": 32 against 5 gives 0.0058; 31 gives 0.0076.
- The plain-comparison reading is not safe either. If the true ratio is 1 and both arms expect 5 events, the
  observed ratio is 2 or more about 18% of the time, and 1.5 or more about 29% of the time.
- Power of the proposed rule with 5 expected comparison events: 0.08 if the true ratio is 2, 0.35 if 3, 0.89 if 5.
  With 10 expected: 0.21, 0.75, about 1.0.
- A bigger comparison arm helps a lot. If the comparison arm has three times the exposure, the "more than" column
  becomes 4, 6, 8, 11, 17.
- Intervals are wide at these counts: 18 against 5 gives a ratio between 1.3 and 12.4.

**Source.** Fay 2010 [P]; Lakens 2017 [P] (the three senses of "inside a range" and the fourth outcome); Eggers,
Tuñón, Dafoe 2024 [F] (a test with low power says little). Numbers: recomputed here; they match the review.

**Cost.** No money. One power table before the freeze. Honest effect: at 5 comparison events, only a true ratio
near 5 is likely to register in one 14-day window. Expect "undetermined" for some primaries in T1. The cheap
remedy is a larger comparison arm (more matched threads, pooled placebo names), which is automatic work.

**Check.** Agree with the review. One sharpening: "unattainable" is true of the statistical reading. Under the
plain reading the prediction is attainable but meaningless, which is the stronger reason to change it.

**Recommend: yes.**

---

## 2. Count threads and accounts, not replies

**Touches.** Section 16, first bullet (line 1050) and the M1a and U1 minimum sizes (lines 1058-1061). Section 15,
rows M1a, U1, K2, K5.

**Now.** "Rates are counts divided, with 95% Wilson intervals; rare-event counts (M1a, U1, C5, C6) use exact
intervals." The unit counted is the reply.

**Proposed** (add to section 16):

> **Unit for rare-count tests.** The test for M1a and U1 counts **threads with at least one qualifying reply**
> (and, as a second version, **accounts with at least one**), not replies. Every count in the results is printed
> with three numbers beside it: the distinct accounts behind it, the distinct threads, and the share that came
> from the single most active account. The reply count is still reported, as description.

**Why.** Replies come in clumps. One busy account or one thread can supply most of the events, and the exact test
assumes events are independent. Counting replies makes the intervals too narrow.

**Source.** Hua, Naaman, Ristenpart 2020 [F]: "only 0.3% (1,010 users) ... contributed 10% of the adversarial
replies". Kumar et al. 2023 [F]. Gardner et al. 1995 [A].

**Cost.** No money. Counts get smaller, so power drops. Example: 18 replies where one account wrote 10 is 9
accounts, and 9 against 5 does not pass (item 1 needs 18). That is the honest reading of such a result.

**Check.** Agree.

**Recommend: yes.**

---

## 3. Fix the pair-level test behind candidate groups

**Touches.** Section 10.3, "Candidate group" (line 748). Section 15, row C2 (line 1020).

**Now.** "Accounts joined by repeated co-arrival or sweep-synchrony links that each beat the shuffle at the 1%
level; at least 3 accounts."

**The tests in one line.** A per-pair p-value asks how surprising one pair's shared arrivals are. False-discovery
control then limits the share of flagged pairs that are flukes, across all pairs at once.

**Proposed** (replace the "Candidate group" paragraph):

> **Candidate group.** Accounts joined by repeated co-arrival or sweep-synchrony links; at least 3 accounts. A
> link is kept only if its per-pair p-value passes false-discovery control at 5% across **all** account pairs in
> that target, direction and window (Benjamini-Yekutieli version, because pairs that share an account are not
> independent). Per-pair p-values are computed by formula from the fixed-totals model (the `backbone` package's
> SDSM, or the Saracco method), not from 1,000 shuffles. The 1,000 shuffles are kept for the overall index (DCI).
> **Baseline.** The same pipeline, unchanged, is run on each shuffled dataset. The results report how many
> candidate groups, and the largest group, it finds there. That number, not zero, is the baseline for every group
> count. A candidate group is a lead. It is not called coordinated.

**Proposed** (C2, replace "the placebo pipeline yields at most z"):

> ...the placebo pipeline yields at most z, and the count is at or above the 95th percentile of the counts the
> same pipeline finds on shuffled data.

**Why.** Testing every pair at 1% lets a fixed share of all pairs through by luck. And 1,000 shuffles cannot give
a p-value below about 0.001, which is far too coarse to correct over all pairs.

**Arithmetic.** 2,000 accounts make 2,000 x 1,999 / 2 = 1,999,000 pairs. 1% of that is 19,990 pairs. Chance
triangles: (2,000 choose 3) x 0.01^3 = 1,331. For 500 accounts: about 1,248 chance pairs and about 21 chance
triangles. For 200 accounts: 199 chance pairs and about 1 chance triangle. Correcting over 1,999,000 pairs needs p-values near 0.05 / 1,999,000 =
2.5 x 10^-8 (smaller still under Benjamini-Yekutieli, about 1.7 x 10^-9). Shuffles cannot reach that; a formula can.

**Source.** Saracco et al. 2017 [P]; Neal et al. 2021 [P]; Neal 2022 [P]; Phipson & Smyth 2010 [F]; Benjamini &
Yekutieli 2001 (standard result, original not opened).

**Cost.** No money. Some new code or one R package. The corrected test may return no links at all in a 14-day
window. The network papers say an empty result is a result (Caldarelli et al. 2020 [P]).

**Check. Partly disagree on the size of the problem, agree on the fix.**
- The 19,990 and 1,331 figures are a **ceiling**, not an expectation. They assume every pair has a fair 1% chance
  of passing. In this design a link also needs two or more shared arrivals, and most pairs of accounts share
  none, so they cannot pass at all. The real number of chance links is unknown until the development months are
  run. It is likely far below the ceiling.
- The number of accounts with hunting arrivals per target and window may also be well under 2,000.
- This makes the **shuffled-data baseline the essential half**. It measures the real chance rate directly and is
  cheap. If the owner wants the minimum change, approve the baseline alone.
- The formula-based model is slightly looser than the design's shuffle: it keeps totals on average and does not
  keep the day. So it is a second chance model, not an exact copy. Say so in the text.

**Recommend: yes** (baseline: essential; per-pair formula with false-discovery control: yes, second priority).

---

## 4. A second chance model, several time windows, and no lost pairs at window edges

**Touches.** Section 10.3, "Co-arrival" and "Diffuse coordination index" (lines 719-730). Section 15, row C1.

**Now.** "...in the same rare-bin sub within 24 hours of each other." "Chance model: reshuffle which account made
which arrival 1,000 times, keeping each account's number of arrivals, each thread's and sub's number of arrivals,
the target and the day."

**The test in one line.** A shuffle asks "would this much overlap happen if arrivals were dealt out at random?".
What the shuffle holds fixed decides which innocent explanations are ruled out.

**Proposed** (add to the DCI bullet):

> **Reported under three chance models.** (A) the shuffle above, which keeps the day: **primary**. (B) a shuffle
> that keeps each arrival's six-hour block of the day but not the day. (C) a shuffle that keeps both. For each
> model the results give the share of arrivals that could move at all; if under half could move, that model is
> marked "too constrained to read". **Reported at four windows**: 6 hours, 24 hours (**primary**), 72 hours and 7
> days. C1 is scored on model A at 24 hours only; the other eleven numbers are description. Gaps are measured
> between the two arrivals, never by calendar day. A pair whose two arrivals fall on either side of a window or
> month edge is counted in the window of the later arrival. For same-thread co-arrivals, the distribution of the
> gap between the two arrivals is reported.

**Why.** Two night-time accounts in one evening thread will beat a day-level shuffle without coordinating.
Published work also finds that the window changes which accounts are found, not only how many.

**Source.** Gauvin et al. 2022 [P] ("results may crucially depend on this choice"); Iannucci, Matakos, Kivelä
2026 [P, preprint]; Weber & Neumann 2021 [P]; Tardelli et al. 2024 [P] (best window against labels was 3 days);
Magelinski et al. 2022 [F] (gaps, not bins).

**Cost.** No money. 3 models x 4 windows = 12 index runs instead of 1, on the server. The primary stays one
number, so the Holm correction does not grow.

**Check. Mostly agree, two notes.**
- The design already measures the sub rule as a gap ("within 24 hours of each other"), not a calendar bin. So
  that part of the review's point is already met. What is missing is the window-edge rule, which matters most at
  the T1/T2a edge (Nov 30 / Dec 1), and any time limit for same-thread co-arrivals.
- At a few arrivals a day, a strict time-of-day shuffle often has nothing to swap. It then returns "no excess" by
  construction. That is why the proposed text reports the share that could move and keeps model A as primary.

**Recommend: yes.**

---

## 5. Add a planted-group test

**Touches.** Section 13, the checks table (after line 896). Section 10.4, closing paragraph. Section 14, item 7.

**Now.** No such check. Section 19, item 6: "The three-kinds rule will leave most candidate groups unsorted".

**The test in one line.** Hide made-up groups in real development data and count how often the pipeline finds
them.

**Proposed** (new row in the section 13 table):

> | **Planted groups.** Synthetic groups of 3, 5 and 10 accounts with 2, 3 and 5 shared untraced arrivals (9
> sizes) are inserted into development data, 100 times each, and run through the unchanged coordination
> pipeline. | With no known positives, this is the only way to learn the smallest group the study could see. |
> Every "no group found" is reported with the smallest planted size that was recovered at least 80% of the time.
> If no size reaches 80%, group counts are reported at low confidence and "none found" is worded as "not
> detectable here". |

**Proposed** (add to section 10.4):

> The three-kinds rule joins evidence by AND. That buys precision at the cost of recall. "No type 3 group" never
> shows that none exists; it is reported with the planted-group result beside it.

**Why.** Without it, "none found" could mean "none exists" or "the method cannot see groups this small". In one
labelled operation only 37% of the operation's accounts showed high coordination.

**Source.** Mannocci et al. 2026 survey [P] (simulation as a validation route); Cima et al. 2024 [P] (37.42% of
malicious accounts against 7.11% of genuine ones). The exact sizes are own inference: 3 accounts with 2 shared
arrivals is the smallest thing the candidate-group rule can pass.

**Cost.** No money. 9 sizes x 100 plants = 900 pipeline runs on development data, on the server, before the
freeze. It replaces most of the value of the historical positive controls (decision 8), which the review found
are a poor fit (item 15).

**Check.** Agree.

**Recommend: yes.**

---

## 6. Labeller agreement on rare outcomes; the validation sample

**Touches.** Section 7.3, validation steps 2 to 4 (lines 468-474). Section 16, minimum sizes (line 1056) and
"kappa is under 0.6 (S1, K7, M1a...)" (line 1080).

**Now.** "A sample stratified by score decile: 20 per decile from rare-bin subs (200 replies)". "The score is
used in rules only if kappa is at least 0.6 and AUC at least 0.75."

**The measures in one line.** Kappa is agreement beyond chance. Positive agreement is: of the items either
labeller called positive, how many did both? AUC is the chance the score ranks a true off-context reply below an
ordinary one.

**Proposed** (replace steps 2 to 4 of section 7.3):

> 2. A sample **enriched for low scores**: 100 replies from the lowest score decile, 50 from the second, and 50
>    spread evenly over the other eight (200 replies), names masked, sub and account hidden. If the two labellers
>    agree on fewer than 20 positives, labelling continues in the two lowest deciles up to 400 replies in total.
> 3. **Two labellers**, independently. Reported: positive agreement and negative agreement separately, kappa for
>    reference, and AUC with its interval. Before AUC or any rate is computed, each reply is weighted by one over
>    its sampling rate, so the numbers describe all rare-bin replies and not the sample.
> 4. The score is used in rules only if there are at least 20 agreed positives, positive agreement is at least
>    0.70, and the weighted AUC is at least 0.75. Otherwise it is reported and removed from every rule.

**Proposed** (section 16, replace "kappa is under 0.6 (S1, K7, M1a; ...)"):

> - kappa is under 0.6 (S1, K7), or positive agreement is under 0.70 (M1a, off-context validation); the direction
>   rule in type 3 falls back to "not assessed";

**Why.** When positives are rare, good labellers still get a low kappa. The current gate would throw out the score
for a reason that has nothing to do with the score.

**Arithmetic** (simulated here, 4,000 runs, 200 items, two labellers who each catch 80% of true positives and
wrongly flag 1% of negatives):

| True share of positives | Median kappa | Runs failing kappa 0.6 | Expected positive agreement |
|---|---|---|---|
| 3% | 0.56 | 59% | 0.57 |
| 10% | 0.69 | 18% | 0.72 |
| 30% | 0.70 | 5% | 0.78 |

With 6 positives, an AUC of 0.8 has a standard error of 0.11 (a 95% range of about 0.58 to 1.0). With 20 it is
0.06; with 40, 0.04.

**Source.** Feinstein & Cicchetti 1990 [A]; Byrt, Bishop, Carlin 1993 [A]; Begg & Greenes 1983 [A]; Hanley &
McNeil 1982 [A]. The simulation matches the review's.

**Cost.** Up to 200 more replies for each labeller if the first 200 give fewer than 20 positives. At about a
minute each, that is up to about 3 more hours per labeller. No money.

**Check. Partly disagree with the review's wording.**
- Swapping kappa for positive agreement does not fix the problem by itself. The table shows positive agreement
  is also low (0.57) at 3%. **The enriched sample is the real fix**; at 30% positives kappa passes 95% of the time
  too. So the proposal changes the sample first and the statistic second.
- "Weight the sample back" changes nothing under the current plan. Twenty per decile is an even sample; every
  reply has the same sampling rate. The real weakness of the current plan is that it expects about 6 positives
  (3% of 200), too few for any AUC. Weighting starts to matter only once the sample is enriched, as proposed.
- Kappa stays for stance (S1) and the blind read (K7), where the classes are balanced. Agree with the review.

**Recommend: yes.**

---

## 7. K6 (home avoidance): step zero gap, built-in contrast, direction

**Touches.** Section 15, row K6 (line 1003). Section 8.3 (b). Step zero record, part 1 and part 2 (lines 1335,
1364), and "Step zero is complete" (line 1381). Section 8.2, "Visibility is judged at reply time" (line 528).

**Now.** K6: "x-y% of hunters have zero items in the S1 excluded subs in the window, against u-v% of
matched-volume mentioners." Step zero: "the `-subreddit:` form excludes the named sub from post search results".

**Three separate problems, checked against the design.**

**(a) Step zero tested post search only.** Confirmed. Part 1 used the Posts tab and the All tab; part 2 used the
Posts tab. Item 7 of the step-zero table ("Do post search and comment search behave the same?") has no record.
Yet triggers in this design include comments, and M1 counts a reply as "exposed" when "an earlier comment
contained the visible token".

> **Proposed** (add to the step-zero record, and change "Step zero is complete" to "Step zero parts 1 to 3 are
> complete; part 4 is open"):
> **Part 4 (comment search), open.** Repeat part 1 (exclusion) and part 2 (token matching, with the made-up word
> placed in comments) on the Comments tab, logged out, dated. Until it is done, the "following the string" reading
> of K6, Q1 and Q2 is limited to arrivals whose trigger is a **post**, and M1's "exposed" flag is computed in two
> versions: token in the post title or body only (confirmed), and token in any earlier comment (unconfirmed,
> reported separately).

**(b) The contrast is close to built in.** Confirmed as a risk. Hunters are picked for repeated arrivals in
rare-bin subs. Matched-volume mentioners are matched only on how many times they mention the target, and in the
feasibility week 89.5% of keyword comments sat in five home subs. If each of a mentioner's 3 mentions has about a
0.9 chance of being in a home sub, the chance all 3 are elsewhere is about 0.1^3 = 0.1%. (Illustration only: the
five home subs are not exactly the four excluded subs.) So "hunters have zero items there more often" may hold by
definition.

> **Proposed** (replace the K6 row's form):
> x-y% of hunters have zero items in the S1 excluded subs in the window, against u-v% of mentioners matched 3:1
> on **target mentions outside the feud subs**, on total comments in the window, and on stance direction. The
> same share is computed for the **placebo exclusion sets** of section 8.3 (b). The prediction is a hit only if
> the hunter-against-matched gap for the real excluded subs is larger than the gap for every placebo exclusion
> set. Reported separately for hunters whose coded replies are for the target and against it, and separately for
> post triggers and comment triggers. Balance between hunters and matched mentioners is shown as standardized
> differences. The banned-user explanation cannot be removed and is stated beside the result.

**(c) Direction.** S1's four excluded subs are hostile to the target. A supporter who never posts in hostile subs
is doing what most people do.

**Why.** As written, K6 could be hit by the way the two groups were chosen, and a reader would be right to call it
trivial.

**Source.** (a) the design's own step-zero record. (b) and (c): review's inference and own inference; Stuart 2010
[P] for balance reporting.

**Cost.** Part 4 of step zero: under an hour of the owner's time, and it is time-limited (logged-out search may
close). Tighter matching shrinks the comparison group; K6 may fall under the 30-unit minimum in T1 and be
unscorable. Stance matching needs the comparison group coded, which section 10.2 already plans.

**Check. Agree on (a) and (b). Disagree with one part of (c).**
- The review suggests scoring K6 on the "against" hunters. Not recommended. The origin case reply *defended* the
  target whose name the string searches for, so the string's users may well be on the "for" side. Scoring only
  "against" hunters could score the wrong group. It would also add a stance-coding gate and cut the sample.
  Proposed instead: compare within direction and report both, as in the text above.
- The step-zero gap also touches M1, which the review did not say. It is in the proposed text.

**Recommend: yes** (with the within-direction version, not the "against only" version).

---

## 8. K7 (blind read) re-measures its own selection rule

**Touches.** Section 15, row K7 (line 1004). Section 7.4, "Hunting arrival" (line 481).

**Now.** A hunting arrival is "an arrival that is also a dead-thread reply or off-context". K7 asks whether
"replies ignore the thread and push claims about the target" for hunters against matched mentioners.

**Proposed** (add to the K7 row):

> **Scored on hunters who qualify on dead-thread arrivals alone** (three or more dead-thread arrivals in three or
> more rare-bin subs, ignoring the off-context score). Hunters who needed the off-context score to qualify are
> read and reported separately and do not count toward the verdict. If fewer than 20 dead-thread-only hunters
> exist, K7 is scored on all hunters, the result is marked "partly circular", and its confidence is capped at
> low. Reading sheets hide all dates and times. The written rule includes a line for who the reply is aimed at:
> the target, or the person being replied to.

**Why.** Accounts picked partly for low context scores will be judged "ignores the thread" more often by
construction. The read should test something the selection did not already use.

**Source.** Review's inference; the general point is in Hays et al. 2023 [P] and Kumar et al. 2017 [P]. The
"aimed at whom" line: Hua et al. 2020 [F] ("For just 75% of the replies ... the tweet contains adversarial
content targeting the replied-to ... candidate"). Hiding times: own inference (lateness is the other half of the
selection rule and should not leak into the read).

**Cost.** No money. The dead-thread-only subset is smaller; K7 may fall back to the "partly circular" version in
T1. If the off-context score fails validation (item 6), hunting arrivals use dead-thread only anyway and this
problem disappears without further change.

**Check.** Agree.

**Recommend: yes.**

---

## 9. M3: add a misspelled twin and a no-keyword post; correct the model-study description

**Touches.** Section 12, "Design" bullets (lines 846-859) and constraint 8 (line 880).

**Now.** "modelled on the closest published study, a keyword honeytrap on X presented in 2026". "Benign control
keywords alongside the names". "If each arm cannot expect about 20 arrivals, run fewer arms or do not run."

**Proposed** (add to the Design bullets):

> - **A misspelled twin for every name post**: the same post with the name in a spelling that step zero showed
>   search cannot see. **A no-keyword post** in every block: the same kind of post with no name and no keyword.
>   These two controls are what show that the *string*, not the topic or the sub, drew a reply. The model study
>   had neither: no keyword-free post, no misspelled keyword, and no measured delay from post to reply. Its text
>   does not say whether its account was labelled as a research account, so it is no precedent for that choice.

**Proposed** (replace constraint 8's last sentence):

> The main comparison is each name post against its misspelled twin. If the name posts together cannot expect at
> least 8 arrivals, do not run. Fewer names, more repeats of each.

**Why.** Without the twin, an arrival shows only that someone found the sub. With it, M3 becomes M1's logic run as
an experiment, which neither published bait study did.

**Arithmetic.** Twin posts are expected to draw nothing. 8 arrivals against 0 gives p = 0.5^8 = 0.0039; 5 against
0 gives 0.031. So the twin comparison needs far fewer arrivals than a 20-per-arm comparison between names. The
number of posts roughly triples for each name (name, twin, share of no-keyword posts).

**Source.** Akhtar et al. 2026 (TBTrackerX) [F except the detection-model section]; Acharya et al. 2024 [F for
system, discussion, ethics]. The twin and no-keyword arms: review's inference from those papers' gaps.

**Cost.** Owner time for about three times the posts. More posts in the tripwire subs raises the visibility and
spam-filter risk noted in constraint 7. M3 stays last and optional.

**Check. Agree, one correction to the review.** Reply delay is **already** in the design ("delay from the post's
first appearance in search"). So "measure reply delay" is not a change. Only the description of the model study
needs correcting.

**Recommend: yes** (as text now; it binds only if M3 runs).

---

## 10. Later platform action is tilted by side as well as weak

**Touches.** Section 10.4, kind E (line 762). Section 11.2, Bot Bouncer outcome (line 825). Section 15, row A3
(line 1038). Section 13, predictions log (line 898).

**Now.** "E. Later platform action | Bot Bouncer listings above the matched rate; deferred until the locks open".

**Proposed** (add to kind E, to section 11.2 and to row A3):

> Later platform action is reported **by direction** (for and against the target), with the hand-checked
> precision of the listings given by direction as well as by account-age band. It is never used to settle a
> comparison between directions: a difference in listing or removal rates between "for" and "against" accounts
> can come from who reports whom. In the three-kinds rule, kind E may be the third kind for a group only if the
> listing rate is above the matched rate **within the same direction**.

**Why.** What gets removed or listed depends on topic and political side, and most accounts of the kinds studied
are never actioned at all.

**Source.** Elmas 2023 [P] ("controversial datasets ... lean towards the political left upon recollection");
Thomas et al. 2013 [P] (8% of dormant purchased accounts ever suspended); Hua et al. 2020 [F] (15% of highly
adversarial users later banned); Hays et al. 2023 [P].

**Cost.** The hand-check sample is split by direction, so each half is smaller and its interval wider. No money.

**Check.** Agree.

**Recommend: yes.**

---

## 11. M2 error control; M1c placebo dates

### 11a. M2 (magnet words)

**Touches.** Section 9.4, "Null and error control" (line 661). Section 15, row G1.

**Now.** "Outsider labels are shuffled ... and every word rescored, many times; words are reported only if they
pass false-discovery control at a level fixed in advance (proposed 5%)."

**The test in one line.** In each shuffle, keep only the single highest word score. A real word passes if its
score beats 95% of those shuffle maximums.

**Proposed** (replace that sentence):

> Outsider labels are shuffled within sub x week x thread-size strata 1,000 times and every word rescored. Each
> word's score is divided by its own shuffle spread, so rare words cannot dominate. A word is reported only if its
> scaled score is above the 95th percentile of the **largest** scaled score across the shuffles (the
> maximum-statistic method). This controls the chance of even one false word at 5%. It is stricter than
> false-discovery control, so fewer words will pass. Only words that meet the minimum thread and sub counts,
> fixed beforehand, are tested.

**Why.** With 1,000 shuffles the smallest possible p-value is about 1/1,001. False-discovery control over tens of
thousands of words cannot work with p-values that coarse.

**Arithmetic.** For 20,000 words at 5%, the rule passes the k-th best word only if its p-value is at most
k x 0.05 / 20,000. With the smallest p-value at 1/1,001, that needs k of at least 20,000 / (1,001 x 0.05) = 400
words tied at the minimum. For 50,000 words: 999. Passing one top word alone would need about 400,000 shuffles.

**Source.** Westfall & Young 1993 (standard result, original not opened); Phipson & Smyth 2010 [F]; Monroe,
Colaresi, Quinn 2008 [F, relevant sections].

**Cost.** No extra shuffles and no money. Fewer words pass, so the G1 range ("between m and n unlisted words")
must be set on development data with this rule.

**Check.** Agree. Added the scaling step, which the method needs to be fair to rare words (own inference).

**Recommend: yes.**

### 11b. M1c (the Jul 20 spelling switch)

**Touches.** Section 8.2, M1c (line 548).

**Now.** "a difference-in-differences against the placebo names ... an event-study plot with the weeks before the
date to show there was no trend already under way".

**Proposed** (add):

> **Placebo dates.** The identical analysis is run at every other eligible date in the development period, and
> the real date is ranked among them. Eligible: far enough from both ends of the development data to have a full
> window on each side, and not within 7 days of a known publicity date. Neighbouring dates share most of their
> data, so the rank is reported as description with the number of non-overlapping dates beside it. No conclusion
> is drawn from "no earlier trend seen": such checks have low power. The length of the after-period is fixed
> before the files are read.

**Why.** Ranking one real name among four placebo names cannot give a p-value below 1/5 = 0.20, whatever the data
show.

**Arithmetic.** With J placebos the smallest rank p-value is 1/(J+1): 4 gives 0.20, 19 gives 0.05, 30 gives 0.032,
50 gives 0.020. How many dates exist here (own count, assuming 14 days each side): the reserve window (Oct 6-19)
is sealed, so dates run Jun 16 to Sep 21, 98 days. Removing 7 days either side of the four known publicity dates
takes out about 53 days. That leaves about 45 dates (smallest p about 1/46 = 0.022), but only about 3 of them are
fully non-overlapping.

**Source.** Abadie, Diamond, Hainmueller 2010 [P]; Roth 2022 [A]; Hausman & Rapson 2018 [A].

**Cost.** No money; a loop over dates. M1c stays a development-period analysis at low confidence.

**Check. Agree, with a caution.** The review's "30 to 50 other dates" is just reachable, and only with
overlapping windows. The rank is useful description. It should not be presented as a clean p-value.

**Recommend: yes** (both parts).

---

## 12. S1 (direction): compute per account; audit upstream steps by direction

**Touches.** Section 15, row S1 (line 1033). Section 10.2 (line 709). Section 10.1, step 6 (line 699). Section 7.3.

**Now.** "For each primary target, the 'against' share of hunters' coded replies is between a and b."

**Proposed** (replace the S1 form):

> For each primary target, each hunter's "against" share is computed from that account's coded replies, and the
> **average across hunter accounts** is between a and b (interval by resampling accounts). The reply-weighted
> share is reported beside it. Two-sided for each target; all four cells are reported with counts of accounts and
> replies, whichever way they fall. "Between a and b" is scored on the estimate (descriptive sense, section 16).

**Proposed** (add to section 10.2):

> **Audit by direction before S1 is read.** The hand-checked precision of the claim matcher (section 10.1, step
> 6) and of the off-context score (section 7.3) is reported separately for material "for" and "against" each
> target. The 36-hour removal rate of triggered replies is reported by direction. If either step's precision
> differs between directions by more than 10 points, or either direction has fewer than 20 checked positives,
> direction comparisons that depend on that step are marked low confidence.

**Why.** A few prolific accounts, at up to 20 coded replies each, could set the whole result. And if a step works
better on one side's wording, S1 inherits the tilt.

**Source.** Hua et al. 2020 [F] (concentration); Antonakaki & Ioannidis 2026 [P, preprint] (false positives at 30%
in one group of ordinary channels against 2% in another); Elmas 2023 [P] (removal differs by side). The 10-point
and 20-positive thresholds are own inference and provisional.

**Cost.** The claim-matcher split is free: each claim already has a direction and a 50-item check. The off-context
split needs enough positives on each side (about 40 in total), which may mean more labelling than item 6 alone.
No money.

**Check.** Agree.

**Recommend: yes.**

---

## 13. Correct the claim that a human-run campaign was more coordinated than its bots

**Touches.** Section 18, row "Coordination is not inauthenticity" (line 1157).

**Now.** "Claim labels; human-run campaigns can be more coordinated than bots; nothing here is worded as 'bots'."

**Proposed.**

> Claim labels; in published data automation and coordination are largely unrelated, and the most coordinated
> groups can be ordinary activists; nothing here is worded as "bots".

**Why.** The paper this came from makes no such comparison. It reports that "the heaviest co-tweeting of original
content occurs among a group of (semi-)automated accounts". Its point is that organized campaigns and automation
are different things.

**Source.** Keller et al. 2020 [F, author manuscript]. Replacement supported by Nizzoli et al. 2021 [F]
("Automation appears to be almost completely uncorrelated with coordination") and Pacheco et al. 2021 [F].

**Cost.** None. The design's argument does not change. The same sentence is repeated in the merged research
synthesis in the private repo and should be fixed there too.

**Recommend: yes.**

---

## 14. Correct the description of the "0.68 AUC" figure

**Touches.** Section 2, row "Dropped: stylometry" (line 146).

**Now.** "Single-account authorship calls from public text are weak (about 0.68 AUC in the literature), they
confuse community dialect with authorship..."

**Proposed.**

> Calls about a single account are weak: the best-known study scored 0.68 AUC at telling whether one account was
> a sockpuppet, using activity, community and post features against labels from private IP data, and 0.90 for
> pairs. Text-based detection does not work at the length of a social-media post. Such calls also confuse
> community dialect with authorship...

**Why.** The 0.68 is not an authorship-from-text result. It is single-account sockpuppet detection with labels
this project could never have.

**Source.** Kumar, Cheng, Leskovec, Subrahmanian 2017 [P]. Short-text point: Goldstein et al. 2023 [P].

**Cost.** None. The decision to drop stylometry stands.

**Recommend: yes.**

---

## 15. Other statements the review corrected or could not confirm

Small wording edits. Each can be approved separately.

| # | Touches | Now | Proposed | Source |
|---|---|---|---|---|
| 15a | Section 10.3, "Cross-check" (line 731); section 2 (line 150); row V1 | "CooRTweet, the published reference implementation" | "CooRTweet, a published software package (its paper was not read; its manual describes no chance model and its default filter always keeps some links). Agreement with it checks our code. It is not a second test." | Package manual [F]; paper not reached |
| 15b | Section 2, row "Dropped: votes" (line 148) | "Reddit's own 2018 review found no effective vote manipulation in a known operation" | Add: "(not re-checked; one study suspects the many silent accounts in that disclosure were used for voting)". The decision to drop votes stands on the other two reasons. | Zannettou et al. 2019 [P] |
| 15c | Section 8.2 (line 520) | "No published study was found that uses this." | "No published study was found that uses this, after two searches (limits: no direct query of the main paper databases). Nearest work: a study of spelling and search visibility on another platform; the finance studies of name confusion between stocks; a within-thread word study on Reddit." | Chancellor et al. 2016 [P]; Balashov & Nikiforov 2019 [A]; Antypas et al. 2026 [P] |
| 15d | Section 13, positive controls (lines 896, 902) | "The co-activity and cohort measures should fire on them." | Add: "The disclosed accounts mostly started threads and rarely replied, and about a third of the listed accounts ever posted. They can check the co-activity code at most. The planted-group test (item 5) is the better check." | Schneider et al. 2026 [P, preprint]; Zannettou et al. 2019 [P] |
| 15e | Section 9.1, last paragraph (line 610) | "Every method that held up in the literature compared the flagged behavior with the same measure on ordinary users" | Add: "Comparison groups themselves contain some real coordination, so their rates are upper bounds on innocent behavior, not clean zeros." | Seckin et al. 2025 [F] |

Checked and found fine as written: section 12, constraint 4 (the one documented case of undisclosed research);
section 11.2 (hand-check of listings by age band); the claim ceiling and four labels.

**Recommend: yes** (all five).

---

## 16. Flag: where the design relies on IDs rising with time

**Not a proposed rule change yet. A flag, and one small edit.**

An unverified report says that from May 2026 new **comment** IDs are no longer issued in increasing order. The
same report says post and account IDs were not affected. The page could not be opened, and the platform's own
announcement was not read. Read level: [S2], unverified. Every study month here (June to December 2026) is after
that date.

Places in the design that use ID order:

| Where | Uses | Affected if the report is true? |
|---|---|---|
| Section 7.2 (line 435): post time estimated from the post ID | post IDs | Not by this report. Already gated on calibration. |
| Section 7.2: `h_parent`, `h_quiet` when a parent comment is missing | comment IDs, **if** any code estimates a missing comment's time from its ID | **Yes.** The design does not say such an estimate is ever made. Rule proposed below. |
| Section 11.1 (line 806), H1, kind D: creation clustering in account-ID space | account IDs | Not by this report. Still unconfirmed in general. |
| Section 13 (line 893): calibration | "account ID and post ID" | Comment IDs are not in the calibration at all. |
| Sections 16 and 18: per-hour completeness check | unknown: if it counts gaps in ID sequences | **Yes**, for comments, in every study month. |
| Any tie-break or ordering of comments by ID; any "1 in N" sample taken by ID | comment IDs | Ordering: yes. Sampling: no (it only needs IDs to be spread out). |

**Proposed** (replace the calibration row's first cell in section 13):

> **ID-to-date calibration.** Fit account ID, post ID **and comment ID** against creation time, **on 2026 records
> for each study month separately**, and report the error. No time is ever estimated from a comment ID, and
> comments are never ordered by ID, unless the comment-ID fit passes for that month. Completeness checks use
> counts per hour against the same hours in neighbouring weeks, not gaps in ID sequences.

**Why.** If comment IDs are no longer in order, anything that sorts or dates comments by ID is silently wrong, and
a gap-counting completeness check would report false gaps or miss real ones.

**Source.** Review notes, data-quality section: a third-party post seen only in search snippets [S2, unverified].
No source confirms that account IDs rise with creation date either; the one validated Reddit detector dated
accounts from profile pages (Saeed et al. 2022 [F]).

**Cost.** One more fit on the September run. The owner or a session should check how the existing per-hour
completeness check works before the freeze.

**Recommend: yes.**

---

## 17. Smaller points from the review that are not on its ranked list

| # | Touches | Proposed | Why (one line) | Source | Recommend |
|---|---|---|---|---|---|
| 17a | Row C1 (line 1019): "the same index for placebo names and for matched-volume mentioners is between c and d (expected near 1)" | Replace with: "the index for the targets is higher than the index for placebo names and for matched-volume mentioners; those are reported with their ranges and are not expected to equal 1". | Ordinary groups contain some real coordination; a placebo index above 1 is not a failure of the method. | Seckin et al. 2025 [F] | yes |
| 17b | Section 10.3, DCI (line 722) | Add: "The shuffle is a direct random re-dealing of account labels within each target and day. If any rule forbids an account appearing twice in a thread, the curveball method is used and a mixing check is reported." | Simple swap shuffles can be biased and slow to settle. | Strona et al. 2014 [F] | yes |
| 17c | Section 8.1 (line 513) | Add: "The matched non-target late-reply rate is shown month by month, June to December 2026." | Search-engine traffic to old threads has grown; a drifting base rate would look like a change in hunting. Historic figure: about 0.5% of comments came more than a day after the post (2008 to 2015). | Medvedev et al. 2019 [P] | yes |
| 17d | Sections 8.2 (M1a coding) and 10.2 (stance) | Add to both written rules: "First decide who the reply is aimed at: the target, or the person being replied to. Only the first counts." | A hostile reply that names a figure is often aimed at someone else. | Hua et al. 2020 [F] | yes |
| 17e | Section 9.2 (line 615) | Add: "The link must be **earlier** than the arrival. A link that appears after arrivals began is recorded as 'reactive' and does not make the arrival traced." | Many mentions of a sub follow a surge that was already under way. | Krohn & Weninger 2022 [F] | yes |
| 17f | Section 18, row "Deleted and removed content" (line 1166) | Add: "The floor is uneven: subs with strict automatic filters under-count, and the size of the gap may differ by direction." | Filtered comments are removed before the archive first sees them. | Jhaver et al. 2019 [P]; archive documentation [F] | yes |
| 17g | Section 6.1, placebo names (line 316); row K3 | Add a short table per placebo name: how ambiguous the name is, how often it is mentioned, in which subs. State that K3 uses the **pooled** placebo rate as the comparison in the exact test, not a ranking among four names. | A ranking among four names cannot go below p = 0.20; a pooled rate can. A placebo must share the target's confounders to mean anything. | Lipsitch et al. 2010 [P]; Eggers et al. 2024 [F] | yes |
| 17h | Row K8 (line 1005) | Add: "compared with the recurrence of baseline accounts picked by the same rule". | Accounts picked for being extreme look less extreme next time for purely statistical reasons. | Barnett et al. 2005 [A] | yes |

---

## Summary table

| Item | What it changes | Recommend |
|---|---|---|
| 1 | M1a, U1, K3 scored as "lower limit of the ratio above 1"; adds "undetermined"; power table before the freeze | yes |
| 2 | Rare-count tests count threads and accounts, not replies; accounts shown behind every count | yes |
| 3 | Candidate-group links: per-pair p-values with false-discovery control; groups found on shuffled data as the baseline | yes (baseline essential; review's chance figures are a ceiling) |
| 4 | Three chance models, four time windows, one primary; window-edge rule | yes |
| 5 | Planted-group test, so "none found" has a stated limit | yes |
| 6 | Enriched validation sample, 20+ positives, positive agreement gate, weighting | yes (the enriched sample is the real fix) |
| 7 | K6: comment-search step zero; tighter matching; placebo exclusion sets; by direction | yes (within direction, not "against only") |
| 8 | K7 scored on hunters who qualify by dead-thread arrivals alone | yes |
| 9 | M3: misspelled twin and no-keyword post; model-study description corrected | yes (delay is already measured) |
| 10 | Later platform action reported by direction; never settles a direction comparison | yes |
| 11a | M2: maximum-statistic permutation in place of false-discovery control | yes |
| 11b | M1c: placebo dates | yes (as description, not a clean p-value) |
| 12 | S1 per account; claim matcher and off-context score audited by direction | yes |
| 13 | Remove "human-run campaigns can be more coordinated than bots" | yes |
| 14 | Correct what the 0.68 figure measures | yes |
| 15a-e | Five small wording corrections | yes |
| 16 | Comment IDs added to the calibration; no ID-gap completeness checks | yes |
| 17a-h | Eight smaller points (C1 placebo wording, shuffle method, base rate by month, "aimed at whom", link before arrival, uneven floor, placebo table, K8 baseline) | yes |

Net effect if all are approved: no added spend. More server runs in development (items 3, 4, 5). Up to about 3
more labelling hours per labeller (item 6), plus under an hour for the comment-search test (item 7), which is
time-limited. Several primaries become harder to hit and more likely to end as "undetermined" in a single 14-day
window. That is the honest position at the counts this study expects.
