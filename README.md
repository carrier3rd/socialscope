# socialscope

Tools and a working method for studying bots, coordination, misinformation and opinion spread in Reddit communities. They were built and first tested on six streamer and drama subreddits (r/LivestreamFail, r/h3h3productions, r/Destiny, r/Hasan_Piker, r/atrioc, r/h3snark) in October 2026; later work uses a weekly panel of 18 streamer, drama and political subreddits (corrected Nov 30 2026). Everything runs on free tools: Arctic Shift for data, Google Colab for pulling, and plain Python for analysis.

It is also packaged as a Claude skill (`SKILL.md`). With the skill installed, Claude can run every step below for you.

**Site:** https://carrier3rd.github.io/socialscope/ (Bots and Lookup tabs).

**Status:** research in progress. Every flag is a lead for a person to check, never proof. See [What it found](#what-it-found) and the limits in each write-up.

## What's inside

| Path | What it does |
|---|---|
| `notebooks/socialscope_pulls.ipynb` | Colab notebook that pulls data into Google Drive. Works from a phone. |
| `socialscope/arctic.py` | Arctic Shift puller: subreddits by date, full user histories, thread context, topic-matched news threads. Resumes after interruptions and backs off when the server is busy. |
| `socialscope/screen.py` | Stage 1: shortlists accounts worth a closer look, plus random controls and known bots. |
| `socialscope/history.py` | Stage 2: scores full account histories against pre-registered bot rules, reports catch rates, false alarms and precision. |
| `socialscope/claims.py` | Claim checking: finds checkable claims, tracks how rated claims spread, sorts accounts into one-off, one-directional and repeat spreaders. |
| `socialscope/sources.py` | Counts links to state media and state-linked proxy sites. |
| `socialscope/data/kremlin_narratives.csv` | Watchlist of 18 documented Kremlin narratives, each with rating, source, origin and whether it rests on forgeries. |
| `socialscope/bundles.py`, `positions.py` | Opinion bundles: which positions the same accounts hold, who carries them between subreddits, seeder/amplifier pairs. |
| `scripts/` | Command-line versions: coordination networks, brigading tests, blind stance coding, topics, sentiment, calibration. |
| `docs/` | Write-ups, plus every predictions file (committed before its data is read) and its results file, misses included. Drafts of studies not yet frozen are in `docs/drafts/`. |
| `reports/` | Dated summaries of findings across studies. |
| `bluesky/` | Bluesky module: collectors, features and the scorers for the Bluesky politics predictions, plus the Fault Line and moth studies. Data comes from Bluesky's public Jetstream and public account histories. |
| `site/` | The public site, https://carrier3rd.github.io/socialscope/, published from the `gh-pages` branch: a Bots tab (accounts banned by Bot Bouncer, named under ground rule 7) and a Lookup tab that scores one account in the visitor's own browser, straight from Arctic Shift, with nothing sent to us or stored. |
| `scripts/weekly_botcheck/` | The standing weekly bot check: each week's known bots and random controls scored with the frozen model (`docs/weekly-botcheck-design.md`). |
| `scripts/kwstudy/` | Keyword-bot study ("Lamp"): do outsiders turn up more in threads where a searchable name is written? Prediction frozen in `docs/keyword-hunt-predictions.md`. |
| `scripts/brigade_alarm/` | The brigade alarm. |
| `test/` | Tests on synthetic data: `python -m unittest discover -s test -t .` (libraries in `requirements.txt`; tests whose libraries are missing are skipped). |
| `archive/` | Finished one-off scripts, kept so published results can be rerun (see archive/README.md). |
| `SKILL.md` | Full method, rules and thresholds, written for Claude but readable as a manual. |
| `data/antiwest/`, `docs/antiwest-lexicon.md` | Draft lexicon of campist ("tankie") anti-Western talking points: factions, 49 claims, 77 terms, research sources, and timestamped transcripts of commentary videos. Untested on data so far. |

## Ground rules

1. Scores are leads. Read the actual posts before saying anything about an account.
2. Usernames stay hashed in every output. Never publish a list of ordinary accounts.
3. Posting in a community is never evidence of anything. Only behavior counts.
4. AI-written text lowers authenticity but never makes an account a bot by itself.
5. No identity work: don't link accounts to real people or across platforms.
6. Lawful data only. No scraping Reddit or X directly.
7. Name an account only if Bot Bouncer has banned it (rechecked shortly before publishing), attributed as "listed as a bot by Bot Bouncer". Detector flags and high scores, including the highest rule tier, are leads for review and stay hashed. (Corrected Nov 30 2026; the rule changed on Nov 10 2026.)

## Step-by-step guide

### 1. Get the notebook running

1. Open [Google Colab](https://colab.research.google.com), choose File → Upload notebook, and pick `notebooks/socialscope_pulls.ipynb`.
2. Run **cell 1 (Setup)**. Approve the Google Drive popup. Everything saves to `My Drive/reddit_pulls/`.
3. If Colab restarts or sits idle for a long time, run cell 1 again. Every other cell resumes where it stopped.

### 2. Pull a week of subreddits

In **cell 2**, set `subs` (space-separated), `start`, and `end`. `end` is the day after the last day you want; dates are US Eastern. Run it. Each sub produces a posts zip and a comments zip. Big files also get `_slim_` copies small enough to attach on a phone. The SEND THESE list at the end shows which files to use.

To get Bot Bouncer's confirmed bots (the answer key for testing bot rules), put `BotBouncer` in `subs` and choose posts only.

### 3. Shortlist accounts

Run `socialscope.screen.shortlist` on the week's files (or ask Claude to). It writes:

- `users_to_pull.txt`: the shortlist plus an equal number of random controls and any known bots. It contains real usernames, so keep it private.
- `groups.csv`: which group each account is in.

Upload `users_to_pull.txt` to `My Drive/reddit_pulls/`.

### 4. Write your predictions down

Before pulling histories, write down which rules you'll test and what share of bots and controls you expect each to flag. Date it. Don't change a rule after seeing results for that round; change it for the next one. `docs/bot-calibration-study.md` shows the format.

### 5. Pull histories and thread context

- **Cell 3:** set `users_file` and `batch_name`. It pulls up to 1,000 posts and comments per account across all of Reddit, plus each account's true first-post date.
- **Cell 4:** same `batch_name`. It pulls the threads those accounts commented in, needed for the reply-timing rules.

### 6. Score

Hashed names need the project salt. Run the calls from the project folder that holds `.socialscope_salt` (or set `SOCIALSCOPE_SALT`). The first time only, make the salt on purpose: `python -c "from socialscope import salt; salt.create()"`. If no salt is found the calls stop with an error rather than make a new one, because a new salt gives hashes that match no earlier output. Keep `.socialscope_salt` private.

```python
from socialscope import history
history.score(["histories/b/b_posts.zip", "histories/b/b_comments.zip"],
              groups="groups.csv", context="context/b/b_posts.zip",
              out_dir="history_scores", as_of="2026-10-27",
              oldest="histories/b/b_oldest.json")
```

`history_scores/comparison.md` shows each rule's rate per group. A rule earns its keep only if it fires at least 5× more for known bots than controls, with controls under 5%. The last table converts that into precision: how often a flag would be right if 1% or 5% of accounts were bots.

### 7. Claims, narratives and bundles

```python
from socialscope import claims, sources, bundles
claims.spread("week/*.zip", "socialscope/data/kremlin_narratives.csv", out_dir="narratives")
sources.state_media("week/*.zip", out_dir="sources")
acc = bundles.tag(["week/*_comments_*.zip", "histories/*/*_comments.zip"], out_dir="bundles")
bundles.cooccur(acc); bundles.crossover(acc); bundles.amplifiers(acc)
```

Pattern matches catch people disputing a claim as well as asserting it. Read every match of a false claim and record its stance before counting anyone.

### 8. Big news subreddits

Don't pull whole weeks of r/politics or r/worldnews comments; they swamp everything else. **Cell 6** pulls their posts only, then comments for just the threads about the tracked topics.

### Using it with Claude

Install the skill from this repo (zip the folder with `SKILL.md` at the top level), then attach the files from each SEND THESE list and ask for the analysis. The skill asks for predictions first and keeps names hashed.

## What it found

**Since October (corrected Nov 30 2026).** The October summary below is kept as it was, but its first point is out of date. Later recorded results:

- **A classifier beats account age on past data.** A gradient-boosting model trained on Bot Bouncer bans of accounts active in the panel subs (the re-pull model, called "v7.1" in later files) catches 62% (55-69%) of held-out banned accounts at 1.7% false alarms on random controls, AUC 0.931. Like for like with the first published method it is 57%; the first published 67% (AUC 0.97) was inflated by how the histories were downloaded (the 1,000-item cap). Source: `docs/repull-results.md`; plain-language version in `docs/repull-explained.md`.
- **The hijack signature.** Most bans of accounts active in these subs are aged accounts that suddenly turn to new subreddits and NSFW solicitation. The solicit_broad rule fires for 75% (66-82%) of aged in-sub bans at 6.0% of controls (`docs/insub-training-predictions.md`).
- **On a live week the model did much worse.** In the Nov 10-16 bot check it flagged 20.7% (17 of 82) of known bots at the strict line and 2.7% of random controls; the predicted range was 45-75% for bots. The known bots that week were mostly old accounts (`docs/nov10-botcheck-results.md`).
- **Predicting future bans is not yet shown.** The first forward test's frozen scores were lost; see `docs/forward-test-recovery.md` and `docs/forward-test-deviation-2026-11-28.md` for how it is scored now. A second forward test is registered in `docs/forward-test-2-predictions.md`.
- Account age (the rule tier, below) still catches about a fifth to a third of later-banned bots at 3-7% of ordinary accounts (`reports/socialscope-findings-2026-11-19.md`).

October 2026, six subreddits, about 2.4 million records. Details are in `docs/`.

- **Account age is the one strong bot signal** (October; see the update above). Accounts whose history starts under 90 days before the check caught 41% of confirmed bots and 4% of ordinary accounts on a fresh week. That still means most flagged accounts are people.
- **Behavior-only rules mostly failed.** Timing, repetition and writing-style rules separated few bots. The drama-sub bots are days-old accounts with a handful of comments, unlike the aged, bought accounts government reports describe.
- **Misinformation came from ordinary users, one claim at a time.** Of 27 checked claims, 8 were false or misleading. Asserts and disputes were about even, and no account repeated false claims. Across 1.2 million comments, one clearly asserted a documented Kremlin narrative.
- **Opinions cluster into three political bundles** (anti-Trump mainstream, anti-Hasan liberal, pro-Palestine). The h3 drama sits apart from politics. 93–99% of each subreddit's comments come from its own regulars. What crosses between subs is mostly anti-Hasan opinion, from r/Destiny into r/LivestreamFail.

## Write-ups

- `docs/bot-calibration-study.md`: every pre-registered round, predictions and results.
- `reports/socialscope-findings-2026-11-19.md`: every result to Nov 19, 2026, with its source file.
- `docs/repull-results.md` and `docs/repull-explained.md`: the corrected classifier figures.
- `docs/claim-check-oct13-19.md`: misinformation rating for one week.
- `docs/foreign-influence-reports.md`: what EU, French, Taiwanese, UK, Meta and OpenAI reports describe, and what was borrowed from them.

## Data and privacy

No Reddit data, username lists or hashing salts are in this repository, and `.gitignore` keeps them out. Reddit data comes from [Arctic Shift](https://arctic-shift.photon-reddit.com). The Bluesky module's data comes from Bluesky's public Jetstream and public account histories. Bot labels come from [r/BotBouncer](https://www.reddit.com/r/BotBouncer/). Hashed account IDs in the write-ups can't be reversed without the private salt.

## License

No license yet. All rights reserved by the author until one is chosen.

## Not in this repository

DGG chat work (live logger, chat pull, chat archive, glossary and the DGG stats site) moved with its history to
[dgg-chat-site](https://github.com/carrier3rd/dgg-chat-site) on Nov 19, 2026.

Working rules, runbooks, machine and service setup files and internal planning notes are kept in a private companion
repository (since Nov 19, 2026). Everything needed to run the tools and check the published results is here: the
code, tests, the site, the method guide, and every predictions and results file.
