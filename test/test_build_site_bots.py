"""build_site_bots.py: which banned rows are shown, normally and while a forward-test lock pauses rechecks (synthetic data)."""
import csv, json, os, sys
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("SOCIALSCOPE_SALT", "unit-test-salt")   # a throwaway salt; the project salt is never read
os.environ.setdefault("SOCIALSCOPE_REPO", ROOT)
for d in ("scripts", os.path.join("scripts", "weekly_botcheck"), os.path.join("scripts", "botfinds")):
    sys.path.insert(0, os.path.join(ROOT, d))
import build_site_bots as bsb  # noqa: E402
import wbc  # noqa: E402

COLS = ["account", "username", "status", "bb_link", "bb_checked_utc", "submitted_utc", "banned_since"]


def t(s):
    return datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()


def run(tmp_path, now, committed, checks):
    bf = tmp_path / "bf"
    bf.mkdir(exist_ok=True)
    with open(bf / "tracker.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS)
        w.writeheader()
        for i, c in enumerate(checks):
            w.writerow({"account": f"a{i}", "username": f"synthetic_user_{i}", "status": "banned",
                        "bb_link": f"https://www.reddit.com/r/BotBouncer/comments/x{i}/", "bb_checked_utc": c,
                        "submitted_utc": "2026-11-01", "banned_since": "2026-11-05"})
    g = wbc.Guard(repo=str(tmp_path), now=t(now), committed=lambda rel: rel in committed)
    out = tmp_path / "out"
    bsb.main(["--out", str(out)], guard=g, bf=str(bf))
    d = json.load(open(out / "botfinds.json", encoding="utf-8"))
    return sorted(b["name"] for b in d["bots"]), d["rechecks_paused"]


def test_no_lock_uses_7_days(tmp_path):
    names, paused = run(tmp_path, "2027-03-10", {"docs/forward-test-results.md", "docs/forward-test-2-results.md"},
                        ["2027-03-08 06:40", "2027-02-20 06:40"])
    assert names == ["synthetic_user_0"] and paused is False


def test_december_lock_keeps_bans_checked_before_it(tmp_path):
    # test 1 scored Dec 1; test 2's lock holds. Last real check Nov 23 (Nov 30's run was itself locked).
    names, paused = run(tmp_path, "2026-12-20", {"docs/forward-test-results.md"},
                        ["2026-11-23 11:40", "2026-10-20 11:40"])
    assert names == ["synthetic_user_0"] and paused is True


def test_lock_opens_back_to_7_days(tmp_path):
    names, paused = run(tmp_path, "2027-01-12", {"docs/forward-test-results.md", "docs/forward-test-2-results.md"},
                        ["2026-11-23 11:40", "2027-01-11 11:40"])
    assert names == ["synthetic_user_1"] and paused is False


def test_lock_date_passed_but_results_not_committed_still_paused(tmp_path):
    names, paused = run(tmp_path, "2027-01-05", {"docs/forward-test-results.md"}, ["2026-11-23 11:40"])
    assert names == ["synthetic_user_0"] and paused is True
