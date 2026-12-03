"""Wave attribution: name groups, version 3 (owner decisions Dec 3 2026; design 9.6 "Name groups, version 2" and
"Name check by a language model").

Version 1 (wave_constants.NAME_GROUP_ORDER) called a thread "target" when its post carried ANY form of a target's
name, the bare search token included. A seeded sample of 30 untraced "target" waves from September 2026 showed
about 28 were about something else: "Dave" (Dave Filoni, Crazy Dave), "destiny" (the game), "Hasan" (Mehdi Hasan).
Version 2 mirrors the precision tiers of design 6.2 as far as the stored token bits allow:

  target / placebo   the post carries an UNAMBIGUOUS form of a name: a glued handle, misspelling or dodge spelling
                     (the "invisible" bit), another word for the same person ("other": surname, community name,
                     brand), or the bare token of a name whose token is distinctive (not in AMBIGUOUS_BARE); or it
                     carries the bare tokens of both first primary targets together (tier B of 6.2)
  bare name only     the only form present is the bare token of a name in AMBIGUOUS_BARE: a common word or first name
  wrong-person       as before: every bare mention is an excluded one
  no listed name     as before

Only the report's grouping changes: labels, wave detection and the search label (which is about the literal token,
so the bare token is the right thing there) are untouched.

Version 3 = version 2, plus the name check: a "bare name only" thread that the fixed-prompt name check assigns to
a listed person joins that person's group (target or placebo). "none" and "unsure" stay where they were, and no
thread ever leaves the target or placebo group because of the check. The answers are used because the owner's
blind read of a seeded sample of 40 agreed with the model on 38 (95%; the rule was at least 90%). The answers for
a month are a file in the work folder, pinned here by hash; a month with no entry runs as version 2. Kept apart from wave_constants.py so that the stage
tables and the adopted cluster table, which are stamped with that module's hash, stay valid. Hash pinned in
name_groups_lock.py."""
VERSION = 3
DECIDED_ON = "2026-12-03"
# names whose bare search token is an ordinary word or first name (the name -> its token: hasan, destiny, ethan,
# profdave -> "dave", hutch, ludwig)
AMBIGUOUS_BARE = ("hasan", "destiny", "ethan", "profdave", "hutch", "ludwig")
TIER_B_PAIR = ("hasan", "destiny")          # both bare tokens in one post: on-topic (design 6.2 tier B)
ORDER = ("target", "placebo", "bare name only", "wrong-person", "no listed name")
# the name check (design 9.6): prompt scripts/kwstudy/waves/name_check_prompt.md, version 1
NAME_CHECK_PROMPT_SHA256 = "b9073306c2df44081681fabebc6db4f269a5e74666296fc51a25ddc722876ecd"
NAME_CHECK_FILE = "name_check_{month}.jsonl"   # in the work folder; one {"id", "about", "why"} per line, LF
NAME_CHECK_SHA256 = {"2026-09": "81ecc9847c2a76e47e6c4b3d4cace387120b3ecb9ad9aebb36da1ea4aaeb765f"}
OWNER_CHECK = {"sample": 40, "agreed": 38, "needed_share": 0.90, "seed": 20261204, "date": "2026-12-03"}
