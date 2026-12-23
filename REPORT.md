# Does the code do what ADR-10 to ADR-24 say?

Audit of `main` at `eac7a81`, 2026-12-23, with the program built from that commit. Nothing was corrected.

**Result.** 27 mismatches are proved: 26 numbered findings, the last of which holds two. In 21 findings the code should
change, in four the record (19, 23, 24, 25), and in one the owner decides (17). Correct these five first:

- **1.** `tessr setup clear` deletes the ledgers of a repository whose team has just put Tessera back.
- **2.** The same command can make an old number be granted again.
- **4.** Moving a glossary file silently brings its retired names back.
- **5.** A finding tells the writer to put an unrelated name in the text.
- **8.** After the MCP door is closed, a running request can still send repository data.

`V1` to `V26` are the commands and outputs, in section 3. I ran each of them myself. None of the 27 is in the report of
the branch `claude/kb-contradiction-audit-6bn34a`. A file name is cut with `*` where only one file matches.

## 1. Findings

### The red buttons (ADR-13)

**1. The second run of `tessr setup clear` deletes ledgers that are in use again.**
- Record: the ledger part runs "once the Default branch, as the plan's fetch reads it, declares none" (`docs/adr/ADR-013-red-buttons-and-reset.md:237`). "If the configuration lands again first, no Ledger was deleted" (`:249`).
- Code: with no configuration in the working tree, the command reads the clone's local copy of the Default branch (`src/tessr/recovery/clear.py:127-135`, `:138-164`). It never fetches that branch.
- Hurt: a team that cleared, then changed its mind. A colleague who runs the second step without `git fetch` deletes the live ledgers. Retirements are lost: a retired `ADR-1` comes back as `bound`.
- Change: the code: fetch the Default branch in the plan and in the apply. After a `git fetch`, the plan refuses as the record says.
- Proof: V1.

**2. After a rewound Ledger, the clear forgets the numbers that this clone saw.**
- Record: the counter kept is the greatest of several, among them "the head the clone's High-water mark names". A Ledger adds none only when it "granted no number, by the purge's test" (`docs/adr/ADR-013-red-buttons-and-reset.md:196-200`).
- Code: a remote Ledger back at its first commit is skipped before the mark is read (`src/tessr/recovery/clear.py:390`). The purge reads the mark (`src/tessr/recovery/purge.py:162-163`).
- Hurt: whoever holds one of the old numbers: `ADR-1` is granted a second time. It is rare, as it needs a rewound Ledger whose first commit is empty.
- Change: the code: use the purge's test. Proof: V2.

**3. The clear's plan does not list what will be lost.**
- Record: "the plan names each row whose state a reinstall cannot rebuild" (`docs/adr/ADR-013-red-buttons-and-reset.md:175`).
- Code: a retired row is listed only if its file still stands, and the Global registry is never read (`src/tessr/recovery/clear.py:405-438`).
- Hurt: whoever confirms the plan. After a reinstall, valid citations turn red and a retired name can go to another Entry. UG-18.6 announces the loss in general; the plan is silent.
- Change: the code. Proof: V3.

### Names (ADR-23)

**4. Moving a glossary file brings its retired names back.**
- Record: "the set only grows from a commit to its descendants" (`docs/adr/ADR-023-*.md:372`); "Without a release, a retired name stays withdrawn" (`:710`). The move is documented: "add the new path, move the rows, drop the old path" (`:139-140`).
- Code: `names_seen` reads the history of the files that `[global] files` lists now, and no other (`src/tessr/registries/names.py:430`). Once the old path is dropped, a name declared only there is unknown.
- Hurt: a team that moves its glossary. A withdrawn word passes `check` again, with no act and no notice.
- Change: the code. The in-depth guide gives the same three commits with no warning (`docs/user-guide-depth/012-file-registries-and-names.md:358`).
- Proof: V4.

**5. A finding tells the writer to use the wrong name.**
- Record: for a retired Entry with a successor, `next:` says "write the name <successor's primary name> in its place" (`docs/adr/ADR-023-*.md:1267`). A successor may be in any Registry.
- Code: `name_of_number` keeps the successor's number and drops its prefix (`src/tessr/citations/check.py:4306-4311`). Successor `DEC-1` is read as `GLOBAL-1`. It also follows one step of a chain only.
- Hurt: whoever obeys the line. The text then names something unrelated, and `check` passes.
- Change: the code. The record should also say what `next:` gives when the successor is in another Registry.
- Proof: V5.

**6. Renaming a Registry that has one name: the command `check` prints is refused.**
- Record: "**A title changed**: `tessr retire --name "<old>" --by "<new>"`", with each `next:` naming it (`docs/adr/ADR-023-*.md:1070-1076`).
- Code: the Registry's own table is found through a name already bound (`src/tessr/registries/names.py:303`). With its only name replaced, the table counts as another declaration (`src/tessr/engine/service.py:7527`), and the act is refused `E-NAME-DUPLICATE`.
- Hurt: anyone who renames such a Registry. Two `next:` lines contradict each other. A reader found two ways out that no line prints: run the act before editing the file, or run `tessr adopt` on the new name first.
- Change: the code. The test of AC-259 always keeps a second name, so it cannot see this.
- Proof: V6.

