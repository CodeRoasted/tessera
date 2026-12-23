# `site-links`: the draft record and the draft criteria, not minted

The session refused `tessr mint`, so nothing below has an id and no file of `docs/` changed. To make it the contract,
on this branch, which drafts: `tessr mint adr "<title>"`, then one `tessr mint acceptance "<title>"` per criterion, and
move each text under the line the mint writes. Here `C1` to `C8` stand for the ids the mints will give.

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
generator serves as the root of its site. It loosens judging: an item added takes effect once it lands on the Default
branch, and an item removed is read from the Judged tree at once. No command writes it.

#### 2.2. The reading

- **The path comes first.** A link that is accepted as a path is accepted, whatever `links.sites` holds.
- **Then the address.** A link refused as a path, written in a markdown file under a folder of `links.sites`, is read
  once more. The deepest such folder is its root. A destination that starts with `/` is joined to the root, any other to
  the folder of its file. An address that leaves the root is none.
- **The page of an address `a`** is the first tracked file among: `a`; `a.md`; `b.md` when `a` is `b.html`;
  `a/index.md`, `a/_index.md`, `a/README.md`; then the same names compared with the tracked paths put in lower case,
  below the root. A folder with no index file is no page. When several paths give one lower-case name, the first in
  byte order is the page.
- **The fragment** is judged on that page as on any markdown file, and an id its heading states at its end, `{#x}` or
  `{: #x}`, is an anchor too. The same ids count for a link that lands as a path on a page under the same root.
- **The findings keep their codes.** With no page, `E-LINK-TARGET` names both readings, the path and the address with
  its root. With a page that lacks the fragment, `E-LINK-ANCHOR` names the page.
- **An accepted address is an edge** to the Entry whose document it lands on, as a path is. An act that renames that
  document lists the link and never rewrites it.

#### 2.3. Letter case

A fragment that equals no anchor of its target, and equals exactly one once both are put in lower case, is refused
`E-LINK-ANCHOR` as before, and its `next:` gives that anchor. `tessr fix` rewrites no fragment.

#### 2.4. A declaration lists files, not a folder

No command writes `check_links = false`. A file of a declared Registry that holds a refused link is a file with a
finding: `tessr init` and `tessr setup declare` ask about its folder as about any other. `tessr setup detect` and
`tessr registry move`, which ask nothing, add the file to `citations.debt` and print it. A `check_links` an owner
wrote is read as before.

#### 2.5. The line that names the root

When `tessr init` or `tessr setup declare` finds refused links that start with `/` and land as addresses from a folder
above their files, it prints one `held:` line: that folder, how many of those links land from it, and the key to write.
Among several folders it names the one from which most land, the deepest of equals. It asks nothing and writes nothing.

### 3. Why

- **An address that is judged is worth more than one that is silenced.** Each of the 1,732 links is refused again when
  the page it names is deleted. Under `links.untracked` none is.
- **The root is the one fact the tree does not state.** Without it, the extensions repair 19 links of the thirty
  projects.
- **The path first**, so that declaring a site refuses nothing that was accepted.
- **Case refused**: a browser compares a fragment exactly, and the lower-case anchor is right on every renderer met
  but one.

### 4. Consequences

- A link that lands on the site and is dead for a reader of the repository's own host is accepted.
- One fixed reading serves every generator, so an address some generator does not serve may be accepted.
- A page whose address its front matter sets is refused; `links.untracked` or debt covers it.
- A project with dead links is asked about their folder at its declaration, where it was told `links not judged`.
- A repository that declares no site does no more work: the second reading starts at a refused link under a root.

### 5. Alternatives rejected

- **A preset per generator.** It follows other programs' releases, and still needs the root, which several generators
  state in a program that would have to be run.
- **Keys for the extensions and the index.** Each was wanted by a site of the thirty, none without the root.
- **The second reading for every repository, with no key.** It changes the answers of who declared nothing.
- **`links.untracked` for a site's addresses.** It never sees a page deleted.
- **A fragment accepted whatever its case.** It hides links that are dead on sites that write lower-case ids.

### 6. Acceptance criteria

C1 to C8.

## The criteria

Each opens with `**Status:** postponed`. **The site fixture** is a repository with a remote, whose Default branch
declares `adr` at `docs/adr`, holding `ADR-1.md` and no link, and `[links] sites = ["site/content"]`. It tracks
`site/content/guide/Start.md` with the headings `## First run` and `## Limits {#caps}`, `site/content/guide/_index.md`
with `## Overview`, `site/content/bare/x.txt`, `site/content/faq.md`, and `site/content/home.md`, which holds each
link below.

### C1. A link under a folder of links.sites that is no path is read as an address of that site, and refused when that lands nowhere

