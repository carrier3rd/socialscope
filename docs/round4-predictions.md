# Round 4 predictions (written Oct 29, 2026, 11:15 PM ET, before the shortlist is built or any history pulled)

Data: tier 1 subs (14 political and rival subs), Oct 20-26, 2026. Bot Bouncer listings Sep 1 - Oct 19 as the
known-bot lookup (known_before 2026-10-20); listings Oct 20-28 mark later bots. Scoring is v7.1 exactly as frozen
in docs/bot-calibration-study.md (PRIMARY: young_account, young_account_true, posts_only, tourist; reply timing
in SUPPORT at 1.65). Intervals will be 95% Wilson.

1. Known bots (listed before Oct 20) active in these subs that week: 15 to 40 accounts, mostly in the
   highest-volume subs (LeftoversH3, neoliberal, PoliticalCompassMemes).
2. Later bots (listed Oct 20-28) in the data: under 10 (the first pass found 3).
3. v7.1 primary tier catches 35% of known bots (round 3 drama subs: 44%), because bots in older political
   subs skew toward aged accounts; false alarms on random controls 3-5%.
4. young_account alone: about 30% of known bots, 3% of controls.
5. bot_score ranks well: the top 10% of all scored accounts holds over half the known bots.
6. Right-leaning subs (Asmongold, Conservative, PoliticalCompassMemes) show no higher share of known bots per
   active account than the left and center subs.
## Shortlist (built Oct 29, 11:35 PM ET)

Accounts in data: 31,029. Flagged by any rule: 3,288 (kept the 300 with the strongest signals).
Groups to pull: shortlist 300, control 300, known bots 17.

| Rule | Shortlisted accounts | Known bots it also caught |
|---|---|---|
| new | 259 | 2 of 17 |
| ai_style | 64 | 1 of 17 |
| ai_lite | 69 | 1 of 17 |
| downvoted | 29 | 1 of 17 |
| detector | 300 | 2 of 17 |

---

**Addendum, Dec 17 2026 (from the Dec 6 2026 repo audit).** The results of this study are written up in `docs/bot-calibration-study.md`; there is no separate results file.