**7. `--plan` prints a patch that git refuses.**
- Record: "`--plan` prints a unified diff" and the command "writes exactly that diff" (`docs/adr/ADR-023-*.md:724-725`). AC-289 says that `git apply` applies the one of `tessr fix --plan` cleanly.
- Code: `unified` leaves out the marker `\ No newline at end of file` (`src/tessr/migrations/migrate.py:217`), so two lines and the next file's header run together.
- Hurt: whoever reviews or applies the plan when a changed file has no final newline. The write itself is right.
- Change: the code. It affects `tessr fix name --plan` and `tessr fix --plan`.
- Proof: V7.

### The MCP door (ADR-12, ADR-22)

**8. After `tessr system mcp close`, a running request can still send repository data.**
- Record: "From the moment `close` returns, every MCP request is refused `E-MCP-CLOSED`, a request already running included" (`docs/adr/ADR-012-the-mcp-door.md:205-206`).
- Code: the late answer is replaced only when it is not an error (`src/tessr/engine/engine.py:1401`). A refusal goes out with its "did you mean": an Address, a path and a title.
- Hurt: whoever closes the door to stop an agent. The session also stays open after that answer.
- Change: the code: drop `and "error" not in payload`.
- Proof: V8.

**9. In a fresh clone, `hint` and `kinds` do not wait for the ledgers.**
- Record: "in a clone that never fetched its ledgers, the door's read waits for the session's fetch" (`docs/adr/ADR-012-the-mcp-door.md:95-96`; `docs/adr/ADR-022-*.md:958`).
- Code: both are left out of `FETCHED_FIRST` (`src/tessr/engine/engine.py:976`). The comment says that they do not read the ledgers. They do.
- Hurt: hosted agents, which clone afresh each time. `kinds` states 0 active entries with no warning. `hint` returns nothing and says to run a fetch that is already running.
- Change: the code. AC-560 tests `brief` alone.
- Proof: V9.

**10. Half an emoji in an argument blocks the agent, and a bad tool name kills the door.**
- Record: "A refusal is a tool result with `isError: true` carrying the diagnostic" (`docs/adr/ADR-012-the-mcp-door.md:21-22`).
- Code: an address holding `\ud83d` alone makes the engine fail while it writes its refusal (`src/tessr/engine/engine.py:1277`). The door retries for a minute or more, then says that no engine answers. A tool name that is a list raises `TypeError` (`src/tessr/doors/mcp.py:784`), and the door exits.
- Hurt: an agent whose host cuts a text inside an emoji. The error points at an engine that is healthy.
- Change: the code: refuse both in the door.
- Proof: V10.

**11. A page of `brief` gives a node without its Entry.** (small)
- Record: every node named by `address` carries `entry`, "`brief`'s `node`" first (`docs/adr/ADR-012-the-mcp-door.md:62-63`).
- Code: `NODE_LINE` has no `entry` (`src/tessr/citations/brief.py:1014`), so every answer with `list` lacks it.
- Hurt: an agent that pages a section's citers and must cut the Address itself.
- Change: the code. Proof: V11.

### The brief (ADR-10)

**12. The brief of a retired name shows no definition.**
- Record: "a retired row its file still holds" keeps its text "with its cites", and a row gone from the tree shows its last text (`docs/adr/ADR-010-*.md:149-157`). The reason given is a reader "who retires a glossary" (`:177`).
- Code: for the Global registry, a retired Entry's text is always empty (`src/tessr/citations/brief.py:1039-1043`). A File registry's row works.
- Hurt: anyone, and any agent, who meets a retired term.
- Change: the code. A test docstring (`tests/citations/test_brief.py:641`) says "no row text (ADR-10.2)", which is the opposite of ADR-10.2.
- Proof: V12.

**13. Commands printed for a name of two words do not run.**
- Record: the short brief ends with `list: tessr brief <address> --list …` lines, and a retired node with `next: tessr brief <last>` (`docs/adr/ADR-010-*.md:21-23`; `:173`).
- Code: the name is inserted without quotes (`src/tessr/doors/cli.py:3469` and `:3612`).
- Hurt: an agent that runs the line as printed gets `E-CLI-USAGE`. The tests use names of one word.
- Change: the code. Proof: V13.

**14. The short brief hides broken citations.**
- Record: `not in a numbered document: <count>` is "for citers outside every Registry" (`docs/adr/ADR-010-*.md:18`), and "true of every Citer they label" (`:28-29`).
- Code: `_counts` puts every item with no Registry under that label, a citation that does not resolve included (`src/tessr/citations/brief.py:936`).
- Hurt: an agent, told to ask the short brief first, sees two normal neighbours in place of two dead citations.
- Change: the code: count them on a line of their own. Proof: V14.

### The prompt hint (ADR-22)

**15. An id that does not exist is dropped in silence.**
- Record: "An address-shaped span the four classes leave with no item is never dropped" (`docs/adr/ADR-022-*.md:85-86`).
- Code: the span leaves the unresolved list as soon as "did you mean" finds a candidate (`src/tessr/citations/hints.py:588-591`). When the prompt already names that candidate, nothing is left for the span.
- Hurt: a user who lists several ids, one mistyped. Nobody learns that it does not exist.
- Change: the code: keep as unresolved each span that gave no item. Proof: V15.

