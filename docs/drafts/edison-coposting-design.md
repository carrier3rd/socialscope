# Edison co-posting, redesigned: one method at three time scales (DRAFT for the owner, Dec 6 2026)

Not a prediction and not built. Owner's request (Dec 6 2026): "something needs to be done about the 10 second
test, a thorough and thought out solution along with subreddit co-posting and hour long co-posting." Decisions
already made by the owner the same day: sitewide counting is within one subreddit only; develop on a September 2026
week and score on June 2026; co-reply (ST-02) gets its own sitewide pass.

Unit throughout: comments.

## 1. What is wrong with the 10-second test (ST-13 v4c) as built
It passed July on 18 subreddits, but four separate checks this week point at the same weak spot.

1. **Its chance model is wrong for busy places.** It assumes each comment's second is spread evenly over its clock
   hour. Inside one subreddit that is false: comments bunch around a live thread or a new post. Two regulars of the
   same live thread land within 10 seconds of each other far more often than "even over the hour" predicts, so
   ordinary bunching looks like surprise.
2. **Its two kinds of shuffled copy disagree with its own chance model.** The hour-shuffled copy matches the model;
   the minute-shuffled copy keeps bunching the model ignores. On 18 subreddits both happened to flag nobody. At
   sitewide scale the minute copies are likely to flag at every cut-off, leaving no usable cut-off (the sitewide
   draft's main risk, and the first review's finding 6).
3. **The busy-window rule is inconsistent.** A window with more than 50 comments is skipped when counting
   co-postings but its comments still count toward the chance rate. Pooled sitewide (about 115 comments a second)
   that rule would skip almost everything.
4. **"No flags in a few shuffled copies" is a thin guarantee.** Reviews of ST-05 and ST-06 showed the cut-off can
   hang on one window in one copy, or sit at the loosest value tried, and that shuffles destroy ordinary social
   structure (friends who answer each other), so a clean shuffle says nothing about organic false alarms.
5. **Planted groups were the easy case.** Uniform targets, no history, members who never interact.

## 2. The idea: let each place set its own chance rate
ST-02 (co-reply) did not have problem 1, and the reason is worth copying: its chance rate came from the thread
itself ("in this thread, what share of reply pairs are co-replies?"), so a busy chatty thread automatically made
co-replying there unsurprising, and its shuffled copy (authors shuffled inside the thread) matched that chance rate
exactly.

Do the same for co-posting. Cut the data into **cells**: one place, one stretch of time. In each cell measure the
**bunching rate** q: of all pairs of comments in the cell written by two different accounts, the share that fall
within the window W of each other. Then for a pair of accounts A and B:

- **observed** = number of their comment pairs within W (as now);
- **expected by chance** = sum over cells of (A's comments in the cell) x (B's comments in the cell) x q of that
  cell, with the pair's own comments left out of q (otherwise a planted pair inflates its own baseline, the bug
  ST-05's first run had);
- **surprise** = Poisson tail of observed given expected, as now.

The matching shuffled copy is **authors shuffled inside each cell**. It keeps every comment's time and place, so
all bunching is kept exactly; it destroys only who posted with whom. Under that shuffle the expected count is
exactly the formula above, so the model and the copy can no longer disagree (problem 2), bunching is priced in
(problem 1), and no busy-window rule is needed for correctness (problem 3): a very busy cell has a high q and
co-posting there carries almost no weight. For speed only, cells whose q is above a fixed ceiling are left out of
BOTH the observed count and the expected count, which keeps the two consistent.

## 3. Three time scales, three kinds of place
One method, run at three windows. Each answers a different question and has a different honest weakness.

| Scale | Window W | What it would catch | Cell (place x time) | Main false alarm to expect |
|---|---|---|---|---|
| **A. Same second** (ST-13 v3, kept) | 0 s | One tool posting from several accounts | subreddit x minute | almost none (July: 0) |
| **B. Ten seconds** (v4c -> "v4d") | 10 s | The same, with a little random delay; scripted bursts | subreddit x 10 minutes, split by same thread / different threads | live-thread regulars (same thread) |
| **C. Hour** (new, "co-presence") | 60 min | Slow coordination: a group that keeps turning up in the same threads | subreddit x day, with threads as the things co-attended | friends and megathread regulars |

