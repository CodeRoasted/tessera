# Does the code do what ADR-25 to ADR-38 say?

Audit of `main` at `eac7a81`, 2026-12-23. Nothing was corrected.

**Result.** 37 findings are proved: 30 in table 1, the most harmful first, and 7 on the editor and the folder above a
clone in section 2. Six more were run by one reader and not run again by me.
The first five to correct:

- Number 1: `tessr fix` rewrites a correct citation of another repository's section into a wrong one.
- Number 2: the plan that an owner approves lists no drafted name, and its digest does not cover them.
- Number 3: `tessr sync` crashes after it has pushed the number, when a citing file is not UTF-8. `tessr fix` crashes too.
- Number 4: a merge conflict that opens a code fence passes `check` and the commit hook.
- Number 5: after a mistaken purge, following each `next:` goes round in a circle.

**Security.** Three more findings, A to C in section 3, touch security: a `next:` line that runs a command hidden in a
branch's name, exported views that leak what they withhold, and control characters in completion. They were first held
back under `SECURITY.md`, and are published here with the owner's agreement.

How to read the table:

- `ADR-26:1099` is line 1099 of the record's file, `docs/adr/ADR-026-*.md`. Code paths start at `src/tessr/`.
- **Proof** names the trial in section 4. I ran every trial of table 1, of section 2 (V17) and of section 3 myself.
- **Change** says which side should change, with what I looked for that could have explained the finding away.
- I left out what `REPORT.md` of `claude/kb-contradiction-audit-6bn34a` holds.

## 1. The findings

