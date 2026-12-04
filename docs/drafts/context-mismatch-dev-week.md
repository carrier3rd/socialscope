# Context-mismatch / keyword-triggered replies: feasibility pass on the dev week (DRAFT)

Run Nov 30, 2026. **Development data only: the Nov 10-16 2026 week.** The weekly panel pull (18 subs) and
the broad pull for the same week (news, politics, worldnews). The Nov 17-23 week and
later weeks, and all Bot Bouncer files, were not opened. **Nothing here is a bot finding.** There is no bot label
in this data. This pass only measures whether the signals can be computed, how noisy they are, and what they look like
for ordinary commenters. Aggregates only; no usernames. Uncommitted.

Code: `scripts/context_mismatch/` (`kw.py` matcher, `extract.py`, `extract_ctrl.py`, `score.py`, `analyze.py`,
`sample_kw.py`, `sample_ctx.py`). Private outputs (names, hand labels, sample keys) are kept in the private
data store, not in this repo.

"Home" subs = Destiny, Hasan_Piker, LivestreamFail, h3h3productions, LeftoversH3. "Non-home" = the other 16
(Asmongold, atrioc, Conservative, dsa, IsraelPalestine, neoliberal, Palestine, PoliticalCompassMemes, samharris,
TankieTheDeprogram, thebulwark, thedavidpakmanshow, ukraine, news, politics, worldnews). The week has 641,634
comments after dropping AutoModerator and mod-distinguished comments (160,030 home, 481,604 non-home).

## Bottom line

- **Keyword matching works.** On 280 hand-read hits (plus 30 excluded items), tiers A, B and C were 100% streamer references (in all subs and
  in non-home subs). Tier D was 39/40 overall and 26/30 in non-home subs. Every false match was another person named
  Hasan/Hassan (Sen. Maggie Hassan, Mehdi Hasan, an Israeli MK). A bug in the exclusion rules ("with destiny") was
  found and fixed.
- **The panel barely contains the target behavior.** 89.5% of keyword comments and 93% of triggered ones are in the 5
  home subs. The 16 non-home subs have only 373 triggered keyword replies in the week, 74% of them in 10 threads
  (mostly an r/atrioc fan war and r/neoliberal daily threads). Only 2 are a lone keyword reply in a thread.
- **Off-context replies are rare here:** 2 of 70 blind-labelled triggered replies (3%). The masked parent-similarity
  score put one at the very bottom and one 9th of 69. That is consistent with the idea but far too few positives to
  validate it.
- **No account made triggered keyword replies in 2+ non-home subs** (0 of 259), while 12% of all non-home commenters
  appear in 2+ of those subs. No account reused keyword text across subs.
- **Lateness cannot be tested on this pull.** Triggered replies come as fast as everyone else's (median about 20
  minutes after the parent). Posts older than the window have no timestamp.
- **Recommendation:** the signals are computable and the matcher is ready, but the 18+3-sub panel is the wrong sample
  for this bot type. The pre-registered test needs a keyword-first pull (mentions anywhere on Reddit, multi-week),
  post and parent lookups, and an enriched, double-labelled off-context set. Details at the end.

## a) Keyword matcher and precision by tier

Matcher: `scripts/context_mismatch/kw.py`. It runs on a reply's **own text**: quoted lines (`>`) are removed first, so
quoting the parent does not count as a mention. Each text gets one tier (highest wins), following the owner's tiers:

| Tier | Rule |
|---|---|
| A | Unambiguous term: hasan piker, hasanabi / hasan abi, piker, r/Hasan_Piker, steven bonnell, bonnell, destiny.gg, dgg |
| B | Both bare names (hasan/hassan and destiny) in the same text |
| C | One bare name plus a streamer-context word in the text (twitch, kick, stream*, chat, debate*, kaya, lawsuit, sued, vod, clip, viewers, audience, orbiter, youtube, podcast, content creator, lsf, subreddit, melina, pxie, lav, frenchie, dog/shock collar), **or** one bare name in a reply whose parent or post title/body is tier A or B |
| D | One bare name, otherwise |
| X | Not a hit. Bare names removed by the exclusion rules: other Hasans/Hassans (Minhaj, Nasrallah, Ali, Rouhani, ...; v2 adds a preceding Mehdi / Maggie / Sen. / Senator / MK / minister ...), generic "destiny" (our/my/their/own/manifest/national/... destiny, "destiny of the/our ...", "date with destiny"), Destiny 2 / Destiny's Child, and "destiny" in a video-game context (bungie, guardian, raid, exotic, crucible, ...) with no streamer word |

"hassan" (double s) counts as a bare Hasan name because it is a common misspelling of Hasan Piker in these subs.

**Hand-read precision (I read every item; v1 of the matcher).** Two random samples per tier: one from all subs,
one from non-home subs only (the population this detector targets).

| Tier | Hits in week (v2) | All-subs sample: true/read | Non-home sample: true/read |
|---|---|---|---|
| A | 932 (non-home 273) | 40/40 | 30/30 |
| B | 728 (non-home 54) | 40/40 | 30/30 |
| C | 3,380 (non-home 204) | 40/40 | 30/30 |
| D | 3,255 (non-home 339) | 39/40 | 26/30 |
| X (excluded) | 88 (non-home 64) | not sampled | 25/30 correctly excluded, 4 wrongly excluded, 1 not checkable |

Lower 95% bounds (Wilson) for a 30/30 or 40/40 sample are about 89% and 91%. So A, B and C are "very high", not
"perfect". Tier D in non-home subs is 26/30 = 87% (Wilson 70-95%).

False-match kinds (all of them are other people named Hasan/Hassan; no false "destiny" survived the exclusions):
- **Sen. Maggie Hassan**, 3 of the 5 tier-D false matches (r/politics: senator vote lists, "Cory Booker and Hassan").
- **Mehdi Hasan** (journalist), 1 (r/thebulwark).
- **An Israeli Knesset member named Hassan** in a list of MKs, 1 (r/IsraelPalestine).
So **tier-D false matches come from the news/politics subs and are all "Hassan/Hasan as someone else"**. The panel
has no Destiny-game subs. The one game mention seen (r/neoliberal, a Destiny 2 weapon class) was excluded correctly.
"Manifest destiny" / "our destiny" are by far the most common excluded uses (about 20 of the 30 X items read) and are
concentrated in politics, worldnews, news and PoliticalCompassMemes.