**Same thread versus different threads (scale B).** Two accounts posting within 10 seconds in the same thread are
usually a conversation. Two accounts posting within 10 seconds in different threads of the same subreddit are not
talking to each other, which is closer to the "one operator" pattern the Korean case showed. So scale B keeps two
counts per pair, each with its own q, and reports them separately. The different-threads count is the cleaner
signal; the same-thread count is kept but expected to need the megathread and two-subreddit rules ST-02 needed.

**Subreddit co-posting.** With the owner's decision to count within one subreddit, a pair's evidence is the sum
over the subreddits where both post. A group rule from ST-02 v2 carries over: a flagged group must have its events
in at least two subreddits (each holding at least 10%). Kumar's data supports it: only 0.4-4.6% of real
mobilizing sources hit a single target. The cost, stated: coordination inside one subreddit is not flagged at
group level, and coordination across different subreddits at the same moment (86% of the near-simultaneous
co-postings in the 18-subreddit development pairs) is not counted at all sitewide. A cross-subreddit version is
possible later for scale A only (exact second), where candidate pairs can be pre-filtered cheaply.

**Hour scale (C) is a different kind of test.** At an hour, timing alone means nothing (everyone is online in the
evening). The signal is **place**: A and B both comment in the same thread within an hour of each other, across
many different threads. Observed = number of distinct threads they co-attend. Expected by chance = from each
account's number of comments in that subreddit that day and each thread's share of that day's activity (how likely
each was to be in that thread anyway). Shuffled copy = authors shuffled inside the subreddit-day. A pair needs at
least 3 distinct threads on at least 2 different days; groups by the 3-core; megathreads (over a fixed size) left
out; the two-subreddit rule applies.

Scale C will have real, innocent positives: friends, rivals who follow each other around, regulars. No shuffle can
reproduce them. So C is a **clue generator**, never a finding on its own: under the ledger's rule a group needs a
second, independent clue (scale A or B, shared text, office-hours rhythm at group level) before a person looks.
Its predictions must be written as a rate of flagged groups, compared with an earlier month, not as "zero".

## 4. Choosing the cut-off properly
Replace "loosest cut-off where a few copies flag nobody" with:

1. **Check the model first.** Under the matching shuffle, pair surprise values should behave like chance. Plot
   them for 20 shuffled copies; if they do not, the model is wrong and nothing downstream is trusted.
2. **Fix the false-alarm budget in advance:** the cut-off is the loosest value at which at most 1 of 20 shuffled
   copies flags any account (so about a 5% chance of any chance flag), and the next-looser grid value must also
   pass (a margin, so the cut-off does not hang on one window). The grid must extend looser than the value chosen;
   if the loosest value is chosen, say so.
3. **Organic false alarms are measured, not assumed.** On the development month, describe in totals what real
   data produces just below the cut-off (near-miss groups: size, one thread or many, one subreddit or several).
   The predictions then state an expected rate of real flags with a range, taken from development, instead of
   promising zero.

## 5. Planted groups that are not the easy case
Every scenario gets a test that measures the planted data against its own description before any recall number is
trusted (three planting bugs were caught this way in two days). Standard set for every scale:

- **Targets from measured behaviour** (Kumar): 3-7 target subreddits, one taking about a quarter of events, reused
  every week; plus the uniform spread used so far, for comparison.
- **Histories:** no other history (throwaways); a home subreddit elsewhere; mixed history including the target
  subreddit; members who have replied to each other before.
- **Timing:** exact; plus or minus 5, 10, 30 seconds; minutes; an hour (for scale C); office-hours and Keller-mix
  (60% office, 21% evenings, 19% weekends, generated so the mix is really that).
