# Keyword-hunting and coordinated claim-pushing: study design (DRAFT, revision 2)

Drafted Nov 30, 2026; revised the same day to fold in the feasibility pass, the keyword list, two research reviews
and the news that Reddit is closing its public Data API. **This is a design draft. Nothing here is frozen, no
prediction has been written, and nothing is committed.** The frozen version will be
`docs/keyword-hunt-predictions.md` plus a spec file the scorer reads; results will go in
`docs/keyword-hunt-results.md`, misses included. The first draft is kept next to this file as
`keyword-bot-study-design.v1.md`.

**Revised again on Nov 30 (late).** Seventeen changes from the literature review were approved by the owner and
applied to this file. They are listed in the change log in section 22. The proposals, with the arithmetic behind them,
are in `docs/drafts/keyword-bot-study-design-changes-proposed.md`. The owner to-dos that follow from them are in
section 23. The text as it stood before these changes is kept next to this file as `keyword-bot-study-design.v2.md`.

Inputs folded in (numbers are quoted here; the files hold the detail):
- `docs/drafts/context-mismatch-dev-week.md`: the feasibility pass on the Nov 10-16 week. Code:
  `scripts/context_mismatch/`.
- Private repo, `docs/drafts/bot-target-keywords.md`: the sourced keyword list and the recovered search strings.
  It quotes allegations about named people word for word, so this public draft uses target names and generic
  claim labels only and points there for wording.
- Private repo, `docs/drafts/coordination-leads-research.md`: published methods, ranked indicators, and a review
  of methods M1 to M3.
- Private repo, `docs/drafts/osint-data-sources-research.md`: data sources, the API closure, and how
  professionals word conclusions.
- Private repo, `docs/drafts/coordination-literature-review.md`: the literature review (2018 to 2026) with read levels
  for every source, the statistical repairs, and corrections to earlier citations.

Numbers that can only come from the sitewide development months are still marked **[dev]**.

**Names (owner, Dec 2 2026).** Each method has a name, used in reports and conversation. The technical label stays
in the section headings and in the code. Names change nothing about any method.

| Name | Technical label | Section |
|---|---|---|
| **Passport** | the first-seen index (account x sub x day from the full monthly dumps); an account is an outsider when it has no "stamp" for the sub in the 28 days before | 7.1, 9.6 |
| **Lamp** | M1b, the search contrast (visible against invisible spellings); the primary | 8.2 |
| **Misprint** | NE2, regular commenters as the control for M1b | 9.5 |
| **Tripwire** | the brigade alarm: hourly outsider spikes per sub (`docs/brigade-alarm-*`) | 11.3 |
| **Pitcher-Plant** | M3, our own bait subs. Passive like the plant: nothing is promoted and nobody is engaged, so whatever arrives came looking on its own; and like the plant, it catches more than one kind of visitor (crude bots, people searching keywords). Was "tripwire subs" | 12 |
| **Fault Line** | wave attribution. Its terms: *epicentre* = the trigger a wave is attributed to (link, stream mention, search-like roaming); *landfall* = the thread the wave hits; *untraced epicentre* = no visible trigger | 9.6 |

## 1. What is being studied

**The behavior, not the account type.** The primary outcome is a behavior: accounts that find mentions of certain
streamers by keyword, in subreddits that have nothing to do with them, and reply with claims about that streamer
that ignore what the thread is about; and groups of accounts that push the same claims in a coordinated way.
Coordinated pushing by real people counts as foul play for this study just as automation would.

The origin case: a bait post naming two streamers, placed in a dead subreddit on Nov 9, 2026, drew a reply about
16 days later that defended one streamer and repeated serious allegations about another, with no connection to
the post (reported on r/LivestreamFail, Nov 28, 2026). Since July 2026, Reddit's search box has been suggesting a
ready-made query, `hasan -subreddit:destiny -subreddit:asmongold -subreddit:livestreamfail
-subreddit:h3h3productions` (string S1, section 6.3): the name everywhere *except* four subs that are hostile to
that streamer.

Already known (Nov 30): an exact-text search over 2.62M items in 22 subs, Nov 3-29, found no copy-paste reuse
(which 22 subs is not recorded in any document; the Nov 10-16 feasibility week covers 21: the 18 panel subs plus
news, politics and worldnews).
One other account made the same claim in different words (Nov 5). So this is not a copy-paste operation, and
text-matching alone will not find it. "v7.1" names two things in this project: the account-age rule tier
(`docs/bot-calibration-study.md`) and the re-pull gradient-boosting model trained on Bot Bouncer bans, which is
driven by change signals such as new-subreddit share and solicitation (`docs/repull-results.md`). In this design
"v7.1" means the model. Neither is built for this; the model is used here only as a description.

### 1.1 The most this study can claim

**Claim ceiling.** From public data the strongest statement this study can make is: *search-driven, standing,
targeted inflow beyond what fans produce.* It never says "paid" and never says "automated" on the strength of
public data. Who ran a search, whether anyone was paid, and whether two accounts are one person cannot be seen in
what we have. Only the controlled bait (M3, section 12) or action by the platform can speak to automation.

**Every finding carries a claim label.** Each result line in the results file says which of four claims it makes:

| Claim | Meaning | What this study can support |
|---|---|---|
| Automated | a program is posting | Not from public data. M3 arrivals and platform listings only, and then as "consistent with". |
| Coordinated | accounts act in concert beyond chance | Yes, with the three-kinds rule (section 10.4). |
| Inauthentic | accounts are not what they appear to be | Weakly: cohort signals (section 11.1), as "signs consistent with". |
| Attributed | who is behind it | Never. |

Most findings here are labelled **search-driven** (a channel exists) or **coordinated**. A finding that fits none
of the four is labelled "behavior only".

**Fixed wording for confidence.** Every conclusion uses one likelihood phrase with its number band, and one
confidence level. No other hedging words are used.

| Likelihood phrase | Band |
|---|---|
| almost no chance | 1-5% |
| very unlikely | 5-20% |
| unlikely | 20-45% |
| roughly even | 45-55% |
| likely | 55-80% |
| very likely | 80-95% |
| almost certain | 95-99% |

| Confidence | Rule |
|---|---|
| high | a primary prediction, hit in two test windows, with its placebo and comparison groups |
| moderate | a primary prediction hit in one test window, or a secondary prediction hit in two |
| low | anything exploratory, development-period, or resting on one kind of evidence |

(The bands are the US intelligence-community standard as reproduced in secondary sources; the primary document
was not read in full.) Many findings will be "low to moderate confidence". That is normal in this field.

**Base rates go with every number.** Any rate for flagged accounts is printed next to the same rate for the
placebo names and the matched comparison group, and any count of flagged accounts is printed next to the count the
placebo pipeline flags. No "N accounts found" is published without them. There are no labelled positives, so no
detector accuracy is claimed anywhere.
Every count is also printed with the number of distinct accounts and distinct threads behind it, and the share that
came from the single most active account (section 16).

### 1.2 The four types the design must tell apart

| Type | What it is | What separates it |
|---|---|---|
| 1. Lone keyword-hunter | One account that searches for a name and replies everywhere. Obsessive, not coordinated. | Single-account measures high; **no** multi-account structure. |
| 2. Swarm | A link is shared (a home sub, a stream, chat) and many people pile into one thread. | Many accounts, one thread, a visible link before the burst (section 9.2), accounts with a normal home-sub history, mixed wording, gone the next window. |
| 3. Organized campaign | Several accounts, same targets and direction, similar claim mixes, recurring. | Multi-account structure across **many** threads and subs, above the chance rate, with three independent kinds of evidence (section 10.4). |
| 4. Automated or inauthentic accounts | Accounts that are not what they appear to be. | **Cannot be assigned from public data** (section 1.1). Reported only as aggregate "signs consistent with" on type 1 or 3 accounts. |

**Rule: a single-account measure is never read as coordination.** Only measures defined on two or more accounts
(section 10) can support "coordinated". A lone hunter with no partners is type 1, however extreme.

**Swarms in reporting (owner decision).** Swarms are their own type in every table, and are counted with the
coordinated types in totals. For a swarm "coordinated" means "acted together after a shared, visible trigger". A
swarm row never implies inauthentic or automated accounts, and tables show the type 2 and type 3 counts
separately next to any combined total.

### 1.3 Research questions

- **RQ1 (behavior exists).** Do accounts make keyword-triggered replies in subs where the target is rarely
  mentioned, at a rate above (a) other people in the same threads and subs, and (b) placebo names?
- **RQ2 (who and how much).** How concentrated is it: how many accounts, how many subs, how late, how off-context?
- **RQ3 (the search channel).** Does part of the inflow follow the literal **string** and not the topic (M1)?
  Does an account's activity fit a known search string?
- **RQ4 (routes).** How much outsider inflow follows a visible link or call-out, and how much arrives with none?
  Is the flow one-directional and specific to the target?
- **RQ5 (coordination).** Among hunting accounts, is there multi-account structure beyond chance?
- **RQ6 (type).** How does the activity split among types 1 to 3?
- **RQ7 (symmetry).** The same measures for every target and both directions (for and against). No direction is
  assumed in advance.
- **RQ8 (origin).** Do the pushed claims circulate in the streamer communities' own chats and streams first?
- **RQ9 (discovery).** Which words draw outsiders, including names nobody listed (M2)?
- **RQ10 (secondary: signs of inauthenticity).** Do hunting accounts show cohort signs or later Bot Bouncer bans?
- **RQ11 (the alarm's blind spot).** How much of this does the existing brigade alarm see?

## 2. What changed on Nov 30 and why

The first draft was approved by the owner the same morning (section 22). The changes below came afterwards, from
the four inputs. Nothing had been frozen, so these are edits to a draft, not addenda to a prediction.

| Change | Why |
|---|---|
| **Claim ceiling, four claim labels, fixed confidence wording, base rates with every number** (1.1). | Both research reviews: coordination is not inauthenticity, and public data almost never supports "automated", "paid" or "who". |
| **Type 4 can no longer be assigned.** It stays in the framework as a named type the data cannot fill. | Follows from the claim ceiling. |
| **"Leaked search string" is now "recovered search string".** The first draft also said it excluded "the places where fans normally talk". | The keyword research found the string in Reddit's own search-box suggestions, not in a leak, and its four excluded subs are the ones most hostile to the target. A second, mirror-image string exists. |
| **Sub classes replaced by mention-rate bins** (7.1). "Out-of-place" is now "rare: under 1 mention per 1,000 comments in the 28 days before", and every result is reported by bin. | Feasibility pass: the panel's "non-home" subs range from 0 to 58 mentions per 1,000; one cut would be arbitrary. |
| **Off-context score rebuilt** (7.3): a percentile of the same sub's ordinary replies, two cuts (10th and 25th), short replies as their own stratum, validated by two labellers on a score-stratified sample. | Feasibility pass: the raw score is compressed (a random pairing scores 0.52, a real reply 0.63), and random sampling gave 2 off-context replies in 70, too few to validate anything. |
| **M1, M2, M3 moved inside the design** (8.2, 9.4, 12) with the fixes the review asked for. | They were an appendix. |
| **New step zero** (section 5): a dated, by-hand test of how Reddit search treats words, done before any dump output is read. | M1 and the query fingerprint both assume things about Reddit search that no document confirms, including whether `-subreddit:` works at all. The test surfaces are closing. |
| **New measures:** natural-bait replies with the innocent routes removed (8.1), link-traced against untraced arrivals (9.2), directional flow against placebo names (9.3), account cohort signals (11.1). | The review's top-five indicators. |
| **Promoted to primary: M1a**, off-topic replies about the target in threads about *other people who share the name*. | The one comparison where fans and searchers behave differently by construction: a fan has no reason to be there, a keyword match does. It was secondary prediction Q4. |
| **Promoted to primary: U1**, the natural-bait count. | The owner said it may be a headline; the review ranked it third. It had no prediction at all in the first draft. |
| **Demoted to secondary: K6** (home avoidance) and **Q1** (query fit). **K6 was restored to primary the same afternoon** after step zero showed the exclusion operator works (section 22); Q1 stays secondary. | Both lean on "the account avoids the excluded subs". That reading has no weight until step zero shows the exclusion operator works, and people banned from those subs show the same pattern. |
| **Demoted to secondary: C2** (number of organized groups). | After the three-kinds rule the expected count in a 14-day window is near zero, so a count range says little. It is still reported in full. |
| **Dropped: stylometry.** The templated-phrasing measure (old C5) is replaced by a plain count of near-duplicate texts across accounts. | Calls about a single account are weak: the best-known study scored 0.68 AUC at telling whether one account was a sockpuppet, using activity, community and post features against labels from private IP data, and 0.90 for pairs. Text-based detection does not work at the length of a social-media post. Such calls also confuse community dialect with authorship, and they are the closest thing here to profiling individuals. |
| **Dropped: timing rhythm as an automation test** (old A2). Rhythm is measured only in M3. (The thread-level reply-timing description TS1 of section 9.5, added Nov 30 night and folded into the wave description of section 9.6 on Dec 1, is not an automation test and does not reopen this.) | One-reply accounts give too few events, and keyword alert tools make humans rhythmic too. |
| **Dropped: votes as a signal** (reversed for one measure on Nov 30, evening: the reception measure R1 of section 11.2 counts votes; votes stay dropped everywhere else. R1 was parked on Dec 1 2026, so at present no votes are counted). | One 36-hour snapshot, fuzzed counts, and Reddit's own 2018 review found no effective vote manipulation in a known operation (not re-checked; one study suspects the many silent accounts in that disclosure were used for voting). The decision rests on the first two reasons. |
| **Sweeps relabelled.** A sweep shows a search session, not coordination. | One obsessive person produces it exactly. |
| **Co-arrival tightened** (10.3): repeated across distinct triggers, computed after link-traced bursts are removed, cross-checked against a published software package (a check of our code, not a second test). | A stream moment makes fans arrive together once; that is a swarm, not a campaign. |
| **Three kinds of evidence before any group is called coordinated** (10.4). | The data-sources review; also the main lesson of public misattribution cases. |
| **Post time is no longer estimated from the post ID by default.** | That Reddit IDs rise with time is assumed everywhere but confirmed nowhere; it must be calibrated first (section 13). |
| **Data and timeline reworked** (section 3). | Reddit is closing public API access and the archive we use depends on it. December may be the last sitewide test. |
| **Privacy rule "no posting, no bait posts" narrowed.** | The owner approved M3. Posting is now limited to M3 posts made by the owner by hand under section 12. |

Primary predictions: **M1a, U1, K3, K6, K7, C1, S1** (seven). This revision first proposed six (K3, K7, C1 and S1
kept; K6, Q1 and C2 demoted; M1a and U1 promoted). Step zero then showed that `-subreddit:` works, and the owner
signed off on seven on Nov 30 (afternoon), with K6 restored to primary; Q1 and C2 stay secondary (section 22).

**Late on Nov 30** the owner approved 17 further changes that came from the literature review. They are applied
throughout this file and listed in the change log in section 22. The seven primaries are unchanged as a list; the
wording, counting unit and scoring of several of them changed.

**On Dec 1 2026 the owner reduced the primary set** (section 22). The one primary is **M1b**, the search contrast
with similar-sub matching. **P1-NE**, a natural-experiment version of the same-poster contrast, is a conditional
primary: it joins when its design is written and frozen before test data is read. M1a, U1, K3, K6, K7, C1, S1 and
every secondary are now descriptive: reported if cheap, with no verdict. Their text is kept and marked.

## 3. Data, and what the API closure changes

**Sources.** Sitewide data comes from Arctic Shift monthly dump files, filtered on a rented CPU pod (section 20).
Panel and broad pulls are weekly, through Arctic Shift. No Reddit API is used by this project.

**The new constraint.** Reddit announced on Sep 30, 2026 that it is ending public Data API access: no new access
requests since Oct 31, 2026; unregistered apps cut from Jan 12, 2027; all public access ends in March 2027. (Dates
are from news coverage; Reddit's own pages refused automated fetches. Check them on Reddit before relying on a
date.) Arctic Shift collects through that API and has published no plan for afterwards. **New Reddit data for this
project may stop within three to four months, possibly sooner.** Dump files already published stay usable.

| Month | Status (Nov 30) | Role |
|---|---|---|
| Jun, Jul 2026 | published | look-back; the weeks around the July publicity (owner approved) |
| Aug, Sep, Oct 2026 | published; Oct was the pilot | development and rehearsal; Sep is run first |
| Nov 2026 | expected early December | Test 1 (Nov 17-30); Nov 1-16 is development |
| Dec 2026 | expected early January, **not certain** | Test 2 |
| Jan 2027 and later | **uncertain** | scored as extra forward windows if they appear; nothing depends on them |

Rules that follow:

1. **Test 2 (December) may be the last sitewide test.** No third test is planned. If January or February dumps
   appear, they are scored under the same frozen file as extra forward windows; this is declared now so it is not
   a later choice.
2. **If a dump never appears.** A fixed date is written into the predictions file for each (proposed: Jan 15, 2027
   for November, Feb 15, 2027 for December). After that date the sitewide predictions for that test are recorded
   as **unscorable: no data**, never as hits or misses. Predictions that can be computed on the weekly panel and
   broad pulls (B1, the panel part of K1, C7, C8, L1) are still scored there, labelled "panel only". The panel
   cannot see the main behavior (section 19, item 1), so a panel-only test is a weak test and will be described
   that way. Section 21, decision 4 offers a reserve window as insurance.
   **Fixed for M1b (owner decision, Dec 3 2026, late, after the second independent review of the Lamp test; the
   predictions file governs).** A date means 00:00 UTC on that day. The November 2026 dump must be there by
   **2027-01-15**, the December 2026 dump by **2027-02-15**, the January 2027 dump and the January first-seen
   index by **2027-03-15** (January is needed only for the replies to comments of Dec 25-31). The primary window
   (Nov 17 to Dec 31) runs as soon as all its data exist. Fallback 1 (items through Dec 24) may run only if the
   January data is not there by 2027-03-15. Fallback 2 (items Nov 17-23) may run only if the December dump is not
   there by 2027-02-15. No November dump by 2027-01-15: unscorable. **The first registered run that is scored is
   the verdict; no second run is scored.** `m1_sep.py` records the run's UTC start time and `score_m1b.py`
   refuses a fallback run started before its date; the rest is kept by the people running it.
3. **Raw dump files are kept for every study month** (Jun to Dec 2026), with their checksums, in the private data
   store, not only the filtered output. Reasons: the torrents may stop being seeded; M2 needs a second kind of
   pass; a filter bug found later can only be fixed from the raw file. Where they are kept and what that costs is
   unpriced until the September run reports file sizes (section 20).
4. **The weekly panel and broad pulls continue for as long as they work.** A week that cannot be pulled is a gap
   and falls under the completeness rule (section 16).
5. **The Bot Bouncer listings pull runs daily from Dec 1**, so a sudden end loses at most a day. Pulling is not
   reading: the locks in section 17 are unchanged.
6. **Two pieces of work are time-limited** and are scheduled first: the search-behavior test (section 5), whose
   logged-out surfaces may change or close, and anything for M3 (section 12), which loses its collection route
   when the archive stops.
7. **Outside this study:** the only official research route after March 2027 is Reddit's researcher programme,
   which needs a university affiliation and ethics review. It is noted here because M3 would need the same things.

## 4. Units of analysis

- **Target.** A streamer or public figure from the keyword list (section 6.1).
- **Placebo name.** Ludwig, xQc, Pokimane, Atrioc: public names of the same kind that nobody alleges are hunted.
- **Trigger item.** A post or comment that names a target at tier A, B or C (section 6.2).
- **Triggered reply.** A direct reply to a trigger comment, or a top-level comment on a trigger post, by a
  different account. **Open (decision 1):** the feasibility code requires the reply to name the target itself
  (narrow unit); this design can also count replies that do not (wide unit). Recommendation: wide for the hunter
  and search-channel tests, because a hunter can answer without repeating the name; narrow for the claim and
  stance tests, where the reply must be about the target to be coded; and the narrow count reported next to every
  wide one. Whether the reply names the target is recorded as a field either way.
- **Arrival.** A triggered reply in a rare-bin sub (section 7.1) by an account that is new to that sub.
- **Account-window.** One account in one 14-day window, Tuesday 00:00 to Tuesday 00:00 US Eastern, the same week
  edges as `docs/weekly-botcheck-design.md`.
- **All windows are dated by the reply.** A reply made in a window counts in that window whatever the age of the
  item it answers; parents and posts are looked up in earlier months. So a window is complete once its own month
  is published, and late replies do not need a later dump.
- **Account pair** and **group**. Units for every coordination measure.
- **Claim** (an entry in the claim index), **claim instance** (a comment asserting it) and **claim burst**.

Dropped everywhere and counted: `[deleted]` authors, AutoModerator, mod-distinguished comments, removed bodies,
and a frozen list of utility bots (clip mirrors, reminders, summarizers).

## 5. Step zero: how Reddit search actually treats words

M1 and the query fingerprint assume that Reddit search matches the exact word and honours `-subreddit:`. The
review found the backend is term matching with no documented fuzzy matching, but stemming, possessives, hyphens,
underscores and the minus operator are undocumented: Reddit's current help pages list only `NOT`, and the minus
form appears only in a pre-2018 wiki. New Reddit, old Reddit and the API are known to return different results.

**The test.** Done by the owner, by hand, logged out, and written down with the date and interface for every
line. On new Reddit, old Reddit, and the public search endpoint (see the note below):

| # | Question | How |
|---|---|---|
| 1 | Does a singular match a plural, and the reverse? | common dictionary words |
| 2 | Does a word match its possessive? | same |
| 3 | Does a word match inside a hyphenated compound? an underscored one? | existing compounds |
| 4 | Does a word match inside an all-lowercase compound? a camelCase one? | existing compounds |
| 5 | Does a one-letter typo or a doubled letter match? | common words |
| 6 | Does `-subreddit:x` exclude the sub? Does `NOT subreddit:x`? Do several exclusions in a row work? | a common word, a large sub |
| 7 | Do post search and comment search behave the same on 1 to 6? | both tabs |
| 8 | With sort set to New, how far back do results go, and how many are returned? | a common word |
| 9 | How long after posting does a new item appear in search? | only if M3 goes ahead (section 12) |

Rules for the test:
- **Non-person test words only.** The real target names are not searched on live Reddit: that would add searches
  for those names to Reddit's own trending data, which is part of what is being studied.
- Existing public content is used wherever possible. A test post in a sub the owner controls is made only if a
  form cannot be tested otherwise, and counts as posting under section 12's rules.
- **When.** Before any dump output for this study is read, and as soon as possible: the logged-out and endpoint
  surfaces are the ones being closed. Target: the first week of December. It is repeated once at the end of the
  December test window, while it still can be, in case Reddit changed search during the study.
- The dated record goes into the frozen design by sha256. Arctic Shift's own search is **not** used to decide
  what a Reddit searcher could see: its comment search stems words and its post search differs.
- **Note on "the API".** The owner decided on Nov 13 that this project makes no Reddit API calls, and new access
  requests are closed anyway. For this test "the API" can only mean opening the public search URL in a browser,
  by hand, with no app, script or sign-in. Whether that is acceptable is decision 3. If not, that column is
  recorded as "not tested" and results that depend on it say so.

**What the result decides.**
- The **visibility map**: which spellings are search-visible, which are invisible, and which are ambiguous and
  left out of both M1 arms.
- Whether the **exclusion signature** (section 8.3) carries any weight. If `-subreddit:` is not honoured on any
  interface, "absent from the excluded subs" cannot be read as following the string, and K6, Q1 and Q2 are
  unscorable on that reading.
- The **exposure window** for "visible at reply time": how long a new item stays reachable by a New-sorted search.
- **Status (Nov 30).** Parts 1 to 3 are recorded in section 22. They cover **post search only**. Item 7 of the table
  (comment search) is open as part 4. Until it is done, readings that depend on comment search are limited as set out
  in sections 8.2 and 8.3.
- **Status (Dec 4 2026).** Part 4 was done by hand on Dec 4 2026 and is recorded in section 22: comment search
  matched words as post search does, and `subreddit:` / `-subreddit:` worked on the Comments tab. One made-up word,
  one test sub, searched about 24 minutes and about 6 hours after posting (same result both times); what it did
  not test is listed there.
- **Dec 3 2026, informal look at item 7 (not part 4).** At Claude's request the owner searched a target name,
  "hassan piker", in Reddit's Comments tab (desktop web, Relevance) and on Bluesky. That broke the rule above
  (non-person test words only); the request was Claude's mistake, recorded here, and the name is not searched
  again. What it showed: every comment on the first screen had the double-s spelling; none spelled "hasan" only.
  So comment search did not forgive a doubled letter on that screen. This is one screen, one sort, a target name:
  it does not replace part 4, which still runs on non-person words (one-letter typos, doubled letters, stems).

Limits that the test does not remove: other channels match differently. Search engines correct spelling and may
reach some "invisible" spellings; keyword alert services publish no matching rules. So M1 estimates "the channel
that matches the exact token": Reddit search plus any alert tool that behaves like it.

## 6. Targets, keywords and search strings

### 6.1 Targets (owner approved Nov 30)

"Evidence" is how well the keyword research supports the entry as a real *target* of keyword-driven reply
accounts. It is not a claim that any mention is botted. Sources and quotes are in the private keyword file.

| Target | Role | Evidence that it is a target | Bare-name ambiguity |
|---|---|---|---|
| Hasan Piker | primary | high: named in S1 and S2; the origin case | very ambiguous (a common first name; several public figures) |
| Destiny | primary | high: the origin case; named with the first target in community bans on the topic | very ambiguous (a game, a band, a common word, a first name) |
| Ethan Klein / h3h3 | secondary | medium-high: his sub is one of S1's exclusions; reported reply patterns | bare forms very ambiguous; anchors unambiguous |
| David Pakman | secondary | medium: one episode, July 2026 | surname unambiguous |
| Professor Dave | secondary | medium: one documented reply; the bait also named another target, so the trigger word is unknown | full form mostly unambiguous; bare first name unusable |
| Asmongold | secondary | medium: appears as an excluded community in S1; not shown as a reply trigger | unambiguous |
| Hutch | exploratory | low: owner lead; no source shows keyword-triggered replies | very ambiguous |
| Lonerbox | exploratory | low: owner lead; no source shows keyword-triggered replies | unambiguous |

Both primary targets have a home sub in the panel and a chat archive. Exploratory targets are run and reported;
they carry no prediction.

**Claim families** used as phrase features (never as standalone filters, and only together with a target name in
the same text). Wording is in the private file.

| Label | About | Broad type |
|---|---|---|
| H-A, H-B | Hasan Piker | conduct allegation |
| H-C | Hasan Piker | political-label accusation |
| D-A, D-B, D-C | Destiny | conduct allegation |
| D-D | Destiny | political-label accusation |
| E-A, E-B | Ethan Klein | conduct allegation; political-label accusation |
| P-A | David Pakman | money |

The research found claim families on both sides of the feud, which the symmetry rules need.

**Nicknames and dodge spellings.** Communities use altered spellings of the first target's name, partly to avoid
the search. The list is in the private file (some are insults) and is tagged by pattern in the matcher. The switch
to dodge spellings in one community began on a known date, **Jul 20, 2026**, the same day the search string got
wide publicity.

**Placebo names** need matcher entries and a precision check of their own, which are not written yet. "Ludwig" has
other well-known bearers, which gives the placebo its own wrong-person arm (section 8.2). All four are streamers
from the same broad scene; if one of them is itself hunted, the placebo comparison becomes harder to pass, not
easier.

**Placebo fit table (to be written before the freeze).** For each placebo name: how ambiguous the bare name is, how
often it is mentioned, in which subs, and how exposed it is to news; and where it differs from each primary target. A
placebo only means something if it shares the target's confounders and lacks the thing being tested. Ranking one
target among four placebo names cannot give a p-value below 1/5 = 0.20, so the ratio predictions (K3, U1) use the
**pooled** placebo rate as the comparison in the exact test, not a ranking among four names.

### 6.2 Precision tiers

Matching is broad on purpose; sorting into tiers keeps it honest. Tiers, as in `scripts/context_mismatch/kw.py`
(version 2), for each target separately, on the reply's own text with quoted lines removed:

- **A** an unambiguous term (full name, handle, community name).
- **B** two targets' bare names in one text.
- **C** a bare name plus a streamer-context word, or a bare name under a tier A/B parent or post title.
- **D** a bare name alone.
- **X** a bare name removed by an exclusion rule (other people with the name, the word, the game, the band).
  Counted, never used as a target mention. Tier X is the raw material for the wrong-person arm.

**What the feasibility week showed** (Nov 10-16; 641,634 comments in 21 subs; 310 items read by hand, on version 1
of the matcher, by one labeller who knew the hypothesis):

| Tier | Hits in the week | Read as correct, all subs | Read as correct, subs outside the five home subs |
|---|---|---|---|
| A | 932 | 40 of 40 | 30 of 30 |
| B | 728 | 40 of 40 | 30 of 30 |
| C | 3,380 | 40 of 40 | 30 of 30 |
| D | 3,255 | 39 of 40 | 26 of 30 (87%; 95% interval 70-95%) |
| X | 88 | not sampled | 25 of 30 correctly excluded, 4 wrongly, 1 not checkable |

A perfect sample of 40 has a lower 95% bound of about 91%, and of 30 about 89%, so tiers A to C are "very high",
not "perfect", and these samples are too small for the rule below. Every false match was another person with the
first target's name. One exclusion bug was found and fixed in version 2. Recall was not measured (known gaps:
first names alone, some nicknames, mentions only inside links).

How tiers are measured and frozen:
1. The keyword file fixes terms and exclusion rules per target. Version 2 of the matcher is the starting point.
2. Precision is the share of hits that really are about the target, on hand-checked random samples, **blind to
   sub and account**, for each target x tier x stratum. Strata: (i) the feud subs (section 7.1), (ii) other panel
   and broad subs, (iii) the rest of Reddit, with the rare bin sampled separately. Panel precision does **not**
   carry over to all of Reddit, where one bare name is mostly a video game and the other is mostly other people.
   The feasibility week gives a first look at (i) and (ii); the September dump gives (iii).
3. Sample size: 100 per cell for tiers B-D, 50 for tier A. Two labellers; agreement reported (kappa).
4. Use rule, fixed now: a cell is **primary** if the lower end of its 95% Wilson interval is at least 0.90,
   **secondary** if at least 0.70, **excluded** otherwise. Primary measures use primary cells only. A target with
   no primary cell outside the feud subs is "descriptive only".
5. Tier D is not primary anywhere, and is dropped in politics and news subs unless a streamer word is present. On
   the pod it is counted and sampled (1 in N), not kept in full. A frozen list of game and music subs is skipped
   on the pod and counted.
6. The matcher file is frozen by its sha256. A later version is a dated addendum for windows not yet read.

### 6.3 Recovered search strings

