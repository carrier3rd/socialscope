"""Sub clusters, version 2 (candidate; keyword study design, section 9.6, "Sub clusters, version 2"): every rule,
threshold, seed and acceptance line, VERSION 1 (Dec 2 2026). DATA ONLY: no code runs here.

Why it exists: the rebuild rule of design 9.6 fired on the September 2026 wave attribution. This module holds the new
method and its acceptance test, both fixed before the method ran on any data. wv_clusters2.py checks this file's
sha256 against cluster2_constants_lock.py before it opens any data and refuses on a mismatch. A constant is never
edited in place: a change is a dated design addendum plus a new VERSION with a new recorded hash.

A table built under this module is a CANDIDATE. It is not read by any wave program. Adoption needs every acceptance
check to pass, a dated owner decision, and a new wave_constants version by a dated design addendum.

Version history: v1 (sha256 412308d4..., commit 9023fb4, never run) counted every account once per pair of its
subs; v2 weights each account by 1/(k-1) (research report Dec 2 2026; owner decision pending). Nothing else changed.

Items marked [impl] are the concrete readings the code needed where the design text is silent.
"""

VERSION = 2
FROZEN_ON = "2026-12-02"
DESIGN = "docs/drafts/keyword-bot-study-design.md section 9.6, 'Sub clusters, version 2' (owner decisions Dec 2 2026)"

# ---------------------------------------------------------------- months (both development months, already read)
BUILD_MONTH = "2026-09"                   # the table is built from September 2026 (as version 1)
STABILITY_MONTH = "2026-08"               # check A4 rebuilds on August 2026

# ---------------------------------------------------------------- who and what enters
ENTER_MIN_ACCOUNTS = 200                  # a sub enters with >= 200 active accounts in the month (as version 1)
ATTACH_MIN_ACCOUNTS = 30                  # 30-199: attaches by the version 1 rule; under 30: unclustered
ACCOUNT_MIN_SUBS = 2                      # accounts used: active in 2..100 entering subs in the month, all of them
ACCOUNT_MAX_SUBS = 100                    # (no sampling)

# ---------------------------------------------------------------- likeness and sub vectors
# C[i, j] = sum over accounts used active in both subs (i != j) of ACCOUNT_WEIGHT, the account's weight
# 1 / (k - 1), k = the number of entering subs the account was active in (Newman 2001's weighting for projecting
# a bipartite network: each account spreads a total of 1 over each of its subs' links, so an account in 100 subs
# no longer counts 4,950 times one in 2 subs); r[i] = sum_j C[i, j] = accounts used in sub i
# L = (R + tau I)^-1/2  C  (R + tau I)^-1/2, tau = mean of r over the entering subs (regularised spectral clustering,
# Qin & Rohe 2013; without tau and with the first vector removed this is correspondence analysis of C)
# sub vector = the sub's row in the DIMS eigenvectors of L with the largest eigenvalues, each eigenvector multiplied
# by the square root of its eigenvalue (a negative eigenvalue counts as 0), the row then scaled to length 1
DIMS = 100
EIG_TOL = 1e-6                            # [impl] ARPACK (scipy eigsh, which="LA"), seeded start vector
EIG_NCV = 300                             # [impl] Lanczos basis size (min with the number of entering subs)
EIG_MAXITER = 5000                        # [impl] restarts; not converged = the program refuses, no partial result
# [impl] a sub with r = 0 (no account used) has no vector: "unclustered", left out of every check

# ---------------------------------------------------------------- clustering
FINE_K = 40                               # fixed, not chosen by a score (same count as version 1's fine cut)
COARSE_K = 6                              # the FINE_K centres clustered again, weighted by cluster size
KM_RESTARTS = 20                          # spherical k-means, k-means++ start; the restart with the lowest total
KM_MAX_ITER = 300                         # (1 - cosine to the own centre) is kept, the lower restart on a tie
KM_COARSE_RESTARTS = 1000                 # the coarse step has only FINE_K points: many restarts cost nothing
# [impl] k-means++ draws in proportion to weight x (1 - cosine to the nearest chosen centre); a point goes to the
#        most similar centre, the lower-numbered on a tie; an empty cluster takes the point farthest from its own
#        centre (lowest index on a tie); stop when no point moves; cluster numbers ordered by each cluster's first
#        sub in name order; small subs attach exactly as in version 1 (cosine of account-day vectors, all accounts)

# ---------------------------------------------------------------- seeds (numpy default_rng([SEED, stream, i]))
SEED = 20261202
STREAM_EIG = 1
STREAM_KM_FINE = 2
STREAM_KM_COARSE = 3
STREAM_SIL_SAMPLE = 4
STREAM_HALVES = 5
STREAM_FACE = 6
STREAM_KSCAN = 7

# ---------------------------------------------------------------- acceptance test (quality only; all must pass)
A1_MAX_LARGEST_SHARE = (15, 100)          # largest fine cluster holds at most 15% of the entering subs with a vector
A2_SAMPLE = 20000                         # seeded sample of entering subs; cosine silhouette inside the sample
ACCOUNT_WEIGHT = "1/(k-1)"                # version 2 (owner decision pending, Dec 2 2026)
A2_MIN_SILHOUETTE = 0.05                  # and above version 1's fine clusters scored on the same sample and vectors
A3_MIN_ARI = 0.5                          # two disjoint seeded halves of the accounts used, each rebuilt in full
A4_MIN_ARI = 0.4                          # rebuilt on STABILITY_MONTH; subs entering (with a vector) in both months
A5_DRAWS = 20                             # face check: 20 seeded subs per version; the cluster each sits in is shown
A5_TOP = 5                                # as its 5 largest subs by accounts plus 5 seeded others (all if <= 10),
A5_RANDOM = 5                             # names in alphabetical order, items shuffled, version hidden
A5_MIN_MARGIN_POINTS = 20                 # yes-share (per draw) of version 2 minus version 1, for each of 2 raters
# [impl] silhouette of a point alone in its cluster = 0; a rating is "yes" or "no" to "one recognisable audience"

# ---------------------------------------------------------------- reported, not used (owner, Dec 2 2026)
KSCAN = (10, 20, 30, 40, 50, 60, 70, 80, 90, 100)   # silhouette on the A2 sample for each cluster count
KSCAN_RESTARTS = 5