| # | The record says | What the code does | Who is hurt | Change | Proof |
|---|---|---|---|---|---|
| 1 | “A foreign section is resolved as it stands at the tip; a move the foreign `.tessera/moves` records is read only to propose a fix” (ADR-33:296) | `citations/scopes.py:913` calls `section_move` before it looks whether the section exists. Any line of the Moves file with that source gives `E-CITE-STALE`, though the docstring (`:1024`) says “None when … the section still stands where it is cited”. | Every repository that cites one whose sections were shifted. The right citation is refused, and `fix` moves it one section further at each run, until it is wrong and green. | Code. AC-431 and `tests/citations/test_scopes_renames.py` cover only a source that is gone. | V1 |
| 2 | “`tessr sync --plan` lists every grant in order with the id it would get” (ADR-34:477); “applies that plan alone, or is refused `E-SYNC-MOVED`” (ADR-34:601) | `engine/service.py:5816` binds the drafted names, which the plan (`_sync_plan`) never holds. Bare `tessr draft stop` then finds nothing to write (`:5923`). | The owner approves a digest, and names never shown are bound for good. With names alone, under `policy.draft = "all"`, `draft stop` says “nothing to validate” and the branch stays red. | Code. I found no text or test that exempts names. | V2 |
| 3 | “every Citation sync rewrites follows the grant it made” (ADR-26:475) | `citations/citations.py:1406` decodes the citing line as strict UTF-8, after the Ledger push, one file at a time (`engine/service.py:6503`). | Anyone with one old latin-1 `.md` file that cites the draft. The number is spent and shared, the tree is half rewritten, and `sync` and `fix` crash at each run. | Code. `sync --plan` lists the rewrite and exits 0. Tests cover only the file of the Entry itself. | V3 |
| 4 | “**`check` refuses a conflict**, `E-CHECK-CONFLICT`, exit 1, in every tree” (ADR-26:1099) | `citations/citations.py:594` looks for markers in the prose left once code is removed. A fence that opens inside the conflict hides `=======` and `>>>>>>>`. | A team whose two branches change one fence's language. The markers land through `check`, the hook and `check --tree HEAD`. | Code. ADR-26:1101 exempts a conflict shown inside a code block, not one that opens a block. | V4 |
| 5 | “Every `next:` runs as printed, from the state its finding describes” (ADR-26:2227); “that command, corrected, as it was typed” (ADR-26:2514) | `registries/ledger.py:1168` names a reset that `engine/service.py:2030` refuses until the declaration lands. The hook refuses to let it land. The rebuilt command (`:10433`) also loses `--include`. | Whoever purged the wrong Registry while its documents still state their numbers. The way out left open is to renumber them. | Code. `tests/recovery/test_purge_undo.py` commits with no hook. The other audit's number 1 recommends this same line, so that correction is not enough. | V5 |
| 6 | “**unverified**: the scope was never fetched, or not since its table was added” (ADR-33:293) | The store is keyed by the scope's name and keeps no URL. Only a fetch deletes it (`citations/scopes.py:499`). | A team that points a scope at another repository: green against the old one on each desk, red in a fresh clone, with no notice. | Code. AC-428 covers a URL that does not answer, and prints a notice. | V6 |
| 7 | “`✓ 0 findings` is printed, and exit 0 given, only where a commit of those bytes passes” (ADR-26:842) | `citations/check.py:4899` counts every unregistered file as adoptable. | Users of `policy.adopt_on_commit`: green, then the commit is refused `E-ADOPT-NUMBER-TAKEN` or `E-ADOPT-DUPLICATE`. | Code. I left out the case of a remote that does not answer, which ADR-5 accepts. | V7 |
| 8 | “the commit a declaration names holds the documents it adopts” (ADR-26:1816) | In a repository with history, the commit that `setup declare` prints is refused `E-CHECK-LEDGER` when the folder holds an untracked, unnumbered document. | The main use of the command. The refusal's `next:` leaves the document out of the commit, which is the harm that ADR-26:1820 describes. | Code, and one of AC-299 and AC-135, which cannot both hold here. `tests/registries/test_adoption_first_configuration.py:1001` reads the line and never runs it. | V8 |
| 9 | “each with mode 0755” (ADR-26:1129) | `engine/service.py:3442` compares bytes and never the mode. A hook at 644 is reported `unchanged`. | A clone believed to be gated. Git skips the hook, and a commit that `check` refuses goes through. | Code. The one test of the mode follows a first write. | V9 |
| 10 | “**A scope a Citation writes never names another part than its target.**” (ADR-38:131) | `kb/merge.py:321` makes the test before `:332` narrows the targets to the part at the cited commit. | A reader of a merged file: `lib::ADR-1` is bound as verified to `old::ADR-1`, while `brief lib::ADR-1` gives the text rewritten since. | Code. AC-573 renames only the later exports. | V10 |
| 11 | “the scope fetched and no candidate matching” is refused (ADR-33:513) | `citations/naming.py:324` reports nothing when a declared name begins the text and the whole-word rule rejects it. | An author who writes `lib::Ledgers` for `Ledger`. It was listed as unverified before the fetch, and vanishes after it. | Code, for that rule. AC-434 states only the limit of `pub::Ledger-2`. | V10 |
| 12 | “A file refused is left out, and every answer's `knowledge_base` names it in `refused`” (ADR-30:1056) | `engine/kbservice.py:303` reads each file unguarded. An `OSError` ends the import. | A deployment where one `*.kb.zip` is unreadable: every read answers `E-ENGINE-INTERNAL`, the good files included. An export is written with mode 600, so a copy served by another user meets it. | Code. An unreadable trust file has a refusal and a test; a knowledge file has neither. | V11 |
| 13 | “**A scope no part has** is refused `E-KB-NO-PART`” (ADR-38:214) | `engine/kbservice.py:152` joins the parts' scopes, which hold `None` for a file with no scope. | A reader of one file with no scope: any scoped argument gives `E-ENGINE-INTERNAL`. | Code. | V10 |
| 14 | “export both files again” is the `next:` of two files that disagree about one commit, for which ADR-38:179 says “a commit id names its tree and its whole history” | `retire --now` changes a Ledger with no commit, and the digest holds the state (`kb/merge.py:365`). Exporting again changes nothing. | Whoever deploys the two files: refused `E-KB-MERGE`, and the engine serves nothing. | The `next:`, which must name `tessr system fetch` first. Whether to refuse at all is the owner's call. | V10 |
| 15 | The import names what changed: “naming both commits” (ADR-38:168) | `doors/cli.py:3523` prints the null fields. The text form of `brief` never reads `across`. | A person or an agent on the command line reads `lib::ADR-1 · None · no file in this tree · None`, and `cited by (0)` where `--json` lists a citer. | Code, or a sentence that says the text omits it. | V10 |
| 16 | “answer a foreign Address from the scope's store” (ADR-33:375) | `citations/scopes.py:1222` adds the scope to the message, not to the `next:`. | An agent told to do every `next:`: after `brief lib::ADR-1.3`, it is sent to `tessr brief ADR-1`, another document, in its own repository. | Code. `check`'s refusals are right. | V10 |
| 17 | “`tessr setup detect` refuses `E-DETECT-MIXED`, writing nothing” (ADR-26:1863) | `engine/service.py:9579` returns early for a change of `exclude` or `[policy]` alone, as if nothing were in flight. | Its user: `check` passes before, and `detect` writes a change that is refused `E-CHECK-FORM`. | Code. | V12 |
| 18 | Every `next:` runs as printed (ADR-26:2227) | `recovery/clear.py:327` keeps a hook in the form that `setup hooks` recognises. That hook refuses the printed `git commit -m "Clear Tessera"`, and its `next:` restores the configuration. | A project with its own hook cannot finish a clear from the printed lines. | Code: name the kept hook before the `next:`. | V12 |
| 19 | `setup declare` writes `[project]` and `[allocator]` “as the draft writes them” (ADR-26:1746) | `engine/service.py:9727` builds the header with no scope. `init` passes one. | A repository first set up by `setup declare` cites no scope and is cited by none, with no word of it. | Code. | V12 |
| 20 | Every `next:` runs as printed (ADR-26:2227) | Paths are written from the root (`engine/service.py:2574`), and `operand` (`foundation/errors.py:1442`) does not guard a leading `-`. | Anyone in a sub-folder: the `git add` of `fix` and `setup agents` fails. So does one for `-x.md`. | Code, or a rule in the record that these lines run from the root. | V13 |
| 21 | “then, when it wrote a file, `next: git add <each file it wrote>`” (ADR-26:397) | A second `fix` writes nothing and prints no `next:`. The hook's own `next:` is `tessr fix`. | An agent that missed one line goes round: hook, `fix`, hook. | Both. `setup agents` already prints from the state, not from the run. | V13 |
| 22 | “once the configuration is committed on the branch checked out, the `next:` is its landing alone” (ADR-26:142) | `engine/service.py:10323` reads `git status`, which lists no ignored file. | A repository that ignores `.*`: `init` prints `git push origin main && tessr init` for ever. | Code. | V13 |
| 23 | “its `next:` is the landing of ADR-26.2.19's table” (ADR-32:518), for a key declared and not landed | `engine/service.py:2028` looks at the working tree's registries, not at its `[global]`. | Whoever has just declared names: `mint lexicon` says `setup declare --global`, which is refused and says `mint lexicon`. | Code. | V14 |
| 24 | “one row for the Registry and for each written filter, with the entries, parts and passages it left” (ADR-36:261) | `citations/find.py:730` and `:898` count numbers, so `ADR-1` and `NT-1` count as one Entry. | Readers of `find --every-registry`. The hits are right. | Code. | V14 |
| 25 | A query is refused `E-FIND-BUDGET` when its work passes 67 108 864 (ADR-36:243) | The dry run (`citations/find.py:802`) counts no heading below a heading. | Everyone who shares the engine: a pattern counted at 6 063 ran 105 714 491 steps, 28 s. It takes a large pattern and many nested headings. | Code. | V14 |
| 26 | “A passage longer than the hit limit is cut to whole lines around its first matching line” (ADR-36:354); “the Registry's numbers ascending, then the document's bytes” (ADR-36:326) | `citations/find.py:933` keeps the start of a long line, so the match can be cut out. `:1025` sorts by part, then by place. `:488` drops `--tree` from the `next:`. | Agents that read a hit without its match, lines in the order 5, 9, 7, or a second page from another tree. | Code. A docstring shows that the cut of a long line is chosen; the record does not say it. | V14 |
| 27 | “For a file first listed behind the horizon, D_f is the horizon” (ADR-26:3812); “Nothing resets it” (ADR-26:3810) | `citations/check.py:5228` takes no horizon, and a moved file's adoption is not kept as its first. | Readers of `+n since adoption`: `+1` where the record gives `+0`, and `+0` where it gives `+2`. | Code. | V15 |
| 28 | “one tree gives one draft, byte for byte” (ADR-26:3992); “The first line of `check`'s standard output is its verdict” (ADR-26:805); “**`tessr status`** prints what it prints today” (ADR-26:336) | Names and texts that are not UTF-8 are not handled: `foundation/wire.py:630`, `registries/agents.py:493`. | One tracked image named in latin-1 stops `init`. One such `.md` makes `check` hang 35 to 48 s, then exit 2 without naming it. A latin-1 `llms.txt` stops `status`, `init` and `setup agents`. | Code. No text speaks of such names. | V15 |
| 29 | “**`retire --plan` works for every form**” (ADR-26:2361), and reads the remote (ADR-26:2316); “Built without the apply line, the plan is a dead end” (ADR-26:2684) | `engine/service.py:7497` plans `retire --name` on the local view. `doors/cli.py:3724` prints no apply line for the plan of a name. | Whoever shows a plan for approval: exit 0, then `E-NAME-TAKEN`. The plan of `adopt docs/lexicon.md#Gate` ends on nothing. | Code. For `mint <global> --plan`, ADR-26:2355 says “unchanged”, so the owner chooses. | V16 |
| 30 | A Ledger ref that holds no Ledger commit: “no other Registry is refused for it” (ADR-34:262); “no way back is a hand-made push with `--force`” (ADR-34:26) | When the ref holds another Registry's Ledger, `registries/ledger.py:1036` names a push that git rejects, and `recovery/reset.py:233` refuses the reset. | Whoever mistypes one recovery push. Mints of other registries stop too. | Code, or state the limit: the record speaks of “no Ledger commit”, and this is one, of another Registry. | V16 |