**16. The one-line notice grows without a bound.**
- Record: "the notice is never longer than the note" (`docs/adr/ADR-022-*.md:153`; AC-202).
- Code: `notice` lists every unresolved id uncut (`src/tessr/foundation/notes.py:221`). The note is cut at 1 024 bytes.
- Hurt: a user who pastes a list of ids from another branch: 400 ids give a notice of 4 019 bytes.
- Change: the code: cut the list with ` (+<k> more)`. The record also needs a correction: line 104 of the same file says that this list is "never cut". Proof: V16.

**17. A refused, older Ledger is kept, and the hint answers from it.**
- Record: "A regressed Ledger (`E-ALLOC-REGRESSION`) is written to the engine's log and fetches nothing" (`docs/adr/ADR-022-*.md:871-872`).
- Code: the fetch writes the clone's view first, and the regression is refused after (`src/tessr/registries/allocator.py:480-486`).
- Hurt: a user whose remote went back in time. The warning `ledgers never fetched` disappears, and only the engine's log tells why.
- Change: the owner decides: restore the view, or say in the record that it is kept. Proof: V17.

**18. A misspelt compound name is not offered when its other word is a name too.** (small)
- Record: a prompt word is read for a misspelling when it, the word, is in no other match (`docs/adr/ADR-022-*.md:455-456`).
- Code: `misspelt` tests the whole name's span (`src/tessr/citations/hints.py:701-702`).
- Hurt: `the globla registry` is pointed at Registry, never at Global registry.
- Change: the code, or state the rule. Proof: V18.

**19. A partial hint can name an Address that the whole hint leaves out.** (small)
- Record: "It never names what the whole answer would not" (`docs/adr/ADR-022-*.md:730`).
- Code: the cut at 5 items comes after the missing classes are dropped (`src/tessr/citations/hints.py`, end of `hint`).
- Hurt: little: the Addresses are real, but the same prompt names `ADR-5`, then does not.
- Change: the record: the promise holds before the cut. Proof: V19.

### Shapes (ADR-21)

**20. After the horizon moves, old citations are judged, and old entries are not.**
- Record: a rollout baseline is "never behind S", the horizon (`docs/adr/ADR-006-*.md:586`). A Citation whose line is at the baseline or before it "is grandfathered from `cited_from`" (`docs/adr/ADR-021-the-entry-shape.md:124-125`).
- Code: the citations' baseline is computed without the horizon (`src/tessr/citations/rollout.py:241`). The entries' one has it (`src/tessr/citations/check.py:3220`).
- Hurt: a team that moved its horizon, then tightens `cited_from`: old lines turn red, against the baseline that `check --json` prints.
- Change: the code: pass `state.horizon`. Proof: V20.

**21. `mint` does not count drafts against `max_entries` in a directory Registry.**
- Record: `mint` "refuses before allocating when the working tree already holds that many" (`docs/adr/ADR-021-the-entry-shape.md:83-84`).
- Code: `_check_count` skips the draft files (`src/tessr/engine/service.py:5476-5487`). It counts them in a File registry, and `check` counts them in both.
- Hurt: a number is spent for good, then the commit is refused.
- Change: the code. Proof: V21.

**22. A field of addresses refuses `DEC-001`.**
- Record: "one or more addresses separated by `, `" (`docs/adr/ADR-021-the-entry-shape.md:60`), and "A padded token is a Citation wherever an unpadded one is" (`docs/adr/ADR-007-one-citation-definition.md:27`).
- Code: the text is compared with the addresses rewritten without zeros (`src/tessr/documents/shapes.py:444`).
- Hurt: teams that write padded ids. The refusal asks for exactly what they wrote.
- Change: the code. Proof: V22.

### Writing rules and CI (ADR-24, ADR-14)

**23. A section moved and rewritten cannot be recorded when only another branch cites it.**
- Record: the moves that `tessr fix renumber` writes "tell every Citation of a moved section where it went, on every branch that merges the change" (`docs/adr/ADR-024-*.md:59-60`).
- Code: the command is refused unless a citation in your own tree is broken (`src/tessr/engine/service.py:3650-3655`).
- Hurt: the author on the other branch, who must guess where the section went.
- Change: the record now, since AC-58 fixes this refusal; the code if the owner wants the promise kept. Proof: V23.

**24. The test said to keep the guide and the help text together never reads the guide.**
- Record: the help texts "are read from their code blocks by `tests/doors/test_cli_help.py`, so the guide and the tool cannot drift" (`docs/adr/ADR-024-*.md:83-85`).
- Code: the test reads `tests/fixtures/short-help.txt` (`tests/doors/test_cli_help.py:73`), never the guide.
- Hurt: a guide writer who trusts a green run.
- Change: the record, here and in ADR-26 and ADR-32. Proof: V24.

**25. The CI gate does print GitHub annotations.**
- Record: "**Non-goals**: no GitHub annotations", and "one `check` per job" (`docs/adr/ADR-014-the-ci-gate.md:71-73`).
- Code: the Action runs `check` twice and prints annotations from the second (`ci/action.sh:90-92`). ADR-26 and UG-11 describe that.
- Hurt: a maintainer who trusts ADR-14 may remove a feature users see.
- Change: the record. Proof: V25.

**26. Error locations point at the wrong name, and a span loses its line ending.** (small, both in ADR-23)
- Record: a refused name "is located at that name" (`docs/adr/ADR-023-*.md:202`). A span "is the text as written, a line ending … included" (`:91`).
- Code: `mint lexicon Valve --alias C++` is refused at `lexicon#Valve` (`src/tessr/registries/names.py:810`). A name split over CR LF is given with LF (`src/tessr/citations/naming.py:57`).
- Hurt: tools that read `location`, or that search the file for `span`.
- Change: the code. Proof: V26.

