# Third judge of safety (a0086ae1): refused. Attacks: ../j3-safety/at.py (spec names are its arguments). No wrong rewrite from any.
Decisions of the lead (contract 7ec629a0). NO child process, no RLIMIT: bounds on the input.
1. One parse. Its TIME is not ours: `epic/hostile-files` makes the readers linear in this release and lands first (order F5).
   Its MEMORY is: a file of more than 100,000 lines is past the limits, as one over 8 MB (measured: 8 MB of `- a\n` = 2,243 MB and 34 s,
   100,000 lines of `a` = 70 MB and 0.5 s; this project's largest document has 17,712 lines). Configurations too: 5 KB with a key
   of 22,000 dotted parts = 1,920 MB: refuse what an honest TOML never holds, before it is parsed (first look at what
   origin/epic/hostile-files--unread-3 does for TOML, and do not write a second reader if a call of what main has is enough).
   What is left per parse must keep the engine under 500 MB. A stop or the 60 s are looked at between two files.
2. `git index-pack`: one delta chain per thread, 724 MB: `-c pack.threads=1`; and `-c fetch.unpackLimit=1` (unpack-objects 1,564 MB).
3. `git log` holds two folder lists per depth, 819 to 1,908 MB: refuse in `_walk` when 2 x largest list x deepest path passes 128 MB.
4. `_keep` undercounts: characters take up to 4 bytes (30 titles of 7 MB: 1,636 MB); id strings and sets of `_stands` (607 MB);
   `_unlike` builds before it counts (542 MB): ENTRIES 1 << 18. Bound a title's length on the way in, not only when printed.
5. `<why>`: skip git's `warning:` lines when another line of error exists.