## 2. The editor and the folder above a clone

| | The record says | What the code does | Who is hurt | Change |
|---|---|---|---|---|
| a | “**A clone is served when it is a folder's own clone or lies below a folder**” (ADR-25:16) | `doors/lsp.py:813`: git gives the real path, `relative_to` fails, and the document is served nothing. | A window opened through a symbolic link: no colour, hover or diagnostic, while the log says “served”. | Code |
| b | “no token is red without its reason in the Problems list” (ADR-25:251) | `doors/lsp.py:1305` counts the Ledger refs, not `refs/remotes`. | After `git fetch` brings a stricter policy: a red token and no message until the next key. | Code, and ADR-25's list of paths |
| c | The same sentence, ADR-25:16 | `doors/lsp.py:740` keeps “no clone here” for the life of the server. | A buffer opened in a folder not yet on disk stays silent until a restart. | Code |
| d | “every error located at a Citation covers it whole” (ADR-25:260) | `citations/check.py:4840` leaves foreign Citations out, so the range is empty: `4` to `4`. | A reader who points at `zed::NOTE-12`. I ran it for `E-CITE-SCOPE` alone. | Code |
| e | It judges the open buffers “after any change of its working tree or of a buffer” (ADR-25:208) | `doors/lsp.py:1321` no longer knows a clone whose configuration left the disk. | After a checkout older than Tessera, old errors stay until a save. | Code |
| f | “is promised never to touch the network” (ADR-25:239) | With no recorded remote HEAD, `config/config.py:1897` runs `git ls-remote`, and a silent answer is not kept. | A clone with no recorded HEAD and a silent remote: 5 s at each edit. | The record for the promise, which ADR-1's amendment of 2026-12-15 replaced; the code for the wait |
| g | “its `next:` line is the same command run in the clone” (ADR-37:97) | `doors/cli.py:1303` repeats the words as typed, though the answers write paths from the folder. | An agent that copies `widget/docs/notes.md`: `cd widget && tessr fix widget/docs/notes.md` is refused. | Both |