Bug found and fixed (v2): the generic-"destiny" rule treated "with destiny" as generic (meant for "date with
destiny"). That wrongly dropped 4 of the 30 X items read ("interview with Destiny", "debate with destiny", "arguing
with destiny fans", "consistent with destiny and his community"). v2 keeps only "date with destiny" and adds the
preceding-word Hasan exclusions (Mehdi, Maggie, Sen., MK, ...). Every count in this doc uses v2. The precision
figures above were read on v1. The v2 changes target exactly the error kinds found, so re-checking on the same items
is optimistic. Still uncaught: "Hassan" alone for the senator when no first name or title comes before it (e.g.
"Cory Booker and Hassan").

Recall was not measured. Known gaps: "Steven" alone, "tiny", "Hasan" nicknames ("Hamas Piker" is caught through
"piker"), misspellings like "Hasab" without "Piker", and mentions only inside links.

## b) How many keyword comments, where, and how many are "triggered"

"Triggered" = a keyword comment (tier A-D) whose **parent** (the parent comment, or the post for top-level comments)
**or whose post title/body** is itself a tier A-D hit. Tiers A-D, v2 matcher, own text only.

| | Comments | Keyword A-D | per 1k comments | Triggered A-D | Keyword A-C | Triggered A-C |
|---|---|---|---|---|---|---|
| Home (5 subs) | 160,030 | 7,425 | 46.4 | 5,152 (69%) | 4,509 | 3,687 |
| Non-home (16 subs) | 481,604 | 870 | 1.8 | 373 (43%) | 531 | 279 |

- Home subs hold **89.5% of all keyword hits and 93.2% of triggered ones**. LivestreamFail (3,118 hits, 91 per 1k)
  and r/Destiny (2,307, 78 per 1k) dominate.
- Non-home keyword comments by sub (hits / triggered): neoliberal 241 / 68, atrioc 222 / 125, politics 220 / 107,
  thedavidpakmanshow 52 / 15, PoliticalCompassMemes 40 / 18, samharris 36 / 33, Asmongold 18 / 5, thebulwark 15 / 0,
  dsa 11 / 2, news 5 / 0, Palestine 4 / 0, worldnews 3 / 0, IsraelPalestine 2 / 0, TankieTheDeprogram 1 / 0,
  Conservative 0, ukraine 0.
- Of the 870 non-home hits: 677 are replies to comments and 193 are top-level. 317 have a keyword parent, 56 are
  triggered only by the post title/body, and 497 are not triggered (the commenter brought the name up unprompted).
  In home subs it is 3,411 parent-triggered, 1,741 post-only, 2,273 untriggered.
- Posts that themselves mention the streamers (tier A-D): 207 in r/Destiny, 108 in Hasan_Piker, 69 in LeftoversH3,
  29 in LSF, 25 in h3h3productions. Across all 16 non-home subs there are only 20 (Asmongold 7; atrioc, dsa,
  Palestine, TankieTheDeprogram and thebulwark 2 each; PCM, politics and samharris 1 each). One r/politics post
  (the Jennings lawsuit story) drives most of the politics replies.

**Non-home triggered replies are concentrated in a few threads.** The 373 sit in 47 threads. The top thread holds
22%, the top 5 hold 56%, the top 10 hold 74% (4 r/atrioc threads from a Hasan-vs-Destiny fan "civil war" that week,
3 r/neoliberal daily Discussion Threads, plus single threads in politics, samharris and PCM). Only **2** non-home
triggered replies were the only keyword comment in their thread (one in Asmongold, one in PCM). Those 2 are the
closest thing in this panel to the origin case.

## c) Off-context score

**Setup.** Embedding model `BAAI/bge-small-en-v1.5`, run with CPU torch, sentence-transformers and scikit-learn
in a separate environment. Scoring ran on CPU with 3 threads, a 128-token cap and batch 32. Peak memory was about
630 MB, and it took 41 minutes for 14,595 comments (about 16 texts/s). Embeddings are cached privately.

**Measures** (`score.py`). Reply = own unquoted text. Parent = parent comment, or post title+body for top-level
comments. Post = title + first 500 characters of the body. Streamer names are masked to "someone" in every text, so a
shared name cannot make two texts look related.
- `emb_parent`, `emb_post`: cosine of the bge-small embeddings. `emb_ctx` = max of the two (fixed as primary before
  any hand check).
- `emb_ctx_unmasked`: the same without masking.
- `lex_overlap`: share of the reply's content words that appear in parent+post.
- `tfidf_ctx`: TF-IDF cosine.
- `emb_shuffled`: the reply against a random other parent from the same sub. This is the "unrelated" reference.

Comparison sample: 300 random non-keyword comments per sub (4,800 non-home, 1,500 home).

**Distributions (emb_ctx, names masked):**

| Group | n | p10 | p25 | median | p75 | p90 |
|---|---|---|---|---|---|---|
| Non-home, ordinary comments | 4,800 | 0.48 | 0.54 | 0.63 | 0.73 | 0.80 |
| Non-home, ordinary comment vs a **random** parent | 4,800 | 0.41 | 0.46 | 0.52 | 0.59 | 0.66 |
| Non-home, triggered keyword replies | 373 | 0.58 | 0.65 | 0.71 | 0.79 | 0.85 |
| Non-home, untriggered keyword comments | 497 | 0.50 | 0.57 | 0.64 | 0.73 | 0.79 |
| Home, ordinary comments | 1,500 | 0.49 | 0.54 | 0.62 | 0.71 | 0.79 |
| Home, triggered keyword replies | 5,152 | 0.55 | 0.62 | 0.69 | 0.77 | 0.82 |

Things to note:
1. bge cosines are compressed. A random pairing still scores about 0.52, and the bottom quarter of real replies
   (below 0.54) looks no different from a random pairing. A raw cutoff means nothing on its own; the score has to be
   read against the same sub's ordinary and shuffled distributions.
2. In this panel, triggered keyword replies are **more** related to their parent than ordinary replies are (median
   0.71 vs 0.63). These are streamer arguments replying to streamer arguments.
3. Masking matters. Without it, triggered replies gain about +0.03 at the median and +0.05 at p10 (the shared name
   inflates the score), while ordinary comments do not change.
4. Short replies drag the score down whatever their meaning. 22.8% of ordinary replies have under 8 words, against
   6.9% of keyword comments. A short-reply rule (exclude, or analyze separately) is needed.
5. Lexical measures are mostly zero (median lex_overlap 0.00-0.08). They are too sparse to rank individual replies.

**Hand check (blind; I labelled before any score existed).** 70 triggered replies:
- Sample 1: 20 non-home + 20 home, random.
- Sample 2: 30 non-home "passing-mention" replies, where the post itself has no keyword and only the parent mentions
  a streamer. This is the target situation. The whole week has only 207 such non-home replies.

Labels: **67 on-context, 2 off-context, 1 ambiguous.** Off-context = the reply is a streamer jab or talking point that
does not engage what the parent or post says.
- Off-context case 1: a bare streamer taunt replying to "PROOF??".
- Off-context case 2: "bots spamming anti-Hasan content" posted under a post about a suit.
- Ambiguous: a meta "why are the fanboys fighting here" reply that ignores the parent's jab.

All 30 passing-mention replies were on-context. **Off-context replies are rare among triggered replies in this panel:
2/70 = 3% (Wilson 0.8-9.9%).**

| Measure | AUC (off vs on, n_off=2, n_on=67) |
|---|---|
| emb_parent (masked) | 0.955 |
| emb_ctx (masked, primary) | 0.948 |
| tfidf_ctx | 0.888 |
| lex_overlap | 0.866 |
| emb_ctx_unmasked | 0.746 |
| emb_post (masked) | 0.649 |

**With 2 positives these AUCs are not evidence of anything.** The concrete result is where the two land:
- The "bots spamming" reply ranks lowest of all 69 (0.461, below the non-home ordinary p10 cut of 0.479).
- The 5-word taunt ranks 9th lowest (0.612), above 7 on-context replies.
- The on-context replies that score lowest are short rebuttals, a long rant answering a meme-title post, a sarcastic
  one-liner and whataboutism. These are exactly the confounds below.
- At the p25 cut (0.540), 1 of 2 off-context and 3 of 67 on-context replies fall below it.

The ordering of the measures (parent-based masked embedding > lexical > unmasked > post-only) fits expectations.
Post-only is weak because daily-thread and megathread posts carry no topic. Validating the score needs an
**enriched** labelled set (see recommendations), not more random draws from this panel.

Below the p25 cut of ordinary replies, the non-home triggered replies come from 19 accounts (about 5% of the 373).
Below p10 there are 4 accounts.

## d) Lateness

Delay in hours from the post (and from the parent comment) to the reply. Comparison: other comments in the same
group of subs (for home and non-home separately).

| Group | n (post known) | Median after post | p75 | p90 | > 24 h | > 72 h | Median after parent comment |
|---|---|---|---|---|---|---|---|
| Non-home, triggered keyword replies | 349 | 4.5 h | 11.2 | 17.7 | 3.7% | 0.0% | 0.34 h |
| Non-home, untriggered keyword comments | 470 | 8.1 h | 13.3 | 19.8 | 4.7% | 0.0% | 0.37 h |
| Non-home, comments without keywords | 324,828 | 3.8 h | 11.2 | 18.1 | 2.8% | 0.4% | 0.37 h |
| Home, triggered keyword replies | 4,444 | 2.8 h | 7.6 | 15.3 | 4.4% | 0.4% | 0.61 h |
| Home, comments without keywords | 142,552 | 1.6 h | 5.0 | 11.6 | 2.4% | 0.3% | 0.48 h |

Per non-home sub, median hours after the post (triggered vs others): atrioc 9.0 vs 3.5 (n=116), politics 2.2 vs 2.2
(104), neoliberal 11.1 vs 12.6 (68; most are in the daily Discussion Thread), samharris 0.7 vs 7.2 (33),
thedavidpakmanshow 11.7 vs 2.8 (15). The others have fewer than 10.

In this panel, triggered keyword replies are **not late**. Their delay after the parent is the same as everyone
else's (median about 20 minutes). The longer delay after the post in r/atrioc is a long argument chain
inside a few big threads, not replies into old threads. **The data cannot show the origin-case delay (about two
weeks) anyway**: comments are pulled by their own date inside the week, and a post made before Nov 10 is not in
the posts file, so its age is unknown (see f). The > 72 h column is capped by the 7-day window.

## e) Repetition across subs

Accounts by the number of distinct **non-home** subs where they did the thing, in the week. Off-context uses
emb_ctx below the p10 or p25 of ordinary non-home replies (a distribution cut, not tuned to any label).

| Group | Accounts | 1 sub | 2 subs | 3+ subs |
|---|---|---|---|---|
| Triggered off-context replies, cut p10 (0.479), tiers A-D | 4 | 4 | 0 | 0 |
| Triggered off-context replies, cut p25 (0.540), tiers A-D | 19 | 19 | 0 | 0 |
| Triggered off-context replies, cut p25, tiers A-C only | 14 | 14 | 0 | 0 |
| Triggered on-context replies (>= p25 cut) | 247 | 247 | 0 | 0 |
| Any triggered keyword reply | 259 | 259 | 0 | 0 |
| Any keyword comment (A-D) | 560 | 559 | 1 | 0 |
| All non-home commenters (baseline) | 120,810 | 106,408 | 12,723 | 1,679 |

**No account made triggered keyword replies in 2+ non-home subs in this week, off-context or not.** Ordinary
commenters do spread out: 12% of all non-home commenters appear in 2+ of these subs. So the repetition signal is not
missing for lack of multi-sub accounts. Keyword replying just stays inside one sub (usually one thread) here. This is
an absence in a 7-day, 16-sub window, not evidence that the behavior doesn't exist. The origin account was in a sub
the panel does not cover.

Repeated wording: among all keyword comments, 9 texts of 4+ words appear twice or more. Only 1 spans 2+ subs: a
5-word meme line used by 4 different accounts in 2 subs. **No account posted the same keyword text in two subs.**
This matches the earlier finding (Nov 3-29 exact-text search) that this is not a copy-paste operation.

## f) Data gaps that matter

| | Home | Non-home |
|---|---|---|
| Comment's post not in the week's posts file (post older than Nov 10, or missing) | 6.5% of comments; **11.0% of keyword comments** | 3.8%; 5.9% of keyword comments |
| Parent comment not in the data (made before the week, or missing) | 3.3% of replies; 2.7% of keyword replies | 2.8%; 3.0% |
| Parent removed or deleted | 1.1%; 0.7% | 0.6%; 0.2% |
| Comment body removed/deleted | 0.3% | 0.2% |
| Author deleted | ~0 | 0 |

What matters most:
1. **Coverage, not missing rows.** The bot type sits in subs where the streamers are *rarely* discussed (the origin case
   was a dead GIF sub). The panel's 16 non-home subs are political subs where Hasan and Destiny come up all the time
   (atrioc, neoliberal, politics, pakman, samharris). So "out of place" barely exists here. Testing the idea needs a
   **keyword-first pull**: name mentions anywhere on Reddit, e.g. full monthly dumps filtered by the tier A-C patterns,
   or the search query in the leaked string. More panel subs will not do it.
2. **Post age for late replies.** Replies to posts from before the window have no post timestamp (3.8-11% here,
   and these are the late ones by construction). The test needs post metadata fetched by `link_id` (cheap: one
   lookup per thread) and a window of at least 4-6 weeks so a two-week delay can be seen.
3. **Removal is barely visible** (0.2-0.3% removed bodies). The panel was pulled Nov 19 (3-9 days after
   posting) and the broad subs Nov 25-28. So whether a reply was later removed by
   moderators cannot be used as a signal from this pull. It would need a re-check of the comment IDs weeks later.
4. **Parent text is available** for about 97% of replies. Missing or removed parents are rare enough to drop.
5. The ~2,000-character truncation in the stored post body is fine for relatedness. Link-only posts (most LSF posts)
   have no body, so for those the post context is the title only.

## g) Account-level features and risks

**Descriptive account features** (560 accounts with 1+ keyword comment in a non-home sub; their week counts are
inside the 21-sub panel only):
- Comments in the week: median 15 (p10 2, p90 129).
- Keyword share of their comments: median 0.10, p75 0.33, p90 0.50.
- 19 accounts have 3+ comments with a keyword share of 0.5 or more; 4 have 0.8 or more.
- Reference: across all 48,706 accounts with 3+ comments, the median keyword share is 0 and p99 is 0.33. 204 have a
  share of 0.5 or more, mostly home-sub regulars.
- Subs commented in: median 1, p90 3.

**Features that look worth pre-registering** (as account-level measures over a multi-week, keyword-first sample,
each compared with the same measure for other keyword-mentioners in the same subs):
1. **Distinct out-of-place subs with triggered replies**: the count of subs, outside the home set, where the account
   replied to a streamer mention. Humans here: 0 accounts at 2+ in a week.
2. **Off-context rate**: the share of the account's triggered replies whose masked parent similarity falls below the
   same sub's ordinary-reply p10 (or p25). Short replies (under 8 words) are excluded or counted separately.
3. **Keyword share**: keyword comments / all comments, which needs the account's full history, not just the panel.
   Read it together with whether the account ever comments in the home subs (an outsider fan vs a regular).
4. **Thread-quiet lateness**: post age when the reply lands, and the time since the thread's previous comment. Over
   72 h after the post is 0.0-0.4% for everyone here, so even a modest lateness rule is rare for humans. This is still
   untested: the panel cannot see posts older than the window.
5. **Lone replies**: the account's triggered reply is the only keyword comment in the thread (2 cases in the whole
   panel week). This separates a keyword hunter from someone joining a pile-on.
