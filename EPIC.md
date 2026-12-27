Status: running

Orders read: up to H39 and A8

# Epic: hostile files, for dev7

Goal: no file that somebody commits, however odd, stops `tessr check`, makes it pass by mistake, holds it for minutes,
or makes a command write outside the clone.

## Pieces

| # | Piece | State | Branch |
|---|---|---|---|
| 1 | Join of `contract/hostile-files` with main | closed: its judge's nine text corrections are made (0b382bac) and read by the lead; merged here | `epic/hostile-files--join` |
| 2 | Linear readers, depth, digits, TOML, one file's failure | **closed by its second judge** at 736395f3; two lines came in after it, each with its test. A run of four whole test directories was stopped at 47 % (A8) with 13 failures whose names it did not give: the whole run at the end must give them | `--join-2` |
| 3 | Underscores and `find` | `find`: **closed**. Underscores: after dev7 (H27); 37 red tests and the contract kept (`--underscore-contract`), no code | `--underscore-tests` |
| 4 | The knowledge folder | **closed by its third judge** at 5168524d; one more guard test before the release | `--kb-3`, `--kb-tests` |
| 5 | Writes through links | **closed by its judge** at 54a7dfb1; two small repairs after it (53b54da9, 136af528) and its join with pieces 2 and 4 and main (`--join-3`, be4c9139) are not read by a judge yet | `--writes-3`, `--join-3` |
| 6 | The names file ahead of its Ledger, for every reader (H11, H13 to H16) | **accepted by its judge** at bb105c12 (458 tests of its files passed, 2 failed: `test_ac223…[ledgers-never-fetched]` expects the old answer, `test_ac83_the_server_is_a_thin_client` names an import of piece 2); to join | `--names-3` |
| 7 | Text of a stranger's branch in the readers of rewritten work, landed with #431 (A6, H18 to H20, H28 to H32) | **on main since 2026-12-27 08:51 UTC (#443, merge 39165271).** Accepted by its judge. The whole Linux run green at ccd94b77 ([51984399902](https://github.com/CodeRoasted/tessera/actions/runs/51984399902)), before the Windows marks of two test files. The whole Windows run on 5a57feaa: 15,267 passed, 5 failed, none by this piece ([52006929072](https://github.com/CodeRoasted/tessera/actions/runs/52006929072); below) | `--next-lines-final` |
| 8 | The owner of a folder on Windows (H1) | after dev7 (H27); its contract is written, nothing tried on Windows | |

The short branch names above begin with `epic/hostile-files`.

## Decisions

- The testers of pieces 2 and 3 began before the join ended: the contract is reviewed already, and tests go in files of
  their own. They merge the join before they commit.
- `find` follows main (ADR-22.2.5, AC-560), which landed after the contract was written: no partial answer, no
  `not_read`. Nothing of it is left to build.
- Answered by the Product Owner (H1 to H9): the owner of a folder on Windows is read by the system's own call, as the
  last piece, proved on a Windows runner; `safe.directory` is not honoured for an ordinary account; root's knowledge
  folder is read by every account; one of the account's own is read whoever can write in it; the owner that the system
  reports is trusted; accounts that the system does not map share a cache at their risk; `find` stays as on main.
- Piece 6 (H13 to H17): where no fetch can bring the names' Ledger, the answer says beside each number, in JSON too,
  that it is not certain; an older Ledger is said in a notice; the cost for a project that never started its numbers is
  accepted, each refusal naming both ways out; RUL-174.2 and the commands that print a name's number stay as they are.
- H12, the older measure of a paragraph's links that turned red twice on GitHub: the test is at fault, not the reader.
  Processor time from 1,000 to 64,000 lines grows 3.7 to 4.6 times for 4 times the lines, on main and on the new reader.
  The test timed the two sizes one after the other. It now times them in turn, in processor time, and still turns red
  under a planted fault (`--linear-tests`, 4c38756b).
- H21, a title of repeated link openers: linear on the new reader (`--markdown`, 217a450d). Processor time of the whole
  scan of the file: 0.51 s at 40 KB, 2.05 s at 160 KB, 7.96 s at 640 KB, one run each on a loaded machine. The
  judge measured it too: linear, 3.9 times for 4 times the bytes. The piece is closed at 736395f3 (`--unread-3`): a
  title of `[a](` repeated over 160 KB is linear there.
- Images inside one another take the limit of 32 too.
- H20: no text of a stranger stands in a `next:` unless it is plain. Root's branch lands first; piece 7 lands second and
  changes that line there, its tests, ADR-26.2.24.11 and UGD-20.1.