## 3. The security findings

| | The record says | What the code does | Who is hurt | Change | Proof |
|---|---|---|---|---|---|
| A | “Every operand of a command a `next:` line writes is fixed text or a value that passed this section's checks” (ADR-29:279) | `recovery/clear.py:547` and `:583`, and `registries/converge.py:849`, print the names of the remote and of the Default branch unquoted. So do `registries/names.py:652` and `:678`, which I only read. `init` quotes the same names. | Whoever pastes the line, and first an agent told to do every `next:`. The attacker must control the name of the Default branch or of the remote. | Code: `operand()` at each place. I found no hostile name in the tests of these lines. | V18 |
| B | “no judged Citation, link, title, path or count of a withheld node survives” (ADR-30:652); “what a view withholds changes no byte of its file” (ADR-30:613); the gate “reads every link destination outside code” (ADR-30:642) | `kb/view.py` cuts a shown node's own title, not its copies: `equal_titles` (`:352`) and the title of a retired Entry's card (`:254`) keep a withheld file's path. A section's `line` is copied (`:181`), which gives the length of a withheld one. The gate matches a name on one line only (`:570`) and reads no autolink (`documents/markdown.py:1643`). | Whoever publishes a view of private documents. `block`, the default, leaks too. | Code. ADR-30:1208 says that no policy judges an external URL, which ADR-30:640 replaced: correct it. `tests/kb/` checks only the addresses in `equal_titles`. | V19 |
| C | “any other control character in a description is written as one space” (ADR-31:95) | `doors/completion.py:28` replaces U+0000 to U+001F and U+007F, not U+0080 to U+009F. | A user who completes over a hostile title. I saw the raw bytes, and no effect on a real terminal. | Code. The test uses a tab alone. | V18 |

## 4. Verified

Every trial ran in a throwaway repository with a local bare remote, with `tessr 0.1.0.dev6+unreleased`, build
`aa82d72767af`, Python 3.13.18, on Linux. Output is cut with `…`. Each block starts from this set-up; `init_adr` gives
a landed Registry `adr`, and `land` is `git add -A; git commit -qm x; git push -q`.

```
export T=$(mktemp -d); export HOME=$T GIT_CONFIG_GLOBAL=$T/gc; git config --global user.name T
git config --global user.email t@example.invalid; git config --global init.defaultBranch main
git init -q --bare $T/r.git; git clone -q $T/r.git $T/c; cd $T/c
git commit -q --allow-empty -m root; git push -qu origin main; git remote set-head origin main
init_adr() { mkdir -p docs/adr; echo '# One' > docs/adr/ADR-001-one.md; land; tessr init --defaults; land; tessr init; land; }
```

**V1. A foreign section.** Repository `num` holds `ADR-1` with sections Alpha, Beta and Gamma. `app` declares
`[scopes.num]` and cites `num::ADR-1.1` (Alpha). `num` inserts a first section, rewords the others, and records the
shift with `tessr fix renumber ADR-1.1=ADR-1.2 ADR-1.2=ADR-1.3 ADR-1.3=ADR-1.4`; its own check is green. In `app`,
after `tessr system fetch`:
```
$ tessr brief num::ADR-1.2      node: ADR-1.2 "Alpha"
$ tessr check; tessr fix        E-CITE-STALE … ADR-1.1 moved to ADR-1.2      -> num::ADR-1.2   (right)
$ tessr check; tessr fix        E-CITE-STALE … ADR-1.2 moved to ADR-1.3      -> num::ADR-1.3
$ tessr check; tessr fix        E-CITE-STALE … ADR-1.3 moved to ADR-1.4      -> num::ADR-1.4
$ tessr check                   ✓ 0 findings
$ tessr brief num::ADR-1.4      node: ADR-1.4 "Gamma"
```

