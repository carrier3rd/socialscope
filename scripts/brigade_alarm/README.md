# Brigade alarm

Flags hours where unusually many accounts from other tracked subs pile into a sub.
Results and predictions live in the claude.ai project (claude/brigade-alarm-*.md).

## Steps (laptop)
1. Pull the week as usual: `scripts/reddit_pull.py` for all 18 subs (comments), keep the zips under
   `~/socialscope_data/reddit_pulls/<week>/`.
2. Compact each week: `python3 -I scripts/brigade_alarm/load_week.py <week_name> <week_dir_with_zips> <compact_dir> <salt_file>`
   (keeps author hash, sub, time, thread only). Use the SAME salt file for every week; a new salt means recompacting
   all weeks, or homes won't match across weeks. Keep the salt file out of git.
3. Ban list: `python3 -I scripts/brigade_alarm/load_bb.py <compact_dir>/bb_banned.npy <salt_file> <bb zips...>`
   (check the output name the main script expects: bb_banned.npy in compact_dir).
4. Run: `python3 -I scripts/brigade_alarm/brigade_alarm.py <compact_dir> <out_dir> --test-week <week_name>`.
   Defaults are v2: homes from baseline weeks, exposure = sub total comments, aug25 excluded, NB alarm.
   Alarm rule: `--alarm-rule v2` (default): the registered v2 rule, outsider accounts above the NB 99.9th
   percentile AND >= 5 outsider accounts, with argument flags (comment spikes from <= 3 accounts) listed apart.
   Each v2 alarm carries a Kumar strength score (`strength_ratio` = outsider accounts / expected,
   `strength_excess` = outsider accounts - expected); `rules.v2.ranked_by_strength` ranks them.
   Kumar et al. 2018's 1.6x rule runs only after detected cross-links: first run `scripts/crosslinks.py` on the
   same week's raw pulls, then pass `--crosslinks <out>/crosslinks.csv` (needs its `link_utc` column, added
   Nov 30 2026). For each link from S into H: distinct S-home accounts commenting in H in the 12 hours from the
   link's hour vs the 12 hours before; mobilized when after > 1.6 x before (`rules.kumar_crosslink`).
   The hourly Kumar set (`rules.kumar`, 1.6x the hour's expectation, no floor) is still written, labelled
   NOT AN ALARM: a development rerun flagged ~20% of sub-hours with it. `--alarm-rule kumar` reproduces the
   Nov 30 runs. `alarms_nb` (v1) is unchanged. History: docs/brigade-alarm-v2-addendum-2026-11-30.md.
   Tests: `python -m pytest -q test/test_brigade_alarm_rule.py` (also covers load_week.py closing each zip
   before deleting it, which failed on Windows before Nov 30 2026).

