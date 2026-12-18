# Keyword-hunting and coordinated claim-pushing: study design (DRAFT)

Drafted Nov 30, 2026. **This is a design draft. Nothing here is frozen, no prediction has been written, and
nothing is committed.** The frozen version will be `docs/keyword-hunt-predictions.md` plus a spec file the scorer
reads; results will go in `docs/keyword-hunt-results.md`, misses included.

Inputs that are still on their way and are referenced, not repeated, here:
- `docs/drafts/context-mismatch-dev-week.md`: the feasibility pass on the Nov 10-16 week (keyword precision by
  tier, the off-context score, reply lateness, cross-sub repetition). Code: `scripts/context_mismatch/`.
- The sourced keyword list for each target: private repo, `docs/drafts/bot-target-keywords.md` (moved there Nov 30; it quotes allegations word for word).

Neither file existed when this draft was written. Every number this design needs from them is marked
**[dev-week]** or **[keywords]**.

## 1. What is being studied

**The behavior, not the account type.** The primary outcome is a behavior: accounts that find mentions of certain
streamers by keyword, in subreddits that have nothing to do with them, and reply with claims about that streamer
that ignore what the thread is about; and groups of accounts that push the same claims in a coordinated way.
Whether the accounts are automated is a secondary question. Coordinated pushing by real people counts as foul play
for this study just as automation does.

The origin case: a bait post naming a streamer, placed in a dead subreddit, drew a reply about two weeks later that
defended one streamer and repeated serious allegations about another, with no connection to the post (reported on
r/LivestreamFail, Nov 28, 2026). A leaked search string of the kind such accounts use is
`hasan -subreddit:destiny -subreddit:asmongold -subreddit:livestreamfail -subreddit:h3h3productions`: it looks
for the name everywhere *except* the places where fans normally talk.

Already known (Nov 30): an exact-text search over 2.62M items in 22 subs, Nov 3-29, found no copy-paste reuse.
One other account made the same claim in different words (Nov 5). So this is not a copy-paste operation, and
text-matching alone will not find it. The v7.1 account model is driven by account age and was trained on Bot
Bouncer bans (`docs/bot-calibration-study.md`); it is not built for this and is used here only as a description.

### The four types the design must tell apart

| Type | What it is | What separates it |
|---|---|---|
| 1. Lone keyword-hunter | One account that searches for a name and replies everywhere. Obsessive, not coordinated. | Single-account measures high; **no** multi-account structure. |
| 2. Organic swarm | A link is shared (a home sub, a stream, chat) and many people pile into one thread. | Many accounts, one thread, a visible link before the burst, accounts with a normal home-sub history, mixed wording and claims, gone the next window. |
| 3. Organized campaign | Several accounts, same targets and direction, tight timing, similar claim mixes, recurring. Sometimes a visible call to action. | Multi-account structure across **many** threads and subs, well above the chance rate, persisting across windows. |
| 4. Automated or paid inauthentic accounts | Accounts that are not what they appear to be. | Secondary evidence on top of type 1 or 3: timing regularity, machine-style text, later Bot Bouncer bans. |

**Rule: a single-account measure is never read as coordination.** Only measures defined on two or more accounts
(section 6, Stage 2) can support "coordinated". A lone hunter with no partners is type 1, however extreme.

### Research questions

- **RQ1 (behavior exists).** Do accounts make keyword-triggered replies in out-of-place subs at a rate above
  (a) other people in the same threads and subs, and (b) the rate for placebo names nobody is thought to hunt?
- **RQ2 (who and how much).** How concentrated is it: how many accounts, how many subs, how late, how off-context?
- **RQ2b (query fingerprint).** Does an account's activity fit a known search string: replies that sit directly
  on the string's matches, near-absence from the subs the string excludes, and arrival that does not depend on
  whether the thread is alive?
- **RQ3 (coordination).** Among keyword-hunting accounts, is there multi-account structure beyond chance: shared
  threads, shared timing, shared claim mixes, shared direction?
- **RQ4 (type).** How does the activity split among the four types?
- **RQ5 (symmetry).** The same measures for every target and for both directions (for and against). What is the
  split? No direction is assumed in advance.