**V2. The validation's plan.** A numbered Registry `decisions` and a Global registry `lexicon`, landed.
```
$ git switch -qc feat; tessr draft start; git add .tessera; git commit -qm d; tessr mint decisions Second
$ D=$(tessr draft stop --plan | sed -n 's/^digest //p'); tessr mint lexicon Portal; tessr draft stop --plan
would grant DEC-draft-aa5e14-1 -> DEC-2 …
digest 6fafe4cd3867214e                      (the same digest as before Portal; Portal is not named)
$ tessr draft stop --digest $D
granted DEC-draft-aa5e14-1 -> DEC-2 …
bound "Portal" to TERM-3                     exit 0
```
With `policy.draft = "all"` landed, and a name alone drafted and committed:
```
$ tessr draft stop              drafting: nothing to validate; …          exit 0
$ tessr check --tree HEAD       error[E-NAME-UNREGISTERED] … "Portal"     exit 1
```
`tessr draft stop --digest <digest of the plan>` is the way out today, by a reader's run.

**V3. A citing file that is not UTF-8.** After `init_adr`:
```
$ ID=$(tessr mint adr Two --provisional | cut -f1)
$ echo "See $ID." > a.md; printf "caf\xe9: see $ID.\n" > latin.md; echo "See $ID." > z.md; git add -A
$ tessr sync --plan             would rewrite … a.md:1:5 / latin.md:1:11 / z.md:1:5       exit 0
$ tessr sync                    error[E-ENGINE-INTERNAL] … (its effect may be partial)   exit 2
$ git --git-dir=$T/r.git log --format=%s -1 refs/tessera/alloc/adr       Mint ADR-2
$ head -1 a.md z.md             See ADR-2.   /   See ADR-draft-ad8c81-1.
$ tessr sync; tessr fix         error[E-ENGINE-INTERNAL], both
```

**V4. A conflict that opens a fence.** With the hooks installed and `docs/f.md` holding a block opened by three
backquotes and `py`, one branch changes `py` to `js`, the other to `ts`:
```
$ git merge side                CONFLICT (content): Merge conflict in docs/f.md
$ git add docs/f.md; tessr check           ✓ 0 findings       exit 0
$ git commit --no-edit                     [main 84d337a]     exit 0
$ tessr check --tree HEAD                  ✓ 0 findings       (HEAD holds <<<<<<< HEAD, =======, >>>>>>> side)
```

**V5. A purge undone.** A Registry `notes` whose `NOTE-1` is retired, its file kept; its tables removed and landed;
the hooks installed.
```
$ tessr ledger purge notes --confirm notes --digest …
if this purge was a mistake: declare notes again, then tessr ledger reset notes --plan --include c0dfe816…
$ tessr setup declare docs/notes --key notes --prefix NOTE; git add -A; git commit -m back
error[E-CHECK-LEDGER] … next: if the purge of notes was a mistake, put its ledger back: tessr ledger reset notes --plan --include c0dfe816…; else rename …
$ tessr ledger reset notes --plan --include c0dfe816…
error[E-MINT-REGISTRY] … next: git add … && git commit … && git push origin main && tessr ledger reset notes --plan
$ (that line, pasted)           error[E-CHECK-LEDGER], as above
```
A reader found a way out: `git push origin <head>:refs/tessera/alloc/notes`, then `tessr system fetch`.

**V6. A scope at another URL.** `app` cites `lib::ADR-1`, fetched. It lands the removal of `[scopes.lib]`, then lands
the table again with the URL of `other.git`, which holds no `ADR-1`.
```
the member's clone    $ tessr check    ✓ 0 findings … scope lib at 3b2369220898 (the old repository)     exit 0
a fresh clone         $ tessr check    error[E-CITE-UNKNOWN] … lib::ADR-1 … in scope lib at 7ee3ba6479d2   exit 1
```

**V7. A green check, a refused commit.** `[policy] adopt_on_commit = true`, landed.
```
$ echo '# Other' > docs/adr/ADR-001-other.md; tessr check
✓ 0 findings (1 untracked file checked) … the commit hook adopts 1 candidate of this tree      exit 0
$ git add -A; git commit -m c              error[E-ADOPT-NUMBER-TAKEN]     exit 1
```
Two new files `ADR-007-p.md` and `ADR-007-q.md`: the same, with `E-ADOPT-DUPLICATE`.

**V8. A declaration with an untracked document.** `notes/old.md` landed, `notes/new.md` untracked:
```
$ tessr setup declare notes --prefix NOTE
next: git add .tessera/registries.toml notes && git commit -m "Declare Tessera registries" && git push … && tessr init
$ (its first two commands, with the hooks installed)
error[E-CHECK-LEDGER] … found notes/new.md, a candidate of notes its initialisation does not adopt.      exit 1
  next: land the declaration without notes/new.md …
```

**V9. A hook that is not executable.**
```
$ chmod 644 .git/hooks/pre-commit; tessr setup hooks          unchanged .git/hooks/pre-commit
$ echo RISK-99 > docs/z.md; git add -A; git commit -m z       hint: The '.git/hooks/pre-commit' hook was ignored …   exit 0
$ tessr check                                                 error[E-CITE-UNKNOWN] … RISK-99      exit 1
```