- RUL-212, point 3, first sentence, is changed in the words that the owner agreed to (H10).
- Tests run as an ordinary account, never as root, since root has rules of its own in the product.

## Files that piece 5 changes, beside root's protection

All under `src/tessr`. A trial merge with `heph/engine-root-5`, which lands first, conflicts in 19 files, six of them
documents.

- `foundation/ownfiles.py`: the one writer of the working tree, the judgement of a folder, the true path;
- `foundation/walk.py`, `foundation/runtime.py`: missing folders made, and files named, from the opened folder;
- `engine/service.py`: each write goes through the writer, and a Registry's storage is checked before a number;
- `registries/converge.py`, `registries/trees.py`, `registries/agents.py`: that check, a refusal before a rewrite, the
  true paths of the skills;
- `recovery/clear.py`, `kb/export.py`, `kb/merge.py`: deletions, `--out` inside the tree, the path printed.

## Page of piece 7, for the owner

**What a user gains.** What Tessera tells people and agents to do next is always Tessera's own words. A title, a file's
name, a key or an address that somebody else wrote stands there as one bare word, between quotes, or not at all: then
our words say which one is meant. In a command it is always quoted. A check reads the text that git keeps of a squash
once and with a limit, and a very large squash is checked in seconds.

**What was proved.** Two judges, who wrote none of it, refused it five times in all; the second accepted it, last at 94127278, after a
green whole run on Linux. Hostile texts were tried in every position of the configuration, in titles, names, ledgers and knowledge
files. A test reads each place of the source that builds such a line, 1,194 of them, and finds none that forgets the
rule. Honest use: 312 commands of random histories against main, 308 answers the same to the byte, the four others as the
rule says; then 46 more, all the same.

**What changes for an honest user.** In a next line, a name of several words, or with a comma or a colon, stands between
quotes. A title with a dash, longer than 80 characters or with other signs is replaced by words; the message above it
still shows it.

**What was not proved.** The editor by hand; clones that use reftable; partial clones.

**First open risk.** The test that reads the source trusts a list of exemptions, each with its reason. The last
rounds found some of those reasons false. All were read again; a new one must be read as code is.

## Questions for the owner

1. **One limit more, the owner's word.** The state: a commit that merges two branches holds a version of a document that
   the reader fails on, and the two sides give that document different names. No such file is known: each one that we know
   how to write is read now, or refused at its line. It takes a fault in a reader that nobody has found yet. Main stops
   every command there. The join goes on and prints a notice that names the version; but a branch that exchanges that
   document with another can then pass `check`, and main turns red once it lands: 13 of the 168 combinations that the
   judge went through, no number given twice, nothing lost.
   Tried today, and not joined: to ask there in place of choosing a side (fab32171, `--join-6-merges`). It ends the 13,
   leaves others, and refuses more honest work. The judge had said that each cure mends one case and breaks another.
   **Recommendation: accept it for dev7 as a limit**, one sentence in the decision record, and look for a simpler
   rule after the release. The other way is to refuse, for every branch that touches such a document, until main holds a
   version that reads: it needs more code, tests and a judge, some hours.
   I go on as recommended; nothing of it is hard to change.

Decided (H38): past 20 files a line says "the files that changed names", in this join; each finding still
names its own file. 3,200 documents that change names in one round now take 4.1 s, before it 40 s; the three other costs of a
change of names in a large registry are repaired in the join.

Decided (H39): this join and root's land in the order in which they are ready; the second joins the first.

Decided (H36): #443 lands as it is; the 18 tests absent on Windows or macOS are repaired on
`heph/names-land-2` (76a9ded6, 1bfe3f2a), which lands right after it. At the last join main's form of the three files
(`test_hint_folder.py`, `test_cli_squash_text.py`, `test_gitio_paths_beside_a_pathspec.py`) is taken, and ours dropped.

Decided (H34): on Windows the narrow limit stands in dev7, said in one sentence of the guide and of the
decision record: a program that already runs on the machine, with the right to change the clone, can swap a folder for a
link at the instant of a write. It is closed in the version after, with piece 8.

Decided (H29): nothing that touches `src/tessr` lands on main before piece 7, but #442, which needs no merge
and no reading here. After it come pieces 2, 4, 5 and 6, on a main that holds the names that change hands. Piece 5 ships
in dev7; if time is short, another piece waits.

Decided before (H27): the limit of 128,000 characters on a list of patterns, `include` and `exclude` of one
storage counted together, lands; the underscores (piece 3) and the owner of a folder on Windows (piece 8) wait for the
version after dev7; RUL-212 says "on Linux and macOS".

