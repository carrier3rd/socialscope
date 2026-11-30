# Literature notes: CooRTweet and "Unmasking Brigading"

Written Nov 30 2026 for the keyword-bot study design. These are reading notes, not a prediction or a result, and
they change nothing in the frozen design. Sources were read Nov 30 2026.

**Caveat on the design.** The keyword-bot study design and its drafts are not committed to either repository, so
these notes could not be checked against the design text. The "implications" sections are written against the
items named in the request (M1 rare-event predictions, the shuffled-data chance baseline for groups, the
6h/24h/72h/7d windows, and the review's CooRTweet wording). Whoever owns the design should check each point
against the actual wording before using it.

Labels used below: **[read]** = taken from the full text or an official page read for these notes;
**[abstract]** = from an abstract only; **[inferred]** = my reading, not stated by the source;
**[not verified]** = could not be checked.

---

## 1. CooRTweet

### Citation

- Righetti, N. & Balluff, P. (2025). CooRTweet: A Generalized R Software for Coordinated Network Detection.
  *Computational Communication Research* 7(1), 1-23. DOI: [10.5117/CCR2025.1.7.RIGH](https://doi.org/10.5117/CCR2025.1.7.RIGH).
  Open access (CC BY 4.0). Authors at University of Urbino Carlo Bo and GESIS. **[read]**
- R package on CRAN: CooRTweet 2.1.2 (published 2025-03-11), DOI 10.32614/CRAN.package.CooRTweet. **[read]**
- Coverage: the paper's text was read verbatim from the title through the start of the Conclusion; the Conclusion
  (pp. 18-19) was read from the PDF page images. References (pp. 20-23) were not read. The package's R source was
  not read (the download host was unreachable from here); function details come from the paper, the vignette and
  the v2.0.2 reference manual.
- An application paper also turned up: Sarhan & Hegelich (2025), "There was coordinated inauthentic user behavior in
  the COVID-19 German X-discourse, but did it really matter?", *Frontiers in Communication* 10, DOI
  10.3389/fcomm.2025.1510144. It uses CooRTweet; it is not the method paper. Its parameters (three co-shares within
  10 minutes) came from a summary and are **[not verified]**.

### What it detects

Accounts that repeatedly post the same object within a short time of each other. "Object" is anything with an ID:
a retweeted tweet, URL, domain, hashtag, image hash, or a combination. The paper's definition: two or more accounts
are coordinated when their actions, performed within a predefined time interval, "repeatedly show a substantial
overlap in their posted content." **[read]** It is the co-sharing family (co-retweet, co-tweet, co-URL, co-hashtag),
not a bot classifier and not a brigading (cross-community arrival) detector.

### Method, exactly

1. `detect_groups(x, time_window, min_participation, remove_loops = TRUE)`: group shares by object; for every pair
   of shares of the same object by different accounts, compute the time gap; keep pairs with gap <= `time_window`
   (seconds; default 10 in the v2.0.2 manual). `min_participation` (default 2) drops accounts with too few actions.
   `time_window_low` (default 0) can set a lower bound on the gap. **[read]**
2. `generate_coordinated_network(result, edge_weight = 0.5, subgraph = ...)`: undirected weighted account graph.
   Edge weight W = "the number of times two vertices shared the same objects" within the window. **[read]**
3. Edge filter: `edge_weight` is a **percentile of the observed weight distribution** (0.5 = median). Edges above it
   get `weight_threshold = 1`. The paper suggests a "sufficiently high percentile (e.g., 0.99)" for the core.
   `subgraph = 1` keeps only those edges. **[read]**
4. Edge symmetry score: ε = n(A_u1) / (n(A_u1) + n(A_u2)), 1 when both accounts contribute equally, near 0 when one
   hyperactive account drives the tie. Introduced because hyperactive accounts inflate edge weights (the paper's
   "time window problem"). **[read]**
5. Fast/slow nesting: `flag_speed_share()` re-runs with a narrower window and flags the subset of ties that also meet
   it; `subgraph = 2/3` returns the fast core (plus neighbours for 3). Example windows: 30 s wide, 10 s narrow. **[read]**
6. Multi-modal and cross-platform: run `detect_groups()` per object type, stack the results, build one network;
   platforms are kept apart by prefixing account IDs (e.g. `fb_`, `tw_`). **[read]**
7. No cluster-detection step is built in; the output is the thresholded graph and its components. **[read: none
   described]**

### Chance / null model

**None.** The paper and documentation describe no null model, random baseline, shuffle, permutation or
significance test. **[read]** Chance is handled only by the repetition argument: "Two users may coincidentally share
the same objects within the same time window, but it is unlikely that they do so repeatedly." The paper treats the
line between coordinated and organic sharing as "not readily definable but rather a matter of degree", and the tool
deliberately shows below-threshold "organic" co-sharers next to the core. **[read]**

[inferred] Because the edge filter is a percentile of the observed weights, it always marks some edges as
"coordinated", including in data with no coordination at all. The threshold ranks ties; it does not test whether
any tie exceeds chance.

### Validation and ground truth

- Ground truth: Keller et al. (2019) South Korean intelligence-service (NIS) Twitter campaign. 801 of the 1,008
  court-identified NIS accounts are in the dataset (86M+ tweets, ~1.39M accounts). **[read]**
- Results: co-retweet network recovered 731 of 801 NIS accounts (91%) at the default median threshold, 670 (84%) at
  Keller's thresholds; co-tweet 17-18%; combined 92% / 86%. Conclusion: "about 85% to over 92% accuracy, depending on
  the adopted edge weight threshold." Suspect marking: across 20 random 80/20 splits, 90.8% of held-out NIS accounts
  were retrieved. **[read]**
- [inferred] These are **recall** figures on known positives. No precision or false-positive rate is reported: the
  paper does not say how many non-NIS accounts landed in the same networks. The word "accuracy" in the Conclusion
  means recall here.
- Simulations (`simulate_data`, 1,000 runs) were used for memory and speed benchmarks only, not detection accuracy.
  **[read]**

### Stated limitations (Conclusion, pp. 18-19) **[read]**

- Detects only coordination visible as synchronized co-sharing above thresholds; "does not cover all forms of
  coordination". Example: TikTok networks that share each item only once to avoid detection.
- "the rigidity inherent in a threshold-based approach"; fixed time and weight thresholds "inevitably" exclude
  accounts that miss them.
- Below-threshold co-sharers need manual inspection: they may be organic amplification or members of a known
  network who fell under the cut.
- The NIS network is one type among many; validation on it doesn't generalize to all coordination.

### Time windows

The paper works in seconds (10, 30, 60 s in its examples) and gives no rule for choosing a window. It cites Weber &
Neumann (2021): human-driven coordination is "likely to occur within a time window of up to 24 hours", while
coordination in very short intervals may indicate automated networks. **[read]** (The Weber & Neumann paper itself
was not read.)

### What it means for the keyword-bot design

- **Wording correction.** "Paper not read" can now be dropped: the paper was read in full apart from the reference
  list. "No chance model" is **confirmed**, but say it precisely: CooRTweet has no statistical null; it relies on
  repetition (co-share counts) plus a percentile cut on the observed weight distribution, which flags the top X% of
  ties whether or not any coordination exists. Suggested wording: "CooRTweet (Righetti & Balluff 2025, CCR 7(1))
  thresholds repeated co-sharing at a percentile of observed edge weights and uses no null model or significance
  test; its validation reports recall on known NIS accounts (85-92%) but no false-positive rate."
- **Shuffled-data baseline for groups.** This fills the gap CooRTweet leaves and is the right thing to keep. Two
  points from the paper's own "time window problem": (a) hyperactive accounts produce many co-occurrences by chance,
  so the shuffle should keep each account's activity count (and ideally its daily rhythm) fixed and move only the
  timing or the keyword assignment; (b) report groups from real data **minus** what the same pipeline finds on
  shuffled data, never a percentile-thresholded count on its own. [inferred]
- **Time windows (6h/24h/72h/7d).** All four are 3-4 orders of magnitude wider than CooRTweet's seconds-scale windows,
  so CooRTweet results aren't a benchmark for our group counts. Weber & Neumann's "up to 24 hours" for human
  coordination (via the paper) supports 6h and 24h as the human/brigading range; 72h and 7d have no support in either
  source and will mostly pick up shared news cycles and topic bursts. At those widths the shuffle must preserve
  topic timing (e.g. shuffle within day or within keyword-burst), or nearly everything will beat a uniform shuffle.
  [inferred]
- **Nested windows.** CooRTweet's fast/slow nesting (narrow-window ties as a subset of wide-window ties) suggests a
  cheap internal check: a group found at 6h should mostly reappear at 24h, and excess-over-shuffle should not jump
  erratically between windows. If the design already predicts monotone behaviour across windows, this is the
  literature precedent. [inferred]
- **M1 rare-event predictions.** The repetition argument is CooRTweet's whole chance filter, and it is weakest
  exactly where events are rare: with one or two co-occurrences per pair, real and chance ties look alike.
  Predictions about rare events should be stated against the shuffle's rate (expected count and its spread) rather
  than as raw counts, and the false-positive side should be scored, since the closest published validation reports
  recall only. [inferred]
- **Validation analogue.** CooRTweet's NIS validation is "recover known positives". Our nearest analogue is Bot
  Bouncer-listed accounts; if used, report both recall on listed accounts and the share of unlisted accounts in the
  flagged groups, which CooRTweet did not report. [inferred]

---

## 2. "Unmasking Brigading"

### Citation

- Aswinth Narayan A, Heman Sakkthivel M. S, Nandakumar S. Murali, Lekshmi S. Nair (names as IEEE lists them;
  affiliations not seen). "Unmasking Brigading: A
  Network-Based Framework for Detecting Coordinated Manipulation on Reddit." *2025 IEEE 4th International Conference
  on Technology, Engineering, Management for Societal impact using Marketing, Entrepreneurship and Talent (TEMSMET)*,
  New Delhi, 8-10 Oct 2025; added to IEEE Xplore 14 Apr 2026. DOI:
  [10.1109/TEMSMET65536.2025.11467228](https://doi.org/10.1109/TEMSMET65536.2025.11467228). **[read: metadata]**
- Coverage: **abstract and first paragraph of the introduction only.** The full text, figures and references are
  behind IEEE sign-in, and IEEE shows "References is not available for this document." The ResearchGate copy could
  not be fetched. No preprint (arXiv/OSF) was found. Section headings: Introduction; Related Work; Background: Reddit
  and Brigading; Methodology; Feature Engineering; Results and Analysis; Conclusion.

### What the abstract says **[abstract]**

- Brigading = "large groups manipulate sentiment or voting behavior across subreddits"; framed with the theory of
  symbolic boundaries.
- Unit of analysis is the **subreddit**: "subreddit interactions are modeled as hyperlink graphs augmented with
  temporal and sentiment metadata."
- Signals: "downvote bursts, sentiment alignment, and subreddit centrality", detected "in near real-time".
- Clustering: Louvain, Girvan-Newman and DBSCAN "to uncover latent community structures often exploited for
  coordinated attacks."
- Claim: "brigading is not a statistical anomaly but a systematic effort to breach intercommunity boundaries."
- Proposes a dynamic rate-limiting mechanism based on attack severity, subreddit sensitivity and user history.

### Not verifiable from the abstract

Data source and size, time windows, thresholds, how a "downvote burst" is defined, whether any null model or random
baseline is used, ground truth and validation, numbers, and stated limitations are all **[not verified]**.
[inferred] "Hyperlink graphs" of subreddits with sentiment labels matches the public Reddit hyperlink network
dataset from Kumar et al. (2018); this is a guess, not confirmed.

### What it means for the keyword-bot design

- **Evidence weight.** Abstract-only, a regional conference with no visible reference list. It can't support any
  specific design choice (windows, thresholds, chance baseline). If the review cites it, cite it as "abstract only"
  or drop it. [inferred]
- **Different unit.** It works at subreddit-to-subreddit level, like the brigade alarm, not at the account-group
  level the keyword-bot study uses. It doesn't bear on how account groups are formed or tested. [inferred]
- **No visible chance model.** Nothing in the abstract mentions a null or shuffle. "Not a statistical anomaly" is
  asserted, not shown to be tested. It doesn't weaken the case for the shuffled baseline; it is one more source that
  lacks one. [inferred]
- **Community detection needs a null.** If the design (or a later stage) runs Louvain or similar on co-occurrence
  graphs, note that modularity-maximizing methods return communities even in random graphs. Group counts and
  modularity should be compared with the same pipeline run on shuffled data. This is a general methods point, not
  from the paper. [inferred]
- **Downvote signal unavailable.** Its main signal, downvote bursts, needs vote timing, which archived Reddit data
  (score snapshots) does not provide. Not portable to this project's data. [inferred]

---

## Not verified / open

- The design text itself (not in the repositories).
- CooRTweet's reference list, and the Weber & Neumann (2021) source of the 24-hour figure.
- CooRTweet R source for versions after 2.0.2 (edge weight or defaults could have changed).
- Everything about "Unmasking Brigading" beyond the abstract and metadata.
- The Frontiers application paper's parameters.
