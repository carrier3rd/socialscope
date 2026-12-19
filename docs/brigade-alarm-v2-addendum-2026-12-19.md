# Brigade alarm v2: addendum, Dec 19 2026 (selection rules for the prediction 6 blind read)

Written and committed before any thread text (titles, post bodies, comment bodies) of the Nov 3-9 week was opened
for this read. It adds definitions the registration left open; it changes no registered prediction, threshold or
lock. Predictions file: `brigade-alarm-v2-predictions.md` (prediction 6). Results: `brigade-alarm-v2-results.md`.

Registered wording of prediction 6: "A blind read of the top thread in each alarm hour against an equal number of
random busy-hour threads from the same subs (reader not told which is which) finds a cross-sub link, crosspost or
'came from r/...' mention in most alarm threads and in under a third of random ones."

## Definitions

1. **Alarm hours.** The 8 v2 alarms of the Dec 17 score-of-record run (`brigade-alarm-v2-results.md`): Asmongold 1,
   PoliticalCompassMemes 1, atrioc 1, thebulwark 2, neoliberal 3.
2. **Top thread.** In a sub-hour, the thread with the most outsider comments: the `biggest_thread_id` of
   `brigade_alarm.py`, the same "top thread" whose outsider share is in the results table and in prediction 2.
   Outsiders and home communities exactly as in that run (same compacted data, baseline weeks as homes). Ties: most
   comments of any kind in that hour, then the lowest thread id. A sub-hour with no outsider comment: the thread
   with the most comments in that hour.
   (The Regent's proposed default was "most comments in the hour". Changed to the alarm's own definition so the
   alarm threads are the ones the alarm already named, and the controls are picked by the same rule.)
3. **Busy hour.** A fully covered UTC hour of the Nov 3-9 week, in that sub, that is not a v2 alarm hour and whose
   total comment count (same filtered data as the run) is at or above the sub's 75th percentile of hourly totals
   for the week (numpy percentile, linear).
4. **Controls.** For each sub, as many controls as it has alarms (8 in all). Busy hours of each sub are listed in
   time order and drawn by `numpy.random.default_rng(20261219)`, subs taken in the order Asmongold,
   PoliticalCompassMemes, atrioc, neoliberal, thebulwark, using `rng.permutation` of that sub's busy hours and taking
   hours in that order. A drawn hour is skipped if its top thread is already one of the 16 threads (alarm or
   control), so all 16 threads are different.
5. **What is shown.** For each of the 16 threads: sub, title, post body, and the thread's comments made in the
   selected hour (all comments, not only outsiders), in time order, with links. Data: the original Nov 3-9 pulls
   (the same zips the run used); a post missing from the week's post pull is fetched read-only from Arctic Shift.
   Hidden from the reader: whether a thread is an alarm or a control, the date and hour (times are shown as minutes
   into the hour), usernames, and all alarm numbers. Order: shuffled with `numpy.random.default_rng(20261219 + 1)`,
   labelled A to P. The key is a separate file the page never loads.
6. **What the reader marks.** For each thread, Yes or No: does the thread (post or the shown comments) contain a
   cross-sub link (a link to another subreddit or a thread in another subreddit), a crosspost, or a "came from
   r/..." mention (someone saying they or others arrived from another sub or community)? Plus a free note.
7. **Scoring.** Prediction 6 is a **hit** if Yes in 5 or more of the 8 alarm threads ("most") **and** Yes in 2 or
   fewer of the 8 controls ("under a third": 2/8 = 25%, 3/8 = 37.5%). **Miss** if both conditions fail; **partial** if
   exactly one holds. Scored only after the reader's answers are written down, by reading the key.

## Known limits

- The reader (the owner) has seen the results table (subs and hours of the alarms). Hiding dates and hours keeps the
  page itself blind, but titles could still be recognised.
- 8 against 8 is small; one thread changes the score.
- Only comments in the selected hour are shown; a cross-link posted before that hour in the same thread is missed
  unless it is in the post itself.

## Note added Dec 19 2026, before any thread text was opened

Checking definition 2 against the run: in 2 of the 8 alarm hours the top thread is a tie on outsider comments, and
the run's `biggest_thread_id` took whichever tied thread came first in the data, not the tie rule above. The tie
rule above is used, as written, for alarms and controls alike, so these two alarm threads differ from the run's:
neoliberal Nov 8 22:00 UTC (tie at 2 outsider comments; run named t3_1xqwyf8, the rule gives t3_1xr56eo) and
thebulwark Nov 7 18:00 UTC (tie at 7; run named t3_1xqctwz, the rule gives t3_1xqd55s). The other 6 match the run.
