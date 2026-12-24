# Review of `formats`, against what the repository holds

Read at `ff80798a`: the design, `ADR-draft-198223-1`, and `AC-draft-198223-2` to `AC-draft-198223-9`, named here C2 to C9.
**V**: I ran it with the `tessr` of main (build `3a7544fe983f`; none of the design is built), on fixtures in
`review-formats/` of the scratchpad, or on the pinned clones. **I**: inferred from the text or the code.

**Verdict.** Six points block. None asks for another design: a number by name with the text read whole still stands. The
first lines say "The chosen design keeps it", and B1 is a case where it does not.

## The points that block

| # | The sentence | What it meets | What would settle it |
|---|---|---|---|
| B1 | "The chosen design keeps it"; C2: "`peps/pep-0010.md` is no candidate of `peps`: no finding names it"; section 3: the refusal "keeps the promise for each format that is not read" | ADR-2.2, the promise. With the counter at 9, the next mint writes `pep-0010.rst`, and 10 names two files, both green (I). C2's fixture hides it: its removed 12 puts the counter past 10. The refusal of 2.5 reads only a first grant, and AC-464 never refuses a Registry "whose Ledger holds a row". **V**: `0001-a.md` beside `0002-b.txt` and `0003-c.txt` declares, adopts 1, and `mint --plan` offers 2. C8 asks for that very case "as before" | Say it in the first lines. Then either every grant passes over a number that a file of a listed suffix states in the storage, or `check` names such a file. C8 gets the mixed folder, C2 a counter below 10 |
| B2 | C5: `JEP-999` in a listing block "is `E-CITE-UNKNOWN`, its `next:` naming the directive `tessr:ignore`" | RUL-206, point 1: "`E-CITE-UNKNOWN` names no exemption, in a text read whole as anywhere"; ADR-26.2.24.7 and AC-369 say the same. **V**: the `next:` in a `.rst` file is `tessr system fetch && tessr check …` | Drop the clause. Then face the cost: an example id in a literal block is a finding whose `next:` never says how to take it out. `tessr explain` does |
| B3 | 2.1: "its candidates are the files of its template's suffix"; design 4.C: `749 numbered` and nothing else | ADR-5.2: under `"all"`, the default, each unnumbered file is a candidate. python/peps holds 20 more `.rst` files under `peps/` (**V**: `contents.rst`, `api/index.rst`, 18 more in subfolders). **V**, on a Markdown twin: `E-ENTRY-UNREGISTERED` for each, `check` exits 1. C2's own `peps/notes.rst` is such a file, so its tree is red, and C4's "`tessr check` finds nothing" cannot hold there. The four names that are never entries are written `.md`: nothing says whether `README.rst`, `index.rst` and `README.adoc` join them | State the four names for each suffix. Show the `not numbered` lines and the `--candidates named` hint in the example. Say in C2 what becomes of `notes.rst` |
| B4 | 2.5: the first grant is refused `E-MINT-NUMBERING` "as another numbering is"; C8 gives no `next:` | ADR-2.2's evidence is files that **state the prefix**; `0001-a.txt` states none, so this is a new rule. Its built `next:`, walked in `_numbering_next`: files already in the storage give `tessr setup detect notes`, the landing, `tessr setup converge`. That adopts nothing, and the mint is refused again (I). For `.rst` files under a `.md` template the right act is another `file_name`. "Numbered" is not defined for a suffix that no template reads: is `2024-notes.txt` numbered? | Write the two `next:` lines, one for an unread suffix, one for a read suffix that is not the Registry's, and run each as printed. Say which name rule counts a file, the year rule of ADR-4.2 included |
| B5 | C9: a repository that declares neither key keeps "the bytes the build before gives", `tessr init --plan` included, on a fixture of 200 `.rst` files; its title: "keeps every answer" | Section 2.5 and design 6 change answers for exactly that repository: a first grant refused, a declaration refused, `init` naming the folder. If the 200 files are numbered C9 fails on a right build; if not, it tests little | Name the answers that change, and have C9 hold for every other. Say whether the 200 files are numbered |
| B6 | C5: "`JEP-1.context` is refused `E-CITE-SECTION`" on `== Context` | It passes on today's reader, which knows no `==` heading: a build that does nothing for sections is green. The reader is chosen by Entry, not by suffix. **V**, `node_table` on bytes as they are: `Context` over `-------` in `.rst` gives `.context` and `.context.1`; in `.adoc`, a line before a `----` listing becomes a section | Fixtures that a Markdown reader would misread: an underlined title in `.rst`, a list, a `# Title` and a line before `----` in `.adoc`. Each gives no Address, no name and no link |