- `/faq`, `/faq/`, `/guide/` and `faq.html` give no finding. `/gone/` gives one `E-LINK-TARGET`, whose message holds
  both `gone` and `site/content/gone`.
- `git rm site/content/faq.md`, staged: `tessr check --tree staged` gives one `E-LINK-TARGET` for each of the three
  links to it.
- The link `/faq` in a root `README.md`, outside the site, is `E-LINK-TARGET`.
- `/docs/adr/ADR-1.md`, a path of the repository, gives no finding, with and without the key.
- With `sites = ["site", "site/content"]` the answers are the same. `/../../docs/adr/ADR-1` is `E-LINK-TARGET`.
- With `docs/adr` moved to `site/content/adr` and `/adr/adr-1/` written, `tessr brief ADR-1` lists
  `site/content/home.md` among its citers, of the kind `link`.

### C2. Under links.sites a page is its file, an html name or a lower-case path, and a folder is a page by its index file alone

- `/guide/start/`, `/guide/Start` and `/guide/start.html` give no finding. `/guide/START/` and `/bare/` are
  `E-LINK-TARGET`.
- `/guide/#overview` gives no finding, and `/guide/#nothing` is `E-LINK-ANCHOR` naming `site/content/guide/_index.md`.
- With `site/content/guide.md` tracked beside the folder `guide`, and `guide/_index.md` deleted, `/guide/` gives no
  finding; with `guide.md` deleted too, it is `E-LINK-TARGET`, `guide/Start.md` still tracked.

### C3. Under links.sites a heading's explicit id is an anchor of its page

- `/guide/start/#caps` and `guide/Start.md#caps` give no finding, and `#nothing` on either is `E-LINK-ANCHOR`. The same
  holds for a heading that ends in `{: #caps .wide }`.
- With no `links.sites`, `guide/Start.md#caps` is `E-LINK-ANCHOR`.
- `{#caps}` in a paragraph or in a code block gives no anchor.

### C4. links.sites is a list of folders, loosened by the Default branch alone, and its malformed values are refused

- `"/site"`, `"site/"`, `""`, `"a/../b"` and a string in place of the list are refused `E-CONFIG-SCHEMA`, and a folder
  listed twice `E-CONFIG-SEMANTIC`, each located at its item. `"."` and an absent key pass `tessr setup validate`.
- An item added in a staged commit leaves `/faq` refused in that commit, and accepted once it lands. An item removed
  in a staged commit makes `tessr check --tree staged` refuse `/faq` at once.

### C5. A repository that declares no links.sites gets the answers and the work it had

- On the fixture with the key removed, and on a fixture of each finding of the links arm but the one of C6, `tessr
  check` and `tessr check --json` print the bytes the build before the key prints, the build's own name aside.
- A read audit counts the same files opened and the same git processes, with the key absent, on both builds.

### C6. A fragment that differs from one anchor by letter case alone is refused with that anchor in its next line

- On a file with `## Trouble shooting`, the link `#Trouble-Shooting` is `E-LINK-ANCHOR`, exit 1, and its `next:` holds
  `#trouble-shooting`. The link `#trouble-shooting` gives no finding.
- On a file with `<a id="Foo">` and `<a id="foo">`, `#FOO` is refused with the `next:` of any other missing anchor.
- `tessr fix --plan` plans no rewrite for either.

### C7. No declaration drafts check_links = false: the files holding a dead link are listed as debt

The fixture has no `.tessera/`, and `docs/adr` holds `0001-a.md`, which links `0002-b.md`; `0002-b.md`; and `0003-c.md`,
which links `gone.md`.
- `tessr init --defaults` writes no `check_links` and lists `docs/adr/0003-c.md` alone in `citations.debt`; the landing
  commit passes its hook.
- After the landing, `git mv docs/adr/0002-b.md docs/adr/0002-z.md` is refused by the hook, `E-LINK-TARGET` at
  `0001-a.md`.
- `tessr setup declare docs/adr --debt docs/adr` in place of `init` writes the same list. So do `tessr setup detect`,
  for a Registry the Default branch does not declare, and `tessr registry move`, of a Registry with no Entry, to such
  a folder.
- With `gone.md` present, none of them lists a file. With the documents at the repository root, the same holds.
- A `check_links = false` written by hand stays, and `tessr status` prints its links notice.

### C8. A declaration names the folder from which its refused site links land, and declares nothing

- On the site fixture with no `.tessera/`, `tessr init --plan` prints one `held:` line holding `site/content`, the
  count of the links that land, the count of refused links that start with `/`, and `links.sites`; the drafted
  configuration holds no `sites`, and no question is added.
- With each such link landing nowhere, or with none that starts with `/`, no such line is printed.
