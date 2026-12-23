# Text corrections of the knowledge base: report

Branch `claude/kb-text-corrections-9ied6r`, from `origin/main` at `eac7a81f`. Every trial ran in throwaway
repositories with a local bare remote, on the build of `eac7a81f`. No product code and no test is changed.

"R1" is the report of `kb-contradiction-audit`, "R2" the report of `tessr-user-guide-test`. In the "How" column, "ran"
means I ran the command and read its output, and "read" means I read both texts.

Pull request #389 has landed the first five commits of this branch, up to `c7ca86e6`, and removed this report from
`main`. What is left to land is the ADR-34 decision of section 2: ADR-34 and UGD-17.6.1. Merged with `main` at
`1c8aa0b8`, it passes `tessr check --tree HEAD` with 0 findings; the one conflict is this file, which `main` deleted.

## 1. The four that can hurt a user

| Source | How | Correction |
|---|---|---|
| R1 1.1, after a mistaken purge | Ran the purge. The last line printed is the Horizon move, and following it gave `PLN-1` out a second time | UG-18.3, UC-6 and EX-27 name the line that begins `if this purge was a mistake`. UG-18.3 adds the push its plan prints, and warns of the line after it |
| R1 1.2, revoking a key | Ran. With the key removed from `trust.toml`, a new `tessr system mcp` still answered. After `tessr system engine stop --kb`, `E-KB-NO-PART` | KBG-3 and ADR-30: stop the engine. A new agent reaches the running engine and its old trust |
| R1 1.4, what leaves the machine | Ran `git log` on the remote's Ledger refs: a name's commit carries `Jane Private <jane@private.example>`, a number's carries `tessera@invalid` | UG-17.3 names the git author name and email of a commit that binds or changes a name. It also names the reason of a retirement, which I found on the remote and neither report lists |
| R1 1.5, the pre-commit framework's hook | Ran the real framework with `policy.adopt_on_commit = true`: the commit passed and the remote's Ledger gained the new file as number 3 | UGD-7: it adopts, as the hook of `tessr setup hooks` does |

## 2. R1, table 1 (contradictions)