## To repair

| # | The point | Source and evidence | What would settle it |
|---|---|---|---|
| R1 | `setup declare` on python/peps as it stands is refused, exit 1. Design 4.C and "749 adopted" (8.1) say otherwise | RUL-159.4, AC-512. **V**: `peps/pep-0837.rst` deleted by `5561ea90` ("Renumber to 840"), stated again by another document in `c5f3f18f`. Its true blobs, named `.md`, give `E-HISTORY-NUMBER`, `next: … --reused PEP-837` | Put `--reused PEP-837` in the example and the prototype's proof |
| R2 | A draft's id line is fixed as `# `. A `.rst` draft has none, and python/peps opens each document with `PEP: n`, so an author replaces it | `_draft_source` and `_grant_edits` (line 1, column 2) in `engine/service.py`. **V**, in Markdown: that edit gives `E-SYNC-CONFLICT`, `restore the first line "# …"`, which would be wrong text in `.rst` | C4: the lead, the column and the `next:` of each format, and what a draft with a header does |
| R3 | A longer prefix leaves a short underline, and rule 2.2 then reads no title | `registry migrate` rewrites the id on the title line; C4 covers only the draft, whose id shrinks | The rewriter mends the underline, or a stated loss. A case in C3 or C4 |
| R4 | `Queues: a plan` as a first line. `<Name>` has no grammar, and `ADR-n — Storage: use Redis`, minted, may read as a header. "Else" does not say whether a header with no `Title:` falls to the section title | Section 2.2, C3 | The grammar of a name (no space, say), and a case for each |
| R5 | One number, two suffixes in history: a `.txt` deleted one day and a `.rst` added another, or `0001-a.html` built beside `0001-a.rst` and later deleted. And a `.md` Registry never reads a deleted `.rst` | 2.1, third point; RUL-159.4. **V**: a rename with an edit in one commit passes; in two commits it is refused | A case for each in C2. Say why the reading goes one way |
| R6 | Moving between formats: `tessr registry move jep --template "{n}/README.md"` would rename AsciiDoc files to `.md` with no word. A series converted a few files at a time is "one format" at no moment | 2.1; UG-16 | Refuse a change of suffix, or say it renames and converts nothing. State the limit for a mixed series |
| R7 | "In the editor, `.rst` and `.adoc` files get no hover […] the language server is offered for Markdown alone" | UG-5.2.4: "markdown; any other text file Tessera reads is served too". Only the VS Code extension and the plugin's `.md` map stop there | Say which clients. Say what the server answers on a role, whose token holds no prefix |
| R8 | The block for agents says "an id in backticks, as here, cites nothing", and so does the skill | `registries/agents.py`. False in `.rst` and `.adoc`, where ``` ``ADR-n`` ``` is read | One more sentence where a Registry has such a suffix; design 7 lists it |
| R9 | A role whose text holds an id: `` :pep:`PEP-8 <8>` ``. One Citation or two? | ADR-7.2 rules it for a link's text. **V**: 41 of 3 635 one-line roles of the 749 documents hold `PEP n` in their text; with `cite_separator = "space"` each is read twice | Decide it, and add the line to C6 |
| R10 | `cite_roles` names no schema act, no number among the rules across keys, and no order for a removal | ADR-1.2: a key is absorbed or bumps; ADR-4.2: S16 to S19, "lands alone" | One sentence each, for the key and for the wider T6 |
| R11 | C5 refuses an export with `E-KB-POLICY` | ADR-30.2.5: what stands in shown text where no cut reaches is `E-KB-RESIDUE`; `E-KB-POLICY` is a policy file that cannot be read | `E-KB-RESIDUE`, or a code of its own, and its two ways out |
| R12 | `init` over a folder of `.rst` files has no criterion. **V**: over `docs/adr/0001-t.rst` it drafts `adr` with a Markdown template, `0 files` | Design 6 says it "is announced as a Markdown one is"; the record is silent. A folder with 40 `.rst` and 5 `.md` files is not decided | A criterion: which suffix is drafted, in a recognised folder, another folder and a mixed one |
| R13 | `E-DECLARE-FORMAT` is ruled twice, and not alike | `ADR-draft-77aa66-1.2.8`, of `first-minute`, counts files in folders named by a number, and its `init` leaves out `.html` and `.textile`. Design 6 still says "Not agreed yet" | One record rules it, the other cites it |
| R14 | Its `next:`, `tessr setup declare <folder>`, is refused `E-DECLARE-PREFIX` for a folder with no known name | UG-2; C8's own command carries `--prefix` | Add `--prefix <PREFIX>` |
| R15 | Section 4 lists five places that take the suffix; design 7 lists four texts | The list below | Take it whole |