## 2. Statements that matter and that no test holds

These hold today, with three limits: line 3 fails in the case of finding 2, and its reset refs were not run apart; line
7 fails for `hint` and `kinds` (finding 9), and of the other reads only `brief` was run. For each line, a copy of the code was broken at the line given, and the related tests still passed.
Only the related files were run, never the whole suite, so a test elsewhere could still hold one. "Mine" marks the
runs I made or repeated; "reader" marks those of a subagent alone.

| # | Statement | Code | What was broken, and what still passed | If it regresses |
|---|---|---|---|---|
| 1 | The clear deletes each ledger only if it is still at the head the plan read (`docs/adr/ADR-013-*.md:237-239`). The purge does the same. | `src/tessr/recovery/clear.py:606`, `src/tessr/recovery/purge.py:300` | The leases removed. 106 tests of the clear, the purge and the convergence pass (mine). In a real race, the true code refuses `E-CLEAR-MOVED` (mine), and the broken one deletes the newer ledger (reader). | A number granted during the clear is lost, then granted again. |
| 2 | The Action judges its input `tree`, by default `HEAD` (`docs/adr/ADR-014-the-ci-gate.md:24`). | `action.yml:13`, `:49` | The default changed and the variable fixed to `default`; 27 tests of `test_action.py` pass (reader). I read the tests: they check `on-findings` in `action.yml`, never `tree`. | CI judges `main` in place of the pull request, and passes every bad one. |
| 3 | The clear's record keeps the counter of a purge's floor, of reset refs and of the clone's mark (`docs/adr/ADR-013-*.md:196-200`). | `src/tessr/recovery/clear.py:381-398` | All three dropped, in the same run as 1. Only the floor was seen to hold by a run (reader). | Purged or reset numbers are granted again. |
| 4 | A retired name of the same Entry "is never granted again" as a successor (`docs/adr/ADR-023-*.md:521-522`). | `src/tessr/registries/names.py:888-889` | The condition removed; 91 tests of four `test_names_*` files pass (mine). | A withdrawn name becomes a successor for good. |
| 5 | The hook judges unchanged files when a name is removed from a Registry's table (`docs/adr/ADR-023-*.md:1190-1192`). | `src/tessr/citations/check.py:4646` | The configuration file ignored; 86 tests of four files pass (mine). | The commit passes, and `main` turns red at the merge. |
| 6 | A Temporary registry's default policy "is never grandfathered" (`docs/adr/ADR-021-*.md:223-224`). | `src/tessr/citations/rollout.py:240` | The condition removed; 84 tests of five files pass (mine). | Lasting documents cite tasks that get closed, with no finding. |
| 7 | Every read of the MCP door waits for the first fetch (`docs/adr/ADR-022-*.md:958`). | `src/tessr/engine/engine.py:976` | Only `brief` kept; 39 tests pass, `test_mcp.py` not run (reader). | A hosted agent's first question is refused. Finding 9 is this gap. |
| 8 | `adopt` refuses a row that holds a released name (`docs/adr/ADR-023-*.md:231-232`). | `src/tessr/registries/names.py:983` | The refusal removed, in the same run as 4 (mine). | A permanent number is given to a row `check` refuses. |
| 9 | A name's number in a debt file never blocks (`docs/adr/ADR-023-*.md:1277-1278`). | `src/tessr/citations/check.py:5096` | The code made blocking; 73 tests of the naming and debt files pass (mine). | A repository that adopted with old numbers is blocked at once. |
| 10 | An ignored finding applies "with the lower of the two counts" (`docs/adr/ADR-011-*.md:16`). | `src/tessr/citations/ignore.py:163` | The count of `main` always taken; 59 tests of five files pass (mine). | A branch that lowers a count changes nothing, and nobody is told. |

## 3. Verified

Each block starts from an empty repository with a local bare remote. `…` marks a cut. Save these two files first, then
run `source setup.sh` in bash, with `tessr` of `eac7a81` on the `PATH`.

`setup.sh`:

```
export GIT_AUTHOR_NAME=T GIT_AUTHOR_EMAIL=t@example.com GIT_COMMITTER_NAME=T GIT_COMMITTER_EMAIL=t@example.com
C=.tessera/registries.toml; L=docs/lexicon.md
land() { git add -A; git commit -qm x --no-verify; git push -q origin main 2>/dev/null; }
new() { D=$(mktemp -d); git init -q --bare -b main $D/remote.git; git init -q -b main $D/w; cd $D/w
  git remote add origin $D/remote.git; echo '# T' > README.md; land; git remote set-head origin -a
  tessr init --defaults; land; tessr init; } >/dev/null 2>&1
glossary() { printf '\n[global]\nkey = "lexicon"\nprefix = "TERM"\ntitle = "Lexicon"\nfiles = ["%s"]\n\n[global.rows]\non = "table"\ncolumn = "Name"\naliases = "Aliases"\n' $L >> $C
  printf '# L\n\n| Name | Aliases | Meaning |\n|---|---|---|\n' > $L; land; tessr init; } >/dev/null 2>&1
adr() { tessr mint adr "$2" >/dev/null 2>&1; printf "# ADR-$1 — $2\n\n$3\n" > docs/adr/ADR-$1.md; }
fresh() { land; tessr system engine stop; git clone -q $D/remote.git $D/c; cd $D/c
  printf '#!/bin/sh\nsleep 3\nexec git-upload-pack "$@"\n' > $D/slow; chmod +x $D/slow
  git config remote.origin.uploadpack $D/slow; } >/dev/null 2>&1
clear() { tessr setup clear --plan > $D/plan; tessr setup clear --confirm w --digest $(sed -n 's/^digest //p' $D/plan); }
```

