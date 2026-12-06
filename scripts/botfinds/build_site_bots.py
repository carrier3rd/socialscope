"""Public list of bots socialscope found and Bot Bouncer then banned (Path 1, build step 3). Written Nov 11, 2026.

Called by ops/publish_socialscope_site.sh on every rebuild (ops/publish_site.sh until the Nov 19 2026 split). Writes <out>/botfinds.json. The file is always written, with an empty
list when nothing qualifies, so a listing Bot Bouncer reverses comes off the site at the next rebuild. The site's
Bots tab stays hidden while the list is empty.

An account is listed only if all of these hold (CLAUDE.md rule 5):
  - tracker.csv status is "banned" and the row has a Bot Bouncer listing link;
  - bb_checked_utc (written by weekly_check.py) is no more than 7 days old, or, while a forward-test lock on
    everyone's Bot Bouncer listings is in force (scripts/weekly_botcheck/wbc.py), it is no older than 7 days before
    the first such window began. weekly_check.py cannot recheck during a lock and never moves the date then, so the
    site shows the true last check and says rechecks are paused (owner's choice, Nov 30 2026);
  - we submitted it (it came through the two-reviewer process), so "found by socialscope" is true.
What is shown: the username, the Bot Bouncer listing link (the label is Bot Bouncer's, not ours), the dates, which
detector signals fired, and up to 10 bot-period posts. Posts appear only when the evidence file shows a takeover
break (posts from the break on) or the account has no earlier history at all. An account whose earlier history may
have been a real person's shows signals only. Contact handles inside posts are masked, so the site doesn't pass on
the spam, and so are other users' u/names.

Usage: python3 -I scripts/botfinds/build_site_bots.py --out <site data dir>
"""
import argparse, csv, json, os, re, sys
from datetime import datetime, timedelta, timezone

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, "scripts", "weekly_botcheck"))
import wbc  # noqa: E402

BF = os.path.expanduser("~/socialscope_data/botfinds")
MAX_POSTS = 10
POST_RE = re.compile(r"^- (\d{4}-\d\d-\d\d \d\d:\d\d UTC) · r/(\S+) · (post|comment): (.*)$")
HANDLE_RE = re.compile(r"(?i)(\b(?:t[e3]l[e3]?g?r?a?m|tg|tele|snap(?:chat)?|sn[a-z]*ch?at|lnst[a-z]*|insta(?:gram)?|kik|"
                       r"whats?app|discord|session|wickr)\b\s*[:@\-]?\s*)(@?[\w.\-]{2,})")
AT_RE = re.compile(r"(?<![\w/])@[\w.\-]{2,}")
UNAME_RE = re.compile(r"(?i)\b(/?u/)([\w\-]{3,})")
LINK_RE = re.compile(r"(?i)\b(?:https?://|www\.)\S+|\b(?:t\.me|wa\.me|onlyfans\.com|fans\.ly)/\S*")


def read(path):
    return {r["account"]: r for r in csv.DictReader(open(path, encoding="utf-8"))} if os.path.exists(path) else {}


def mask(t, own):
    t = LINK_RE.sub("[link]", t)
    t = HANDLE_RE.sub(lambda m: m.group(1) + "[handle]", t)
    t = AT_RE.sub("@[handle]", t)
    return UNAME_RE.sub(lambda m: m.group(0) if m.group(2).lower() == own.lower() else m.group(1) + "[user]", t)


def posts_from_packet(path, own):
    """Bot-period posts from the evidence file, only when it shows a takeover break or no earlier history."""
    try:
        txt = open(path, encoding="utf-8").read()
    except OSError:
        return [], "no evidence file"
    takeover = "**Takeover break:** yes" in txt
    earlier = "## Earlier history" in txt
    if not takeover and earlier:
        return [], "earlier history may be a real person's; posts not shown"
    out = []
    for line in txt.splitlines():
        m = POST_RE.match(line)
        if m:
            out.append({"time": m.group(1), "sub": m.group(2), "kind": m.group(3), "text": mask(m.group(4), own)})
        if len(out) >= MAX_POSTS:
            break
    return out, ("posts from the takeover break on" if takeover else "account has no earlier history")


def oldest_ok(now, guard):
    """Oldest last-check time a ban may have and still be shown. Normally 7 days ago. While a lock on everyone's
    listings whose window has begun is still closed, 7 days before the earliest window of that kind began."""
    cut = now - timedelta(days=7)
    held = [l for l in guard.closed("all") if guard.now >= l.t0]
    if held:
        first = min(l.t0 for l in wbc.LOCKS if l.scope == "all" and l.t0 <= guard.now)
        cut = min(cut, datetime.fromtimestamp(first, timezone.utc) - timedelta(days=7))
    return cut, bool(held)


def main(argv=None, guard=None, bf=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    guard = guard or wbc.Guard(repo=REPO)
    bf = bf or BF
    now = datetime.fromtimestamp(guard.now, timezone.utc)
    cut, paused = oldest_ok(now, guard)
    track, cand = read(os.path.join(bf, "tracker.csv")), read(os.path.join(bf, "candidates_private.csv"))
    bots, stale = [], 0
    for k, t in track.items():
        if t.get("status") != "banned" or not t.get("bb_link", "").startswith("https://www.reddit.com/r/BotBouncer/"):
            continue
        try:
            checked = datetime.strptime(t["bb_checked_utc"], "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
        except (KeyError, ValueError):
            stale += 1
            continue
        if checked < cut:
            stale += 1
            continue
        name = t["username"]
        c = cand.get(k, {})
        signals = [s for s, on in (("contact-handle or solicitation posts", c.get("sh") == "1"),
                                   ("normal history that turned to NSFW or solicitation posting", c.get("sb") == "1"),
                                   ("takeover break: new subreddits after a long ordinary history", c.get("takeover") == "1")) if on]
        posts, why = posts_from_packet(os.path.join(bf, c.get("packet", f"packets/{k}.md")), name)
        bots.append({"name": name, "profile": f"https://www.reddit.com/user/{name}", "listing": t["bb_link"],
                     "submitted": (t.get("submitted_utc") or "")[:10], "banned_since": t.get("banned_since", ""),
                     "checked": t["bb_checked_utc"][:10], "score": round(float(c["score"]), 2) if c.get("score") else None,
                     "signals": signals, "posts": posts, "posts_note": why})
    bots.sort(key=lambda b: b["banned_since"], reverse=True)
    out = {"updated": now.strftime("%Y-%m-%d %H:%M UTC"), "dispute": "https://github.com/carrier3rd/socialscope/issues", "bots": bots,
           "rechecks_paused": paused}
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "botfinds.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    print(f"botfinds.json: {len(bots)} listed; {stale} banned but last rechecked before {cut:%Y-%m-%d} (left off)"
          + ("; weekly rechecks paused by a forward-test lock" if paused else ""))


if __name__ == "__main__":
    main()