The limit of 128,000 characters stays, with the measured worst of 16.6 s (H31): one run on a quiet machine, 9,766 paths
against 9,766 patterns.

### The judge's word that H33 asks for

**ACCEPTED, on what changed since 48502968: head `5a57feaa`** (`--next-lines-final`), whose tree is that of 94127278, the
commit that the judge read (`git rev-parse 5a57feaa^{tree}` and `94127278^{tree}` are one). He read the diff 48502968..ccd94b77 of
`src`, `docs` and `tests`, then 94127278, tests alone, after the green Linux run 51984399902. What he tried: questions at a
terminal with hostile names, 37 honest outputs equal to main's, the reader of a squash's message with the flags of
Windows taken away. `src` has not changed since. Nothing more is looked for on `LAZY_FETCH_SECONDS` (H33).

### The whole Windows run on 5a57feaa (52006929072): 15,267 passed, 5 failed

- `test_view_residue_places` (3): red on main on Windows too, at 514e57c6: the machine's `bash` is an empty WSL.
- `test_mcp_never_fetched`, the first read of a fresh clone (2 cases): **an unsteady test of main, not of this piece.** The
  door gives its fetch 5 s; past them it answers with the way to fetch. The six cases, 40 rounds each on hosted Windows:
  on 5a57feaa 240 passed, none failed ([52015161088](https://github.com/CodeRoasted/tessera/actions/runs/52015161088)); on
  dd6027a7, the main that it stands on, 239 passed and 1 failed with the same words
  ([52015219694](https://github.com/CodeRoasted/tessera/actions/runs/52015219694)). A user of Windows on a slow machine
  can meet it: the answer names `tessr system fetch`, and nothing is lost. For after the release: a longer time there.

**So no failure of that run is by piece 7. It is ready for its pull request: `--next-lines-final`, 5a57feaa.**

### Answers to H30, one by one

- **Point 1, the absent file on Windows. Its cause, proved:** `read_regular` (`foundation/runtime.py`) asks `regular(path)`
  first where `os.O_NOFOLLOW` does not exist, and answered None for an absent file, as for a link; where the flag exists,
  an absent file raises `FileNotFoundError`. `read_message` (`foundation/gitio.py`) took the None for something that
  stands there, asked `os.lstat`, and took that `FileNotFoundError` for a damage. Proof here: `init`, `check`, `fix`, `sync`,
  the hook and a squash run with the four flags that Windows lacks taken away: `init` ends in `E-GIT`, exit 2, before
  the repair, and all pass after. On a real Windows, the
  changed test files (run 51984380258): 1,262 passed, 10 failed, none by the product: three are red on main there too
  (`test_view_residue_places`), two by the shortened workflow of the trial, five count git's processes by a helper of main
  that needs links, and are marked so.
  **The commit: 919e3028**, joined at ccd94b77. With it, two more: a read that Windows refuses for a moment is tried
  again, as on main, and a file that goes between the two looks is absent. A test holds the reader without the flags on
  every system, and another an ordinary clone.
- `test_cli_day_one` (2), `test_cli_declare_debt`, `test_service_plans_read`, `test_allocator_mint_also`,
  `test_manual_replay` EX-012, `test_naming_served`: the product, the same defect: a text laid out by Tessera was escaped
  whole. Repaired at cdb1830d: each value is made visible where it enters the text. The tests stay as they are.
- `test_allocator_mint_unwritten`: the product: a first line that the reader must write had backslashes. Repaired there.
- `test_suggestions` (3): the look of a title with its own quotes under `did you mean:`. It goes back to main's: that title
  stands alone on its line, so its quotes end nothing.
- `test_mcp_find`: the rule. A next line named the sections `1 Context, 2 Decision`; it names them `"1 Context",
  "2 Decision"`. These are the only marks more that an ordinary text gets, and they are the rule's heart: a plain
  text of several words, with no quotes, reads as our own advice. My recommendation is to keep them. A value of one word
  has none.

## Found beside the pieces, for after the release

- When an older version cannot be read, all is judged as if it were not there (AC-draft-32c1f8-5): `check` can then show no
  finding for an Entry whose row is gone, or for a line whose section changed since that version alone. It names the version.
- An odd knowledge file that Tessera accepts can still end one command (the hint, `status` of its registry, `brief`,
  `kb verify`), against AC-draft-32c1f8-15: it stops no `tessr check`. Some small files still cost the engine's load, or
  `find`, the square of their size. Main has both.
- A knowledge file named through a relative link, below a folder closed to the account and outside git, is refused as a
  link of a working tree; main reads it. What the system does not tell counts as a tree.
- A damaged record of the index at the start of a Ledger: Tessera refuses and offers to move the horizon past a sound old
  file, with a warning; the repair is on `--unread-4`, not judged (H26).
- Names whose Ledger was never created, in a clone where `policy.draft` is "all" and no name is drafted: the graph and
  `kb export` are refused, and the way out that is printed does not end the state. Main serves them, numbers uncertain.
- `tessr setup detect` writes some exclusions of a storage one file at a time: some 3,200 of them, computed at 40
  characters each, would reach the limit on lists. A pattern such as `**/README.md` would do.
- `registry move`: when a move is stopped while another program swaps its folders, a file left behind can be said to be
  nowhere though it is in the working tree. Very many files flagged in the index could exceed the length of a command.
- `sync` can answer `E-ENGINE-INTERNAL` when a folder is swapped while it reads. Main does it as often.
- A folder that stands where git keeps the text of a squash leaves a file open in the engine at each command. Only somebody
  who writes in `.git` can put one there. A repair of a few lines, to come with the pieces that follow.
- `setup declare` stops where a file that states a number twice given has a line break in its name and another file is
  chosen; the answer `neither` works. `init --plan` ends in an internal error on a folder with such a name.
- A document mended and renamed in one commit, whose version on the Default branch cannot be read: the refusal's first
  way out brings that version back beside the new file; its second, the `relink` line, is the right one.
- Each file whose version at the Default branch's tip cannot be read costs a `check` about ten git processes.
- A number given by a branch that has not landed, at a place whose file main deleted: the refusal does not say the true
  way out, to wait for that branch and merge main. Main answers so too.
- Two lines still grow with the number of documents: the commands that put a whole round of names back, and the list of
  the unbound entries.
- `registry move` killed in the middle leaves half a move and the kept copies of the files, `.<name>.old.….tmp`, which
  nothing removes later; a second move is refused until the files are restored from git. Main leaves half a move too.
- Six leftovers of piece 2 are built and pushed on `--unread-4`, not run whole, not judged: a control character in a
  value of the configuration; the advice on an Entry whose history could not be read; no index deleted for an older
  version that fails; an old citation of a heading past 255 characters, told so and offered the cut address; `adopt
  --plan` refused where `adopt` is; the ids of failing versions given to git by its standard input.

- Every other Registry has the silence of H14. With an Entry landed that the clone's older Ledger does not hold, `find`,
  `status <key>` and the MCP door's `list` leave it out, exit 0, and say nothing. `brief` and `resolve` name the fetch.
- A knowledge file whose member stays under the limit of 256 MB is read whole into memory, about 1 GB at the worst.
- ADR-22.2.5 says that `cites` and `citers` take a declared name. They take an id only: `cites` refuses the name, and
  `citers` answers nothing. The record or the commands should change.
- A commit whose false date is not in the future can still silence the notice after a `git reset`. To close it would
  cost a git process at ordinary commits, which AC-642 forbids.
- A provisional mint into a folder that the account cannot write to ends in `E-ENGINE-INTERNAL`. Read in the code of main
  too, not run there.
- A label syntax that writes a literal digit beside a number field, such as `{label}1{n:02}`, is still read in time that
  grows as the square of a heading. It takes a small matcher, 40 to 60 lines, or a rule that refuses such a syntax.
- The text that an adoption prints in the terminal still grows as the square: up to 50 lines for each name, each whole.
  Its JSON is linear.
- On a slow machine, `tessr system engine stop` can say stopped while a second engine, asked for when the first did not
  answer in 2 s, is on its way and then serves. Main does it; the harness of clones already waits for it.
- Where `.tessera` is a link to a folder of the clone, a drafted act and three other places print `.tessera/moves`, and
  not the true path. Main does it. The file is written at the right place.
- An ordinary file that stands where the folder of a new document should be: `mint`, `sync` and `draft stop` spend a
  number, then refuse. Main does it.
- `registry move` still moves a submodule that stands in a storage by `git mv`, since `.gitmodules` must follow: a folder
  swapped for a link at that instant is not covered there.
- `tessr mint` of a name such as `__init__` writes a table cell that is not escaped. It reads back as `init`, and
  `check` refuses it.
- `tessr system fetch` of a Ledger commit that is none exits 0 and prints `ledger unchanged`; `check`, `brief` and
  `mint` then refuse, and no number is lost. ADR-34 says that any command that fetches refuses it. The row or the
  command should change.

## What main already satisfies

What is not listed is open. T: run in a throwaway repository at main 9fdc7dc7. C: read in the code.

| Clause | Already so on main | Evidence |
|---|---|---|
| ADR 2.7, AC-9 | whole, as rewritten to ADR-22.2.5: one fetch in a fresh clone, none after; refused offline, the Registry whose Ledger is there answers | T, git's fetches counted; AC-560. Not run: Local mode, the remote back |
| ADR 2.6, own files | the files Tessera names itself are written through no link | C `foundation/ownfiles.py`; ADR-39, AC-634, AC-635 |
| AC-6 | `setup hooks` in the account's own folder outside; a clone reached through a link; the skills written at the true path of a linked folder (what is printed is not) | T |
| AC-7 | its second bullet: once the true folder is declared, `check` exits 0 and a mint writes there | T |
| ADR 2.9, AC-15 | `.tessera/kb/trust.toml` a link, no option or variable naming the folder: `status` and `brief` exit 2, `E-ENGINE-UNREACHABLE` | T; C `doors/client.py` |
| AC-15 | its last two bullets: outside git, links are served and merged; in a git tree, a folder with no link is served, ignored or not | T |
| AC-2 | 32 levels and a fenced block give no finding; both new codes are refused `E-IGNORE-CODE`; an id in the text of a link with 33 parentheses is a Citation | T |
| AC-4 | leading zeros under the relaxed policy; 32 nested arrays parse | T |
| AC-5 | none: one file's failure still ends the whole read | T |
| AC-8 | the third and fourth bullets: names, a lone or escaped underscore, code, a file that is not markdown cite nothing | T, but for HTML, link destination, front matter |
| AC-10 | the third bullet: the same forms give no Citation of a name | T, but for HTML, link destination, code block |
| AC-11 | a NUL after 8,000 bytes; `data.txt`, `logo.png` and a link named `.md` give no finding; the code is refused in the ignore list | T |

`foundation/pattern.py` is linear, but it serves `tessr find` alone. The patterns of the configuration go through
`config/wildmatch.py`: section 2.2 and AC-3 are open there. No reader's time was measured for AC-3.

## Next step

Last look: 2026-12-27 21:04 UTC: **the final branch is `epic/hostile-files--rest`, 6095acb8**, three commits on main 46e02e88
(the record, the product, the tests), the tree of `--join-6` f553ca12 without this file. On this very commit, at work: the
whole runs on Linux ([52166300860](https://github.com/CodeRoasted/tessera/actions/runs/52166300860)), Windows ([52166303020](https://github.com/CodeRoasted/tessera/actions/runs/52166303020)) and
macOS ([52166305141](https://github.com/CodeRoasted/tessera/actions/runs/52166305141)), and the judge's last reading. Then: the owner's page,
`Status: done`. Its draft ids wait for the owner: `tessr draft stop --plan` was read there, digest 1c7a6e1e7dc63cec; it changes
when question 1 is answered, since a mark then goes out of the record.
So far: Linux 19 jobs green, none red. Windows: five tests red in two parts, each by what the test expects of a path or of a
count there, as I read them; the tester proves it (`--rest-tests`). One part lost its machine and is started again at the end.

1. Piece 7 is on main: #443, `AC-647`.
2. The rest (A7, A8, H29): `--join-5` (892bc82e) holds pieces 2, 4, 5 and 6, each accepted by its judge, the limit on
   lists, and the final content of piece 7, whose rule holds for their lines too. What the joins made has a judge of its
   own, who had refused it for three points; all are repaired, and on b669c552 nothing is left that he would refuse.
   - Linux, whole, at 1b9ee6d3 ([52068247462](https://github.com/CodeRoasted/tessera/actions/runs/52068247462)): one red, a
     printed command that main's list asks to be judged; judged and tried since.
   - Windows, the 113 changed test files ([52068292461](https://github.com/CodeRoasted/tessera/actions/runs/52068292461)):
     3,780 passed, 3 failed, none by the product. The first time it was 56.
   - The judge drew some 2,600 histories where a version cannot be read: no wrong rewrite, no right line refused, no
     changed answer without a notice.
   **The last join, begun at the word of H37: `--join-6`**, 892bc82e with `heph/names-land-2` cca7e9d4 (#445, on main
   since 09:49 UTC, f66ad4e3). 17 files conflict. Past the conflicts, the names' new code is read against pieces 2, 5, 6 and 7
   (`--join-6-tests`, ad015afc: 51 cases, 20 red, seven defects; none makes a check pass by mistake), and repaired. Then: a judge on the join alone; one whole run on Linux, Windows and macOS; the commits grouped on
   a branch of their own; the head written here, with the limits accepted and what a user sees change; Claudia opens the
   pull request. Root's protection (`heph/engine-root-13`) lands
   before or after, whichever is ready first (H39).
