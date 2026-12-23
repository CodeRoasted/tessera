# `site-links`: the draft record and the draft criteria, not minted

The session refused `tessr mint`, so nothing below has an id and no file of `docs/` changed. To make it the contract,
on this branch, which drafts: `tessr mint adr "<title>"`, then one `tessr mint acceptance "<title>"` per criterion, and
move each text under the line the mint writes. Here `C1` to `C11` stand for the ids the mints will give.

## The record

**Title:** Links of a site: a folder is declared once as a site's root, a link that is no path is read as its address,
and a dead link is kept as debt file by file

### 1. Context

`tessr check` reads the destination of a relative link as a path of the repository. A documentation site reads it as
an address: `/x/` starts at the folder the site serves, and a page has no extension, or ends in `.html`. A link right
on the site is then refused. On thirty public projects read in December 2026, five hold 1,732 such links.

The two ways out hide more than they repair. `links.untracked` leaves a link unjudged, so a page deleted later is never
seen. `check_links = false`, which a declaration drafts for a folder over one dead link, leaves every link of the folder
unjudged: 10,784 links over 401 refused ones, in seven folders of the same projects.

### 2. Decision

#### 2.1. The key

`links.sites` is an optional list of folders, relative to the repository root, or `"."`. Each is a folder that a site
generator serves as the root of its site. The schema that no release has carried absorbs it (ADR-1.2). It is valid with
or without a Registry, beside `links.untracked` and beside the key that asks for links alone.

- **No folder of the list holds another**, nor is one listed twice: `E-CONFIG-SEMANTIC` at the later item, whose
  `next:` is `remove links.sites[<i>]`, `<i>` that item's index. So a file has one root at most, and removing an item
  only refuses more.
- **A folder that the tree does not hold is valid**, and serves no page. A folder is then renamed in three commits: add
  the new name, move the files, remove the old name.
- **It loosens judging.** An added item takes effect once it lands on the Default branch, and a removed one is read
  from the Judged tree at once, but for the change below.
- **A site change is judged by its own lists.** A Judged tree that differs from the Default branch's commit only in
  `.tessera/registries.toml`, and there only by items of `links.sites` and entries of `citations.debt`, is judged whole
  with its own two lists, under `--changed` too. Like the outcome-only change (ADR-8.2), it holds no text that the
  Default branch does not hold. So the commit that declares a site removes the debt it pays, `tessr fix` finds that
  debt, and the commit that gives a site up lists the files it leaves with a dead link.
- **No command writes it.**

#### 2.2. The reading

A *site address* is a link's destination read on the site. The word names no Address of Tessera.

- **The path comes first.** A link that is accepted as a path is accepted, whatever `links.sites` holds.
- **Then the site address.** A link refused as a path, written in a markdown file under a folder of `links.sites`, its
  root, is read once more. A destination whose path is empty, `#x`, is the file itself. One that starts with `/` is
  joined to the root, any other to the folder of its file. One that leaves the root is no site address.
- **The page of a site address `a`** is the first tracked file among: `a`; `a.md`; `b.md` when `a` is `b.html`;
  `a/index.md`, `a/_index.md`, `a/README.md`; then the same names compared with the tracked paths put in lower case,
  below the root. A folder with no index file is no page. When several paths give one lower-case name, the first in
  byte order is the page.
- **Then `links.untracked`**, whose patterns match the path, as they did, and never the site address. The words about a
  `.gitignore` speak of the path too.
- **The fragment** is judged on that page as on any markdown file. An id its heading states is an anchor too: at the
  end of the heading, `{` or `{:`, items parted by spaces, one of them `#` and the id, `}`, with spaces allowed inside
  the braces: `{#x}`, `{ #x }`, `{: #x .wide }`. A stated id is read for a link written under the root, to a page
  under the same root, whether it lands as a path or as a site address. For a link from outside the root it is no
  anchor: its reader is not on the site, and the repository's host does not make it.
- **The findings keep their codes.** With no page, `E-LINK-TARGET` reads `the link to <destination> resolves to <path>,
  no tracked path of the <tree> tree, and to no page of the site <root>, read as <a>; expected a tracked path or a page
  of the site, found <path>`, and its `next:` is `correct the link, or add the page it names: <file>`. `<file>` is
  `b.md` for `b.html`, `a` when its last segment holds a dot, else `a.md`. With a page that lacks the fragment,
  `E-LINK-ANCHOR` names the page.
