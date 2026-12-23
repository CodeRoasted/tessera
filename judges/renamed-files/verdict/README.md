# Judging the next commit of heph/dated-places

One command: `/home/user/lab/verdict2/again.sh <commit> [seconds a part=280] [parts=2] [first seed=9000000]`
It makes a full clone of the commit under builds/, runs the hand scenarios (hand/h*.py) and the generated search through the lanes, prints one merged record,
and names each hand scenario whose output differs from logs/hand-5dad3b1e/. `<commit>` must be known to /home/user/tessera (fetch first).
It was written after the evidence of 5dad3b1e and had not completed a run when this was written: read its first output with care.

- For a verdict: `again.sh <commit> 800 2 <new seed>`; about 40 histories a lane without the other readers (`--quick`), 25 to 30 with them.
- In-process search of who is old and of the Ledger's order (seconds, no lane needed): `python3 inst/unitfuzz.py <clone> <seed> <seconds>`.
- Faults: `cd inst; /home/user/lab/slot part python3 myfaults.py <fault> [test files]`; `--list` names them. They patch ../full at 5dad3b1e.
- Cost: `cd hand; slot quiet python3 cost.py time many|repo <n>`, `cost2.py run`, `cost3.py` (repositories already made; builds set in hand/w.py).
- Repaired in inst/gen.py against judge2: a minted draft was not seen as a draft; of two rows stating one id the model read the last, the build binds the first.
- Differences expected when the defects are repaired: h1 named_exclude, h4, h5 (the archive under "named"), h9 and h12 (cited_from), p3*.py (exchanged names).