**V10. Scopes and merged files.** `app` cites `lib::ADR-1`; `lib` is exported, rewritten, and exported again.
```
10  the first export renamed `old`, the later one `lib`, both same_repository = true
    $ tessr kb merge …                bindings   1 verified                 exit 0
    binding ('lib::ADR-1', 'verified', 'old::ADR-1')
    $ tessr brief lib::ADR-1          The rule holds for no part.
    $ tessr brief old::ADR-1          The rule holds for every part.
11  lib declares Ledger; app writes lib::Ledgr, lib::Ledgers, lib::Ledgerdomain
    before the fetch: all three unverified;  after it: only lib::Ledgr refused;  without lib::Ledgr: ✓ 0 findings
13  one file with no scope
    $ tessr brief lib::ADR-1          error[E-ENGINE-INTERNAL] … TypeError: sequence item 0: expected str instance, NoneType found
14  app exported; tessr retire --now ADR-1 --by ADR-2 in lib; lib exported at the same commit, history = true
    $ tessr kb merge …                error[E-KB-MERGE] … disagree about the commit … next: export both files again …
    both exported again: the same refusal, and the engine answers E-KB-EMPTY
    tessr system fetch in app, then export: bindings   1 verified
15  $ tessr brief app::ADR-1          lib::ADR-1 · None · no file in this tree · None      (--json: foreign-changed)
16  $ tessr brief lib::ADR-1.3        next: correct the address, reading the entry first: tessr brief ADR-1
    $ tessr brief ADR-1               node: ADR-1 "App rule"
    $ tessr brief lib::Ledgr          next: tessr brief Ledger      -> E-BRIEF-TERM
```

**V11. An unreadable file.** A folder with a trusted `a.kb.zip` and a second file, as a user without root's rights:
```
the second readable, unsigned    $ tessr status    parts: a.kb.zip …  refused: …
the second at mode 000           $ tessr status    error[E-ENGINE-INTERNAL] … 'NoneType' object has no attribute 'parts'   exit 2
                                 $ tessr brief ADR-1    the same
$ stat -c %a all.kb.zip          600     (as tessr kb export writes it)
```

**V12. `detect`, `clear`, `declare`.**
```
17  exclude = ["README.md"] added to registries.adr.storage, not committed; ADR-1 holds a heading "1. One"
    $ tessr check                     ✓ 0 findings
    $ tessr setup detect adr          writes [registries.adr.document]       exit 0
    $ tessr check                     error[E-CHECK-FORM] … also changes registries.adr.storage.exclude
18  .git/hooks/pre-commit holds: tessr system pre-commit || exit $?
    $ tessr setup hooks               unchanged .git/hooks/pre-commit
    $ tessr setup clear --confirm …   next: git commit -m "Clear Tessera" && …
    $ git commit -m "Clear Tessera"   error[E-CONFIG-SOURCE] … next: restore the file: git checkout HEAD -- .tessera/registries.toml
19  $ tessr init --plan               Scope [remote] (from origin's URL)
    $ tessr setup declare guides --prefix G; grep scope .tessera/registries.toml      (nothing)
```

**V13. `next:` lines.**
```
20  in d/    $ tessr fix              next: git add d/m.md      -> fatal: pathspec 'd/m.md' did not match any files
    in sub/  $ tessr setup agents     its next:                 -> fatal: pathspec 'AGENTS.md' did not match any files
             $ tessr fix              next: git add -x.md       -> error: unknown switch `x'
21  strict citations; n.md holds "See ADR-002."; hooks installed
    commit: refused, next: tessr fix | tessr fix: 1 rewritten | commit: refused, next: tessr fix
    tessr fix: 0 rewritten, 0 left, no next: | commit: refused, next: tessr fix
22  .gitignore holds .*
    $ git push -q origin main && tessr init     error[E-CONFIG-SOURCE] … next: git push origin main && tessr init     (each time)
```

**V14. Names and `find`.**
```
23  $ tessr mint lexicon Foo          next: declare one: tessr setup declare docs/lexicon.md --global
    $ (that command)                  error[E-DECLARE-TAKEN] … next: declare a name in it: tessr mint lexicon <name>
24  total {'entries': 1, 'parts': 2, 'passages': 3}, for hits in ADR-1 and NT-1
25  4 000 headings, --heading '(a[ab]{100}){20}q', the module called directly
    flat:   counted 3 233 600 000, refused       nested under one: counted 6 063, ran 105 714 491 steps in 28.1 s
26  the words quokka and "the platypus": in the text shown: False, cut: True
    one Entry with a list, by Address: lines 5, 9, 7
    $ tessr find notes cache --tree default     next: tessr find notes --n 1 --order address cache     (no --tree)