- **Under `--changed`**, a link under a root is judged when its file changed, when its path changed, or when a path
  the change adds, deletes or edits is one of the names its site address tries, compared as above. An edited page
  counts because it may have lost the heading or the stated id that the link names.
- **A site address is judged and never followed.** Only the links arm of `check` reads it. No list of a reader holds
  it, so what those list depends on no configuration of judging (RUL-200). An act that renames files lists the site
  addresses whose page it renames, each `stays: <file>:<line>:<column> <destination> (a site address: correct it
  before you commit)`, before its `next:` where it has one, and rewrites none.

#### 2.3. Letter case

A fragment that equals no anchor of its target, and equals exactly one once both are put in lower case, is refused
`E-LINK-ANCHOR` as before. Its `next:` is `correct the fragment to #<anchor>, or add the heading or the anchor it
names`: two ways, so `tessr fix` plans none.

#### 2.4. A declaration lists files, not a folder

No command writes `check_links = false`, and a `check_links` an owner wrote is read as before.

- **`tessr init` and `tessr setup declare`** ask about the folder of a file that holds a refused link as about any
  other folder with a finding, and list in `citations.debt` the files of each answer `debt`. With links alone, nothing
  is asked and the files are listed, as for every finding there. A folder's headline no longer ends `links not
  judged`, and `"check_links"` of a drafted proposal in `--json` is always `true`.
- **`tessr setup detect`** prints the `debt:` line and the folders that `tessr init --plan` prints, and writes none of
  them: the owner decides (RUL-168).
- **A file already listed as debt** is asked about no more, and its entry stays, since its link is still judged.
  `tessr setup declare` drops only an entry whose file holds no finding left.
- **Where the debt is not computed**, as over a folder whose documents are untracked beside a landed configuration,
  the line `debt: not computed` says so and no file is listed. A dead link of such a new document is refused at its
  commit, and repaired: it is not debt.
- **`tessr registry move`** of a Registry with no Entry writes no list, since such a change carries none (ADR-8.2). A
  dead link of the new folder was judged where it stands before the move, so the move brings no finding.

#### 2.5. The line that names the root

The root is named and never asked. Where `tessr init` or `tessr setup declare` has computed the debt, by the answer
`links` or by `tessr init --links` as by a declaration, and refused links that start with `/` have a page from a folder
above their files, one line follows the `debt:` lines, where there are any, and comes before the `next:`:

```
held: <n> of <m> refused links that start with / land from <folder>: if a site serves that folder as its root, write sites = ["<folder>"] under [links] in .tessera/registries.toml, then run tessr fix
```

`<m>` counts the refused links that start with `/` in the whole tree, those of a file already listed as debt too, and
`<n>` those of them that have a page from the folder. The repository root is such a folder, written `.`. Among
several, the line names the one from which most land, the deepest of equals. A folder that `links.sites` holds is not
proposed. In `setup declare` over a configuration that has landed, `once this declaration has landed,` comes before
`write`. With `--plan` the line is printed too, and `--json` holds `"site": {"folder": "<folder>", "land": <n>,
"refused": <m>}`, `null` where there is no line. An `init` that says no and is answered by Enter has judged no link,
and prints none.

### 3. Why

- **An address that is judged is worth more than one that is silenced.** Each of the 1,732 links is refused again when
  the page it names is deleted, by the commit hook too. Under `links.untracked` none is.
- **The root is the one fact the tree does not state.** Without it, the extensions repair 19 links of the thirty
  projects.
- **The path first**, so that declaring a site refuses nothing that was accepted.
- **One commit for a site and the debt it pays.** Apart, the key's landing leaves paid entries on the Default branch,
  which `check` refuses: in one project, 248 of 735 listed files.
- **Case refused**: a browser compares a fragment exactly, and the lower-case anchor is right on every renderer met
  but one.

### 4. Consequences

- A link that lands on the site and is dead for a reader of the repository's own host is accepted.
- One fixed reading serves every generator, so an address some generator does not serve may be accepted: a page left out
  of its menu, a draft or an expired page, `.md` written on a site that serves `.html`.
- A relative link is read from the folder of its file. On a site whose pages end in `/`, a browser reads it from one
  folder deeper, so `other` beside `other.md` may be accepted and dead.
- A page whose address its front matter sets is refused there, and accepted at the address its file would have, where
  it is dead. `links.untracked` or debt covers the first.
- A listed file's citations stop blocking too, where `check_links = false` left them blocking.
- A project with dead links is asked about their folder at its declaration, where it was told `links not judged`.
- A site address of a renamed page is repaired by hand.
- A repository that declares no site does no more work: the second reading starts at a refused link under a root.

### 5. Alternatives rejected

- **A preset per generator.** It follows other programs' releases, and still needs the root, which several generators
  state in a program that would have to be run.
- **Keys for the extensions and the index.** Each was wanted by a site of the thirty, none without the root.
- **The second reading for every repository, with no key.** It changes the answers of who declared nothing.
- **`links.untracked` for a site's addresses.** It never sees a page deleted.
- **A fragment accepted whatever its case.** It hides links that are dead on sites that write lower-case ids.
- **A site address as an edge to the Entry it lands on.** Readers' lists would change with what is judged (RUL-200),
  and no project asked for it.
- **A site inside a site.** Removing the inner one would accept links it refused. No project needs it.

### 6. Acceptance criteria

C1 to C11.

## The criteria

Each opens with `**Status:** postponed`. **The site fixture** is a repository with a remote, whose Default branch
declares `adr` at `docs/adr`, holding `ADR-1.md` and no link, and `[links] sites = ["site/content"]`. It tracks
`site/content/guide/Start.md` with the headings `## First run` and `## Limits {#caps}`, `site/content/guide/_index.md`
with `## Overview`, `site/content/bare/x.txt`, `site/content/faq.md`, and `site/content/home.md`, which holds each
link below.