Two strings were recovered, both from screenshots of Reddit's search-box suggestions posted by many independent
users in opposing communities. No leak, scrape or bot code was involved.

| | String | First archived | Last seen | Status |
|---|---|---|---|---|
| **S1** | `hasan -subreddit:destiny -subreddit:asmongold -subreddit:livestreamfail -subreddit:h3h3productions` | Jul 5, 2026 | Nov 29, 2026 | **confirmed** (owner, Nov 30) |
| **S2** | `hasan -subreddit:hasan_piker -subreddit:leftoversh3 -subreddit:dggsnark -subreddit:fearand` | Jul 20, 2026 | Aug 1, 2026 (text); not checked since | **exploratory** |

S1 looks for the name outside four subs hostile to the target; S2 is its mirror image, outside four subs friendly
to him. A three-sub precursor of S2 was typed by a commenter on Jul 5, and on Aug 6 users of one community openly
tried to push a phrase of their own into the suggestions (call it H1; wording in the private file). No string for
any other target was found.

**What a suggestion proves, and what it does not.**
- It shows that a query was run often. It does not show who ran it or how. After each wave of publicity (Jul 5,
  Jul 20, Sep 21) thousands of curious users typed or clicked it, which keeps it popular, and H1 shows people can
  push entries on purpose.
- **Which surface showed it is not settled.** Reddit's help pages say type-ahead suggests communities and
  profiles only; text queries appear as "trending searches" or as the device's own recent searches. The
  screenshots show both a trending icon and a plain search icon, and users saw the string in private windows and
  on other people's devices, which argues against "one device's history". It is recorded as unsettled.
- No archived trace of S1 exists before Jul 5, 2026, despite claims that it is older.
- S1 as typed has no sort order or time range. A searcher watching for new mentions would sort by New; that is a
  guess.

**Replay rule.** A string defines a set of items that can be rebuilt from the dumps: whole-word, case-insensitive
match on the term (post title and body; comment body), sub not in the excluded set. The replay keeps the string
literal: it does not match the handle, the doubled-letter misspelling, or dodge spellings, which go in separate
arms. Posts and comments are replayed separately because nobody knows which was searched. S1 is replayed from
June 2026, so the weeks before the first sighting are a baseline; S2 from July 2026. For targets with no known
string, a generic query (bare name, feud subs excluded) is run as exploratory.

The predictions file lists every string: verbatim text, source, date seen, status, and the windows it applies to.
No string is added after the freeze except by dated addendum, for windows not yet read.

## 7. Building blocks for the single-account measures

Everything in sections 7 to 9 is a **single-account, single-reply or single-thread** measure. These establish the
behavior and the search channel. None of them is evidence of coordination.

### 7.1 Where a reply lands: mention-rate bins (outsider status: Passport)

- **Feud subs.** The eight subs named in S1 and S2: destiny, asmongold, livestreamfail, h3h3productions,
  hasan_piker, leftoversh3, dggsnark, fearand. These are comparison ground, never where hunting is looked for.
  Each primary target also has one **home sub** (its own community), used in section 9.3.
- **Every other sub gets a bin** from its own prior mention rate: tier A-C mentions of the target per 1,000
  comments in the 28 days before the window.

| Bin | Rate per 1,000 comments | From the feasibility week |
|---|---|---|
| **rare** | under 1 (reported in two parts: none at all, and above 0) | news and worldnews at 0.1 |
| occasional | 1 to 10 | politics 1.1, neoliberal 2.7 |
| frequent | 10 or more | a politics-show sub at 14, samharris 23, atrioc 58 |

  Results are **reported for every bin**; no single cut is chosen. "Rare" is where hunting is defined. A sub with
  fewer than 1,000 comments in the 28 days has no stable rate and is binned by count (rare if it has 2 mentions
  or fewer); that small-sub rule is provisional and set on the development months **[dev]**.
- **New to sub.** The account has no post or comment in that sub in the 28 days before the reply.
  This strict rule is the frozen definition. A second version is reported beside it as a sensitivity check: the
  account's own **triggered replies** in that sub in the 3 days before the reply are ignored, so that one visit
  spread over a few days counts as one arrival episode. Ordinary (non-keyword) activity in those 3 days is never
  ignored.

Why bins: in the feasibility week 89.5% of keyword comments and 93% of triggered ones were in five home subs, and
the 16 other subs held only 373 triggered replies, 74% of them in 10 threads. The panel barely contains
"out-of-place" at all.

### 7.2 Lateness

- `h_post` = hours from the post to the reply; `h_parent` = hours from the parent comment; `h_quiet` = hours
  since the thread's previous comment.
  `h_quiet` and the two inbox flags of section 8.1 (the replier already posted in the thread; the reply answers
  someone who had replied to the replier) are computed **on the pod over the whole thread, before any cap**, and
  written on each kept reply. See "Thread cap" below.
- A post or parent older than the window is looked up in the earlier months' files (the feasibility pull could
  not do this: 6 to 11% of keyword comments had no post time). Estimating a post's time from its ID is allowed
  only if the calibration in section 13 holds, with the error reported.
  No time is ever estimated from a comment ID, and comments are never ordered by ID, unless the comment-ID fit in
  section 13 passes for that month.
- **Thread cap.** Pass 2 keeps the other comments of a trigger thread only up to a cap (provisional: 2,000
  comments per thread, the earliest by time; the value is fixed in the frozen file after the September counts).
  A cap can make a busy thread look quiet, because later comments are the ones dropped. So the measures that
  depend on thread history never read the capped copy: they use the per-reply fields computed before capping.
  Every thread that hit the cap is flagged. For any month filtered without those fields, flagged threads are
  left out of the dead-thread cut, U1, the natural-bait exclusions and the hunter rule, and the number of
  threads and replies left out is reported for each arm. The share of trigger threads that hit the cap is
  reported every month.
- **Dead-thread reply**: `h_post` at least 72 and `h_quiet` at least 24. Provisional. In the feasibility week,
  replies more than 72 hours after the post were 0.0 to 0.4% of all replies in every group and the median delay
  after the parent was about 20 minutes for everyone; but that pull was capped at seven days, so the frozen cut
  comes from the sitewide months **[dev]** (target: a cut ordinary replies pass under 2% of the time). Full
  distributions are reported by bin, for triggered and other replies.

### 7.3 Off-context score

- **Score.** Cosine similarity between the reply and its parent (for a top-level reply: the post title and body),
  bge-small-en-v1.5, with every target and placebo name masked in both texts. Secondary: the higher of that and
  the similarity to the post.
- **Read as a percentile, never raw.** The score is expressed as a percentile of **the same sub's ordinary
  (non-keyword) replies**. A sub needs at least 200 scored ordinary replies in the development months; smaller
  subs borrow the distribution of their bin. The shuffled-pair distribution (the reply against a random parent
  from the same sub) is reported next to it.
- **Two cuts, both reported:** below the same-sub 10th percentile, and below the 25th.
- **Short replies** (under 8 words) are their own stratum: counted and reported, never scored into the cuts.

Why (feasibility week, names masked): ordinary replies in non-home subs had a median of 0.63, a 10th percentile of
0.48 and a 25th of 0.54, while a reply against a *random* parent still scored 0.52. The bottom quarter of real
replies cannot be told from random pairings by the raw number. Triggered keyword replies were *more* related to
their parent than ordinary ones (0.71), because in the panel they are streamer arguments answering streamer
arguments. Leaving names unmasked inflated triggered replies by about 0.03. 22.8% of ordinary replies were under
8 words, against 6.9% of keyword comments.

**Validation before use.** The hand check in the feasibility week found 2 off-context replies in 70 (3%; 95%
interval 0.8-9.9%). The score ranked one of them lowest of 69 and the other 9th lowest. With two positives the
AUC of 0.95 is not evidence. So, on the first sitewide month:
1. A **written rule** for "off-context": the reply is a jab or talking point about the target that does not
   engage what the parent or post says. Rebuttals, sarcasm and deliberate subject-changing ("you call out X but")
   get explicit lines in the rule, because that is where the labels blurred.
2. A sample **enriched for low scores**: 100 replies from the lowest score decile of rare-bin subs, 50 from the
   second, and 50 spread evenly over the other eight (200 replies), names masked, sub and account hidden. If the
   two labellers agree on fewer than 20 positives, labelling continues in the two lowest deciles up to 400 replies
   in total. (An even 20 per decile would be expected to hold about 6 positives at a 3% rate, too few for any AUC:
   with 6 positives an AUC of 0.8 has a standard error of about 0.11; with 20, about 0.06.)
3. **Two labellers**, independently. Reported: positive agreement (of the replies either labeller called
   off-context, the share both did) and negative agreement separately, kappa for reference, and AUC with its
   interval. Before AUC or any rate is computed, each reply is weighted by one over its sampling rate, so the
   numbers describe all rare-bin replies and not the sample.
4. The score is used in rules only if there are at least 20 agreed positives, positive agreement is at least 0.70
   (provisional; confirmed on the rehearsal double-coding), and the weighted AUC is at least 0.75. Otherwise it is
   reported and removed from every rule, and the design stands on structure (rare sub, new to sub, dead thread),
   which needs no reading of meaning.
5. The same check is reported **separately for replies for and against each target** (section 10.2).

Why not a kappa gate here: when positives are rare, two competent labellers still get a low kappa (at a 3% rate,
kappa falls under 0.6 in about six samples in ten). The enriched sample is the main fix; positive agreement is the
measure that says what is wanted.

The score describes a reply. Fans drag threads to their topic too, so it is never evidence of coordination.

### 7.4 Arrivals and hunters

- **Arrival.** A triggered reply (primary tiers) in a rare-bin sub by a new-to-sub account.
- **Hunting arrival.** An arrival that is also a dead-thread reply or off-context (at the 10th-percentile cut). A
  fixed rule; no model is fitted, because there are no labelled positives to fit one on.
  Each hunter is also flagged **dead-thread-only** or not: whether the account would still qualify with the
  off-context score ignored. K7 is scored on the dead-thread-only hunters (section 15), because the blind read must
  not re-measure the score that selected the account.
- **Lone reply.** The arrival is the only keyword comment in its thread. This separates a hunter from someone
  joining a pile-on. The feasibility week had 2 in the whole panel.
- **Keyword-hunter (account-window).** At least 3 hunting arrivals in at least 3 different rare-bin subs in one
  window, for one target. The "3" is provisional and set from the development months so that under 0.1% of
  matched-volume mentioners qualify **[dev]**. Baseline from the feasibility week: 0 of 259 accounts made
  triggered replies in two or more non-home subs, while 12% of all commenters in those subs appeared in two or
  more. People spread out; keyword replying, in the panel, did not.
- **Pile-ons do not count toward hunter measures.** A thread where an argument is already running among many
  accounts (the bulk of the feasibility week's non-home triggered replies) is swarm material (section 10.5).
- **Sweep.** At least 3 hunting arrivals in 3 different subs inside 6 hours by one account. A sweep is a sign of
  **one search session worked through from the top**. It says nothing about coordination.

## 8. The search channel

### 8.1 Natural bait: replies in threads no feed would show

The closest thing in the data to the origin case, and to ground truth: a reply to a target mention in a thread
dead for days, in a sub with almost no traffic, by an account that has never been there. Nobody reaches that by
browsing. It can only have been found by search, an alert, following someone's profile, or a shared link.

**Natural-bait reply** = an arrival that is a dead-thread reply in a rare-bin sub, after removing the innocent
routes:

| Innocent route | How it is handled |
|---|---|
| **Inbox notification** | Drop any replier who already posted in that thread, and any reply to someone who had replied to the replier. Both are decided over the whole thread before the per-thread cap (section 7.2). |
| **Spam** | Drop replies containing links, and the utility-bot list. |
| **Following one person's profile** | Check, in aggregate, whether the *parent authors* repeat (someone follows a person) or the *name* repeats (someone follows a string). |
| **Search-engine traffic to old threads** | Cannot be seen in the data, so it is controlled, not removed: the same count is taken for (a) late replies to **non-target** threads matched on sub, thread age, depth and size (tolerance in section 9.1), and (b) placebo-name threads. Both get the same search-engine traffic. Results are also split by thread age. |

The headline number is the natural-bait rate for each target next to (a) and (b). The base rate matters: late
replies happen everywhere at some low rate, and the count means nothing without it.

The matched non-target late-reply rate is shown **month by month**, June to December 2026. Search-engine traffic to
old threads has grown, and a drifting base rate would otherwise look like a change in hunting. (Historic figure: about
0.5% of Reddit comments came more than a day after the post, 2008 to early 2015. No published figure exists for 2026.)
The test counts **threads with at least one natural-bait reply**, and the number of accounts behind the count and the
top account's share are printed with it (section 16).

### 8.2 M1: the literal-string contrast (M1b: Lamp)

**Idea.** A fan follows a **topic**; a search follows a **string of letters**. The same person, discussed in the
same kind of thread, is visible to a keyword search or not depending only on spelling. Fans reach both; searchers
reach only the visible. No published study was found that uses this, after two searches (limits: the main paper databases could not be queried directly). Nearest work: a study of spelling and search visibility on another platform after a dated change; the finance studies of name confusion between stocks; and a within-thread word study on Reddit.

**Arms** (set by the visibility map from step zero; ambiguous forms are left out of all arms):
- **Visible, on-topic:** the bare token S1 searches for, in threads about the target.
- **Visible, wrong person:** the same token in threads about *other people who share the name* (tier X).
  Search-visible, topic-irrelevant.
- **Invisible**, in three groups fixed before any data is read, by how the spelling comes about:
  - **near-miss**: the bare name with one or two letters added, dropped, swapped or changed (edit distance 1 or 2
    from the visible token), and not on the dodge list. Mostly accidents, written by anyone.
  - **dodge**: the listed altered spellings that one community uses on purpose (private keyword file, tagged by
    pattern).
  - **glued**: the name inside a longer unbroken token, such as a handle.

  A spelling that fits two groups goes to the first that applies in this order: dodge, glued, near-miss. The list
  of spellings in each group is frozen with the matcher. **M1b is scored on the three groups pooled.** Each group
  is also reported separately, as description: a rate where the group has at least 30 matched threads, counts
  only below that. No claim rests on a difference between groups.
  (**Changed Dec 3 2026, noted here Dec 3-4 2026:** since the comment-unit decision below, M1b is scored on
  accidental spellings only: misspellings and glued forms at tier A, with no dodge spellings. The three groups
  pooled are still computed, as description.)

**Visibility is judged at reply time.** A reply is "exposed" if, the moment before it was written, the thread's
title, body or an earlier comment contained the visible token, within the exposure window from step zero. A
thread is not visible or invisible as a whole; it can become visible when someone first writes the token.
Step zero confirmed token matching for **post** search on Nov 30 2026 (section 22, parts 1 to 3) and for
**comment** search on Dec 4 2026 (section 22, part 4). The exposed flag is still computed in two versions: token in
the post title or body, and token only in an earlier comment (reported separately; until Dec 4 2026 this second
version was marked unconfirmed).

**M1a, the wrong-person comparison (was primary and the headline; DEMOTED to descriptive on Dec 1 2026, section
22).** It is still run and reported first among the descriptive measures, because it is the one comparison with no
difference in tone or topic between its arms. It is not primary because its counts are expected to be in single
figures and every counted reply needs two hand labels; it can be promoted again only by a dated decision before
the freeze. In wrong-person threads, count replies from new-to-sub accounts that
are *about the target* and do not engage the thread's actual subject. Every counted reply is hand-coded by two
labellers, blind, names masked, with jokes about the name mix-up coded separately and excluded. The written rule first asks who the reply is aimed at (the target, or the person being replied to); only the first counts. The unit counted is the thread with at least one such reply (section 16). Compared with:
- matched threads **in the same subs** (tolerance in section 9.1) that do not contain the token (how often does anyone bring the target up
  unprompted there?);
- wrong-person threads spelled in a search-invisible way (other people whose name differs by one letter);
- the placebo name's wrong-person threads.

A reply that pushes claims about a streamer into a thread about a senator or a comedian is explained by a string
match and by very little else. Expected to be rare.

**M1b redefined on comments (owner decisions, Dec 3 2026, ~12:15 PM ET; to be frozen with the predictions file).**
Asked four questions, the owner answered "1 yes, 2 yes, 3 keep, 4 fine":
1. **Unit: comments, not posts.** The counted item is a comment naming the target in a thread whose post does not
   name them (one counted comment per thread, the earliest, as in M1's comment unit). Disclosed: this was chosen
   after the post unit showed nothing on development data (Dec 3 runs `m1_tier_a`, `m1_namecheck`) and the
   comment unit showed a gap (`m1_comments`, 7359fe6). The post unit stays in every report as description.
2. **Spellings: tier A only; invisible arm = accidental forms only** (misspellings and glued forms, no dodge
   spellings), as `inv_A_accidental` against `vis_A_comment_only` in `m1_sep.py`.
3. **Matching: as designed**, similar subs (mention bin x activity band x topic group, x depth x age x size) as the
   headline, the same-sub version beside it with its low-confidence rule. (**Corrected Dec 3-4 2026:** not on
   size; the index holds no thread sizes. See the second-review note below.)
4. **r0 = 1.25**: "miss" when the upper confidence limit is below 1.25.
The topic-group table (item 5) is still provisional; see section 14.

**Second independent review of the Lamp test (owner decisions, Dec 3 2026, late; written in Dec 3-4 2026; the
predictions file governs).**
- **Item 3 above is corrected: threads are not matched on size.** The registered first-seen index holds no thread
  sizes (its module has no `thread_size_at`), so every thread is in size group "na". The matching is mention bin x
  activity band x topic group, x depth (top-level comment or deeper) x thread age. The same holds wherever this
  section says "thread-size bin" for M1b.
- **A hit needs outsiders relative to regulars.** In the unfindable arm, a comment is not counted when an earlier
  comment in its thread already carries the findable name, and replies to a counted comment stop counting once
  any comment in the thread carries it (the thread has become findable). The findable arm has no such cut. With
  no real effect the unfindable arm therefore keeps fewer replies and the outsider ratio is above 1 (the review's
  made-up data: 1.96, and 2.01 for regulars). The cut is kept; the scored hit now needs two one-sided tests at
  5%: the outsider ratio above 1, **and** the outsider ratio above the regulars' ratio (same threads, same
  matching, same resamples). Miss and "hit, smaller than 1.25" stay on the outsider ratio's interval. This cures
  the bias only if outsiders' and regulars' replies are equally likely to come after the later findable comment;
  the predictions file states that limit, and each run now counts what the cut removed.
  (**Changed Dec 4 2026:** the findable arm now has the same cut, and the two-test rule stays as a second guard.
  See "The same cut in both arms" below.)
- **As built, stated exactly.** Activity is account-days (distinct accounts with a post or comment in the sub
  per day, summed over the look-back), a stand-in for the comment counts of item 2 below; it is also the
  denominator of the mention rate. The topic table is pinned by hash and is not extended after the freeze: a sub
  that is not in it goes to "everything else", and the run reports how many. The outcome counts direct replies
  to the counted comment only; an outsider has no activity in that sub in the 28 days before the reply, to the
  second; replies with an unknown flag are left out; deleted, bot, moderator-marked, removed and self replies are
  dropped; one thread can be in both arms.
- **The outsider flag is not touched by the 27-day rule below.** The earliest reply (Nov 17 05:00 UTC) looks back
  to Oct 20 05:00 UTC, one hour after the seal ends, and the index and its builder cut at the seal's exact
  second. The 27-day rule is for the day-based counts of the similar-sub groups only.

**The same cut in both arms (owner decision, Dec 4 2026; the predictions file governs).** The Dec 3 answer to the
second review's finding B3 (a hit also needs outsiders above regulars) holds only if outsiders and regulars reply
at the same times. On made-up data with no effect, where regulars reply early and outsiders late, it still scored
a hit. On Dec 4 the owner approved the direct fix: **apply the same cut to both arms.** As built in `m1_sep.py`
(`CUT_RULE`, written into every results file):
- **Rule 1, which comments are counted.** A comment is not counted if another comment in its thread already carried
  the findable name before it. The counted findable comment is therefore the first comment in its thread to carry
  the findable name; the counted unfindable comment comes before any comment that carries it. (The unfindable arm
  always had this rule.)
- **Rule 2, which replies are counted.** Replies to a counted comment stop counting once **another** comment in the
  thread carries the findable name. The counted comment never triggers this itself; in the findable arm it carries
  the name. A reply that writes the name is still counted, and the replies after it are not. (The unfindable arm
  always had this rule.)
- **Where it applies.** To every unfindable arm, as before, and now to the findable comment arms in threads whose
  post does not carry the name. That covers both arms of M1b (`vis_A_comment_only` against `inv_A_accidental`) and
  its regulars comparison, which is read from the same threads.
- **Where it does not, and what that means.** Findable arms whose thread post carries the name have no cut: the
  thread is findable from its start. That is every findable arm of the post unit, and findable comments under a
  post that names the target. A ratio of such an arm over an unfindable arm is still cut on one side only, and
  with no effect it is above 1 for outsiders and for regulars. This holds for every post-unit table (the
  development headline, NE1, NE2 on posts, the name-checked version) and for the comment unit's `vis_on` over
  `inv_on` and its "post names the target" version. They are description, each results block says which side the
  cut is on, and none of them is the size of an effect. The post-only arm `inv_on_post_version` is unchanged (it
  counts every reply and is valid only if comment search does not match).
- **What it does on made-up data.** No effect, the findable name appearing later in half the threads: the
  outsider ratio was 1.96 with the one-sided cut and is 0.94 (interval 0.81 to 1.07) with the same cut in both
  arms; regulars 0.99. With regulars early and outsiders late, the one-sided cut scored a hit; the same cut in
  both arms does not.
- **What is left.** One rule can fall at different moments in the two arms: if people who answer a findable
  comment repeat the name sooner than people who answer a misspelt one, the findable arm loses more replies (this
  works against a hit; the opposite works for one). Each run counts, for each arm, the comments rule 1 left out,
  the replies rule 2 removed, the threads whose outcome it could have changed, the threads in which the cut fell
  within the 7 days and the median time to it. The two-test hit rule is kept for this reason.
- **What it costs.** The findable arm gets smaller: a tier A comment that follows an earlier plain mention of the
  name is no longer counted. How many findable threads remain is not known until a development run; the minimum
  is 300 matched.
- **Settled Dec 4 2026.** The development run under this rule (draft "Basis": pooled outsider ratio 1.08, outsiders
  over regulars 1.10, 4,338 matched findable threads) replaced the one-sided numbers, and the owner set the draft's
  expected values and odds from it: outsider ratio about 1.05 (0.7 to 1.5), outsiders over regulars about 1.1
  (0.75 to 1.6), odds hit 10 / undetermined 65 / miss 25.

**M1b (PRIMARY since Dec 1 2026; section 15).** Threads with at least one outsider arrival, visible against invisible spelling, in on-topic
threads. The two arms are compared only inside matching groups, and the comparisons are combined into one
Mantel-Haenszel risk ratio: an average of the within-group comparisons in which a group that holds plenty of both
arms counts for more.

**Matching for M1b: similar subs (owner decision, Nov 30 2026, night).** Matching within the same sub left too
few threads. In the September development month, for the first primary target's posts, only 21 subs held both
spellings, so 31 of 313 invisible threads and 302 of 1,048 visible threads could be used. Threads are therefore
matched across **similar subs**. A matching group is: sub group x item type x thread-age bin x thread-size bin
(thread tolerance as in section 9.1). A **sub group** is the combination of three things, all fixed on development
data before the freeze:
1. **Mention-rate bin** of the sub for that target: rare, occasional or frequent (section 7.1). Three levels.
2. **Activity band**: the sub's comment count in the 28 days before the window, from the same per-sub counts the
   bins use: under 1,000; 1,000 to 9,999; 10,000 to 99,999; 100,000 or more. Four levels.
3. **Topic group**, five levels: politics and news; streamers, creators and internet drama; games; other
   entertainment, sports and culture; everything else, including names that do not say. Each sub is assigned by
   hand from its **name only**, on a sheet that shows no arm, no count and no outcome, under a written rule. A
   second labeller codes 20% and the agreement is reported. The assignment is finished before any M1b number for
   the pooled development windows is computed, and the table is frozen by sha256. A sub first seen in a test
   window is assigned the same way, before that window's outcome is computed. The five topic groups are provisional: the coarse
   cut of the shared-audience clusters of section 9.6, built from September 2026 only, may replace them by a dated
   owner decision before the freeze. (September's same-sub numbers had
   already been read when this rule was written; the sheet still shows nothing but names.)

**Owner decision, Dec 3 2026 (evening): a 27-day look-back for the window that starts Nov 17 2026, and only that
one.** Windows and look-back days are counted in UTC. The 28th day before Nov 17 is Oct 20 UTC, whose first four
hours are the end of the sealed reserve window (it ends at midnight Eastern, 04:00 UTC). A day that touches the
seal is never read. Told that this left every thread of that window unplaced, the owner chose "27 days": for that
window the mention-rate bin and the activity band use 2026-10-21 to 2026-11-16 UTC, and both counts are multiplied
by 28/27 before they meet the 28-day thresholds. Every other window keeps 28 days. October is read for this
look-back only (`m1_sep.py`, `SHORT_LOOKBACK`, `window_lookback`, `read_lookback_mentions`); no October item is
used and the seal guard is unchanged.

That gives at most 3 x 4 x 5 = 60 sub groups for each target; many will be empty. The bin and band are those of
the window of the thread's first qualifying reply. Feud subs stay excluded as before. The rule uses only the
filter output and dump fields. It uses nothing about accounts and no outside lookup.

**How the ratio is computed.** In each matching group there are n1 visible and n0 invisible threads, of which a
and b drew at least one outsider. The ratio is the sum over groups of a x n0 / (n1 + n0), divided by the sum over
groups of b x n1 / (n1 + n0). Every visible thread in a group that also holds an invisible thread is used; the
visible arm is no longer sampled down. A group with only one arm adds nothing, and its threads are counted as
unmatched. The interval comes from resampling whole subs, because threads in one sub are not independent. The
ratio is also shown by topic group and by mention-rate bin, as description.

**Same-sub check.** The earlier version, with the sub itself as the group, is still computed and reported beside
the similar-sub ratio. It needs at least 30 matched invisible threads; below that it is recorded as "not
available". If its interval excludes the similar-sub estimate, M1b is marked low confidence whatever it shows.

**What is given up.** Subs in one group are alike in size, topic and how much they mention the target. They are
not the same community. The similar-sub ratio is a weaker control for sub differences, accepted to get a usable
sample.

Where one thread has both spellings, replies before and after the visible token first appears are compared
within the thread, which holds the community constant.

**M1c (development period, pre-specified, not a test prediction).** The before/after around the **Jul 20, 2026**
spelling switch. The switch coincides with the July publicity of the search string, so a plain before/after mixes
"the spelling changed" with "more people started searching". Therefore: a difference-in-differences against the
placebo names, which had no switch; an event-study plot with the weeks before the date to show there was no
trend already under way; and a narrow window around the date. The specification is written and dated before the
June and July files are read (decision 5). It is reported as a development-period analysis at low confidence,
whatever it shows.

**Placebo dates for M1c.** The identical analysis is run at every other eligible date in the development period, and
the real date is ranked among them. Eligible: far enough from both ends of the development data to have a full window
on each side, and not within 7 days of a known publicity date. With 14 days each side and the reserve window sealed,
about 45 dates are eligible, but only about 3 do not overlap. Neighbouring dates share most of their data, so the rank
is reported as description, with the number of non-overlapping dates beside it, and not as a clean p-value. (Ranking
among the four placebo names alone cannot go below 0.20.) No conclusion is drawn from "no earlier trend seen": such
checks have low power. The length of the after-period is fixed before the files are read.

**M1d (secondary).** Adaptation: do outsider arrivals in dodge-spelling threads rise after the switch? Searchers
can learn the dodge spellings too, so M1 is always worded as "searches for the bare token".

**Known weaknesses.** Dodge spellings are used by one side, so their threads differ in tone and authorship: match
on stance where coded, and lean on the wrong-person arm, which has no tone difference. Wrong-person threads sit in
other subs with their own base rates: compare within sub. Exposure is not a yes/no flag: results are capped and
tilted to recent and popular items, so an old thread in a dead sub is reachable mainly by a New-sorted search.

The three invisible groups are written by different people. Dodge spellings come from one side; glued handles are
used mostly by the target's own community; near-miss typos are made by anyone. The near-miss group is the closest
thing here to a spelling assigned by accident, so it is the cleanest comparison and usually the smallest. Search
engines correct near-miss spellings more readily than the other two, so the near-miss group may still be reachable
from outside Reddit; a smaller gap there is expected and is not evidence against the search channel.

M1b now matches across similar subs, not within one sub (below). Subs in one group still differ in moderation,
culture and how outsiders are treated, so sub differences are controlled less well than before. The same-sub
version is kept as a check for that reason.

**The other-name rule in both arms (third review, Dec 4 2026; the predictions file governs).** A comment that
also carries the findable form of another listed name, or sits under a post that does, is left out of the
comment-unit arms of M1b, findable and unfindable alike (before, only the unfindable arm). In a made-up world
where such comments draw more outsiders, the one-arm rule scored a hit with no effect. The run counts, per arm,
the comments the rule leaves out (development rerun: 633 findable, 82 unfindable). The post-unit findable arms
(NE1/NE2, description only) still have no such rule.

**Data.** Already in the dump filter: broad matching keeps every spelling with its pattern tag. No extra cost.

### 8.3 Query fingerprint (search replay)

For any account: does its activity look like someone working through S1? Four measures per account-window, each
against all other accounts that mention the same target and against matched-volume mentioners.

- **(a) Query fit.** Of the account's comments outside the excluded subs, the share that are **direct** replies
  to a match-set item. Any thread about the target matches the keyword, so the weaker "in a thread with a match"
  version is nearly automatic; it is reported but not used.
- **(b) Exclusion signature.** The share of the account's target mentions that fall in the excluded subs, with a
  specificity check against placebo exclusion sets (other groups of four subs of similar size and mention
  volume). **Read only if step zero shows the exclusion operator works**, and never alone: people banned from
  those subs show the same pattern.
  Step zero confirmed the operator for post search on Nov 30 2026 and, in part 4 (Dec 4 2026, section 22), on the
  Comments tab: `subreddit:` found the test comments and `-subreddit:` removed them. Until part 4 was done the
  "following the string" reading of K6, Q1 and Q2 was limited to arrivals whose trigger is a **post**; that limit
  no longer follows from step zero. Part 4 was one made-up word in one test sub, searched twice (about 24
  minutes and about 6 hours after posting).
- **(c) Timing.** Whether the delay to a reply depends on how alive the thread is. Ordinary commenters almost
  never reach a dead thread; a searcher's delay does not care. The origin reply came 16 days late, so the measure
  is independence from thread activity, not speed.
- **(d) Wrong-person replies.** This is M1a, counted per account here.

**Query-fit rule:** at least 5 comments outside the excluded subs, and (a) and (b) both beyond the 99.9th
percentile of the baseline accounts. No fitted model.

**What cannot be rebuilt:** Reddit's ranking, sort order, result cap, indexing delay, and which results a searcher
scrolled to. Only the yes/no match set and the timing can be rebuilt.

**Limits.** Fitting a query says an account's activity is consistent with following a search. It does not say who
is behind the account, and several accounts fitting one query is not coordination. Accounts working from one
shared queue may *avoid* answering the same item twice, so "many accounts fit one query with almost no overlap in
the items they answer" is recorded as its own pattern (division of labour), and co-arrival is read two-sided.

## 9. Comparison groups and inflow routes

### 9.1 Comparison groups

| Group | What it controls for |
|---|---|
| **Same-thread others**: other accounts replying in the same threads | the thread and the sub |
| **Same-sub mentioners**: accounts naming the same target in the same bin without a hunting arrival | interest in the target |
| **Matched-volume mentioners**: accounts with the same number of target mentions in the window, matched 3:1 | how much they talk about the target |
| **Placebo names**: the whole pipeline run on Ludwig, xQc, Pokimane, Atrioc | how often anyone turns up late in a strange sub to talk about *any* named streamer |
| **Salience-matched placebo names** (section 9.3) | a home sub's ordinary interest in a name it discusses just as often |
| **Matched non-target threads** | the ordinary rate of late replies, and search-engine traffic |
| **Other targets and the opposite direction** | whether a finding is general or one-sided |

The placebo comparisons are the main protection against calling ordinary fan behavior a finding: people do search
for their favorite streamer's name. The claim is only ever "more than for a placebo name, and more than matched
commenters". Every method that held up in the literature compared the flagged behavior with the same measure on
ordinary users; the ones that did not read as suggestive at best.
Comparison groups themselves contain some real coordination, so their rates are upper bounds on innocent behavior, not
clean zeros.

**Matching tolerance for threads.** Wherever this design says threads are matched (sections 8.1 and 8.2): a
matched thread is in the same sub, has no token (or the other spelling, for M1b), and is the closest in creation
time among threads whose comment count just before the reply differs by at most 5 for threads of up to 25
comments, and by at most 20% above that. A thread with no comments is matched only to a thread with no comments.
Balance on size, age and depth is reported as standardized differences. Threads with no match inside the
tolerance are dropped and counted.

**Placebo audit.** A placebo is a comparison where the thing being tested should be absent. It is informative
only if it shares the main comparison's weaknesses and could have come out wrong. Each placebo here is one of
three kinds: a placebo *treatment* (the cause is switched off), a placebo *outcome* (an effect that should not
respond), or a placebo *population* (units that should not be affected). A placebo result is reported with its
power: the expected count in the placebo arm, and whether a bias the size of the main effect would have shown. A
placebo that could not have failed is reported as "no information", not as a pass. The power figures are filled
in from the development counts before the freeze.

| Placebo | Kind | Used by | If it comes out clean, it shows | It cannot show | Must be assumed |
|---|---|---|---|---|---|
| Placebo names (four) | population | K3, U1, C1, R1, M1a | late or out-of-place replies are not this common for any named streamer | that the targets' excess is hunting and not greater fame or controversy | the names share the targets' ambiguity, mention volume, sub mix and news exposure (fit table, section 6.1); none is itself hunted |
| Salience-matched names | population | D1 | a home sub's flow toward a name is not explained by how often it discusses the name | that the flow was organized | mention rate is the right measure of interest; the candidate list was fixed first |
| Search-invisible spellings (three groups) | treatment | M1b, M1d | topic interest alone does not bring the outsiders | which exact-match channel was used; who searched | invisible threads match visible ones in topic, tone, authors and exposure; similar subs are alike enough; other channels match as Reddit search does |
| Wrong-person threads, invisible spelling | treatment | M1a | the string, not the sub or the subject, draws the off-topic reply | that a program did it | step zero's matching rules hold for the surface used; threads are comparable within sub |
| Matched threads without the token | treatment | M1a, U1 | how often anyone raises the target unprompted, or replies late, in such threads | anything about threads that could not be matched | the matching tolerance captures exposure; search-engine traffic is equal in both |
| Placebo exclusion sets | treatment | K6, Q1, Q2 | avoiding four subs of that size is not ordinary | why the real four are avoided (a ban and a boycott look the same) | the sets are comparable in size, mention volume and hostility to the target |
| Placebo dates | treatment | M1c | a change of that size is unusual in time | that the spelling switch, not the same-day publicity, caused it | dates are comparable; overlapping windows are not independent |
| Placebo and random words | population | M2 | the word score does not flag everything | that a flagged word is hunted | frequency-matched words face the same exposure |
| Shuffled data (three chance models; group baseline) | treatment | C1, C2 | the test does not produce co-arrival or groups from volume and timing alone | that real excess is organized and not a swarm | the shuffle keeps everything innocent that matters (day, time of day, thread size) |
| Planted groups | positive control | C1, C2 | the smallest group the pipeline can see | that such groups exist | planted groups behave like real ones |
| Misspelled twin and no-keyword post | treatment | M3 | the string drew the reply | who replied or why | twin posts are otherwise identical and equally findable by browsing |

Placebos with small expected counts have little power, and a clean result there is stated as such: the placebo
name's wrong-person arm, placebo names in rare subs, the four names used as a ranking, and the placebo names'
invisible arm (in the September development month the four names had 11 invisible post threads in all).

### 9.2 Link-traced against untraced arrivals

Outsider inflow either follows a visible trigger or arrives with none. For each arrival, look in the 12 hours
before it (the span is set from the development lag profile **[dev]**) for:
- a crosspost of the thread, or a link to it in any post or comment anywhere on Reddit (from the dumps);
- a link to the thread, or its title, in a logged chat;
- the thread being read or called out in a stream transcript (text match on the title, hand-checked on a sample).

An arrival with any of these is **link-traced**; otherwise **untraced**. The link must be **earlier** than the arrival: a link that appears after arrivals began is recorded as "reactive" and does not make the arrival traced. Link-traced inflow should peak within
hours of its trigger; steady untraced inflow with no peak is the contrast. Sources: one primary target's stream
transcripts and Twitch chat, and the other's community chat (live log from Nov 3, 2026; an older archive where it
covers the dates).