```

**V15. Debt, and names that are not UTF-8.**
```
27  n/a.md in debt with 1 finding, grown to 2, then the horizon moved past that commit
    $ tessr status                    debt: 2 findings in 1 file (+1 since adoption)
    listed, moved to m/a.md, paid, listed again with 3: (+0 since adoption); without the move: (+2 since adoption)
28  a tracked img/p<E9>.png
    $ tessr init --plan; tessr init --defaults    error[E-ENGINE-INTERNAL] … UnicodeEncodeError     exit 2
    a tracked notes-<E9>.md with one finding, then an untracked docs/adr/caf<E9>.md
    $ tessr check                     error[E-ENGINE-UNREACHABLE]     exit 2 after 48 s, then 35 s
    llms.txt holding the byte E9
    $ tessr status; tessr init; tessr setup agents --plan             error[E-ENGINE-INTERNAL], all three
```

**V16. Plans, and a Ledger ref.**
```
29  another clone mints the name Zeta; Cachette is an alias here
    $ tessr retire --name Cachette --by Zeta --plan     would retire "Cachette" (succeeded by "Zeta")     exit 0
    $ tessr retire --name Cachette --by Zeta            error[E-NAME-TAKEN]                               exit 1
    $ tessr adopt docs/lexicon.md#Gate --plan           ends on "configuration: default branch at …", with no next:
30  refs/tessera/alloc/lexicon deleted, then the head of decisions pushed there
    $ tessr mint lexicon Zed          next: restore refs/tessera/alloc/lexicon …, by a push
    $ git push origin <good head>:refs/tessera/alloc/lexicon          ! [rejected] (non-fast-forward)
    $ tessr mint decisions New        error[E-ALLOC-REGRESSION] … next: tessr ledger reset lexicon --plan
    $ tessr ledger reset lexicon --plan [--include <good head>]       error[E-RESET-INCLUDE], both
```

**V17. The editor.** A small JSON-RPC client drove `tessr system lsp`. The document holds a citation that is refused.
```
a  opened by its path: E-CITE-UNKNOWN, a hover, tokens;  by a link to it: [] None None, the log says "served"
b  git fetch brings cite_policy = "strict":  tokens turn to 4 (refused), diagnostics [];  after a key: E-CITE-WIDTH
c  opened before its folder exists, then saved and added: [] None;  a new server: E-CITE-UNKNOWN
d  "see zed::NOTE-12 and ADR-99":  E-CITE-SCOPE from 4 to 4;  E-CITE-UNKNOWN from 21 to 27
e  checkout of a branch with no configuration: nothing published;  after a save: []
f  no recorded remote HEAD, ssh that sleeps 30 s:  tokens after each edit in 5.44, 5.09, 5.08 s;  ls-remote runs 1, 3, 5, 7
   the same with a remote that answers: 1 ls-remote in all, tokens in 0.08 s
g  above the clone widget:  $ tessr fix widget/docs/notes.md    next: cd widget && tessr fix widget/docs/notes.md
   that line:  error[E-CLI-USAGE] … names no file or folder of the working tree
```

**V18. Names in a `next:` line, and a title in completion.** The Default branch is named `rel;echo${IFS}INJECTED`.
```
A   $ tessr setup clear --confirm clone --digest …
    next: git commit -m "Clear Tessera" && git push origin rel;echo${IFS}INJECTED && tessr setup clear --plan
    $ (that line, given to bash)
    error: src refspec rel does not match any
    INJECTED
