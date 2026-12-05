"""Streamer keyword matcher for the context-mismatch feasibility pass (dev week Nov 10-16 2026 only).

Tiers (owner, Nov 30), assigned per text, highest wins:
  A  unambiguous term: hasan piker, hasanabi / hasan abi, piker, r/Hasan_Piker, steven bonnell, bonnell, destiny.gg, dgg
  B  both bare names (a Hasan-name and "destiny") in the same text
  C  one bare name + a streamer-context word in the same text (twitch, kick, stream, chat, debate, kaya, lawsuit, ...),
     OR one bare name in a reply whose parent or post title/body is tier A or B
  D  one bare name otherwise
  X  (not a hit) bare names removed by the exclusion rules: other Hasans (Minhaj, Nasrallah, Ali, ...), generic
     "destiny" (our/manifest/... destiny, destiny of the ...), Destiny 2 / Destiny's Child, video-game context.
     Counted separately so the exclusions' effect is visible.
Quoted lines (">") are removed by own_text() before matching replies, so quoting the parent does not count.
"""
import re

QUOTE_LINE = re.compile(r"^\s*(>|&gt;).*$", re.M)

STRONG = [
    ("hasan", re.compile(r"\bhasan[\s_-]*abi\b|\bhasan[\s_]*piker\b|\bpiker\b|\bhasanabi\w*", re.I)),
    ("destiny", re.compile(r"\bdgg\b|\bdestiny\.gg\b|\bdestiny\s*gg\b|\bbonnell?\b", re.I)),
]
OTHER_HASAN = re.compile(r"^\W{0,2}(minhaj|nasrallah|rouhani|ali\b|al[- ]|ibn\b|diab|sheikh|mohamed|muhammad|akbar|"
                         r"abdullah|yusuf|sabbah|fayyad|fardan|wardak|kodmani|ershad|mahmud|mahmoud|rowhani)", re.I)
BARE_HASAN = re.compile(r"\bhas+an\b", re.I)          # hasan and the common misspelling hassan
# v2 (after the dev-week hand check): other people named Hasan/Hassan by a preceding word (Mehdi Hasan, Sen. Maggie Hassan, MK ...)
OTHER_HASAN_BEFORE = re.compile(r"\b(mehdi|maggie|sen\.?|senator|mk|minister|imam|sheikh|president|gov\.?|governor)\s+$", re.I)
BARE_DESTINY = re.compile(r"\bdestiny\b", re.I)
DESTINY_GENERIC_BEFORE = re.compile(r"(\b(my|our|your|his|her|their|its|own|whose|manifest|date with|shared|common|national|"
                                    r"historic|historical|future|divine|ultimate|true|final|collective|economic|political)\s+)$", re.I)
DESTINY_GENERIC_AFTER = re.compile(r"^(\s*(2|ii|1\b|child|'s child|’s child|the game|of (the|a|our|their|this|his|her|mankind|humanity|"
                                   r"nations?|people|the world)\b|raid|strike|guardian|bungie|grimoire|exotic|crucible|vanguard))", re.I)
DESTINY_GAME = re.compile(r"\b(bungie|destiny ?2|guardians?|raids?|exotics?|crucible|lightfall|final shape|vault of glass|"
                          r"warlock|titan|hunter class|xur)\b", re.I)
CONTEXT = re.compile(r"\b(twitch|kick|streams?|streamers?|streaming|streamed|livestream\w*|stream chat|chat|chatters?|"
                     r"debat\w*|kaya|lawsuits?|sued|suing|vods?|clips?|viewers?|audience|orbiters?|youtube\w*|podcast\w*|"
                     r"content creators?|e-?celeb\w*|lsf|subreddit|melina|pxie|lav|frenchie|dog ?collar|shock ?collar)\b", re.I)


def own_text(body):
    return QUOTE_LINE.sub(" ", body or "")


def scan(text):
    """dict(strong=[(who, term)], bare={'hasan': n, 'destiny': n}, excluded={'hasan': n, 'destiny': n}, context=bool)."""
    t = text or ""
    strong, spans = [], []
    for who, rx in STRONG:
        for m in rx.finditer(t):
            strong.append((who, m.group(0).lower())); spans.append(m.span())
    inside = lambda s: any(a <= s[0] < b for a, b in spans)
    bare = {"hasan": 0, "destiny": 0}; excl = {"hasan": 0, "destiny": 0}
    for m in BARE_HASAN.finditer(t):
        if inside(m.span()):
            continue
        if OTHER_HASAN.match(t[m.end():m.end() + 25]) or OTHER_HASAN_BEFORE.search(t[max(0, m.start() - 20):m.start()]):
            excl["hasan"] += 1
        else:
            bare["hasan"] += 1
    game = bool(DESTINY_GAME.search(t))
    streamerish = bool(re.search(r"\b(hasan|dgg|bonnell|steven|stream\w*|debat\w*)\b", t, re.I))
    for m in BARE_DESTINY.finditer(t):
        if inside(m.span()):
            continue
        before = t[max(0, m.start() - 40):m.start()]; after = t[m.end():m.end() + 25]
        if DESTINY_GENERIC_BEFORE.search(before) or DESTINY_GENERIC_AFTER.match(after) or (game and not streamerish):
            excl["destiny"] += 1
        else:
            bare["destiny"] += 1
    return dict(strong=strong, bare=bare, excluded=excl, context=bool(CONTEXT.search(t)))


def tier(s, context_tier=None):
    """Tier of a scanned text: 'A'/'B'/'C'/'D', 'X' (only excluded bare names) or '' (nothing).
    context_tier = tier of the parent or post title/body (for rule C)."""
    if s["strong"]:
        return "A"
    if s["bare"]["hasan"] and s["bare"]["destiny"]:
        return "B"
    if s["bare"]["hasan"] or s["bare"]["destiny"]:
        if s["context"] or context_tier in ("A", "B"):
            return "C"
        return "D"
    if s["excluded"]["hasan"] or s["excluded"]["destiny"]:
        return "X"
    return ""


def streamers(s):
    w = {who for who, _ in s["strong"]} | {k for k, v in s["bare"].items() if v}
    return sorted(w)


def is_hit(t):
    return t in ("A", "B", "C", "D")


NAME_MASK = re.compile(r"\bhasan[\s_-]*abi\w*|\bhasan[\s_]*piker\b|\bhasanabi\w*|\bpiker\b|\bhas+an\b|\bdestiny\.gg\b|"
                       r"\bdgg\b|\bsteven\s+bonnell?\b|\bbonnell?\b|\bdestiny\b", re.I)


def mask(text):
    """Replace streamer names with a neutral token so shared names do not inflate reply-parent similarity."""
    return NAME_MASK.sub("someone", text or "")


if __name__ == "__main__":
    tests = [("Hasan is a grifter", None), ("Hasan Minhaj did a bit", None), ("manifest destiny lol", None),
             ("Destiny 2 raid tonight", None), ("Destiny debated him", None), ("our destiny is in our hands", None),
             ("watch hasanabi", None), ("r/Hasan_Piker moment", None), ("DGG is mad", None), ("Steven Bonnell said", None),
             ("Hassan Nasrallah was killed", None), ("Hasan and Destiny are both bad", None), ("Destiny is right", "A"),
             ("Destiny is right", None), ("I play Destiny with my guardian friends", None), ("> Destiny said x\nno he didn't", None)]
    for s, ct in tests:
        sc = scan(own_text(s)); print(repr(s), ct, "->", tier(sc, ct), streamers(sc))
