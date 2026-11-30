# Keyword-hunting study: proposed changes to the design, round 3 (DRAFT, for owner approval)

**Approved Nov 30 2026; applied, with option b for M1b.** The owner approved items 1 to 4 as recommended. For M1b's
minimum the owner chose to match across similar subreddits, with same-sub matching kept as a reported check; that
rule is in the design's section 8.2 and replaces the "matching is not loosened" line of item 4 below. The text
below is otherwise kept as proposed.

Drafted Nov 30, 2026.

**What this is.** Four more proposed edits to `docs/drafts/keyword-bot-study-design.md`. Three come from a second
batch of paper notes made with another assistant (private repo; partial reads only). The fourth comes from the
first September run of M1. Every claim about a paper below was checked against our own literature review and its
reading notes. Where it could not be checked, this file says so.

**Nothing in the design has been changed.** Each item is a proposal for the owner to approve or reject. The
predictions are still not frozen.

Format as before: **Touches**, **Now**, **Proposed**, **Why**, **Source** (read level: [F] full, [P] part, [A]
abstract), **Cost**, **Check**, **Recommend**. Line numbers are for the design as committed after round 2.

---

## 1. Split M1's invisible arm into three pre-set groups

**Touches.** Section 8.2, "Arms" (about line 574) and "Known weaknesses". Section 15, row M1b. Section 14, item 3.

**Now.** "**Invisible:** misspellings, dodge spellings and the name inside compound handles." One arm.

**Proposed** (replace the "Invisible" bullet):

> - **Invisible**, in three groups fixed before any data is read, by how the spelling comes about:
>   - **near-miss**: the bare name with one or two letters added, dropped, swapped or changed (edit distance 1 or
>     2 from the visible token), and not on the dodge list. Mostly accidents, written by anyone.
>   - **dodge**: the listed altered spellings that one community uses on purpose (private keyword file, tagged
>     by pattern).
>   - **glued**: the name inside a longer unbroken token, such as a handle.
>   A spelling that fits two groups goes to the first that applies in this order: dodge, glued, near-miss. The
>   list of spellings in each group is frozen with the matcher. **M1b is scored on the three groups pooled.**
>   Each group is also reported separately, as description: a rate where the group has at least 30 matched
>   threads, counts only below that. No claim rests on a difference between groups.

**Proposed** (add to "Known weaknesses"):

> The three invisible groups are written by different people. Dodge spellings come from one side; glued handles
> are used mostly by the target's own community; near-miss typos are made by anyone. The near-miss group is the
> closest thing here to a spelling assigned by accident, so it is the cleanest comparison and usually the
> smallest. Search engines correct near-miss spellings more readily than the other two, so the near-miss group
> may still be reachable from outside Reddit; a gap that is smaller there is expected and is not evidence
> against the search channel.

**Why.** The design already lists "dodge spellings belong to one side" as a weakness. Splitting the arm shows
whether the visible-against-invisible gap holds in the group where tone and authorship differ least.

**Arithmetic.** The first September run left 31 matched invisible threads across 21 subs. Split three ways that
is about 10 per group, under the 30 needed to print a rate. So in a single month the groups will be counts only.
M1b's own minimum is 200 matched invisible threads; at about 31 a month, a 14-day test window would hold about
14. M1b will be unscorable in each test window unless matching changes or windows are pooled (item 4).

**Source.** Chancellor et al. 2016 [P]: when 17 tags were made unsearchable, "Lexical variants emerged for all 17
pro-ED tags", "an average of almost 40 variants" per tag (checked in our notes). The outside notes say that paper
tracked variants by string edit distance; **our notes do not confirm that**, so edit distance is used here only
as a plain definition of "near-miss" and is not attributed to the paper. The grouping by how the spelling arises,
the tie-break order and the search-engine caution are own inference. Step zero (section 22) is the evidence that
all three groups are invisible to post search.

**Cost.** No money and no new filter pass: every spelling is already kept with its pattern tag. No effect on
the scored prediction. The groups will be too small to say much.

**Check. Agree, with one change.** The suggestion was to stratify by edit distance. Distance alone is the wrong
axis: a glued handle is far from the bare name in letters but closest in topic, and a dodge spelling can be one
letter away yet deliberate. Grouping by mechanism, with distance only defining the near-miss group, keeps the
groups meaningful.

**Recommend: yes** (description only; M1b stays scored on the pooled arm).

---

## 2. An audit table for every placebo and control in the design

**Touches.** Section 9.1 (after the comparison-groups table, about line 655). Section 14, item 7.

**Now.** Section 9.1 lists comparison groups and "what it controls for". It does not say what each one cannot
show, what must be assumed for it to mean anything, or whether it has the power to fail.

**The idea in one line.** A placebo is a comparison where the thing being tested should be absent. It is only
informative if it shares the real comparison's weaknesses, and if it could have come out wrong.

**Proposed** (new table in section 9.1):