6. Secondary: reply score (karma), top-level vs reply, length, near-duplicate wording across subs (0 same-account
   cross-sub duplicates here), and account age from a profile pull.

**Main risks and confounds seen in the data:**
- **Human pile-ons look like the pattern.** The r/atrioc Hasan-vs-Destiny "civil war" threads that week are many
  accounts, low-context jabs ("you're a destiny soldier"), accusations of brigading, and an out-of-home sub. That is
  type 2 (organic swarm) in the design draft, and it is the bulk of non-home triggered replies here.
- **Sarcasm and memes**: one-liners such as a Simpsons-style meme line used by 4 accounts in 2 subs, or "/s"
  replies. They are on-context in intent but low in similarity.
- **Whataboutism**: "you call out X but..." replies change the subject on purpose. The off/on line is genuinely
  blurry here. It needs a written rule and two labellers.
- **Quoting**: handled by stripping ">" lines before matching. Parents are matched on the full body, quotes included.
- **LSF and home-sub culture**: everything in LSF is streamer drama (91 keyword comments per 1k). Home subs should
  be the comparison, not the target. 93% of triggered replies are there.
- **Daily and megathreads** (neoliberal DT, LeftoversH3 megathreads): the post carries no topic, so only the parent
  can be used.
- **Name collisions**: Sen. Maggie Hassan and Mehdi Hasan in politics/news. Tier D should not be primary there.
- **Embedding artifacts**: compressed cosines, shared names inflating similarity (masking needed), short texts
  scoring low.
