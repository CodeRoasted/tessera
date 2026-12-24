# Review of `site-links`, before any test exists

**Verdict: repair, no redesign.** Four points block. The choice (one key, one reading) stands, and so do its counts.
Read: the design, the contract, the script; RUL-164, 165, 168, 169, 200; ADR-1.2, 7.2, 8.2, 26.2.19, 26.2.21, 26.2.25, 30.2;
AC-171 to AC-173, AC-318, AC-342 to AC-345, AC-394, AC-395; `UGD-2`, `UGD-7`; the text of `first-minute` in its working tree.
**V** means a command showed it here. **I** means inferred from the text or the code. No site was built. No prototype exists.

## 1. What blocks

| # | The sentence | What it meets | What would settle it |
|---|---|---|---|
| B1 | §2.2 "An accepted address is an edge"; C1, last point | RUL-200, point 3: "What a tree's readers list does not depend on what its configuration judges." ADR-7.2: the edges are "never" a function of what the configuration judges. With the key, they are. The design changes points 1 and 5 only | Drop the edge: no count of `needs.md` asks for it, and point 5 then needs no sentence. Else, put point 3 before the owner, old and new |
| B2 | §2.1 "takes effect once it lands", beside §2.4, §2.5 | The route the `held:` line opens turns the Default branch red. The first landing lists the files as debt; the key lands later, alone; each file it repairs whole is then `E-DEBT-STALE`. V, on today's twin of the key, `links.untracked` (section 3): the commit passes, then `check --tree default` exits 1. Key and paid entries in one commit: refused, `E-LINK-TARGET`. In hugo-docs, 248 of the 735 files with a refused link; rgaa 8 of 41 | Decide one commit that passes, for example: a commit that only adds to `links.sites` and removes the debt it pays is judged by its own list. Or have the line give the order before the first landing: write the key, `tessr fix`, commit. Add the criterion |
| B3 | C7, "`tessr registry move`, of a Registry with no Entry" lists the files as debt | ADR-8.2: a tree that redeclares a Registry "carries none: its list entries split as before"; AC-345. V: the commit is `E-CHECK-DECLARE`, "redeclares adr and also changes citations.debt" (section 3) | Leave the list out of `registry move`. V: such a link is already refused on the Default branch before the move, so the move brings no finding. Its `next:` may name the list, to land first |
| B4 | §3 "Each of the 1,732 links is refused again when the page it names is deleted"; C1, second point | The commit hook runs `--changed`, and C5 keeps a link only when its file or its **path** changed (`src/tessr/citations/links.py`, `judge_links`). `/faq` resolves to `faq`, so deleting `site/content/faq.md` skips it. A builder who misses this passes C1 to C8, and the hook lets the deletion through (I) | A criterion on `--changed` and on the hook: the page deleted; and a file added that becomes the page in place of another (`guide.md` beside `guide/_index.md`) |

## 2. To repair, and remarks

