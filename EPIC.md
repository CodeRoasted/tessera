Status: running

Orders read: up to H25 and A7

# Epic: hostile files, for dev7

Goal: no file that somebody commits, however odd, stops `tessr check`, makes it pass by mistake, holds it for minutes,
or makes a command write outside the clone.

## Pieces

| # | Piece | State | Branch |
|---|---|---|---|
| 1 | Join of `contract/hostile-files` with main | closed: its judge's nine text corrections are made (0b382bac) and read by the lead; merged here | `epic/hostile-files--join` |
| 2 | Linear readers, depth, digits, TOML, one file's failure | **closed by its second judge** at 736395f3; one line on numbers came in after it, with its test | `--unread-3` |
| 3 | Underscores and `find` | `find`: **closed**. Underscores: held by order H25, 37 red tests written, no code | `--underscore-tests` |
| 4 | The knowledge folder | **closed by its third judge** at 5168524d; one more guard test before the release | `--kb-3`, `--kb-tests` |
| 5 | Writes through links | the eight defects of its first judge are closed (`--writes-2`), nothing outside in 77,000 swaps; refused by its second judge for two smaller ones; small repair at work | `--writes-tests`, `--writes-3` |
| 6 | The names file ahead of its Ledger, for every reader (H11, H13 to H16) | built (`--names`); refused by its judge: `brief` of a number, `check`, the hook and the editor could still name the wrong entry; repaired (`--names-2`), its tests green but for the last runs; second judge at work | `--names-tests`, `--names-2` |
| 7 | Text of a stranger's branch in the readers of rewritten work, landed with #431 (A6, H18 to H20) | refused by its judge for five more places that build a `next:`; rebuilt (`--rewritten-2`, 06079b72), with a test that reads the source for a place that forgets the rule; its exemptions being checked, then a second judge | `--rewritten-tests`, `--rewritten-2` |
| 8 | The owner of a folder on Windows (H1) | held by order H25; its contract is written, nothing tried on Windows | |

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

## Questions for the owner

1. **A limit on the patterns of one list (H22, the owner's word).** The measures speak for another limit than 1,000
   entries.
   - Real lists, read on 2026-12-26 from 18 public projects of GitLab, since this session may read no other repository of
     GitHub. The longest: `CODEOWNERS` of GitLab itself, 2,589 entries, 99,262 characters, the longest entry 117; then
     `.gitignore` of GnuTLS, 960 entries, 20,925 characters; every other list has fewer than 200 entries.
   - The worst text found, `include` against `exclude`: two lists of 100,000 characters cost about 11 s of processor
     time, two of 200,000 about 43 s (one run each, extrapolated from 40 paths, on a loaded machine). A few long entries
     cost as much as many short ones, so a limit on the count alone bounds nothing.
   - Built, as a commit of its own that can go (`--list-limit`, 71bc5c2f): at most 128,000 characters in one list, refused
     at its key, naming the list, its length and the limit. The worst pair then found costs 31 s of processor time, on a
     machine at load 20.
   - The Product Owner recommends it (H23, H24), with `include` and `exclude` of one storage counted together: being
     changed so. It stays a commit of its own until the owner answers. The worst is measured once more on a quiet machine.
   - Why together: they alone are compared with each other. The worst is then about 8 s, computed from the 31 s, not measured. GitLab's list still passes.
   - The cost: a project whose list is longer is refused after it upgrades, and a commit of its history that holds such a
     list counts as one that cannot be read.

2. **A damaged record of the index at the start of a Ledger.** Where Tessera's own record of an old file is damaged, the
   start of a Ledger takes that file for one that nobody can read, refuses, and offers to move the horizon past it, which
   frees the numbers that it states. The refusal and the horizon's line both warn of that. The repair is built
   (`--unread-4`, b6c27297), 69 lines in five files of the core, with a red test, and no judge has read it.
   Recommendation: after the release, since a record must be damaged first and the owner is warned; it stops nothing.

3. **RUL-212 on Windows.** Its sentence says that a found knowledge folder is refused where it belongs neither to the
   account nor to root. While piece 8 is held, no owner is asked on Windows; the guides say so, the ruling does not.
   Recommendation: add "on Linux and macOS" to that sentence if piece 8 stays out of the release.

## Found beside the pieces, for after the release

- Section 2.5 says that nothing is concluded from an older version that fails; yet `check` can then show no finding for an
  Entry whose row is gone. It names the version that it could not read.
- An odd knowledge file that Tessera accepts can still end one command (the hint, `status` of its registry, `brief`,
  `kb verify`), against AC-draft-32c1f8-15: it stops no `tessr check`. Some small files still cost the engine's load, or
  `find`, the square of their size. Main has both.
- A knowledge file named through a relative link, below a folder closed to the account and outside git, is refused as a
  link of a working tree; main reads it. What the system does not tell counts as a tree.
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

Order A7: consolidate. One judge at a time, on what changed alone: piece 4, then 6, 5 and 7. Then main, the commits
grouped, one whole run, the owner's page. Root's protection is not waited for.
