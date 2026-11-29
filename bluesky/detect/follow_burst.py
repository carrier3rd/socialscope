"""follow_burst: bulk-follow bursts and account-creation streaks (spec section 8, Conspirador Norteno's method).

  bulk bursts      accounts that made at least BULK follows within one clock hour
  creation streaks clock hours in which at least STREAK accounts that follow the same target were created (their
                   first PLC operation); a streak of new accounts all following one target is the classic farm shape
Control (spec): bursts explained by starter-pack joins are subtracted. Added Nov 28 2026 (owner approved recording
app.bsky.graph.starterpack that day): the recorder keeps every starter-pack record and the list entries of the lists
those packs point at (collect/jetstream.py), and normalize files them as interactions of type 'starterpack' (list_uri
= the pack's list) and 'listitem'. Rule, fixed before any starter-pack data existed:
  an (account, clock hour) of follows is explained by a starter pack when the account followed at least SP_MIN
  distinct accounts that hour and at least SP_SHARE of them are members of one known pack's list (a list entry
  recorded no later than the end of that hour). Bulk accounts after the control: accounts with at least one bulk hour
  that is not explained. Streaks after the control: the same count without followers whose follow of the target fell
  in an explained hour.
Coverage: starter packs exist in the data only from STARTER_PACKS_FROM (weeks 2-3 of the window). A pack made earlier,
and its members, are unknown, so joins through it are not subtracted; every result must say the control is partial.
"""
from common import connect, register_targets, table

BULK, STREAK = 50, 10
SP_MIN, SP_SHARE = 5, 0.5
STARTER_PACKS_FROM = "2026-11-29 03:20 UTC"   # the recorder restart that loaded the starter-pack code
H = 3_600_000_000


def run(data, cfg, start_us, end_us):
    con = connect(data)
    register_targets(con, cfg)
    inter, plc = table(data, "interactions"), table(data, "plc_ops")
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE fh AS
        SELECT actor_did, time_us // {H} AS h, subject, time_us FROM read_parquet('{inter}')
        WHERE type = 'follow' AND time_us >= ? AND time_us < ?""", [start_us, end_us])
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE explained AS
        WITH sp AS (SELECT DISTINCT list_uri FROM read_parquet('{inter}') WHERE type = 'starterpack' AND list_uri IS NOT NULL),
        mem AS (SELECT i.list_uri, i.subject AS member, min(i.time_us) AS t FROM read_parquet('{inter}') i
                JOIN sp USING (list_uri) WHERE i.type = 'listitem' GROUP BY ALL),
        hours AS (SELECT actor_did, h, count(DISTINCT subject) AS n FROM fh GROUP BY ALL HAVING count(DISTINCT subject) >= {SP_MIN}),
        ov AS (SELECT f.actor_did, f.h, m.list_uri, count(DISTINCT f.subject) AS k
               FROM fh f JOIN hours USING (actor_did, h) JOIN mem m ON m.member = f.subject AND m.t < (f.h + 1) * {H}
               GROUP BY ALL)
        SELECT DISTINCT o.actor_did, o.h FROM ov o JOIN hours x USING (actor_did, h) WHERE o.k >= {SP_SHARE} * x.n""")
    packs = con.execute(f"SELECT count(DISTINCT list_uri) FROM read_parquet('{inter}') WHERE type = 'starterpack'").fetchone()[0]
    bulk = con.execute(f"""
        SELECT b.actor_did, max(b.n) AS peak, bool_and(e.actor_did IS NOT NULL) AS all_explained FROM (
          SELECT actor_did, h, count(*) AS n FROM fh GROUP BY actor_did, h HAVING count(*) >= {BULK}) b
        LEFT JOIN explained e USING (actor_did, h) GROUP BY b.actor_did""").fetchall()
    streak_sql = f"""
        WITH created AS (
          SELECT did, min(epoch_us(created_at)) AS c FROM read_parquet('{plc}') WHERE NOT nullified GROUP BY did),
        followers AS (
          SELECT DISTINCT f.subject AS target, f.actor_did AS did FROM fh f JOIN targets t ON t.did = f.subject
          {{extra}})
        SELECT f.target, c.c // {H} AS h, count(*) AS n
        FROM followers f JOIN created c USING (did)
        GROUP BY f.target, h HAVING count(*) >= {STREAK}"""
    streaks = con.execute(streak_sql.format(extra="")).fetchall()
    streaks_ctl = con.execute(streak_sql.format(
        extra="WHERE NOT EXISTS (SELECT 1 FROM explained e WHERE e.actor_did = f.actor_did AND e.h = f.h)")).fetchall()
    n_explained = con.execute("SELECT count(*) FROM explained").fetchone()[0]
    con.close()
    summary = {"bulk_follow_accounts": len(bulk), "bulk_threshold_per_hour": BULK,
               "bulk_follow_accounts_after_starter_pack_control": sum(1 for *_, e in bulk if not e),
               "creation_streak_hours": len(streaks), "creation_streak_accounts": int(sum(n for *_, n in streaks)),
               "creation_streak_hours_after_control": len(streaks_ctl),
               "creation_streak_accounts_after_control": int(sum(n for *_, n in streaks_ctl)),
               "starter_packs_known": int(packs), "follow_hours_explained_by_starter_pack": int(n_explained),
               "starter_pack_control": f"applied, partial: starter packs are recorded from {STARTER_PACKS_FROM}; "
                                       "joins through packs made earlier are not subtracted"}
    private = {"bulk": [{"did": d, "peak_follows_per_hour": int(p), "explained_by_starter_pack": bool(e)}
                        for d, p, e in bulk],
               "streaks": [{"target": t, "hour": int(h), "accounts": int(n)} for t, h, n in streaks],
               "streaks_after_control": [{"target": t, "hour": int(h), "accounts": int(n)} for t, h, n in streaks_ctl]}
    return summary, private
