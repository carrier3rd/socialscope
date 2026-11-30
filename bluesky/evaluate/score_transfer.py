#!/usr/bin/env python3
"""Phase 6 transfer scorer: predictions 4a, 4b, 6a, 6b and 9 (docs/bluesky-politics-predictions.md).

Written Nov 28 2026, before any of these predictions was computed and before the window ended. Every choice the
predictions file leaves open is fixed below, before the Reddit numbers (6a, 6b) were computed and before any window
data is read. Nothing here was tuned on results.

    python bluesky/evaluate/score_transfer.py --verify-model  sha256 of model (a), its scikit-learn version, and tree
                                                              parity with the committed site/public/lookup/model.json
    python bluesky/evaluate/score_transfer.py --reddit        6a and 6b, Reddit re-pull only (allowed any time: they
                                                              read no Bluesky data); also fits and saves model (b)
    python bluesky/evaluate/score_transfer.py --dev           plumbing on the development days (before the window
                                                              start; every cut capped there): counts only,
                                                              nothing is scored or printed
    python bluesky/evaluate/score_transfer.py --window        4a, 4b and 9; refuses until 7 days after the window
                                                              ends (labels as they stand 7 days after) and until
                                                              --reddit has written model (b)

Runs in the scoring venv (scikit-learn 1.9.1, the version that wrote model_repull.pkl; ~/socialscope_data/evalenv).

MODELS (predictions file, "Transfer")
  (a) frozen v7.1: <data>/repull/out/model_repull.pkl, fitted Nov 9 2026 by scripts/repull_run/score.py, scikit-learn
      1.9.1, sha256 MODEL_A_SHA256 (recorded Nov 28 2026 from the copy in Drive, socialscope_data/repull/out, and
      checked tree-for-tree against the committed model.json export: --verify-model). On Bluesky its inputs with no
      Bluesky meaning are left empty (NaN, which the model accepts): bluesky/features/shared.py MASKED, the 12
      subreddit-dependent inputs and pw_score_median_change.
  (b) shared columns: the 39 v7.1 inputs minus shared.MASKED, i.e. the 26 in SHARED_B. "Exists on both platforms"
      means the frozen v7.1 feature code computes it from a Bluesky post mapped to the Reddit item shape
      (shared.to_items) without a subreddit or a per-item score; shared.MASKED is the list of the ones it cannot
      (found by perturbation Nov 19, plus sh and primary from the code). Training: exactly scripts/repull_run/score.py
      for the full model, columns restricted: HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05,
      max_leaf_nodes=15, l2_regularization=1.0, random_state=0), balanced sample weights, fit on the whole re-pull
      train side (114 positives, 2,222 controls), seed 0. Thresholds: 1/2/5% lines from the training controls'
      5-fold stratified out-of-fold scores (seed 0). Saved to <data>/repull/out/model_shared_b.pkl; its sha256 is
      written to transfer_reddit.json and to bluesky/VERIFIED.md before it is used on Bluesky.

REDDIT (6a, 6b), on features_repull.pkl (test side 189 positives / 478 controls; train side as above)
  Every model is refit with the procedure above on its own columns and gets its own CV threshold. Recall at the 1%
  line = share of test positives scoring above the 99th percentile of that model's training-control OOF scores
  (score.py's ">" and np.quantile). "The full model" is the v7.1 full model refit here; the run checks that it
  reproduces model_repull.pkl's scores (max difference) and thresholds, and the published 62%.
  6a   recall_b and recall_b / recall_full. Hit: both round(100 * recall_b) in 37..55 and
       round(100 * ratio) in 60..89 (whole percents, as the range is written). Partial: the direction ("keeps
       most": ratio > 0.5) holds but the range does not. Miss: ratio <= 0.5.
  6b   score group = the inputs that need per-item scores: pw_score_median_change (prewindow.py) and bot_score (its
       low_engagement rule reads comment scores, history.py; bot_score also needs subreddits). Subreddit group =
       shared.MASKED_BY_SUBREDDIT (12 inputs, bot_score included). An input that needs both is in both groups, as
       the wording says ("any other input that needs per-item scores"). Loss = recall_full - recall of the full
       model refit without the group, both at their own 1% CV line, in unrounded proportions.
       Spec's version: hit if loss_score > loss_subreddit, else miss (a direction, no range).
       Counter-prediction ("Where I disagree"), scored separately: loss_subreddit >= 0.08 AND
       loss_subreddit >= 2 * loss_score. Hit both, partial one, miss neither.
       Also reported, not used for either verdict: the score group as pw_score_median_change alone.
  CIs  2,000 bootstrap resamples (numpy default_rng(0)), stratified by test positives, test controls and training
       controls (whose OOF scores set the threshold, recomputed in each resample), the same draw order as score.py.
       Paired: all models read the same resamples. Percentile 95% intervals.

BLUESKY (4a, 4b, 9), window run only
  Population: the frozen in-thread repliers (score_window.in_thread_repliers), any side. Labeled = Tier A or B as
  they stand at the cutoff (window end + 7 days; score_window.tiers). Positives: labeled in-thread accounts with a
  listRecords history (raw/histories). Controls: in-thread accounts that are neither labeled nor inactive, with a
  history. An account's first label time = the earliest cts among its standing account-level kept labels (either
  labeler); a known-bad-file account with no label gets the window start. Positives are cut at min(first label,
  history pull time); controls get matched anchors from scripts/repull_run/anchors.assign_control_anchors (positives
  as test_pos, controls as test_ctl, first = first PLC operation else first item, last = last item, seed 20261105),
  then cut at min(anchor, history pull time). Features: the history records cut at the anchor (createdAt), mapped by
  shared.to_items, then socialscope.lookup_core.features (the frozen v7.1 code); accounts with no usable item before
  the cut are counted and dropped.
  Tier A rule: with fewer than 30 in-thread Tier A accounts with a history, no Tier A-only recall or AUC is reported
  (counts only). 4a and 9 are defined on labeled (Tier A plus B) accounts and are scored on them whatever the Tier A
  count; their Tier A-only breakdowns follow the rule.
  4a   reply-only = at least 90% of the account's items before its cut are replies. Recall of model (a) at its 5%
       line (P["threshold_5pct"], score > line) for reply-only positives vs the other positives. Hit: reply-only
       lower by >= 10 points (unrounded); partial: lower by less; miss: not lower. CIs: positives resampled within
       each group, the 5% line recomputed from resampled training-control OOF scores of the refit full model.
  4b   Bluesky model: SHARED_B columns plus the Bluesky-only features of bluesky/features/bsky_only.py (named bs_*,
       minus bookkeeping and the three that duplicate a v7.1 input: n_items ~ items, n_replies ~ comments,
       longest_gap_days) plus extra.py's lowcred_link_share and langs_mismatch_share (owner decisions Nov 28; off
       with --no-extra). Never follower counts (extra.FORBIDDEN, checked). Same GB settings, balanced weights, 5-fold
       stratified cross-fitting (seed 0); permutation importance (AUC drop, 10 repeats, seed 0) on each held-out
       fold, averaged over folds. "Features the Reddit model does not use" = every column that is not one of the 39
       v7.1 inputs. Hit: the top-ranked of those is bs_median_reply_minutes or bs_share_replies_under_10min. Not
       testable with fewer than 5 positives or 5 controls (a fold would lack a class).
  9    AUC of (a) and (b), positives vs controls. Hit: AUC_a in 0.50..0.65 AND AUC_b in 0.58..0.75 AND AUC_b > AUC_a
       (three parts: hit all, partial some, miss none). Bootstrap: positives and controls resampled separately,
       2,000, default_rng(0), paired.
  Every result carries the caveat that unlabeled is not human (moderation labels: precision ~0.84, recall ~0.22).

Outputs (counts, rates and intervals only; no DID, handle or text): <data>/repull/out/transfer_reddit.json,
<data>/bluesky/processed/evaluate/score_transfer_<tag>.json.
"""
import argparse
import gzip
import hashlib
import importlib.util
import json
import math
import os
import pickle
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "bluesky"))
sys.path.insert(0, str(HERE))
import score_window as sw  # noqa: E402  (puts bluesky/detect first and imports its common as cm)