| Item | How | Correction, or reason |
|---|---|---|
| 1, 2, 4, 5 | | Section 1 |
| 3, agent host admitted by a branch | not tried | Apart: owner (section 7) |
| 6, a number never given again | ran: a move of the Horizon gives `PLN-1` again | UG-18.7 and UG-17.2 state that exception |
| 7, `find --every-registry` | ran: crashes over two parts | Apart: code (section 6) |
| 8, case in `find` | ran: `cache` 3 passages, `CACHE` 1, `Cache` 0 | UG-4 and UGD-4.8.2: a word in lowercase matches any case, a word with a capital only its own |
| 9, a field not written | ran: `!=` and `!~` keep the Entry, `=` and `~` do not | UGD-4.8.3 states the exception |
| 10, several knowledge files | ran: two parts are served together | UGD-6: merged when the engine starts, `E-KB-MERGE` when they cannot be |
| 11, `--json` and `exit` | ran 17 commands with it, and read the `-h` of 45 | UG-19.4 names the five commands without it; `exit` is in `check`, `fix` and refusals |
| 12, AC-445 and the `next:` of a restore | ran: the printed line cannot be pasted | Criterion left as it is: it describes the code, and both change together. Apart: code |
| 13, a draft offline | ran with an unreachable remote: `mint`, `adopt`, `relink` and `retire --name` draft; `retire <id>` and `ledger restore` are refused `E-ALLOC-REMOTE` | UGD-17.6.1 says which. ADR-34 is decided: see below the table |
| 14, who grants a draft | ran: `tessr sync` on a drafting branch grants nothing | UGD-17.6.1 adds `tessr draft stop` |
| 15, writing a name's number | ran: `E-CITE-NAME-NUMBER` | UGD-12.9 loses four false bullets; ADR-23 is corrected in two places of its section 2.1 |
| 16, a conflict marker in a debt file | ran: `E-CHECK-CONFLICT`, exit 1 | UGD-8.2.10.2 excepts it |
| 17, a padded id | ran: `ADR-001` in prose reads as ADR-1 | UG-8.1: write it unpadded, and it is read by default |
| 18, the export's policies | ran all four `dangling` values and both `foreign_broken` values | KBG-1 lists them all; AC-332 loses "the exporter refuses `redact`" |
| 19, a shape's own commit | ran: a tightened shape is judged from the staged tree | ADR-21 follows ADR-8.2. Its sentences on `enforce = "new"` are apart (section 8) |
| 20, the unfinished verdict | ran: no tick, exit 1 | ADR-8 gives the verdict of ADR-26.2.13. The later table of old and new messages is left: it is history |
| 21, `sync` and the label heading | ran: the heading stays `ADR-draft-…` | AC-339 marks that clause `(decided, not built)` |
| 22, "never fetches" | ran in a fresh clone: `status` and `check` fetch; the hook fetches when refused for nothing else | UG-17, UGD-9, UGD-17, AC-76, ADR-2, ADR-8, and ADR-26 in four places |
| 23, a reset of the Global registry | ran `tessr ledger reset lexicon --plan`: accepted | UGD-20 and ADR-23 in two places |
| 24, declaring the root folder | ran `tessr setup declare . --key root --prefix RT --plan`: accepted | UGD-20. ADR-26 already amends itself and AC-318 does not name the root: both refuted. The catalogue's text is code |
| 25, `find` above a clone | ran: `E-ROOT-WRITE` | ADR-37 decides it and the code lacks it. Apart: code |
| 26, how many hooks | ran: three are written | UG-7.5, and UGD-20 for `post-merge` |
| 27, a draft with no Ledger | ran: the draft works | Apart: another branch rewrites that paragraph |
| 28, no Default branch recorded | ran: `brief`, `resolve` and `find` answer; `check`, `status` and `mint` refuse | UG-1.2 |
| 29, an unknown Citation in a declaring commit | ran: exit 1, `E-CITE-UNKNOWN`. Once landed: exit 2, `E-CHECK-LEDGER` | UGD-7.1.19 in two places, ADR-5 |
| 30, `sync --digest` | ran: the option exists, `E-SYNC-MOVED` | ADR-26 in five places, by ADR-34.2.9 |
| 31, Local mode's Default branch | ran on another branch with `main` held: `main` is written | AC-304 refers to AC-272, for the missing HEAD too |

**ADR-34, decided.** Its two sentences disagreed on what a drafted act reads. The rule kept: a drafted act reads the
view as last fetched, except `tessr retire <id>` and `tessr ledger restore`, which read the remote first. Why: a draft
promises that nothing it runs *writes* what others share (RUL-186), and a read shares nothing; RUL-207 forbids the
remote to a draft mint alone; and AC-305 has a retirement judged on the Default branch as it is now. It is what the code
does, so neither code nor criterion changes.

## 3. R1, table 3 (marks)

| Mark | How | Result |
|---|---|---|
| ADR-36, ADR-26 (`find`) | ran, in a clone and over a file | Corrected; `--follow` stays not built |
| ADR-26 (`status` before convergence) | ran: works | Left: `contract/ledger-trust-2` rewrites that passage |
| ADR-32, the release workflow | read `.github/workflows/release.yml`: it holds a `publish` job | Corrected |
| ADR-30 and two criteria, `identity` | ran: equal to the SHA-256 of `manifest.json` and to `kb verify`, and the manifest is written beside | Three marks removed |
| ADR-23, `tessr ledger restore` | ran | Corrected |
| ADR-5; ADR-8, three places (directives, `candidates`, the staged restore) | ran each | "not built" removed; "to sign" kept |
| ADR-8, three places on an absent Ledger | ran: they work | Left: `contract/ledger-trust-2` rewrites them |
| AC-505 | ran its main clauses: they work | Left: no test cites it, and the suite refuses an unmarked criterion with no test. Apart: code |
| AC-17 | read its test, which covers the clause | Mark removed |
| AC-414, AC-235 | ran: the described answers are not given | Those clauses marked `(decided, not built)` |

## 4. R1, table 4 (smaller contradictions)