| # | Severity | The sentence | What it meets | What would settle it |
|---|---|---|---|---|
| R1 | repair | §2.2, the deepest root; C1 with `["site", "site/content"]` | Nested roots break two promises. Removing the inner item changes the root of its files, so a link refused becomes accepted "at once", from a branch: ADR-8.2 calls a tightening only what judges a superset. Adding an inner one refuses links that were accepted, against §3 "refuses nothing that was accepted" | Refuse an item under another. No project of the thirty needs two |
| R2 | repair | §2.2 "any other to the folder of its file" | A bare `#x` has an empty path. Read to the letter it joins the folder, whose index may hold `x`: a dead link passes. `resolve` gives the file itself | Say: an empty path is the file. Add to C3 `#overview` in a sibling of `_index.md`, refused |
| R3 | repair | §2.2 "`{#x}` or `{: #x}`" | rust-rfcs writes `{ #overload }`, with a space: 5 of the 13 findings counted. V | State the grammar with spaces, and put that form in C3 |
| R4 | repair | §2.5, C8: "When `tessr init` or `tessr setup declare` finds refused links" | `first-minute` answers **no** to hugo-docs, rgaa, ss14-docs and prom-runbooks, the four this line is for. A **no** checks no link, and Enter and `--plan` write nothing: their links are judged only after the answer `links` or `tessr init --links`, which no criterion here names. Point 4 of section 9 cannot be shown on a plain `init` | Name that door in §2.5 and C8, and the place of the line: after `debt: … in … files`, before `next:`. Both pieces add a key to `[links]`: say that `sites` is valid beside `alone` |
| R5 | repair | §2.4 "which ask nothing, add the file to `citations.debt`" (`setup detect`) | RUL-168, point 4: "the user decides there". ADR-8.2 on the paid entry: listing files "accepts debt, which no `next:` and no rewriter does". The design says that RUL-168 needs no change | Let `detect` print the files and the line to write, or give the owner the sentence |
| R6 | repair | §4 is silent on what debt loosens | A listed file's **citations** stop blocking too; under `check_links = false` they blocked. rust-rfcs: 121 files, k8s-keps: 20. The design says it, the record does not | One line in Consequences. No number is given twice by it: the promise holds |
| R7 | repair | §2.2, `E-LINK-TARGET` "names both readings" | Its `next:` is not decided. Today's says "add the file it names", which is now two files. Nor is: which reading a pattern of `links.untracked` matches; which one the `.gitignore` text names; whether a pattern or an address is tried first | A `next:` that names the page's file under the root. Say the order: path, address, then patterns, on the path or on both |
| R8 | repair | §2.3 and C6, "`tessr fix` rewrites no fragment" | ADR-8.2: `tessr fix` "writes the rewrite of every finding whose `next:` names exactly one rewrite". `UC-3`: it "writes every repair that has one answer". Both become false. RUL-200, point 5, is on C6's side | List both sentences as to change |
| R9 | repair | §2.2 "lists the link and never rewrites it" | ADR-8.2 promises that `registry move` leaves a commit that "passes C5", and `sync` renames a draft it grants. A link by address is then dead, and the printed commit is refused | Say what the act prints as `next:`, with a criterion; or rewrite the last segment |
| R10 | repair | §2.1, C4 | A site's folder renamed: the new item is not read until it lands, so every address is refused in the commit that moves the folder. Is a folder no tree holds valid? | Accept an absent folder, and write the order: add, move, remove |
| R11 | repair | C1, "holds both `gone` and `site/content/gone`" | The second holds the first, so a message that names the address alone passes | Give the whole message |
| R12 | repair | §2.5 "a folder above their files" | Is the repository root one? The script leaves it out, the text does not, and `"."` is a valid item | Say it, with a case in C8 |
| R13 | repair | Design, section 8, the sentences to change | Missing: ADR-8.2, the lists of keys that loosen, of a bump and of a redeclaration, and "writes `check_links = false` when the new folder holds a markdown file"; ADR-26.2.25 (*a declaration drops*); `UGD-7`, sections on a bump and a declaration; `UGD-20`; `UGD-21`. AC-342 and AC-345 expect the drafted line: they change, they are not only reread | Complete the list |
| R14 | remark | §4 "A page whose address its front matter sets is refused" | Half of it: the address its file would have is accepted, and dead | Add the other half |
| R15 | remark | Design, section 5: 4 links to `/functions/urls/absLangURL/`, "whether the host forgives" | No host decides. The clone's `layouts/_markup/render-link.html` replaces a destination by the address of the page `GetPage` finds. If that search ignores case (I), the 4 are right, and the refusal is false | Correct the sentence |
| R16 | remark | C5, "the bytes the build before the key prints" | Needs that build, or recorded answers, as `AC-draft-77aa66-8` of `first-minute` asks | Say "equal recorded ones" |
| R17 | remark | "address", and the labels `C1` to `C8` | An Address is a declared name of another thing, and C1 to C6 are `check`'s arms: "C5" has two meanings in the design | "site address" at first use; the ids once minted |
| R18 | remark | The key and the schema | ADR-1.2: a schema no release has carried absorbs a key. Schema 15 is one (RUL-214) | One sentence |