> **Placebo audit.** Each placebo is one of three kinds: a placebo *treatment* (the cause is switched off), a
> placebo *outcome* (an effect that should not respond), or a placebo *population* (units that should not be
> affected). A placebo result is reported with its power: the expected count in the placebo arm, and whether a
> bias of the size of the main effect would have shown. A placebo that could not have failed is reported as "no
> information", not as a pass.
>
> | Placebo | Kind | Used by | If it comes out clean, it shows | It cannot show | Must be assumed |
> |---|---|---|---|---|---|
> | Placebo names (four) | population | K3, U1, C1, R1, M1a | late or out-of-place replies are not this common for any named streamer | that the targets' excess is hunting and not greater fame or controversy | the names share the targets' ambiguity, mention volume, sub mix and news exposure (fit table, section 6.1); none is itself hunted |
> | Salience-matched names | population | D1 | a home sub's flow toward a name is not explained by how often it discusses the name | that the flow was organized | mention rate is the right measure of interest; the candidate list was fixed first |
> | Search-invisible spellings (three groups) | treatment | M1b, M1d | topic interest alone does not bring the outsiders | which exact-match channel was used; who searched | invisible threads match visible ones in topic, tone, authors and exposure; other channels match as Reddit search does |
> | Wrong-person threads, invisible spelling | treatment | M1a | the string, not the sub or the subject, draws the off-topic reply | that a program did it | step zero's matching rules hold for the surface used; threads are comparable within sub |
> | Matched threads without the token | treatment | M1a, U1 | how often anyone raises the target unprompted, or replies late, in such threads | anything about threads that could not be matched | the matching tolerance (section 9.1) captures exposure; search-engine traffic is equal in both |
> | Placebo exclusion sets | treatment | K6, Q1, Q2 | avoiding four subs of that size is not ordinary | why the real four are avoided (a ban and a boycott look the same) | the sets are comparable in size, mention volume and hostility to the target |
> | Placebo dates | treatment | M1c | a change of that size is unusual in time | that the spelling switch, not the same-day publicity, caused it | dates are comparable; overlapping windows are not independent |
> | Placebo and random words | population | M2 | the word score does not flag everything | that a flagged word is hunted | frequency-matched words face the same exposure |
> | Shuffled data (three chance models; group baseline) | treatment | C1, C2 | the test does not produce co-arrival or groups from volume and timing alone | that real excess is organized and not a swarm | the shuffle keeps everything innocent that matters (day, time of day, thread size) |
> | Planted groups | positive control | C1, C2 | the smallest group the pipeline can see | that such groups exist | planted groups behave like real ones |
> | Misspelled twin and no-keyword post | treatment | M3 | the string drew the reply | who replied or why | twin posts are otherwise identical and equally findable by browsing |
>
> Placebos with small expected counts (the placebo name's wrong-person arm, placebo names in rare subs, the four
> names as a ranking) have little power. A clean result there is stated as such.

**Why.** Most of this design's weight rests on placebos. A placebo that passes because it had no power, or
because it does not share the main comparison's bias, proves nothing, and a reader cannot tell which is which
without a table like this.

**Source.** Eggers, Tuñón, Dafoe 2024 [F, accepted manuscript]: a placebo test is informative only if "power >
size"; "a single passing test is not definitive proof that these assumptions hold"; "alert readers should notice
if a test has low power"; the three kinds (outcome, treatment, population); and the requirement that the placebo
share the main analysis's bias. Lipsitch et al. 2010 [P] for the "same incoming arrows" condition. The rows are
own inference: the paper gives the framework, not this table. The outside notes' labels for some of our controls
differ from the ones above (they call invisible threads a "population / treatment" test); the labels here follow
our own reading of the paper.

**Cost.** No money, no compute. The power column needs the development counts, so the numbers are filled in
before the freeze. It may show that some placebos carry no information in a 14-day window; that is the point.

**Check.** Agree. This is the conceptual half of the placebo fit table approved in round 1 (item 17g), which
covers only the four names.

**Recommend: yes.**

---

## 3. Deletion as a corroboration sign

**Touches.** Section 11.1, "Later-deleted replies" (about line 966) and the corroboration table (about line 974).

**Now.** Deletion is already there: "Later-deleted replies ... Compared with the deletion rate of the same
accounts' non-target comments and of other outsiders' target comments. Moderator removal is kept apart from
self-deletion." The corroboration table already lists "self-deleted replies at 36 hours", under the round-2
wording rules.

**Proposed** (add two sentences to the "Later-deleted replies" bullet; no new measure):

> Posting and then deleting is a documented tactic in one published case (accounts that pushed a keyword and
> deleted the posts at once), so a raised self-deletion rate is worth reporting. Two limits: a reply deleted
> before the archive first collected it is never seen at all, so the fastest deleters are missing; and ordinary
> users delete often, so the rate means nothing without its two baselines. No deletion threshold from any paper
> is used as a rule.

**Why.** The sign is already in the design. The paper adds a reason to look and a warning about what the data
cannot contain. Its detection rule should not be copied.

**Source.** Elmas, Overdorf, Özkalay, Aberer 2021 [A, abstract only]: "over 19,000 unique fake trends promoted by
over 108,000 accounts". The outside notes quote a two-rule classifier (at least 4 deleted posts and more than
45% deleted) with 100% precision. **Our review read the abstract only and cannot confirm those numbers.** Even if
right, they describe a trending-list attack on another platform, where deletion within minutes is the method.
Ordinary deletion base rate: Reagle 2023 [P] (about half of submissions in advice subs are deleted by their
authors; submissions only).

