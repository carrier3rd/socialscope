# Transcripts

The full transcript files (`<video id>.txt`, 96 files) were moved out of this public repository on Dec 6 2026: they are
machine transcripts of other people's videos, and this repository has no licence to redistribute them. They are kept
privately.

What stays public:
- `index.csv`: one row per video (id, title, date, length, how it was transcribed), with the link to the video.
- `../vod_segments.csv`: the tagged segments, with short quotes and timestamps.

To rebuild a transcript, run `scripts/yt_captions.py` (captions) or `scripts/yt_gemini_transcript.py` (Gemini) on the
video id; both write `<id>.txt` into this folder, where `scripts/transcript_segments.py` and
`scripts/antiwest_tag.py` read them. `.gitignore` keeps those files out of the repository.
