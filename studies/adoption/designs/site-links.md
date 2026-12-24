# `site-links`: links right on the site, wrong as paths

**State: the design is written, the contract is not minted.** Minting was refused by the session's permissions, so the
draft record and criteria stand, without ids, in `site-links-contract.md`, with the commands that mint them.
No design here touches a number: the promise is unchanged.

## 1. The need

14 projects, 3,577 false findings, 370 without hugo-docs; 174 anchors that differ by letter case alone in 8 projects;
and `check_links = false` drafted for a whole folder in 7 projects, over 401 refused links, of which some are real.
All counts below are computed by `site_links_count.py` on the pinned clones, with the links arm's own code. Its base
run gives the trials' findings link for link: no row unmatched, but for 20 of peps (a `.rst` copy) and 1 of rhel9-cis
(a replayed commit). It counts 175 case-only anchors, the 174 and one in an unused definition. No site was built.

## 2. The causes, sorted

| Cause | Findings | Projects | What would read it |
|---|---|---|---|
| An address from the site's root, `/x/`, or a page by its `.html` name | 1,732, and 266 whose page lands and whose anchor then fails | hugo-docs, rgaa, who-immz, ss14-docs, prom-runbooks | the folder served as the root |
| of these: the root alone is enough | 91 | hugo-docs, rgaa | the root |
| of these: no extension | 842 | hugo-docs, rgaa, prom-runbooks | trying `.md` |
| of these: a page served in lower case (`AsTime.md` as `/astime/`) | 776 | hugo-docs | comparing with the path in lower case |
| of these: `.html` | 23 | who-immz, ss14-docs | trying `.md` for `.html` |
| A folder's index | 0 false; 4 deletions unseen without it (rgaa) | rgaa | the index file, not the folder |
| Notation of one site: `[t](g)`, `{{% eturl %}}`, `#term` sent to a glossary | 1,049 + 36 + 73 | hugo-docs, rgaa | that site's own code |
| Another anchor rule: definition terms (the 266 above among them), pages assembled from pieces | 442 + 33 | hugo-docs, who-immz | that site's own code |
| An id the heading states, `{#x}` or `{: #x}` | 13 | ruff, rust-rfcs, go-proposals, hugo-docs | reading it |
| Files the build makes or copies | 91 + 36 + 21 + 18 + 9 | ruff, who-immz, cosmos-sdk, go-proposals, nist-oscal | `links.untracked`, built |
| `../../issues` above the root | 7 | nist-oscal | a URL |
| Letter case of the anchor | 175 | 8 projects | section 5 |
| Relative links that count on the trailing slash | 0 | | |

gesetze and future-standards have no false link finding: neither changes under any design.

## 3. The designs

**A. One key, one fixed reading.** hugo-docs writes:

```toml
[links]
sites = ["content/en"]
untracked = ["**/g", "**/{{%*"]
```

A link refused as a path, written under `content/en`, is read once more as the site's address: `/methods/time/`
tries `content/en/methods/time`, then with `.md`, then its index file, then the same in lower case. It is refused when
none is tracked. No key for the extensions: each one tried is in the table, and none was wanted without the root.
After the landing, `tessr check` refuses 446 links there in place of 3,207, and a deleted page is told so (to be built):

```
E-LINK-TARGET … the link to /methods/time/ resolves to methods/time, no tracked path of the staged tree, and to no page of
the site content/en, read as content/en/methods/time …
```

**A2. The same with the extensions and the index as keys.** Same counts. Three keys to learn for one fact.

**B. A preset per generator**, `links.generator = "hugo"`. It adds to A only what is the generator's own: here
definition terms, 383 more findings, in hugo-docs alone, which had turned that option on. It still needs the root:
hugo-docs mounts `content/en`, and `.eleventy.js`, `docusaurus.config.js` and `config.mjs` are programs that `tessr`
would have to run. It must follow each generator's releases. It reads neither `g` nor the glossary's `#`.

**C. No site rule**: `links.untracked` for the folders of addresses, debt for the rest. Built today. ss14-docs writes
`untracked = ["en/**"]`. The list is unjudged for good: a deleted page is never seen.

**D. No key at all**: try `.md`, `.html` and lower case for everybody. It removes 19 findings, because the root is
what is missing, and it changes the answers of a repository that declared nothing (rule 3).

| | False removed | without hugo-docs | Of these, refused again if the page is deleted | True hidden | Costs |
|---|---|---|---|---|---|
| A, `sites` alone | 1,745 | 69 | 1,745 | 0 | one key |
| **A with `untracked`** | **3,006** | **245** | **1,745** | 0 | one key, and patterns for what the build makes |
| B, with Hugo's terms | 2,128 | 69 | 2,128 | 0 | a rule set per generator, and still a root |
| C, `untracked` alone | 3,222 | 229 | **0** | 0 | patterns; 18 sections listed by hand in hugo-docs |
| D | 19 | 18 | 19 | 0 | every repository's answers |