### C1. A link under a folder of links.sites that is no path is read as an address of that site, and refused when that lands nowhere

- `/faq`, `/faq/`, `/guide/` and `faq.html` give no finding. `/gone/` gives one finding, whose message is `the link to
  /gone/ resolves to gone, no tracked path of the staged tree, and to no page of the site site/content, read as
  site/content/gone; expected a tracked path or a page of the site, found gone` and whose `next:` is `correct the
  link, or add the page it names: site/content/gone.md`. For `/gone.html` that file is the same, and for `/gone.pdf`
  it is `site/content/gone.pdf`.
- With `untracked = ["gone"]` on the Default branch, `/gone/` is listed as untracked. With `["site/content/gone"]` in
  its place, it is `E-LINK-TARGET`.
- `git rm site/content/faq.md`, staged: `tessr check --tree staged` gives one `E-LINK-TARGET` for each of the three
  links to it.
- The link `/faq` in a root `README.md`, outside the site, is `E-LINK-TARGET`.
- `/docs/adr/ADR-1.md`, a path of the repository, gives no finding, with and without the key.
- `/../../docs/adr/ADR-1` is `E-LINK-TARGET`.

### C2. Under links.sites a page is its file, an html name or a lower-case path, and a folder is a page by its index file alone

- `/guide/start/`, `/guide/Start` and `/guide/start.html` give no finding. `/guide/START/` and `/bare/` are
  `E-LINK-TARGET`.
- `/guide/#overview` gives no finding, and `/guide/#nothing` is `E-LINK-ANCHOR` naming `site/content/guide/_index.md`.
- With `site/content/guide.md` tracked beside the folder `guide`, and `guide/_index.md` deleted, `/guide/` gives no
  finding; with `guide.md` deleted too, it is `E-LINK-TARGET`, `guide/Start.md` still tracked.

### C3. Under links.sites a heading's explicit id is an anchor of its page

- `/guide/start/#caps` and `guide/Start.md#caps` give no finding, and `#nothing` on either is `E-LINK-ANCHOR`. The same
  holds with the heading written `## Limits { #caps }`, and `## Limits {: #caps .wide }`.
- In `guide/Start.md`, the link `#caps` gives no finding, and `#overview`, an anchor of `guide/_index.md` alone, is
  `E-LINK-ANCHOR`.