| Item | How | Correction |
|---|---|---|
| ADR-23, `--provisional` on a name | ran: it writes the row | *Replaced* by ADR-34.2.9 |
| UGD-4, `--heading` | ran: the parts under it are kept | Corrected |
| UG-19, one engine per clone | ran: two working trees, two process ids | "per working tree" |
| AC-93, five tools | ran `tools/list`: nine | Corrected, with the endpoints |
| ADR-1, `set-head` before any verb | ran (item 28) | Corrected |
| AC-328, a card's `reason` | ran: the card holds none | `reason` struck |
| AC-17, the registries | read the configuration and the test | The nine real prefixes; `audit` and `tasks` leave the text |
| UGD-14, `--changed` | ran: every row of a changed File registry is judged | Corrected |

## 5. R2 (a stranger follows the guide)

| Item | How | Correction, or reason |
|---|---|---|
| Schema bump, frictions 1 and 3 | not tried | Apart: another branch |
| Enter at `init`, friction 2 | ran: the default is `[judge]` and nothing is declared; an unnumbered folder beside a recognised one is not mentioned | UG-1.2 says both |
| Plain `tessr check`, friction 4 | ran: a new `notes.md` is not read before `git add` | UG-7.1 |
| The hook's own fetch | ran with one finding, then with two kinds | UG-7.2 |
| The ignore item | ran: the item landed first, the finding's first commit passed | UG-7.3 |
| Case in `find`; the padded id | | Items 8 and 17 of section 2 |
| `import` in `tools/list` | ran: absent in a clone | UG-6.4 |
| `git fetch` and the ledgers, friction 11 | ran: after sharing a Local mode project the fetch lines are missing, and `tessr setup hooks` writes them | UG-17.4 adds that step. The sentence at line 15 is another branch's |
| A remote is needed | read | UG-1.2 points to UG-17.4. README refuted: that line introduces the four commands below it, which push, and the next paragraph covers an empty remote |
| Undeclared prefix, friction 5 | ran: `DCE-1` gives no finding | UG-8.1 |
| `schema = <schema>`, friction 6 | ran: `tessr init --plan` prints `schema = 15` | UG-15.3 says where to read the number |
| The upgrade command, friction 8 | read | UG-1.6 prints it whole. I did not run it |
| `status` and new debt, friction 12 | ran: 1 finding before the push, 2 after | UG-2.3 |
| A configuration change judges every file, friction 13 | ran: refused for an old file | UG-2.3 |
| The `rulings` block, friction 15 | ran the new block: `valid (worktree)` | UG-12.5 prints it whole |
| Frictions 7, 9, 10, 14, 16 | ran each | Apart: code |

## 6. For the code

Each was reproduced on the build of `eac7a81f`, except where the row says "read".

1. `tessr find --every-registry cache`, in a knowledge folder of two parts: `KeyError: 'ledger_digest'`,
   `src/tessr/doors/cli.py:2535`. With one part it works.
2. `tessr ledger restore <id>` on a branch prints `next: git add .tessera/moves && git commit -m "Restore …", then land
   that commit on main (merge or pull request)`: a shell cannot run it. `src/tessr/engine/service.py:10302`. ADR-26 writes
   the form `; land that commit on main`. AC-445 changes with it.
3. The catalogue's text of `E-DECLARE-PATH` still refuses "the root of the working tree":
   `src/tessr/foundation/errors.py:103`. `tessr setup declare . --key root --prefix RT --plan` is accepted.
4. `tessr find` in a folder above its clone is refused `E-ROOT-WRITE`; ADR-37 decides that it is served.
   `FOLDER_READS`, `src/tessr/doors/cli.py`.
5. `tessr brief "<name of two words>"` prints a `list:` line with the name unquoted; pasted, it is refused.
6. `tessr mint adr "Use queues"`, where the only Registry is `decisions` and there is no Global registry: `next: declare
   one: tessr setup declare docs/lexicon.md --global`. It should offer the keys that exist.
7. `tessr setup declare docs/terms.md --global`, then `tessr mint lexicon Door` before landing: "this project declares
   no global registry", and its `next:` is refused `E-DECLARE-TAKEN`, whose own `next:` is the same mint. A loop.
8. `tessr setup declare docs/specs --prefix SPEC`, then `tessr adopt docs/specs --plan` before landing: the `next:`
   proposes to declare it again with the prefix `SPECS`.