cm = sw.cm
from features import extra, shared  # noqa: E402


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B, SEED, ANCHOR_SEED = 2000, 0, 20261105
LABEL_LAG_DAYS = 7
MODEL_A_SHA256 = "deef01ce6b8a7de23aa896711b19396292a573705f051e2c3077c7bf208b57a4"
SKLEARN_VERSION = "1.9.1"
SHARED_B = ("items", "comments", "longest_gap_days", "interval_cv", "share_gaps_under_60s", "self_repeat",
            "ai_style_share", "threads_revisited", "top_level_share", "words_median", "words_cv", "quoted_share",
            "ai_vocab_share", "md_share", "sentence_cv", "state_media_links", "hist_age", "true_age", "log_items",
            "pw_earlier_items", "pw_link_share_change", "pw_longest_silence_before_window", "pw_median_length_ratio",
            "pw_posting_rate_ratio", "pw_short_comment_share", "pw_window_items")
SCORE_GROUP = ("pw_score_median_change", "bot_score")
SCORE_GROUP_PW_ONLY = ("pw_score_median_change",)
SUBREDDIT_GROUP = tuple(shared.MASKED_BY_SUBREDDIT)
BS_DROP = {"did", "anchor_us", "pds_host", "n_items", "n_replies", "longest_gap_days"}
LATENCY = ("bs_median_reply_minutes", "bs_share_replies_under_10min")


def repull_out():
    d = os.environ.get("SOCIALSCOPE_REPULL") or os.path.join(os.environ.get("SOCIALSCOPE_DATA", "~/socialscope_data"),
                                                            "repull")
    return Path(os.path.expanduser(d)) / "out"


_MODS = []


def repull_modules():
    """scripts/repull_run/score.py and anchors.py, unchanged, loaded under their own names."""
    if not _MODS:
        rr = REPO / "scripts" / "repull_run"
        _MODS.extend([_load("repull_score", rr / "score.py"), _load("repull_anchors", rr / "anchors.py")])
    return _MODS[0], _MODS[1]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ------------------------------------------------------------------------------------------------- statistics