- **Size and density:** 5, 10, 30 accounts; busy and sparse; one-subreddit (expected miss, stated).
- **Different text per event** where text matters.
Recall is reported per scenario with the fraction of the group found, not only "half the group in one window".

## 6. Order of work, and what could kill it
1. **Build v4d (scale B) on the 18-subreddit development weeks** (Aug 18, Sep 8, Sep 22: they have thread and
   parent ids and are already read). Run it beside v4c on the same data. It replaces v4c only if: the model check
   in section 4 passes; real near-misses are explainable; recall on the hard planted set is not worse than v4c on
   the easy set by more than a stated margin.
2. **Scale C on the same weeks.** Expect real groups. Decide from their aggregate description whether C is usable
   as a clue at all. Kill it if nearly every flagged group is a megathread or one-thread circle even after the
   rules.
3. **Scale A sitewide and v4d sitewide on one September 2026 week** (the September tables have subreddit and
   thread for every comment). This is where "no usable cut-off" would show. If v4d has none sitewide, it stays an
   18-subreddit test and the sitewide file carries only scale A.
4. **Independent review of code and draft predictions, then freeze, then June 2026 once.** June needs a new dump
   pass (owner approved Dec 6 2026), which must be pulled before Arctic Shift's Jan 12 2027 risk.
5. **Co-reply (ST-02) sitewide** is its own pass (owner, Dec 6 2026): it needs parent comment ids, which the
   existing sitewide tables do not keep. Plan it with the June pass so one download feeds both.

What would count as failure, said now: the model check failing on real shuffles; scale B's same-thread count being
nothing but live-thread regulars; scale C flagging so many organic circles that a second clue never narrows them;
no cut-off sitewide.

## 7. What this does not fix
- The weekly puller's page-edge loss (about 0.05% of comments, all of them same-second neighbours) has to be fixed
  and gap-filled first for any 18-subreddit run that counts same-second events.
- Timing tests of any scale did not separate the long-history bots Bot Bouncer bans from ordinary accounts (Dec 6
  check). These tests look for accounts acting together; they are not a bot detector.
- Planted recall, however hard the scenarios, still measures our own model of an operation. The Kumar rebuild pull
  (running since Dec 6) is the first real brigade data these tests can be run on.

## Decisions needed from the owner before building
1. Go ahead with v4d on the development weeks as step 1?
2. Scale C: build it as a clue generator knowing it will flag innocent friend groups, or leave the hour scale out?
3. The false-alarm budget in section 4 (at most 1 of 20 shuffled copies, with a margin): accept, or stricter?

## Owner decisions, Dec 7 2026: hour scale (C2)
A Dec 6 research pass on hour-scale methods (ecology co-occurrence nulls, Knox-type space-time tests, near-repeat
crime analysis, spike-train surrogates, coordination literature) proposed **C2, "co-arrival on away ground"**:
pairs of accounts that repeatedly arrive within about an hour of each other in subreddits that are not their usual
ones. It asked seven questions. The owner answered **yes to all recommendations**:
1. History: use the first week of the test month as the 28-day "who is a regular" history and score weeks 2-4 (no
   extra month pulled). Revisit only if C2 passes development.
2. Visitor rule: fewer than 3 comments in that subreddit in the previous 28 days, as the starting value for
   development; frozen before any scoring run.
3. Blind spot accepted: C2 does not see operations inside the members' own subreddit (the same-second test covers
   co-posting there).
4. Two strata: pairs who have replied to each other are reported apart and are never flagged by C2 alone.
5. Scale C as drafted above (co-attendance against a subreddit-day shuffle) is dropped in favour of C2.
6. Scope: the 18 subreddits for C2's first frozen test; sitewide only later, after a one-day cost test.
7. A relational event model (pricing "they talked before" properly) stays on the list as a later version; out of
   scope now.
Nothing is built yet. Before C2 is built, read Kulldorff & Hjalmars 1999 on Knox-test bias under population shift.