## Every place that assumes Markdown

**Decided by the contract:** T6, S8, S14, `is_candidate`, the default name, `DRAFT_NAME`, the detection's twelve
shapes, the history's candidates, a mint's bytes, links of the two formats, forms and shapes.

**Not decided, a builder would guess** (file under `src/tessr`, then the case):
- `config/config.py`: `NEVER_ENTRIES` (B3); `_FOREIGN_ID`, so `eip-1.rst` is withheld from no folder; the untracked files.
- `config/declare.py`: `discover`, `root_records`, `root_prefix` (R12); a series at the root in `.rst`.
- `registries/adoption.py`: the rename offered to an unnumbered or misnamed file ends in `.md`, twice.
- `registries/drafts.py`: `written` cuts `.md`. `engine/service.py`: the draft's path, its lead, its column (R2).
- `registries/index.py`: the key of an Entry's address table holds no format, so one content under two suffixes shares it.
- `documents/forms.py` and its callers in `brief`, `identity`, `navigation`, `knowledge`, `detect`, `citations`: B6.
- `registries/history.py`, `converge.py`: the masked form is Markdown's; a move that edits a link is not proven. Say so.
- `citations/horizon.py`: numbers freed by a Horizon are not listed for the two formats.
- `citations/resolution.py`: "holds no markdown file" sends an unknown id of an `.rst` Registry not yet adopted to another folder.
- `kb/view.py`: a withheld folder is known by `README.md`; it stands only while the export is refused.
- `citations/hints.py`: titles, not sections, may match a prompt. No sentence says it.

**Texts that become false, beyond design 7:** UG-2, UG-8, UG-15.4 and UG-16; UGD-2, UGD-7 (a Registry that holds no
Entry), UGD-8, UGD-9 (the masked form), UGD-15, UGD-16.1, UGD-20; ADR-5.2 (`every .md file under the path`).

## Remarks
- While drafting, a role cannot cite: a Provisional id is no number. One line in section 2.4.
- `check_links` on such a Registry does nothing: refuse it or say so.
- Numbers 9000 to 9003 and 9999 were stated at the root of python/peps and are not live. They lie outside `peps/`, so
  2.1 never reads them; design 8.6 should say that it speaks of deleted files alone.
- More than the need asks: `cite_roles` on a Markdown Registry, and five unread suffixes where the trials showed none.

## Checked and found sound
- **Claims against the clones (V):** 749 and 67 documents; `Title:` in all 749, none folded over two lines; `= JEP-n` on
  line 1 of all 67, n the folder's; 3 635 one-line roles plus those over a line, near the 3 671 stated; `jep/207` line 387
  is dead, and 8 dead targets begin with `/jep/`.
- **The directive in a `.rst` comment** works today, and takes one line only (V).
- **A Markdown link into a `.adoc` file** keeps its answer, a fragment such as `#context` unjudged (V).
- **RUL-15** is rewritten in place, as RUL-139 asks; RUL-24 and RUL-44 need no change.
- **Why a role is declared**, its evidence bar and its reading from the Judged tree follow RUL-210.9 and ADR-4.2.