`door.py`, which calls the MCP door:

```
import json, os, subprocess, sys, time
META = {"io.modelcontextprotocol/protocolVersion": "2026-07-28", "io.modelcontextprotocol/clientCapabilities": {}}
door = subprocess.Popen(["tessr", "system", "mcp", "--client", "claude-code"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
def send(method, params):
    line = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": {**params, "_meta": META}})
    door.stdin.write(line.encode() + b"\n"); door.stdin.flush()
send("server/discover", {}); door.stdout.readline()
for call in sys.argv[1:]:
    start = time.time(); send("tools/call", json.loads(call))
    if os.environ.get("CLOSE"):
        time.sleep(1); print(subprocess.run(["tessr", "system", "mcp", "close"], capture_output=True, text=True).stdout.strip())
    line = door.stdout.readline()
    print("%.0f s:" % (time.time() - start), json.loads(line)["result"]["content"][0]["text"] if line else "no reply, exit %s" % door.wait())
```

**V1.** The remote declares `adr` again, and the ledger goes.

```
new; adr 1 One; adr 2 Two; land
clear; git commit -qm "Clear Tessera"; git push -q origin main            # A: the first run, landed
git clone -q $D/remote.git $D/b; cd $D/b                                  # B changes the team's mind
git revert --no-edit HEAD; git push -q origin main; tessr init; tessr retire ADR-1 --now --force
cd $D/w; git show origin/main:$C | head -1; git -C $D/remote.git show main:$C | grep adr\]
clear | head -2                                                           # A: the second run, with no git fetch
git clone -q $D/remote.git $D/n; cd $D/n; tessr init; tessr resolve ADR-1
```

```
[registries.adr]
clear: landed
deleted refs/tessera/alloc/adr
…
ADR-1	docs/adr/ADR-1.md:1-3	bytes 0-18	bound
```

**V2.** The mark holds counter 2 before the clear. The new Ledger does not.

```
new; first=$(git ls-remote origin refs/tessera/alloc/adr | cut -f1)
tessr mint adr One; tessr mint adr Two; rm docs/adr/*                     # granted, never committed
git push -q --force origin $first:refs/tessera/alloc/adr; cat .git/tessera/high-water.json
clear; git commit -qm c; git push -q origin main; clear; grep cleared $D/plan
tessr init --defaults; land; tessr init; tessr mint adr Other
```

```
create refs/tessera/cleared on origin to 355ce13d…, recording no horizon
…
created ledger adr refs/tessera/alloc/adr
ADR-1	docs/adr/ADR-1.md
```

**V3.** `check` is green before the clear. The plan ends with the first two lines.

```
new; glossary; tessr mint lexicon Gate; adr 1 One; adr 2 Two; adr 3 Three 'After ADR-1.'; land
tessr retire ADR-1 --by ADR-2 --now; git rm -q docs/adr/ADR-1.md
tessr retire --name Gate --by Portal --now; sed -i 's/| Gate |/| Portal |/' $L; land; tessr check --tree HEAD
clear; git commit -qm c; git push -q origin main; clear; sed -n '/^create/,$p' $D/plan
git revert --no-edit HEAD; git push -q origin main; tessr init; tessr check --tree HEAD; tessr mint lexicon Gate
```

```
create refs/tessera/cleared on origin to e46d20ba…, recording no horizon and the counters ADR 3, TERM 1
digest 2131ea146747c65d
…
tessr: error[E-CITE-REMOVED]: docs/adr/ADR-3.md:3:7: ADR-1 was removed from registry adr by commit 7adff7bc6b9b; …
TERM-2	docs/lexicon.md        (the name "Gate", retired before the clear)
```

**V4.** Same text, three times: before the move, after two commits, after the third.

```
new; glossary; tessr mint lexicon Engine; land
tessr retire --name Engine --by Turbine --now; sed -i 's/| Engine |/| Turbine |/' $L; land
try() { echo 'The Engine starts.' > p.md; git add p.md; tessr check --tree staged; git rm -qf p.md; }; try
sed -i 's#^files = .*#files = ["docs/lexicon.md", "docs/names.md"]#' $C; echo '# N' > docs/names.md; land
cp $L docs/names.md; echo '# L' > $L; land; try
sed -i 's#^files = .*#files = ["docs/names.md"]#' $C; land; try
```

```
tessr: error[E-CITE-NAME-RETIRED]: p.md:1:5: "Engine" is a retired name, succeeded by "Turbine", …
tessr: error[E-CITE-NAME-RETIRED]: p.md:1:5: "Engine" is a retired name, succeeded by "Turbine", …
✓ 0 findings
```

**V5.** The successor is `ADR-1`. The name written on `TERM-1` is offered.