**Cost.** None.

**Check. Agree it belongs; disagree that it is new.** The measure was in the design before this round, and the
round-2 wording rules already cover it (each sign separate, by direction, "signs consistent with", no reuse of a
sign that qualified the group). The only change is two sentences and a citation.

**Recommend: yes** (text only).

---

## 4. How development months are pooled for M1

**Touches.** Section 8.2 (M1b, matching). Section 14, the calendar notes. Section 15, intro ("Each range is set
from the named development number") and rows M1a, M1b. Section 16, M1a and M1b minimum sizes.

**Now.** "Each range is set from the named development number: the centre from the development windows, the width
from their spread and from the rehearsal miss, whichever is wider." Development windows are 14 days each. Nothing
says windows or months may be pooled for development, or how.

**Does the design need to say?** Yes. Pooling changes three things the design currently fixes: where a range's
width comes from (there is no spread between windows once they are pooled), what the rehearsal is scored against,
and how a pooled rate turns into an expected count for a 14-day test window.

**Proposed** (new paragraph in section 14, after the calendar notes):

> **Pooling development windows for M1.** Per-window counts in M1's invisible arm are too small to set a range
> (the first September run left 31 matched invisible threads in 21 subs). For M1a, M1b and M1d the development
> number is therefore taken from the development windows **pooled**, under these rules:
> 1. **What is pooled.** E3 to W3 (Jun 30 to Oct 5, 2026). E1 and E2 are left out because new-to-sub needs a
>    28-day history. The sealed reserve window (Oct 6-19) is never included. W5 (Oct 20 to Nov 2) stays the
>    rehearsal: it is scored once against the pooled number, and joins the pool only after that.
> 2. **One thread, one count.** A thread is counted once, in the window of its first qualifying reply, whatever
>    months its replies span.
> 3. **Before and after the spelling switch.** Counts are shown separately for before and after Jul 20, 2026,
>    because the mix of invisible spellings changes on that date. If the two rates differ by more than their
>    intervals allow, the range is set from the period after the switch only, and the file says so.
> 4. **Width of the range.** From the exact interval of the pooled rate and the month-to-month spread, whichever
>    is wider, and then the rehearsal miss as before.
> 5. **From pooled rate to a test window.** The predicted count for a test window is the pooled rate times that
>    window's exposure (threads in each arm). The power table (section 16) uses those expected counts.
> 6. **Matching is not loosened by pooling.** Threads are still matched within sub under the tolerance of section
>    9.1. Any change to the matching rule is a separate, dated decision made before the test data is read.
> 7. The month-by-month counts are printed beside every pooled number.

**Proposed** (section 15, add to the intro sentence):

> For M1a, M1b and M1d the development number is the pooled one defined in section 14.

**Why.** Without a written rule, pooling is a choice made after seeing that the per-window numbers were too
small. That is exactly the kind of choice a pre-registration is meant to fix in advance.

**Arithmetic.** About 31 matched invisible threads a month gives about 31 x 3.2 = 100 over the 14 weeks of E3 to
W3 if other months are like September, and about 14 in a 14-day test window. M1b's minimum is 200 after
matching. So pooling development helps set the range, but **M1b will still be unscorable in each test window**,
and even T1, T2a and T2b pooled (about 43) fall short. Either the minimum is lowered with the loss of power
stated, or matching is changed, or M1b is accepted as likely unscorable. That is a separate owner decision; this
item does not make it. M1a is not affected in the same way: its comparison arms are the large ones.

**Source.** Own inference from the design's own rules (sections 14 to 16) and the September run's counts as
reported; no project data was opened for this file. Pre-registration logic: Nosek et al. 2018 [P]; Gelman & Loken
2013 [F].

**Cost.** No money. The rehearsal keeps its meaning. It makes plain that M1b is short of its minimum.

**Check.** The plan as described was to pool June to October. Two parts of that need care: June's first four
weeks cannot supply new-to-sub, and pooling Oct 20 to Nov 2 before the rehearsal is scored would use up the
rehearsal. The proposed text handles both.

**Recommend: yes.**

---

## Summary table

| Item | What it changes | Recommend |
|---|---|---|
| 1 | M1's invisible arm reported in three pre-set groups (near-miss, dodge, glued); M1b still scored on the pooled arm | yes, as description; grouped by mechanism, not by edit distance alone |
| 2 | Placebo audit table: kind, what a clean result shows and cannot show, assumptions, power | yes |
| 3 | Deletion as a corroboration sign | yes, text only; it is already in the design; no threshold imported |
| 4 | Written rule for pooling development windows for M1 | yes; keeps the rehearsal and the sealed window out of the pool |

To decide separately: M1b's minimum of 200 matched invisible threads cannot be met in a test window at the
September rate.

Not verified in this round: that the Instagram study used string edit distance; the deletion classifier's rule
and accuracy in the trends paper (abstract only in our review); the September counts, which are quoted as
reported.