def pct(xs, q):
    import numpy as np
    v = np.asarray([x for x in xs if x is not None], dtype=float)
    v = v[~np.isnan(v)]
    return None if len(v) == 0 else float(np.percentile(v, q))


def ci(xs):
    return [pct(xs, 2.5), pct(xs, 97.5)]


def auc(pos, neg):
    """Mann-Whitney AUC with ties counted half (same value as sklearn's roc_auc_score)."""
    import numpy as np
    pos, neg = np.asarray(pos, dtype=float), np.asarray(neg, dtype=float)
    if len(pos) == 0 or len(neg) == 0:
        return None
    from scipy.stats import rankdata
    r = rankdata(np.r_[pos, neg])
    return float((r[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


# ------------------------------------------------------------------------------------------------- model (a)

def load_model_a(path=None, check=True):
    path = Path(path or repull_out() / "model_repull.pkl")
    if check and sha256(path) != MODEL_A_SHA256:
        sys.exit(f"{path}: sha256 is not the frozen model (a)'s {MODEL_A_SHA256}")
    with open(path, "rb") as f:
        return pickle.load(f)


def verify_model(path=None, model_json=None):
    import sklearn
    path = Path(path or repull_out() / "model_repull.pkl")
    out = {"file": path.name, "sha256": sha256(path), "frozen_sha256": MODEL_A_SHA256,
           "sklearn_running": sklearn.__version__, "sklearn_written": SKLEARN_VERSION}
    import re
    # unpickling drops _sklearn_version from the estimator's state, so it is read from the pickle's bytes
    vers = set(re.findall(rb"_sklearn_version.{0,12}?([0-9]+\.[0-9]+\.[0-9]+)", path.read_bytes(), re.S))
    out["sklearn_in_pickle"] = vers.pop().decode() if len(vers) == 1 else sorted(v.decode() for v in vers)
    P = load_model_a(path, check=False)
    m = P["model"]
    M = json.loads(Path(model_json or REPO / "site" / "public" / "lookup" / "model.json").read_text())
    trees = [[[int(n["feature_idx"]), float(n["num_threshold"]), int(n["missing_go_to_left"]), int(n["left"]),
               int(n["right"]), float(n["value"]), int(n["is_leaf"])] for n in pred.nodes] for (pred,) in m._predictors]
    out["trees"] = len(trees)
    out["trees_equal_model_json"] = json.loads(json.dumps(trees)) == M["trees"]
    out["names_equal"] = list(P["names"]) == M["names"] and [int(j) for j in P["ok"]] == M["ok"]
    out["thresholds_equal"] = all(abs(float(P[k]) - M["thresholds"][t]) < 1e-15 for k, t in
                                  (("threshold_1pct", "1%"), ("threshold_2pct", "2%"), ("threshold_5pct", "5%")))
    out["ok"] = (out["sha256"] == MODEL_A_SHA256 and out["trees_equal_model_json"] and out["names_equal"]
                 and out["thresholds_equal"] and out["sklearn_in_pickle"] == SKLEARN_VERSION
                 and out["sklearn_running"] == SKLEARN_VERSION)
    return out


# ------------------------------------------------------------------------------------------------- Reddit: 6a, 6b

def reddit_columns(names, ok):
    full = list(ok)
    shared_b = [j for j in ok if names[j] in SHARED_B]
    assert sorted(names[j] for j in shared_b) == sorted(SHARED_B), "model (b) columns differ from the frozen list"
    assert set(names[j] for j in ok) - set(SHARED_B) == set(shared.MASKED), "SHARED_B is not inputs minus MASKED"
    return {"full": full, "shared_b": shared_b,
            "no_score": [j for j in ok if names[j] not in SCORE_GROUP],
            "no_subreddit": [j for j in ok if names[j] not in SUBREDDIT_GROUP],
            "no_score_pw_only": [j for j in ok if names[j] not in SCORE_GROUP_PW_ONLY]}


def verdict_6a(r_b, r_full):
    ratio = r_b / r_full if r_full else None
    rb, rr = round(100 * r_b), (round(100 * ratio) if ratio is not None else None)
    range_hit = 37 <= rb <= 55 and rr is not None and 60 <= rr <= 89
    direction = ratio is not None and ratio > 0.5
    return {"recall_b_pct": rb, "ratio_pct": rr, "range_hit": range_hit, "direction_hit": direction,
            "verdict": "hit" if range_hit else "partial" if direction else "miss"}


def verdict_6b(loss_score, loss_sub):
    spec = "hit" if loss_score > loss_sub else "miss"
    c1, c2 = loss_sub >= 0.08, loss_sub >= 2 * loss_score
    counter = "hit" if c1 and c2 else "partial" if (c1 or c2) else "miss"
    return {"spec": spec, "counter": counter, "counter_sub_at_least_8_points": c1,
            "counter_sub_at_least_twice_score": c2}


def reddit_score(D, boot=B, seed=SEED, folds=5, P=None, log=print):
    """6a and 6b from a features_repull-shaped dict. Returns (result, fitted) where fitted holds model (b) and the
    OOF training-control scores the Bluesky run needs."""
    import numpy as np
    SC, _ = repull_modules()
    rows = [r for r in D["rows"] if r["n_cut"] > 0]
    names, X = SC.matrix(rows, D["num"], D["pwk"])
    g = np.array([r["group"] for r in rows])
    y = (g == "train_pos") | (g == "test_pos")
    tr = np.isin(g, ["train_pos", "train_ctl"])
    ok = [j for j in range(X.shape[1]) if len(np.unique(X[tr][:, j][~np.isnan(X[tr][:, j])])) >= 2]
    cols = reddit_columns(names, ok)
    trc = np.where(g == "train_ctl")[0]
    ipos, ineg = np.where(g == "test_pos")[0], np.where(g == "test_ctl")[0]
    fit = {}
    for k, c in cols.items():
        t0 = time.time()
        oof = SC.oof_scores(X, y, tr, c, seed, folds)
        m = SC.fit_full(X, y, tr, c, seed)
        s = m.predict_proba(X[:, c])[:, 1]
        thr = {f: float(np.quantile(oof[trc], 1 - f)) for f in (0.01, 0.02, 0.05)}
        fit[k] = {"cols": c, "oof": oof, "model": m, "s": s, "thr": thr}
        log(f"  fitted {k}: {len(c)} columns, {time.time() - t0:.0f} s")
    point = {}
    for k, f in fit.items():
        t = f["thr"][0.01]
        point[k] = {"columns": len(f["cols"]), "threshold_1pct": t, "recall_1pct": float((f["s"][ipos] > t).mean()),
                    "test_fpr_1pct": float((f["s"][ineg] > t).mean()),
                    "auc": auc(f["s"][ipos], f["s"][ineg])}
    rng = np.random.default_rng(seed)
    bs = {k: [] for k in fit}
    for _ in range(boot):
        bp, bn, bt = rng.choice(ipos, len(ipos)), rng.choice(ineg, len(ineg)), rng.choice(trc, len(trc))
        for k, f in fit.items():
            bs[k].append(float((f["s"][bp] > np.quantile(f["oof"][bt], 0.99)).mean()))
    bs = {k: np.array(v) for k, v in bs.items()}
    rf = point["full"]["recall_1pct"]
    res = {"groups": {"test_pos": int(len(ipos)), "test_ctl": int(len(ineg)), "train_pos": int((g == "train_pos").sum()),
                      "train_ctl": int(len(trc))},
           "columns": {k: [names[j] for j in f["cols"]] for k, f in fit.items()},
           "point": point, "recall_1pct_ci95": {k: ci(v) for k, v in bs.items()}, "bootstrap": boot, "seed": seed}
    ratio_bs = np.where(bs["full"] > 0, bs["shared_b"] / np.where(bs["full"] > 0, bs["full"], 1), np.nan)
    res["6a"] = {"recall_full": rf, "recall_b": point["shared_b"]["recall_1pct"],
                 "ratio": point["shared_b"]["recall_1pct"] / rf if rf else None, "ratio_ci95": ci(ratio_bs),
                 **verdict_6a(point["shared_b"]["recall_1pct"], rf)}
    ls, lu = rf - point["no_score"]["recall_1pct"], rf - point["no_subreddit"]["recall_1pct"]
    d_s, d_u = bs["full"] - bs["no_score"], bs["full"] - bs["no_subreddit"]
    res["6b"] = {"loss_score": ls, "loss_score_ci95": ci(d_s), "loss_subreddit": lu, "loss_subreddit_ci95": ci(d_u),
                 "subreddit_minus_score_ci95": ci(d_u - d_s),
                 "share_resamples_score_loss_greater": float((d_s > d_u).mean()),
                 "loss_score_pw_only": rf - point["no_score_pw_only"]["recall_1pct"],
                 "loss_score_pw_only_ci95": ci(bs["full"] - bs["no_score_pw_only"]),
                 **verdict_6b(ls, lu)}
    if P is not None:   # reproduction check against the frozen model (a)
        sa = P["model"].predict_proba(X[:, P["ok"]])[:, 1]
        res["reproduction"] = {
            "ok_columns_equal": [int(j) for j in P["ok"]] == cols["full"],
            "max_abs_score_difference": float(np.max(np.abs(sa - fit["full"]["s"]))),
            "threshold_differences": {k: abs(float(P[f"threshold_{k}"]) - fit["full"]["thr"][v])
                                      for k, v in (("1pct", 0.01), ("2pct", 0.02), ("5pct", 0.05))},
            "frozen_recall_1pct": float((sa[ipos] > float(P["threshold_1pct"])).mean())}
    fitted = {"names": names, "num": D["num"], "pwk": D["pwk"], "fit": fit, "trc": trc}
    return res, fitted


def save_model_b(fitted, path):
    f = fitted["fit"]["shared_b"]
    import sklearn
    obj = {"what": "model (b): v7.1 procedure on the 26 shared columns (score_transfer.py)", "model": f["model"],
           "names": fitted["names"], "cols": f["cols"], "col_names": [fitted["names"][j] for j in f["cols"]],
           "num": fitted["num"], "pwk": fitted["pwk"],
           "threshold_1pct": f["thr"][0.01], "threshold_2pct": f["thr"][0.02], "threshold_5pct": f["thr"][0.05],
           "oof_train_ctl": f["oof"][fitted["trc"]].tolist(), "seed": SEED, "sklearn": sklearn.__version__}
    tmp = Path(str(path) + ".tmp")
    with open(tmp, "wb") as fh:
        pickle.dump(obj, fh)
    os.replace(tmp, path)
    oof_path = Path(path).with_name("transfer_oof_full.json")      # the refit full model's OOF scores on train controls
    cm.bc.atomic_json(oof_path, {"what": "refit v7.1 full model, OOF scores of the training controls (numbers only)",
                                 "oof_train_ctl": fitted["fit"]["full"]["oof"][fitted["trc"]].tolist()})
    return sha256(path)


# ------------------------------------------------------------------------------------------------- Bluesky inputs

def hid(did):
    return "acct_" + hashlib.sha256(did.encode()).hexdigest()[:10]   # internal only, never written out


def history_files(data):
    """{did: (records path, history pull time us)}."""
    out = {}
    root = Path(data) / "raw" / "histories"
    for p in root.glob("*/*.done.json") if root.is_dir() else []:
        j = cm.bc.load_json(p, {})
        stem = p.name[:-len(".done.json")]
        rec = p.with_name(stem + ".jsonl.gz")
        if isinstance(j.get("anchor_us"), int) and rec.exists() and not j.get("gone"):
            out[stem.replace("_", ":", 2)] = (rec, j["anchor_us"])
    return out


def read_records(path):
    try:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]
    except (OSError, EOFError, ValueError):
        return None


def first_label_us(con, data, cfg, cutoff_us, dids):
    labs = cfg["calibration"]["labelers"]
    out = {}
    for name in ("bluesky_mod", "skywatch"):
        L = labs[name]
        vals, pre = list(L.get("keep_vals") or []), list(L.get("keep_prefixes") or [])
        cond = " OR ".join(["val IN (SELECT unnest(?::VARCHAR[]))"] + ["starts_with(val, ?)"] * len(pre))
        for d, t in con.execute(f"""
                SELECT uri_or_did, min(epoch_us(cts)) FROM read_parquet('{cm.table(data, 'labels')}')
                WHERE src = ? AND starts_with(uri_or_did, 'did:') AND NOT coalesce(neg, false)
                  AND epoch_us(cts) < ? AND (exp IS NULL OR epoch_us(exp) > ?) AND ({cond}) GROUP BY 1""",
                                [L["did"], cutoff_us, cutoff_us, vals, *pre]).fetchall():
            if d in dids:
                out[d] = min(out.get(d, t), t)
    return out


def plc_first_us(con, data):
    return dict(con.execute(f"""SELECT did, min(epoch_us(created_at)) FROM read_parquet('{cm.table(data, 'plc_ops')}')
                                WHERE NOT nullified GROUP BY did""").fetchall())


def items_before(records, did, cut_us):
    items, _ = shared.to_items(records, hid(did))
    cut = cut_us / 1e6
    return sorted((x for x in items if shared.BSKY_LAUNCH <= x["created_utc"] <= cut), key=lambda x: x["created_utc"])


def feature_row(did, items, oldest_us, cut_us):
    import contextlib
    import io
    from socialscope import lookup_core as LC
    with contextlib.redirect_stdout(io.StringIO()):
        return LC.features(hid(did), items, oldest_us / 1e6 if oldest_us else None, anchor=cut_us / 1e6)


def reply_only(items):
    return bool(items) and sum(1 for x in items if "body" in x) / len(items) >= 0.9


def bluesky_population(data, cfg, start_us, end_us, cutoff_us, default_label_us, log=print):
    """Positives, controls and their cut times. Returns a dict of sets/maps plus counts."""
    con = cm.connect(data)
    cm.register_targets(con, cfg)
    groups = sw.in_thread_repliers(con, data, start_us, end_us)
    everyone = set().union(*groups.values())
    a, b = sw.tiers(con, data, cfg, cutoff_us)
    labeled = (a | b) & everyone
    gone = sw.inactive(con, data)
    hist = history_files(data)
    first_lab = first_label_us(con, data, cfg, cutoff_us, labeled)
    plc_first = plc_first_us(con, data)
    con.close()
    pos = sorted(d for d in labeled if d in hist)
    ctl = sorted(d for d in everyone - labeled - gone if d in hist)
    counts = {"in_thread_repliers": len(everyone), "labeled_in_thread": len(labeled),
              "tier_a_in_thread": len(everyone & a), "tier_a_in_thread_with_history": len(everyone & a & set(hist)),
              "labeled_with_history": len(pos), "unlabeled_active_with_history": len(ctl),
              "labeled_no_label_time": sum(1 for d in pos if d not in first_lab)}
    return {"pos": pos, "ctl": ctl, "tier_a": a, "hist": hist, "first_lab": first_lab, "plc_first": plc_first,
            "default_label_us": default_label_us, "counts": counts}


def bluesky_features(data, cfg, pop, log=print, cap_us=None):
    """Cut, match anchors, compute v7.1 feature rows. Returns {did: row}, cuts, reply_only flags and counts.
    cap_us (development runs only): no cut later than this, so nothing from the window is read."""
    # Records are read one account at a time, twice for controls (first/last item, then the cut), and never all held
    # at once: the first --dev run held every history in memory (~3-4 GB on the 7.8 GB server). Nov 28 2026.
    _, A = repull_modules()
    hist = pop["hist"]
    n = {"records_unreadable": 0}
    cut = {}
    G, first, last = {}, {}, {}
    for d in pop["pos"]:
        if read_records(hist[d][0]) is None:
            n["records_unreadable"] += 1
            continue
        cut[d] = min(pop["first_lab"].get(d, pop["default_label_us"]), hist[d][1])
        G[d] = {"group": "test_pos", "anchor_utc": cut[d] / 1e6}
    for d in pop["ctl"]:
        r = read_records(hist[d][0])
        if r is None:
            n["records_unreadable"] += 1
            continue
        its = items_before(r, d, hist[d][1])
        del r
        if not its:
            continue
        G[d] = {"group": "test_ctl", "anchor_utc": ""}
        f = pop["plc_first"].get(d)
        first[d] = f / 1e6 if f else its[0]["created_utc"]
        last[d] = its[-1]["created_utc"]
    matched = A.assign_control_anchors(G, first, last, seed=ANCHOR_SEED)
    n["controls_matched"] = sum(1 for v in matched.values() if v[1] == "matched")
    n["controls_fallback_last"] = sum(1 for v in matched.values() if v[1] == "fallback_last")
    for d, (t, _src) in matched.items():
        cut[d] = min(int(t * 1e6), hist[d][1])
    if cap_us is not None:
        cut = {d: min(c, cap_us) for d, c in cut.items()}
    rows, ronly = {}, {}
    n.update(no_items_before_cut=0, feature_errors=0)
    for d, c in cut.items():
        its = items_before(read_records(hist[d][0]) or [], d, c)
        if not its:
            n["no_items_before_cut"] += 1
            continue
        try:
            rows[d] = feature_row(d, its, pop["plc_first"].get(d), c)
        except Exception:                   # counted, not printed: the message could carry text
            n["feature_errors"] += 1
            continue
        ronly[d] = reply_only(its)
    n["positives_featured"] = sum(1 for d in rows if d in set(pop["pos"]))
    n["controls_featured"] = len(rows) - n["positives_featured"]
    return rows, cut, ronly, n


def score_rows(rows, P, Pb):
    """{did: (score_a, score_b)}; model (a) on masked rows."""
    import numpy as np
    SC, _ = repull_modules()
    dids = sorted(rows)
    if not dids:
        return {}
    masked = [shared.mask(dict(rows[d])) for d in dids]
    names, Xa = SC.matrix(masked, P["num"], P["pwk"])
    assert list(names) == list(P["names"])
    sa = P["model"].predict_proba(Xa[:, P["ok"]])[:, 1]
    _, Xb = SC.matrix([rows[d] for d in dids], Pb["num"], Pb["pwk"])
    sb = Pb["model"].predict_proba(Xb[:, Pb["cols"]])[:, 1]
    return {d: (float(x), float(z)) for d, x, z in zip(dids, sa, sb)}


def bsky_matrix(data, cfg, rows, cut, Pb, use_extra=True, tag="dev"):
    """Model 4b's matrix: SHARED_B columns + bs_* + extra columns. Returns (dids, column names, X)."""
    import numpy as np
    sys.path.insert(0, str(REPO / "bluesky" / "features"))
    import bsky_only
    import pyarrow.parquet as pq
    SC, _ = repull_modules()
    dids = sorted(rows)
    anchors = {d: cut[d] for d in dids}
    bsky_only.build(Path(data), cfg, anchors, out_name=f"bsky_features_transfer_{tag}", log=lambda *a: None)
    t = pq.read_table(Path(data) / "processed" / "features" / f"bsky_features_transfer_{tag}.parquet").to_pylist()
    bs = {r["did"]: r for r in t}
    ex = extra.build(data, anchors) if use_extra else {}
    names, Xs = SC.matrix([rows[d] for d in dids], Pb["num"], Pb["pwk"])
    shared_idx = [names.index(c) for c in SHARED_B]
    bs_cols = [c for c in (t[0].keys() if t else []) if c not in BS_DROP]
    ex_cols = list(extra.COLUMNS) if use_extra else []
    cols = list(SHARED_B) + ["bs_" + c for c in bs_cols] + ex_cols
    bad = [c for c in cols if extra.forbidden(c)]
    if bad:
        raise ValueError(f"follower-count columns are never modelled (owner, Nov 28 2026): {bad}")

    def num(v):
        if v is None:
            return math.nan
        if isinstance(v, bool):
            return float(v)
        try:
            return float(v)
        except (TypeError, ValueError):
            return math.nan
    X = np.array([[Xs[i, j] for j in shared_idx] + [num(bs.get(d, {}).get(c)) for c in bs_cols]
                  + [num(ex.get(d, {}).get(c)) for c in ex_cols] for i, d in enumerate(dids)], dtype=float)
    return dids, cols, X


def importance_4b(X, y, cols, seed=SEED, folds=5):
    import numpy as np
    from sklearn.inspection import permutation_importance
    from sklearn.model_selection import StratifiedKFold
    SC, _ = repull_modules()
    if y.sum() < folds or (~y).sum() < folds:
        return {"testable": False, "reason": f"fewer than {folds} positives or controls"}
    imp = np.zeros(len(cols))
    oof = np.full(len(y), np.nan)
    for a, b in StratifiedKFold(folds, shuffle=True, random_state=seed).split(X, y):
        w = np.where(y[a], (~y[a]).sum() / max(1, y[a].sum()), 1.0)
        # Fixed Nov 30 2026 (before the window ended; found on planted data): a column with no value at all in the
        # training fold made the fit fail under scikit-learn 1.9.1 ("window shape cannot be larger than input array
        # shape"), which would have left 4b unscored. Such a column cannot be split on, so it is left out of this
        # fold's fit and its importance in the fold is 0. With no such column the numbers are exactly as before.
        keep = np.where(~np.isnan(X[a]).all(axis=0))[0]
        m = SC.gb(seed).fit(X[a][:, keep], y[a], sample_weight=w)
        oof[b] = m.predict_proba(X[b][:, keep])[:, 1]
        pi = permutation_importance(m, X[b][:, keep], y[b], n_repeats=10, random_state=seed, scoring="roc_auc")
        imp[keep] += pi.importances_mean / folds
    v71 = set(SHARED_B) | set(shared.MASKED)
    new = [i for i, c in enumerate(cols) if c not in v71]
    ranked = sorted(new, key=lambda i: -imp[i])
    top = cols[ranked[0]] if ranked else None
    return {"testable": True, "features": len(cols), "new_features": len(new),
            "ranking_new": [[cols[i], float(imp[i])] for i in ranked],
            "latency_ranks": {c: (1 + [cols[i] for i in ranked].index(c)) if c in cols else None for c in LATENCY},
            "top_new_feature": top, "cv_auc": auc(oof[y], oof[~y]), "hit": top in LATENCY}


def bluesky_score(pos, ctl, scores, ronly, tier_a_ok, tier_a, Pa_thr5, oof_full_trc, boot=B, seed=SEED):
    import numpy as np
    rng = np.random.default_rng(seed)
    oof = np.asarray(oof_full_trc, dtype=float)
    P = [d for d in pos if d in scores]
    C = [d for d in ctl if d in scores]
    sa_p = np.array([scores[d][0] for d in P]); sb_p = np.array([scores[d][1] for d in P])
    sa_c = np.array([scores[d][0] for d in C]); sb_c = np.array([scores[d][1] for d in C])
    ro = np.array([ronly.get(d, False) for d in P], dtype=bool)
    out = {"positives": len(P), "controls": len(C), "reply_only_positives": int(ro.sum()),
           "other_positives": int((~ro).sum())}
    # 4a
    r1 = float((sa_p[ro] > Pa_thr5).mean()) if ro.any() else None
    r2 = float((sa_p[~ro] > Pa_thr5).mean()) if (~ro).any() else None
    a_bs = {"ro": [], "rest": [], "diff": []}
    # 9
    A9 = {"a": auc(sa_p, sa_c), "b": auc(sb_p, sb_c)}
    n9 = {"a": [], "b": [], "diff": []}
    ip, ic = np.arange(len(P)), np.arange(len(C))
    iro, irest = np.where(ro)[0], np.where(~ro)[0]
    for _ in range(boot):
        t = np.quantile(oof[rng.choice(len(oof), len(oof))], 0.95) if len(oof) else Pa_thr5
        x = float((sa_p[rng.choice(iro, len(iro))] > t).mean()) if len(iro) else None
        z = float((sa_p[rng.choice(irest, len(irest))] > t).mean()) if len(irest) else None
        a_bs["ro"].append(x); a_bs["rest"].append(z)
        a_bs["diff"].append(z - x if x is not None and z is not None else None)
        if len(ip) and len(ic):
            bp, bc = rng.choice(ip, len(ip)), rng.choice(ic, len(ic))
            ua, ub = auc(sa_p[bp], sa_c[bc]), auc(sb_p[bp], sb_c[bc])
            n9["a"].append(ua); n9["b"].append(ub); n9["diff"].append(ub - ua)
    diff = (r2 - r1) if r1 is not None and r2 is not None else None
    out["4a"] = {"recall_5pct_reply_only": r1, "recall_5pct_rest": r2, "rest_minus_reply_only": diff,
                 "ci95": {k: ci(v) for k, v in a_bs.items()}, "line_5pct": Pa_thr5,
                 "verdict": None if diff is None else "hit" if diff >= 0.10 else "partial" if diff > 0 else "miss"}
    parts = None
    if A9["a"] is not None and A9["b"] is not None:
        parts = {"a_in_0.50_0.65": 0.50 <= A9["a"] <= 0.65, "b_in_0.58_0.75": 0.58 <= A9["b"] <= 0.75,
                 "b_above_a": A9["b"] > A9["a"]}
    out["9"] = {"auc_a": A9["a"], "auc_b": A9["b"], "ci95": {k: ci(v) for k, v in n9.items()}, "parts": parts,
                "verdict": None if parts is None else "hit" if all(parts.values()) else
                "partial" if any(parts.values()) else "miss"}
    if tier_a_ok:
        PA = [i for i, d in enumerate(P) if d in tier_a]
        out["tier_a_only"] = {"positives": len(PA), "auc_a": auc(sa_p[PA], sa_c), "auc_b": auc(sb_p[PA], sb_c),
                              "recall_5pct_a": float((sa_p[PA] > Pa_thr5).mean()) if PA else None}
    else:
        out["tier_a_only"] = "not reported: fewer than 30 in-thread Tier A accounts with a history"
    return out


# ------------------------------------------------------------------------------------------------- driver

def window_cutoff_us(cfg):
    return cm.day_us(cfg["window"]["end"]) + LABEL_LAG_DAYS * cm.DAY_US


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    for m in ("verify-model", "reddit", "dev", "window"):
        g.add_argument("--" + m, action="store_true")
    ap.add_argument("--config", default=str(cm.bc.CONFIG))
    ap.add_argument("--boot", type=int, default=B)
    ap.add_argument("--no-extra", action="store_true", help="4b without the Nov 28 owner-decision features")
    a = ap.parse_args()
    out_dir = repull_out()
    if a.verify_model:
        r = verify_model()
        print(json.dumps(r, indent=1))
        sys.exit(0 if r["ok"] else 1)
    if a.reddit:
        v = verify_model()
        if not v["ok"]:
            sys.exit("model (a) failed verification: " + json.dumps(v))
        P = load_model_a()
        with open(out_dir / "features_repull.pkl", "rb") as f:
            D = pickle.load(f)
        t0 = time.time()
        res, fitted = reddit_score(D, boot=a.boot, P=P)
        res["model_b_sha256"] = save_model_b(fitted, out_dir / "model_shared_b.pkl")
        res["features_repull_sha256"] = sha256(out_dir / "features_repull.pkl")
        res["model_a"] = v
        res["run"], res["seconds"] = cm.bc.now_iso(), round(time.time() - t0, 1)
        cm.bc.atomic_json(out_dir / "transfer_reddit.json", res)
        print(json.dumps({k: res[k] for k in ("point", "recall_1pct_ci95", "6a", "6b", "reproduction",
                                             "model_b_sha256")}, indent=1, default=str))
        return
    cfg = cm.bc.load_config(a.config)
    data = cm.bc.data_dir()
    ws, we = cm.day_us(cfg["window"]["start"]), cm.day_us(cfg["window"]["end"])
    now = int(time.time() * 1e6)
    if a.window:
        cutoff = window_cutoff_us(cfg)
        if now < cutoff:
            sys.exit("labels are scored as they stand 7 days after the window ends; too early to run --window")
        tag, start, end, default_lab = "window", ws, we, ws
    else:
        tag, start, end, cutoff, default_lab = "dev", cm.day_us("2026-11-19"), ws, now, cm.day_us("2026-11-19")
    try:
        with open(out_dir / "model_shared_b.pkl", "rb") as f:
            Pb = pickle.load(f)
        oof_full = cm.bc.load_json(out_dir / "transfer_oof_full.json", {})["oof_train_ctl"]
    except (FileNotFoundError, KeyError):
        sys.exit("model (b) is missing: run score_transfer.py --reddit first")
    P = load_model_a()
    t0 = time.time()
    pop = bluesky_population(data, cfg, start, end, cutoff, default_lab)
    rows, cut, ronly, n = bluesky_features(data, cfg, pop, cap_us=None if a.window else ws - 1)
    scores = score_rows(rows, P, Pb)
    tier_a_ok = pop["counts"]["tier_a_in_thread_with_history"] >= 30
    pos = [d for d in pop["pos"] if d in rows]
    ctl = [d for d in pop["ctl"] if d in rows]
    out = {"counts": {**pop["counts"], **n}, "tier_a_testable": tier_a_ok}
    dids, cols, X = bsky_matrix(data, cfg, {d: rows[d] for d in pos + ctl}, cut, Pb, use_extra=not a.no_extra, tag=tag)
    if a.window:
        import numpy as np
        out.update(bluesky_score(pos, ctl, scores, ronly, tier_a_ok, pop["tier_a"], float(P["threshold_5pct"]),
                                 oof_full, boot=a.boot))
        y = np.array([d in set(pos) for d in dids], dtype=bool)
        out["4b"] = importance_4b(X, y, cols)
    else:   # development days: plumbing counts only; scores are checked to be numbers and thrown away
        out["counts"]["scores_valid"] = sum(1 for x, z in scores.values() if 0 <= x <= 1 and 0 <= z <= 1)
        out["counts"]["reply_only_positives"] = sum(1 for d in pos if ronly.get(d))
        out["counts"]["matrix_4b_columns"] = len(cols)
        out["counts"]["matrix_4b_rows"] = len(dids)
        out["counts"]["extra_filled"] = {c: int(sum(1 for i in range(len(dids)) if X[i, cols.index(c)] == X[i, cols.index(c)]))
                                         for c in extra.COLUMNS if c in cols}
        out["note"] = "development days, plumbing only: no recall, AUC, importance or prediction is computed for output"
        del scores
    out["run"], out["seconds"] = cm.bc.now_iso(), round(time.time() - t0, 1)
    cm.bc.atomic_json(data / "processed" / "evaluate" / f"score_transfer_{tag}.json", out)
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
