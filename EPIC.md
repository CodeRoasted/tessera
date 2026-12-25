Status: running

# Epic: hostile files, for dev7

Goal: no file that somebody commits, however odd, stops `tessr check`, makes it pass by mistake, holds it for minutes,
or makes a command write outside the clone.

## Pieces

| # | Piece | State | Branch |
|---|---|---|---|
| 1 | Join of `contract/hostile-files` with main | closed: its judge's nine text corrections are made (0b382bac) and read by the lead; merged here | `epic/hostile-files--join` |
| 2 | Linear readers, depth, digits, TOML, one file's failure | red tests written; builder of numbers, TOML, Moves file and patterns at work (`--limits`), builder of the markdown readers at work (`--markdown`); one file's failure last | `--linear-tests`, `--depth-tests`, `--limits`, `--markdown` |
| 3 | Underscores and `find` | `find`: main satisfies it already, 20 guard tests written, judge at work; underscores: tester at work | `--underscore-tests`, `--find-tests` |
| 4 | The knowledge folder | contract reviewed twice and closed; red tests written (82 red, 24 guards); builder at work | `--kb-tests`, `--kb` |
| 5 | Writes through links | last, small; not begun | |

The short branch names above begin with `epic/hostile-files`.

## Decisions

- The testers of pieces 2 and 3 began before the join ended: the contract is reviewed already, and tests go in files of
  their own. They merge the join before they commit.
- `find` follows main (ADR-22.2.5, AC-560), which landed after the contract was written: no partial answer, no
  `not_read`. Nothing of it is left to build.
- Tests run as an ordinary account, never as root, since root has rules of its own in the product.

## Questions for the owner

1. **Windows, knowledge folder of another account.** Python gives no owner there. Recommendation: the same rule through
   the system's own call, as a piece of its own, tested on Windows.
2. **`safe.directory` for an ordinary account.** Recommendation: not honoured, since it is often `*`.
3. **A knowledge folder of root's is read by every account.** Recommendation: yes; images and deployments need it.
4. **A knowledge folder of the account's own that others can write.** The rule asks the owner, not the mode.
   Recommendation: keep it so, and say it in the guide; containers with an open umask would break.
5. **RUL-212, point 3, first sentence.** Recommendation: change it as follows.
   - Old: "**Outside a clone, the engine serves a knowledge folder** (ADR-30.2.7): the folder `--kb` names on the
     command, else `TESSR_KB_DIR`, else `.tessera/kb/` in the working directory or its nearest ancestor holding one."
   - New: the same, ending "its nearest ancestor holding one, refused where it is neither the account's nor root's (the
     draft record on hostile files, section 2.9)."
6. **A file system that invents the owner**, as FAT and some network shares do. Recommendation: trust the owner that it
   reports; `tessr` sees no other.
7. **The cache of an account that the system does not map**, in a sandbox or a container. All such accounts show one
   number, so another one that shares the cache folder passes too. Recommendation: accept it; refusing would leave the
   account no knowledge folder at all.

## Found beside the pieces, for the owner

- ADR-22.2.5 says that `find` answers `"fetched": null` after a fetch, UGD-6.3.3 that a command line answer says
  `"run"`. `find` has no such key.
- UGD-21.13.20 says that a refusal of `find` reads nothing else. In a fresh clone it fetches once first.

- `tessr system fetch` of a Ledger commit that is none exits 0 and prints `ledger unchanged`; `check`, `brief` and
  `mint` then refuse, and no number is lost. ADR-34 says that any command that fetches refuses it. The row or the
  command should change.
- `find` offline: the contract answered from the ledgers it had and named the others; main refuses. The join follows
  main. Recommendation: keep main's, which is built and tested.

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

When `--limits` and `--markdown` are done: join them, build one file's failure on top, then a judge of piece 2. The
underscores follow on the new markdown parser. Merge the newer main (72030e9c) at the end of a piece.