"Removed" also counts 7 the trials called true and `needs.md` calls false (the stated ids), and in the rows with
`untracked` one noise and one undecided. The third column is a test, not an estimate: the script deletes the page each
accepted link lands on and judges again.

## 4. The choice: A, beside `links.untracked`

C removes more and sees nothing. A removes what can be decided and keeps judging it, and `untracked` keeps the one use
it was made for. The contract also holds the explicit ids (13 findings, 4 projects), read only for a link and a page
under one declared site, since GitHub does not make them: all 13 are such links.

**The lower case is the part to challenge.** One project of the thirty needs it, which rule 4 says to leave out. I kept
it because it is Hugo's default, not that project's option (from my knowledge of Hugo, not from the clone), and without
it 776 of 1,676 stay refused there. Removed, the rest of the design stands.

**What A hides.**
- A link right on the site and dead for a reader on GitHub: all 1,745.
- A generator that serves no `.html`, or keeps the capitals: the link is accepted and dead. None in the thirty.
- The anchor GitHub's rule gives a heading that states another id: still accepted, as today.
- A page moved by its front matter (`slug`, `url`) is refused at its address, and accepted at its file's, where it is
  dead.
- A page the generator does not make (absent from `SUMMARY.md`, `render: never`, expired) is accepted. None of the 1,732
  is one, as far as the sources show. Nor is a relative link read one folder too deep by a browser, on a site whose
  pages end in `/`: hugo-docs holds one, which its render hook repairs.
- 4 links of hugo-docs stay refused, `/functions/urls/absLangURL/`, which write capitals. The site replaces each by the
  address of the page `GetPage` finds (`layouts/_markup/render-link.html`). If that search ignores case, which I
  did not run, the 4 are right and refused wrongly.

**Where the root is named: one line, never a question.** `first-minute` answers no to hugo-docs, rgaa, ss14-docs and
prom-runbooks, and each no offers `links`. A no judges no link, so it can name no root, and Enter writes nothing. The
answer `links` and `tessr init --links` do judge them. There, and in every declaration, a `held:` line stands after
`debt:` and before `next:`, with the folder, its count and the two steps, `sites = ["content/en"]` then `tessr fix`.
In hugo-docs the first landing then lists 487 files and not 735. Over the thirty (`--root`, the repository root tried
too):

hugo-docs `content/en` (1,940 of 1,944 such links), rgaa `src` (33 of 33), ss14-docs `src` (5 of 5), prom-runbooks
`content` (1 of 1), and none where such links land nowhere (k8s-keps 19, ember-rfcs 1).

It cannot see who-immz, whose links do not start with `/`. The offer of `links` says today that a link that starts
with `/` is judged as a path of the repository; `first-minute` owns that text, and it should add `or of the folder
links.sites names`.

## 5. Letter case: refused, with the exact anchor

One behaviour: `#Troubleshooting` for the heading `troubleshooting` stays `E-LINK-ANCHOR`, and its `next:` gives the
anchor to write. The verdict, the code and the exit do not change.

- **Known, from the renderer's rule and no build**: 85 are dead (rust-rfcs 81, ss14-docs 4): mdBook writes lower-case
  ids and a browser compares exactly. 13 are right (go-proposals): Gitiles keeps the capitals, and to
  refuse them is wrong.
- **Not known**: 77, read on GitHub or on a site nobody built (ember-rfcs 44, ms-terminal 13, k8s-keps 9,
  swift-evolution 8, cosmos-sdk 3). GitHub's page script may forgive the case. No network, so not tested.
- **Why refuse.** Accepting would hide the 85. The repair, one word in lower case, is right on GitHub whatever its
  script does. At adoption the 77 are debt and block nobody. If GitHub forgives the case, the cost is a repair nobody
  needed. To settle it: open one such link of ember-rfcs on GitHub.
- `tessr fix` does not write it: `RUL-200` point 5 says a fragment is never rewritten. The `next:` offers two ways, the
  anchor or a heading, so what `ADR-8` and `UC-3` promise of a finding with one repair stays true.

## 6. Defect 12: the files, not the folder

`init`, `setup declare`, `setup detect` and `registry move` stop writing `check_links = false`. In the first two, the
files that hold a refused link go into `citations.debt`, by the question asked today for every other folder. `setup
detect` prints them and lists none, since the owner decides. `registry move` writes nothing: its commit may carry no
list, and the Default branch judged those links before the move. The key stays, for the owner who writes it.

