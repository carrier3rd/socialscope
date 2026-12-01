"""Stream and chat inputs for wave attribution (design 9.6 item 6 and 9.2), in one documented format. Dec 1 2026.

  python -I wv_streams.py hasan ARCHIVE_DB  STREAMS_DIR MONTH   Hasan VOD archive (archive.db: videos, turns, chat,
                                                                live_msgs, sessions) -> STREAMS_DIR/hasan/
  python -I wv_streams.py dgg   DGG_LIVE_DIR STREAMS_DIR MONTH  DGG live chat log (YYYY-MM-DD.jsonl.gz: ts ms, text)
                                                                -> STREAMS_DIR/destiny/

The join is by thread and time only. No chat account is ever matched to a Reddit account: chatters are re-hashed
with a random key made for this run and never stored, so the hashes mean nothing outside one file and cannot be
joined to anything. No message or transcript text is written: only times, the thread ids found in a message
(any Reddit address form, constants LINK_RES) and blake2b hashes of every 6-word window (constants title rule), so a
title match is a hash match.

FORMAT (STREAMS_DIR/<source>/, source in constants STREAM_SOURCES; any other exporter may write it):
  coverage.json        {"live": [[from, to], ...], "chat": [...], "transcript": [...]}   epoch seconds, what was
                       logged; a day with no interval of a kind is "not covered" for that kind
  live.npz.zst         start, end (i8): stream-live intervals (a flag only, never a mention)
  chat.npz.zst         t (f8), chatter (u8, run-local hash), addr_n (u2) + addr (u8 flat): thread ids in the
                       message, sh_n (u2) + sh (u8 flat): 6-word window hashes
  transcript.npz.zst   t (f8, segment start), sh_n + sh
All files carry the constants stamp. MONTH limits the export to [month start - 1 day, month end + 1 day) and is
checked against the locks first.
Known limit (Hasan archive): chat and transcript times are the video's start + the offset in the video; for trimmed
re-uploads that can be off (the archive's chat_anchors are not applied here); May 2026 has no videos in the archive.
"""
import gzip, json, os, secrets, sqlite3, sys, hashlib
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wvcommon as W  # noqa: E402


class Builder:
    def __init__(self, C):
        self.C = C
        self.key = secrets.token_bytes(32)            # run-local; never written
        self.chat = {"t": [], "chatter": [], "addr_n": [], "addr": [], "sh_n": [], "sh": []}
        self.tr = {"t": [], "sh_n": [], "sh": []}
        self.live = {"start": [], "end": []}
        self.cov = {"live": [], "chat": [], "transcript": []}

    def add_chat(self, t, who, text):
        ids, _ = W.thread_ids(self.C, text)
        hs = W.title_hashes(self.C, text)
        h = int.from_bytes(hashlib.blake2b(str(who).lower().encode("utf-8"), key=self.key, digest_size=8).digest(), "big")
        c = self.chat
        c["t"].append(float(t)); c["chatter"].append(h); c["addr_n"].append(len(ids)); c["addr"] += ids
        c["sh_n"].append(len(hs)); c["sh"] += hs

    def add_segment(self, t, text):
        hs = W.title_hashes(self.C, text)
        self.tr["t"].append(float(t)); self.tr["sh_n"].append(len(hs)); self.tr["sh"] += hs

    def write(self, out):
        C = self.C
        os.makedirs(out, exist_ok=True)
        c = self.chat
        W.write_cols(os.path.join(out, "chat.npz.zst"), {
            "t": np.array(c["t"], "f8"), "chatter": np.array(c["chatter"], "<u8"), "addr_n": np.array(c["addr_n"], "<u2"),
            "addr": np.array(c["addr"], "<u8"), "sh_n": np.array(c["sh_n"], "<u2"), "sh": np.array(c["sh"], "<u8")}, C)
        W.write_cols(os.path.join(out, "transcript.npz.zst"), {
            "t": np.array(self.tr["t"], "f8"), "sh_n": np.array(self.tr["sh_n"], "<u2"), "sh": np.array(self.tr["sh"], "<u8")}, C)
        W.write_cols(os.path.join(out, "live.npz.zst"), {"start": np.array(self.live["start"], np.int64),
                                                         "end": np.array(self.live["end"], np.int64)}, C)
        W.save_json(os.path.join(out, "coverage.json"), {k: sorted(v) for k, v in self.cov.items()}, C)
        return {"chat_messages": len(c["t"]), "transcript_segments": len(self.tr["t"]), "live_intervals": len(self.live["start"])}


