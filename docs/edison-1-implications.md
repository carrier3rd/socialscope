# Edison 1: what a success in July would mean (written before the run)

Written Dec 6 2026, before any July comment was read, so that the reading of the result is fixed before the
result exists. The predictions themselves are in `docs/edison-1-predictions.md`; this file is plain-language
interpretation and is not scored.

## What is being tested, in one paragraph
Three ways of spotting accounts that act together were built on a few weeks of August and September 2026 data from
18 subreddits. Each was tuned by planting fake coordinated groups into real comments and checking that the test
finds the fakes without flagging real people. July 2026 is a month none of the tests has seen. The tests run on it
once, unchanged. "Success" means the predictions hold: the planted groups are still found, and few or no real
accounts are flagged.

The three tests:
- **Posting at the same moment** (ST-13): accounts whose comments land in the same second, or within 10 seconds,
  far more often than chance.
- **Posting by the clock** (ST-01): accounts whose comments fall on the same seconds of the minute or the same
  minutes of the hour, like a scheduler.
- **Replying together** (ST-02): groups that keep replying to the same comments within 10 minutes of each other,
  in more than one subreddit. Plus a check of whether a group keeps office hours.

## If July is a success, what we can say
1. **The tests do not cry wolf on fresh data.** On a month they never saw, across tens of thousands of real
   accounts, they flag almost nobody. This is the most solid thing a success shows, because it is about real
   accounts, not planted ones. It means a future flag is worth a person's time.
2. **The tests still find what they were built to find.** Tightly timed groups of 10 to 30 accounts, planted into
   July, are caught at about the same rate as in development. So the tests were not just fitted to quirks of
   August and September.
3. **The way of building tests works.** Plant fakes, set the cut-off from shuffled copies of the data rather than
   by hand, write the predictions down, then run once on an unseen month. If three tests survive that, the same
   pipeline can be trusted for the next tests in the ledger, and each new test becomes cheaper to check.
4. **Office hours can tell a paid-style group from an ordinary one, at group level.** A planted group that works
   weekday office hours in one time zone stands apart from every random group of real accounts, while planted
   groups with ordinary timing do not. That gives the last step of the program (sorting groups into bot, paid,
   human or unclear) its first working signal. It is a signal about groups; it does not work on single accounts.

## What a success would NOT show
- **Not that real coordinated groups look like our planted ones.** The fakes are our own guess at how an operation
  behaves. Finding our own fakes proves the tool works on that guess, nothing more.
- **Not that these subreddits are clean.** Few flags means few groups of the kinds these tests can see: tightly
  timed, busy, and (for replies) active in more than one subreddit. A slow, careful, or single-subreddit operation
  would pass unseen. The predictions file lists these blind spots.
- **Not anything about Reddit as a whole.** Eighteen political and streamer subreddits are not the site.
- **Not a finding about any account.** If July does flag a real group, that is a lead for a private look by a
  person. It is not a result, is not published, and names nobody.

## What a success would let us do next
1. **Go sitewide.** Rebuild the three tests to run on a full month of all Reddit comments, re-tuned on a sitewide
   development week, with its own predictions file. This is the step that could actually find something, because
   it stops looking only where we already look.
2. **Check against real cases instead of planted ones.** Run the tests on groups others have already confirmed:
   accounts Bot Bouncer banned, the troll-farm accounts Reddit named in 2018, the brigades documented by Kumar and
   colleagues. A test that finds planted fakes and real confirmed cases is worth far more than one that finds only
   fakes. This is the piece that answers "do real operations look like this".
3. **Use two clues, not one.** The program's rule is that one clue is a coincidence and two independent clues on
   the same accounts are a lead. With three tests that hold, real flags from different tests can be crossed, and
   only the overlap goes forward to account-level review.
4. **Feed the existing routes.** Leads that survive a person's review can go to Bot Bouncer as submissions (the
   owner submits; nothing is posted by Claude), under the publishing rules already in force.
5. **Add the next tests through the same pipeline:** dormant-then-active accounts, shared talking points, pile-ons.

## If July is only a partial success
Each test stands or falls on its own lines. A test whose false-alarm line misses (too many real accounts flagged)
is not used until it is rebuilt and passes a new unseen month. A test that finds no cut-off, or loses the planted
groups, is treated the same way. A miss is recorded in the results file as a miss, and the ledger keeps the row.
What July cannot do is rescue a test after the fact: any fix means a new predictions file and another fresh month.

## The honest size of this
A full success would be a working, checked toolkit and a method, not a discovery. Its value is that the next
claim made with these tools ("this group of accounts acts together") would rest on tests with a known,
pre-registered false-alarm record, rather than on a pattern that merely looked suspicious.