- **Labeller bias**: one labeller (me) who knew the hypothesis. Labels were made before scores existed, but the
  off/on rule should be written down and double-labelled in the test.

## Recommendation for the pre-registered design

These describe distributions and procedures. No threshold here was tuned to a bot label (there is none).

1. **Sample: keyword-first, not panel-first.** Pull every comment that matches tiers A-C across all of Reddit for 4-6
   weeks (Arctic monthly dumps filtered by the `kw.py` patterns, the same way the Oct 2026 dump was filtered on a CPU
   Pod). Add the parent comment (`parent_id`) and the post metadata (`link_id`: created_utc, title, body, num_comments)
   for each hit. The panel gives at most a few hundred non-home triggered replies a week, almost all in political subs
   where the streamers are normal topics.
2. **"Out of place" from data.** Compute each sub's prior mention rate (keyword comments per 1k comments over the 4
   weeks before the test window). In this week the non-home subs range from 0 to 58 per 1k (atrioc 58, samharris 23,
   pakman 14, neoliberal 2.7, politics 1.1, news/worldnews 0.1), and the home subs from 5 to 91. Pre-register "rare" as
   a rate bin, e.g. below 1 per 1k, and report results by bin. Do not pick one cut.
3. **Matcher.** Primary = tiers A-C on own (unquoted) text. Tier D is secondary, and dropped in politics/news unless a
   streamer word is present. Freeze `kw.py` v2 and re-measure precision on a fresh hand sample of the test pull (at
   least 30 per tier, plus 30 per tier from the "rare" subs).