def export_hasan(C, db, out, lo, hi):
    B = Builder(C)
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    vids = con.execute("select id, stream_start_unix, duration from videos where stream_start_unix >= ? and stream_start_unix < ?",
                       (lo - 2 * 86400, hi)).fetchall()
    for vid, st, dur in vids:
        if st is None:
            continue
        end = st + int(dur or 0)
        if end < lo:
            continue
        B.live["start"].append(int(st)); B.live["end"].append(int(end)); B.cov["live"].append([int(st), int(end)])
        nt = 0
        for start, text in con.execute("select start, text from turns where video_id = ?", (vid,)):
            t = st + float(start or 0)
            if lo <= t < hi:
                B.add_segment(t, text or ""); nt += 1
        if nt:
            B.cov["transcript"].append([int(st), int(end)])
        nc = 0
        for t_rel, who, text in con.execute("select t, author, text from chat where video_id = ? and kind = 'msg'", (vid,)):
            t = st + float(t_rel or 0)
            if lo <= t < hi:
                B.add_chat(t, who, text or ""); nc += 1
        if nc:
            B.cov["chat"].append([int(st), int(end)])
    for s_ms, e_ms in con.execute("select start_ms, end_ms from sessions where start_ms < ? and (end_ms is null or end_ms >= ?)",
                                  (hi * 1000, lo * 1000)):
        B.cov["chat"].append([int(s_ms // 1000), int((e_ms or hi * 1000) // 1000)])
    for ts, who, text in con.execute("select ts_ms, author, text from live_msgs where ts_ms >= ? and ts_ms < ? and kind = 'msg'",
                                     (lo * 1000, hi * 1000)):
        B.add_chat(ts / 1000.0, who, text or "")
    return B.write(out)


def export_dgg(C, folder, out, lo, hi):
    B = Builder(C)
    for f in sorted(os.listdir(folder)):
        if not (f.endswith(".jsonl.gz") and len(f) == len("YYYY-MM-DD.jsonl.gz")):
            continue
        d0 = W.month_bounds(f[:7])[0] + (int(f[8:10]) - 1) * 86400
        if not (lo - 86400 < d0 < hi):
            continue
        n = 0
        with gzip.open(os.path.join(folder, f), "rt", encoding="utf-8") as fh:
            for line in fh:
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                t = r.get("ts", 0) / 1000.0
                if lo <= t < hi:
                    B.add_chat(t, r.get("u") or r.get("nick") or "", r.get("text") or ""); n += 1
        if n:
            B.cov["chat"].append([d0, d0 + 86400])
    return B.write(out)


def load(C, streams_dir):
    """-> {source: dict(cov, live, chat, transcript)} for the sources present (missing = not covered)."""
    out = {}
    for src in C.STREAM_SOURCES:
        d = os.path.join(streams_dir, src)
        if not os.path.isdir(d):
            continue
        out[src] = {"cov": W.load_json(os.path.join(d, "coverage.json"), C),
                    "live": W.read_cols(os.path.join(d, "live.npz.zst"), C),
                    "chat": W.read_cols(os.path.join(d, "chat.npz.zst"), C),
                    "transcript": W.read_cols(os.path.join(d, "transcript.npz.zst"), C)}
    return out


def main(argv):
    if len(argv) != 4 or argv[0] not in ("hasan", "dgg"):
        sys.exit(__doc__.split("\n\n")[1])
    kind, src, out, month = argv
    C = W.load_constants()
    W.check_month(C, month)
    m0, m1 = W.month_bounds(month)
    lo, hi = m0 - 86400, m1 + 86400
    W.check_span(C, lo, hi, f"stream export for {month}")
    if kind == "hasan":
        res = export_hasan(C, src, os.path.join(out, "hasan"), lo, hi)
    else:
        res = export_dgg(C, src, os.path.join(out, "destiny"), lo, hi)
    print(kind, month, res)


if __name__ == "__main__":
    main(sys.argv[1:])