**Read one way only.** A trace is evidence of a swarm route. No trace proves nothing by itself: the trigger may
have been on Discord, X, a group chat or a stream we do not log. Untraced inflow counts only in comparison (the
same share for placebo names, and for home-sub members arriving in non-target threads). The two targets do not
have the same sources, and the table says so, so that a gap in our logs cannot pass for a difference in behavior.

### 9.3 Directional, topic-specific flow

For a home sub H and an outside sub D: are members of H far more likely to appear in D's threads that mention the
target than in D's other threads, and is the reverse flow absent?

Fans of H care about the target, so some lift is expected. The control is **placebo names that H itself discusses
about as often**: names whose mention rate in H is within a factor of two of the target's, picked by that rule
from a fixed candidate list on development data, before any flow is computed. If the lift for the target is much
larger than for equally discussed names, interest alone does not explain it. A pre-period comparison and the
reverse direction are reported with it. "Member of H" = the account's home community under the rule in 9.4.

This shows targeted leakage. It does not show that anyone organized it.

### 9.4 M2: magnet words (discovery and a leakage map)

**Idea.** Instead of choosing keywords, score every word by how strongly its presence in a thread draws accounts
from distant communities, relative to other threads in the same sub. High scorers are candidate targets,
including ones nobody listed; where the outsiders come from is a map of leakage between communities. No published
paper does this per word, so it has to be validated.

**Definitions, with the review's fixes:**
- **Title and post-body words only.** Words in comments may have been brought by the outsiders themselves; words
  in the title and body exist before anyone arrives. This removes the reverse-causation problem.
- **Outsider = distance, not "a different sub".** An account's home community is where it has the most items in
  the look-back window; how far that is from the thread's sub is measured by overlap of commenters between
  communities, computed on development months and cut into bands. Where a sub uses Reddit's crowd-control
  feature, its collapse flag is used as a check on the definition.
  Items the account made within 3 days before or after the arrival being judged are left out of the look-back
  when its home community is decided (this also governs "Member of H" in section 9.3). Otherwise a burst of
  replies around the arrival can itself move the account's "home".
- **Pull of a word** = outsider share in threads of a sub whose title or body contains it, against other threads
  of that sub matched on size, age and date, pooled across subs, **with shrinkage for rare words** (log-odds with
  an informative prior) and a minimum number of threads and subs fixed on development data.
- **Null and error control.** Outsider labels are shuffled within sub x week x thread-size strata 1,000 times and
  every word rescored. Each word's score is divided by its own shuffle spread, so rare words cannot dominate. A
  word is reported only if its scaled score is above the 95th percentile of the **largest** scaled score across
  the shuffles (the maximum-statistic method: in each shuffle keep only the single highest word score, and ask
  whether the real word beats 95% of those). This controls the chance of even one false word at 5%. It is stricter
  than false-discovery control, so fewer words will pass. Only words that meet the minimum thread and sub counts,
  fixed beforehand, are tested. (Why not false-discovery control: 1,000 shuffles cannot give a p-value below
  about 1/1,001, and over 20,000 words that would need about 400 words tied at the minimum before any could
  pass.) The placebo names, common words and random names of similar frequency are shown beside the top list.
- **No circularity.** Scoring is frozen on development months. On test months the report gives the ranks of the
  pre-registered targets **and** the unexpected high scorers; the unexpected ones are hand-coded blind to score
  (what are they, is there a plausible innocent reason) before anything is said about them.
- **Privacy.** The filter output for M2 is every comment's thread, sub, time and author id, sitewide, with no
  text: a large personal-data table. Author ids are hashed with a salt **at filter time**, on the pod, so no raw
  id leaves it. The project's own salt is never copied anywhere, so M2 uses a separate salt made for this study
  (decision 7). Where per-thread counts by distance band are enough, only those are kept. A deletion date is
  written into the predictions file.

**Confounds.** Big events pull outsiders into everything (match on date; report with and without the top event
weeks). Threads that reach the front page draw outsiders whatever they contain (stratify on thread size, and on
the 36-hour score as an exposure measure only; see section 18).

**What it is for.** Discovery and the leakage map. It is **not** evidence of coordination: fans also flow to
topics they care about. New names it finds feed M1 and section 9.3 for windows not yet read, by dated addendum.

### 9.5 Three thread-level measures adapted from a published reply-attack study

**Status after the owner's decisions of Dec 1 2026 (section 22): P1 stands. TS1 is folded into section 9.6 and is
no longer a separate measure. RS1 is dropped. The TS1 and RS1 text below is kept as the record of what was
defined; it is not run.**

Approved directly by the owner on Nov 30 2026 (night); see section 22. They are reimplemented from the ideas in
Pote et al. 2025 (section 24). That study's code repository carries no licence, so **no code is copied**: the
ideas are used and cited, and everything here is written fresh. The study worked on Twitter with platform-labelled
operations; its scores were measured on balanced data and fell sharply across campaigns, and its authors warn
against use "without thorough human verification". None of the three measures below is evidence of coordination
or automation, none is a kind of evidence in section 10.4, and none was in the primary set when written (for P1 see the Dec 1 2026 status below).

**P1. Same-poster contrast (descriptive as written; conditional primary as P1-NE, below).**
- *Idea.* Hold the poster fixed. Take people who, in the same period, made both a post that names the target and
  posts that name nobody on our lists, and ask whether the naming posts draw outsiders more often. The published
  study used the same author's other posts as its control in the same way.
- *Eligible poster.* An account that, inside one 14-day window, made at least one **target post** (title or body
  contains the visible token, primary tier cell, on-topic) and at least one **control post** (title and body
  contain no target and no placebo name at any tier, tier D and X included), both outside the feud subs. Deleted
  authors, the utility-bot list and mod-distinguished posts are dropped. At most 5 target and 5 control posts per
  poster are used, drawn at random with the frozen seed, so that heavy posters cannot dominate.
- *Pairing.* Primary version: target and control posts by the same poster **in the same sub**. Second version,
  reported beside it: same poster, any sub, with the sub group of section 8.2 as an extra matching term.
- *Outcome and unit.* The unit is the thread. The outcome is whether the post drew at least one top-level comment
  from an outsider (an account new to the sub) within 7 days. Every count is printed with the posters, threads
  and outsider accounts behind it and the top poster's share (section 16).
- *Statistic.* A Mantel-Haenszel risk ratio (section 8.2) with the poster (or poster x sub) as the matching group:
  naming posts over control posts. Interval by resampling posters. The same ratio is computed for the placebo
  names (placebo-named posts against the same poster's control posts). The reported contrast is the target's
  ratio divided by the pooled placebo ratio.
- *How it relates to M1b.* M1b holds the topic fixed and varies whether search can see the thread. P1 holds the
  poster fixed (their style, their followers, their usual subs) and varies whether the target is named. So P1
  controls a different confound, and it does **not** separate search from topic: a post that names the target is
  also about the target, and fans come for the topic. P1's ratio is a ceiling on the search effect, not a measure
  of it. The placebo comparison says only whether the name effect is larger than for other named streamers.
- *Data.* Not in the current filter output: control posts are not keyword matches, so neither they nor their
  replies are kept. P1 needs a separate pass over the kept raw files for the eligible posters' posts and the
  top-level comments on them (ids, times, sub, hashed author; no text). That pass collects a slice of account
  history, so it follows section 17: ids hashed where filtered, aggregate output only, nothing per account
  published. It needs the owner's go-ahead before it is run (section 23).
- *Minimum sizes.* At least 30 eligible posters and 100 threads of each kind; the placebo ratio needs the same.
  Below that, counts only.
- **P1-NE: the natural-experiment version (CONDITIONAL PRIMARY, owner decision Dec 1 2026).** P1 as written cannot
  be primary, because naming the target changes the topic as well as what search can find. A version that holds
  the topic constant and lets only searchability change **becomes primary when its natural-experiment design is
  written and frozen before test data is read**. Until then it is not primary and the primary set is M1b alone.
  The design is being informed by a literature and design search that was running when this was written. What it
  must contain:
  - **A dated change in searchability with the topic held constant.** The leading candidate is the appearance of
    the S1 string among the search box's suggestions (first archived Jul 5, 2026): the same poster's
    target-naming posts against their control posts, before and after, against the same before-and-after for
    placebo names.
  - **An answer to the publicity problem.** The known dates (Jul 5, Jul 20, Sep 21) are also publicity dates, so
    interest in the topic moved on the same days. The design must say what separates the two, or say that it
    cannot.
  - **An answer to the dating problem.** "First archived" is not "first appeared". The design must say how the
    date is fixed and what a wrong date would do.
  - **An honest statement of what has been read.** Those dates lie in development months, and P1's pooled
    development numbers for those months have been read. A before-and-after there is a development-period
    analysis like M1c unless the design shows that its own contrast was not computed before it was frozen, or it
    rests on a change that falls in data not yet read.
  - Placebo dates, the exact test, the minimum sizes and r0, as for any primary (section 16).
- **NE2, "Misprint": regular commenters as a control for M1b (DESCRIPTION; owner go Dec 2 2026).** Asks whether an accidental
  unsearchable spelling costs outsider commenters more than it costs regulars. Regulars do not need search to find
  a post in their own sub, so if the spelling lowers both alike, the M1b gap is "this post interests people less",
  not search. It adds no dated change, so it is **not** P1-NE and joins no primary set; it counts in no scorecard.
  - *Unit and arms.* Post unit only (a post's direct replies are its top-level comments). Visible arm `vis_on` as
    M1b. NE2's own invisible arm: glued, misspelt and split spellings, no dodge spelling (dodges are deliberate and
    start Jul 20 from one side). M1b's pooled arm and the dodge spellings alone are reported beside it, never pooled
    into NE2's arm.
  - *Outcomes.* Outsider: M1b's (at least one direct reply within 7 days from an account new to the sub, 28-day
    look-back). Regular: at least one direct reply within 7 days from an account not new to the sub. Same drops as
    M1b; replies whose status is unknown are left out of both.
  - *Estimate.* Mantel-Haenszel risk ratio visible over invisible for outsiders, the same for regulars in the same
    matching groups, then the first over the second (above 1: the spelling costs outsiders more). Interval by
    resampling whole subs, the same draws for both outcomes, 2,000 draws, M1's seed.
  - *Matching levels.* Same sub, and M1b's similar-sub groups (section 8.2). The headline level is the same sub if
    it holds at least 30 matched invisible threads, else the similar-sub groups if they do; below 30 at both,
    counts only. The same-poster level of the Dec 1 draft is dropped: September had 21 subs holding both spellings.
  - *Declared headline* (before any regular number was computed): Hasan, S1 exclusions, post unit, NE2's own arm,
    at the headline level. Placebo names are computed the same way and expected to be "counts only".
  - *Dropped from the Dec 1 draft as bloat:* the count version (accounts per thread, capped), the balance table and
    the label shuffle. The regulars are the control; the rest adds tables without changing what it can show.
  - *What has been read.* Development months Jul-Sep only (pooled E3-W3, as M1b's development number). The
    outsider half is M1b's development contrast and has been read; the regular half had not been computed.
  - *What it cannot show.* Not who searched. Regulars rule out "the post interests members less", **not** "the post
    travelled less far in feeds that reach non-members" (home feeds reach subscribers, popular feeds reach
    outsiders). Outside search engines correct typos, so it speaks only to Reddit's own search. Lurkers count as
    outsiders. Code: `scripts/kwstudy/m1_sep.py` (`NE2_*` constants, `ne2_block`).
  - *Noted Dec 4 2026.* On posts the cut of section 8.2 is on the invisible arm only (a findable post's thread is
    findable from its start). With no effect both of NE2's ratios are therefore lifted above 1; only the first over
    the second can be read, and only if outsiders and regulars reply at the same times. NE1 below uses the same two
    arms: each of its ratios carries the same lift, and its before-and-after comparison removes it only if the cut
    falls as often in both periods. The comment-unit version scored as M1b has the cut in both arms.
- **NE1: before and after first publicity of the S1 string (DESCRIPTION; owner go Dec 2 2026).** The owner fixed
  the event as **first publicity, Jul 5 2026, 00:00 US Eastern** (first archived sighting; the date the string
  "appeared" is unknown, so this is a publicity date, not an onset date). Asks whether searchable spellings pulled
  further ahead of accidental unsearchable ones in drawing outsiders after that day, more than they did for
  regulars. Not P1-NE: publicity moved interest in the topic on the same day, which this cannot separate from
  search. Counts in no scorecard.
  - *Unit, arms, outcomes.* As NE2: post unit, Hasan outside the eight feud subs, `vis_on` against NE2's
    accidental arm (no dodge spelling), outsider and regular outcomes within 7 days.
  - *Windows.* Before Jun 20 - Jul 3, after Jul 6 - Jul 19 (14 days each); Jul 4 and Jul 5 dropped (discovery
    days); the after window stops before the Jul 20 publicity and spelling switch. Weekly description from 4 weeks
    before to 2 after, 7-day bins from the event day.
  - *Estimate.* Mantel-Haenszel risk ratio visible over invisible within each sub, per period and outcome; then
    (outsider after/before) / (regular after/before). Interval by resampling whole subs, jointly over both periods
    and both outcomes, 2,000 draws, M1's seed. Same-sub matching only: M1b's similar-sub groups need the 28 days of
    mention counts before each window, and May was never filtered. At least 30 matched invisible threads in each
    period, else counts only.
  - *Month-end gap fixed.* June posts from Jun 23 (UTC) have their 7-day replies partly in the July dump, which the
    June filter never read. One extra pass over the July 2026 comments dump, run on the owner's PC Dec 2 2026,
    kept every direct reply to those posts (`dumps\kwstudy\2026-06_julreplies`, sha256-checked). With it, June
    posts are eligible up to the month's end; comment items keep the 7-day rule.
  - *Placebo dates.* Every day whose two 14-day windows fall on item days that all have outcomes, not within 7
    days of Jul 5, Jul 20, Aug 6 or Sep 21. Point estimates and the real date's rank, as description; the windows
    overlap heavily, so they are not independent.
  - *Declared before any NE1 outcome was computed:* the estimate above for `post|hasan|feud8`. A counts-only look
    (threads per arm per week, no outcomes) was done first: 83 accidental-invisible posts before, 59 after.
  - *What has been read.* June items never entered the pooled M1 run; July items did. No before-and-after
    contrast had been computed.
  - *What it cannot show.* Not that anyone used the string; not the effect of searchability (the event is
    publicity). It leans on the accidental arm carrying the publicity interest as much as the visible arm, which
    is doubtful because different people write the two. One event, a small arm, two weeks each side: low
    confidence whatever it shows. Code: `m1_sep.py` (`NE1_*` constants, `ne1_block`, `--next-replies`).

**TS1. Reply-timing shape. FOLDED into section 9.6 on Dec 1 2026; not a separate measure.** Its six statistics
are now computed for each wave's thread as part of the wave description. The visible-against-invisible and
target-against-placebo comparisons defined below are not run as a measure of their own. Text kept as the record:
- *Idea.* For each thread, look at when the direct replies came: how long after the item, and how closely
  bunched. Reddit records each comment's time to the second.
- *Eligible thread.* A trigger item (a post, or a comment for the comment unit) with at least 5 direct replies
  within 7 days. Two series are built: the **delay** from the item to each direct reply, and the **gap** between
  consecutive direct replies in time order.
- *Statistics, fixed in advance (six per thread).* Median delay; interquartile range of the delay; median gap;
  smallest gap; share of gaps under 10 minutes; and burstiness of the gaps, (s - m) / (s + m) with m the mean gap
  and s its standard deviation (near -1 for evenly spaced replies, near 0 for random arrival, toward 1 for
  bursts). The delay statistics are also given for outsider replies alone. The published study used twelve
  summary statistics; means, maxima, skewness, kurtosis and an entropy of raw values are left out because they
  are unstable with a handful of heavy-tailed gaps.
- *Comparisons.* Visible against invisible threads inside the matching groups of section 8.2, which include
  thread size, and target against placebo names. For each statistic the report gives the two distributions and
  the chance that a visible thread's value exceeds a matched invisible thread's, with an interval from
  resampling subs. No hit or miss is declared: twelve comparisons are made, so this is description.
- *What it cannot show.* Not automation: alert tools make people fast, and this design dropped timing as an
  automation test (section 2); this is a thread-level description and does not reopen that. Not coordination:
  busy threads have short gaps whoever is in them. And not the core behavior: a lone late reply in a dead thread
  has no gaps, and threads with fewer than 5 direct replies are left out. The results state what share of
  threads in each arm was eligible. Replies removed before first collection are missing.
- *Data.* Already in the filter output. Reply rows without text still carry time, parent, thread and author, so
  every kept direct reply is used.
- *Minimum sizes.* 30 eligible threads in each arm for a comparison; below that, counts only.

**RS1. Within-thread reply similarity. DROPPED on Dec 1 2026; not run.** Reasons: a first look on the September
development month gave values near zero, and the measure overlaps the co-text work (section 22). Text kept as
the record:
- *Idea.* Within one thread, how alike are the direct replies to each other? In the published study, similarity
  between a replier's replies and other repliers' replies under the same post was the most useful replier
  feature.
- *Eligible thread.* At least 5 direct replies that have text, each of 8 or more words after cleaning (quoted
  lines, links and markup removed; every target and placebo name masked, as in section 7.3), from at least 5
  different accounts (an account's first reply only). At most 50 replies per thread, drawn with the frozen seed.
- *Score.* Cosine similarity between every pair of those replies, with the claim-index model
  (all-MiniLM-L6-v2, section 10.1), because the co-text cutoff was set on that model and does not carry over to
  the off-context model of section 7.3. Summarised per thread by four fixed statistics: median, interquartile range, 90th
  percentile, and the share of pairs above the co-text cutoff (the calibrated cutoff of the co-text decisions in
  section 22; until that calibration exists the inherited 0.85 is used and marked provisional). Replies in one
  thread are alike simply because they share a subject, so each statistic is also given as a difference from a
  baseline: pairs of replies drawn from different threads of the same sub.
- *Comparisons.* Visible against invisible threads inside the matching groups of section 8.2; target against
  placebo names; and, within a thread, pairs of outsiders against pairs of regulars. Reported as in TS1. No hit
  or miss is declared.
- *Limits, tied to the co-text decisions.* An embedding scores two replies as alike when they are about the
  same thing, whether they agree or contradict each other. So high similarity means "same subject", not "same
  side" and not "same claim". A stance second stage is applied here only if the co-text calibration adopts one,
  and a sarcasm score is a review flag only. A change of embedding model means recomputing. High similarity is
  what fans, a pile-on and a campaign all produce: **it is not evidence of coordination on its own**.
- *Coverage.* Only replies kept with text can be scored: replies to items whose only match is a generic first
  name are kept without text and are left out, as are removed bodies and short replies. The results give, for
  each arm, the share of direct replies that had usable text and the share of threads that were eligible.
- *Minimum sizes.* 30 eligible threads in each arm; below that, counts only.

### 9.6 Wave attribution: Fault Line (one-month sitewide pass; description only)

Approved by the owner on Dec 1 2026 (early); see section 22. **This section makes no prediction and gives no
verdict on any hypothesis.** It describes. Nothing in it is a primary, a former secondary, or a kind of
evidence in section 10.4, and no label below says that anyone searched, coordinated or automated anything.

**Why.** Two development numbers leave the main question open. The pooled M1 contrast for July to September came
out at 1.12 (interval 0.91 to 1.41): searchable spellings did not clearly draw more outsiders than unsearchable
ones. The same-poster contrast P1 came out at about 1.25 to 1.30 over placebo names, and P1 cannot separate topic
from search. So the question here is plainer: **when a wave of outsiders arrives in a thread, what came just
before it: a link, a stream or chat mention, nothing visible but a searchable name, or nothing visible at all?**

**Which months.** One pass over one month's dump at a time. **September 2026 first** (owner decision, Dec 1 2026;
it replaces May 2026, for which there is no stream or chat data). **September is a development month, and it has
already been looked at**: the M1 and P1 development numbers above include it. So this first pass is description
of data that is not fresh, and nothing it shows can be offered as a confirmation of anything. Later months only
by a dated owner decision. Never the sealed window (Oct 6-19, 2026). Never Nov 17, 2026 or later, and never
December, until those tests are scored. The outsider flag needs a 28-day look-back, so a month's pass also needs
the month before it indexed (August for September); days without a full look-back are not read.

**What the pass produces, and the five analyses.**
1. **Link map.** Every post or comment, sitewide, that points at a Reddit thread, with its time: crossposts, post
   links, and thread URLs or thread ids inside post bodies and comments (all the usual address forms). One row
   per pointer: where it was, when, and which thread it points to.
2. **Outsider arrival timing.** For every thread, when each outsider (an account new to that sub, section 7.1)
   first commented. An **arrival** is an account's first comment in a thread while it is new to the sub. From this, hourly counts of distinct outsider accounts per sub and per thread. For each wave's thread it also
   gives the timing statistics that were TS1 (section 9.5), now part of the wave description: the delay from the
   thread's post to each outsider arrival in the wave (median and interquartile range), and the gaps between
   consecutive outsider arrivals (median, smallest, share under 10 minutes, and burstiness, (s - m) / (s + m)
   with m the mean gap and s its standard deviation). They describe the shape of a wave. They are not an
   automation test and are not evidence of coordination.
3. **Shared-audience map and sub clusters.** How much two subs share an audience, measured as account-days: days
   on which the same account commented in both. Subs are then grouped into clusters by that overlap (rule below).
4. **Account footprints and roamers.** For each hashed account, the subs it appeared in, by day. A **roamer** for
   a name is an account with arrivals in at least 3 sub clusters other than its home cluster in the month, at
   least two thirds of which are replies in threads where that name was already written ("already written" means
   the search-visible token only; an invisible spelling does not count). An account's home cluster is the cluster
   holding at least 40% of its items, and it needs at least 5 items; otherwise it has none. The roamer rate is
   computed the same way for every target and every placebo name, and always shown side by side.
5. **Deletion and removal.** For every thread, the share of comments later self-deleted and the share removed by
   moderators, as the re-read fields record them. A wave's thread is compared with the 10 threads in the same sub,
   with no wave, that are nearest to it in size and time.
6. **Stream join (on the server, not on the pod).** Wave times are set beside the stream timelines of section
   9.2. **For September 2026 the only source is the Hasan stream archive.** No chat log covers September (the
   community chat log starts on Nov 3, 2026), so the chat rules below are defined but not used in this pass. The join is by thread and time only. No chat account is ever matched to a Reddit
   account.

**What a wave is.** Fixed before the first month is read, and taken from the brigade alarm and its deep dive:
- For each sub with at least 1,000 comments in the month, the expected number of distinct outsider accounts in
  each hour comes from the sub's own level and its hour-of-day and weekday-or-weekend pattern, fitted on the
  month's other days.