4. **Off-context score.** Primary = masked bge-small cosine between the reply and its parent (for top-level replies:
   the post title+body). Secondary = max with the post. Express the score as a **percentile of the same sub's
   ordinary replies** and report the shuffled-pair distribution next to it. Replies under 8 words go in a separate
   stratum. Pre-register two descriptive cuts (same-sub p10 and p25) and report both.
5. **Validate the score before using it.** Blind, written-rule labels from two labellers on a sample **stratified by
   score decile** (e.g. 20 per decile from the "rare" subs). Random sampling yields about 3% positives (2 of 70 here),
   too few for an AUC. Report agreement (kappa) and AUC with a CI. Then weight back to the population rate.
6. **Lateness.** Pre-register post age at the reply and the gap since the thread's previous comment. In this panel,
   replies more than 72 h after the post are 0.0-0.4% for everyone, and the median reply-after-parent delay is about
   20 min for both groups. Report full distributions for triggered vs other replies in the same sub-rate bin.
7. **Repetition (account level).** Count distinct "rare" subs where an account made triggered off-context replies over
   the full window. Compare with (a) accounts making triggered on-context replies in the same subs and (b) all
   keyword-mentioners, and report the 1 / 2 / 3+ sub counts for each. Baseline from this week: 0 of 259 triggered
   repliers reached 2 non-home subs, against 12% of all non-home commenters.
8. **Keep the four types apart**, as in the design draft: pile-on threads (many accounts, one thread, an argument in
   progress) are the dominant pattern here and must not count toward the lone-hunter measures. Measures 5 (lone reply)
   and 7 (multi-sub) do the separating.

What did not work or was not possible: an AUC for the score (2 positives); lateness beyond the 7-day window; removal
as a signal (almost nothing removed at pull time); recall of the matcher (not measured: "Steven", nicknames,
misspellings).