```
new; glossary; for n in Ledger Alpha; do tessr mint lexicon $n; done; adr 1 "Use Postgres"; land
tessr retire TERM-2 --by ADR-1 --now; sed -i '/^| Alpha /d' $L; echo 'See TERM-2.' > m.md; git add -A
tessr check --tree staged; tessr resolve TERM-2
```

```
tessr: error[E-CITE-NAME-NUMBER]: m.md:1:5: TERM-2 is a number of the global registry lexicon; … expected Ledger, found TERM-2.
  next: write the name Ledger in its place
TERM-2	retired	(superseded by ADR-1 "Use Postgres", bound)
```

**V6.**

```
new; sed -i '/^\[registries.adr\]/a names = ["Decisions"]' $C; glossary; tessr status lexicon
sed -i 's/names = \["Decisions"\]/names = ["Records"]/' $C; git add -A; tessr check --tree staged
tessr retire --name Decisions --by Records --plan
```

```
  next: tessr retire --name "Decisions" --by "Records" --plan        (three times)
tessr: error[E-NAME-DUPLICATE]: lexicon#Records: the name "Records" collides with "Records", a name of registry adr, …
  next: declare another name, or remove the other declaration first; no number was allocated
```

**V7.** For `tessr fix --plan`, I ran the same with a renumbered section and a citing file with no final newline: same defect, same refusal by git.

```
new; glossary; tessr mint lexicon "Knowledge base"
printf 'The Knowledge base opens.' > a.md; echo 'The Knowledge base opens.' > b.md; land
tessr retire --name "Knowledge base" --by "Knowledge Base" --now; sed -i 's/| Knowledge base /| Knowledge Base /' $L
tessr fix name --plan --json | python3 -c 'import json,sys; sys.stdout.write(json.load(sys.stdin)["diff"])' > $D/p
cat $D/p; git apply --check $D/p
```

```
-The Knowledge base opens.+The Knowledge Base opens.--- a/b.md
+++ b/b.md
…
error: patch failed: a.md:1
error: a.md: patch does not apply
```

**V8.** With `ADR-1`, an answer that would succeed, the same run gives `E-MCP-CLOSED` and the door exits.

```
new; tessr setup agents; adr 1 "Secret merger" '## Buy the rival'; fresh
CLOSE=1 python3 door.py '{"name":"brief","arguments":{"address":"ADR-1.buy-the-rivals"}}'
```

```
closed
3 s: tessr: error[E-RESOLVE-SECTION]: ADR-1.buy-the-rivals: … (2 addressable nodes in docs/adr/ADR-1.md), …
  did you mean: brief ADR-1.buy-the-rival
                "Buy the rival"
```

**V9.** In order: `hint`, `kinds`, `brief`, `kinds` again.

```
new; tessr setup agents; adr 1 One; fresh
k='{"name":"kinds","arguments":{}}'; h='{"name":"hint","arguments":{"text":"see ADR-1"}}'
python3 door.py "$h" "$k" '{"name":"brief","arguments":{"address":"ADR-1","short":true}}' "$k"
```

```
0 s: {… "items":[],"missing":["address","name","title","near","unresolved"], … "partial_reason":"unfetched"}
1 s: {… "registries":[{"counter":null, …
2 s: {… the entry …}
0 s: {… "registries":[{"counter":1, …
```

**V10.** The last line counts the failures in the log of the engine, which was alive all along.

```
new; tessr setup agents; adr 1 One; land
python3 door.py '{"name":[],"arguments":{}}'
python3 door.py '{"name":"brief","arguments":{"address":"\ud83d"}}'; grep -c Traceback .git/tessera/engine.log
```

```
TypeError: unhashable type: 'list'
0 s: no reply, exit 1
66 s: tessr: error[E-ENGINE-UNREACHABLE]: …/engine.json: no engine answers; …
293
```

**V11.** The `node` of each answer. I read the first one in full in a second script, of the same steps.

```
new; tessr setup agents; adr 1 One '## Part one'; land
for l in '' ',"list":"cited_by"'; do python3 door.py '{"name":"brief","arguments":{"address":"ADR-1.part-one"'$l'}}'; done
```

```
"node": {"address": "ADR-1.part-one", "entry": "ADR-1", "lines": …
"node": {"address": "ADR-1.part-one", "lines": …                      (no entry)
```

**V12.** The row of `Valve` is still in the file. A File registry row in the same state prints `== text (retired) ==` and its text.

```
new; glossary; tessr mint lexicon Valve; sed -i 's/^| Valve .*/| Valve | | It opens. |/' $L; land
tessr retire TERM-1 --now --force; tessr brief TERM-1; tessr brief TERM-1 --json | grep -o '"text":"[^"]*"'
```

```
node: TERM-1 · lexicon (Lexicon) · docs/lexicon.md · retired

== cites (0) ==
…
"text":""
```

**V13.**

```
new; glossary; tessr mint lexicon "Read cache"; echo 'The Read cache.' > n.md; land
tessr brief "Read cache" --short | grep list: | head -1; tessr brief Read cache --list cited-by
```

```
list: tessr brief Read cache --list cited-by
tessr: error[E-CLI-USAGE]: tessr brief: cache is no operand of tessr brief; …
```

**V14.** The long brief shows `ADR-9 · E-RESOLVE-UNKNOWN` and `ADR-1.nowhere · E-RESOLVE-SECTION`. The short one:

```
new; adr 1 One 'See ADR-9 and ADR-1.nowhere.'; land; tessr brief ADR-1; tessr brief ADR-1 --short
```

```
== cites (2) ==
  not in a numbered document: 2
```

**V15.** `ADR-9` is nowhere in the hint.

```
new; adr 1 One; adr 2 Two; land; tessr status
tessr system hint "read ADR-1, ADR-2 and ADR-9"; tessr resolve ADR-9
```

```
- ADR-1 "One"
- ADR-2 "Two"
tessr: error[E-RESOLVE-UNKNOWN]: ADR-9: the id was never allocated in registry adr; …
```

**V16.**

```
new; adr 1 One; land; tessr status
python3 -c 'import json; print(json.dumps({"prompt": " ".join("ADR-%d" % n for n in range(1000, 1400))}))' |
  tessr system hint --hook claude-code | python3 -c 'import json,sys; d = json.load(sys.stdin)
print("notice", len(d["systemMessage"]), "note", len(d["hookSpecificOutput"]["additionalContext"]))'
```

```
notice 4019 note 990
```

**V17.** The view is empty before. It then holds the refused head, and the warning is gone.

```
new; adr 1 One; land; cp -r $D/remote.git $D/old.git; adr 2 Two; land           # old.git: an older copy of the remote
git remote add old $D/old.git; sed -i 's/^remote = "origin"/remote = "old"/' $C; git commit -qam move --no-verify
git push -q old main; git fetch -q old; git remote set-head old -a; git for-each-ref refs/tessera/fetched/old
tessr system hint "see ADR-1"; sleep 2
tessr system hint --hook claude-code --session </dev/null; sleep 3
grep -o "session's fetch.*regressed" .git/tessera/engine.log; git for-each-ref refs/tessera/fetched/old; tessr system hint "see ADR-1"
```

```
- partial: this clone has never fetched its ledgers, so no address is read here: tessr system fetch
…
session's fetch: tessr: error[E-ALLOC-REGRESSION]: refs/tessera/alloc/adr: the ledger regressed
cd46b150… commit	refs/tessera/fetched/old/adr
- ADR-1 "One"
```

**V18.**

```
new; glossary; for n in Registry "Global registry" "Bronze lamp"; do tessr mint lexicon "$n"; done; land; tessr status
for p in "is the globla registry declared?" "the bronez lamp is lit"; do tessr system hint "$p"; done
```

```
- "Registry" (name "registry")
- "Bronze lamp" (did you mean, for "bronez lamp")
```

**V19.** The partial answer, then the whole one.

```
new; for n in 1 2 3 4 5; do adr $n T$n; done; land; tessr status
printf '\n[global]\nkey = "lexicon"\nprefix = "TERM"\nfiles = ["%s"]\n\n[global.rows]\non = "table"\ncolumn = "Name"\n' $L >> $C
printf '# L\n\n| Name | Meaning |\n|---|---|\n| Gate | G. |\n' > $L; land; p="compare TERM-1 ADR-1 ADR-2 ADR-3 ADR-4 ADR-5"
tessr system hint "$p"; tessr init; tessr adopt $L; tessr system hint "$p"
```

```
- ADR-1 "T1"  …  - ADR-5 "T5"
- partial: tessr is still reading this tree's documents, so matches by name or title may be missing
…
- "Gate"
- ADR-1 "T1"  …  - ADR-4 "T4"
(+1 not shown)
```

**V20.** `ADR-1` also lacks the new field, and is spared. `b.md` came with the commit of the horizon.

```
new; printf '\n[registries.adr.shape]\nenforce = "new"\ncited_from = ["unregistered"]\n' >> $C; land
adr 1 One; land; echo 'See ADR-1.' > b.md; land; tessr check --tree default
tessr setup horizon $(git rev-parse HEAD); land
sed -i 's/^cited_from.*/cited_from = ["adr"]/' $C; printf '\n[[registries.adr.shape.fields]]\nname = "Owner"\n' >> $C; land
tessr check --tree default; tessr check --tree default --json | grep -o '"baselines":{[^}]*}'; git log --format='%h %s' | head -3
```

```
✓ 0 findings
…
tessr: error[E-CITE-FROM]: b.md:1:5: b.md cites ADR-1, … which may be cited only from the entries of adr; …
"baselines":{"adr":"269de1ee2d17b47e7ba38193cb190017462c8334"}      (the horizon, 269de1e)
```

**V21.** In a File registry, the second draft is refused `E-MINT-COUNT` (run in another script).

```
new; mkdir docs/job; touch docs/job/.k; tessr setup declare docs/job --key job --prefix JOB
sed -i '/^\[registries.job\]/a lifetime = "temporary"' $C; printf '\n[registries.job.shape]\nmax_entries = 1\n' >> $C; land; tessr init
tessr mint job A --provisional; tessr mint job B --provisional; tessr mint job C; git add -A; tessr check --tree staged
```

```
JOB-draft-6ee118-1 …  JOB-draft-6ee118-2 …
JOB-1	docs/job/JOB-1.md
tessr: error[E-SHAPE-COUNT]: … registry job holds 3 entries in the staged tree, over its shape's max_entries; …
```

**V22.**