| Folder | Files | Links unjudged today | Refused, in files | Judged and blocking after | Judged as debt after |
|---|---|---|---|---|---|
| govuk-aws `docs/architecture/decisions` | 38 | 13 | 1 in 1 | 11 | 2 |
| cosmos-sdk `docs/architecture` | 65 | 151 | 1 in 1 | 136 | 15 |
| go-proposals `design` | 128 | 301 | 53 in 13 | 216 | 85 |
| mastg `best-practices` | 76 | 3 | 1 in 1 | 2 | 1 |
| rust-rfcs `text` | 657 | 3,861 | 310 in 121 | 2,497 | 1,364 |
| k8s-keps `keps/sig-node` | 139 | 6,361 | 35 in 20 | 5,256 | 1,105 |
| slips, `slip-*.md` | 24 | 94 | 0 | 94 | 0 |
| **All** | **1,127** | **10,784** | **401 in 157** | **8,212** | **2,572** |

The cost: a listed file's citations stop blocking too, and one question per folder that holds such a file, 1 in four
projects, 2 in go-proposals, 20 in k8s-keps. That is a question more at `init` for a project with dead links, and
none for one without. `RUL-168` point 4 already asks for it. Debt is the default, so Enter gives a state that is safe.

## 7. If the choice is wrong

`links.sites` is given up in one commit, which removes the item and lists the files it leaves with a dead link. If the
owner refuses the key, sections 5 and 6 stand alone, and C covers the rest, blind.

**The commit that declares a site must also remove the debt it pays**, 248 of the 735 files in hugo-docs, 8 of 41 in
rgaa. Today's rules refuse both orders (the review showed it on `links.untracked`). So a change of `links.sites` and
`citations.debt` alone is judged by its own lists, as a change of the outcome lists alone is.

## 8. Rulings and sentences to change

**`RUL-200`, point 1.** Old: "Nothing of that arm judges a link, and a link's destination is still read as a path."
New: "Nothing of that arm judges a link, and a link's destination is still read as a path; the links arm alone reads
one that is no path, in a file under a folder that `links.sites` lists, once more as an address of that site." Points
3 and 5 stand: no reader follows a site address, and no act rewrites one. If the owner says no, sections 5 and 6 need
no ruling.

`RUL-168` and `RUL-169` need no change: section 6 applies them. Also to rewrite, once built:
- `ADR-8`, section 2: "against the repository root when it starts with `/`"; "`tessr init` and `tessr setup detect`
  write `check_links = false` for every Registry they discover"; "writes `check_links = false` when the new folder
  holds a markdown file"; the lists of keys that loosen, that tighten, that a bump and a redeclaration may carry; the
  outcome-only change, beside which the site change stands; what `--changed` judges; the promise that a move's commit
  passes the links arm.
- `ADR-5`, "is declared with `check_links = false`"; `ADR-1`, the keys that loosen judging, and the list of what
  the schema absorbs; `ADR-26`, sections 2.14, 2.19, 2.21 ("One rule for `check_links`, one writer") and 2.25 (what a
  declaration asks and drops, where its example is a drafted `check_links = false`).
- `UGD-2`, section 6.1; `UGD-7`, sections 1.3.1 to 1.3.5, 1.10, 1.11, 1.14.1 and 1.17.2; `UGD-15`, the `links` keys
  and the rules across keys; `UGD-20`, `E-LINK-TARGET`, `E-LINK-ANCHOR`, `E-CHECK-DECLARE` and `E-CHECK-BUMP`;
  `UGD-21`, where it speaks of `check_links`; `UG-2`; `UG-15`.
- Criteria that expect the drafted key: `AC-172`, `AC-318`, `AC-342`, `AC-345`, `AC-395`, `AC-465`; to reread: `AC-125`,
  `AC-141`, `AC-248`, `AC-294`, `AC-299`.

## 9. What the prototype must prove

1. On hugo-docs, rgaa, ss14-docs, prom-runbooks, who-immz, ruff, rust-rfcs and go-proposals, `tessr check` gives the
   counts of A above, and refuses again each link whose page is deleted.
2. On the 22 others, with no key, every byte of `check --json` is the one before, the `next:` of a case-only anchor
   aside, and the time of a warm check does not move beyond its noise.
3. On the seven folders of section 6, `init` or `setup declare` writes no `check_links`, and renaming a file that
   an unlisted file links is refused (in go-proposals, `17503`, which `26903` links: silent today).
4. `tessr init --links` names the folders of section 4 and no other, and a plain `init` names none.
5. In hugo-docs and rgaa, the site's commit removes 248 and 8 entries, passes the hook, and leaves the Default branch
   green.
6. `check --changed` equals the full check when a page that a site address names is added, moved, edited or deleted.

## 10. Left out

- An accepted address as an edge to the Entry it lands on: no count of `needs.md` asks for it.
- A site inside a site: no project of the thirty has one.
- Hugo's definition terms, the `g` notation and the glossary's `#`: one project each. `untracked` or debt.
- Pages assembled from pieces (who-immz, 33): debt, one file.
- A site under a path, `/rfcs/x`: no link of the thirty needs it.
- `links.untracked` proposed by `init`: 175 findings in 5 projects would profit, but which files a build makes is in no
  file `tessr` can read without running it.
- Unused link definitions (rust-rfcs, 174): a real cause of noise, not of a site.
