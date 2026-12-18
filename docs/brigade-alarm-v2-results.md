# Brigade alarm v2: results for the Nov 3-9 2026 week (scored Dec 17 2026)

Predictions: `brigade-alarm-v2-predictions.md` (Nov 5 2026). Addenda: `brigade-alarm-v2-addendum-2026-11-30.md`
(the score of record is v2 as registered) and `brigade-alarm-v2-addendum-2026-12-17.md` (baseline week oct13 dropped
because it lies in the sealed reserve; run inputs fixed before the test week was opened). Unit: comments (authors
hashed), 18 tracked subs, hours in UTC.

**Score: 4 hit, 1 miss, 1 not scored (prediction 6 needs a blind human read).**

## The run

- Code: public main `73e1570` (`scripts/brigade_alarm/`, defaults = v2 as registered). `load_bb.py` was fixed in that
  commit before any alarm output existed: it failed on Windows because it deleted each zip while it was still open.
  The fix only closes the file; nothing about the rule changed.
- Test week nov03 (Nov 3-9, US Eastern). Baseline aug18, sep08, sep22, oct20 (5 subs), oct27; aug25 excluded; oct13
  not used (sealed reserve). The brigade v2 test-week lock was opened by the owner in commit `25af48f`.
- Original pull zips only (no gap-fill side files). Run-only salt, deleted after compacting.
- Ban list: 631,230 accounts from r/BotBouncer posts flaired "banned", Jul 1 to Nov 23 2026.
- Leave-one-week-out false-alarm rate of the v2 rule on the five baseline weeks: 22 of 12,797 sub-hours (0.17%,
  1.72x the nominal 0.1%).

## The 8 v2 alarms

| Sub | Hour (UTC) | Outsider accounts | Expected | NB cut | Top thread's share of outsiders | Top home sub | Bot Bouncer |
|---|---|---|---|---|---|---|---|
| Asmongold | Nov 5 12:00 | 6 | 1.1 | 5 | 0.33 | LivestreamFail (0.67) | 0 |
| PoliticalCompassMemes | Nov 7 18:00 | 13 | 4.1 | 12 | 0.58 | Destiny (0.48) | 0 |
| atrioc | Nov 7 23:00 | 18 | 4.5 | 12 | 0.91 | Destiny (0.67) | 0 |
| thebulwark | Nov 7 18:00 | 17 | 6.6 | 16 | 0.35 | Destiny (0.70) | 0 |
| thebulwark | Nov 8 21:00 | 14 | 5.2 | 13 | 0.70 | thedavidpakmanshow (0.30) | 0 |
| neoliberal | Nov 8 14:00 | 6 | 0.6 | 4 | 0.43 | Destiny (0.57) | 0 |
| neoliberal | Nov 8 22:00 | 5 | 0.6 | 4 | 0.29 | Destiny (0.57) | 0 |
| neoliberal | Nov 9 15:00 | 10 | 2.0 | 9 | 0.55 | Destiny (0.73) | 0 |

Argument flags (comment spike, 3 or fewer outsider accounts, not alarms): 5 (Conservative x3, dsa, thebulwark).

## Predictions

1. **Count, 2-8 alarms. HIT.** 8, at the top edge of the range.
2. **Threads, one thread carries over half of the outsider accounts in at least half of the alarms. HIT.** 4 of 8
   (PoliticalCompassMemes 0.58, atrioc 0.91, thebulwark Nov 8 0.70, neoliberal Nov 9 0.55), exactly half. For
   comparison, normal hours with at least 5 outsider accounts: 29% over half (1,197 hours).
3. **Source, Destiny the top home sub in at least half. HIT.** 6 of 8.
4. **Arguments vs brigades, argument flags outnumber alarms at least 3 to 1. MISS.** 5 argument flags against 8
   alarms (0.6 to 1; 24 needed).
5. **People, Bot Bouncer-listed share no larger in alarm hours than normal hours. HIT.** Alarm hours 0 of 89 outsider
   accounts (0%); normal hours 11 of 5,207 (0.21%). With 89 accounts the test has little power: at the normal rate
   the expected count in alarm hours is about 0.2.
6. **Real brigades (blind read of alarm threads against random busy-hour threads). NOT SCORED.** Needs a person to do
   the blind read; it stays open until then and is not counted as a hit or a miss.

## Caveats

- **The pulls are incomplete.** The autumn gap-fill (Dec 11-17 2026) re-listed the Nov 3-9 comment pulls and found
  45,963 comments missing from the original 413,332 (11.1%; per sub from 5.1% ukraine to 29.1% IsraelPalestine;
  neoliberal 14.7%). The run used the originals, as fixed beforehand. The baseline weeks aug18 to sep22 were never
  re-listed, so their loss is unknown; oct27 lost 2.6% (10,870 of 416,389). If the losses fall more in busy hours,
  alarms could be undercounted. Not checked.
- **Baseline differs from the registration** (oct13 dropped). On development data v2's cut moved with the baseline
  weeks (Nov 30 addendum, section 7), so these 8 alarms may differ from what the registered six-week baseline would
  have given.
- **Exposure:** on Dec 13 2026 a Patient Zero diagnostic printed the r/Hasan_Piker Nov 3-9 weekly comment total
  (14,017, the same as this run's original pull). One total, no hours, threads or accounts; r/Hasan_Piker has no
  alarm in this run.
- **Not run:** the cross-link Kumar check (`crosslinks.py` not run on these pulls). The hourly Kumar set (labelled
  NOT AN ALARM) has 568 sub-hours; v1 (`alarms_nb`) has 21.
- Alarm hours are statistical flags; none of this says who organised anything.
