# The tests of `site-links`, written before the code

The contract is the text `site-links-contract.md`. It is not minted (the session refused the command), so each test names
its criterion by the contract's label, `site-links C3`, in its docstring, and none by an id. To relabel after the mint:
`grep -rn "site-links C" tests`. The fixture and the reading of answers are in `tests/support/sites.py`.

## 1. Which test proves what

| Criterion | File | The faults it must catch |
|---|---|---|
| C1 | `tests/citations/test_links_sites.py` | a message that names one reading; a `next:` with `.html` kept; patterns matched on the site address, or before it; `.gitignore` asked for the address; `../..` followed out of the root; `site/content-old` taken for the site; the site tried before the path |
| C2 | the same | the link put in lower case, not the path; the root's own capitals lost; a folder as a page; lower-case names mixed with exact ones; the last of two equal names |
| C3 | the same | `#x` read on the folder's index; anchors cached by bytes alone, so the key's landing changes nothing; `{#x}` read in a paragraph, a code block or mid-heading |
| C4 | `tests/config/test_config_sites.py`, `tests/citations/test_check_sites_landing.py` | `site` and `site-two` taken as nested; the outer folder refused though it is the earlier item; the key read from the judged tree beside a document; a removal read late |
| C5 | `tests/citations/test_check_sites_absent.py`, records in `tests/fixtures/sites_absent/` | any changed byte, file opened or git process with no key |
| C6 | `tests/citations/test_links_letter_case.py` | the link's lower case written where the anchor has capitals; one of two anchors chosen; a rewrite planned |
| C7 | `tests/doors/test_cli_dead_links.py`, `tests/config/test_detect_dead_links.py`, `tests/migrations/test_move_dead_links.py` | `check_links = false` from any of the four commands; a list written by `detect` or `registry move`; the whole folder listed |
| C8 | `tests/doors/test_cli_sites_held.py` | the line after `next:`; two lines; a folder not above the file; the shallowest of equals; a site drafted |
| C9 | `tests/citations/test_check_sites_landing.py` | the own lists used beside any other change; `--changed` left out; `fix` removing a debt no site pays |
| C10 | `tests/citations/test_check_sites_changed.py` | `--changed` comparing the path alone; the lower-case or index names left out of what is compared |
| C11 | `tests/migrations/test_move_sites.py`, `tests/registries/test_converge_sites.py`, `tests/citations/test_brief_sites.py` | the address rewritten, or not listed; an address followed by `brief` |

`tests/doors/test_cli_links_alone_sites.py` holds what C4, C8 and C9 say of `alone = true`, the answer `links` and
`tessr init --links`. Those belong to `first-minute`, on another branch: here its tests fail for want of that door and prove
nothing of this piece. They count once the two are merged.

## 2. The red run

On the unchanged code (`src/` equal to main's at `0e2b4969`), every file above, `-n 2`: **94 failed, 7 passed in 320 s**.

- **68 of them stop at the key**: `E-CONFIG-SCHEMA … unknown key sites; expected one of untracked`, before their own assertion.
  So all but those of values and of `--links` were run again with the key left out of each fixture (a scratch plugin, not
  committed): **68 failed, 8 passed** of 76. All but three failed at their own assertion: a site address is `E-LINK-TARGET`, no
  `stays:` line. The three need the key to go on: two had nothing left to commit, one writes the key by hand.
- **C6**: the `next:` is `correct the fragment, or add the heading or the anchor it names`.
- **C7**: `check_links = false` is drafted, no question comes, `--debt docs/adr` is `E-CLI-USAGE`. **C8**: no `held:` line.
- **`init --links`**: `E-CLI-USAGE … --links is no option of tessr init`, five tests.
- **The seven that pass** are guards: five of C5, the `check_links = false` written by hand, the count of C8's fixture. C5's
  can fail: with one more `git ls-files` and one more file opened by the arm, its two counts fail; with one word of the message
  changed, its two answers do. Its records are three equal runs, on an engine already started: the start of an engine asks git a
  varying number of times under load.

**Not proved.** What follows a test's first failure has never run against code that has the key. For C7 I put the state the
contract asks by hand, and the rest of each test then held: the landing, the refused rename, the notice, the move.

## 3. What the contract leaves open

I chose nothing: no test decides these.

1. **A page edited, under `--changed`** (2.2). A link is judged "when a changed path, added or deleted, is one of the names".
   A page that stays and loses the heading a site address names is neither: the full check refuses the link and the hook
   lets it through. Today a path link is judged when its target is edited. C10 is silent. Blocking, in my view.
2. **Which links read a stated id** (2.2, C3): a link in the site only, or any link to a page under a root, such as
   `site/content/guide/Start.md#caps` in the root `README.md`? The text says "on that page", C3 tests the first alone.
3. **C8, over a landed configuration.** `--debt site/content` cannot be passed: a landed configuration already judges those
   links, the declaration brings no finding there, and `tessr` refuses the answer (`E-CLI-USAGE`). The test declares without
   it, the home page being debt already, so `<m>` counts links already in debt. The text does not say so.
4. **C8, the repository root.** With the pages at the root, `/guide/` is the tracked folder `guide`, so a path: the line reads
   `1 of 2`, not `2 of 3`.
5. **C8, `--json`** names no field. The test asks for one object with the folder and both counts.
6. **C8, "after the `debt:` line".** `init --defaults` and `setup declare --debt` print no `debt:` line today. The test asks
   for the order only where there is one.
7. **C11, "before its `next:`".** `registry move` prints no `next:`. The test asks for the order only where there is one.
8. **C7, the root.** `init` declares no Registry over `0001-a.md` at the root, so only `setup declare .` is tested there.
9. **C4, "leaves `/faq` refused in that commit"** is true of `check --tree staged`, not of the hook: it judges what a commit
   changes, so it lets through a dead link that the Default branch already holds (run with `links.untracked`). The same for C7's
   unlisted file after the move. The tests ask the check, never the hook, there.
10. **C4** gives no `next:` for the refusals. The test asks that there is one.

## 4. Older tests that contradict C7

They expect the drafted key, and the builder may not change a test, so the lead must have them rewritten:
`test_detect_links.py`, `test_detect_statements.py`, `test_cli_declare.py`, `test_cli_declare_debt.py`, `test_cli_init.py`,
`test_adoption.py`, `test_adoption_root_registry.py`, `test_move_declarations.py`, `test_move_redeclare.py`. Read by `grep`, not
run against a build that has the change.