```
new; printf '\n[[registries.adr.shape.fields]]\nname = "After"\nvalue = "addresses"\nrequired = false\n' >> $C; land
adr 1 One; adr 2 Two '**After:** ADR-001'; git add -A; tessr check --tree staged; tessr brief ADR-1 | grep -A2 'cited by'
```

```
tessr: error[E-SHAPE-FIELD]: … expected one or more addresses separated by ", " and nothing else, found "ADR-001".
== cited by (1) ==
ADR-1
  ADR-2 "Two" · docs/adr/ADR-2.md:3
```

**V23.**

```
new; printf '\n[registries.adr.document]\nkind = "markdown"\n\n[[registries.adr.document.labels]]\non = "heading"\nshape = "number"\nsyntax = "{label}. "\nrequired = true\n' >> $C; land
adr 1 One '## 1. Alpha\n\nA.\n\n## 2. Gamma\n\nG.'; land; git checkout -qb other; echo 'See ADR-1.2.' > note.md; git add -A; git commit -qm o
git checkout -q main; printf "# ADR-1 — One\n\n## 1. Alpha\n\nA.\n\n## 2. New\n\nN.\n\n## 3. Delta\n\nD.\n" > docs/adr/ADR-1.md
tessr check; tessr fix renumber ADR-1.2=ADR-1.3; land; git checkout -q other; git merge -q -m m main; tessr check
```

```
✓ 0 findings
tessr: error[E-RENUMBER-SOURCE]: ADR-1.2: no citation of this address is refused E-CITE-IDENTITY; …
tessr: error[E-CITE-IDENTITY]: note.md:1:5: ADR-1.2 cites "Gamma"; … Tessera cannot prove it is the same section; …
```

**V24.** A reader also deleted the chapter from a copy and ran the file: 26 tests passed.

```
cd <a clone of this repository>; grep -c 'user-guide\|UG-19' tests/doors/test_cli_help.py; sed -n 73p tests/doors/test_cli_help.py
```

```
0
GOLDEN = (FIXTURES / "short-help.txt").read_bytes()
```

**V25.** I ran the phase `judge` of `ci/action.sh` on a repository whose `README.md` cites `ADR-9`, never granted, and
logged each call of `tessr`:

```
::error file=README.md,line=2,col=5,title=E-CITE-UNKNOWN::ADR-9 was never allocated in registry adr
tessr check --tree HEAD --fetched
tessr check --tree HEAD --fetched --json
```

**V26.**

```
new; glossary; tessr mint lexicon Valve --alias C++
tessr mint lexicon "Read cache"; printf 'The Read\r\ncache.\r\n' > n.md; git add -A
tessr brief "Read cache" --json | grep -o '"span":"[^"]*"' | head -1
```

```
tessr: error[E-NAME-SHAPE]: lexicon#Valve: the name "C++" breaks the name grammar: …
"span":"Read\ncache"
```

## 4. Inferred, not run

- Finding 5 probably also holds for a name of another repository: `src/tessr/citations/scopes.py:1057-1066` has the same
  lines.
- Finding 7 probably also holds for the other commands that print a patch with `unified`, such as those of
  `src/tessr/engine/service.py:2667`, `:8027` and `:8135`.
- Finding 22 probably makes `tessr setup detect` propose a text field for padded addresses.

## 5. Smaller points, seen and left out of the count

- `tessr adopt` calls an Entry `bound` on an old branch when `main` has removed it and no `tessr sync` ran; `check`
  calls it removed (`docs/adr/ADR-016-*.md:21`, `src/tessr/registries/adoption.py:288-298`). Run. No number is at risk.
- The clear leaves a `CLAUDE.md` that `tessr setup agents` created and does not list it as kept
  (`docs/adr/ADR-013-*.md:171`, `src/tessr/recovery/clear.py:272-276`). Run. ADR-34 may justify keeping it, not the silence.
- The Global registry's rows are not read by the guard against false misspellings, while ADR-22 counts "a row Entry's
  row" (`docs/adr/ADR-022-*.md:248-250`). Run. The exclusion looks deliberate, so the record should state it.
- The short brief of a row written as a heading shows an outline, while ADR-10 says that a row keeps its text
  (`docs/adr/ADR-010-*.md:57`). Run. The record means table rows.
- Two shape fields named `Owner` and `Owner ` are accepted, while the guide says names are unique without their trailing
  space (`docs/user-guide-depth/014-entry-shapes.md:63`, `src/tessr/config/config.py:986`). Run. It is a guide sentence.

## 6. What this audit did not cover

- **How it was done.** Nine subagents read the thirteen records from ADR-10 to ADR-24 (`ADR-18` and `ADR-20` do not exist).
  I ran every finding again. What the subagents found to hold, I did not check again.
- **Not run:** the whole test suite, Windows and macOS, every timing and measured figure, live GitHub runs, the TLA+
  model of ADR-15, a real agent host.
- **ADR-12:** merged knowledge folders and doors on a terminal.
- **ADR-13:** no reset was applied, only planned; resets of the Global registry; publishing a Local reset.
- **ADR-16:** Temporary registries of the file kind.
- **ADR-19:** its layout tests ran, 33 passed; the two that build a wheel failed here, and the cause was not sought.
- **ADR-21:** table rows and changes of storage under the caps.
- **ADR-23:** the language server, shallow clones, and the one-time migration of section 2.5.
- **ADR-15 and ADR-24:** mostly not built, or rules for people. Only what the code or a test is said to do was checked.