- **RQ6 (origin).** Do the pushed claims circulate in the streamer communities' own chats and streams first?
- **RQ7 (secondary: automation).** Do hunting accounts show automation signs or later Bot Bouncer bans?
- **RQ8 (the alarm's blind spot).** How much of this does the existing brigade alarm see?

## 2. Units of analysis

- **Target.** A streamer or public figure from the keyword list. Primary targets: Hasan Piker and Destiny (both
  have a home sub in the panel and a chat archive). Secondary: Asmongold, Ethan Klein/h3h3, Lonerbox, Hutch and
  any other that passes the volume bar in section 8. **[keywords]**
- **Placebo target.** Two to four public names of similar mention volume that nobody alleges are hunted, chosen
  by a rule written into the keyword file before any data is counted (section 5).
- **Trigger item.** A post or comment that names a target at tier A, B or C (section 4).
- **Triggered reply.** A direct reply to a trigger comment, or a top-level comment on a trigger post, by a
  different account. The reply does **not** have to name the target itself (the dev-week code requires it; this
  design widens it, because a hunter can answer without repeating the name). Whether the reply names the target is
  recorded as a field.
- **Arrival.** A triggered reply in an out-of-place sub by an account that is new to that sub (section 5).
- **Account-window.** One account in one 14-day window. All account-level measures use 14-day windows, Tuesday
  00:00 to Tuesday 00:00 US Eastern, the same week edges as `docs/weekly-botcheck-design.md`.
- **Account pair** and **group**. Units for every coordination measure.
- **Claim** (an entry in the claim index), **claim instance** (a comment asserting it) and **claim burst**.

Dropped everywhere and counted: `[deleted]` authors, AutoModerator, mod-distinguished comments, removed bodies,
and a frozen list of utility bots (clip mirrors, reminders, summarizers).

## 3. Development and test split

Sitewide data comes from Arctic Shift monthly dumps (Aug, Sep, Oct 2026 available; Nov in early December; Dec in
early January). Panel and broad pulls are weekly. One calendar serves both.

| Period (Tue-Mon, Eastern) | Role | Sources |
|---|---|---|
| Aug 1-24 | Look-back only (parents and "new to sub" history for the first window) | Aug dump |
| W1 Aug 25-Sep 7, W2 Sep 8-21, W3 Sep 22-Oct 5 | **Development** | Aug-Oct dumps; panel weeks Aug 25, Sep 8, Sep 22 |
| W4 Oct 6-19, W5 Oct 20-Nov 2 | **Rehearsal**: the provisional rules are scored here once; one declared revision is allowed afterwards; then these join development. W5 holds the Oct 20-26 news shock, the organic baseline. | Oct dump (Nov 1-2 from the Nov dump, or the Oct 27 panel week); panel weeks Oct 13, 20, 27 |
| W6 Nov 3-16 | **Development**, already partly read (feasibility pass on Nov 10-16; reuse search). Its sitewide part joins only if the Nov dump arrives before the freeze. | panel and broad weeks Nov 3, Nov 10; DGG live log from Nov 3 |
| **T1 Nov 17-30** | **Test 1 (held out).** Nov 17-23 was already held out; Nov 24-30 is added. | panel and broad weeks Nov 17, Nov 24; Nov dump, Nov 17-30 part; chats for those dates |
| **T2a Dec 1-14, T2b Dec 15-28** | **Test 2 (forward).** Not yet happened or not yet readable when the predictions are frozen. | Dec panel and broad weeks; Dec dump; chats |

Notes:
- The rehearsal is not a result. It is there so that the first surprise lands on data we are allowed to learn
  from. It will be reported as a rehearsal, with the revision it caused.
- Six dev windows (W1-W6) give a spread for each number, which is what sets the prediction ranges.
- **Disclosed contamination of T1:** the exact-text reuse search read items of Nov 17-29 in 22 subs (result:
  nothing), the origin case and its Nov 5 echo are known, and the Nov 17-23 week was used to draw the second
  forward test's cohort (names only) and for the weekly bot check. None of the measures below was computed on it.
  The origin case and the echo are excluded from T1 scoring and counted separately. T2 has no such contact.
- When the Nov dump is filtered, the Nov 17-30 part is written to separate files that stay unopened; the same for
  chat days from Nov 17 on. The loader refuses any record dated Nov 17 or later until the predictions file is
  committed with no uncommitted change (same mechanism as the weekly check).

## 4. Keywords and precision tiers

Matching is broad on purpose; sorting into tiers is what keeps it honest. Tiers, as in
`scripts/context_mismatch/kw.py`, for each target separately:

- **A** an unambiguous term (full name, handle, community name).
- **B** two targets' bare names in one text.
- **C** a bare name plus a streamer-context word, or a bare name under a tier A/B parent or post title.
- **D** a bare name alone.
- **X** a bare name removed by an exclusion rule (other people with the name, the word, the game, the band).
  Counted, never used.

How tiers are measured and frozen:
1. The keyword file fixes terms and exclusion rules per target. **[keywords]**
2. Precision is the share of hits that really are about the target, on hand-checked random samples, **blind to
   sub and account**, for each target x tier x stratum. Strata: (i) the target's home subs, (ii) other panel and
   broad subs, (iii) the rest of Reddit. Stratum (iii) is new: precision measured in the panel does **not** carry
   over to all of Reddit, where "destiny" is mostly a video game and "hasan" is mostly other people. **[dev-week]**
   gives (i) and (ii); the first dump month gives (iii).
3. Sample size: 100 per cell for tiers B-D, 50 for tier A. First coder a Claude session, second coder the owner
   on a random 20%; agreement reported (kappa).
4. Use rule, fixed now: a cell is **primary** if the lower end of its 95% Wilson interval is at least 0.90,
   **secondary** if at least 0.70, **excluded** otherwise. Primary measures use primary cells only. A target with
   no primary cell outside its home subs is dropped to "descriptive only".
5. Tier D across all of Reddit is expected to fail. On the pod it is counted and sampled (1 in N) for the
   precision check, not kept in full. A frozen list of game and music subs is skipped on the pod and counted.
6. The matcher file is frozen by its sha256. No edit after the freeze; a later version is a dated addendum and
   applies only to windows not yet read.

## 5. Stage 1: keyword-triggered off-context replies

All Stage 1 measures are **single-account or single-reply** measures. They establish the behavior (RQ1, RQ2) and
feed type 1. None of them is evidence of coordination.

### Definitions

- **Sub classes, per target, frozen from W1-W5.** *Home*: the subs named in the leaked search string for that
  target plus any sub where the target's tier A-C mention rate is at least `r_home` per 1,000 comments.
  *Adjacent*: politics and streaming subs with a mention rate between `r_low` and `r_home`. *Out-of-place*: every
  other sub. `r_home` and `r_low` are set from the W1-W3 distribution of per-sub rates (the gap in that
  distribution, checked by reading the 30 subs nearest each cut).
- **New to sub.** The account has no post or comment in that sub in the 28 days before the reply.
- **Lateness.** `h_post` = hours from the post to the reply; `h_parent` = hours from the parent comment. When the
  post is not in the data, its time is estimated from its ID (Reddit IDs rise with time; the fit and its error are
  reported). **Dead-thread reply**: `h_post` at least 72 and no other comment in the thread in the 24 hours
  before. Both cuts are provisional; the frozen values come from the lateness distribution of ordinary replies
  **[dev-week]** (target: a cut ordinary replies pass under 2% of the time).
- **Off-context score.** `emb_ctx` from `scripts/context_mismatch/score.py`: the higher of the reply's cosine
  similarity to its parent and to the post, bge-small-en-v1.5, target names masked. **Off-context** = below the
  10th percentile of ordinary (non-keyword) replies in the same sub class. Replies under 8 words get no score.
  The score is used only if it separates hand-labelled on/off replies with AUC of at least 0.75 **[dev-week]**;
  otherwise it is reported but removed from every rule below.
- **Arrival.** A triggered reply (primary tiers) in an out-of-place sub by a new-to-sub account.
  **Hunting arrival** = an arrival that is also a dead-thread reply or off-context. This is a fixed AND rule.
  No model is fitted, because there are no labelled positives to fit one on.
- **Keyword-hunter (account-window).** At least 3 hunting arrivals in at least 3 different out-of-place subs in
  one 14-day window, for one target. The "3" is provisional and is set from W1-W3 so that under 0.1% of
  matched-volume mentioners qualify.
- **Home avoidance.** The share of the account's items in the window that are in the target's home subs. The
  leaked string predicts hunters sit at or near zero while naming the target often elsewhere.
- **Sweep.** At least 3 hunting arrivals in 3 different subs inside 6 hours by one account (the footprint of one
  search session worked through from the top).

### Query fingerprint (search replay): a core test

The leaked search strings came from lists of most-common keyword searches. They showed that hunting happens, not
who does it. A search string defines a set of items that can be rebuilt from the sitewide dumps at any time, so we
can ask of any account: **does its activity look like someone working through that search?**

- **Query.** Terms, excluded subs, and the date it was seen. Example: the string in section 1 (term `hasan`,
  four subs excluded).
- **Match set.** Every post and comment whose text contains the terms (whole word, any case) and whose sub is not
  excluded, with its creation time. Built twice, for posts and for comments, since we do not know which was
  searched. The match set uses the **raw keyword**, as the search would, so it includes the other Hasans and
  other meanings. Tiers are not applied here.
- **What cannot be rebuilt:** Reddit's ranking, its sort order, its word-stemming, its indexing delay, and which
  results a searcher scrolled to. Only the yes/no match set and the timing can be rebuilt. Every result from this
  test is stated with that limit.

Four measures per account-window, each against **all other accounts that mention the same target** (and against
matched-volume mentioners):

- **(a) Query fit.** Of the account's comments outside the excluded subs, the share that are **direct** replies to
  a match-set item (the item a search would return, not merely somewhere in the same thread). A weaker version,
  "share of its target-mentioning replies that are in threads with a match", is reported too, but it is nearly
  automatic (any thread about the target matches), so the direct-reply share of *all* activity is the one used.
- **(b) Exclusion signature.** The share of the account's target mentions that are in the excluded subs. Ordinary
  commenters make most of their mentions there, because that is where the target is discussed; a query-follower
  makes almost none. **Specificity check:** the same share is computed for placebo exclusion sets (other groups of
  four subs of similar size and target-mention volume). A real fingerprint is absent from the leaked set
  specifically, not just from big subs in general.
- **(c) Timing.** Delay from the match item's creation to the reply, and whether the delay depends on how alive
  the thread is. For a search sorted by new, delays are short and about the same in dead subs as in busy ones;
  ordinary commenters almost never reach a dead thread at all. Because the origin reply came about two weeks
  late, the prediction is written on **independence from thread activity**, with the delay distribution reported,
  not on speed alone.
- **(d) Wrong-person replies.** Replies that push claims about the target under a match-set item that is about
  someone or something else (tier X: another Hasan, the game). An ordinary reader has no reason to do this; a
  keyword-follower does it by accident. Expected to be rare but close to unambiguous. Counted per target and for
  placebo names.

**Query-fit rule (frozen from development):** an account-window fits query Q when it has at least 5 comments
outside Q's excluded subs and its values on (a) and (b) are both beyond the 99.9th percentile of the baseline
accounts, with (c) and (d) reported alongside. No fitted model.

**Partly known strings.** The predictions file lists every string used: verbatim text, source, date seen, how it
was found, and the windows it is applied to. **[keywords]** A string recovered verbatim with a source is
**confirmed** and can carry a primary prediction. A string that is reconstructed, second-hand or guessed is
**unconfirmed**: it is run and reported as exploratory only. For targets with no known string, a generic query
(the target's bare name, its home subs excluded) is run as exploratory. No string is added after the freeze
except by dated addendum, for windows not yet read.

**Limits.** This is a single-account measure. It says an account's activity is consistent with following a
search; it does not say who is behind the account, whether it is automated, or that it is coordinated. Several
accounts fitting the same query is not coordination either, unless the multi-account measures of Stage 2 also
hold. One thing to expect: accounts working from one shared queue may *avoid* answering the same item twice, so
their co-arrival rate can be **below** chance. The DCI is therefore read two-sided, and "many accounts fit one
query, with almost no overlap in the items they answer" is recorded as its own pattern (division of labour).
Accounts stay hashed throughout; the test describes account behavior, never the people behind accounts.

### Comparison groups

| Group | What it controls for |
|---|---|
| **Same-thread others**: other accounts replying in the same threads | the thread and the sub |
| **Same-sub mentioners**: accounts naming the same target in the same sub class without a hunting arrival | interest in the target |
| **Matched-volume mentioners**: accounts with the same number of target mentions in the window, matched 3:1 | how much they talk about the target |
| **Placebo targets**: the whole pipeline run on names nobody is thought to hunt | how often anyone turns up late in a strange sub to talk about *any* named person |
| **Other targets and the opposite direction** | whether the finding is general or one-sided |

The placebo comparison is the main protection against calling ordinary fan behavior a finding: people do search
for their favorite streamer's name. The claim is only ever "more than for a placebo name, and more than matched
commenters".

## 6. Stage 2: the claim index and coordination tests

### 6.1 Claim index

The index records **that a claim is repeated and by how many accounts, never whether it is true.**

Built on development data only (W1-W5 sitewide, W6 panel):
1. Take tier A-C mentions of a target, 12 or more words after cleaning (quotes, links and markup removed).
2. Embed and cluster with the settings of `scripts/tp_embed.py` at cosine 0.85 (the threshold chosen on Nov 2;
   at 0.80, 41% of clusters were a shared *topic*, not a shared claim).
3. For each target, the 40 largest clusters with at least 5 accounts and 2 subs are hand-labelled, **blind to
   sub, account and time**, as: a claim (written as one neutral sentence), a topic with no single claim (dropped),
   or a joke, quote or meme (dropped). Duplicates are merged.
4. Each claim gets: target, direction (**for** the target, **against**, or about the target with no lean), a
   broad type (conduct allegation, political position, hypocrisy, money, personal, other), and 5-10 exemplar
   comments.
5. **Symmetry check:** the index is reported as counts per target x direction. A target with fewer than 5 usable
   claims in either direction is flagged, and direction comparisons for that target are unscorable.
6. **Matching new comments to a claim:** cosine to the claim's exemplars above a per-claim cut, then checked on a
   blind hand sample of 50 matches per claim. A claim is **usable** if at least 80% are correct (asserting that
   claim, in that direction; a comment quoting the claim to rebut it is wrong). Unusable claims stay in the index
   and out of every test.

**Frozen index plus frozen procedure.** A frozen list cannot contain a claim that first appears in the test
period, and newly appearing claims are exactly what the emergence test is about. So two things are frozen: (a) the
index, for claim mixes and persistence; (b) the *procedure* of steps 1-3, which is run unchanged on each test
window to find **new claim clusters**, which are then labelled blind before any timing or account measure on them
is computed.

### 6.2 Stance toward the target

Stance is toward a named target (for, against, both, neither: the codes of `scripts/stance.py`), not general
sentiment. It is coded on blind sheets with the sub hidden, on samples: every hunter's triggered replies up to 20
per account, and an equal number from each comparison group. Two coders on 20%; stance-dependent results are
unscorable if kappa is under 0.6. Every stance result is shown for every target and both directions in one table
with the same cuts.

### 6.3 Multi-account measures (the only evidence for coordination)

Each is computed per target x direction x window, on hunting arrivals, and compared with a chance model.

- **Co-arrival.** Two accounts co-arrive when both make an arrival in the same thread, or in the same
  out-of-place sub within 24 hours of each other. Two strangers both turning up late in the same dead thread is
  rare by chance, which is what makes this informative at very low volume.
- **Diffuse coordination index (DCI).** Observed co-arrival pairs divided by the number expected by chance. Chance
  model: reshuffle which account made which arrival 1,000 times, keeping each account's number of arrivals, each
  thread's and sub's number of arrivals, the target and the day. Reported as the ratio with its 95% range and the
  share of shuffles at or above the observed count. This is the **diffuse-coordination measure**: it adds weak
  links across many small subs, where no single sub ever sees a spike.
- **Sweep synchrony.** Pairs of accounts whose sweeps start within 60 minutes of each other on 2 or more
  occasions, against the same shuffle.
- **Claim-mix similarity.** For accounts with at least 8 claim instances in a window: cosine between their claim
  count vectors (rare claims weighted up). "Near-identical" = above the 99th percentile of pairs of **home-sub
  regulars** with the same number of instances. Fans of the same streamer share talking points; the cut is set on
  them so that ordinary shared fandom does not count.
- **Templated phrasing.** Within one claim, similarity of wording (shared rare 4-word runs and character 5-gram
  overlap, names masked) between instances from different accounts; hunters against home-sub commenters making the
  same claim. Exact reuse is already known to be absent; this looks for looser templates. A null here does not
  rule out machine-written variation.
- **Synchronized emergence.** For a claim burst (index claim or new claim cluster): the number of out-of-place
  subs where the claim appears from new-to-sub accounts within 6 hours of its first appearance. Baseline: the same
  count for claims that start in home subs on news days.
- **Persistence.** Whether the same pairs or groups recur in a later window.

**Candidate group.** Accounts joined by co-arrival or sweep-synchrony links that each beat the shuffle at the 1%
level; a group needs at least 3 accounts.

### 6.4 Sorting activity into the four types (rules frozen before the test)

| Type | Rule |
|---|---|
| 2. Organic swarm | A burst of arrivals where at least 60% land in one thread, a link to that thread appears in a home sub, a panel sub (via `scripts/crosslinks.py`) or a logged chat in the 12 hours before, and the accounts do not recur as a group in another window. |
| 3. Organized campaign | A candidate group (3+ accounts) with links across at least 3 different threads in at least 2 subs, one direction for at least 80% of coded replies, **and** at least one of: near-identical claim mixes, sweep synchrony, recurrence in a second window. |
| 1. Lone keyword-hunter | A keyword-hunter account-window that is in no swarm and no candidate group. |
| 4. Automated or inauthentic | Not a separate bin. A secondary label on type 1 or 3 accounts (section 6.6). |
| Unsorted | Everything else; reported as a count. |

A link in chat is evidence of a swarm; a link plus an instruction to go and reply is a call to action and is
recorded as such, in aggregate. Discord and private channels are not visible to this study, so a campaign whose
call to action happened there will look like type 3 without one. That is stated in the results.

### 6.5 Origin test (chat and stream)

For each new claim cluster about Hasan or Destiny in a test window: was the claim circulating beforehand in
(a) Hasan's stream transcript, (b) Hasan's Twitch chat, (c) DGG chat (the live log from Nov 3; the older chat
archive in the dgg-chat-site project where it covers the dates)? "Circulating" = at least `k` matching messages
from at least `k` chatters in the 7 days before the first Reddit appearance, with the match checked by hand on a
sample. `k` is set in development.

**Read one way only.** A claim seen in a community's chat or stream first looks organic. A claim **not** seen
there proves nothing: it may come from X, YouTube, Kick, Discord, another streamer, or a news story. Absence is
reported as "no origin seen in the sources we have", never as suspicious on its own. It counts only as a
supporting sign next to multi-account structure. Targets with no chat source are unscorable on this test, and the
table says so, so that the asymmetry in our sources cannot pass for an asymmetry in behavior. Chat is compared
with Reddit at the level of claims and dates only; **no chat account is ever linked to a Reddit account.**

### 6.6 Secondary: automation and inauthenticity (RQ7)

Computed only for accounts already sorted into type 1 or 3, against matched-volume mentioners:
- timing: burstiness of gaps between items, share of the 24 hours of the day with activity, spread of reply delays;
- the `ai_style` / `ai_lite` screen rules and the frozen v7.1 score (described, not used to select anyone);
- **Bot Bouncer outcome, deferred:** the share later listed as banned. Read only through `Guard` in
  `scripts/weekly_botcheck/wbc.py` (section 10).

### 6.7 Comparison with the brigade alarm (RQ8)

`scripts/brigade_alarm` flags hours when one panel sub gets far more outsider comments than its baseline. By
construction it cannot see (a) anything outside the 18 panel subs, or (b) a few replies a day spread over many
subs. For each test window, in panel subs only:
- the share of hunting arrivals, and of type 3 group comments, that fall in an alarm hour of that sub, against the
  share of all comments that do;
- the share of alarm hours that contain any type 2 swarm or type 3 group activity.

Expected form: the alarm overlaps with swarms (type 2) and barely with hunters and diffuse groups (types 1 and 3);
the DCI finds structure where the alarm is silent. The alarm's own Bot Bouncer step is skipped or run through
`Guard`.

## 7. What is frozen, and what must be committed before any test data is read

Committed together, in the public repo, before any file or record dated Nov 17 or later is opened for this study:
1. `docs/keyword-hunt-predictions.md` (design, definitions, predictions, scoring rules) and its spec file.
2. The keyword matcher, sub-class lists per target, placebo targets and utility-bot list, each by sha256; the
   list of search strings with source, date and confirmed/unconfirmed status, and the placebo exclusion sets.
3. Every cut: lateness, off-context, hunter threshold, `r_home`/`r_low`, claim-match cuts, the 99th-percentile
   claim-mix cut, the shuffle recipe and its seed, the type rules of 6.4.
4. The claim index: a **public** version (claim ID, target, direction, broad type, counts) and the sha256 of the
   **private** version (wording and exemplars, kept in the private data folder; see section 10).
5. Tier precision tables and the dev numbers each prediction range came from.
6. The scoring code, and the lock that refuses test-period records until items 1-5 are committed clean. The run
   records the commit and file hashes, as the weekly check does.
7. The sha256 of each sealed test file (Nov 17-30 partitions), so it can be shown they were not changed.

After the freeze: no edits. Changes are dated addenda and apply only to windows not yet read. T1 and T2 are scored
against the predictions as they stood when each run started.

## 8. Predictions to be written

Forms only. Each range is set from the named development number: the centre from W1-W6, the width from the spread
across those windows and from the rehearsal miss, whichever is wider. **P** marks the seven primary predictions;
the rest are secondary. Each is scored separately for T1, T2a and T2b.

**Behavior (Stage 1)**

| # | Form | Range set from |
|---|---|---|
| K1 | Precision of tiers A, B, C in the test, on a blind sample of 100 per cell, stays within the dev interval for that cell. | tier precision tables, all three strata |
| K2 | Hunting arrivals per 100,000 triggered replies in out-of-place subs is between a and b, per primary target. | W1-W6 rates |
| **K3 P** | Hunter account-windows per 100,000 mentioning accounts is at least r times the placebo-target rate, for each primary target. | W1-W5 target and placebo rates |
| K4 | Among arrivals, the off-context share is at least r times that of same-thread others. (Unscorable if the score failed its AUC bar.) | **[dev-week]** score separation; W1-W5 ratio |
| K5 | The top 1% of arriving accounts supply x-y% of hunting arrivals. | W1-W5 concentration |
| **K6 P** | x-y% of hunters have zero items in the target's home subs in the window, against u-v% of matched-volume mentioners. | W1-W5 home-avoidance in both groups |
| **K7 P** | Blind read of up to 60 hunters and 60 matched-volume mentioners, mixed and unmarked: "replies ignore the thread and push claims about the target" is judged true for at least p% of hunters and at most q% of the others. Two readers. | rehearsal read of 30 + 30 in W4-W5 |
| **Q1 P** | For each confirmed string: x-y per 100,000 mentioning accounts meet the query-fit rule, at least r times the rate under placebo exclusion sets and for placebo names. | W1-W5 fit rates, real and placebo sets |
| Q2 | Exclusion signature: hunters make x-y% of their target mentions in the excluded subs, against u-v% for all other mentioning accounts. | W1-W5 |
| Q3 | Timing: for query-fit accounts, the reply rate to match items in dead threads is at least r times the baseline's, and their median delay differs between dead and busy threads by less than d hours. | W1-W5 |
| Q4 | Wrong-person replies: between m and n per window for primary targets; at most z for placebo names. | W1-W5 |
| Q5 | x-y% of hunters (section 5 rule) also meet the query-fit rule, and x-y% of query-fit accounts are hunters. (Shows whether the two definitions find the same accounts.) | W1-W5 overlap |
| K8 | x-y% of dev-period hunters are hunters again in the test window. | W1-W3 to W4-W5 recurrence |

**Coordination (Stage 2)**

| # | Form | Range set from |
|---|---|---|
| **C1 P** | The DCI for hunting arrivals, pooled over primary targets, is between a and b; the same index for placebo targets and for matched-volume mentioners is between c and d (expected near 1). | W1-W5 DCI in all three groups |
| **C2 P** | Between m and n candidate groups of 3+ accounts meet the type 3 rule per window; the placebo pipeline yields at most z. | W1-W5 counts |
| C3 | Share of hunter account-windows by type: lone x-y%, in a swarm x-y%, in a type 3 group x-y%, unsorted x-y%. | W1-W5 split |
| C4 | Claim-mix: the number of hunter pairs above the home-regular 99th-percentile cut is r1-r2 times the number expected from home-sub regulars. | W1-W5 |
| C5 | Templating: within-claim wording similarity among hunters differs from home-sub commenters by between a and b. (A value near zero is a legitimate prediction here.) | W1-W5 |
| C6 | Synchronized emergence: at most n claim bursts per window reach 3+ out-of-place subs from new-to-sub accounts within 6 hours. | W1-W5 (prior: 0 of 1,916 clusters reached 3 subs within an hour in the Nov 2 run, so this is expected to be rare or zero) |
| C7 | Index coverage: x-y% of eligible mentions in the test match a usable index claim (measures how fast the index goes stale). | coverage of a W1-W3 index on W4-W5 |
| C8 | Origin: x-y% of new claim clusters about Hasan or Destiny with 20+ Reddit instances were circulating in a logged chat or stream first. Among bursts that involve a type 3 group the share is lower by at least d points. | W6 only (DGG live log starts Nov 3); likely low confidence |

**Symmetry, the alarm, automation**

| # | Form | Range set from |
|---|---|---|
| **S1 P** | For each primary target, the "against" share of hunters' coded replies is between a and b. Written as a two-sided range for each target; all four cells (2 targets x 2 directions) are reported with counts, whichever way they fall. | W1-W5 stance split |
| S2 | Stance coding agreement: kappa at least 0.6. | rehearsal double-coding |
| B1 | In panel subs, x-y% of hunting arrivals fall in a brigade-alarm hour (expected close to the share of all comments that do), and x-y% of type 2 swarm comments do (expected well above). | W4-W6 panel weeks, alarm rerun |
| A1 | v7.1 flags x-y% of hunters at the strict line (expected low; the model was not built for this). | W1-W5 |
| A2 | Timing: hunters' median share of active hours and burstiness lie in [a, b], against matched mentioners in [c, d]. | W1-W5 |
| A3 (deferred) | x-y% of hunters, and of type 3 group members, have a Bot Bouncer "banned" listing within 60 days, against matched mentioners. Scored only after the locks open. | weekly-check base rates; low confidence |

With seven primary predictions, the headline count is "N of 7 primary hit". Secondary ones are listed in full and
never promoted afterwards. Where a p-value is used (the shuffles), the primary set is corrected with Holm's method.

## 9. Scoring rules, unscorable rules, minimum sizes

- Range ends count as inside. Rates are counts divided, with 95% Wilson intervals. Shuffle results give the
  observed value, the shuffle mean and the 95% shuffle range.
- **Minimum sizes.** A rate needs at least 30 units in its group, and a comparison needs 30 in each group. Tier
  precision: 100 per cell (50 for A). A claim needs 20 instances from 10 accounts in a window to enter a test.
  Claim-mix needs 8 instances per account and at least 20 such accounts. Query fit needs 5 comments outside the
  excluded subs per account, and a confirmed string for a primary verdict (Q1 is unscorable with none). DCI needs at least 50 arrivals from at
  least 20 accounts for that target and window, otherwise targets are pooled; if still short, unscorable. Type
  shares need at least 30 hunter account-windows. The blind read needs at least 20 hunters. A1-A3 need 20 accounts.
- **Unscorable**, not missed, when: a minimum size is not met; the tier cell is not primary; the off-context
  score failed its bar (K4); kappa is under 0.6 (S1, and the direction rule in type 3 falls back to "not
  assessed"); a completeness check fails for more than 5% of the window's hours; chat coverage for the window has
  a gap of more than 20% of stream hours (C8); a Bot Bouncer lock is closed (A3: deferred).
- Two-part predictions: both hit = hit, one = partial, none = miss; an unscorable part is set aside.
- Short test windows will make several of these unscorable in T1. That is expected and will be shown, not hidden.
  T2a and T2b may be pooled for a prediction only where the predictions file says so in advance.
- A verdict, once written, is never changed.

## 10. Privacy and safety rules

- Reddit usernames are hashed with `C.H` in `scripts/repull_run/common.py`. The salt is never printed, logged
  or copied. Files holding names or comment text stay in the private data folder and are never committed.
- **No per-account labels are published.** Public output is aggregate: counts, rates, intervals, type shares,
  per target x direction. The public wording is "coordinated behavior" and "keyword-hunting", in aggregate. No
  individual, and no account that may be a real person, is called a bad actor, a brigader or a bot. The existing
  exception stands unchanged: an account may be named only once Bot Bouncer has banned it, under the rules already
  in force.
- Example comments in public files are paraphrased or left out; none is quoted in a form that can be searched.
- **Claims about real people.** The index records repetition, not truth. Claims that are serious allegations
  (crime, sexual misconduct, anything similar) appear in public only as a type and a count ("conduct allegation,
  claim H-07"), never with their wording. The wording stays in the private index. Nothing in this study repeats
  such a claim in a public file, and this draft does not either.
- **Symmetry is a safety rule too.** Every table shows all targets and both directions. The person running this
  study belongs to one of the communities involved; blind sheets, the placebo pipeline and fixed symmetric cuts
  are there so the result cannot be steered, and so it cannot fairly be read as partisan.
- Chat accounts are never linked to Reddit accounts or to real identities. Chat is used as dated claim counts only.
- **Bot Bouncer locks.** Listings dated Nov 3, 2026 or later stay unread until forward test 1 is scored on Dec 1
  and its results file is committed. Listings of Dec 1-31 stay locked until forward test 2 is scored (Jan 1,
  2027) and its results file is committed. This study opens no Bot Bouncer file itself: every read goes through
  `wbc.Guard`, which also drops the second test's drawn accounts' listings until Mar 1, 2027.
- **No interference with the second forward test.** No account found by this study is sent to the review queue or
  reported anywhere before Jan 1, 2027 if it is in that test's drawn list, and nothing published joins membership
  in the draw with any finding here.
- No Reddit API, no posting, no bait posts made by this project, no contact with accounts. Arctic Shift only.

## 11. Threats and confounds

| Threat | How it is handled |
|---|---|
| **Keyword ambiguity** | Tiers with measured precision in three strata; primary cells only; tier D and exclusions counted; game and music subs skipped on the pod and counted. |
| **Fans search too** (an eager human looks the same in one reply) | Placebo targets; matched-volume comparison; the hunter threshold needs repetition across subs; and the study's claim is about behavior, not about being a bot. |
| **Banned from the home sub** (an ordinary critic who cannot post at home looks "home-avoidant") | Home avoidance is one input, never a rule alone; the comparison group is matched on mention volume; the blind read (K7) checks what the replies look like. |
| **Sarcasm and quotes** | Quoted lines are stripped before matching; a claim quoted to rebut it counts as a wrong match; stance is hand-coded blind, with a kappa bar. |
| **LSF and drama-sub culture** (short, ironic, low-similarity replies are normal there) | Those subs are home or adjacent, not out-of-place; off-context cuts are set per sub class; replies under 8 words get no score. |
| **News shocks** | News days are defined mechanically (a target's home-sub mention volume above the 95th percentile of dev days) and results are split by them; the Oct 20-26 week is in the rehearsal as the organic baseline; swarms are a named type, not a finding of foul play. |
| **Shared fandom looks like coordination** | Claim-mix cut set on home-sub regulars; DCI compared with a shuffle that keeps volumes and days; type 3 needs links across threads and subs plus a second sign. |
| **Arctic Shift ingest gaps** | Per-hour completeness check per month; the Oct pilot matched the API pulls 100%; windows with gaps are unscorable for the affected measures. |
| **Deleted and removed content** | Dumps hold a comment as it was shortly after posting: later deletions are still there, comments removed at once are not. Hunting replies removed by sub filters are therefore under-counted, so prevalence is a floor. Removed parents get no off-context score. Dump scores (votes) are not used. |
| **Missing parents** (a late reply's post is in an earlier month) | Aug as look-back; post time estimated from the ID when the post is absent. |
| **Partisan framing** | Symmetric cuts, all cells shown, direction prediction two-sided, blind coding, placebo. |
| **Multiple comparisons** | Seven named primary predictions, Holm correction, everything else labelled secondary. |
| **No ground truth** | The blind read (K7) is the only direct check of what the rule finds; the study reports rates against comparison groups, not "bots found". |
| **Selection on one known case** | The origin case shaped the definitions; it and its echo are excluded from scoring. |
| **Sources we cannot see** (Discord, X, private chats) | Origin test read one way only; type 3 without a visible call to action is stated as such. |
| **Index goes stale** | C7 measures it; the frozen procedure finds new clusters each window. |
| **Low counts** | Likely the biggest practical risk: in a 14-day window there may be only a handful of hunters. Minimum sizes and unscorable rules are fixed in advance; T2a and T2b add data. |

## 12. Critical review: where the approved approach is weak

1. **The panel cannot see the phenomenon.** The origin case happened in a dead sub outside the 18. The panel subs
   are mostly places where these streamers are normal topics, and the leaked search string *excludes* four of
   them. Stage 1 on panel and broad pulls can only measure the edges (politics and news subs). **The sitewide
   dumps are not an extra; without them this study mostly measures the wrong places.** Recommended: treat the dump
   filter as part of the core design and decide the spend first.
2. **"Synchronized emergence within hours" fits the phenomenon badly.** A hunter who replies two weeks late is not
   synchronized with anything, and the Nov 2 run found no claim reaching 3 subs within an hour in 1,916 clusters.
   If this were the main coordination test it would very likely come back empty and read as "no coordination".
   Better: keep it as a secondary measure (C6) and make **co-arrival and the DCI** the main test, because they
   measure what search-driven accounts actually share: the same threads, the same sweeps.
3. **A frozen claim index cannot contain new claims.** Handled by freezing the procedure as well (6.1). Without
   this the emergence and origin tests would have nothing to work on.
4. **Clusters are topics more often than claims.** The project's own result (41% topic clusters at 0.80). The index
   therefore needs hand labels and a per-claim precision check; an index built from raw clusters would mislead.
5. **The chat-origin test is weaker than it sounds.** Two chats are a small part of where claims come from;
   absence shows nothing; chat lines are short and hard to match; DGG live data starts Nov 3; and only two targets
   have a chat. Kept, but one-directional and secondary, with the stream transcript added as a stronger origin.
   It should not carry a headline.
6. **"Near-identical claim mixes" is the easiest measure to over-read.** People in one community share talking
   points. It is only meaningful against home-sub regulars with the same volume, and with enough instances per
   account. Expect few accounts to reach 8 instances in 14 days; this may be unscorable.
7. **Off-context by embedding similarity is a blunt tool.** It depends on **[dev-week]**. If its AUC is under the
   bar, the design still stands on structure (out-of-place sub, new to sub, dead thread), which needs no reading
   of meaning. That fallback is deliberate.
8. **Requiring the reply to name the target would miss hunters** who answer without repeating the name. The unit
   is widened to any reply to a trigger item.
9. **There is no positive class, so nothing here is a detector yet.** The honest outputs are rates against
   comparison groups and a blind read. A detector with a stated error rate would need labelled cases. The closest
   thing to ground truth in the data is a *natural* bait: a reply to a target mention in a thread dead for days,
   in a sub with almost no traffic, by an account that has never been there. Nobody reaches that by browsing. The
   count of such replies, per target and placebo, may be the cleanest single number in the study and is worth
   reporting on its own.
10. **The query fingerprint is strong on exclusion and weak on fit.** Any thread about the target matches the
    keyword, so "replies land on matching items" is close to automatic. The test only bites when it uses direct
    replies as a share of all activity, the exclusion signature with placebo exclusion sets, and wrong-person
    replies. It also rests on strings whose wording, dates and users are only partly known, and on a search
    ranking that cannot be rebuilt. People banned from the excluded subs will show the exclusion signature too.
    It is a good core test of "follows a search"; it is not a test of who or why.
11. **Fourteen-day test windows are short.** T1 may leave many predictions unscorable. T2 (December) is the real
    test; T1 is closer to a first look.

## 13. Compute and cost

**No spend happens without the owner's priced go-ahead.** Rate: Runpod cpu3g at $0.04 per vCPU-hour; an 8-vCPU
pod is $0.32 per hour (the Oct pilot's shape).

**On the server (no cost), one sub or one day at a time, 3 threads, small memory:**
- panel and broad extraction and scoring (the `scripts/context_mismatch/` pipeline);
- everything after the pod: tier assignment, sub classes, arrivals, embeddings of the kept items, clustering,
  shuffles, chat and transcript matching, scoring.
- Every job runs as a scheduled task under the job watchdog with a time budget, a status file, a half-run log and
  a line in the jobs record, and needs no Claude session to keep going. Embedding throughput is taken from the
  feasibility pass log before any long run is scheduled.

**On a Runpod CPU pod (paid), one month per run:**
- Pass 1 over the comments file: keep comments that match the broad keyword set (cheap byte test first, then the
  matcher); record trigger IDs, thread IDs and authors; count tier D and skipped subs and keep a 1-in-N sample.
- Also in pass 1, for each listed search string: an ID-only row (ID, sub, time, tier) for every raw match outside
  the excluded subs. This is the match set; no text is kept for it.
- Pass 2: for match-set items, a row without text (author, time, sub) for every direct reply. Keep the triggers'
  parents and direct replies, all comments of trigger threads (capped per thread), and
  every item in the month by authors of arrivals in out-of-place subs (for "new to sub", home avoidance, timing).
- The same two passes over the smaller posts file. Output partitioned by day, hashed list of sha256 written.
- Built on `dump_filter.py` and the fixed download script from the Oct pilot (80 GB disk limit: one file at a time).

| Run | Estimate | Ceiling (pod stops itself) |
|---|---|---|
| One month (download, 2 passes each file; pilot was 1.5 h for one pass) | about 3 h = **$0.96** | 5 h = **$1.60** |
| Sep alone, first (measures real hit volume and speed) | $0.96 | $1.60 |
| Aug + Oct | $1.92 | $3.20 |
| Nov (early Dec) | $0.96 | $1.60 |
| Dec (early Jan) | $0.96 | $1.60 |
| **Whole study, 5 months** | **about $4.80** | **$8.00** |

No paid model API is in this plan. Hand labels and blind coding are done by the owner and by Claude sessions on
the existing subscription. Estimated owner time: about 3-4 hours for the 20% second-coding and the index review,
and 1-2 hours for the blind read per test.

## 14. Order of work and owner decision points

1. **Now.** Owner reads this draft. **Decision 1:** agree to the behavior-first framing, the four types, the
   split in section 3 and the seven primary predictions, or change them.
2. Fold in the feasibility results and the keyword list when they arrive. **Decision 2:** the target list, which
   targets are primary, the placebo names, and which search strings count as confirmed.
3. **Decision 3 (spend):** Sep dump, $0.96 estimated, $1.60 ceiling. Without it the study is panel-only and
   section 12 item 1 applies.
4. Sep on the server: sitewide tier precision (hand check), sub classes, lateness and off-context cuts, first
   count of hunters and of natural-bait replies, placebo run.
5. **Decision 4 (spend):** Aug and Oct, $1.92 estimated, $3.20 ceiling. Go only if step 4 shows enough volume.
6. Provisional freeze of Stage 1 and the multi-account measures on W1-W3 (a private note with a hash, not a public
   prediction). Score the rehearsal on W4-W5. Write down what missed and the one revision.
7. Build and hand-label the claim index on W1-W5 (+W6 panel). **Decision 5:** owner reviews the private index
   and approves the public version's wording.
8. Write `keyword-hunt-predictions.md` with numbers. **Decision 6:** owner signs off on the ranges. Commit
   everything in section 7. Only then is test data opened.
9. **Test 1.** Panel and broad weeks Nov 17 and Nov 24 from the server; **Decision 7 (spend):** Nov dump, $0.96 /
   $1.60. Score, blind read, results file.
10. **Test 2.** December weeks as they are pulled; **Decision 8 (spend):** Dec dump in early January, $0.96 /
    $1.60. Score T2a and T2b.
11. Deferred parts once the locks open: Bot Bouncer outcome (A3) after Jan 1, 2027 and the committed forward-test
    results.
12. **Decision 9:** what is published. Aggregates only, wording as in section 10.

## 15. Open questions for the owner

- Should the widened unit (any reply to a trigger, not only replies that name the target) be primary? It is
  the better definition and costs more pod output.
- Are type 2 swarms "foul play" for reporting purposes, or only types 3 and 4? This draft treats swarms as
  organic and reports them separately.
- May the natural-bait count (section 12, item 9) be a headline number?
- Is a sixth dump month (July, as look-back so Aug can be a dev window) worth about $1?

## Owner decisions (Nov 30, 2026)

1. Framing, the four types, the dev/test split and the seven primary predictions: **approved**.
2. Spend: September dump first, about $0.96 (ceiling $1.60): **approved**.
3. Spend: August + October (about $1.92, ceiling $3.20), if September shows enough volume: **approved as a contingency**.
4. Targets, placebo names and confirmed search strings: **approved (Nov 30)** as proposed after the keyword file: primary targets Hasan Piker and Destiny; secondary Ethan Klein/h3h3, David Pakman, Professor Dave, Asmongold; exploratory Hutch, Lonerbox (owner leads, unconfirmed). Placebo names: Ludwig, xQc, Pokimane, Atrioc. Search string S1 (`hasan -subreddit:destiny -subreddit:asmongold -subreddit:livestreamfail -subreddit:h3h3productions`) is confirmed and may carry a primary prediction; S2 (the inverse) is exploratory only. The replay window starts in June 2026 (June month, about $1, included) so the July publicity is a before/after.
5. Open questions:
   - (a) Widened reply unit as primary: explained to the owner; decision pending.
   - (b) Swarms: **marked as their own type (type 2) in every table, and counted the same as the other coordinated types in reporting.**
   - (c) The "natural bait" count may be a headline number: **yes**.
   - (d) July look-back month (about $1): **approved**.

## Addendum, Nov 30 2026: three methods approved by the owner

Owner's question: stronger evidence than "who mentions the name", in the same vein of posting trends. The common
idea: a fan follows a **topic**, a search follows a **string of letters**. The three methods below test what the
literal string causes, find targets nobody listed, and create ground truth. They join the design; their numeric
ranges are set from development data like everything else, and they are frozen with the rest.

### M1. The literal-string contrast (search-visible vs search-invisible mentions)
- **Idea.** Reddit search matches the exact token. The same person, discussed in the same kind of thread, is
  visible to a keyword search or not depending only on spelling. Fans reach both; searchers reach only the visible.
- **Arms.** Visible: the bare token S1 searches for (`hasan`), including threads about *other* people with that
  name (the wrong-person arm Q4 already defines). Invisible: misspellings and the dodge spellings communities adopted
  to avoid the search (list in the private keyword file; the switch began on a known date, Jul 20 2026). Whether
  Reddit search tokenises compound handles (e.g. the streamer's handle) is checked by hand once and recorded before
  any data is read; ambiguous forms are left out of both arms.
- **Measure.** Outsider arrivals (accounts new to the sub, as defined in Stage 1) per thread, visible vs invisible,
  matched on sub, thread age, score and comment count. The difference estimates the search channel.
- **Extras.** A before/after around the Jul 20 dodge-spelling switch; the same contrast for the other targets.
- **Confounds.** Dodge spellings are used by one side, so their threads differ in tone: match on stance where
  coded, and report the wrong-person arm (no tone difference) as the cleanest single comparison.
- **Data.** Already in the dump filter (broad matching keeps every spelling with its pattern tag). Free.

### M2. Magnet words (data-driven target discovery and a leakage map)
- **Idea.** Instead of choosing keywords, score every token by how strongly its presence in a thread draws
  accounts from distant communities, relative to other threads in the same sub. High scorers are targets,
  including ones nobody listed; the communities they draw from map leakage between subs.
- **Definitions (to be fixed on development data).** An account's home community = the sub where it has the most
  items in the look-back window. Pull of token w in sub s = (outsider share in threads of s whose title or body
  contains w) minus (outsider share in other threads of s of similar size and age), pooled across subs with a
  minimum count. Placebo tokens (the control names, common words, random names of similar frequency) give the null
  distribution. Report the top tokens, and for each the home communities it draws from (a directed flow map).
- **Data needed (new filter output, remaining months).** For every comment sitewide: thread id, sub, time, author
  id (author_fullname; never the name in outputs) — no text. Plus every post's title and body tokens (posts file).
  Size and run time are unmeasured: the first month's run measures them before the rest is committed. Cost is
  priced and approved before that run.
- **Confounds.** Big events pull outsiders everywhere (match on date), and r/all exposure (control on score).

### M3. Tripwire subs (controlled bait; the only ground truth)
- **Idea.** A randomized version of Destiny's bait. The owner creates a few new, empty subs with no organic
  traffic, so any arrival came by search or a shared link. Baits vary one factor at a time:
  the token (real name / dodge spelling / control name / wrong-person mention), the stance (for / against / neutral),
  and the posting time. One name per post, so the trigger is identifiable.
- **Measure.** Arrivals per bait and arm; delay to first reply (reveals polling intervals); whether replies match
  the bait's stance (does the account read the post or only the name); account features of arrivals.
- **Rules.** The owner posts by hand. Before any post: check Reddit's rules on creating subs and on test posts, keep
  baits truthful (no false claims about real people; neutral or quoted wording only), do not reply to, report,
  contact or profile arriving accounts beyond the measures above, and never publish their names. Results are
  aggregate only. The design (arms, counts, duration) is frozen before the first post.
- **Data.** Collected through Arctic Shift for the tripwire subs (sub-limited search is allowed), plus the owner's
  own view of the subs for anything not yet indexed.

### Order
M1 runs first, on the September dump, at no extra cost. M2's filter output is added to the remaining months after
its cost is measured and approved. M3 is designed in detail and frozen before the owner posts anything.