- With no `links.sites`, `guide/Start.md#caps` is `E-LINK-ANCHOR`. So is `site/content/guide/Start.md#caps` in the
  root `README.md`, with the key, where `site/content/guide/Start.md#first-run` gives no finding.
- `{#caps}` in a paragraph or in a code block gives no anchor.

### C4. links.sites is a list of folders, loosened by the Default branch alone, and its malformed values are refused

- `"/site"`, `"site/"`, `""`, `"a/../b"` and a string in place of the list are refused `E-CONFIG-SCHEMA`. A folder
  listed twice, `["site", "site/content"]` and `[".", "site"]` are refused `E-CONFIG-SEMANTIC`. Each is located at its
  item, and the three `E-CONFIG-SEMANTIC` have the `next:` `remove links.sites[1]`.
- `["."]`, `["nowhere"]`, an absent key, and the key beside `alone = true` with no Registry pass `tessr setup validate`.
- An item added in a staged commit that also edits `README.md` leaves `/faq` refused by `tessr check --tree staged`,
  and accepted once it lands. The hook, which judges what the commit changes, is not asked here. An item removed in a
  staged commit makes `tessr check --tree staged` refuse `/faq` at once.
- **A folder renamed.** `site/web` added and landed, then `git mv site/content site/web`, then `site/content` removed:
  the hook passes each commit, and `tessr check --tree default` finds nothing after each landing, with `home.md`
  holding `/faq` alone.

### C5. A repository that declares no links.sites gets the answers and the work it had

- On the fixture with the key removed, and on a fixture of each finding of the links arm but the one of C6, `tessr
  check` and `tessr check --json` equal recorded answers that predate the key, the build's own name aside.
- A read audit counts the files opened and the git processes started, and they equal the recorded counts.

### C6. A fragment that differs from one anchor by letter case alone is refused with that anchor in its next line

- On a file with `## Trouble shooting`, the link `#Trouble-Shooting` is `E-LINK-ANCHOR`, exit 1, and its `next:` is
  `correct the fragment to #trouble-shooting, or add the heading or the anchor it names`. The link `#trouble-shooting`
  gives no finding.
- On a file with `<a id="Foo">` and `<a id="foo">`, `#FOO` is refused with the `next:` of any other missing anchor.
- `tessr fix --plan` plans no rewrite for either.

### C7. No declaration drafts check_links = false: the files holding a dead link are listed as debt

The fixture has no `.tessera/`, and `docs/adr` holds `0001-a.md`, which links `0002-b.md`; `0002-b.md`; and `0003-c.md`,
which links `gone.md`.
- `tessr init --defaults` writes no `check_links` and lists `docs/adr/0003-c.md` alone in `citations.debt`; the landing
  commit passes its hook.
- After the landing, `git mv docs/adr/0002-b.md docs/adr/0002-z.md` is refused by the hook, `E-LINK-TARGET` at
  `0001-a.md`.
- `tessr setup declare docs/adr --debt docs/adr` in place of `init` writes the same list.
- `tessr setup detect`, for a Registry the Default branch does not declare, prints the `debt:` line and `docs/adr` with
  its one finding, and changes neither `check_links` nor `citations.debt`.
- `tessr registry move adr --path new/adr`, `adr` holding no Entry and `new/adr/0003-c.md` listed as debt on the
  Default branch, stages the path and neither key, and its commit passes the hook. With that file not listed, `tessr
  check --tree default` refuses its link before the move, and `--tree staged` refuses the same finding after it.
- With `gone.md` present, none of them lists a file. With the documents at the repository root, `tessr setup declare .
  --key adr --prefix ADR --debt 0003-c.md` lists `0003-c.md` alone; `init` declares no Registry there.
- With a landed configuration that declares another Registry and does not list `0003-c.md`, `tessr setup declare
  docs/adr` with no terminal is `E-DECLARE-ASK`, and with `--debt docs/adr` it lists that file.
- `0003-c.md` listed, a commit that adds `ADR-99` to it passes with `notice[debt]`.
- A `check_links = false` written by hand stays, and `tessr status` prints its links notice.

### C8. A declaration names the folder from which its refused site links land, and declares nothing

