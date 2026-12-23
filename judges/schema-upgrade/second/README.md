# The scripts of the verdict on piece 1 (heph/schema-upgrade, judged at f547cd20)

Everything runs from /home/user/lab/verdict1. dev6 is /home/user/lab/dev6/bin/tessr, the published 0.1.0.dev6.

To judge another commit C (a sha in /home/user/tessera):

    cd /home/user/lab/verdict1
    python3 -c 'import lab; print(lab.wheel("C"))'                     # builds the wheel, prints its path
    VIRTUAL_ENV=$PWD/new uv pip install -q --reinstall <that path>     # `new/bin/tessr`, which every probe uses
    git -C fb/build fetch -q /home/user/tessera C && git -C fb/build checkout -q --detach FETCH_HEAD   # for the faults

`journeys.py` and `compare.py` take the commit as their first argument. The scripts in repro/ take another `bin` folder.

## Reproductions: exit 1 while the defect stands (repro/, a few seconds each, no lane needed)

| Command (in repro/) | Defect | Seen to pass? |
|---|---|---|
| `python3 shape_route.py` | D: while a bump waits, E-SHAPE-LINES offers "raise max_lines", then E-CHECK-BUMP, a loop | no |
| `python3 repair_refused.py` | C1: the repair of a broken bump is judged without the lists dev6 had | its controls pass |
| `python3 clear_across_upgrade.py` | C2: the second run of `setup clear` leaves out the shared Ledger | no |
| `python3 draft_stop_plan.py` | B: `draft stop --plan` says there is nothing while a bump waits | its dev6 control passes |

## Probes: they print a transcript and judge nothing, read them (`python3 <name>`)

| Script | What it shows |
|---|---|
| `p1.py` | an old Entry repaired beside the bump, with `tessr fix confirm` |
| `p2.py a b c d e` | red Default branch, Local mode, the identity baseline's landings, main moved under a bump |
| `p7.py g j` | Horizon and baseline across the upgrade; `status` loses "since adoption" |
| `p9.py`, `p17.py` | Scopes: each side first, failed fetch, schemas 13 and 16, the next: lines at 7164f55e |
| `p10.py` | 36 commands over a Default branch newer than the tool, both modes, three trees |
| `p11.py` | UG-1.6 then UG-15.5, done as written |
| `p12.py` | D, and its control once the bump landed |
| `p13.py` | `sync --plan` from notice[moves]; `draft stop --plan` |
| `p14.py` | which findings print a writer that is refused while a bump waits |
| `p15.py` | seven red repositories: the one-line bump passes the hook in each |
| `p16.py` | schema 13 to 15 with the printed baseline; a defective commit in history |

## Instruments: take a lane, `../slot part <command>`

| Command | Seen to pass and to fail |
|---|---|
| `python3 journeys.py C <journey>` (ten names: `python3 -c 'import journeys; print(*journeys.JOURNEYS)'`) | both, on f14a5a71; shapes, drafts-prefix and baseline-moves fail there |
| `python3 compare.py C <first seed> <count>` | both: it reports `trees/ratchet-lost` (seed 7100), `labels-dropped` and `no-reader` (7101); it misses `wrong-folder` and `reader-drops-shape` |
| `python3 faults.py lane fb/build <fault>...` | both; needs its clean run, all of the three test files, green first |
| `python3 myfaults.py fb/build <fault>...`, or `clean` | both; `WHOLE=1` before it runs all three test files, else the selected ones |

`walk.py` matches the exact `next:` sentences of f14a5a71 and later. When a sentence changes, change its pattern there.
`run-suite` and `suite.py` were never finished here: do not rest anything on them.

## Cost, origin/main 0e2b4969 against the build: `../slot quiet python3 cost.py long15|long14|tessera <runs>`

It needs `mainenv/` (the wheel of 0e2b4969), `time/r-new` (a full clone of Tessera) and the two repositories `longhist.py`
made: `python3 longhist.py 2000 15` and `... 14`. The figures are in logs/cost.txt and REPORT.md.
