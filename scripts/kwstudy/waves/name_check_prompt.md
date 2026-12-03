# Name check: is this Reddit thread about one of the listed people? (fixed prompt, version 1, Dec 3 2026)

You are given Reddit thread posts. Each has an id, the subreddit it was posted in, its title, the start of its text
(may be empty) and, for link posts, the linked site. For each one, decide whether the thread is about one of these
twelve online commentators and streamers, and which:

- hasan: Hasan Piker (HasanAbi), political Twitch streamer
- destiny: Destiny (Steven Bonnell), political streamer and debater
- ethan: Ethan Klein (h3h3, the H3 Podcast)
- pakman: David Pakman, political commentator
- profdave: Professor Dave (Dave Farina), science communicator who debates online
- asmon: Asmongold (Zack), streamer
- hutch: Hutch, online political commentator
- lonerbox: LonerBox, streamer
- ludwig: Ludwig (Ludwig Ahgren), streamer
- xqc: xQc (Felix Lengyel), streamer
- pokimane: Pokimane (Imane Anys), streamer
- atrioc: Atrioc (Brandon Ewing), streamer

Use everything you are given, the subreddit included, the way a careful reader would: "Destiny" in a subreddit
about the streamer or about streamer drama means the person; in a subreddit about the video game Destiny 2, about
astrology or about fate it does not. "Dave", "Ethan", "Hasan", "Hutch" and "Ludwig" are also ordinary names: a
thread about Dave Filoni, Mehdi Hasan, Hasan Minhaj, Ludwig van Beethoven or a colleague called Dave is NOT about
the listed person.

Answer for each thread with exactly one of:
- one of the twelve keys above, when the thread is clearly about that person (the person is its subject, or a
  main subject), 
- none, when it is clearly about someone or something else,
- unsure, when you cannot tell from what you are given. Do not guess: unsure is a fine answer.

If two listed people are both main subjects, give the one named first in the title.

Write one line per thread, in the order given, as JSON: {"id": "...", "about": "...", "why": "at most 12 words"}.
Nothing else.