- A **peak hour** has at least 5 distinct outsider accounts and is above the 99.9% point of that expectation
  (the alarm's rule).
- **Sub-wide onset (kept as information only).** Walk back from the peak hour, at most 12 hours, for as long as
  each hour's outsider accounts are above its expectation. The earliest hour of that unbroken run is the sub-wide
  onset. The wave ends the same way going forward. When a later peak falls inside an earlier wave, the two are
  one wave.
- **The wave's thread** is the thread with the most distinct outsider accounts in the wave, and it must have at
  least 5. A wave with no such thread is counted as "spread over threads" and not labelled.
- **t0, the start of the wave in its thread** (the deep dive's thread-level rule, adopted Dec 1 2026): the
  earliest time, at or after the thread's post was created, at which the thread has received at least 5 distinct
  outsider accounts within 30 minutes. t0 is the first of those arrivals. The sub-wide onset is not used for
  timing, because a development rerun showed it can fall before the post itself exists. A wave whose thread
  never reaches 5 outsider accounts within 30 minutes has no t0 and is labelled "insufficient data".
- With a 99.9% cut, about 1 in 1,000 eligible sub-hours is a peak by chance alone. That expected number is
  printed beside every count of waves; the 5-account floor removes most of it in small subs.

**What "before" means.** A trigger counts only if it falls in the 12 hours before t0. For Reddit links it must
be at or before t0 exactly, since both times come from the same clock. For chat messages it may be up to 2
minutes after t0, and for stream transcripts up to 10 minutes after, to allow for clocks and transcript timing
that do not line up exactly. A trigger that first appears later than that is recorded as "reactive" and does not
count (section 9.2).

**What counts as a stream or chat mention.** A chat message that contains the thread's address or id; or the
thread's title (at least 6 words in a row, case and punctuation ignored) written by at least 3 different
chatters; or the same 6-word title match in a stream transcript. A stream merely being live is recorded as a flag
and is not a mention. Title matches are checked by hand on a sample.

**Wave labels, fixed in advance.** Each wave gets exactly one, the first that applies:

| Order | Label | Rule |
|---|---|---|
| 1 | **insufficient data** | t0 is within 12 hours of the start of the usable data; or the thread has no t0; or the hours involved fail the completeness check (an hour fails when its comment count is below half the median of the same hour in the month's other weeks); or the thread hit the comment cap without the pre-cap fields (section 7.2) |
| 2 | **link-traced** | at least one Reddit pointer to the thread in the link map, before t0; a pointer written inside the wave's own thread is not a trigger |
| 3 | **stream-traced** | no Reddit pointer, but a stream or chat mention before t0. **In the September 2026 pass this covers Hasan streams only**: there is no chat source for the month, and no stream source for any other target or placebo name |
| 4 | **search-reachable only** | no trigger seen; a search-visible name token was in the thread's title or body before t0; and at least half of the outsider accounts in the sub-level wave are roamers for that name (the share among the thread's own arrivals is recorded beside it) |
| 5 | **untraced** | none of the above |

Recorded beside the label, never changing it: whether a stream mention was also present for a link-traced wave;
the share of the wave's accounts that had been active in the linking sub (the sub of the earliest trigger); the delay from trigger to t0; whether
streams and chats were covered at all on that day (if not, the wave is shown as "stream not covered" within its
label); and whether the thread was among the busiest 1% of its sub that month. Because only one target has a
stream source, a wave about any other name can never be stream-traced; tables say so, so that the gap cannot be
read as a difference in behavior.

**Reading the labels.** "Link-traced" and "stream-traced" say a visible pointer came first. They do not say the
pointer caused the wave. "Search-reachable only" says that no pointer was seen, that search could have found the
thread, and that the arrivals look like roamers. It does not say anyone searched. "Untraced" proves nothing: the
pointer may have been somewhere we cannot see.

**Sub clusters: how they are fixed and frozen.** Built once, from September 2026 only (owner decision, Dec 1
2026), on the owner's own computer. September is a development month whose M1 and P1 numbers have been read. The
clustering uses only who commented where, never an outcome, so it cannot be tuned to a result; but it is not
built on untouched data, and this is said wherever the clusters are used.
- Subs with at least 200 active accounts in the month enter. The likeness of two subs is the cosine between their
  account-day vectors.
- Subs are joined by average-linkage hierarchical clustering on that likeness. One tree gives two cuts. The
  **fine cut** is the number of clusters between 10 and 40 with the best average silhouette (the smaller number
  on a tie); it is the "home cluster" used in reporting. The **coarse cut** is 6 groups from the same tree.
- A smaller sub with at least 30 active accounts joins the cluster of the sub it is most like; below 30 it is
  "unclustered".
- The table (sub, fine cluster, coarse group), the code version and the seed are frozen by sha256. Clusters get
  neutral numbers, and plain-language names are added afterwards without changing membership.
- **Use in M1b.** The coarse cut may replace the provisional five topic groups in the similar-sub rule of section
  8.2, but only by a dated owner decision before the freeze. That gate matters more now that M1b is the single
  primary: clusters built from a development month would then shape the primary's matching, and the decision
  must say so. Until then the topic groups stand. If it replaces
  them, both versions are run once on development data and reported.
- **Built Dec 1 2026; frozen table sha256 `1af92097a1f8890306056649aa0e0dfe54c1f8ab83806fdbf4b02bc0032125cf`.**
  The clusters are weak: the best fine-cut silhouette is 0.0003 (k = 40), the three largest fine clusters hold
  17,988, 11,688 and 7,824 of the 49,113 entering subs, and the coarse cut puts 49,105 of them in one group. Owner
  decision (Dec 1 2026): keep them as frozen, no new clustering method; the coarse cut does not replace the topic
  groups in M1b. Reports that split by home cluster say the clusters are weak.
- **When clustering is rebuilt** (owner, Dec 1 2026; written before any attribution result was read). Only if
  (a) in a reported month, at least 20% of the arriving accounts in waves on threads naming a target are flagged
  "account with a home cluster elsewhere", or (b) the five topic groups fail the similar-sub check of section 8.2 on
  development data. Better-looking tables are not a reason. A rebuild needs a new method written here and frozen by
  sha256 before it runs, a development month only (never a test window), judging by cluster quality only (never by
  its effect on results), and a dated owner decision before it is used.
- **Sub clusters, version 2 (candidate; owner decisions Dec 2 2026; written before the method ran on any data).**
  Condition (a) was met on the September 2026 attribution: in waves on threads naming a target, 4,275 of 16,882
  arriving accounts (25%) had a home cluster elsewhere. The method below is the rebuild. It is a candidate: no wave
  program reads its table, and it is used only if every check of the acceptance test passes **and** the owner gives
  a dated decision. Until then, and if it fails, version 1 stays.
  - *Input and entry rules:* as version 1 (September 2026 first-seen index; subs with at least 200 active accounts
    enter; 30-199 attach by the version 1 rule; under 30 unclustered).
  - *Accounts used:* every account active in 2 to 100 entering subs in the month (11.2 million in September; one
    sub carries no overlap, and above 100 is mostly automation). No sampling.
  - *Likeness:* C is the number of accounts used that were active in both subs. Each sub's total overlap is r. The
    likeness matrix is C divided by the square roots of (r + tau) of the two subs, tau being the mean of r
    (regularised spectral clustering, Qin & Rohe 2013). It asks how far two subs' overlap sits above what their
    sizes predict, which is what takes the giant general subs out; one shared account between two small subs counts
    for little. An earlier draft used pointwise mutual information on a 3-million-account sample; it was dropped
    before anything ran, because the full table does not fit the server and PMI overweights single shared accounts.
  - *Sub vectors:* each sub's row in the 100 leading eigenvectors of that matrix, each eigenvector multiplied by
    the square root of its eigenvalue, the row scaled to length 1.
  - *Clusters:* spherical k-means with 40 clusters (fixed, the count of version 1's fine cut; 20 seeded restarts,
    lowest total distance kept). The 40 centres are clustered again into 6 coarse groups, weighted by size (1,000
    seeded restarts). Neutral numbers, ordered by each cluster's first sub in name order.
  - *Acceptance test (cluster quality only; every check must pass):*

    | # | Check | Pass line |
    |---|---|---|
    | A1 | Share of entering subs in the largest fine cluster | at most 15% (version 1: 37%) |
    | A2 | Mean cosine silhouette on a seeded sample of 20,000 entering subs, in the version 2 vectors | at least 0.05, and above version 1's fine clusters scored on the same sample and vectors |
    | A3 | The accounts used are split into two disjoint seeded halves and each half is rebuilt in full | adjusted Rand index at least 0.5 |
    | A4 | Rebuilt on August 2026 (development month) | adjusted Rand index at least 0.4 on subs entering in both months |
    | A5 | Blind face check: 20 seeded subs are drawn for each version and the cluster each sits in is shown as its 5 largest subs plus 5 seeded others, names in alphabetical order, items shuffled, version hidden. Two raters (a Claude instance with no knowledge of the study, and Gemini; public sub names only) answer "one recognisable audience: yes or no" | version 2's yes-share (per draw) at least 20 points above version 1's, for both raters |

    Drawing subs, not clusters, weights each cluster by its size: version 1 has a few giant clusters and many tiny
    ones, and tiny clusters look coherent for trivial reasons.
  - *Reported, not used:* the silhouette on the A2 sample for 10, 20, ... 100 clusters (5 restarts each), so that a
    natural cluster count, if the data has one, is visible. Using another count needs a new dated decision.
  - *If it fails:* version 1 stays, the failure is reported, and no other method is tried on September without a
    new dated owner decision. *If it passes and is adopted:* a new wave-constants version by a dated addendum; home
    clusters, roamer flags and account types are recomputed and reported beside the version 1 results, which stay
    the record of the first run.
  - Every setting, seed and pass line is in `scripts/kwstudy/waves/cluster2_constants.py`, **version 1, sha256
    `412308d4cb8c68446c2af1bf9c3bf5e43e79d75721731fd935ed2de1370bdd3b`**; `wv_clusters2.py` checks it before opening any data and
    takes no flags. Tests on synthetic data: `test/test_kwstudy_clusters2.py`. An independent review of the code
    comes before the run.
  - **Addendum, Dec 2 2026 (before any run; owner decision: Dec 2 2026, ~8:10 AM ET, owner chose "Weight accounts (Recommended)" when asked which version to run).** Version 1 of
    these constants (sha256 `412308d4cb8c68446c2af1bf9c3bf5e43e79d75721731fd935ed2de1370bdd3b`) counted every account
    once per pair of its subs, so an account active in k subs carried weight k(k-1). Measured on September 2026 before
    any clustering ran: accounts in 21-100 entering subs are 8% of the accounts used but made 78% of all overlap;
    accounts in 2-5 subs are 63% of accounts and made 2.6%. Version 2 weights each account by 1/(k-1) (Newman 2001's
    rule for projecting a bipartite network), which brings those shares to 38% and 24%. Nothing else changes. Constants
    **version 2, sha256 `df8894a05a3a332604350b083d53cbce04e7cfd39d93739da08bb2ecf9d344c8`**. The literature review behind it is in the private research notes.
  - **Result and adoption, Dec 2 2026.** Run on September 2026 (1,601 s): A1 largest fine cluster 8.8% (pass); A2
    silhouette 0.352 vs version 1's -0.154 in the same space (pass); A3 split-half ARI 0.724 (pass); A4 August ARI
    0.685 (pass); A5 yes-share version 2 vs version 1: Claude rater 30% vs 0%, Gemini rater 55% vs 0% (both pass).
    Table sha256 `844d4f750df594bf70e8ed6eab1980e1541810409759616685d0dbf5bee0d8ce`. The owner said "yes" to adoption
    after seeing A1-A4 and before A5 was scored, recorded as conditional on A5 passing; A5 passed, so **version 2 is
    the sub-cluster table** for the wave attribution from here on. Version 1 results for September stay as the record of
    the first run; version 2 results are reported beside them. Note on A5: the Gemini job's file write was held by its
    plan mode and never reached disk, so its ratings were taken verbatim from its own saved session (complete, 22
    lines, written before any score existed).

**How it is reported.** Counts and shares of waves by label, for threads naming a target, a placebo name, a
wrong-person match, or no listed name; the same split by the home cluster of the arriving accounts and by account
type (roamer for a target, roamer for a placebo name, account with a home cluster elsewhere, account with too
little history to have one, account first seen in the look-back; these are flags that can overlap, not exclusive
groups, so their shares need not add to 100%); delays from trigger to t0; the wave timing statistics by label; deletion and removal
rates by label against matched threads with no wave; the expected number of chance waves; and coverage. Every
figure for a target is shown beside the same figure for placebo names.

**Everything is hard-coded (owner instruction, Dec 1 2026).** Every rule, threshold, window, label definition,
clustering setting and seed in this section is a fixed constant. It is written here **and** in one constants
module in the code, and nowhere else.
- The programs take only three kinds of argument: input paths, output paths and the month. There are no
  command-line flags, environment settings or configuration files that change a rule or a number.
- The constants module carries a version number. Its sha256 is recorded in this design (section 22) by a dated
  entry when the module is first committed. Every program checks that hash when it starts and **refuses to run**
  if it does not match. The pass may not run before the hash is recorded.
- A constant is never edited in place. Any change is a dated addendum to this design plus a new version of the
  constants module with a new recorded hash; the old version stays in the history.
- Every output file carries the constants version and hash it was made with. Outputs made under different
  versions are never mixed in one table.

The constants, **version 2** (Dec 1 2026). Version 1, fixed earlier the same day, named May 2026 and timed waves
from the sub-wide onset; it was never run. **Constants module version 2, sha256:
`14ff2506bb1d04ed9906f217270250eee5b03ee9437405046b983014f6c69307`** (recorded Dec 1 2026, section 22; module `scripts/kwstudy/waves/wave_constants.py`, commit 87953e1).

| Constant | Value |
|---|---|
| Look-back for "new to sub" | 28 days |
| Smallest sub that gets an expectation | 1,000 comments in the month |
| Expectation | sub level x (hour of day x weekday or weekend), fitted on the month's other days |
| Peak hour | at least 5 distinct outsider accounts, and above the 99.9% point of the expectation |
| Sub-wide onset and end (information only) | walk at most 12 hours while outsider accounts are above expectation; a later peak inside an earlier wave merges into it |
| t0 (start of the wave in its thread) | earliest time at or after post creation with at least 5 distinct outsider accounts within 30 minutes |
| Arrival | an account's first comment in a thread while new to the sub |
| Wave's thread | most distinct outsider accounts in the wave; at least 5 |
| Trigger window | 12 hours before t0; a pointer inside the wave's own thread is not a trigger; the linking sub is the sub of the earliest trigger |
| Tolerance after t0 | Reddit pointer 0 seconds; chat message 120 seconds; stream transcript 600 seconds |
| Title match | 6 words in a row, case and punctuation ignored |
| Chat title mention | at least 3 different chatters |
| Label order | insufficient data; link-traced; stream-traced; search-reachable only; untraced |
| "Search-reachable only" | visible token in title or body before t0; at least half of the outsider accounts in the sub-level wave are roamers for that name; the thread-level share is recorded beside it |
| Roamer | arrivals in at least 3 sub clusters other than the home cluster in the month; at least two thirds in threads where the name's search-visible token was already written |
| Home cluster | at least 5 items, with at least 40% in one cluster; otherwise none |
| Completeness | an hour fails below 0.5 x the median of the same hour in the month's other weeks |
| Deletion comparison | the 10 nearest threads in the same sub with no wave |
| Account types | overlapping flags, not exclusive groups |
| Stream sources, September 2026 | the Hasan stream archive only; no chat source |
| Wave timing statistics | post-to-arrival delay: median, interquartile range; gaps between consecutive outsider arrivals: median, smallest, share under 600 seconds, burstiness (s - m) / (s + m) |
| Busiest-thread flag | top 1% of the sub's threads by comment count in the month |
| Sub enters clustering | at least 200 active accounts in the month |
| Small sub attaches | at least 30 active accounts; otherwise unclustered |
| Likeness | cosine between account-day vectors |
| Clustering | average-linkage hierarchical |
| Fine cut | number of clusters from 10 to 40 with the best average silhouette; smaller number on a tie |
| Coarse cut | 6 groups |
| First month read | September 2026 (with August indexed for the look-back) |
| Clustering month | September 2026 only; run on the owner's computer |
| Hashing and retention | footprint and activity tables use the study salt, so that they join with the first-seen index; both are deleted 90 days after the run |
| Random seed | one fixed integer, written in the constants module and recorded with its hash |
| Smallest cell shown | 5 accounts; below that, "under 5" |
| Months never read | Oct 6-19, 2026; Nov 17, 2026 onward and December until scored |

**Privacy.** The footprint table is a large table of personal data, like the M2 output (section 9.4), and is
handled with the same care: author ids are hashed on the pod with the study salt (the same one as the first-seen
index, so that the two can be joined), the footprint and activity tables are deleted 90 days after the run, and
only aggregates leave them. No account is listed, labelled or described. A cell with fewer than 5 accounts is
shown as "under 5". Being a roamer is a statistical description of a pattern and is never attached to an account
in any output.

**Limits.**
- Deleted and removed content is missing, including pointers that were removed before the archive saw them.
- Private chats, other platforms and any stream or chat we do not log are invisible. The two primary targets do
  not have the same sources, so a gap in our logs can look like a difference in behavior; coverage is printed
  with every table.
- Share links (the short form the apps make) do not contain the thread id and cannot be resolved without a
  lookup; they are counted and reported as unresolved.
- Reddit's own feeds can push a thread to people outside the sub with no pointer at all. That cannot be seen. The
  busiest-1% flag is the only guard, and "untraced" and "search-reachable only" are shown with and without those
  threads.
- A month is one month. Nothing here says how often any pattern occurs in the test windows.
- The roamer rule and the labels were written before any wave was read, but after the M1 and P1 development
  numbers above were known, and the first month read is one those numbers came from.
- The stream-traced label rests on one target's stream archive. With no chat log for September, a mention made
  only in chat is invisible, and waves it caused will appear as untraced or search-reachable only.

**Name groups, version 2 (owner decision Dec 3 2026, ~3:40 AM ET: "yes thats not good").** Version 1 put a thread
in the "target" group when its post carried any form of a target's name, the bare search token included. A seeded
sample (seed 20261203) of 30 of the 77 untraced "target" waves of September 2026 showed about 28 were about
something else: "Dave" (Dave Filoni, Crazy Dave, a colleague called Dave), "destiny" (the game, astrology), "Hasan"
(Mehdi Hasan), and sports match threads; 24 of the 30 began within an hour of the post. **Every number reported for
"target-named threads" under version 1 is withdrawn as a statement about the targets**, including the shares of
arrivals whose home cluster is elsewhere (25% with cluster version 1, 36% with version 2). The rebuild of the
clusters stands: it was judged on cluster quality only.

Version 2 mirrors the precision tiers of section 6.2 as far as the stored token bits allow. A name counts for
"target" or "placebo" only in an unambiguous form: a glued handle, misspelling or dodge spelling; another word for
the same person (surname, community name, brand); the bare token of a name whose token is distinctive; or the bare
tokens of both first primary targets in one post (tier B). A post whose only form is the bare token of a name whose
token is an ordinary word or first name (hasan, destiny, ethan, "dave", hutch, ludwig) is **"bare name only"**, a
group of its own. Wrong-person and no-listed-name are unchanged. Only the report's grouping changes: wave
detection, labels and the search label (which is about the literal token) are untouched, so the roamer counts
"for a target" still rest on the bare token and are read with that in mind. The rule lives in
`scripts/kwstudy/waves/name_groups.py` (version 2, sha256 pinned in `name_groups_lock.py`), apart from
`wave_constants.py` so the stage tables and the adopted cluster table keep their stamps. September 2026 is rerun
into a new folder; earlier output is kept.

**Name check by a language model (owner decision Dec 3 2026, ~4:50 AM ET: a second check "with an llm that
determines if something you are unsure about is actually about Destiny or hasan given greater context", "and sub
context").** Version 2 is strict, so it throws real threads away with the noise: "Destiny said what??" in the
streamer's own sub is "bare name only". The second check reads each thread whose name form is only a bare
ambiguous token and decides, from the title, the start of the post's text, the linked site and the subreddit,
whether it is about a listed person, about something else, or cannot be told. Rules, fixed before it runs:
- The prompt is `scripts/kwstudy/waves/name_check_prompt.md`, version 1 (sha256 `b9073306c2df44081681fabebc6db4f269a5e74666296fc51a25ddc722876ecd`, line endings as LF).
- The rater sees thread text only: never whether a wave happened there, its label, its group under version 2, or
  any account. Threads with an unambiguous form are mixed in unmarked, as a check on the rater.
- "unsure" stays out of the target group. Every answer is saved with its one-line reason.
- The owner reads a seeded sample of the answers blind. The model's answers are used only if owner and model
  agree on at least 90% of that sample; otherwise version 2 stands alone and the disagreement is reported.
- If used: name groups version 3 = version 2, plus bare-name threads the check assigns to a person join that
  person's group. A new pinned module and a rerun into a new folder; version 2 output is kept.
- First run: the 93 named wave threads of September 2026 (public post text, fetched by id). Any wider use (more
  months, or M1b's posts) is a separate decision, priced first if it needs paid API calls.

**Name groups, version 3 (Dec 3 2026: the owner's blind read passed).** The owner read the seeded sample of 40
threads (seed 20261204) blind and agreed with the model on 38, 95%, above the 90% the rule needed. The two
differences were both "unsure" from the owner on threads shown to them cut at 300 characters, where the model had
the full start of the text; neither was a contradiction. Version 3 is therefore in force for September 2026:
`name_groups.py` VERSION 3 pins the prompt hash and the hash of the month's answers file
(`name_check_2026-09.jsonl` in the work folder, private: 93 answers with reasons). A "bare name only" thread the
check assigns to a listed person joins that person's group; "none" and "unsure" stay; no thread leaves the target
or placebo group because of the check. A month with no pinned answers file runs as version 2. Known limit, stated
with every result: the check asks whether a thread is ABOUT a person, while the unambiguous forms of version 2
only say the post NAMES them (10 of the 14 unambiguous September wave threads name a person in passing). The two
are reported apart (`labelled_waves_moved_from_bare_name_only` in the report).

**The name check on Lamp's posts (owner decision Dec 3 2026: "I trust the model, go ahead").** The same prompt,
version 1, is run on every Hasan post of tier B or C in the development window (Jun 30 - Oct 5 2026; 2,076 posts:
442 unsearchable, 1,634 searchable), blind as before (text and subreddit only, shuffled, no arm or tier shown).
Claude proposed a second blind read of about 30 of these by the owner, because they are a harder set than the wave
threads; the owner chose to rely on the 38-of-40 read above. That choice is recorded here as a limit: the check
has no owner validation on this set. Use in `m1_sep.py` (development only, nothing frozen): `--name-check FILE`
with `--expect-name-check-sha256`; new arms `vis_N` (tier A, or tier B/C the check assigns to the person) and
`inv_N_accidental` (the same for unsearchable spellings, dodge spellings left out because `molestan` is an ordinary
Spanish word); the block `name_checked` sits beside `tier_a_only` in each post table. "none" and "unsure" stay out.

## 10. The claim index and the coordination tests

### 10.1 Claim index

The index records **that a claim is repeated and by how many accounts, never whether it is true.**

Built on development data only:
1. Take tier A-C mentions of a target, 12 or more words after cleaning (quotes, links and markup removed).
2. Embed with **all-MiniLM-L6-v2** and cluster with the method of `scripts/tp_embed.py` (20 nearest neighbours) at
   cosine 0.85, as run on Nov 2. The script's built-in defaults are a different model (all-mpnet-base-v2) and 0.80;
   they are not the settings meant here (the switch is recorded in `docs/talking-points-v2-predictions.md`). The
   0.85 was checked on MiniLM only, so another model means re-checking the cutoff. (0.85 was chosen on Nov 2; at 0.80, 41% of
   clusters were a shared *topic*, not a shared claim).
3. For each target, the 40 largest clusters with at least 5 accounts and 2 subs are hand-labelled, **blind to
   sub, account and time**, as: a claim (written as one neutral sentence), a topic with no single claim
   (dropped), or a joke, quote or meme (dropped). Duplicates are merged. The claim families of section 6.1 are a
   checklist for coverage, not a substitute for the clusters.
4. Each claim gets: target, direction (**for** the target, **against**, or no lean), a broad type (conduct
   allegation, political position, hypocrisy, money, personal, other), and 5-10 exemplar comments.
5. **Symmetry check:** the index is reported as counts per target x direction. A target with fewer than 5 usable
   claims in either direction is flagged, and direction comparisons for that target are unscorable.
6. **Matching new comments to a claim:** cosine to the claim's exemplars above a per-claim cut, checked on a blind
   hand sample of 50 matches per claim. A claim is **usable** if at least 80% are correct (asserting that claim,
   in that direction; a comment quoting the claim to rebut it is wrong).

**Frozen index plus frozen procedure.** A frozen list cannot contain a claim that first appears in the test
period. So two things are frozen: the index, and the *procedure* of steps 1-3, which is run unchanged on each
test window to find **new claim clusters**, labelled blind before any timing or account measure is computed.

### 10.2 Stance toward the target

Stance is toward a named target (for, against, both, neither: the codes of `scripts/stance.py`), not general
sentiment. It is coded on blind sheets with the sub hidden, on samples: every hunter's triggered replies up to 20
per account, and an equal number from each comparison group. Two labellers on 20%; stance-dependent results are
unscorable if kappa is under 0.6. Every stance result is shown for every target and both directions in one table
with the same cuts.

The written stance rule first asks who the reply is aimed at: the target, or the person being replied to. A hostile
reply that names a figure is often aimed at someone else.

**Audit by direction before S1 is read.** The hand-checked precision of the claim matcher (section 10.1, step 6) and
of the off-context score (section 7.3) is reported separately for material "for" and "against" each target. The
36-hour removal rate of triggered replies is reported by direction. If either step's precision differs between
directions by more than 10 points, or either direction has fewer than 20 checked positives, direction comparisons that
depend on that step are marked low confidence. (Both thresholds are provisional.)

### 10.3 Multi-account measures

Each is computed per target x direction x window, on hunting arrivals, against a chance model.

- **Co-arrival.** Two accounts co-arrive when both make an arrival in the same thread, or in the same rare-bin
  sub within 24 hours of each other. Two strangers both turning up late in the same dead thread is rare by
  chance, which is what makes this informative at very low volume.
  Gaps are measured between the two arrivals, never by calendar day. A pair whose two arrivals fall on either side of
  a window or month edge is counted in the window of the later arrival. For same-thread co-arrivals, which have no
  time limit, the distribution of the gap between the two arrivals is reported.
- **Diffuse coordination index (DCI).** Observed co-arrival pairs divided by the number expected by chance. Chance
  model: reshuffle which account made which arrival 1,000 times, keeping each account's number of arrivals, each
  thread's and sub's number of arrivals, the target and the day. Reported as the ratio with its 95% range and the
  share of shuffles at or above the observed count; read two-sided (section 8.3). Two conditions added by the
  review:
  - **Traced triggers removed.** The headline DCI is computed on untraced arrivals (section 9.2). Co-arrival that
    disappears once link-traced bursts are taken out was a swarm.
  - **Repeated, across distinct triggers.** A pair counts toward a group only if it co-arrives on two or more
    separate occasions. One shared stream moment makes fans arrive together once.
  - **Three chance models.** (A) the shuffle above, which keeps the day: **primary**. (B) a shuffle that keeps
    each arrival's six-hour block of the day but not the day. (C) a shuffle that keeps both. Two night-time
    accounts in one evening thread can beat a day-level shuffle without coordinating; B and C check that. For each
    model the results give the share of arrivals that could move at all; if under half could move, that model is
    marked "too constrained to read".
  - **Four windows.** The sub rule is reported at 6 hours, 24 hours (**primary**), 72 hours and 7 days. C1 is
    scored on model A at 24 hours only; the other eleven numbers are description.
  - **A fifth, data-derived window (description only).** On the development months, for each target: take every
    rare-bin sub with two or more untraced hunting arrivals; rank them by the gap between the first and second
    arrival; keep the fastest 10%; the window is the median time those subs take to reach half of their arrivals.
    It is computed once, on development data, written into the frozen file, and never recomputed on test data. It
    needs at least 100 such subs (so that the fastest 10% is at least 10); otherwise it is recorded as "not
    computable" and not used. The DCI at this window is reported beside the four fixed windows. It is not the
    primary window: the published rule was built for fast link sharing and picks the fastest items, so it finds
    bursts, while the behavior studied here is slow. C1 is still scored on model A at 24 hours.
  - **How the shuffle is drawn.** A direct random re-dealing of account labels within each stratum. If any rule
    forbids an account appearing twice in a thread, the curveball method is used and a mixing check is reported.
- **Cross-check.** The same hashed table (account, thread, time) is run through CooRTweet, a published software
  package for "same action, N times, within a window" (its paper was not read; its manual describes no chance
  model, and its default filter always keeps some links). Agreement with it checks our code. It is not a second
  test. Disagreement between it and the DCI pipeline is reported, not smoothed over. The version is pinned at
  **CooRTweet 2.2.0** and written into the frozen file: 2.2 changed defaults that alter results
  (`generate_coordinated_network()` now returns only edges above the `edge_weight` percentile, `subgraph = 1`;
  `prep_data()` now drops incomplete and duplicate shares), so an upgrade would move the cross-check.
- **Sweep synchrony.** Pairs of accounts whose sweeps start within 60 minutes of each other on 2 or more
  occasions, against the same shuffle. (One account's sweep shows a search; many accounts sweeping the same
  results in the same hours, repeatedly, is a multi-account pattern.)
- **Claim-mix similarity.** For accounts with at least 8 claim instances in a window: cosine between their claim
  count vectors. "Near-identical" = above the 99th percentile of pairs of **home-sub regulars** with the same
  number of instances, so that ordinary shared fandom does not count.
- **Near-duplicate text.** A plain aggregate count of exact or near-exact texts posted by different accounts.
  No authorship model is used. Exact reuse is already known to be absent in 22 subs, so a zero here is expected
  and does not rule out machine-written variation.
- **Synchronized emergence.** For a claim burst: the number of rare-bin subs where the claim appears from
  new-to-sub accounts within 6 hours of its first appearance. Baseline: claims that start in home subs on news
  days. Expected to be rare or zero (prior: 0 of 1,916 clusters reached 3 subs within an hour on Nov 2).
- **Persistence.** Whether the same pairs or groups recur in a later window.

**Candidate group.** Accounts joined by repeated co-arrival or sweep-synchrony links; at least 3 accounts. A link
is kept only if its per-pair p-value passes false-discovery control at 5% across **all** account pairs in that
target, direction and window (the Benjamini-Yekutieli version, because pairs that share an account are not
independent). In plain terms: a per-pair p-value says how surprising one pair's shared arrivals are, and
false-discovery control limits the share of kept links that are flukes. Per-pair p-values are computed by formula
from the fixed-totals model (the `backbone` package's SDSM, or the Saracco method), not from 1,000 shuffles: 1,000
shuffles cannot give a p-value below about 0.001, far too coarse to correct over all pairs. The formula keeps
totals on average and does not keep the day, so it is a second, slightly looser chance model and not a copy of
the shuffle. The 1,000 shuffles are kept for the overall index (DCI).

**How the per-pair step is run (adopted Nov 30 2026; section 22).** Both packages default to settings looser than
the rule above, so three things are fixed in code and in the frozen file:
1. **Benjamini-Yekutieli, not Benjamini-Hochberg.** `bicm`'s built-in false-discovery option is
   Benjamini-Hochberg, so its raw p-values are taken and Benjamini-Yekutieli is applied separately
   (`statsmodels` `multipletests(p, method="fdr_by")`). With `backbone`, BY is built in (`mtc = "BY"`).
2. **All account pairs, not only pairs that share a thread.** Both tools by default return or test only pairs that
   co-occur at least once, which makes the correction looser than registered. The number of tests is every pair of
   accounts in the target, direction and window, n(n-1)/2; pairs with no shared thread enter with p = 1
   (`backbone`: `missing_as_zero = TRUE`; `bicm`: pass the full test count). The count used is reported.
3. **Package versions pinned** and written into the frozen file with the full call: `bicm` 3.5.0 (PyPI) with the
   exact `poibin` tail, or 4.0.0 if it is on PyPI before the freeze (4.0.0 fixes wrong tails in the `normal` and
   `rna` methods and `poibin` accuracy below 1e-15); `backbone` 3.0.4 (R), whose call since 3.0 is
   `backbone_from_projection(B, model = "sdsm", alpha = 0.05, mtc = "BY", missing_as_zero = TRUE)` on the binary
   account-by-thread table `B` (the old `sdsm()` no longer exists); CooRTweet 2.2.0 for the cross-check; and the
   `statsmodels` version that applies BY. Whichever of `bicm` and `backbone` produces the p-values is named in the
   frozen file; the other is run on one development month as a check. **Agreement is defined in advance**: the
   two sets of links kept after Benjamini-Yekutieli overlap by at least 95% (shared links divided by links kept
   by either), and for every link kept by either tool the two p-values differ by no more than half a power of
   ten (0.5 in log10). If no link is kept by either, the 100 smallest p-values are compared by the same half
   power of ten. Every disagreement is reported. **If the tolerance is exceeded**, the per-pair step is not
   frozen until the cause is found. If it cannot be found before the freeze, each pair takes the larger of its
   two p-values, group counts are reported under both tools, and C2 and every group count are capped at low
   confidence.
4. **Exact-totals check (description, development data only).** On one development month and on the
   planted-group data, every link the formula model keeps is re-tested under the exact-totals model (FDSM in
   `backbone`, drawn with its fast shuffle), with 100,000 draws. Reported: how many kept links have an exact
   p-value above 0.01 (flagged as fragile), and how many links the exact model would keep at an uncorrected 1%
   that the formula model drops. The exact model cannot replace the formula under the registered correction: for
   500 accounts the first link needs a p-value near 3.3 x 10^-8, about 31 million draws. The exact call in the
   pinned version is written into the frozen file once confirmed against that version's manual. The two-tailed
   "signed" option (links for pairs that avoid each other) is **not** used: at these counts sharing nothing is
   never surprising (two accounts with 10 arrivals each among 500 threads expect 0.2 shared threads), so it has
   no power. Division of labour stays a reading of the whole index.

**Baseline for group counts.** The same pipeline, unchanged, is run on each shuffled dataset. The results report
how many candidate groups, and the largest group, it finds there. That number, not zero, is the baseline for every
group count (C2). A candidate group is a lead. It is not called coordinated.

### 10.4 Three kinds of evidence before "coordinated"

A candidate group is called an organized campaign (type 3), and labelled **coordinated**, only when at least
**three independent kinds** of evidence agree. The kinds available here:

| Kind | Measure |
|---|---|
| A. Co-activity | repeated untraced co-arrival beyond the shuffle (required for every group) |
| B. Timing | repeated sweep synchrony |
| C. Content | near-identical claim mixes against home-sub regulars, or near-duplicate texts |
| D. Account cohort | cohort signals beyond their baseline (section 11.1), only if the ID calibration holds |
| E. Later platform action | Bot Bouncer listings above the matched rate **within the same direction**; reported by direction; deferred until the locks open |

A and B both rest on timing and are not fully independent; the results file says which kinds agreed for each
group, in aggregate. Recurrence in a second window is not a sixth kind (it is the same signal twice) but raises
the confidence level. A group with fewer than three kinds stays a candidate group.

The three-kinds rule joins evidence by AND. That buys precision at the cost of recall. "No type 3 group" never shows
that none exists; it is reported with the planted-group result (section 13) beside it.

Later platform action (kind E) is weak and tilted by side: what gets listed or removed depends on who reports whom. It
is reported by direction, with the hand-checked precision of the listings by direction as well as by account-age band,
and it is never used to settle a comparison between directions.

### 10.5 Sorting activity into types (rules frozen before the test)

| Type | Rule |
|---|---|
| 2. Swarm | A burst of arrivals where at least 60% land in one thread, the burst is link-traced (section 9.2), and the accounts do not recur as a group in another window. |
| 3. Organized campaign | A candidate group with links across at least 3 different threads in at least 2 subs, one direction for at least 80% of coded replies, **and** three kinds of evidence (10.4). |
| 1. Lone keyword-hunter | A keyword-hunter account-window that is in no swarm and no candidate group. |
| Candidate group, not sorted | A candidate group short of the type 3 rule. Reported as a count. |
| 4. Automated or inauthentic | Not a bin. Section 11 reports aggregate signs on type 1 and 3 accounts. |
| Unsorted | Everything else; a count. |

Swarms are also described on a scale from organic to seeded: whether a small, tight early cluster (shared timing
or cohort) comes before an ordinary tail. That is a description, not a verdict.

A link in chat is evidence of a swarm; a link plus an instruction to go and reply is a call to action and is
recorded as such, in aggregate. A campaign whose call to action happened where we cannot see will look like type 3
without one. That is stated in the results.

### 10.6 Origin test (chat and stream)

For each new claim cluster about a primary target in a test window: was the claim circulating beforehand in the
stream transcript or logged chats listed in 9.2? "Circulating" = at least `k` matching messages from at least `k`
chatters in the 7 days before the first Reddit appearance, the match checked by hand on a sample; `k` is set in
development.

**Read one way only.** A claim seen in a community's chat or stream first looks organic. A claim **not** seen
there proves nothing. Absence is reported as "no origin seen in the sources we have". Targets with no chat source
are unscorable on this test. Chat is compared with Reddit at the level of claims and dates only; **no chat account
is ever linked to a Reddit account.**

## 11. Secondary: signs of inauthenticity, Bot Bouncer, the alarm

Computed only for accounts already sorted into type 1 or 3, against matched-volume mentioners. All of it is
reported in aggregate under the claim label "inauthentic: signs consistent with", at low confidence unless three
kinds agree.

### 11.1 Account cohort signals

- **Creation clustering.** Whether arriving accounts sit close together in account-ID space, compared with all
  first-time commenters in the same subs and weeks, and with placebo-name threads. A cluster can be a wave of new
  fans who joined after publicity, so the comparison is the whole point.
- **Dormant, then awake only for the target.** Measurable only inside the study months (June to December 2026).
- **Later-deleted replies.** The dumps re-read each item about 36 hours later and record whether it had been
  deleted, and how. Compared with the deletion rate of the same accounts' non-target comments and of other
  outsiders' target comments. Moderator removal is kept apart from self-deletion. Deletions after 36 hours are
  not seen.
  Posting and then deleting is a documented tactic in one published case (accounts that pushed a keyword and
  deleted the posts at once), so a raised self-deletion rate is worth reporting. Two limits: a reply deleted
  before the archive first collected it is never seen at all, so the fastest deleters are missing; and ordinary
  users delete often, so the rate means nothing without its two baselines. No deletion threshold from any paper
  is used as a rule.

These are the only cheap signs that point at batch-made or repurposed accounts. They are weak alone. They are
used only after the checks in section 13.

**Corroboration table (aggregate, never proof).** For accounts in candidate groups and type 3 groups, pooled
across groups, the results give three rates beside the same rates for matched-volume mentioners and for
placebo-name arrivals: creation clustering (in ID space, only if the calibration holds), self-deleted replies at
36 hours, and later platform listing (through `Guard`, after the locks open, after the hand-check). Rules:
1. **Each sign is reported separately**, with the number of accounts it could be measured on. No "share with at
   least one sign" is published: joining weak signs by OR inflates the figure in any group (three unrelated signs
   that ordinary accounts each show 10% of the time give 27% with at least one).
2. **Every rate is by direction** (for and against the target), and later platform action never settles a
   comparison between directions (section 10.4).
3. **No double counting.** A sign that was used to qualify a group as type 3 (kind D or E) is not reported again
   as corroboration of that group.
4. **Wording.** The only phrase allowed is "signs consistent with". The table is corroboration at low confidence.
   It is not confirmation, not validation, and not an accuracy figure. A rate no higher than the matched rate is
   reported the same way as a higher one. (The best-known Reddit detector is often quoted as "66% confirmed"; the
   66% is the share of its flagged accounts that met at least one of four weak signs, with no rate given for
   ordinary accounts.)
5. No account creation date or account status is looked up for this table. It uses the dump fields, ID space and
   the listings only. A status pass remains decision 9.

### 11.2 Other descriptions

- The `ai_style` / `ai_lite` screen rules and the frozen v7.1 model's score (the re-pull model, not the age-rule
  tier): described, never used to select anyone, and
  never worded as "automated".
- **Timing rhythm is not computed on dump data** as a sign of automation (section 2).
- **Bot Bouncer outcome, deferred:** the share later listed as banned. Read only through `Guard` in
  `scripts/weekly_botcheck/wbc.py`. Bot Bouncer's definition targets *automation*, not coordination, and a model
  trained on its labels learns what its submitters notice. So if its bans are used as any outcome here, a random
  sample of listings is first **hand-checked by two labellers, by account-age band**, also through `Guard`, and
  the outcome is reported by age band with that estimated precision next to it.
  It is also reported **by direction** (for and against the target), with the precision by direction, and is never
  used to settle a comparison between directions (section 10.4).
- **PARKED on Dec 1 2026; not run** (owner decision, section 22). Reasons: dead-thread replies get few votes; the
  kept score may be a first-seen value; and the measure reads the host sub's mood, not the replier. The text is
  kept so the measure can be taken up again by a dated decision. While it is parked no votes are counted
  anywhere in this study.
  **Reception of arrivals (the "sanction" measure, R1; secondary; owner decision Nov 30, evening).** Do host subs
  vote down outsiders' replies more than their regulars' replies? The share of arrivals' replies with a score of
  0 or less is compared with the same share for replies by the sub's regulars (accounts that are not new to the
  sub) **in the same threads**, by an exact test stratified by thread: given how many replies in a thread ended
  at 0 or less, did more of them fall on the arrivals than chance would give? No simulation is used. It is
  reported by direction (for and against the target), per sub, and beside the same figure for placebo-name
  arrivals. Its limits, stated with every result:
  - **Dead-thread replies get few votes.** The results give the share of replies with any vote activity (a score
    other than the starting value, or the controversiality flag set), for arrivals and for regulars. Where that
    share is small the measure says little, and it cannot see the late replies that define hunting.
  - **It measures the host community, not the replier.** A reply against a sub's favorite is voted down for its
    side, and an off-topic one for being off-topic. The result is tilted by direction in the same way as later
    platform action (section 10.4) and never settles a comparison between directions.
  - **The kept score may not be settled.** The dump rows hold one fuzzed net score, not upvotes and downvotes,
    and it may be a first-seen value. The check in section 13 decides this before the freeze.
  - It is not one of the kinds of evidence in section 10.4 and says nothing about search, coordination or
    authenticity. **Votes are counted only for this measure.** Everywhere else they stay dropped (section 2), and
    the 36-hour score stays an exposure stratifier only.

### 11.3 Comparison with the brigade alarm (Tripwire)

`scripts/brigade_alarm` flags hours when one panel sub gets far more outsider comments than its baseline. By
construction it cannot see anything outside the 18 panel subs, or a few replies a day spread over many subs. For
each test window, in panel subs only: the share of hunting arrivals and of type 3 group comments that fall in an
alarm hour, against the share of all comments that do; and the share of alarm hours that contain any swarm or
group activity. Expected: the alarm overlaps with swarms and barely with hunters and diffuse groups. The alarm's
own Bot Bouncer step is skipped or run through `Guard`.

## 12. M3: Pitcher-Plant, controlled bait subs (called "tripwire subs" before Dec 2 2026)

**Last, small, and only if the conditions below are met.** M3 is the only source of ground truth, and the only
place a statement about automation could come from. It also has low power and an unclear position under Reddit's
rules, and it is very likely human-subjects research. It is a separate study with its own pre-registration; it
carries no prediction in section 15.

**Design** (modelled on the closest published study, a keyword honeytrap on X presented in 2026):
- The owner creates a few new, empty subs. Any arrival came by search or a shared link.
- **One keyword per post**, so the trigger is identifiable. (The origin bait named two people and nobody can say
  which name drew the reply.)
- **Benign control keywords** alongside the names: neutral terms or public figures, never private people.
- **A misspelled twin for every name post**: the same post with the name in a spelling that step zero showed
  search cannot see. **A no-keyword post** in every block: the same kind of post with no name and no keyword.
  These two controls are what show that the *string*, not the topic or the sub, drew a reply. The model study had
  neither: no keyword-free post, no misspelled keyword, and no measured delay from post to reply. Its text does
  not say whether its account was labelled as a research account, so it is no precedent for that choice.
- **A unique tag in every post** (a short random string), which shows whether an arrival came by exact-text
  search and which post it saw.
- **No contact.** No replies to, reports of, messages to or profiling of arriving accounts.
- Names are the main factor; stance (for, against, neutral) is varied only for one primary target; posting time
  is randomized within blocks, not a factor. Wording is truthful and quoted or neutral: no new claims about
  anyone.
- **Measures:** arrivals per post and arm; delay from the post's **first appearance in search**, not from posting
  (this is the one place timing rhythm is measured); whether a reply matches the post's stance or only its name.
  Counts and delays only.

**Constraints:**
1. **Only data a logged-out visitor could see.** Reddit's user agreement allows information that only moderators
   can see to be used only for moderating. So no mod log, no removed or filtered items, no spam queue, no modmail,
   no traffic statistics. The first draft's "the owner's own view of the subs" is withdrawn.
2. **It is probably human-subjects research.** Placing a bait changes people's environment for research purposes.
   Before any post: a written case for waiving consent, argued point by point (minimal risk; not practicable
   otherwise; no identifiable data beyond what is needed; no harm to rights or welfare; debriefing). **If the
   work is, or becomes, affiliated with the owner's university (coursework included), its ethics board reviews it
   first.**
3. **Public pre-registration**, dated, on a registry: hypotheses, arms, counts, schedule, stopping rule.
4. **Tell Reddit first.** Describe the design to Reddit and keep the reply. The one well-documented case of
   research Reddit learned about afterwards ended in bans and legal demands.
5. **A stopping rule**: the study ends at once if a pile-on starts or the subs become a target; anything that
   turns into harassment is removed. No cross-posting, no promotion, no other accounts, no votes.
6. **An aggregate debrief**: a pinned explanation in each sub afterwards, numbers only.
7. **Verify first that new posts are searchable.** Posts in new subs can be held by filters or left out of
   search, and then "no arrivals" means "not findable". Each post is confirmed in search from a logged-out
   browser before it counts. Posts come from an account with ordinary age and history. Whether that account is
   labelled as a research account is argued in the pre-registration.
8. **Power.** Estimated from the dumps first: how often does a new post naming a target in a dead sub draw an
   outsider within 7 days? The main comparison is each name post against its misspelled twin (8 arrivals against 0 gives p = 0.5^8 = 0.0039). If the name posts together cannot expect at least 8 arrivals, do not run. Fewer names, more repeats of each.
9. **Check the live rules.** The moderator code of conduct, the spam page, the data terms and the public content
   policy were seen only second-hand in the review. The owner reads the live pages before posting.
10. **Time limit.** Collection would use the archive for the pitcher subs plus logged-out viewing by hand. The
    archive may stop in early 2027, and whether reading the subs through it fits the user agreement is itself
    unclear. If M3 cannot be finished while a permitted collection route exists, it is not started.

## 13. Checks before relying on anything

| Check | Why | If it fails |
|---|---|---|
| **Step zero** (section 5): parts 1 to 3 done Nov 30 2026, part 4 (comment search) done Dec 4 2026 (section 22) | search behavior is assumed, not documented; each part is one made-up word in one test sub | M1 arms shrink to the forms tested; exclusion signature unscorable |
| **ID-to-date calibration.** Fit account ID, post ID **and comment ID** against creation time, **on 2026 records for each study month separately**, and report the error. No time is ever estimated from a comment ID, and comments are never ordered by ID, unless the comment-ID fit passes for that month. Completeness checks use counts per hour against the same hours in neighbouring weeks, not gaps in ID sequences. | That IDs rise with time is unconfirmed, and one unverified report says new comment IDs stopped rising in order in May 2026 (post and account IDs said to be unaffected). Every study month is after that date. | Cohort clustering is reported in ID space only, or dropped; post times come only from real records. |
| **Dump fields present.** Confirm on the first month that the deletion, removal, crowd-control and author-ID fields are filled as documented. | The field list was read from documentation, not from our files. | The measure that needs a missing field is unscorable. |
| **What the score field is** (needed only if R1 is taken up again; R1 was parked on Dec 1 2026). Establish, from the archive's dump documentation and from the gap between `retrieved_on` and `created_utc` in the rows (or the re-read marker, if the rows carry one), whether the kept `score` is a first-seen value or the value at the 36-hour re-read. Done on the first development month, before the freeze. | R1 compares scores; a score read seconds after posting is always the starting value. | If the score is first-seen, or cannot be established, R1 is unscorable and reported as "score not settled". |
| **Off-context validation** (7.3): enriched sample, at least 20 agreed positives | 2 positives so far | Score removed from every rule. |
| **Planted groups.** Synthetic groups of 3, 5 and 10 accounts with 2, 3 and 5 shared untraced arrivals (9 sizes) are inserted into development data, 100 times each, and run through the unchanged coordination pipeline. | With no known positives, this is the only way to learn the smallest group the study could see. | Every "no group found" is reported with the smallest planted size that was recovered at least 80% of the time. If no size reaches 80%, group counts are reported at low confidence and "none found" is worded as "not detectable here". |
| **Positive controls from Reddit's own disclosures.** Reddit named accounts from state-linked operations in 2018, 2019 and 2020. The co-activity and cohort measures should fire on them. (They can check the co-activity code at most; see the limits below.) | A method that cannot find a known operation should not be trusted on an unknown one. | Reported as a failed check, with the measure's confidence capped at low. |
| **Bluesky as the calibration ground.** Detector-style measures (cohort clustering, co-activity, synchrony) are tuned and their false-positive rates measured on Bluesky, where the platform publishes takedown and suspension labels, and then applied frozen to Reddit. | It is the only place an individual gets platform-issued labels going forward. | Those measures are reported without a stated error rate. |
| **Predictions log.** Every group called coordinated, and every hunter cohort, is logged with the date. The log is checked later against platform action, reported by direction (section 10.4). | After-the-fact confirmation is the only scorecard for a method with no labels. | n/a |
| **Bot Bouncer labels by account age** (11.2) | labels encode who reports what | Bot Bouncer outcome not reported. |

Honest limits on three of these:
- **The positive controls are not in our data.** The disclosed operations ran in 2015 to 2020; this study's files
  cover June to December 2026. Using them means fetching old dump months (unpriced, decision 8), and those older
  files lack the 36-hour re-read fields. The operations posted links and planted documents; none was a
  keyword-reply campaign. So they can check the co-activity and cohort measures, **not** the hunting measures. If
  the old months are not fetched, this check is recorded as "not done". Their account names are public, but they
  are hashed on load like any others and reported in aggregate.
  The disclosed accounts mostly started threads and rarely replied, and about a third of the listed accounts ever
  posted. The planted-group test is the better check of what the coordination pipeline can see.
- **Bluesky is a different platform.** Calibration there transfers imperfectly, and nothing shows keyword-hunting
  exists there. It calibrates the general detectors, not this behavior. It also depends on the Bluesky recorder
  being in service.
- **The predictions log has few things to check against.** Later platform action here means Bot Bouncer listings
  (through `Guard`), the dumps' own deletion fields, and Bluesky labels for the Bluesky side. Checking Reddit
  account status directly (suspended or not) needs per-account lookups, which this project has not done for this
  study and which will stop working with the API. Whether to do one aggregate status pass on logged groups and
  matched controls is decision 9.

## 14. What is frozen, and what must be committed before any test data is read

Committed together, in the public repo, before any file or record dated Nov 17 or later is opened for this study:
1. `docs/keyword-hunt-predictions.md` (design, definitions, predictions, scoring rules) and its spec file.
2. The step-zero record (dated test results and the visibility map), by sha256. If part 4 (comment search) has not
   been done by then, the limits in sections 8.2 and 8.3 are frozen with it.
3. The keyword matcher, feud-sub and home-sub lists, bin rules, placebo names, salience-matched placebo names per
   home sub, and utility-bot list, each by sha256; the search strings with source, date and status; the placebo
   exclusion sets. Also the three invisible-spelling groups with their spelling lists, and the
   similar-sub rule for M1b: the activity bands, the five topic groups, the written rule for assigning them, and
   the table that assigns every sub to a topic group (by sha256).
4. Every cut: lateness, off-context percentiles, hunter threshold, natural-bait exclusions, the trace span,
   claim-match cuts, the claim-mix cut, the M2 scoring rule and error level, the shuffle recipes (three chance
   models) and seed, the four co-arrival windows and which is primary, the per-pair model (package, pinned
   version and full call, section 10.3), the false-discovery method (Benjamini-Yekutieli) and level, and the
   number of tests (all account pairs), the CooRTweet version for the cross-check, the three-kinds rule, the type
   rules, and the smallest ratio worth caring about (r0) for each ratio
   prediction. Since Dec 1 2026: r0 is needed for M1b, and for P1-NE if it joins, together with P1-NE's written
   natural-experiment design.
5. The written labelling rules (off-context, wrong-person replies, stance) and the confidence wording of 1.1.
6. The claim index: a **public** version (claim ID, target, direction, broad type, counts) and the sha256 of the
   **private** version (wording and exemplars).
7. Tier precision tables, the off-context validation result, the calibration results of section 13, and the
   development numbers each prediction range came from. Also the planted-group result, the group counts the
   pipeline finds on shuffled data, and the power table for each ratio prediction. Also the result of the score-field check and
   the data-derived co-arrival window. Also the power column of the placebo audit (section 9.1) and the pooled
   development numbers for M1 with their month-by-month counts. Also, for the measures of
   section 9.5: the six timing statistics, the four similarity statistics, the 10-minute cut, the eligibility rules
   and the per-poster cap.
8. The no-data dates of section 3, and the list of which predictions fall back to panel-only. (For M1b, fixed
   Dec 3 2026: 2027-01-15 for the November dump, 2027-02-15 for December, 2027-03-15 for the January dump and
   index, with the rule for which run is the verdict; section 3, rule 2.)
9. The scoring code, and the lock that refuses test-period records until items 1-8 are committed clean. The run
   records the commit and file hashes, as the weekly check does. (For M1b since Dec 3-4 2026: the run also
   records its start time and the hash of the first-seen index module, which the scorer checks; the predictions
   file names the dump filter, the next-month reply pass and the index builder by hash, as text. Since Dec 4 2026:
   the cut of section 8.2, the same in both arms, is part of the pinned `m1_sep.py` and is written into every
   results file as `cut_rule`. Since review 3 (Dec 4 2026): the other-name rule in both arms; the scorer refuses
   a cut-short next-month reply folder; the lock opens only for a predictions file holding the script's sha256.
   The development numbers of item 7 for M1b were rerun under the pinned code (Dec 4 2026, scored Dec 5) and are
   in the predictions file's "Basis".)
10. The sha256 of each sealed test file, and of each raw dump file kept.

After the freeze: no edits. Changes are dated addenda and apply only to windows not yet read. Each test is scored
against the predictions as they stood when its run started.

**The calendar:**

| Period (Tue-Mon, Eastern) | Role | Sources |
|---|---|---|
| Jun 1 | look-back only | Jun dump |
| E1 Jun 2-15, E2 Jun 16-29 | **Pre-publicity baseline** for the search replay and M1c. Account measures that need a 28-day history are not computed here (there is no May file). | Jun dump |
| E3 Jun 30-Jul 13, E4 Jul 14-27 | **Development.** Holds the first sighting of S1 (Jul 5) and the spelling switch (Jul 20). | Jun, Jul dumps |
| E5 Jul 28-Aug 10, E6 Aug 11-24 | **Development** | Jul, Aug dumps |
| W1 Aug 25-Sep 7, W2 Sep 8-21, W3 Sep 22-Oct 5 | **Development** | Aug-Oct dumps; panel weeks |
| W4 Oct 6-19, W5 Oct 20-Nov 2 | **Rehearsal**: the provisional rules are scored here once; one declared revision is allowed afterwards; then these join development. W5 holds the Oct 20-26 news shock, the organic baseline. | Oct dump (Nov 1-2 from the Nov dump or the panel week); panel weeks |
| W6 Nov 3-16 | **Development**, already partly read (feasibility pass on Nov 10-16; reuse search). Its sitewide part joins only if the Nov dump arrives before the freeze. | panel and broad weeks; chat log from Nov 3 |
| **T1 Nov 17-30** | **Test 1 (held out).** | panel and broad weeks Nov 17, Nov 24; Nov dump, Nov 17-30 part; chats |
| **T2a Dec 1-14, T2b Dec 15-28** | **Test 2 (forward).** Possibly the last sitewide test. | Dec panel and broad weeks; Dec dump; chats |
| **T3 Dec 29-31** | **Test 3, for the primary M1b only (owner decision, Dec 1 2026).** The rest of the December dump: three days, not a full window. Read only when December is unlocked, under the same rules as T2. With it the M1b verdict covers every day from Nov 17 to Dec 31, 2026. | Dec dump |

Notes:
- **Rehearsal moved to development data (owner decision Dec 3 2026, ~4:30 AM ET: "alright, a").** W5 cannot be
  scored as written: the 28-day look-back of every item from Oct 20 to Nov 16 runs through the sealed window
  (Oct 6-19), which the first-seen index does not hold, and only Oct 20-24 has a full 7-day follow-up before the
  November dump. Reading sealed days for look-back was rejected. Instead the rehearsal is a **leave-one-window-out
  on development data**: W2 (Sep 8-21, the last development window with all 14 days usable; W3 has two usable days
  because of the month-end and seal rules) is predicted from E3-W1 (Jun 30 - Sep 7) and scored once with the test
  scorer. It is **not blind**: W2 was read as part of the pooled development number. It exercises the scoring path
  and gives a miss size; it is reported as a rehearsal on seen data. W5 is not scored.
- The rehearsal is not a result. It is there so that the first surprise lands on data we are allowed to learn
  from. It will be reported as a rehearsal, with the revision it caused.
- **Disclosed contact with T1:**
  - the exact-text reuse search read items of Nov 17-29 in 22 subs (result: nothing);
  - the origin case (a reply made about Nov 25) and its Nov 5 echo are known, and are excluded from scoring and
    counted separately;
  - the Nov 17-23 week was used to draw the second forward test's cohort (names only). It will be used for the
    weekly bot check, which has not run yet: so far that week's pull was only checked for completeness (counts,
    no accounts, flags or scores; `docs/nov17-botcheck-predictions.md`);
  - the keyword research on Nov 30 read public threads dated up to Nov 29 about the origin case, and ran a
    handful of sitewide phrase spot-checks on comments after Sep 1 through a third-party archive, so a few subs
    where particular claim phrases appeared are known.

  None of the measures in this design was computed on T1. T2 has no such contact.
- When the Nov dump is filtered, the Nov 17-30 part is written to separate files that stay unopened; the same for
  chat days from Nov 17 on. The loader refuses any record dated Nov 17 or later until the predictions file is
  committed with no uncommitted change. Keeping the raw November file does not break this: it is stored, not read.

**Pooling development windows for M1.** Per-window counts in M1's invisible arm are too small to set a range. For
M1a, M1b and M1d the development number is therefore taken from the development windows **pooled**, under these
rules:
1. **What is pooled.** E3 to W3 (Jun 30 to Oct 5, 2026). E1 and E2 are left out because new-to-sub needs a 28-day
   history. The sealed reserve window (Oct 6-19) is never included. W5 (Oct 20 to Nov 2) stays the rehearsal: it
   is scored once against the pooled number, and joins the pool only after that.
2. **One thread, one count.** A thread is counted once, in the window of its first qualifying reply, whatever
   months its replies span.
3. **Before and after the spelling switch.** Counts are shown separately for before and after Jul 20, 2026,
   because the mix of invisible spellings changes on that date. If the two rates differ by more than their
   intervals allow, the range is set from the period after the switch only, and the file says so.
4. **Width of the range.** From the interval of the pooled figure and the month-to-month spread, whichever is
   wider, and then the rehearsal miss as before.
5. **From pooled figure to a test window.** The predicted count for a test window is the pooled rate times that
   window's exposure (threads in each arm). The power table (section 16) uses those expected counts.
6. **Pooling does not change the matching.** M1b uses the similar-sub rule of section 8.2 in every window, with
   the same-sub check beside it. Any further change to matching is a separate, dated decision made before test
   data is read.
7. The month-by-month counts are printed beside every pooled number.

## 15. Predictions to be written

Forms only. Each range is set from the named development number: the centre from the development windows, the
width from their spread and from the rehearsal miss, whichever is wider. **P** marks a primary prediction. Since Dec 1 2026 there is
one, M1b, and one conditional one, P1-NE (section 9.5). The rows first written as primary or secondary keep
their text and are marked. M1b is scored once on the test windows pooled; descriptive rows are reported for T1,
T2a and T2b separately. The claim label each result will carry is in the last column.
For M1a, M1b and M1d the development number is the pooled one defined in section 14.

**Explore wide, confirm narrow (owner decision, Dec 1 2026).** Only the primary set gets a verdict. Every other
row below is **descriptive**: its number and interval are reported, beside its comparison groups, if it is cheap
to compute, and no hit or miss is declared. In those rows the words "scored", "hit", "range" and "unscorable" now
mean only "reported" or "not reported". The reason is multiplicity: seven primaries and some twenty secondaries,
each over three windows, leave little that a correction can confirm at the counts this study expects.

As first written (kept as the record; it now governs only how intervals are reported): ratio predictions
(primaries M1a, U1, K3; secondaries Q1, Q3, K4) are scored on the lower confidence limit of the ratio and have four outcomes: hit,
miss, undetermined, unscorable (section 16). Count ranges in those rows are descriptive. The rare-count tests count
threads and accounts, not replies.

**Search channel**

| # | Form | Range set from | Label |
|---|---|---|---|
| M1a (was primary; DEMOTED to descriptive Dec 1 2026: no verdict) | Between m and n wrong-person threads visible to the S1 token per window draw at least one hand-confirmed off-topic reply about the target from a new-to-sub account (count range: descriptive). The ratio of that thread rate to the rate in matched same-sub threads without the token has a lower confidence limit above 1 (exact test for two counts, one-sided, Holm-corrected across the seven primaries). The ratio and its exact 95% interval are reported as description. The placebo name's wrong-person threads draw at most z. (Was Q4.) | E3-W5 counts in all arms | search-driven |
| **M1b P** | **Primary since Dec 1 2026.** The Mantel-Haenszel risk ratio of threads with at least one outsider arrival, visible over invisible spelling, matched across similar subs (section 8.2), has a lower confidence limit above 1. Interval and p-value come from resampling whole subs (10,000 draws; one-sided at 5%, or at its Holm level if P1-NE has joined the primary set). Outcomes: hit; miss (upper limit below r0); undetermined; unscorable. Scored **once**, on T1, T2a, T2b and T3 pooled (Nov 17 to Dec 31, 2026; what is pooled if a dump never appears is fixed in section 16), for the target whose name the S1 string searches, post unit, the three invisible groups pooled. Per-window ratios, each invisible group, other targets and the same-sub version are reported beside it as description. If the same-sub interval excludes the similar-sub estimate, the result is marked low confidence. **Changed by owner decisions, Dec 3 2026 (the text above is kept as first written; the predictions file governs):** the unit is the **comment**, not the post: a tier A comment in a thread whose post does not name the target, one counted comment per thread, findable against accidental unfindable spellings only (no dodge spellings; section 8.2, "M1b redefined on comments"). Minimum: 150 matched invisible **and** 300 matched visible threads at the similar-sub level. r0 = 1.25. Miss: not a hit, and the upper end of the two-sided 95% interval is below 1.25. A hit whose upper end is also below 1.25 is reported as **"hit, smaller than 1.25"**. With no outsider thread at all in the invisible arm, the bound is stated and Fisher's exact test on the matched counts decides (section 16). **Changed again Dec 3 2026 (second independent review; the predictions file governs):** a hit needs two one-sided tests at 5%, the outsider ratio above 1 **and** the outsider ratio above the regulars' ratio (reason in sections 8.2 and 16). Threads are not matched on size. P1-NE has not joined, so no Holm level applies. **Changed Dec 4 2026 (owner decision; the predictions file governs):** the cut that the unfindable arm had (section 8.2) now applies to the findable arm in the same way; the two-test hit rule stays as a second guard. | E3-W3 pooled (section 14); the comment unit: Jun-Oct pooled, topic table v2 (Dec 3 2026) | search-driven |
| M1d | Outsider arrivals per dodge-spelling thread in the test are within a-b of their post-switch development level (tests adaptation). | E5-W5 | search-driven |
| P1 (descriptive as written, no verdict; its natural-experiment version P1-NE is a CONDITIONAL PRIMARY, section 9.5) | Same-poster contrast (section 9.5): for each primary target, the Mantel-Haenszel risk ratio of threads drawing an outsider, target-naming posts over the same poster's control posts, is between r1 and r2 (descriptive), and its ratio to the same figure for the pooled placebo names has a lower confidence limit above 1 (one-sided at 5%; secondary, not Holm-corrected; outcomes as in section 16). Read as a ceiling on the search effect, not a measure of it. Scored only if the extra data pass is approved and run. | E3-W3 pooled | search-driven |
| U1 (was primary; DEMOTED to descriptive Dec 1 2026: no verdict) | Dead threads in rare subs with an eligible target mention that draw at least one natural-bait reply, per 10,000 such threads, are between a and b for each primary target (descriptive). The ratio to the pooled placebo-name rate, and the ratio to the matched non-target late-reply rate, each have a lower confidence limit above 1 (exact test for two counts, one-sided, Holm-corrected). Ratios and exact 95% intervals are reported as description, with the accounts behind each count. | E3-W5 rates in all three | search-driven |
| Q1 | For S1: x-y per 100,000 mentioning accounts meet the query-fit rule (descriptive), and the ratio of that rate to the rate under placebo exclusion sets, and to the rate for placebo names, each has a lower confidence limit above 1 (exact test, one-sided at 5%; secondary, so not Holm-corrected; outcomes hit, miss, undetermined or unscorable, section 16). **Scored only if step zero confirms the exclusion operator** (confirmed for post search; post triggers only until part 4 is done). (Was primary.) | E3-W5 | search-driven |
| Q2 | Exclusion signature: hunters make x-y% of their target mentions in the excluded subs, against u-v% for other mentioning accounts. Same condition. | E3-W5 | search-driven |
| Q3 | For query-fit accounts, the ratio of their reply rate to match items in dead threads to the baseline's has a lower confidence limit above 1 (exact test, one-sided at 5%; secondary, so not Holm-corrected; outcomes hit, miss, undetermined or unscorable, section 16), and their median delay differs between dead and busy threads by less than d hours. | E3-W5 | search-driven |
| Q5 | x-y% of hunters also meet the query-fit rule, and x-y% of query-fit accounts are hunters. | E3-W5 overlap | behavior only |
| SW1 | x-y% of hunter account-windows contain a sweep, against u-v% of matched-volume mentioners. | E3-W5 | search-driven |

**Behavior**

| # | Form | Range set from | Label |
|---|---|---|---|
| K1 | Precision of tiers A, B, C in the test, on a blind sample of 100 per cell, stays within the development interval for that cell. | tier tables, three strata | behavior only |
| K2 | Hunting arrivals per 100,000 triggered replies are between a and b, per primary target, **in each bin**. | E3-W6 rates | behavior only |
| K3 (was primary; DEMOTED to descriptive Dec 1 2026: no verdict) | Hunter account-windows per 100,000 mentioning accounts: for each primary target, the ratio to the pooled placebo-name rate has a lower confidence limit above 1 (exact test for two counts, one-sided, Holm-corrected across the seven primaries). The ratio and its exact 95% interval are reported as description. | E3-W5 target and placebo rates | behavior only |
| K4 | Among arrivals, the ratio of the off-context share to that of same-thread others has a lower confidence limit above 1 (exact test, one-sided at 5%; secondary, so not Holm-corrected; outcomes hit, miss, undetermined or unscorable, section 16), at the 10th- and at the 25th-percentile cut. (Unscorable if the score failed validation.) | validation result; E3-W5 ratio | behavior only |
| K5 | The top 1% of arriving accounts supply x-y% of hunting arrivals. | E3-W5 | behavior only |
| K6 (was primary; DEMOTED to descriptive Dec 1 2026: no verdict) | x-y% of hunters have zero items in the S1 excluded subs in the window, against u-v% of mentioners matched 3:1 on target mentions outside the feud subs, on total comments in the window, and on stance direction. The same shares are computed for the placebo exclusion sets of section 8.3 (b). A hit only if the hunter-against-matched gap for the real excluded subs is larger than the gap for every placebo exclusion set. Reported separately for hunters whose coded replies are for the target and against it, and for post triggers and comment triggers. Balance between hunters and matched mentioners is shown as standardized differences. The banned-user explanation cannot be removed and is stated beside the result. **Read as following the string only for post triggers until step zero part 4 (comment search) is done** (parts 1 to 3 confirmed the operator for post search, Nov 30). (Demoted in this revision, restored to primary by the owner Nov 30; section 22.) | E3-W5 | behavior only |
| K7 (was primary; DEMOTED to descriptive Dec 1 2026: no verdict) | Blind read of up to 60 hunters and 60 matched-volume mentioners, mixed, unmarked, names masked, dates and times hidden, two labellers with the written rule (which first asks who the reply is aimed at: the target, or the person being replied to): "replies ignore the thread and push claims about the target" is judged true for at least p% of hunters and at most q% of the others. **Scored on hunters who qualify on dead-thread arrivals alone** (three or more dead-thread arrivals in three or more rare-bin subs, ignoring the off-context score). Hunters who needed the off-context score to qualify are read and reported separately and do not count toward the verdict. If fewer than 20 dead-thread-only hunters exist, K7 is scored on all hunters, the result is marked "partly circular", and its confidence is capped at low. | rehearsal read of 30 + 30 in W4-W5 | behavior only |
| K8 | x-y% of development-period hunters are hunters again in the test window, compared with the recurrence of baseline accounts picked by the same rule (accounts picked for being extreme look less extreme next time for purely statistical reasons). | recurrence across development windows | behavior only |

**Routes and discovery**

| # | Form | Range set from | Label |
|---|---|---|---|
| L1 | x-y% of arrivals for each primary target are link-traced, against u-v% for placebo names; traced arrivals peak within h hours of the trigger and untraced ones show no peak. | W6 mainly (chat log starts Nov 3); low confidence | behavior only |
| D1 | Home-sub members are r1-r2 times more likely to appear in outside threads that mention the target than in the same subs' other threads; for salience-matched placebo names the lift is at most r3; the reverse flow is at most r4. | E3-W5 | behavior only |
| G1 | With scoring frozen on development months: at least k of the listed target anchors rank in the top N title-and-body words on the test months; between m and n unlisted words pass the error control (maximum-statistic rule, section 9.4); placebo names do not. | development months with M2 output | behavior only |
| TS1 (FOLDED into section 9.6 on Dec 1 2026; no separate row is scored or reported) | Reply-timing shape (section 9.5): six fixed per-thread statistics of reply delays and gaps, visible against invisible threads and target against placebo names. Description only: no range, no verdict. | E3-W3 pooled | behavior only |
| RS1 (DROPPED Dec 1 2026; not run) | Within-thread reply similarity (section 9.5): four fixed per-thread statistics of pairwise similarity among replies with text, against a same-sub baseline; visible against invisible, target against placebo, outsiders against regulars. Description only: no range, no verdict. Never evidence of coordination alone. | E3-W3 pooled | behavior only |

**Coordination**

| # | Form | Range set from | Label |
|---|---|---|---|
| C1 (was primary; DEMOTED to descriptive Dec 1 2026: no verdict) | The DCI for untraced hunting arrivals, pooled over primary targets, is between a and b, and differs from the same index for placebo names and for matched-volume mentioners (expected higher; read two-sided, section 8.3). The comparison-group indexes are reported with their ranges and are not expected to equal 1. Scored on chance model A (keeps the day) at the 24-hour window; the other models and windows are description (section 10.3). | E3-W5 DCI in all three groups | coordinated |
| C2 | Between m and n candidate groups per window, and between m' and n' meet the type 3 rule with three kinds of evidence; the placebo pipeline yields at most z, and the count is at or above the 95th percentile of the counts the same pipeline finds on shuffled data. (Was primary.) | E3-W5 counts | coordinated |
| C3 | Share of hunter account-windows by type: lone x-y%, in a swarm x-y%, in a candidate group x-y%, in a type 3 group x-y%, unsorted x-y%. | E3-W5 split | coordinated |
| C4 | The number of hunter pairs above the home-regular claim-mix cut is r1-r2 times the number expected from home-sub regulars. | E3-W5 | coordinated |
| C5 | Near-duplicate texts across different hunter accounts: at most n per window. (Zero is a legitimate prediction. Replaces the templating measure.) | E3-W5; the Nov 3-29 search found none | coordinated |
| C6 | At most n claim bursts per window reach 3+ rare-bin subs from new-to-sub accounts within 6 hours. | E3-W5 | coordinated |
| C7 | x-y% of eligible mentions in the test match a usable index claim (how fast the index goes stale). | an early index scored on later development windows | behavior only |
| C8 | x-y% of new claim clusters about a primary target with 20+ Reddit instances were circulating in a logged chat or stream first; among bursts that involve a type 3 group the share is lower by at least d points. | W6 only; low confidence | behavior only |
| V1 | CooRTweet and the DCI pipeline agree on at least x% of linked pairs. (A check of our code, not a finding and not a second test: the package has no chance model.) | E3-W5 | n/a |

**Symmetry, signs of inauthenticity, the alarm**

| # | Form | Range set from | Label |
|---|---|---|---|
| S1 (was primary; DEMOTED to descriptive Dec 1 2026: no verdict) | For each primary target, each hunter's "against" share is computed from that account's coded replies, and the average across hunter accounts is between a and b (interval by resampling accounts; scored on the estimate, descriptive sense, section 16). The reply-weighted share is reported beside it. Two-sided for each target; all four cells (2 targets x 2 directions) are reported with counts of accounts and replies, whichever way they fall. Read only after the audit by direction (section 10.2). | E3-W5 stance split | behavior only |
| S2 | Stance agreement: kappa at least 0.6. | rehearsal double-coding | n/a |
| H1 | Arriving accounts are r1-r2 times as clustered in ID space as first-time commenters in the same subs and weeks; x-y% of hunters' target replies are self-deleted within 36 hours against u-v% of their other comments. (Scored only if the calibration and field checks pass.) | E3-W5 | inauthentic (signs) |
| R1 (PARKED Dec 1 2026; not run) | Arrivals' replies end with a score of 0 or less in x-y% of cases, against u-v% for regulars' replies in the same threads; the ratio has a lower confidence limit above 1 (exact test stratified by thread, one-sided at 5%; secondary, not Holm-corrected; outcomes as in section 16). Reported by direction, per sub, beside placebo-name arrivals, and with the share of replies showing any vote activity. Unscorable if the score-field check fails. | E3-W5 | behavior only |
| B1 | In panel subs, x-y% of hunting arrivals fall in a brigade-alarm hour (expected close to the share of all comments that do), and x-y% of swarm comments do (expected well above). | W4-W6 panel weeks | behavior only |
| A1 | The v7.1 model (re-pull model) flags x-y% of hunters at the strict line (expected low; the model was not built for this). | E3-W5 | n/a (description) |
| A3 (deferred) | x-y% of hunters, and of type 3 group members, have a Bot Bouncer "banned" listing within 60 days, against matched mentioners, by account-age band **and by direction**. Never used to settle a comparison between directions. Scored only after the locks open and the hand-check of 11.2 is done. | weekly-check base rates; low confidence | automated (platform listing, "consistent with") |

Old A2 (timing rhythm) is gone. M1c is a development-period analysis and M3 has its own pre-registration; neither
is in this list.

**The headline since Dec 1 2026** is the outcome of M1b, and of P1-NE if it has joined the primary set: hit,
miss, undetermined or unscorable for each, stated with the ratio and its interval. Everything else is reported
as description and is never promoted to a finding afterwards. With one primary no correction is needed; with two,
Holm's method is used (section 16). The headline is a statement about the search channel. Even a hit on both
does not license "bots", "paid" or a named source. (Before Dec 1 the headline was "N of 7 primary hit", with
Holm across seven.)

## 16. Scoring rules, unscorable rules, minimum sizes

- **Scope since Dec 1 2026.** Verdicts (hit, miss, undetermined, unscorable) are given only for the primary set:
  M1b, and P1-NE if it has joined. For every descriptive measure the same estimates and intervals are computed
  where cheap and printed with their comparison groups, with no verdict; a descriptive measure below its minimum
  size is printed as counts only. The rules below that speak of "primaries" and "secondaries" are kept as
  written and now apply as reporting rules.
- Range ends count as inside. Rates are counts divided, with 95% Wilson intervals; rare-event counts (M1a, U1,
  C5, C6) use exact intervals. Shuffle results give the observed value, the shuffle mean and the 95% shuffle
  range. Every rate is printed with its placebo and comparison-group rate (section 1.1).
- **Ratio predictions have four outcomes** (since Dec 1 2026 a verdict is given only for the primary set, M1b and P1-NE if it joins; for every
  other ratio measure the same interval is computed and reported with no verdict). To compare two small counts the exact test asks: given
  the total number of events, is the share that fell on the target side bigger than chance would give? *Hit*: the
  lower limit of the ratio is above 1 (one-sided at 5% for a single primary; at its Holm level if there are two). *Miss*: the upper
  limit is below the smallest ratio worth caring about (r0, fixed in the predictions file from the development
  months). *Undetermined*: the interval contains both 1 and r0, so the data cannot tell. *Unscorable*: as defined
  below. A count range ("between m and n") is scored on the estimate only and is labelled descriptive: it has no
  error control. When a comparison arm has zero events in n units, the result states the upper bound (about 3/n)
  and never an infinite ratio.
  - **M1b, owner decisions Dec 3 2026 (after the independent review of the Lamp test; the predictions file
    governs).** (a) *Miss* uses the upper end of the two-sided 95% resampling interval that `m1_sep.py` reports
    (its 97.5th percentile), not the one-sided 95% limit worded above; a miss is slightly harder to reach. An
    interval end the script writes as "unbounded" is read as infinity. (b) *Hit and miss together.* A result can
    pass the one-sided test and also have its upper end below r0 = 1.25. It is then reported as **"hit, smaller
    than 1.25"** (`hit_small` in the scorer): an effect, smaller than the smallest ratio worth caring about. It is
    a fifth outcome for M1b, not a miss. (c) *Zero events in the invisible arm.* With no matched invisible thread
    drawing an outsider, no ratio is reported. The result states the bound (invisible rate under about 3/n; ratio
    at least the visible rate over 3/n), and the outcome is decided by Fisher's exact test on the matched counts,
    one-sided, as pinned below for events that are not rare: hit under 0.05, otherwise undetermined. That test
    ignores the matching groups and is used in this case only. (d) In the one-sided p, a resample with no event
    in either arm counts as "at or below 1". (e) The scorer scores only the registered run (resamples, seed,
    matching, index, pinned hashes, months and item window as listed in the predictions file) and answers
    "unscorable" with the reason otherwise.
  - **M1b, owner decisions Dec 3 2026, late (after the second independent review; the predictions file
    governs).** (f) *Hit.* Two one-sided tests at 5%, both needed: the outsider ratio above 1, and the outsider
    ratio above the regulars' ratio. The reason is the cut on the unfindable arm (section 8.2): with no effect it
    pushes the outsider ratio above 1, and regulars lose replies to the same cut. In the second p, a resample in
    which the ratio of the two ratios is not a finite number counts as "at or below 1". Needing both tests does
    not raise the chance of a false hit, so nothing is corrected. (g) A missing p or a missing
    outsiders-over-regulars block is unscorable, not "not a hit". (h) *Zero events:* the Fisher path of (c) stays;
    low confidence is added when the regulars' own one-sided p is below 0.05. (i) A same-sub interval that is
    unbounded at both ends is no reason for low confidence. (j) *The registered run* also means: the pinned
    first-seen index module; for a fallback window, a start on or after its no-data date (section 3, rule 2);
    every next-month reply source the window needs holding rows, with its first row on the next month's first
    day and its last row after the end of its 7th day (UTC; since review 3, B-2; a gap between the two is checked
    by hand, review 4); every day of the item window holding at least one trigger row; and (since review 3, S-3)
    a committed predictions file that holds the sha256 of the running `m1_sep.py`. (k) Lamp is the only primary and P1-NE has not joined: alpha is 0.05, no Holm.
  - **M1b, owner decision Dec 4 2026 (the predictions file governs).** (l) The cut is now the same in both arms
    (section 8.2), so the reason given in (f) no longer holds as written: with no effect the outsider ratio is
    near 1, not above it. The two tests of (f) are both kept; the second is a second guard, for a cut that falls
    at different moments in the two arms. (m) The scorer copies into its output, for each arm, what the cut
    removed and how soon it fell. No outcome rule reads those numbers.
- **The exact test, pinned.** For each arm there is a count of events k and an exposure E (the number of units
  that could have had the event: threads for M1a and U1, account-windows for K3 and Q1). The exposures differ
  between arms, so they enter the test:
  - **Test.** Given the total k1 + k0, the target count k1 is binomial with success chance p0 = E1 / (E1 + E0)
    when the two rates are equal. The p-value is the chance of k1 or more:
    `scipy.stats.binomtest(k1, k1 + k0, p0, alternative="greater")`. This is the exact rate-ratio test for two
    Poisson counts with unequal exposure.
  - **Interval.** The Clopper-Pearson interval for the binomial share p is mapped to the rate ratio by
    (p / (1 - p)) x (E0 / E1). The two-sided 95% interval is reported. "Lower limit above 1" is the same thing as
    the p-value passing its level (0.05 for a single primary, or its Holm level if there are two; descriptive measures have no level). "Upper limit below r0"
    uses the one-sided 95% upper limit.
  - **When events are not rare.** If the event rate in either arm is above 5%, a count can no longer be treated
    as Poisson. Then Fisher's exact test on the two-by-two table of units with and without the event gives the
    p-value (one-sided), and the risk ratio is reported with the interval from
    `scipy.stats.contingency.relative_risk`. M1a, U1, K3 and Q1 are expected to be far below 5%; K4 may not be.
    R1 and P1 have their own stratified tests (sections 11.2 and 9.5).
  - **Multiple testing since Dec 1 2026.** With one primary (M1b) there is nothing to correct: it is tested
    one-sided at 5%. If P1-NE joins before the freeze there are two: the smaller p-value is compared with 0.025
    and, if it passes, the larger with 0.05 (Holm). M1b is scored once, on the test windows pooled, so the three
    windows do not add tests. Descriptive measures are outside this and carry no verdict. (As first written,
    Holm ran across seven primaries: 0.05/7, 0.05/6 and so on.)
  - **Pooled placebo arm.** Events and exposures are summed over the four placebo names. A unit is counted once:
    an account-window that mentions several placebo names is one unit of exposure and at most one event, and a
    thread with several placebo names is one thread. A unit that involves both a target and a placebo name (an
    account-window mentioning both, or a thread naming both) is counted in the target arm only for the scored
    test, so that the arms do not share units; the number of such units is reported, and the test is repeated
    with them in both arms as a check. The rate for each placebo name is printed beside the pooled one.
  - The `scipy` version is pinned in the frozen file.
- **Power is stated before the freeze.** The power of each ratio prediction (the three primaries and Q1, Q3, K4) is computed from the development
  rates and printed in the predictions file. If power to detect a true ratio of 3 is under 0.5, the windows or
  targets are pooled as already allowed for M1a, and the file says so. For orientation, with equal exposure and the
  first Holm step (one-sided 0.05/7): against 5 comparison events, 18 target events are needed to show "more
  than" (32 to show "at least twice"); power is about 0.08, 0.35 and 0.89 for true ratios of 2, 3 and 5. A
  comparison arm with three times the exposure lowers the 18 to 8, so comparison arms are made as large as the
  data allow. (These orientation figures were for seven primaries and for ratios of two
  counts. Since Dec 1 2026 the one scored ratio is M1b; its power is given with its minimum below.)
- **Unit for rare-count tests.** The test for M1a and U1 counts **threads with at least one qualifying reply**
  (and, as a second version, **accounts with at least one**), not replies: replies come in clumps, and one busy
  account or one thread can supply most of them. Every count in the results is printed with three numbers beside
  it: the distinct accounts behind it, the distinct threads, and the share that came from the single most active
  account. The reply count is still reported, as description.
- **Minimum sizes.**
  - A rate needs at least 30 units in its group; a comparison needs 30 in each group.
  - Tier precision: 100 per cell (50 for A), two labellers.
  - Off-context validation: 200 replies enriched for low scores (100, 50, 50; section 7.3), up to 400; at least 20
    agreed positives; two labellers.
  - Same-sub percentile: 200 scored ordinary replies in the sub, otherwise the bin's distribution.
  - M1a: at least 500 wrong-person threads in each arm, and both labellers agreeing on each counted reply. If the
    development months show fewer than 10 threads with such a reply a month, M1a is written as a count range and not as a
    ratio, and T1, T2a and T2b are pooled (said in advance).
  - U1: at least 500 eligible dead threads with a target mention and 500 matched non-target ones (more matched
    threads are better: see the power note above).
  - M1b: at least 150 invisible and 300 visible threads after similar-sub matching (it was 200 invisible under
    same-sub matching, which one month cannot reach: 31 in September). If a single test window is short, T1, T2a
    and T2b are pooled (said in advance). The same-sub check needs 30 matched invisible threads, otherwise "not
    available". For orientation, from the September development month (first primary target, posts): 313
    invisible and 1,048 visible threads before matching, about 40% of threads in each arm drawing an outsider.
    That is a ceiling of about 190 invisible threads in a 14-day window and about 570 in the three test windows
    pooled; the number that survives matching is lower and comes from the rerun. (**Owner decision Dec 3 2026:**
    for the comment unit of section 8.2 the minimum is the same, 150 matched invisible **and** 300 matched visible
    threads at the similar-sub level, and the scorer enforces both; its first version asked for 30 invisible only.
    The orientation figures in this bullet are for the post unit and are kept as written. For the comment unit,
    the two-week rehearsal check, Sep 8-21 2026, had 245 matched invisible threads.) At a 40% base rate, the smallest
    ratio detectable with 80% power (one-sided 5%) is about 1.28 with 200 invisible and 600 visible threads, about
    1.33 with 150 and 450, and about 1.8 with the 31 and 302 that same-sub matching gave. Threads cluster within
    subs, which widens all of these. So the lower minimum costs little power; the real cost of the change is the
    weaker control for sub differences (section 8.2).
    **Power as the single primary (Dec 1 2026).** Tested one-sided at 5%, the smallest detectable ratio is as
    above: about 1.33 at the minimum, and about 1.16 at the ceiling of 570 invisible threads with three times as
    many visible ones. The pooled development estimate for July to September was 1.12 (interval 0.91 to 1.41). If
    the true ratio is near 1.12, power is about 25% at the minimum and about 60% at the ceiling, before allowing
    for clustering within subs. So "undetermined" is the likeliest outcome, and it will be reported as that. If
    P1-NE joins and M1b must pass 0.025, the detectable ratio at the minimum rises to about 1.38.
    **Windows in the single verdict, and what happens if a dump is missing (decided Dec 1 2026).** T2a and T2b
    (Dec 1-28) were already December. The owner's decision to add the rest of December gives T3 (Dec 29-31), so
    the verdict pools T1 + T2a + T2b + T3: 45 days, Nov 17 to Dec 31. December stays locked until its existing
    rules open it. If a dump has not appeared by its no-data date (section 3), the verdict is given on what
    exists, in this fixed order, and never by choosing afterwards:
    - December missing: T1 plus the sealed reserve window (Oct 6-19), which was sealed for exactly this case.
    - November missing: T2a + T2b + T3 plus the reserve window.
    - Both missing: the reserve window alone, and M1b is unscorable if it is under the minimum.
    The reserve window is not added when both dumps appear.
    **Dec 3 2026 (independent review of the Lamp test; for the owner to confirm with the predictions file).** The
    fallbacks above cannot be run as written: `m1_sep.py` never reads the sealed reserve window, and a row from it
    stops the run. The predictions file therefore fixes its own list, which governs for M1b: no January 2027 data,
    items through Dec 24; no December dump, items Nov 17-23 only (likely under the minimum, then unscorable); no
    November dump, unscorable. The review also found that comments in a month's last 7 days are used only with the
    next month's replies (an extra pass over that month's comment dump, each reply checked against its own
    month's first-seen index). The power table below predates all of this.
    **Owner decision, Dec 3 2026, late (second review):** the fallbacks are tied to dates. Fallback 1 only if the
    January data is not there by 2027-03-15, fallback 2 only if the December dump is not there by 2027-02-15, no
    November dump by 2027-01-15 means unscorable; the first registered run that is scored is the verdict (section
    3, rule 2).
    **Owner decision, Dec 3 2026 (evening): 27-day look-back for the window that starts Nov 17.** That window's
    28th look-back day (Oct 20 UTC) holds the last four hours of the seal, so its threads could not be placed in
    a similar-sub group. For that window only, the look-back is 2026-10-21 to 2026-11-16 UTC and the activity and
    mention counts are multiplied by 28/27 before binning; all other windows keep 28 days (section 8.2). October
    is read for this look-back only.

    Power under each case, at the ceiling (every invisible thread matched, three visible threads for each, a 40%
    base rate, no allowance for clustering within subs; real figures will be lower):

    | Pooled windows | Days | Invisible threads, ceiling | Smallest detectable ratio (80% power) | Power if the true ratio is 1.12 |
    |---|---|---|---|---|
    | T1 + T2a + T2b (before this decision) | 42 | about 570 | 1.16 | about 61% |
    | **T1 + T2a + T2b + T3** | 45 | about 610 | 1.15 | about 63% |
    | December missing: T1 + reserve | 28 | about 380 | 1.20 | about 47% |
    | November missing: T2a + T2b + T3 + reserve | 45 | about 610 | 1.15 | about 63% |
    | T1 alone (for comparison) | 14 | about 190 | 1.29 | about 30% |

    T3 adds three days, so it raises power only slightly. More power would need more unread days: the reserve
    window in every case, or a January 2027 dump if one appears. Neither is part of this decision.
  - P1: at least 30 eligible posters and 100 threads of each kind (target-naming and control), and the same for
    the placebo names; unscorable if the extra data pass was not run.
  - TS1 (folded into section 9.6 on Dec 1 2026; no minimum of its own): threads need at least 5 direct replies
    within 7 days; 30 eligible threads in each arm for a comparison.
  - RS1 (dropped Dec 1 2026; not run): threads need at least 5 direct replies with text of 8 or more words from 5 different accounts; 30
    eligible threads in each arm.
  - Query fit: 5 comments outside the excluded subs per account.
  - L1 and C8: chat coverage with gaps under 20% of stream hours.
  - D1: at least 30 arriving home-sub members and at least 3 placebo names that pass the salience match.
  - M2: a word needs a minimum number of threads and subs (provisional: 50 threads in 5 subs) **[dev]**.
  - H1: at least 50 arriving accounts, and the calibration error inside the bound fixed in the predictions file.
  - A claim needs 20 instances from 10 accounts in a window; claim-mix needs 8 instances per account and 20 such
    accounts.
  - DCI: at least 50 untraced arrivals from at least 20 accounts for the target and window, otherwise targets are
    pooled; if still short, unscorable.
  - Type shares: at least 30 hunter account-windows. Blind read: at least 20 dead-thread-only hunters; otherwise all
    hunters (at least 20), marked "partly circular", confidence capped at low. A1, A3: 20 accounts.
- **Unscorable**, not missed, when:
  - a minimum size is not met, or the tier cell is not primary;
  - **the dump for the window has not appeared by its no-data date** (sitewide predictions), or a panel week
    could not be pulled;
  - step zero was not done, or did not confirm the exclusion operator (Q1, Q2, the string reading of K6), or left
    a spelling ambiguous (that spelling leaves M1);
  - step zero part 4 (comment search) was not done: the string reading of K6, Q1 and Q2 is scored on post triggers
    only (unscorable for comment triggers), and M1's comment-exposed version is reported but not scored;
  - the off-context score failed validation (K4; the hunting-arrival rule then uses dead-thread only);
  - kappa is under 0.6 (S1, K7), or positive agreement is under 0.70 (M1a, off-context validation); the direction
    rule in type 3 falls back to "not assessed";
  - the ID calibration or a field check failed (H1; kind D of the three-kinds rule is then unavailable);
  - the score-field check shows the kept score is a first-seen value, or cannot say (R1; parked Dec 1 2026);
  - a completeness check fails for more than 5% of the window's hours (checks use counts per hour against the
    same hours in neighbouring weeks, not gaps in ID sequences);
  - a thread hit the Pass 2 cap in a month filtered without the pre-cap fields (that thread leaves the dead-thread
    cut, U1, the natural-bait exclusions and the hunter rule; counted);
  - a Bot Bouncer lock is closed, or the hand-check is not done (A3; kind E unavailable).
- When kinds D and E are both unavailable, a group can still reach three kinds through A, B and C. If it cannot,
  it stays a candidate group and the results say which kinds could not be assessed.
- Two-part predictions: both hit = hit, one = partial, none = miss; an unscorable or undetermined part is set aside
  and named.
- Short test windows will make several of these unscorable in T1. That is expected and will be shown, not hidden.
  T2a and T2b may be pooled for a prediction only where the predictions file says so in advance.
- A verdict, once written, is never changed.

## 17. Privacy and safety rules

- Reddit usernames are hashed with `C.H` in `scripts/repull_run/common.py`. The salt is never printed, logged or
  copied. Files holding names or comment text stay in the private data folder and are never committed.
- **Author ids are hashed where they are filtered.** On the pod, ids are hashed before anything is written, with
  a salt made for this study that is passed in at run time and never written to the pod's disk or logs. The M2
  table has a deletion date.
- **No per-account labels are published.** Public output is aggregate: counts, rates, intervals, type shares,
  per target x direction. No individual, and no account that may be a real person, is called a bad actor, a
  brigader or a bot. The existing exception stands unchanged: an account may be named only once Bot Bouncer has
  banned it, under the rules already in force.
- **No profiling of individuals.** No authorship model, no account-by-account write-ups. Cohort signals,
  profile-following checks and the predictions log are aggregate. An aggregate "linked to" figure is never
  allowed to be read as "these accounts are bots": every such figure states what the method cannot tell apart.
- **Wording** follows section 1.1: the claim label, the fixed confidence phrases, the claim ceiling, and base
  rates beside every number.
- Example comments in public files are paraphrased or left out; none is quoted in a form that can be searched.
- **Claims about real people.** The index records repetition, not truth. Claims that are serious allegations
  appear in public only as a type and a label ("conduct allegation D-A"), never with their wording. The wording,
  the nickname lists and the quoted sources stay in the private repo. Nothing in this study repeats such a claim
  in a public file, and this draft does not either.
- **Symmetry is a safety rule too.** Every table shows all targets and both directions. The person running this
  study belongs to one of the communities involved; blind sheets with masked names, the placebo pipeline and
  fixed symmetric cuts are there so the result cannot be steered, and so it cannot fairly be read as partisan.
- Chat accounts are never linked to Reddit accounts or to real identities. Chat is used as dated claim and link
  counts only.
- **Bot Bouncer locks.** Listings dated Nov 3, 2026 or later stay unread until forward test 1 is scored on Dec 1
  and its results file is committed. Listings of Dec 1-31 stay locked until forward test 2 is scored (Jan 1,
  2027) and its results file is committed. This study opens no Bot Bouncer file itself: every read goes through
  `wbc.Guard`, which also drops the second test's drawn accounts' listings until Mar 1, 2027. The daily pull from
  Dec 1 changes how often listings are saved, not when they may be read.
- **No interference with the second forward test.** No account found by this study is sent to the review queue or
  reported anywhere before Jan 1, 2027 if it is in that test's drawn list, and nothing published joins membership
  in the draw with any finding here.
- **Reddit itself.** No Reddit API calls, no scraping, no sign-in by any script. Live Reddit search is used only
  for step zero, by hand, with non-person words. **No posting, except M3 posts made by the owner by hand under
  section 12** (and a step-zero test post only if decision 3 allows it). No contact with accounts, ever. Claude
  never posts, searches or submits on Reddit.
- **M3 adds its own rules** (section 12): logged-out-visible data only, no moderator view, counts and delays
  only, a stopping rule, an aggregate debrief.

## 18. Threats and confounds

| Threat | How it is handled |
|---|---|
| **Keyword ambiguity** | Tiers with measured precision in three strata; primary cells only; tier D and exclusions counted; game and music subs skipped on the pod and counted. Every false match so far was another person with the same name. |
| **Fans search too** | Placebo names; matched-volume comparison; the hunter threshold needs repetition across subs; M1a, where a fan has no reason to be in the thread; and the claim ceiling. |
| **Search behavior assumed** | Step zero, dated, repeated at the end (post search confirmed Nov 30 2026; comment search confirmed in part 4, Dec 4 2026); ambiguous spellings left out; Arctic Shift search never used to decide visibility. |
| **The exclusion operator may not work** | Step zero item 6. Until confirmed, "avoids the excluded subs" is not read as following the string. |
| **Banned from the excluded subs** (an ordinary critic looks "home-avoidant") | The exclusion signature is never a rule alone; K6 is matched on mentions outside the feud subs, total comments and stance direction, and must beat every placebo exclusion set; the blind read checks what the replies look like. |
| **The suggestion list can be pushed by people, and curiosity keeps a string popular** | A suggestion is treated as proof that a query was frequent, nothing more. S2 is exploratory. |
| **Other channels match differently** (search engines, alert tools) | M1 is worded as "the channel that matches the exact token". Natural bait is split by thread age. |
| **Search-engine traffic to old threads** | Matched non-target late-reply base rate and placebo-name threads; it is controlled, not removed, and the results say so. |
| **Inbox notifications and spam** | Repliers already in the thread and replies with links are dropped from natural bait. |
| **Dodge spellings belong to one side** | Stance matching; within-thread before/after; the wrong-person arm as the headline; the invisible arm reported in three groups (near-miss, dodge, glued), the near-miss group being the least one-sided. |
| **M1b matches across similar subs, not within one sub** (weaker control for sub differences) | Sub groups are fixed in advance (mention-rate bin x activity band x topic group, topic assigned blind from names only); the same-sub version is reported as a check, and a disagreement marks M1b low confidence; the ratio is shown by topic group and bin; M1a, the headline, still compares within sub. |
| **The Jul 20 switch coincides with publicity** | Difference-in-differences against placebo names, placebo dates, a pre-trend plot (not relied on), a narrow window; reported as development-period, low confidence. |
| **Name mix-up jokes in wrong-person threads** | Coded separately by two labellers and excluded from M1a. |
| **Exposure** (popular threads draw outsiders whatever they say) | Match on thread size and age at reply time. The 36-hour score is used only as an exposure stratifier, never as a signal (the one exception is the reception measure R1, section 11.2), and with a warning: it is one fuzzed snapshot and partly reflects the outsiders themselves. |
| **Reverse causation in M2** (outsiders bring the word) | Title and body words only. |
| **Many words, some high by chance** | Shrinkage, a shuffled null with the maximum-statistic rule, placebo words shown, blind coding of unexpected scorers. |
| **Sarcasm, quotes, subject-changing** | Quoted lines are stripped; a claim quoted to rebut it is a wrong match; a written off-context rule with explicit lines for these; two labellers; an agreement bar (positive agreement on a sample enriched for positives). |
| **Drama-sub culture** (short, ironic replies are normal) | Feud subs are comparison ground; the score is a same-sub percentile; short replies are their own stratum. |
| **Daily threads and megathreads** (the post has no topic) | The primary score uses the parent, not the post. |
| **Pile-ons look like the pattern** | The dominant thing in the feasibility week. Pile-on threads go to the swarm rule; lone replies and multi-sub counts do the separating. |
| **News shocks** | News days are defined mechanically (a target's home-sub mention volume above the 95th percentile of development days) and results are split by them; the Oct 20-26 week is in the rehearsal as the organic baseline. |
| **Shared fandom looks like coordination** | Claim-mix cut set on home-sub regulars; DCI against three chance models (day, time of day, both) at four windows; links kept only under false-discovery control (Benjamini-Yekutieli over all account pairs); group counts compared with what the same pipeline finds on shuffled data; traced bursts removed; repeated co-arrival; three kinds of evidence. |
| **Coordination is not inauthenticity** | Claim labels; in published data automation and coordination are largely unrelated, and the most coordinated groups can be ordinary activists; nothing here is worded as "bots". |
| **A new-account cluster may be new fans** | Compared with all first-time commenters in the same subs and weeks. |
| **IDs may not rise with time** | Calibrated first, on 2026 records per month, comment IDs included; otherwise ID-space only or dropped. Comments are never dated or ordered by ID unless the fit passes. |
| **Topic interest explains directional flow** | Placebo names the home sub discusses as often; reverse direction; pre-period. |
| **Labels that encode who reported what** | Bot Bouncer outcome only by age band and by direction, after a two-labeller hand-check; never used to settle a direction comparison. |
| **Base-rate neglect** | With a rare behavior, most flags from even a good rule are false. Placebo counts beside every flagged count; no accuracy claimed. |
| **Labeller bias** | So far one labeller who knew the hypothesis. From here: written rules, two labellers, names masked, sub and account hidden. |
| **The archive stops** | No-data dates; panel-only fallback named in advance; raw files kept; December treated as the last sitewide test; time-limited work first. |
| **Arctic Shift ingest gaps** | Per-hour completeness check per month (by counts per hour, not ID gaps; how the existing check works is an owner to-do, section 23); the Oct pilot matched the API pulls 100%; windows with gaps are unscorable for the affected measures. |
| **Deleted and removed content** | Dumps hold a comment as first seen plus a 36-hour re-read. Comments removed at once are missing, so prevalence is a floor. Removed parents get no score. The floor is uneven: subs with strict automatic filters under-count, and the gap may differ by direction. |
| **Missing parents and posts** | Earlier months as look-back (June for July); real records preferred over ID estimates. |
| **Partisan framing** | Symmetric cuts, all cells shown, direction prediction two-sided and computed per account, upstream steps audited by direction, platform action reported by direction, blind coding, placebo names. |
| **Multiple comparisons** | Since Dec 1 2026: one primary (M1b), scored once on the test windows pooled, and one conditional primary (P1-NE); Holm only if there are two; everything else descriptive with no verdict. (Before: seven primaries with Holm, the rest secondary.) |
| **A wide design read as many confirmations** | Explore wide, confirm narrow: descriptive results are labelled as such in every table and are never promoted to findings afterwards; a pattern seen there can be confirmed only by a new, dated prediction on data not yet read. |
| **The single primary may be underpowered** | Stated in advance (section 16): at the development estimate of about 1.12 the likeliest outcome is "undetermined" (power about 63% at best with T1, T2a, T2b and T3 pooled). The windows pooled, and the fallback if a dump never appears, are fixed now. The minimum sizes, the pooled test windows and r0 are fixed before the test data is read. |
| **No ground truth** | The blind read, M1a and natural bait are the nearest things; the planted-group test bounds what the coordination pipeline can see; M3 if it runs; rates against comparison groups, never "bots found". |
| **Selection on one known case** | The origin case shaped the definitions; it and its echo are excluded from scoring. |
| **Sources we cannot see** (Discord, X, private chats) | Trace and origin tests read one way only. |
| **Placebo names are from the same scene** | If one is itself hunted the test gets harder to pass; noted, not corrected. |
| **Index goes stale** | C7 measures it; the frozen procedure finds new clusters each window. |
| **Low counts** | Likely the biggest practical risk. Minimum sizes and unscorable rules are fixed in advance. Ratio predictions have an "undetermined" outcome and a power table before the freeze; tests count threads and accounts, not replies. |
| **M3 risks** (rules, ethics, retaliation, contamination) | Section 12: run last, small, disclosed, or not at all. |

## 19. Critical review: where the approach is still weak

1. **The panel cannot see the phenomenon.** The origin case happened in a dead sub outside the 18. In the
   feasibility week 93% of triggered replies were in five home subs. **The sitewide dumps are the study**, and
   they are the part now at risk.
2. **The strongest observational test is a rare event.** M1a may produce single-digit counts. It was primary (demoted to descriptive on Dec 1 2026)
   because of what one such reply means, not because there will be many. At about 5 comparison events, only a true
   ratio near 5 is likely to register in one window (section 16), so "undetermined" is a likely outcome for the
   ratio primaries in T1.
3. **M1 depends on a test not yet run.** If step zero shows Reddit search is fuzzier than the documents suggest,
   the invisible arm shrinks.
4. **The query fingerprint is weaker than the first draft made it.** Fit is nearly automatic, the exclusion
   signature rests on an undocumented operator, and S1's popularity is partly curiosity.
5. **"Synchronized emergence" fits the phenomenon badly.** A hunter who replies 16 days late is not synchronized
   with anything. Kept as secondary (C6).
6. **The three-kinds rule will leave most candidate groups unsorted** in 14-day windows. That is the honest
   outcome; "candidate group" is a lead, not a finding. The rule joins evidence by AND, which trades recall for
   precision; the planted-group test (section 13) states the smallest group the pipeline could see.
7. **Clusters are topics more often than claims** (41% at 0.80), so the index needs hand labels and a per-claim
   check.
8. **Chat and stream sources are small and uneven.** Two targets, different kinds of source for each, one log
   starting Nov 3. Trace and origin tests cannot carry a headline.
9. **The off-context score is unvalidated.** The design stands without it.
10. **There is no positive class.** Nothing here is a detector with an error rate.
11. **Fourteen-day test windows are short, and there may be only two tests.** T1 is closer to a first look; T2
    may be the last. If the December file never appears, the confirmatory test is T1 alone.
12. **The validation checks are thinner than they sound.** The historical positive controls are a different kind
    of operation in files we do not have; Bluesky is a different platform.
13. **M2 is new.** No published precedent scores words this way. Treat its first run as exploratory.

## 20. Compute and cost

**No spend happens without the owner's priced go-ahead.** Rate: Runpod cpu3g at $0.04 per vCPU-hour; an 8-vCPU
pod is $0.32 per hour (the Oct pilot's shape).

**On the server (no cost), one sub or one day at a time, 3 threads, small memory:**
- panel and broad extraction and scoring (the `scripts/context_mismatch/` pipeline);
- everything after the pod: tiers, bins, arrivals, embeddings of the kept items, clustering, shuffles, the
  CooRTweet cross-check, M2 scoring, chat and transcript matching, scoring.
- Embedding ran at about 16 texts a second on 3 CPU threads in the feasibility pass (41 minutes for 14,595
  comments, about 630 MB of memory). Long runs are sized from that.
- Added by the literature-review changes, all on the server at no pod cost: 12 index runs per group (3 chance
  models x 4 windows); the coordination pipeline re-run on each shuffled dataset; the planted-group test (9 sizes
  x 100 plants = 900 pipeline runs on development data); the per-pair formula model (pinned `bicm` or `backbone`,
  section 10.3, plus a one-month check against the other); the M1c loop over placebo
  dates.
- Every job runs as a scheduled task under the job watchdog with a time budget, a status file, a half-run log and
  a line in the jobs record, and needs no Claude session to keep going.

**On a Runpod CPU pod (paid), one month per run:**
- Pass 1 over the comments file: keep comments that match the broad keyword set, every spelling with its pattern
  tag (this is what M1 needs); record trigger, thread and author ids; count tier D and skipped subs and keep a
  1-in-N sample; keep tier X items (the wrong-person arm).
- Also in pass 1, for each listed search string: an id-only row for every raw match outside the excluded subs.
- Pass 2: direct replies to match-set items (no text); triggers' parents and direct replies; all comments of
  trigger threads (capped per thread; `h_quiet` and the inbox flags are computed over the whole thread before the
  cap, and capped threads are flagged: section 7.2); every item in the month by authors of arrivals in rare-bin subs; any item
  that links to a trigger thread (for the trace test); matched non-target threads for the base rates.
- The same two passes over the smaller posts file. Output partitioned by day, author ids hashed on the pod, list
  of sha256 written.
- Built on `dump_filter.py` and the fixed download script from the Oct pilot (80 GB disk limit: one file at a time).

| Run | Estimate | Ceiling (pod stops itself) | Status |
|---|---|---|---|
| Sep, first (measures real hit volume, speed, file sizes, and the size the M2 output would be) | $0.96 | $1.60 | approved |
| Jun, Jul | $1.92 | $3.20 | approved (about $1 each) |
| Aug, Oct | $1.92 | $3.20 | approved as a contingency, if Sep shows enough volume |
| Nov (early Dec) | $0.96 | $1.60 | decision 10 |
| Dec (early Jan, if it appears) | $0.96 | $1.60 | decision 10 |
| **Seven months** | **about $6.72** | **$11.20** | |

**Not yet priced:**
- **The M2 output** (every comment's thread, sub, time and hashed author, plus post title and body words). Its
  size and the extra run time are unknown. The September run counts the rows it would write without writing them.
  It is priced, and needs its own go-ahead, after that.
- **Keeping the raw dump files** for seven months. File sizes come from the September run. Fetching them at home
  costs no pod time but needs disk; the choice and any cost wait for those numbers.
- **Old dump months for the positive controls** (2015 to 2020), if wanted.
- **M3**: no compute, but owner time, and possibly an ethics review.
- **The extra pass for P1** (section 9.5): the eligible posters' other posts and the top-level comments on them,
  from the kept raw files. Its size and run time are unknown until it is tried on one month. TS1 and RS1 need no
  new pass; RS1 adds embedding time on the server (about 16 texts a second in the feasibility pass).
- **The wave-attribution pass** (section 9.6): one pod run per month, September 2026 first (changed from May on Dec 1 2026), writing a pointer table and
  a slim activity table for every comment and post (no text), with hashed author ids. It is the same order of
  size as the M2 output and is not priced. It needs the previous month indexed for the 28-day look-back. No spend
  without the owner's priced go-ahead.

No paid model API is in this plan. Hand labels and blind coding are done by the owner and by Claude sessions on
the existing subscription. Estimated owner time: about 1 hour for step zero; 5 to 7 hours for second labelling
(tier samples, the 200-reply off-context sample, wrong-person replies, the index review), plus up to about 3 more
hours for each labeller if the off-context sample has to grow to 400, and under 1 hour for step zero part 4; 1 to 2 hours for the
blind read per test.

## 21. Order of work and owner decisions

1. **Now.** Owner reads this revision. **Decision 1:** the reply unit (section 4). **Decision 2:** the primary
   predictions: settled Nov 30 (afternoon) as seven, M1a, U1, K3, K6, K7, C1, S1 (section 22). Reduced on Dec 1 2026 to one
   primary, M1b, with P1-NE conditional (section 22). **Decision 11:** the wording for swarms and for type 4
   (section 1.2).
2. **Step zero, first week of December.** **Decision 3:** go ahead by hand; whether the public search URL may be
   opened in a browser given the Nov 13 no-API decision; whether a test post in the owner's own sub is allowed. Parts 1 to 3 were done on
   Nov 30. Part 4 (comment search) was done on Dec 4 2026 (section 22).
3. **September dump** (approved). On the server afterwards: field checks, ID calibration, sitewide tier precision,
   bins, lateness cuts, off-context validation, first counts of hunters, natural-bait replies and wrong-person
   replies, placebo run, and the size of the M2 output and of the raw files.
4. **Decision 4 (insurance):** whether to seal one already-published window as a reserve test in case the
   November or December file never appears. Recommended: seal W4 (Oct 6-19) and rehearse on W5 only. It costs half
   the rehearsal; it guarantees one sitewide held-out window. It must be decided before October is read.
5. **Decision 5:** write and date the M1c specification before the June and July files are read. Then June and
   July (approved), and August and October (approved if September shows enough volume).
6. **Decision 6:** where the raw files are kept and at what cost. **Decision 7:** the M2 output, priced, with its
   deletion date and its separate salt.
7. Provisional freeze of the single-account and multi-account measures on the development windows (a private
   note with a hash, not a public prediction). Run the planted-group test and the shuffled-data group baseline
   here. Score the rehearsal. Write down what missed and the one revision.
8. Build and hand-label the claim index. Owner reviews the private index and approves the public version's
   wording.
9. **Decision 8:** the historical positive controls (fetch old months, or record the check as not done). The planted-group
   test (section 13) now covers most of what this check was for.
   **Decision 9:** whether to run one aggregate account-status pass for the predictions log while lookups still
   work. Bluesky calibration proceeds if the recorder is in service.
10. Write `keyword-hunt-predictions.md` with numbers and the no-data dates. Include the power table and r0 for each
    ratio prediction, and the placebo fit table. Owner signs off on the ranges. Commit
    everything in section 14. Only then is test data opened.
11. **Test 1.** Panel and broad weeks Nov 17 and Nov 24; **Decision 10 (spend):** Nov dump, $0.96 / $1.60. Score,
    blind read, results file.
12. **Test 2.** December weeks as they are pulled; repeat step zero at the end of December; **Decision 10
    (spend):** Dec dump if it appears. Score T2a and T2b, or record "unscorable: no data" on the fixed date.
13. Deferred parts once the locks open: Bot Bouncer outcome (A3) after Jan 1, 2027, by age band, after the
    hand-check. Predictions log checked.
14. **Decision 12 (M3):** go or no-go, only after everything above, and only with the university question
    answered, Reddit told, and a public pre-registration. Not started if no permitted collection route remains.
15. **Decision 13:** what is published. Aggregates only, wording as in sections 1.1 and 17.

## 22. Owner decisions (Nov 30, 2026)

Recorded as given. Items marked **revisit** were approved before the changes in section 2.

1. Framing, the four types, the dev/test split: **approved**. The seven primary predictions: **approved, now
   revisit** (decision 2: six, with M1a and U1 in and K6, Q1, C2 out). Settled the same afternoon: seven, with K6
   restored (see "Owner decision, Nov 30 2026 (afternoon)" below).
2. Spend: September dump first, about $0.96 (ceiling $1.60): **approved**.
3. Spend: August + October (about $1.92, ceiling $3.20), if September shows enough volume: **approved as a
   contingency**.
4. Targets, placebo names and search strings: **approved**. Primary targets Hasan Piker and Destiny; secondary
   Ethan Klein/h3h3, David Pakman, Professor Dave, Asmongold; exploratory Hutch, Lonerbox (owner leads,
   unconfirmed). Placebo names: Ludwig, xQc, Pokimane, Atrioc. S1 is confirmed and may carry a primary prediction
   (it now carries M1a, through its bare token); S2 is exploratory only. The replay window starts in June 2026
   (June month, about $1, included) so the July publicity is a before/after.
5. Open questions:
   - (a) Widened reply unit as primary: **still undecided.** Recommendation in section 4.
   - (b) Swarms: **their own type (type 2) in every table, and counted the same as the other coordinated types
     in reporting.** Wording in section 1.2; **revisit** only to confirm that wording.
   - (c) The "natural bait" count may be a headline number: **yes**. It is now primary prediction U1.
   - (d) July look-back month (about $1): **approved**.
6. Months: September first, then June, July, August, October: **approved**.
7. Methods M1, M2, M3: **approved**, now with the conditions in sections 5, 8.2, 9.4 and 12.

### Owner decision, Nov 30 2026 (late): reserve test window sealed
Oct 6-19, 2026 is sealed as a reserve test window, in case the November or December dump never appears. When the October dump is filtered, every item created Oct 6 00:00 to Oct 20 00:00 Eastern goes to separate sealed files that are not opened until the predictions are frozen. The rehearsal uses Oct 20-Nov 2 only.

### Step zero record, part 3 (autocomplete), Nov 30 2026, about 12:00-12:30 ET (owner, by hand, reddit.com web)
Screenshots kept privately. Search box typeahead, desktop web:
- `hasan` (logged in, and again logged out in a normal, non-private window; identical lists, same order): hasan ohnepixel,
  hasan piker, **S1 verbatim** (3rd of 5), hasan valkyrae, hasan. S1 shows the plain magnifier icon, not the trending
  arrow, and not the clock icon Reddit uses for a user's own recent searches.
- `destiny`: destiny 2, destinyfomo, destiny 2 halloween stream twitch drops, destiny, destiny 2 unvaulting update
  (no exclusion string; game dominates).
- `ethan klein`: ethan klein response (trending arrow), ethan klein, ethan klein apology, ethan klein tamara, ethan klein hila.
- `asmon`: asmongold mother (trending arrow), asmongold, asmongold gta 6, asmongold controversy, asmongold reacts to ...
- `pakman`: pakman only.
- Repeat on a second computer in a Chrome private (incognito) window, logged out, same day (phone photos kept
  privately): `has` gives **S1 as the top suggestion**, then hasan piker, hasan dog, ha sisters, hasan valkyrae;
  `hasan` gives the same five as above, S1 3rd; `destiny` and `pakman` unchanged; `dgg` gives dgg snark, dgg, dg gats,
  dggtop, dgg trilogy (no exclusion string).
Reading: S1 is still offered site-wide five months after it was first seen, as a standing (not trending) suggestion,
and no other target shows an exclusion-style suggestion. The private-window repeat on a second device rules out account and
browser history: the suggestion is site-wide. Open: part 1 (does `-subreddit:` exclude?) and part 2 (token matching, own test post).

### Step zero record, part 1 (exclusion syntax), Nov 30 2026 (owner, by hand, reddit.com web, photos kept privately)
- `hasan -subreddit:destiny` (Posts, Relevance, All time): no r/Destiny post among the visible results (about six:
  r/LivestreamFail, r/Hasan_Piker), although several are about Destiny.
- `hasan NOT -subreddit:destiny` (as typed, All tab): no r/Destiny post among the visible results (r/confusedbythissmug,
  r/ShitLiberalsSay, r/Hasan_Piker, r/TankieTheDeprogram, r/popculturechat). One result is about Hasan Minhaj, an example
  of the wrong-person matches M1a relies on.
- Plain `hasan` (same tab and sort): no r/Destiny post near the top either, so the two searches above were not conclusive.
- Controlled test with a known matching post: `hasan subreddit:destiny` lists r/Destiny posts, incl. one titled about
  Fuentes vs Hasan "as Dictator". `hasan fuentes dictator` (Posts, Relevance, All time): that r/Destiny post is the
  **top result**, and a second r/Destiny post is 4th. `hasan fuentes dictator -subreddit:destiny` (All tab): **both
  r/Destiny posts are gone** from the post results (top results now r/SubredditDrama, r/MapBasedPolls, r/Hasan_Piker).
- **Result: the `-subreddit:` form excludes the named sub from post search results (Nov 30 2026).** The "avoids the
  excluded subs" measures (K6, Q1-Q2) therefore keep their meaning; they may be restored toward primary status at the
  owner's sign-off.
- Two side findings: (1) search does not require every word: posts matching only `hasan` rank below ones matching more
  words, so a query's match set is ranked, not filtered, by the extra words (relevant to M1's "visible" definition);
  (2) the AI summary panel above the results ("Sources: r/Destiny, ...") still cites the excluded sub, so the
  exclusion applies to the result list, not to that panel.
- `hasan -subreddit:destiny` sorted by **New** (Posts): newest results were 8, 10, 12, 31, 43 and 50 minutes old, from
  r/communism101, r/hasan_snark (2), an NSFW Turkish-language story sub, r/shopifyDev and r/FramioCam. Most titles do not
  contain the name, so the match is in the body, and several are plainly other people named Hasan (Turkish text,
  unrelated tech posts). Readings: (1) posts are searchable within minutes, so the search can surface fresh posts almost
  in real time; (2) a monitor using S1 sorted by New would be fed a steady stream of unrelated Hasans, the raw material
  of M1a's wrong-person arm; (3) no r/Destiny result on the first screen, consistent with the exclusion.
- Still open: part 2 (token matching with the owner's own test post).
- Earlier provisional reading (superseded): the `-subreddit:` form excludes the sub. Still needed to make it conclusive: the same search
  without the exclusion (`hasan`, same tab and sort) showing r/Destiny posts near the top, so their absence above is
  caused by the exclusion, and one check sorted by New.

### Step zero record, part 2 (token matching), Nov 30 2026, 12:18-12:45 ET (owner, own new public test sub, photos kept privately)
Six posts with a made-up word, one spelling each: A `zorblat`, B `Zorblat's`, C `zorblatt`, D `zorblatabi`,
E `zorblat_piker`, F `zorblat-piker`. Searched about 12-15 minutes after posting, Posts tab, sort New, in an incognito
window, logged out.
- `zorblat` finds **A, B, E, F**; not C, not D. (Below them, two older posts from other subs also appear; not checked
  whether they contain the word, so they are left out of the reading.)
- `zorblatabi` finds **D only**.
- `zorblat piker` finds **E and F only**.
Reading (Reddit post search, Nov 30 2026):
- Case-insensitive, and a possessive matches the base word (B).
- Underscore and hyphen split words: `name_surname` and `name-surname` are found by a search for the name (E, F).
- **No fuzzy matching**: a one-letter misspelling is not found (C).
- **No substring matching**: a name glued into a longer handle is not found by the name (D), only by the whole handle.
- Posts were searchable within about 12-15 minutes in a brand-new sub; logged-out view counts reached 16-23 per post
  within 10-13 minutes with no members or links (counts may include the owner's views and crawlers; baseline for M3).
Consequence for M1: for a `hasan` search, VISIBLE = `Hasan`, `hasan's`, `hasan_piker`, `hasan-piker` and the bare name in
any case; INVISIBLE = misspellings (`hassan`, `hasaan`), handles that glue the name (`hasanabi`, `hasanthehun`), and
dodge nicknames. The visible/invisible arms are fixed on this basis before any data is read. Step zero parts 1 to 3 are complete; part 4 (comment search) was done on Dec 4 2026 (see below).
- Post insights for one test post at about 12:36 ET: 24 views, all in the first hour, "Top views by country: United
  States 100.0%". No breakdown by source (feed, search, external). The owner is in the US and opened the posts
  repeatedly on two devices, so most or all views are probably the owner's own; the view counts are NOT evidence of
  outside readers, and insights cannot show where views came from. M3 must measure arrivals by replies and other
  public activity, not by view counts.

### Owner decision, Nov 30 2026 (afternoon): seven primary predictions
Step zero (part 1) showed the `-subreddit:` form does exclude the named sub, so the reason for demoting the exclusion
signature is gone. The owner signed off on **seven primaries**: the six of the revision (M1a, U1, K3, K7, C1, S1) plus
**K6, home avoidance against matched-volume mentioners** (the "avoids the excluded subs" signature), restored to
primary. Q1 (query fit against placebo exclusion sets) stays secondary. Multiple-comparison handling covers seven.

### Step zero record, part 4 (comment search), Dec 4 2026 (owner, own public test sub, by hand; round 1 Dec 4, round 2 Dec 5 2026)
Parts 1 and 2 used the Posts tab and the All tab only. Part 4 repeats them on the Comments tab: item 7 of the
step-zero table (do post search and comment search behave the same?). Until Dec 4 2026 this heading read "OPEN".

One new post in the test sub whose title and body do not hold the word, and under it six comments with a new
made-up word, one spelling each: A the word, B the word as a capitalised possessive (`Word's`), C a one-letter typo
(last letter doubled), D the word glued into a longer word, E `word_piker`, F `word-piker`; and G, a reply to
comment A that holds the exact word. Posted at about 18:04 US Eastern. Round 1 reported at 18:28 (about 24
minutes after posting), in an incognito window, logged out, on the **Comments** tab, sorted by Relevance and by New.
- the word finds **A, B, E, F, G**; not C, not D.
- the glued word finds **D only**.
- `word piker` finds **E and F only**.
- the word with `subreddit:` (the test sub) finds **A, B, E, F, G**; the word with `-subreddit:` (the test sub)
  finds **none** of them.
- Relevance and New gave the same set each time; only the order differed.

Reading (Reddit comment search, Dec 4 2026): the same as post search in part 2. Case-insensitive; a possessive
matches the base word; underscore and hyphen split words; no fuzzy matching (C); no substring matching (D); a reply
is found like a top-level comment (G); `subreddit:` and `-subreddit:` work on comments. A Comments tab exists
logged out.

Not tested: plurals, camelCase joins, a name inside a link address, and whether a comment stays findable beyond
about 6 hours. One word, one sub, two rounds.

The delay: a first attempt on Dec 3 2026 (another made-up word, the same seven comments) found nothing at 15
minutes; those comments were deleted before they were searched again, so that attempt says only that comment
search had not picked them up at 15 minutes. On Dec 4 everything was found at about 24 minutes. So a comment
becomes findable some minutes after it is written, at a delay this test does not pin down. M1's cut treats a thread
as findable from the second the comment is written.

Round 2 (the later re-search), Dec 5 2026 00:19 ET, about 6 h 15 min after posting, logged out, Comments tab,
sorted by New (planned for the next morning; the owner ran it that night): the word alone and the word with
`subreddit:` each found the same five as round 1 (A, B, E, F, G), not C or D. The comments stayed findable for
at least about 6 hours; longer was not tested.

Consequence: the "following the string" reading of K6, Q1 and Q2 is no longer limited to post triggers by step
zero, and M1's "exposed" flag is still computed in two versions: token in the post title or body, and token only in
an earlier comment (reported separately; marked unconfirmed until Dec 4 2026).

### Owner decision, Nov 30 2026 (late): literature-review changes
Nov 30 2026: owner approved all 17 proposed changes from keyword-bot-study-design-changes-proposed.md (literature
review), as recommended. Where the proposals departed from the review (items 3, 6, 7, 9, 11b), the proposals'
versions were approved. Nothing was frozen at the time, so these are edits to a draft, not addenda.

Two follow-up decisions the same day (Nov 30 2026): (1) the C1 wording is kept as applied: the target index
"differs from" the comparison indexes, "expected higher; read two-sided". (2) The item 1 fix is extended to the
secondaries Q1, Q3 and K4: "lower limit of the ratio's confidence interval above 1" plus an "undetermined"
outcome, in place of "at least r times".

**Change log** (item, what changed, sections touched):

| Item | Change | Sections touched |
|---|---|---|
| 1 | M1a, U1, K3 scored as "lower limit of the ratio above 1"; four outcomes including "undetermined"; power table before the freeze | 14, 15 (rows M1a, U1, K3, intro, headline count), 16, 18, 19, 21 |
| 2 | Rare-count tests count threads and accounts, not replies; accounts and threads shown behind every count | 1.1, 8.1, 8.2, 15 (rows M1a, U1), 16, 18 |
| 3 | Candidate-group links by per-pair formula p-values under false-discovery control; group counts on shuffled data as the baseline | 10.3, 14, 15 (row C2), 18, 20, 21 |
| 4 | Three chance models, four windows, one primary; window-edge rule; gap reporting | 10.3, 14, 15 (row C1), 18, 20 |
| 5 | Planted-group test; AND-rule caveat | 10.4, 13, 14, 18, 19, 20, 21 |
| 6 | Off-context validation on an enriched sample with at least 20 agreed positives; positive-agreement gate; weighting | 7.3, 13, 16, 18, 20 |
| 7 | K6: step zero part 4 (comment search) opened; tighter matching; placebo exclusion sets; reported within direction | 5, 8.2, 8.3, 13, 14, 15 (rows K6, Q1), 16, 18, 21, 22 |
| 8 | K7 scored on dead-thread-only hunters; dates hidden; "aimed at whom" line | 7.4, 15 (row K7), 16 |
| 9 | M3: misspelled twin and no-keyword post; model-study description corrected; run rule based on the twin comparison | 12 |
| 10 | Later platform action reported by direction; never settles a direction comparison | 10.4, 11.2, 13, 15 (row A3), 18 |
| 11a | M2: maximum-statistic permutation rule | 9.4, 15 (row G1), 18 |
| 11b | M1c: placebo dates, as description | 8.2, 18, 20 |
| 12 | S1 computed per account; audit of upstream steps by direction | 7.3, 10.2, 15 (row S1), 18 |
| 13 | Removed "human-run campaigns can be more coordinated than bots" | 18 |
| 14 | Corrected what the 0.68 figure measures | 2 |
| 15a-e | CooRTweet wording; vote-manipulation claim marked not re-checked; nearest precedents for M1; positive-controls caveat; comparison groups not clean | 2, 8.2, 9.1, 10.3, 13, 15 (row V1) |
| 16 | Comment IDs added to the calibration; no dating or ordering by comment ID; completeness checks by counts per hour | 7.2, 13, 16, 18 |
| 1b (follow-up) | Q1, Q3, K4 scored like item 1 (lower limit of the ratio above 1; "undetermined"); one-sided 5%, not Holm-corrected | 15 (rows Q1, Q3, K4, intro), 16, 23 |
| 17a (confirmed) | C1 wording "differs from ... expected higher; read two-sided" confirmed by the owner | 15 (row C1) |
| 17a-h | C1 placebo wording; how the shuffle is drawn; base rate by month; "aimed at whom"; link before arrival; uneven floor; placebo fit table and pooled placebo rate; K8 baseline | 6.1, 8.1, 8.2, 9.2, 10.2, 10.3, 15 (rows C1, K3, K8), 18 |
| Nov 30 2026 (cited-repos) | Nov 30 2026: owner adopted three chance-model fixes from the cited-repos note (private repo): Benjamini-Yekutieli applied in place of `bicm`'s built-in Benjamini-Hochberg; correction over all account pairs, not only pairs sharing a thread (`missing_as_zero = TRUE` / full test count, p = 1 for non-overlapping pairs); package versions pinned (`bicm` 3.5.0 or 4.0.0, `backbone` 3.0.4 with the 3.x call, CooRTweet 2.2.0, `statsmodels` as installed) | 10.3, 14, 18, 20 |

### Owner decisions, Nov 30 2026 (evening): co-text (same-claim text) edges

From the co-text research note (private repo). Not yet written into section 10.3; these set its direction.
1. Co-text is a filter on co-arrival pairs (co-arrival where both comments make the same claim), not its own edge
   type with its own chance model.
2. A labelled calibration set of 300-500 pairs replaces the inherited 0.85 cutoff. Development data only; not the
   sealed window, not Oct 20-Nov 2, not test windows. The labelling plan and predictions are committed before any
   sheet exists.
3. Second-stage stance judge: an offline NLI cross-encoder first. An LLM judge only if that fails on sarcasm, and
   only with a priced go-ahead.
4. The current embedding model is kept for calibration; a later switch means recalibrating.
5. Chance models for text edges keep time of day (no uniform timestamp shuffle), as in change 4.
Order of work: label, measure the current model, add the stance judge and measure again, fine-tune only if the
numbers call for it. A sarcasm score, if used, is a review flag only.

### Owner decision, Nov 30 2026 (evening): round-2 changes
Nov 30 2026 (evening): owner approved round-2 changes as recommended, except item 3, which the owner adopted:
votes are counted for the sanction measure. Source: keyword-bot-study-design-changes-proposed-2.md. The owner's
words on item 3: "I think we count votes, everything else I agree with." **Votes are counted only for this one
measure** (R1, section 11.2). Every other place where votes were dropped stays dropped unless the owner says
otherwise. Item 4b (two-tailed "avoidance" links) was not adopted, as recommended.

| Item | Change | Sections touched |
|---|---|---|
| R2-1 | Fifth, data-derived co-arrival window (development data, frozen, description only); 24 hours stays primary | 10.3, 14 |
| R2-2a | 3-day buffer on the home-community rule; "episode" version of new-to-sub as a sensitivity check | 7.1, 9.4 (governs 9.3) |
| R2-2b | Stated tolerance for matched threads | 8.1, 8.2, 9.1 |
| R2-3 | Reception ("sanction") measure R1 adopted as a secondary, exact test, by direction and per sub; score-field check before the freeze; votes counted for this measure only | 2, 11.2, 13, 14, 15 (row R1), 16, 18, 23 |
| R2-4a | Exact-totals re-test of kept links on development data, as description | 10.3 |
| R2-4b | Two-tailed "avoidance" links: not adopted | 10.3 (noted) |
| R2-5 | Corroboration table with wording rules: each sign separate, by direction, no "at least one sign" figure, no double counting | 11.1 |

### Owner decisions, Nov 30 2026 (night): round-3 changes and M1b matching
Nov 30 2026 (night): owner approved round-3 items 1 to 4 as recommended (source:
keyword-bot-study-design-changes-proposed-3.md). For M1b's minimum, which same-sub matching cannot meet, the owner
chose **option b**: match across similar subreddits instead of only within the same subreddit, keeping same-sub
matching as a reported check. The similar-sub rule is in section 8.2.

| Item | Change | Sections touched |
|---|---|---|
| R3-1 | M1's invisible arm reported in three pre-set groups (near-miss, dodge, glued); M1b scored on them pooled | 8.2, 14, 18 |
| R3-2 | Placebo audit table: kind, what a clean result shows and cannot show, assumptions, power | 9.1, 14 |
| R3-3 | Deletion as a corroboration sign: two sentences on why and on its limits; no threshold imported | 11.1 |
| R3-4 | Written rule for pooling development windows E3 to W3 for M1; rehearsal and sealed window kept out | 14, 15 |
| R3-b | M1b matched across similar subs (mention-rate bin x activity band x topic group; up to 60 sub groups); Mantel-Haenszel ratio over matching groups; same-sub check with its own minimum of 30; M1b minimum 150 invisible and 300 visible | 8.2, 9.1, 14, 15 (row M1b), 16, 18, 23 |

### Owner decision, Nov 30 2026 (night): three measures adapted from Pote et al. 2025, approved directly
Nov 30 2026 (night): the owner approved adding three measures reimplemented from Pote et al. 2025 (section 24).
They were **approved directly and written straight into the design**; there is no proposals file for them. The
study's repository has no licence, so no code is copied: ideas only, cited. All three are outside the
Holm-corrected primary set. P1 is a secondary; TS1 and RS1 are description with no verdict.

| Item | Change | Sections touched |
|---|---|---|
| R4-1 | P1, same-poster contrast: naming posts against the same poster's control posts, with a placebo-name comparison (after Pote et al. 2025's same-author control) | 9.5, 14, 15 (row P1), 16, 20, 23 |
| R4-2 | TS1, reply-timing shape: six fixed per-thread statistics of reply delays and gaps (after Pote et al. 2025's delay features) | 2 (note), 9.5, 14, 15 (row TS1), 16 |
| R4-3 | RS1, within-thread reply similarity: four fixed per-thread statistics of pairwise reply similarity, against a same-sub baseline (after Pote et al. 2025's similarity features) | 9.5, 14, 15 (row RS1), 16, 20 |

### Owner decision, Nov 30 2026 (night): four gaps from an independent review
Nov 30 2026 (night): the owner approved tidying four gaps in this draft that an independent review found and a
second pass verified (the verified note is in the private repo). None changes a prediction's meaning.

| Item | Change | Sections touched |
|---|---|---|
| R5-6.3 | The exact test for ratio predictions pinned: conditional binomial with exposures, Clopper-Pearson interval mapped to the ratio, Fisher above a 5% rate, Holm procedure, and how pooled placebo units are counted | 16 |
| R5-6.4 | Pass 2 thread cap stated (provisional 2,000, earliest kept); `h_quiet` and inbox flags computed before the cap; capped threads flagged, and excluded where the pre-cap fields are missing | 7.2, 8.1, 16, 20 |
| R5-6.5 | Numeric tolerance for the bicm-against-backbone check (95% overlap of kept links; p-values within 0.5 in log10) and what happens if it is exceeded | 10.3 |
| R5-2.2 | Claim-index embedding named: all-MiniLM-L6-v2 at 0.85 as run on Nov 2, not the script's defaults; RS1 (section 9.5) corrected to use the same model so the co-text cutoff applies | 9.5, 10.1 |

### Owner decision, Dec 1 2026 (early): wave attribution, description only
Dec 1 2026 (early): the owner approved adding a descriptive section, 9.6 "Wave attribution (one-month sitewide
pass)". It carries no prediction and no verdict on any hypothesis. May 2026 is read first; the sealed window,
Nov 17 onward and December stay closed until scored. The wave rule reuses the brigade alarm's peak rule and the
deep dive's onset rule (walk back up to 12 hours while outsiders exceed expectation; at least 5 outsider
accounts). The wave labels, the roamer rule, the timing tolerances and the clustering rule were fixed in this
entry's commit, before any wave was read. Spend for the pass is not approved by this entry; it waits for a price.

Owner addition the same day: "all of this is to be hard coded as much as possible." Section 9.6 therefore lists
every constant (version 1) and requires one constants module in code, with no flags or configuration files that
change a rule; its sha256 is to be recorded here by a dated entry when the module is first committed, is checked
at the start of every run (the program refuses to run on a mismatch), and is written into every output. A
change is a dated addendum plus a new constants version, never an edit in place. **Constants module hash: version 1 was
never recorded or run; version 2 is recorded below ("Constants module version 2 recorded").**

| Item | Change | Sections touched |
|---|---|---|
| R6 | New descriptive section on wave attribution: link map, arrival timing, shared-audience clusters, footprints and roamers, deletion rates, stream and chat join; five fixed wave labels; clusters may later replace the provisional topic groups for M1b by a dated decision | 8.2 (note), 9.6, 20, 23 |

### Owner decisions, Dec 1 2026: scope cut (R1 parked, RS1 dropped, TS1 folded)
Dec 1 2026: to curb scope, the owner parked one measure, dropped one and folded one. Nothing was deleted: the
text of each stays in place, marked with its status and the reason.

| Item | Change | Sections touched |
|---|---|---|
| R7-1 | **R1 (reception, votes) parked, not run.** Reasons: dead threads have few votes; the score may be a first-seen value; it measures the host sub's mood. No votes are counted anywhere while it is parked; the score-field check is not needed until it is taken up again | 2, 11.2, 13, 15 (row R1), 16, 23 |
| R7-2 | **RS1 (within-thread reply similarity) dropped, not run.** Reasons: near zero on the September development month; overlaps the co-text work | 9.5, 15 (row RS1), 16 |
| R7-3 | **TS1 (reply-timing shape) folded into section 9.6.** Its timing statistics are now part of each wave's description; it is no longer a separate measure and has no row of its own. The statistics were added to the 9.6 constants table before the constants module was written, so they are part of version 1 | 2 (note), 9.5, 9.6, 15 (row TS1), 16 |

### Owner decision, Dec 1 2026: the primary set is reduced
Dec 1 2026: the owner reduced the primaries. Reason: multiplicity; explore wide, confirm narrow.
- **Primary:** M1b, the M1 search contrast with similar-sub matching, as specified in section 8.2.
- **Conditional primary:** P1-NE, the same-poster contrast in a version that isolates search from topic through
  a natural experiment (a dated change in searchability with the topic held constant, for example the July 2026
  appearance of the S1 string among the search suggestions). It becomes primary when its natural-experiment
  design is written and frozen before test data is read. A literature and design search for it was running at
  the time of this entry.
- **Demoted to descriptive** (reported if cheap, no verdicts, text kept and marked): U1, K3, K6, K7, C1, S1, and
  all secondaries. M1a is demoted as well: the owner left it to judgement, and it was judged not essential as a
  primary. It is the wrong-person arm of the same idea, but it has a different outcome that needs two hand labels
  for every counted reply, and its counts are expected in single figures, so it would almost always end
  "undetermined". It stays the first descriptive measure reported and can be promoted again by a dated decision
  before the freeze.
- **Wave attribution (section 9.6)** stays descriptive, May 2026 first.
- Two choices made in applying this, for the owner to confirm: M1b is scored **once**, on T1, T2a and T2b pooled
  (three separate verdicts would bring the multiplicity back, and no single window is likely to reach the
  minimum); and it is scored for the one target whose name the S1 string searches, since the other targets have
  almost no invisible spellings in the development data.

| Item | Change | Sections touched |
|---|---|---|
| R8-1 | M1b made the single primary: lower limit of the Mantel-Haenszel ratio above 1, one verdict on the pooled test windows; power stated | 2, 8.2, 15 (row M1b, intro, headline), 16, 18 |
| R8-2 | P1-NE written as a conditional primary, with what its natural-experiment design must contain | 9.5, 14, 15 (row P1), 16 |
| R8-3 | M1a, U1, K3, K6, K7, C1, S1 and all secondaries demoted to descriptive, no verdicts; rows and text marked with date and reason | 8.2, 15 (rows), 16, 19, 21 |
| R8-4 | Multiple-testing text rewritten for one primary, or two with Holm; freeze list and threats updated | 14, 15, 16, 18 |

### Owner decisions, Dec 1 2026: three calls confirmed; December remainder added to M1b
Dec 1 2026: (a) the owner confirmed the three calls made when the primary set was reduced: M1a is demoted to
descriptive; M1b gets one verdict on the test windows pooled; M1b is scored for the S1 string's target only.
(b) The owner asked for the December window to be added to M1b to raise power. T2a and T2b (Dec 1-28) were
already December, so what this adds is **T3, Dec 29-31**, the rest of the December dump, read only when December
is unlocked under its existing rules. The verdict now pools T1 + T2a + T2b + T3. The power gain is small (about
61% to about 63% at the ceiling, for a true ratio of 1.12). The fallback if a dump never appears is fixed in
section 16: it brings in the sealed reserve window, as that window's own decision intended. **For the owner to
confirm:** that using the reserve window in the fallback is wanted, and whether more power should be sought by
adding the reserve window in every case or a January 2027 dump if one appears.

| Item | Change | Sections touched |
|---|---|---|
| R9-a | Confirmed: M1a descriptive; one pooled M1b verdict; S1 target only | 22 |
| R9-b | T3 (Dec 29-31) added to the pooled M1b verdict; power restated for each case; fallback fixed if the November or December dump never appears | 14 (calendar), 15 (row M1b), 16, 18 |

### Owner decisions, Dec 1 2026: wave attribution moved to September; constants version 2
Dec 1 2026: for section 9.6 the owner decided:
- **The first wave pass runs on September 2026, not May.** There is no stream or chat data for May. The Hasan
  stream archive covers September; the community chat log does not cover either month. September is a development
  month that has already been looked at, and 9.6 now says so plainly.
- **Sub clusters are built from September only**, on the owner's computer. The gate stays: they may replace the
  topic groups in M1b's matching only by a dated owner decision before the freeze.
- **t0 follows the deep dive's thread-level rule**: the earliest time at or after the post was created at which
  the thread gets at least 5 distinct outsider accounts within 30 minutes. The sub-wide walk-back onset is kept
  as information only, because a development rerun showed it can fall before the post exists.
- **The implementer's ten readings are accepted as written:** completeness fails below 0.5 x the median of the
  same hour in the month's other weeks; a home cluster needs at least 5 items with at least 40% in one cluster;
  the roamer share for "search-reachable only" is taken over the sub-level wave, with the thread-level share
  recorded beside it; "name already written" means the search-visible token only; an arrival is an account's
  first comment in a thread while new to the sub; waves merge when a later peak falls inside an earlier wave;
  deletion is compared with the 10 nearest same-sub threads with no wave; a pointer inside the wave's thread is
  not a trigger; the linking sub is the sub of the earliest trigger; account types are overlapping flags.
- **The footprint and activity tables reuse the study salt**, so they join with the first-seen index, and are
  deleted 90 days after the run.
- **The stream-traced label covers Hasan streams only** in this pass.
- **The constants module becomes version 2.** Version 1 was never run. **Constants module version 2, sha256:
  `14ff2506bb1d04ed9906f217270250eee5b03ee9437405046b983014f6c69307`** (recorded Dec 1 2026; see the entry below).

| Item | Change | Sections touched |
|---|---|---|
| R10-1 | First pass and clustering moved from May to September 2026; stated as development data already looked at | 8.2 (note), 9.6, 20, 23 |
| R10-2 | t0 switched to the thread-level rule (5 outsider accounts within 30 minutes, at or after post creation); sub-wide onset kept as information | 9.6 |
| R10-3 | Ten implementer readings written in; salt and 90-day deletion fixed; stream-traced limited to one target's streams, no chat | 9.6 |
| R10-4 | Constants version 2, with a placeholder for its sha256 | 9.6, 22 |

### Owner decision, Dec 1 2026 (late): constants module version 2 recorded
Dec 1 2026: the wave-attribution constants module `scripts/kwstudy/waves/wave_constants.py` (public repo, commit
87953e1), **VERSION 2, sha256 `14ff2506bb1d04ed9906f217270250eee5b03ee9437405046b983014f6c69307`**, is recorded here
as section 9.6 requires. `wave_constants_lock.py` holds the same hash; every wave program checks it at start and
refuses to run on a mismatch, and every output carries the version and hash. Version 1 (sha256
`8a19ccdcad05e95f5c2671c807ecd549676ca8a5d458b1203e6cc292303dd30a`, commit fab22a1) named May 2026 and timed waves
from the sub-wide onset; it was never run. Version 2 holds the September month and clustering month, the
thread-level t0 (no burst: no t0, "insufficient data"), the ten implementer readings and the 90-day deletion.
The September pod pass was started after this hash was fixed (pod started Dec 1 2026, 04:35 UTC; its run log
shows constants sha256 14ff2506bb1d04ed).

| Item | Change | Sections touched |
|---|---|---|
| R10-5 | Constants version 2 sha256 recorded | 9.6, 22 |

### Owner decisions, Dec 3 2026 (late): second independent review of the Lamp test
Dec 3 2026, late: a second independent review (fresh clone) of the M1b test found five blockers and ten smaller
points. Told of them, the owner said "make all fixes". Written into this file Dec 3-4 2026. The decisions:
- **Hit rule (B3).** A hit needs the outsider ratio above 1 and the outsider ratio above the regulars' ratio,
  each one-sided at 5%. The cut on the unfindable arm stays as built. (**Changed Dec 4 2026:** see the next entry.)
- **No-data dates (B1).** 2027-01-15 (November dump), 2027-02-15 (December dump), 2027-03-15 (January dump and
  January index). A fallback runs only after its date; the first registered run that is scored is the verdict.
- **Thread size (B4).** Text corrected: M1b threads are not matched on size.
- **Pinned code (B5).** The first-seen index module is hashed into the results and checked by the scorer; the
  dump filter, the next-month reply pass and the index builder are named by hash in the predictions file.
- **Empty data (S1).** An empty next-month reply folder stops the run; the scorer refuses an empty reply source
  or a day of the item window with no trigger row.
- **Step zero part 4 (B2)** was done by the owner by hand on Dec 4 2026 (section 22), with the later
  re-search on Dec 5 2026 (same result at about 6 hours).

| Item | Change | Sections touched |
|---|---|---|
| R11-1 | M1b hit needs outsiders relative to regulars; the cut on the unfindable arm described; its limit stated | 8.2, 15 (row M1b), 16 |
| R11-2 | No-data dates fixed for M1b; fallbacks tied to them; first scored registered run is the verdict | 3 (rule 2), 14 (item 8), 16 |
| R11-3 | M1b is not matched on thread size; activity is account-days; subs outside the topic table go to "everything else"; unit wording made exact | 8.2 |
| R11-4 | Index module pinned; run start time recorded; data-preparation scripts named by hash | 14 (item 9), 16 |
| R11-5 | "Scored on the three groups pooled" marked as changed by the comment-unit decision | 8.2 |
| R11-6 | The outsider flag keeps 28 days for every reply; the 27-day rule is for the similar-sub counts only | 8.2 |

### Owner decision, Dec 4 2026: the same cut in both arms (second review, B3)
Dec 4 2026: the owner was told two things. First, the hit rule of Dec 3 (outsiders above regulars) answers B3 only
if outsiders and regulars reply at the same times: a made-up no-effect world with regulars early and outsiders
late still scored a hit. Second, on development data the cut had removed 36 of 91 outsider replies from the
unfindable arm and none from the findable arm. The owner said "go ahead with the b3 fix": apply the same cut to
both arms. Written into this file the same day. The decisions:
- **The cut.** A comment is not counted if another comment in its thread already carried the findable name; replies
  to a counted comment stop counting once another comment in the thread carries it. Both rules now apply to the
  findable arm of M1b exactly as to the unfindable arm (section 8.2).
- **Kept.** The two-test hit rule of Dec 3, as a second guard. The post-only arm.
- **Not changed, and labelled.** Tables whose findable arm sits under a post that carries the name (every
  post-unit table, NE1, NE2 on posts) are still cut on one side only. They are description.
- **Left to the owner.** The odds and the two expected values in the predictions draft were set before this
  change. The draft carries a note with proposed replacements; nothing was changed there. A development run under
  the new rule is needed before the freeze.

| Item | Change | Sections touched |
|---|---|---|
| R12-1 | The cut applies to both arms of M1b (rule 1: which comments are counted; rule 2: which replies); what it removes is counted per arm; the two-test hit rule kept as a second guard | 8.2, 14 (item 9), 15 (row M1b), 16 |
| R12-2 | Tables still cut on one side are named and labelled as description | 8.2, 9.5 (NE2) |
| R12-3 | Development numbers for M1b marked as made with the one-sided cut; rerun required before the freeze | 8.2, 14 (item 9) |

### Owner decision, Dec 4 2026 (evening): third independent review of the Lamp test
Dec 4 2026, evening: a third independent review (fresh clones) of the M1b test found three blockers and eight
smaller points. Told of them, the owner said "yes" to one bundle of fixes. Written into this file and the
predictions draft the same day. The predictions draft governs; in short:
- **Other listed names (B-1).** An unfindable comment was left out when it, or its thread's post, carried the
  findable form of another listed name; a findable comment was not. A made-up no-effect world in which such
  comments draw more outsiders scored a hit. The rule now applies to both arms of M1b. Dodge spellings are still
  left out of the unfindable arm only, on purpose: a dodge is a way of being unfindable, and a findable comment is
  findable whatever else it holds.
- **Cut-short reply folders (B-2).** The scorer refuses a next-month reply folder whose first row is not dated on
  the next month's first day or whose last row is not dated after the end of its 7th day (UTC).
- **Step zero part 4 (B-3).** Done Dec 4 2026, recorded in section 22; the later re-search was added Dec 5 2026
  (same result at about 6 hours).
- **Test lock (S-3).** The lock opens only for a committed predictions file that holds the sha256 of the running
  `m1_sep.py`.
- **Which run is the verdict, and a run that fails (S-1, S-2).** Spelled out in the predictions draft: a run the
  scorer refuses is not the verdict; the no-data date decides which window is run; a bug that stops a run before
  any result is written may be fixed once, in a dated addendum.
- **Not changed.** The outcomes, the two-test hit rule, the cut, the window, the minimums and the expected values.
  A development rerun under the new code is needed before the freeze.

| Item | Change | Sections touched |
|---|---|---|
| R13-1 | The other-name rule applies to both arms of M1b; what it leaves out is counted per arm | 8.2, 16 |
| R13-2 | The scorer refuses a cut-short next-month reply folder; the test lock needs the script's hash in the predictions file | 14 (item 9), 16 |
| R13-3 | Step zero part 4 recorded (round 1) | 5, 8.2, 8.3, 22, 23 |
| R14 | Review 4 (Dec 5 2026, fixes only, no blockers). Owner decision: a failed run may be fixed as often as needed while no result has been seen; fixes only make the code run; a scorer bug allows a re-score of the same results file; deadline 2027-06-01, then unscorable. Lamp frozen Dec 5 2026 as `docs/keyword-hunt-predictions.md` | 14, 16; predictions file |

## 23. Owner to-dos from the literature-review changes

1. **Step zero part 4: comment search.** Done Dec 4 2026 and recorded in section 22 (round 1; round 2, the later
   re-search, Dec 5 2026). It was: under 1 hour, by hand, logged out, dated; until then K6, Q1 and Q2 were
   read on post triggers only.
2. **Extra labelling hours.** The off-context validation sample may grow from 200 to 400 replies: up to about 3
   more hours for each labeller. The audit by direction (section 10.2) may need more positives on each side, about
   40 in total.
3. **Power table before the freeze.** For M1a, U1 and K3, and for the secondaries Q1, Q3 and K4, from the development rates: expected counts in each arm,
   power for true ratios of 2, 3 and 5, and the smallest ratio worth caring about (r0). The owner signs off on r0
   and on any pooling of windows or targets with the ranges.
4. **Check how the per-hour completeness check works.** Does it use the order of, or gaps in, comment IDs? An
   unverified report says new comment IDs stopped rising in order in May 2026. If it does, switch it to counts per
   hour before any study month is judged complete.
5. **Placebo fit table** (section 6.1) and the choice of placebo exclusion sets for K6, before the freeze.
6. **Score-field check (round 2). Not needed while R1 is parked (Dec 1 2026).** Establish whether the `score` kept in the dump rows is a
   first-seen value or the 36-hour value (section 13). The filter keeps `score`, `controversiality`,
   `created_utc` and `retrieved_on`, which is all the exact test needs. It does not keep the archive's re-read
   marker; if the documentation shows the rows carry one, add it to the kept fields before the next month is
   filtered. Months already filtered can be redone from the raw files that are kept.
7. **Topic-group table for M1b (round 3, before the freeze).** Write the rule for the five topic groups, assign
   every sub in either M1 arm from its name alone on a blind sheet, double-code 20%, and freeze the table. Then
   rerun September with similar-sub matching to learn how many invisible threads survive matching.
8. **Go-ahead for the P1 data pass (section 9.5).** P1 needs the eligible posters' other posts and the top-level
   comments on them, which the filter does not keep. Decide whether to run that pass on the kept raw files, after
   a size and time estimate from one month. Without it P1 is unscorable; TS1 and RS1 are not affected.
9. **Thread cap in the filter (before the next month is filtered).** Confirm in the filter code that Pass 2 writes
   `h_quiet`, the two inbox flags and a capped-thread flag over the whole thread before capping, and fix the cap
   value from the September counts.
10. **Wave-attribution pass (section 9.6).** Price one month (September 2026, with August indexed for the look-back;
    changed from May on Dec 1 2026) and
    give or withhold the go-ahead; set the deletion date and confirm the separate salt for the footprint table;
    (stream source settled: the Hasan archive only, no chat). Record the constants module's version and sha256 in section 22
    when it is first committed; the pass may not run before that. Later: decide whether the coarse audience clusters replace the
    five topic groups for M1b.
11. **After the primary set was reduced (Dec 1 2026).** (The three calls were confirmed the same day; still open:
    the reserve-window fallback and whether to seek more power, section 22.) Confirm the two choices in the section 22 entry (M1b
    scored once on the pooled test windows; one target). Fix r0 and the power table for M1b only. Write and freeze
    the P1-NE natural-experiment design before any test data is read, or record that P1-NE did not become primary.

## 24. References added with direct approvals

- Pote, Elmas, Flammini, Menczer (2025). Coordinated Reply Attacks in Influence Operations: Characterization and
  Detection. Proceedings of the International AAAI Conference on Web and Social Media (ICWSM) 19.
  https://doi.org/10.1609/icwsm.v19i1.35889; arXiv:2410.19272. Read in full (arXiv version 1) for our literature
  review. Used in section 9.5 for three ideas: the same-author control, reply-delay features, and reply-similarity
  features. Its code repository has no licence; no code from it is used.