The fixture has no `.tessera/`. It holds thirty Markdown documents with no digit in their names, among them
`site/content/faq.md`, `site/content/guide/_index.md` and `site/content/home.md`, which links `/faq`, `/guide/` and
`/gone/`.

- `tessr init --links` prints, after the `debt:` line and before the `next:`, `held: 2 of 3 refused links that start
  with / land from site/content: if a site serves that folder as its root, write sites = ["site/content"] under
  [links] in .tessera/registries.toml, then run tessr fix`. The answer `links` at the terminal and `tessr init --links
  --plan` print the same line, and the drafted configuration holds no `sites`.
- `tessr init` answered by Enter prints no such line and writes nothing.
- `tessr setup declare site/content --prefix DOC --debt site/content` prints the line, and its `--json` holds `"site":
  {"folder": "site/content", "land": 2, "refused": 3}`.
- Over a landed configuration that declares `adr` and lists `site/content/home.md` as debt, `tessr setup declare
  site/content --prefix DOC` asks nothing, and prints the line with the same counts and `once this declaration has
  landed, write`. `--debt site/content` is refused there, `E-CLI-USAGE`, since no folder is asked about.
- With the three pages at the repository root, `/guide/` is the tracked folder `guide`, a path, and the line reads
  `held: 1 of 2 refused links that start with / land from .`. With `/gone/` alone, with no link that starts with `/`,
  or with `sites = ["site/content"]` landed, there is no line.

### C9. The commit that declares a site removes the debt it pays, and the Default branch stays green

The fixture is the one of C8 less `/gone/`, landed by `tessr init --links`, so that `site/content/home.md` is listed
as debt.

- With `sites = ["site/content"]` added, `tessr fix` removes `site/content/home.md` from `citations.debt`. The commit of
  the configuration passes the hook, and `tessr check --tree default` exits 0 once it lands. The same two edits before
  the first landing pass the same way.
- The item added and the entry left: the hook refuses the commit, `E-DEBT-STALE`, `next: tessr fix`.
- The two edits beside an edit of `README.md`, or on a branch one commit ahead that edits it, are judged by the Default
  branch's `links.sites`: `/faq` is `E-LINK-TARGET`.
- **Given up.** From the landed site, a commit that removes the item and lists `site/content/home.md` passes, and one
  that only removes the item is refused.
- A change that also adds a pattern to `links.untracked` is no site change, and is judged by the Default branch's lists.

### C10. The commit hook judges a site address when any page it could name is added, moved, edited or deleted

On the site fixture, with `home.md` holding `/faq`, `/guide/start/` and `/guide/#overview` alone and never edited,
each act staged alone, `tessr check --tree staged --changed`, the hook and the full check give the same findings:

- `git rm site/content/faq.md`: `/faq` is `E-LINK-TARGET`, at `home.md`.
- `git mv site/content/guide/Start.md site/content/guide/Begin.md`: `/guide/start/` is `E-LINK-TARGET`.
- `site/content/guide.md` added, with no heading `Overview`: `/guide/#overview` is `E-LINK-ANCHOR`, naming that file.
- `site/content/guide/_index.md` edited, its heading now `## Summary`: `/guide/#overview` is `E-LINK-ANCHOR`, at
  `home.md`.
- With `/guide/start/#caps` in `home.md` too, `{#caps}` removed from `guide/Start.md`: that link is `E-LINK-ANCHOR`.
- `site/content/other.md` added, or a paragraph of `guide/_index.md` edited: no finding.

### C11. An act that renames a page lists the site addresses that name it, rewrites none, and no reader's list holds them

On the site fixture with `adr` stored at `site/content/adr`, holding `ADR-1.md`, `home.md` holds `/adr/adr-1/` and
`[one](adr/ADR-1.md)`.

- `tessr registry move adr --path site/content/records` rewrites the second link. It prints `stays:
  site/content/home.md:<line>:<column> /adr/adr-1/ (a site address: correct it before you commit)` and no `next:`, and
  leaves that link's bytes. Committed so, the hook refuses that link alone. With it corrected to `/records/adr-1/`,
  the commit passes.
- `tessr sync`, when it renames a drafted Entry's file that a site address names, prints the same line.
- `tessr brief ADR-1` lists `home.md` once, for the second link, and its list of citers is the same with and without
  `links.sites`.