C   docs/adr/ADR-13.md holds "# ADR-13 — Bad <U+009B>31m t"
    $ tessr system complete -- brief ADR-13 | cat -v         ADR-13 word Bad M-BM-^[31m t
```
For the remote's name, a reader ran `tessr mint` in a clone of a fork with no Ledger, and saw it printed unquoted.

**V19. An exported view.** `PRIV-1` is withheld. The headings of `ADR-1`, `ADR-2` and of the retired `ADR-4` read
`Shared, see [the plan](../priv/001-acquire-initech.md)`.
```
$ tessr kb export block       wrote block.kb.zip …       ADR-4, title:  Shared, see [the plan](../priv/001-acquire-initech.md)
$ tessr kb export redact      wrote redact.kb.zip …      ADR-1, title:  Shared, see the plan
                              ADR-1, equal_titles, title of ADR-2:      Shared, see [the plan](../priv/001-acquire-initech.md)
ADR-5.a withheld, two lines added inside it:  the line of ADR-5.b goes from 7 to 9, text.md is equal
under redact, the name Falcon Wing and PRIV-1 withheld:
  the name in a code span, on one line            error[E-KB-RESIDUE]
  the same, split over two lines                  exported
  [x](https://…/docs/priv/001-acquire-initech.md) error[E-KB-RESIDUE]
  <https://…/docs/priv/001-acquire-initech.md>    exported
```
A reader also found the path in a row's `table_header`.

**Tests I ran.** `test_scopes_renames.py` (2 passed), `test_check_conflict.py` (9 passed) and `test_purge_undo.py` (7
passed). They pass, and hold none of findings 1, 4 and 5.

## 5. Run by one reader, not run again by me

| The record says | What the reader saw |
|---|---|
| “applies that plan or refuses `E-SYNC-MOVED`” (ADR-34:479) | A mint by another clone between the comparison of the digest (`engine/service.py:5794`) and the second fetch (`:5806`): the plan said `DEC-2`, `sync --digest` granted `DEC-3`, exit 0. I read the code: nothing compares again. |
| “A number two entries hold is released, as for any Registry” (ADR-34:211) | A second reset of the Global registry gave the released `TERM-3` to an Entry again. `recovery/join.py:80` skips released rows. It takes two rewinds. |
| “zsh and fish show each id's title beside it” (AC-365, `docs/acceptance-criteria.md:8684`) | In zsh 5.9, bare ids: `doors/completion.py:398` gives `compadd -d` a text where it reads a list. |
| Quotes are removed, “the word under the cursor included” (ADR-31:62) | In fish and zsh, `tessr brief "Desi<Tab>` offers nothing. In bash and zsh, neither does `--policy=pols/pu<Tab>`. |
| “`git diff -- <file>` shows nothing for … a staged or committed change” (ADR-26:2239) | `E-HORIZON-MIXED` still names that form (`engine/service.py:10386`), as the table at ADR-26:2959 asks. The record contradicts itself. |
| “`git restore` undoes any run of them” (ADR-26:610) | A first `registry migrate` leaves `.tessera/moves` and `.tessera/.gitattributes`, both untracked. |

**A smaller one that I did run.** With a drafted rename of Gate to Gateway, and `GATEWAY` minted
by another clone, `check` prints `✓ 0 findings`, the plan prints a digest, and the apply is refused `E-NAME-TAKEN`.
ADR-34:799 says “a plan refuses what its command refuses”.

**The code does what the record says, and it hurts.** After the tree part of a clear, the printed way back is `git
restore --staged --worktree . && tessr setup hooks` (ADR-34:301, `recovery/clear.py:573`). I ran it with an unrelated
edit in `docs/tasks.md`: the edit was lost, with no stash and no warning. Name only the paths that the clear touched.

## 6. Statements that matter and that no test holds

I searched `tests/` for each. The first eight are false today; the last two hold.

1. A foreign section that stands at the tip is not refused for a line of the Moves file (ADR-33:296).
2. The plan of a validation names every drafted name, and its digest changes with them (ADR-34:477).
3. `sync` rewrites every Citation of what it granted, whatever the bytes of the citing file (ADR-26:475).
4. A conflict whose first side opens a code fence is refused (ADR-26:1099).
5. The way back from a purge, with the commit hook installed (ADR-26:2227).
6. A scope whose URL now names another repository is unverified until it is fetched (ADR-33:293).
7. `✓ 0 findings` under `adopt_on_commit` means that the commit passes (ADR-26:842).
8. An unreadable knowledge file is left out, and the others are served (ADR-30:1056).
9. A damaged High-water mark stops every command that writes (ADR-34:315). The list in
   `tests/foundation/test_runtime_high_water.py:52` has no applied reset, purge or clear, and no `ledger restore`. A
   reader saw three plans refused. If it broke, a red button would run without the clone's protection.
10. A key's `scopes` bound the scope as exported, never its new name in the trust file (ADR-38, section 2.2). A reader
    ran it. If it broke, one team's key could sign for another team's scope.

## 7. Inferred

- Findings 24 to 26 should hold over a merged file too, since it runs the same `find`.
- Finding 1 also makes a true chain of moves take one `check` and one `fix` for each hop.
- `guard_shared` (`registries/moves.py:522`) may let a write through when its own read of the policy fails, since a
  failed read there means “no policy”. A reader tried twice and did not reach that path.
- `setup converge` sorts the lines a user wrote inside its block of `.gitattributes`, where order counts for git.

**Dropped, with what explains it.** An empty `superseded_by` in an export shows that a successor is withheld: AC-330
rules that cut (`docs/acceptance-criteria.md:7557`).

## 8. What is not covered

Ten subagents read the records whole and made the trials; I ran again those of table 1 and of sections 2 and 3.

- **Not checked:** the timing figures; Windows and macOS; the GitHub Action, the pre-commit framework and the release
  workflow; how VS Code draws; ADR-25 section 2.9; ADR-34 sections 2.10, 2.11.2, 2.11.5 and 2.11.8, and the second part
  of a clear; ADR-38 section 2.9; ADR-26's rows on MCP and engine limits; the import cache of ADR-30.
- **Read, not run:** most races of the lazy fetch, the bounds of a scope's fetch, ADR-32's guide pages at a release tag.
- **Signatures:** `ssh-keygen` is not on this machine. A small signer built on Tessera's own primitives stood in for
  it, so nothing here shows that a signature made by OpenSSH is accepted.
- **ADR-35** is marked not built, and no packet, skill or workflow of it exists in the source. No record is numbered
  27 or 28.
- **The test suite** was not run whole. The tests were searched by words, so a test that holds a statement of section 6
  under other words could have been missed.