## 3. The two trials, with today's `tessr` (build `3a7544fe983f`)

Throwaway repositories, local bare remotes, engines stopped. `links.untracked` stands for `links.sites`: both loosen.

```
# init --defaults listed guide.md as debt and landed; then the key alone, committed (hook passed) and pushed
tessr check --tree default  ->  E-DEBT-STALE … guide.md is listed in citations.debt and holds no finding …  exit 1
# the key and the removal of "guide.md" from debt, in one commit
git commit                  ->  E-LINK-TARGET: guide.md:3:1 …  exit 1
# registry move adr --path new/adr, check_links replaced by the file in citations.debt
tessr check --tree staged   ->  E-CHECK-DECLARE … redeclares adr and also changes citations.debt …
```

## 4. Dead links that pass

I wrote the reading again from the contract's words and ran it on the pinned clones: the same 1,732. **None of them is dead
in the thirty, as far as the sources show.** These forms would pass and be dead, tried on the real trees (V that they pass):

| Link | Lands on | Why it is dead |
|---|---|---|
| ss14-docs `/en/templates/legacy.html`, `/ru/templates/stub.html` (a translated folder) | the `.md` file | not in `src/SUMMARY.md`, so mdBook makes no page. 13 template files are so |
| hugo-docs `/_common/` | `_common/_index.md` | its front matter says `render: never` |
| hugo-docs `/methods/page/sites/`, a **real** link | `methods/page/Sites.md` | right today; `expiryDate: '2028-02-18'` ends the page and leaves the file |
| ss14-docs `/en/general-development/setup.md` | the file itself | a site serves `.html`, not `.md` |
| `multilingual` in hugo-docs `menus.md` | `multilingual.md` beside it | from `/content-management/menus/` a browser goes one folder too deep. There a render hook repairs it (a site without one: I) |

The first four fit §4 "an address some generator does not serve may be accepted". The last does not: it is wrong for every
site whose pages end in `/`. Say it there. The rule for it is not worth a key: one link of the thirty has the form.
Refused, as they should be: `/fr/about/`, `/en/about/`, `/ru/index.html`, `/functions/time/ASTIME/`, `/methods/time/astime.md`.
A stale name is refused: with its page deleted, each of the 1,676 links of hugo-docs lands nowhere else.
A case difference passes only toward lower case. That is right in Hugo and dead where a site keeps capitals: none here.

## 5. What I checked and found sound

- **The counts.** The script run again (4 min) gives every row of the design's sections 1, 3, 4 and 6: 3,207 and 1,676 in
  hugo-docs, 33, 18, 5, 1; 401 refused of 10,784 links in seven folders; the four folders of `--root`, and no other.
- **By hand, source against site configuration**: 5 of ss14-docs (each in `SUMMARY.md`), 18 of who-immz (each page in
  `sushi-config.yaml`), 1 of prom-runbooks, 33 of rgaa (`src`, no `permalink` in its pages), 18 of hugo-docs drawn at
  random, 5 of ruff (`{: #lint_preview }`, `attr_list` on), 5 of rust-rfcs, 2 of go-proposals. All right.
- **The path first**, the order of the names, and case refused with the exact anchor: no source contradicts them.
- **C7 on `init` and `setup declare`** applies RUL-168 and RUL-169, and its fixture fits by the rule of `first-minute`, whose
  design leaves defect 12 to this piece. The two pieces agree on it.
- **Who declares nothing**: no key, no question but where a dead link is, no second reading.
- **The promise**: no number is touched.