9. `tessr mint adr two words`: the `next:` is `tessr mint --help` and does not say to quote the title.
10. AC-505 works and is marked not built. A test that cites it would let the mark go.
11. Decided and not built, now marked: the label heading at `sync` (AC-339), a prefix or a name not landed yet
    (AC-414), the code span of a padded lookalike (AC-235).
12. Read, not run: the `tessera` server of `.mcp.json` did not start in my session, because it reads schema 14 and `main`
    is at 15.

## 7. For the owner

1. R1, table 1, item 3: a branch can admit an agent host in a clone that lacks the Default branch.
2. R1, table 2, whole, untouched: RUL-197.3, RUL-59, RUL-174.2, RUL-111 with RUL-2, RUL-11 and RUL-17, RUL-153.11,
   RUL-26, RUL-150.6, RUL-125, RUL-151.1, RUL-177.1. AC-17 now describes this public repository alone, which touches the
   last one: say so if you want the private half's registries named there.
3. Amendments of ADR-5, ADR-8 and ADR-26 are still marked "to sign" and are built.

## 8. Left to other branches

- `contract/ledger-trust-2`: who starts a Ledger (UGD-3.1.1), three marks of ADR-8 and one of ADR-26.
- `contract/dated-places-2` and `contract/dated-places-guides`: `enforce = "new"` in ADR-21 and UGD-14.
- `contract/first-question` and `contract/ledger-trust-2`: the paragraph at line 15 of UG-17.
- The schema upgrade: UG-15.5, and frictions 1 and 3.

A trial merge of this branch with each of ten open branches gives the same number of conflicts as `main` gives without it.

## 9. Verified: commands and outputs

```
$ tessr check --tree HEAD                    (this branch, in a full clone)
✓ 0 findings                                                                    exit 0
$ python3 tools/guide_replay.py                                  21 chapters run, 0 difference(s)
$ python3 tools/guide_replay.py --directory docs/user-guide-depth    19 chapters run, 0 difference(s)
$ python3 tools/manual_replay.py EX-027-tessr-ledger-purge.md        1 entries run, 0 difference(s)
$ pytest tests/doors/test_cli_explain_cases.py tests/doors/test_manual.py
         tests/foundation/test_errors_catalog.py                     737 passed
$ pytest tests/system/test_criteria_coverage.py tests/system/test_agent_drafting_docs.py    56 passed
$ pytest tests/system/test_dogfood.py        (in a full clone)       15 passed
```

In this session's own checkout, `test_dogfood.py` gives 2 failures and 8 errors: git answers "shallow update not
allowed", because the checkout is shallow. The full clone has none of them.

The trials behind the corrections, shortened:

```
$ tessr ledger purge plan --confirm plan --digest …      (its last two lines)
if this purge was a mistake: declare plan again, then tessr ledger reset plan --plan --include a0cea31c…
next: to number PLN from 1 again, move the horizon …
$ git log refs/tessera/alloc/lexicon                     (on the remote)
Jane Private <jane@private.example> | Mint TERM-1        (the same author on a retirement and a restore of the name)
$ git commit -m new                                      (pre-commit framework, adopt_on_commit = true)
tessr check..............................................................Passed
$ git show refs/tessera/alloc/adr:entries                (on the remote, after that commit)
3	active	new.md	e65f941e…
$ tessr check --tree staged                              (a declaring commit whose NT-1 cites NT-9)
tessr: error[E-CITE-UNKNOWN]: docs/note/NT-1.md:3:5: NT-9 was never allocated in registry note   [exit 1]
$ tessr check --tree default                             (once landed)
tessr: error[E-CHECK-LEDGER]: refs/tessera/alloc/note: …                                         [exit 2]
```

## 10. Inferred, not verified

- UG-1.6: that `uv tool install git+…@<commit>` replaces an installed release.
- The release workflow publishes: I read the file and saw no run of it.

## 11. Not covered

- The full test suite: only the tests of the guides, the manual, the criteria, the error catalogue and the dogfood.
- A machine other than this Linux container; a real GitHub remote; an editor.
- The hard sentences of R2, which are true, and any contradiction the two reports do not list.
