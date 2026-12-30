# ADR-5 — Adoption in place, derived states, human ids only

## 1. Context

Most teams that could use Tessera already have documentation: folders of decision records,
specifications, plans, each named by its own convention. A tool that demands renaming every file,
or writing ids into every document, is a migration project nobody starts. And documents move,
split and disappear in ordinary work: Tessera must keep every id honest through that without
guessing which file a vanished one became.

## 2. Decision

- **Adoption in place, zero changes to the documents** (RUL-12). Adoption is a mint that records a
  path and a blob hash in the Ledger; the working tree never changes. A numbered file takes its
  number from the Registry's file-name template; unnumbered files receive ids in a deterministic
  first-adoption order (sorted path), recorded and never recomputed. Minted entries are named by
  the template; adopted files keep their names. Symlinks and front-matter ids are rejected as
  mapping mechanisms. `tessr adopt <path>… [--plan]`; convergence also adopts numbered files when
  it creates a Ledger.
- **Four names are never a candidate.** Decided and built on 2026-11-26. A file named `README.md`, `index.md`,
  `template.md` or `_template.md`, at any depth of a directory Registry's storage, that the Registry's template does
  not number, is no candidate: C3 raises no `E-ENTRY-UNREGISTERED` for it, the commit hook's adoption and the
  adoption of its folder pass over it, and `tessr adopt <that file>` refuses it `E-ADOPT-OUTSIDE`, its message `the
  path is not a candidate document (README.md, index.md, template.md and _template.md are never entries)` and its
  `next:` `rename it, then adopt it there: git mv <path> <new path> && tessr adopt <new path>`. A file the template
  numbers, `{PREFIX}-{n:03}-{title}/README.md` among them, is a candidate as before, and a file a Ledger row
  already resolves to is that row's Entry, whatever its name. The citations and the links of such a file are
  judged as before.
  - **It is the drafts' rule, applied at every judgement.** `init`, `setup declare` and `setup detect` exclude
    these four names when they draft, by writing each file they find into `exclude`. A `README.md` written the
    day after was a candidate, and its `next:` named its adoption. Under the rule a file is left out by its name,
    never by the day it was written. The drafts write each such file they find into `exclude` as before: the
    pattern says nothing the rule does not, and it is written where a reader of the configuration looks.
  - **For one of the four, the rule answers, a pattern or not.** `tessr adopt` of one of the four names that its
    template does not number gives the message that names the four and the rename, whether or not an `exclude`
    pattern covers the file too. A file outside the four that a pattern covers keeps the message `the path is
    not a candidate document (excluded by registries.<key>.storage.exclude)` and its `next:`, which removes the
    pattern. **What breaks if this is wrong:** told to remove its pattern and land that change to adopt it, the
    owner of a `README.md` does so, and the adoption is refused again, by the rule: a `next:` that leads to a
    second refusal is no action that fixes the finding.
  - **Why a candidate rule, and no `next:` that excludes the file.** `exclude` is part of the storage, which
    takes effect once it lands: a commit that adds the pattern and the file together is refused, the file still
    a candidate of the storage the Default branch declares, so one `README.md` would take two landings; and a
    pattern the drafts wrote would reach only the registries drafted after it. The rule reaches every Registry,
    changes no configuration, and leaves no `next:` to follow.
  - **Why these four.** They are the names the drafts already leave out. No name is added without a case.
  - *Amended* on 2026-12-10 (ADR-26.2.26.4): **a path the storage's `include` lists is a
    candidate, whatever its name.** The drafts list a file of the four names there only when it holds labelled
    sections under its Registry's Document form and another file cites or links it, and print a `held:` line where
    only one of the two holds. The rule stands for every file `include` does not list. **What breaks if this is
    wrong:** a design document named `index.md` stays without an Address and without a finding, as an adoption run of 2026-12-10 measured.
  - **What breaks if this is wrong.** A record written as `index.md` in a Registry's folder gets no number and no
    finding; its adoption by name says why, and how. The rule only removes a refusal, so a clone on an older
    build still refuses such a file: the hooks and the CI of a repository move to the build together.
  - **The User guide, once built.** UG-14.1's paragraph on the `exclude` list says that the four names are left
    out with or without a pattern, UG-2.1 names the four among the files `adopt` passes over, and UG-2.1 keeps its
    `excluded` line.
- **A Registry may share its folder, the root included** (RUL-182.1, from the second quickstart
  run, where 17 decision records, `adr-001-use-adrs.md` to `adr-017-…`, stood at the repository root beside its
  `README.md` and were adopted only by a move). A directory storage declares `candidates`, `"all"` by default, or
  `"named"`:
  - **`"all"`** is today's rule (UG-15.3): every `.md` file under the path, at any depth, is a candidate, the four
    names above aside, and an unnumbered one is adopted under the counter's next number.
  - **`"named"`**: a candidate is exactly a file whose Locator the file-name template matches (UGD-16.1, step 2), less a
    match whose number field reads a date lead, which states no number. No other file under the path is a candidate:
    it is no Unregistered file, C3 raises nothing for it, the commit hook and the adoption of the folder pass over it,
    and its citations and links are judged as any file's. A match whose digits the template does not write that way
    stays a candidate, refused `E-FORM-NAME` (`adr-18-cache.md` under `adr-{n:03}-{title}.md`), so a record numbered
    by hand off its width is never silently left out. `exclude` still removes a file. The four names need no rule: a
    template that names none of them makes none a candidate.
  - **The root.** `storage.path = "."` is accepted with `candidates = "named"` alone, and refused `E-CONFIG-SEMANTIC`
    with `"all"`, written or by default, which would make every markdown file of the repository a candidate. It is
    accepted wherever a storage path is written: by hand, by `tessr setup declare .` (ADR-26.2.19), and by `tessr
    registry move <key> --path .`, which writes `candidates = "named"` beside the path. A path under `.git` or
    `.tessera` is never a candidate.
  - **Overlap, rule S3, is read by candidates for a named storage** (UGD-15). A storage at P with `candidates =
    "named"` contains another storage under P only when the first path component of its template, matched as UGD-16.1's
    step 2 matches a name and under full case folding, matches that storage's first path component below P. So `adr`
    at `.` with `adr-{n:03}-{title}.md` and `rulings` at `docs/rulings` both validate, `{title}/{PREFIX}-{n}.md` at
    `.` beside `docs/rulings` is refused, and two storages at one path stay refused, as today. S8 already reads a
    candidate; S14 reads one too: a Declaring file lies inside a named storage only when its template names it.
    - *Amended* on 2026-12-06 (RUL-199): **a Registry nested in another's folder is
      this rule, and it is reached by commands.** A folder that holds a numbering of its own inside a Registry's
      folder, `proposals/testing` under `proposals`, each numbered from 1, is two registries: the outer one declares
      `candidates = "named"`, and its template names no first component of the inner path. The rule stands as built:
      on the build of 2026-12-06 that configuration validates, both Ledgers are created, and a document cites both.
      What was missing is the route. `tessr setup declare` writes `candidates = "all"` by default, under which S3
      refuses the inner Registry, and no command wrote `"named"` for a folder other than the root. `tessr setup
      declare` now writes it on request and where the folder shows another numbering (ADR-26.2.19).
      - **S3's refusal names both configurations that validate.** For a storage inside one whose candidates are
        `"all"`, its `next:` reads `give each registry its own directory, or have registries.<outer key> hold only the
        files its template names: candidates = "named" in its storage table`. The line built says `give each registry
        its own directory, neither inside the other`, which sends the owner of a nested numbering to move documents
        that adoption in place leaves where they stand.
      - **Under `"all"`, containment stays refused.** Every markdown file below the outer path is a candidate of the
        outer Registry, so each file of the inner one would be a candidate of two registries and could be given two
        ids.
      - **A path belongs to the innermost Registry whose storage holds it**, whatever the order of the keys. A path
        that is a candidate of an outer Registry alone, by its `include`, stays the outer's (ADR-26.2.26.3).
      - **What breaks if this is wrong.** A nested numbering is adopted only by a configuration written by hand,
        against the rule that an agent declares through `tessr setup declare` alone; or its files are adopted by the
        outer Registry under the counter's next numbers, ids their names deny.
  - **A bound Entry keeps its file.** A file a Ledger row resolves to is that row's Entry, whatever its name, as for
    the four names. A `git mv` of it under the path to a name the template does not name is followed as UG-9.2 follows
    a move, never read as the Entry's removal, and is refused `E-ENTRY-NAME`, its `next:` the move back to the
    template's rendering: under `"named"` a record holds a name the template names, else a reader of the folder cannot
    tell a record from the files beside it.
  - **`tessr adopt` of a file the template does not name** is refused `E-ADOPT-OUTSIDE`, `the path is not a candidate
    document (registry <key> holds only the files its template, <template>, names)`, its `next:` the rename to the
    template's rendering when the name states the prefix and a number as ADR-26.2.21 reads a name, or starts with a
    number as the name notice below reads one (amended on 2026-11-30), `git mv <file> <rendering> && tessr adopt
    <rendering>` (`mv` for a file the index does not hold), else `rename it as <template> names a record, then adopt
    it there: git mv <path> <new path> && tessr adopt <new path>`.
  - **A file that states the prefix off the template is a finding** (RUL-183.2). Under `"named"`,
    a markdown file where the template names files (directly at the path, for a template with no `/`) whose name
    states the Registry's prefix, or a Former prefix, with a number, and which the template does not name, is refused
    `E-FORM-NAME` by C3, at the file: `<path>: the name states <PREFIX> and the number <n>, and the template of
    registry <key>, <template>, does not name it, so the file is no record; expected a name the template names, found
    <name>`. A name states the prefix as ADR-26.2.21 reads one: it begins with the prefix, in its case or in
    lowercase, then `-`, `_` or a space, then digits, so `ADR-018-cache.md` and `adr_018.md` state `ADR` and 18, and
    `adr-template.md` states nothing and raises nothing. The file is no candidate and is never adopted on its own: the
    commit hook's adoption, under `policy.adopt_on_commit` too, and the adoption of the folder pass over it, and
    `tessr adopt` refuses it as the bullet above says. Its `next:` renames it, as `E-ADOPT-NAME-NUMBER`'s does: `to
    adopt it as <id>, the number its name states: git mv <path> <rendering> && tessr adopt <rendering>`, the rendering
    being the template's for the stated number with the title the old name held, while no Ledger row and no other
    candidate holds that number and the target is free and portable (`mv` for a file the index does not hold); else
    `rename it to a name <template> names, or to one that states no <PREFIX>`; then, for a file that is no record, `;
    or exclude it (registries.<key>.storage.exclude)`. Under `"all"` such a file is a candidate already, and its
    adoption is refused as *A name never contradicts its id* says. **What breaks if this is wrong:** without the
    finding, `ADR-018-cache.md` is silently left out, and the next mint gives `ADR-18` to another document, which its
    citations then cite; adopted on its own, it would take the counter's next number, an id its name denies.
  - *Amended* (built on 2026-11-30): **a file whose name starts with a number off the template is noticed, never
    refused**, beside RUL-183.2's finding. Under `"named"`, a markdown file where the template names files, which no
    Registry's template names, which states no prefix, and whose name is digits reading a number of 1 or more, then
    `-`, `_` or a space, then a title, then `.md` (`0019-use-redis.md`, as adr-tools numbers a record), gets one notice
    when the rename to the template's rendering of that number with that title may take it, as the finding's rename
    may: `notice[name]: <path> starts with a number but <template> does not name it; if it is a record`, then `next:
    git mv <path> <rendering> && tessr adopt <rendering> --plan` (`mv` for a file the index does not hold), the plan
    first since the file may be no record. Four digits reading 1900 to 2099 are a year (ADR-4.2) and get none, nor
    does a name with no title. `check` prints it on standard output on every tree, `--changed` for the files it judges,
    the commit hook on a pass, and `tessr status` for the default branch's commit; `--json` carries `check`'s as
    `"name_notices"`, `{"path", "registry", "template", "target", "next"}` each, and `status`'s among its `notices`,
    kind `"name"`. It changes no exit code. **What breaks if this is wrong:** refused, a root's `2024-notes.md` or
    `01-intro.md` blocks a commit for a name the owner never meant as a record; silent, `0019-use-redis.md` is
    committed as no record, and the next mint gives `ADR-19` to another document.
  - *Amended* (decided and built on 2026-12-01): **the notice also fires when the number the name states
    is held, and names its holder.** Before, a file such as `0019-use-redis.md` whose number a Ledger row or another
    candidate held got no notice, since the rename cannot take that number: it committed at `✓ 0 findings` with no
    word, and a second record numbered 19 went unseen. Every file the bullet above describes whose number is held, or
    that the rename may take, gets the notice, the year and the name with no title still aside. Where the number is
    free, the lines stay as above. Where it is
    held, the words name the holder and say that adopting the file takes another number, and the `next:` is words, then
    the rename to a path the owner chooses and the adoption's plan there:

    ```
    tessr: notice[name]: 0019-use-redis.md starts with a number but adr-{n:03}-{title}.md does not name it, and ADR-19 is adr-019-use-redis-cache.md, so adopting it takes another number; if it is a record
      next: rename it as adr-{n:03}-{title}.md names a record, then adopt it: git mv 0019-use-redis.md <new path> && tessr adopt <new path> --plan
    ```

    The holder reads `<id> is <path>`, the file the judged tree holds for that number, an Entry's or another
    candidate's; an Entry or a Ledger row whose file the tree does not hold reads `<id> is <state>`, the state the judge
    gives it in that tree (`ADR-19 is retired`, `removed`, `pending` or `unbound` alike). `<new path>` is the line's one placeholder: the number it states, and whether the file is a
    record of its own or a duplicate to merge into the holder, are the owner's knowledge; the plan then names the
    number it takes, and the skip line below any number it passes over. `mv` for a file the index does not hold, as
    above. `--json`'s item holds `"holder"`, `{"id", "path"}` for a file, `{"id", "path": null, "state"}` for a state,
    which the line prints, null when the number is free; its `"target"` is null when the number is held. **What breaks if this is wrong:** silent, a duplicate
    `ADR-19` lives beside the record its Citations resolve to, and nothing ever names it; with the rendering in place
    of `<new path>`, the line would rename onto the holder's number, which the adoption refuses
    `E-ADOPT-NUMBER-TAKEN`. **What it costs:** a root page whose name starts with a held number, `01-intro.md` beside
    `ADR-1`, gets the notice on every check until `storage.exclude` names it.
  - **What `init` and `setup detect` propose.** `"named"` for the root, always (ADR-26.2.21, ADR-26.2.19). For another
    folder, nothing: an unnumbered file there may be a record, as `loose.md` beside `0001-one.md` is adopted under the
    counter's next number. `setup detect` prints one hint instead, and changes nothing, when a folder `init` does not
    recognise by name (ADR-26.2.21's list), under `"all"`, holds markdown files whose names state no number, by its
    template, a candidate template or a date lead, the four names aside, beside two or more records that all match
    its template: `hint: <n> files of <folder> are not numbered; if they are not records, declare candidates =
    "named"`. A Registry declared `"named"` has the files its template does not name printed on one line, `not
    candidates: <n> files the template does not name (<first> …)`. A folder recognised by name gets no hint: an
    unnumbered file in `docs/adr` is a record. **What breaks if this is wrong:** proposed `"named"` on its own, every
    unnumbered record of such a folder would stop being a candidate, silently; with no hint, a shared folder adopts its
    guides as records until someone declares `"named"` by hand.
  - **Why a declared key**, and neither the rule for every Registry nor a rule read from the files: under `"all"`, an
    unnumbered file of `docs/decisions` is a record and is adopted (UG-18's `api-versioning.md`); a rule read from
    which files exist would change a file's status when another file is added, the inference ADR-1.4 excludes.
  - **What breaks if this is wrong.** A record whose name neither the template matches nor states the prefix,
    `0018-cache.md` or `cache-decision.md` beside `adr-{n:03}-{title}.md`, is no candidate and no finding (a name that
    states the prefix is one, above): it gets no number. A Citation of `ADR-18` is refused `E-CITE-UNKNOWN` until the
    next mint grants `ADR-18` to another document, which that Citation then cites, silently. Its witnesses are that
    refusal, while it lasts, and `setup detect`'s `not candidates:` line. With `"all"` at the root instead, the
    `README.md`, the licence notes and the changelog would each be adopted as a record, for good; with S3 read by
    folders, a Registry at the root would refuse every other Registry of the repository.
  - **Schema 14 absorbs the key** (ADR-1.2). **The User guide, once built:** UG-15.3's paragraph and table on
    candidates name the key and the root, UGD-15's S3 and S14 read candidates, UGD-16.1's step 3 says that a file the
    template does not number is a candidate under `"all"` alone, UG-2.1 names the refusal, and UGD-2 the proposal.
    AC-465 holds the test.
- **A name never contradicts its id.** A file that the declared template does not number and whose name bears a number
  (ADR-4.2; `ADR-5-retry-budget.md` or `adr005.md` under the default `{PREFIX}-{n}.md`) is refused by `adopt`,
  `E-ADOPT-NAME-NUMBER`, naming the number the name states, before any write; the remedy is to declare that template,
  rename the file or exclude it, and `setup detect` labels such a file in its coverage. Adopting it under the counter's
  next number would record, for good, an id its own name denies: the rot `E-ENTRY-NAME` refuses for a bound file,
  created at adoption.
  - **One refusal for a folder** (AC-draft-38e81b-3; decided, not built). Where the adoption of a folder meets two such files or
    more, it prints one refusal with their count and the first of them. Its `next:` is `tessr setup detect <key>
    --plan`, which prints one rename for each. A rename keeps the number, and its title is the heading's where the name
    has none.
  - **A doubtful name is withheld** (AC-draft-38e81b-3; decided, not built), as a name of another numbering is, below. The line
    says `the name may state RFD-229: a letter follows its digits`. The adoption of the file's own path is the person's
    word: it gives the next number.
  - **A dated name states no number** (ADR-4.2; built on 2026-11-17): it is adopted under the counter's next number,
    and its plan line reads `would adopt <id> <path> (not numbered: a date)`.
  - **The `next:` offers a template only where declaring it grants what the name means** (built on 2026-11-17). It
    names `declare <template> as registries.<key>.storage.file_name` only when that template, declared, numbers no
    two candidates of the storage with one number, refuses none, and does not read the refused file's number as a
    year, four digits from 1900 to 2099, the year rule of ADR-4.2 that withholds a rename line; it may leave other
    candidates unnumbered. Otherwise it reads `rename the file, or exclude it (registries.<key>.storage.exclude)`. So
    `ADR-5-retry-budget.md` beside `notes.md` is offered `{PREFIX}-{n}-{title}.md`, and `2024-roadmap.md` is offered
    no template, whatever stands beside it. A `next:` that runs as printed never leads to `E-CONVERGE-DUPLICATE` and
    never grants a year as an id.
  - **The `next:` names first a rename that leads to an adoption** (decided and built on 2026-11-29, from the second
    quickstart run, where `check`'s `next: tessr adopt` and this refusal's `rename the file` sent an adr-tools name,
    `docs/adr/0003-use-kafka.md`, round in a loop, and only trial found a name that adopts). Its first choice runs as
    printed: `to adopt it as <id>, the number its name states: git mv <file> <the declared template's rendering of
    it> && tessr adopt <that path>`, while no Ledger row and no other candidate holds that number, it is no year, the
    template's `{title}` has the title the old name held, and the target is free and portable; else `to adopt it under
    the counter's next number, its name stating none: git mv <file> <its title>.md && tessr adopt <its title>.md`,
    when that name is free and states no number; else `rename it to a name stating no number, then adopt it there:
    git mv <file> <new path> && tessr adopt <new path>`. `mv` stands for `git mv` for a working-tree file the index does
    not hold. The template follows, `or declare <template> as registries.<key>.storage.file_name, which takes effect
    once .tessera/registries.toml lands on the default branch`, then `or exclude it (…)`. The template is also withheld
    when a Ledger row, as last fetched, holds the number it would read, which would lead to `E-ADOPT-NUMBER-TAKEN`.
  - *Amended* on 2026-12-07 (to sign): **a name that states an id of another numbering is adopted only by
    its own path.** From the adoption of a public proposals repository on 2026-12-07, whose folder `ERCS` held 699
    records named `erc-{n}.md` and `eip-1.md`, its own copy of a document of another numbering: the plan of `tessr adopt
    ERCS` listed `would adopt ERC-8528 ERCS/eip-1.md` among 700 lines, with no word, and the `next:` that ends the plan
    and `init` both lead to that grant. The rules above read a name only for the Registry's own prefix.
    - **What the name states.** Under `candidates = "all"`, a candidate the template does not number states an id of
      another numbering when its name begins with 1 to 8 ASCII letters and digits, the first a letter, written all in
      uppercase or all in lowercase, then `-`, `_` or a space, then digits reading a number of 1 or more, then `.md`,
      or `-`, `_` or a space and a title, and when those letters, uppercased, are neither the Registry's prefix nor
      a Former prefix of it. The separator may be missing where the digits open with 0, as in `adr001-x.md` in a
      Registry of prefix `DEC`. `eip-1.md` states `EIP-1`, `RFC_7231-notes.md` states `RFC-7231`; `v2-plan.md`,
      `rfc7231.md` and `notes.md` state nothing. A name stating the Registry's own prefix keeps the rules above.
      Under `"named"` the file is no candidate, and nothing here applies.
    - **No adoption of a folder takes it.** `tessr adopt <folder>`, with `--plan` or without, and the commit hook's
      adoption under `policy.adopt_on_commit` pass over it, write no row for it, and print it after their `adopted`
      lines: `withheld<TAB><path><TAB>(the name states <ID>, an id of another numbering; if it is a record of <key>,
      adopt it by its path)`; `--json`'s item is `{"registry", "path", "states"}`.
    - **Its own path adopts it.** `tessr adopt <path>` naming the file gives it the counter's next number, as for
      any unnumbered file, and its plan line reads `would adopt <id><TAB><path><TAB>(not numbered: the name states
      <ID>)`, as a date's does.
    - **Every report of it says what it states and names both ways out.** C3's `E-ENTRY-UNREGISTERED` at the file
      ends its message `; the name states <ID>, an id of another numbering`, and its `next:` is `if it is no record
      of <key>, exclude it (registries.<key>.storage.exclude); if it is: tessr adopt <path> --plan`. `init` prints
      the file on its own `not adopted:` line with that `next:`, and the `tessr adopt <path>… --plan` of its last
      line names no folder for it, so no `next:` printed for the file leads back to the adoption of its folder. The
      coverage of `tessr setup detect` and `tessr setup declare` lists it on its `not numbered` line as `<path>
      (states <ID>)`.
    - **Why withheld, and not refused.** Read from the name alone, `part-2.md` or `utf-8.md` states an id as
      `eip-1.md` does, and may be a record of the Registry. Refused, such a record could be adopted only after a
      rename the owner never needed. Withheld, it costs one command naming its path, which every line above prints.
      The rule reads the name and nothing else, so a file's status never changes when another file is added
      (ADR-1.4).
    - **What breaks if this is wrong.** Without it, following the `next:` of the folder's plan grants a copy of
      another numbering's document, for good, a number its name denies; in a repository whose numbers are also given
      outside Tessera, as the proposals repository gives a proposal its pull request's number, the next number is one
      that numbering may give to another document, and the id then names two documents. What it costs: a record of
      the Registry whose name reads so, `part-2.md`, is adopted by its own path, never by its folder's.
- **`setup detect` proposes the renames as commands that run, or withholds them** (2026-10-30). Each line is
  the command the file needs: `git mv` for a file the git index holds, `mv` for an untracked one (which
  `git mv` refuses, and which is the commonest file in a folder not yet committed), `mkdir -p` first when the
  target's directory is missing. A line is withheld, with its reason, when it could be false: every line of a
  Registry one of whose rows the clone cannot judge without history it lacks (`shallow`), since that row may
  follow a move to any file read as unregistered; and a name whose number reads as a year (`date`).
  Renaming a registered Entry is `registry move`'s, which refuses the whole move, `E-MOVE-TITLE`, when an Entry needs a
  title it does not have, rather than move the others and leave it under the old convention.
- **The first adoption reads the default branch** (RUL-109). The adoption that
  initialises a Ledger reads the Registry's storage in the default branch's commit, the one the Desired
  state is read from (ADR-1), never a working tree: its rows carry that commit's paths and blobs, and
  untracked, modified or deleted files in the converging clone change nothing. The first Ledger of a
  Registry is therefore a function of the Desired state alone, byte-identical whichever clone converges
  first, and equal to the projection `check` computes for that commit (ADR-8). A numbered file that
  exists only in a working tree is an unregistered candidate once the Ledger exists, adopted by
  `tessr adopt` like any other. Explicit `tessr adopt` still records the files it is given.
- **The first adoption also records the numbers the folder's history removed** (RUL-156; built on 2026-11-16). A team that deletes a document once it is drained, a design note
  folded into a decision record, leaves its number cited in audits, hooks and other documents. Declared later, such a
  Registry could not land: its declaring commit was refused `E-CHECK-LEDGER` for every Citation of a deleted number,
  and no `counter_start` could say that a lower number was granted once.
  - **The rule.** For a directory Registry, the adoption that initialises its Ledger reads the first-parent history of
    the default branch from its root to B, the commit it adopts from. A number N is **removed at initialisation** when
    a commit of that history holds, under the Registry's storage path, a file the declaring configuration's
    file-name template numbers N, its `exclude` patterns applied, and B's tree holds none. Each such N gets the row
    `<n>\tremoved\t<locator>\t<blob>` in the initial Ledger commit: the last path that stated N, relative to the
    storage path, and its blob in the first parent of the removing commit, the newest first-parent commit whose diff
    against its first parent deletes the last path stating N (two such paths deleted by one commit: the first in
    byte order). The initial commit's `op` holds `adopt <n>…`, then one line `remove <n> <commit>` per removed number,
    ascending, so the removing commit is read, never walked again. Where the judgement of its sections' identity
    starts is not recorded: it is derived from the configuration's history (ADR-6.2, RUL-162.2), so the initial commit
    stays a function of the declaration and the numbers. The history read itself still reads every number, since only
    numbers, never section identity, are read before the adoption (RUL-162.1). Its grant day is the adopted rows' day, B's
    committer day. The counter is the greatest of `counter_start − 1`, the prefix's floor, the highest adopted number
    and the highest removed number, so a removed number is never granted again, by `mint`, numbered adoption or a
    reset.
  - **A Reset floor is read first** (from the build of this section; built on 2026-11-16). A number at or below the
    prefix's floor (ADR-13), as the horizon reads it, is never recorded removed: the floor already refuses
    it, `E-ADOPT-FLOOR` for an adoption and above-the-floor for a mint, and the purge that wrote the floor forgot its
    rows on purpose, so a removed row would only replace that refusal with `E-ADOPT-NUMBER-TAKEN`. A number above the
    floor is read as this section says.
  - **The read starts at the horizon** (built on 2026-11-18; RUL-158, ADR-6.2). It walks from B down to
    `[horizon] start`, else the root, never behind it. History wins by default: a deleted file's number stays taken. A
    Registry restarts its numbers from 1 only by the purge of its Ledger and a move of the start past it (ADR-6.2,
    restarting), never by a flag.
  - **One number, one document, in the history read** (built on 2026-11-18; RUL-159.4). Within the history the read
    covers, from S to B, a number N has a **gap** where a first-parent commit's tree holds no file stating N between
    two commits whose trees hold one. Across a gap, the document after it is **the same document** when the blob of
    the first path stating N after the gap equals the blob of the last path stating N before it, under the forms
    the exact move compares (the canonical form, then the masked form, as the chain rule above reads them); a rename
    or a move without a gap is the chain rule's, as for any Entry. A document after a gap that is not the same one
    is **another identity** for N, and the read refuses **`E-HISTORY-NUMBER`** (exit 1; exit 2 `E-CHECK-LEDGER` in a
    projection, carrying its `next:`), whatever B's tree holds, and writes no Ledger:
    `<PREFIX>-<n>: <path X> stated <n> until commit <del sha12> deleted it, and <path Y>, another document, states it
    from commit <add sha12>; expected one document per number in the history from <S sha12>, found two.`, its `next:`
    `move the horizon past the deletion: tessr setup horizon <del sha40>`.
    - The same document restored after a gap, a revert of its deletion for instance, is one identity: adopted when B
      holds it, recorded removed when B does not.
    - Two documents with no gap between them, one path's content replaced by another's in one commit, are read as one
      identity, as an adoption reads a file whatever its past: a stated limit.
    - **Provisional strictness.** A document restored with an edit is another identity under this comparison, until
      a replay on a real documentation repository counts those cases; the comparison is then decided again
      (RUL-159.4).
    - What changes in the first adoption: it adopted every number B's tree states; it now adopts such a number only
      when the read finds no other identity for it, refuses the whole initialisation otherwise, and records a removed
      number only when its documents across every gap are one.
    - *Amended* on 2026-12-06 (RUL-199): **the read reports every such number at
      once.** It reads the whole history it covers before it refuses, and its refusal holds one `E-HISTORY-NUMBER`
      finding per number, ascending, then one line that names the Horizon that clears them all. That Horizon is the
      newest of the deleting commits the findings name, and the line states how many first-parent commits of the
      Default branch are read after it, out of how many: `history: <k> numbers of <key> were given to two documents;
      the horizon that clears them all is <sha12>, which leaves <a> of <b> commits read: tessr setup horizon <sha40>`;
      for one number, `history: 1 number of <key> was given to two documents; the horizon that clears it is <sha12>,
      …`, the rest unchanged (amended on 2026-12-07, as built).
      Each finding names the day of both commits, the committer's, in UTC: `… until commit <del sha12> of <day>
      deleted it, and <path Y>, another document, states it from commit <add sha12> of <day>; …`. Every surface that
      runs the read prints the same findings: the commit hook's projection, `adopt`, `setup converge`, `init`, `setup
      declare`, and the plan of each. **What breaks if this is wrong:** a finding hidden behind another is met one
      refused commit at a time, and each refusal offers a move of the Horizon, so an owner who follows them gives up
      more history at each step without having seen what the last step costs. In the adoption measurement of six
      public repositories, December 2026, one repository met six refusals in a row, and its Horizon ended where 1,458
      of the 4,720 first-parent commits of its default branch are read.
    - *Amended* on 2026-12-06 (RUL-199): **a number its owner declares reused is read
      from its last deletion on.** `registries.<key>.reused` is a table of a directory Registry, each key a number of
      1 or more and each value the 40 hexadecimal digits of a commit:

      ```
      [registries.notes.reused]
      7 = "3975a3f3a4adce3b75d4a3ca6376f87a0393ba5e"
      ```

      For a number N the table names, with the commit D, the history read looks at no commit at or behind D for N alone:
      N's history starts after D, as every number's does after the Horizon. The document that states N after D is N's
      one document, adopted when B's tree holds it and recorded removed when it does not. Where no document states N
      after D, no row records it, and a grant by the counter passes over N all the same (ADR-2.2): one document at least
      had it. Only that document, brought back with the content that D removed, is adopted at N (ADR-2.2, AC-draft-38e81b-2;
      decided, not built). Every other number is read as before, and the Horizon does not move.
      - **D is the commit that deleted the number's earlier document**: a first-parent commit of the Default branch
        whose diff against its first parent deletes a path stating N, the removing commit of the rule above. An entry
        whose commit deletes no such path, or is no first-parent commit, is refused `E-HISTORY-REUSED` (exit 1; exit 2
        `E-CHECK-LEDGER` in a projection), at `.tessera/registries.toml#registries.<key>.reused.<n>`, wherever the
        read runs: `<PREFIX>-<n>: commit <sha12> deletes no file that states <n>; expected the commit that deleted the
        number's earlier document, found <sha12>`. A table that named any commit would cut a number's history at a
        place nobody chose. Its `next:` is an edit of the configuration, which changes a landed table as it changes
        any key (amended on 2026-12-07, as built): where the read finds N given to two documents, `set
        registries.<key>.reused.<n> = "<sha40>", the commit that deleted its earlier document`, the last deletion it
        finds; else `remove registries.<key>.reused.<n>: the history read gives <n> to one document`. **What breaks
        if this is wrong:** a `next:` that named `tessr setup declare`, the one command that writes the table, is
        refused `E-DECLARE-KNOWN` on a folder already declared (ADR-26.2.19).
      - **A number history reused twice** names its last deletion. Named at an earlier one, the read still finds two
        documents after it and refuses `E-HISTORY-NUMBER`, naming the later deletion.
      - **An entry at or behind the Horizon is not read**, and nothing refuses it: a Horizon moved past D already says
        more, and its move lands alone (ADR-6.2).
      - **Refused on a File registry** (`E-CONFIG-SEMANTIC`): its rows have no history read.
      - **Nothing changes in a Ledger.** The initial commit adopts N as it adopts any number: no row, no `op` line and
        no file of the Ledger records the declaration. It stays in the configuration, where the read finds it again:
        at the creation, in `check`'s projection of an absent Ledger, and at a reset.
      - **`tessr setup declare` writes it**, under `--reused` (ADR-26.2.19). No other command does.
      - **The key arrives as ADR-1.2 rules a key added**: absorbed by a schema no release has carried, else with a
        bump of its own.
      - **Why a declaration per number, and not the Horizon alone.** The Horizon is one commit for the repository:
        moved past a deletion, it gives up the history of every number and of every Registry behind that commit, to
        settle one number. The table gives up the history of the numbers it names, and of no other.
      - **Why the comparison stays exact** (RUL-199). RUL-159.4 kept the comparison provisional until a
        replay counted the documents restored with an edit. In the adoption measurement of six public repositories,
        December 2026, the read refused 7 numbers in 2 repositories. In 4, a document held the number for less than
        five minutes and was renumbered, and another document took the number later. In 3, the same proposal came back
        with an edit, once under another file name. No comparison of two blobs tells the second kind from the first
        without a threshold, and a threshold is a guess about identity (ADR-6). So a document restored with an edit
        stays another document, and the owner's declaration covers both kinds.
      - **Alternatives rejected.** *Adopt the document the tree holds, with no declaration*: a number that named a
        published record for years and was then given to another would be adopted in silence, every Citation of the
        first read as a Citation of the second. *Accept by itself a number whose earlier document lasted less than a
        day*: the day is evidence for the owner, printed in the finding, and no rule of identity. *Record the earlier
        document in the Ledger*: a row holds one document, and a second identity under one number is what the Ledger
        exists to refuse.
      - **What breaks if this is wrong.** A Citation of N written for the earlier document is read as a Citation of
        the last one, with no finding, as it is behind a Horizon. The declaration is the owner's statement that the
        number is the last document's, and it is written in the configuration with its commit, where a reader finds
        it. Never twice holds as before: the Ledger grants N once, to one document.
  - **The removing commit is printed at 12 characters, in every message** (built on 2026-11-16). `E-CITE-REMOVED`,
    `E-RESOLVE-REMOVED`, `E-ENTRY-UNREGISTERED` and `brief`'s `(removed by <sha12>)` print the first 12 hexadecimal
    digits, a durable or a Temporary registry alike, as the Coordinate stamp and `E-CITE-HISTORY` print a commit; a
    `next:` that runs `git show` names the same 12. The full commit stays in the Ledger's `op` line and in every
    `--json` field that names it. A Temporary registry's `E-CITE-REMOVED`, which printed the full commit, changes
    with this build, and UG-13.1 with it.
  - **The plan lists what the creation records** (built on 2026-11-18; RUL-167.3). `setup converge --plan` on a
    Registry with no Ledger prints, after the `would adopt` lines, one line per number the creation records removed,
    ascending, its path the last one that stated it: `would record DN-1	docs/dn/DN-001.md	(removed by
    b0e0ed8d6882, at ledger creation)`. `--json` lists them under `removed`, each `{"id", "commit", "path"}`. A plan
    that prints the adoptions and not the removals hides the rows that decide which Citations the first check refuses
    `E-CITE-REMOVED`.
  - **The plan names the numbers an adoption skips** (decided and built on 2026-12-01). An adoption that
    moves a Registry's counter past numbers no Ledger row holds, the creation's included, makes `tessr mint` never
    grant them: adopting `0019-use-redis.md` at counter 11 passes over 12 to 18 for good. `adopt --plan` and `setup
    converge --plan` print, after the `would adopt` and `would record` lines and before the Registry's `computed
    against ledger` line, one line per run of consecutive numbers the adoption skips, ascending. For one number, then
    for several:

    ```
    would skip ADR-12: tessr mint never grants it; a file that states it is still adopted at it
    would skip ADR-12 to ADR-18: tessr mint never grants them; a file that states one is still adopted at it
    ```

    The apply prints the same lines, `skipped` in place of `would skip`, as it prints `adopted` for `would adopt`.
    `--json` lists them under `skipped`, each `{"from", "to"}`, two ids, equal for one number: in each Registry's report
    for `adopt`, in each `init-ledger` and `adopt-ledger` action for `setup converge`. A number the plan records removed
    is no skip: its row holds it. The runs are read between the numbers that rows hold, never number by number: a file
    named by a timestamp, `ZK-202612231507.md`, leaves one line and costs what `ZK-2.md` does. **What breaks if this is
    wrong:** the counter's jump is the one effect of an adoption that no line shows, and it cannot be undone; an owner
    who meant `0019-…` as the next record learns of the seven lost numbers from a later mint's id, after the Ledger
    commit.
  - **What a removed number then means.** It is the state ADR-16 gives a Temporary registry's removed Entry, with one
    difference for a durable Registry: absent a declared Cite-from policy, no place admits it. A Citation of it resolves
    from a place the Registry's declared `shape.cited_from` admits, is listed in history (ADR-7.2), and is refused
    `E-CITE-REMOVED` everywhere else, naming the removing commit; `resolve` refuses `E-RESOLVE-REMOVED`; `brief` prints
    its last text. Removal by deletion stays a Temporary registry's alone: in a durable Registry, a file deleted after
    its Ledger exists is unbound, as before, until a person retires it. In a durable Registry, the adoption of the same
    document brought back returns its row to `active` (AC-draft-38e81b-2; decided, not built), and a reset that joins two histories
    keeps the later of the two acts.
  - **The projection decides it.** `check` judges a declaring commit's absent Ledger by the same function (ADR-8.2),
    with B the newest commit of the default branch's first-parent chain that the Judged tree contains (the Judged
    tree's own commit when it is on that chain) and the Judged tree's files in place of B's. A Citation of a removed
    number is then decided, its verdict `E-CITE-REMOVED` or a listing in history, and only a Citation of a number no
    commit of that history ever stated is `E-CITE-UNKNOWN` (ADR-8.2). A number a branch added and deleted before landing
    is in neither history: it was never on the default branch, so no Ledger can have granted it.
  - **Deterministic.** The rows are a function of B, of the Judged tree and of the declaring configuration, which the
    Coordinate stamp names; every past commit is read under that configuration, so no commit of the history is one
    whose configuration this build must read (ADR-6.2), and two clones write the same initial commit byte for byte.
  - **Gated.** History a clone lacks is never read as absent: in a shallow clone, or one whose first-parent chain from
    B is cut by `info/grafts`, the read refuses `E-RESOLVE-SHALLOW` (exit 2), with its usual `next:`,
    and `check` refuses `E-CHECK-SHALLOW` before judging, as it does today. A replace ref cuts nothing, in a
    shallow clone too: the read ignores it, as the judgement of a Citation does (UGD-8.3.6), and walks the true history.
    So does every git that Tessera starts, by `GIT_NO_REPLACE_OBJECTS` in its environment: a replace ref over a
    commit of the Default branch or of a Ledger would hide a number that landed or was granted, and a declaration
    whose Ledger is live. `git status` still follows it, and may then differ from what `tessr` says of `HEAD`.
    `info/grafts` is another matter: git reads it still (ADR-2.4).
    The identity baseline does not bound this read: it bounds where a Citation's meaning is read, and says nothing of a
    prefix it did not declare, so a read that stopped at it would drop every number removed before it and leave that
    number free to be granted again.
  - **Bounded, and its cost.** The read is one path-limited `git log --first-parent --no-renames --diff-filter=AD
    --name-status B -- <storage path>`, then one batch read of the blob ids of the removed numbers' last paths.
    - Git walks every first-parent commit C of the chain, and compares trees under the storage path only for a commit
      whose changed-path filter, when the repository's commit graph has one, does not rule the path out.
    - The work is O(C) commit reads plus O(T) tree comparisons, T being the commits that touch the storage path.
    - The output is O(E) lines, E being the additions and deletions under that path; the memory is O(N), one record
      per number ever stated.
    - The read starts two git processes, whatever the history's length, and runs once per Registry: once its Ledger
      exists, the rows answer. A projection's result is kept in the Derived index under B and the storage table's
      key, so a later `check` at the same B reads it with no walk.
  - **The ground for graduation, built none of it** (RUL-147, floor 4: what an agent drafts in a Temporary registry
    graduates, by the user's decision, into a durable one). A removed row is a row: it keeps its number, its last
    locator, its last blob and its removing commit. The Ledger's `superseded` record is keyed by number, `<n>\t<address>`,
    whatever the row's state, and an Address it names may be of any declared Registry, as `tessr retire --by` writes
    it today. So the record can carry, later, `DN-13 graduated into ADR-7` with no change of the Ledger's format. What
    retire's successor field does not give: `tessr retire` refuses a removed row (`E-RETIRE-STATE`), and every read
    ends a chain at a removed hop. Floor 4 decides:
    - the act that records a graduation: a verb, or a line in the tree's moves file landed with the decision record that
      graduates it, for `sync` to record;
    - whether a Citation of a graduated Entry resolves through its successor, as a retired one's does, or stays refused
      and names it;
    - whether graduation is a removal or a retirement, and whether it crosses lifetimes alone, temporary to durable;
    - how a graduation made before the declaration is recorded: history states none in a form this tool reads, and a
      commit message is never parsed for one.
  - **Limits.** Only a directory Registry's history is read: a File registry's deleted rows would need every past
    version of its file parsed. A number stated only under another storage path, or only under a naming convention the
    declaring template does not read, is not found, and its Citation stays `E-CHECK-LEDGER`. A history that renumbered
    its documents under one prefix records the old numbers as removed; a Citation written against that old numbering
    still resolves to whatever holds the number today, which only `citations.exclude` prevents (UG-8.1).
  - **What breaks if this is wrong.** Without the read, a team whose drained documents are cited cannot declare that
    Registry at all, and the `next:` it meets asks it to rewrite its history. A read bounded short, or one that took a
    missing history as empty, would leave a cited number free, and the next `tessr adopt` of a file stating it would
    grant, for good, a number that already meant another document.
- **`tessr init` writes files only** (RUL-111). It
  drafts the configuration file and validates it, and creates no directory, initialises no Ledger,
  writes and pushes no ref and makes no commit. The draft declares a Registry for every folder it
  recognises (a fixed list shipped with the tool, each folder with the key, prefix and title of the
  presets' Registry of its kind), moving a preset Registry whose default folder holds nothing to the
  folder that holds the documents, and reporting, never declaring, a recognised folder whose Registry is
  already declared at a folder holding files: a prefix is never invented. A Registry drafted over a
  folder that already holds markdown files is declared with `check_links = false`, so its old links do not
  red the declaring commit, and `tessr status` names it until the judging is turned on (ADR-8.2). The first convergence, the one `tessr setup converge` or any
  side effect runs once the declaring commit is on the default branch, creates the storage directories
  and, on a person's word (ADR-2.2), the ledgers, adopting from that commit. The first adoption therefore has
  one rule and no exception: there is never a convergence whose Desired state is not a commit. It prints one line per
  recognised folder, saying what it decided there, so the review of the drafted file before it is
  committed starts from what `init` decided.
- **States are derived per Judged tree** (a commit, the staged content, the working tree); the
  Ledger stores only active, retired or released (RUL-13):
  - **bound**: the recorded locator exists in the tree, whatever its content, save where another document has taken the
    place or names change hands (below);
  - **bound, followed**: the locator is absent and git proves an exact move (the same Entry at
    exactly one new path, step by step along first-parent history; bytes compared with every line
    terminator written as LF, the body hash's canonical form, ADR-6.2, and, only when no new path is
    equal under that form, with every markdown link destination also replaced by one fixed byte, the
    masked form);
  - **pending** (RUL-28): minted or adopted, not yet landed on this branch; not red;
  - **unbound**: gone, or moved and edited outside its link destinations in one step; red until a human
    decides;
  - **retired**: a tombstone; citations resolve as retired, with the Entry's successor when the Ledger records
    one. A retired Entry does not follow a move: its file at another path is an unregistered candidate, which `check`
    names as that Entry's file, moved, when git proves the move by the rule above;
  - **unregistered**: a candidate file no row resolves to; allowed while drafting, refused at
    commit.
- **The only transitions are explicit**: `adopt`; `relink <id> <path>` ("this file is that id", which keeps every
  Citation through a refactor, and gives a number back to the landed document that states it, ADR-2.2); `retire <id>`
  (the number is never given to another unless the Horizon moves past it, ADR-6.2, the file is not touched, and only
  `tessr ledger restore` returns the Entry, to the same number: RUL-180, ADR-34.2.3); and the exact move, which git
  proves. A document that a branch adds at a number's place is the Entry's when it has the text or the title recorded
  for that number (RUL-13; *A place keeps its Entry's document*, below). Nothing else is inferred: no similarity
  matching, no automatic retire. Proven moves on the default branch are recorded by `sync` (RUL-29); a feature branch's
  moves stay derived.
- **A relink travels with its branch** (decided on 2026-11-11, from the review of UG-2.1). `relink <id> <path>` writes the
  line `relink\t<id>\t<path>` in the tree's moves file, the Address map of ADR-6.2, and no Ledger.
  - In a tree that holds the line, the Entry is **bound, relinked** at that path while its recorded locator is
    absent: the line is read after the recorded locator and before the moves git proves, since it is a person's
    statement about that tree.
  - `sync` records it, `op` `relink <n>`, once the line is on the default branch's commit, as it records the moves
    proven there: the Ledger's locators describe the default branch, and only what landed reaches them. A recorded
    line is inert, and `sync` deletes it from the working tree when it records it, or meets it already recorded:
    the moves file keeps no line the Ledger holds (ADR-6.2). A line whose path is the Entry's recorded locator, which
    says whose document stands there, records nothing: `sync`, and the validation of a draft, delete it once the default
    branch's commit holds a document at that place, and keep it until then.
  - `sync` run on a branch also writes a `relink` line for each Entry the branch binds by a proven move to a file
    that is not the same Entry as its file at the recorded locator on the default branch: a squash merge folds the
    branch into one step, which the move rule cannot follow, and the line lands with it. It writes one too where the
    default branch still holds a file at the new path, whatever that file is: in one step that path is changed, not
    added, and the move rule follows a move to an added path alone. A path the Ledger records for another Entry is
    never such a move: names change hands there (below).
  - **A line met again.** A document can go back to a path that it had. A branch can also still hold the line that took
    it there the first time. The two lines have the same bytes, so the files say whether the line counts. The question
    is asked only of a line to a path that the Ledger recorded for the Entry before, and does not record for it now. A
    file is the Entry's document when the Ledger recorded its text for that Entry, or else its title.

    | The Entry | The line counts where |
    |---|---|
    | is active, and no line takes it to a path that it never had | its document is at the line's path and not at the recorded one; or no file stands at the recorded path, and the line's file is no other Entry's document |
    | is active, and another line takes it to a path that it never had | its document is at the line's path. The two lines then conflict, and the user keeps one |
    | is a row of a File registry | its row stands at the line's key, and none stands at the recorded key |
    | is retired | nowhere |

    A line that does not count is an **old line**. It binds nothing, is no finding, and conflicts with no line. `check`
    and the hook tell it, wherever it came from, and `sync` deletes it:

    ```
    tessr: notice[moves]: .tessera/moves:4 puts ADR-5 at docs/adr/old.md, where the Ledger had it before; ADR-5 is at docs/adr/other.md now, so the line counts for nothing, and tessr sync deletes it
    ```

    `relink` never writes an old line. It refuses one with `E-RELINK-TARGET`, and its `next:`, like that of the finding,
    is `give the file a new name: git mv <path> <a new name>`, for a name that the Entry never had. This happens in one
    case: the Ledger knows neither the text nor the title of the document, and another file stands at the recorded path.
    The relink to the new name is then accepted: where neither file has a title or a recorded text, the line holds
    though that other file stands.
  - **Lines that answer again.** Lines met again can answer a whole exchange or turn (below). A branch still holds the
    lines of an earlier exchange, and the same two files then exchange their names, or their texts are rewritten in
    place. The files are the same in both cases, and nothing in a line says when it was written. So the lines count, and
    each number follows its document. `check` and the hook name the lines and the numbers that they moved, in every tree
    that holds them:

    ```
    tessr: notice[moves]: .tessera/moves:4 and .tessera/moves:5 take ADR-5 to docs/adr/other.md and ADR-6 to docs/adr/old.md, where the Ledger had them before; if nobody wrote these lines for this change, delete them, and tessr check asks
    ```
  - Two lines, neither an old one, that relink one Entry to two paths, as a union merge of two branches can leave them, are
    `E-MOVES-CONFLICT` and neither is followed; while they stand, every finding of that Entry or of a file a line
    names gives the conflict's `next:`, keep one line, never `relink`, which would add a third; a line whose Entry
    is bound at its recorded locator, or retired, or whose path the tree lacks, is `E-MOVES-LINE` and inert, save a
    line that a change of names needs, and a line whose path is that locator (below).
    `retire` refuses an Entry its working tree's moves file relinks.
  - `relink` reads its id as the working tree's configuration does, else as the default branch's does, so the command
    that `check` prints runs while a change of prefix has not landed. In the line's path, a row's id under a former
    prefix is the same place (ADR-1.2).
  - A pending Entry may be relinked: since `relink` writes only a line, it can bind again an Entry an earlier
    build relinked straight into the Ledger from a branch that never landed, and `sync` records it once the line
    lands. `E-CITE-PENDING` names both causes of a pending Entry, an unlanded mint and such a relink.
  - On a branch, `check --tree staged` and the hook print the move notice for each Entry a merge commit or a
    squash would leave unbound, and CI, which checks the pull request's merge commit, refuses it until the line is
    written.
  - **What breaks if this is wrong.** A relink written to the Ledger at once moves the locator for every clone
    before its branch lands: every default branch reads the Entry pending, `E-CITE-PENDING` turns its citations
    red, and an abandoned branch leaves it pending for good.
- **A number stays with its document when names change hands.** Take ADR-5 at `old.md` and ADR-6 at `other.md`. In a
  **shift**, `other.md` is renamed `third.md`, and `old.md` takes the name `other.md`. In an **exchange**, each file
  takes the other's name. In a **turn**, three files or more do so in a round. The Ledger records a path for each
  number. With no rule, ADR-6 would name ADR-5's document, each Citation of it would lead there, and `check` would pass.
  - **Whose a document is, the Ledger says.** A document is an Entry's **by the record** when its text is one that the
    Ledger recorded for that Entry, else when its title is. The titles are those the number was given under and those of
    its recorded texts. A text or a title recorded for two entries, as that of a retired page adopted again, says only
    that the document is no third one's. No commit is asked: a commit says which file stood at a name, and here the
    names move. A recorded text that this clone does not hold, as that of a page minted elsewhere, is compared by its
    blob's id alone, and is never `E-GIT`.
  - **One record, read by every step.** It gives each Entry one place, with its texts and its titles. The place is the
    path of the landed `relink` line that holds, else the Ledger's. The texts and the titles are the Ledger's. Each step
    of this rule reads that record for where an Entry is recorded and for whose a document is. So `check` refuses the
    same entries before `tessr sync` records a landed line and after it. In a question on two files (below), the file
    asked about can differ. Only the path at which the judged tree binds an Entry is asked of the Ledger and of the
    tree's own lines, since the tree may hold or delete a landed line.
  - **A number given on a branch that has not landed** changes nothing in what the default branch and the other authors
    are asked. Its row is in the Ledger, and its document is neither in the judged tree nor on the default branch. No
    text and no title of that row then says whose a document is. A file at the path of that row is not its document
    where the file may be another Entry's: the record says so, or the Ledger or a line puts there an Entry that no file
    known for its document holds. The number is then pending, and the file gets the finding it would get had the number
    never been given. Where that finding is a question, its adoption is never offered alone, since that would give the
    document a second number. A file that holds the recorded text of that number is offered the relink of the number in
    place of an adoption. In a tree that holds its document, moved or edited too, the number keeps its text and its
    title. The limits below name a page whose adoption is still offered alone there: one that no commit holds yet, moved
    and changed too.
  - **Where a document should be.** An Entry's **home** is the path where the default branch's commit binds it, and its
    document is the text there. The place and the text of the record are read instead in three cases: another Entry's
    document stands at that home by the record, while the other's own home has lost it; the default branch does not hold
    the Entry; the Entry's document stands at another's home. The text of the record is read only where it is recorded
    for that Entry alone. A retired Entry's home is its recorded path.
  - **When a document has moved.** Its home no longer holds it, and exactly one file of its Registry does. The file is
    known by the document's text, under the move rule's two forms, else by a text recorded for that Entry alone, else by
    its title. The title counts where no other Entry's document has it, and where the file at the home neither has it
    nor is the document under a new title. Where another Entry's document stands at its home, one more file is its
    document: the only one that stands at a name that a moved document left, has a text recorded for no entry, and has
    the same title, or none where the document has none. A document that its home still holds has moved too where the
    tree binds its Entry elsewhere, as a line or a move that no `sync` has recorded leaves it.
  - **When names have changed hands.** A moved document stands at another Entry's home, or at a path that the tree binds
    another Entry to. The name it left is free, or another moved document has taken it. It may hold any other text only
    where the document took the place of an Entry whose own document moved too. Everywhere else a new text at an Entry's
    path is an edit of it, and the Entry stays. The default branch's own commit is judged as any tree is.
  - **The finding.** Each active Entry whose document moved in a change of names, and that the tree binds elsewhere or
    nowhere, is `E-ENTRY-UNBOUND`. It stands at the name that the document left. Its message gives the document's title
    and its path. Where the default branch holds the change itself, it says so, for a reader who did not make it:

    ```
    tessr: error[E-ENTRY-UNBOUND]: docs/adr/old.md: ADR-5 is unbound in the default tree: names changed hands and its document, "Cold store", stands at docs/adr/other.md; main holds this change, and no relink line says it; expected ADR-5's document at docs/adr/old.md, or a relink line that says where it is, found another document at docs/adr/old.md.
    ```

  - **What the `next:` says.** Where the tree can mean two things, it is a choice, and `check` changes nothing. The
    first row that applies answers:

    | The tree | The `next:` | Why |
    |---|---|---|
    | the default branch made this change of names, and the branch holds a moved document where their fork held it | `git merge <default branch>` | a line written here would undo what landed |
    | the first name of a shift holds another text | `if <the first name> is a new document: git mv <the first name> <a new name>; if it is <its Entry> rewritten: git mv <where that Entry's document stands> <a new name>` | no line can tell it, since the first Entry's recorded path stands |
    | an exchange or a turn, with no relink line of its entries | `if the files changed names: <the row below that applies>; if each number is right where it stands: give <the paths> each a new title` | two titles exchanged in place, both bodies rewritten since, leave the same files, and an old exchange may have been cited as it stands |
    | relink lines can bind each of its entries | `tessr relink <id> <its document's path>` | in a shift one number has no file where it stood, so only the names can have moved |
    | one document alone moved, over another active Entry's, which no file holds any more | `to put the name back: git mv <path> <its home>; if the text is <the other>'s new version: tessr retire <id> --by <the other>` | a new version and a mistake leave the same files |
    | any other | the names put back, by `git mv` | the message says why no line can hold |

  - **After an answer.** One line written answers for the whole round: each other finding of it gives its relink alone.
    New titles answer with no line: the record then gives no file to another number, and each number stays at its path.
    The `next:` asks for a new title in each file, so that none keeps a title recorded for another number.
  - **After the choice of a first name.** Once a new document has left that name, the two relinks hold. Once the
    rewritten Entry's old text has left the other name, that text is one left beside its home (below). Where the first
    name is no Entry's home any more, only a new document can stand there, and the `next:` is `give the file a new
    name: git mv <path> <a new name>`.
  - **After a document is put back from over another's.** In the table, one document alone stands over another Entry's,
    and the choice is to put its name back or to retire its Entry. After the `git mv`, the other Entry is unbound, and
    its own finding restores its file or retires it. Two trees get that `git mv` with no choice: one of a Temporary
    Registry, and one with an unregistered file, which may be the document that was lost.
  - **Where no line can hold.** A name states another number, a member is retired, the Registry is temporary, or a
    document is not found or was adopted under another number. Where a home is free, the `next:` is the `git mv` that
    brings its document back. Else it is one line that takes the whole round through a free name, `to put the names
    back: git mv <a home> <a new name> && git mv <its document> <that home> && git mv <that new name> <the last home>`.
    Inside a choice, the condition stands in place of those first words (AC-39: a line that starts with a command holds
    no blank). It is never a `git checkout`, which would drop the edits that are not staged.
  - **The lines are read together.** A `relink` line also holds while its Entry's recorded path stands, when another
    line that holds gives that path to another Entry. A line to a path recorded for another Entry holds only when a line
    that holds takes that Entry elsewhere. So one branch carries a whole change of names, and lands it by any merge. One
    line alone binds nothing: it is no `E-MOVES-LINE`, its own Entry has no finding, and the entries whose lines are
    missing keep the tree refused. `sync` records them together too: a move or a line to a path that the Ledger records
    for another active Entry waits until that Entry's own is recorded. Else the Ledger would hold two entries at one
    path.
  - **What `relink` accepts here.** The line of a finding is accepted, though the recorded path stands or is another
    Entry's. `--now` is refused `E-RELINK-BOUND` for each such line, landed or not. Another Entry's document is refused
    `E-RELINK-TARGET`. Until the lines are written, `resolve` answers a bound Entry at its recorded path.
  - **A move that git follows onto another document,** another Entry's, or, in a change of names, a new one while the
    Entry's own stands elsewhere, is no move of that Entry. The file's own Entry gets its relink there. No move leads an
    Entry to a file that a line gives another. The Entry whose move it is not is unbound, with the relink to its own
    document, or the restore of its file, and the name it left is free. `sync` records no move, and no line, to a file
    whose text is recorded for another Entry and not for its own: the text would then be recorded for both. Nor is that
    file a retired Entry's, moved: `adopt` of it is accepted.
  - **A text left beside its home.** An unregistered file holds the document of one active Entry, under the move rule's
    two forms, while the Entry's own file holds another. A document renamed under a new text leaves that tree, and so
    does a page rewritten, its old text kept elsewhere. The `next:` is `if it is <id>, moved: rename or delete <its
    file>, then: tessr relink <id> <path>; if it is a new document: tessr adopt <path> --plan`. Where git already
    follows the Entry elsewhere, the first action is the relink alone, and `relink` accepts it for the file that holds
    the text and for the one git follows it to. Until the choice is made, `sync` writes no line for that Entry.
  - **Two files for one Entry.** An Entry can be bound to a file whose text and title are recorded for no entry, while
    an unregistered file can be its document too. That file has a text recorded for nobody. It has the Entry's title; or
    its title is recorded for nobody either, and it stands where the Ledger has or had the Entry, or where a line of the
    tree puts it. Such a tree is left by a document renamed and edited while a new page takes its name, and by one that
    goes back to a name it had, edited, while a new page takes the one it left. So `check` asks, with the choice of a
    text left beside its home. The message says what `ADR-5` was, so that a person who opens both files can answer:

    ```
    tessr: error[E-ENTRY-UNREGISTERED]: docs/adr/old.md: the file may be ADR-5's document: ADR-5 was "Cold store", and its file docs/adr/fresh.md holds another text; adopting it gives it a number for good; expected every candidate an entry, found an unregistered file.
      next: if it is ADR-5, moved: rename or delete docs/adr/fresh.md, then: tessr relink ADR-5 docs/adr/old.md; if it is a new document: tessr adopt docs/adr/old.md --plan
    ```

    - What it was is the title of the last text that the Ledger recorded for it. With no title, it is the first line of
      that text, its front matter left out: `ADR-5 began "The porter alone holds the key"`, cut after 60 characters with
      `…`. With no line, it is `ADR-5 was a page with no text`. Where the clone lacks that text and the Ledger holds no
      title, the message starts at `its file`. Only this refusal reads that text.
    - Where an active Entry is unbound beside them, AC-30's choice stands in place of the last action. The finding of
      that Entry, in `check` and in `resolve`, names `<its file>`, never the file asked about.
    - Nothing is asked where the default branch holds the Entry's file as the tree does, and holds none of the others.
  - **While one of these two questions stands,** a line that puts the Entry at either file is no `E-MOVES-LINE`, whose
    `next:` would delete a true line. No notice names the Entry. No `sync` run in a working tree that asks records a
    place for it, on any branch: neither `tessr sync` nor the one that `adopt`, the commit hook and other commands run
    first. On the default branch, a false line, once recorded, could no longer be taken back by its deletion. On a
    branch, the place of a landed line, recorded by the adoption that is the answer, would have that adoption refused. A
    clone whose tree asks nothing still records it.
  - **A blank gets no such question.** An empty file, a text that the default branch holds at two paths, or a text
    recorded for two entries says nothing of whose it is: its copy is adopted as any new file. So is a branch's copy of
    a text recorded for an Entry whose file the default branch has rewritten since, as a template filled in, then copied
    again. Where the default branch holds that copy itself, under the same name or one the branch changed since, the
    question stands.
  - **What no `next:` offers.** None offers an Entry a file that holds another Entry's document and not its own, nor any
    file but its own document where that stands. The record is enough to withhold a file. None offers the adoption alone
    of a file that holds the recorded text of an active Entry that the tree binds nowhere.
  - **A line that says otherwise.** Where the tree holds a relink line that takes the Entry elsewhere, `relink` is
    refused, so a `next:` that would offer it says `edit or delete the line of .tessera/moves that says where it is`. A
    landed line can name a place where another Entry's document stands now. Its Entry then has the finding, and `sync`
    records nothing of the Entry while the finding stands.
  - **What waits.** While a finding of this rule stands in a Registry, each of its unregistered files has the `next:` of
    its own Entry's finding, else of the first one. A file that states a pending Entry's id keeps AC-30's answer.
  - **A restore never brings back another Entry's document.** Where the default branch holds another Entry's document at
    an unbound Entry's path, by the record, the finding offers no `git checkout` of it, and says to put the file back.
    The old text is in the commit before the rename.
  - **A branch that is behind.** A file that the branch did not create is never adopted there. The commit the branch
    forked from holds a file at that path, and the default branch has changed, moved or deleted it since: the `next:` is
    `git merge <default branch>`, whatever the text. No text says whose the file is, since the default branch may have
    edited the document after moving it. Three findings more have that `next:`: a file that is, by the record, the
    document of an Entry that the default branch has renamed since the fork, and the tree binds nowhere; an unbound
    Entry whose document stands at a file that the branch did not create; and the first row of the table. A relink
    accepted there would land, and git's own merge would then put one document's text at the other's name. Once that
    merge is being made, or made with the file kept, no `next:` names it again. The file gets the relink of its Entry,
    or, where its title alone says whose it is, the choice between that relink and its adoption. `resolve` of the Entry
    names the same relink. A pending Entry's earlier file keeps its relink. A branch that never merges the default
    branch takes the files alone, `git checkout <default branch> -- <their paths there>`, and deletes the file that a
    shift left.
  - **One file, one answer,** the first of these that applies: the act its branch drafted; the finding of a change of
    names; `git merge`; the answer of another document at an Entry's place (below); the relink or the choice of a
    pending Entry, and of a number whose document landed at another place (ADR-2.2); the choice of a text left beside
    its home, or of two files for one Entry; the number its name states; AC-30's choice; its adoption. `relink` accepts
    what that answer names, and no other file of these. The hook, and the adoption of a folder, withhold a moved
    document, a file that waits for the merge, another document at an Entry's place, and a file of either question on
    one Entry's document.
  - **A change of names that landed with no check** is read from the record, long after and through later edits. The
    default branch's `check` is then red, with the lines or the choice that a branch would have got. Either action, run
    on a branch and landed, clears it. Where one of the two lines landed, the finding gives the other, and never says to
    delete the one that is true. Where a landed line put an Entry at its home, the `next:` is to edit or delete that
    line, and the finding then gives the one to write.
  - **Its sections follow it, where the number does.** A step of the first-parent history can change names, a merge of
    the default branch too. An Entry's history then goes on at the path that its document left, for the identity of its
    sections too (ADR-6.2), but only where the Entry moved with its document. The record says which document of the step
    was the Entry's before it. The Entry moved with that document where one of these holds:
    - the document that stands at the Entry's path after the step is its own by the record;
    - a `relink` line takes the Entry to the name that its document took. The step's commit adds the line, or a later
      commit or the Judged tree does, before the Entry's next move;
    - a `relink` line from before the step had the Entry at the name that its document left, and the Judged tree, or a
      commit before the Entry's next move, has the Entry at the name that its document took;
    - the name that its document took held no file before the step.

    So a Citation whose file and section nobody edited is not questioned after a merge, whether `tessr sync` has
    recorded and deleted the lines or not. The lines, read in the history of `.tessera/moves`, answer for a document
    that the record does not know. Else the number stayed where it stands, and its history stays at its path. Each
    Citation from before the step, of a section whose title differs, then asks for its `tessr fix confirm`.

    Where the record knows no document of the step, the documents are the texts of the commit before it. A document
    changes names there when the document whose name it took moved too, and so does that one. An edit squashed with the
    change of names asks nothing of the sections it left alone, where the Ledger recorded the text from before it.
  - **The limits.** The rule knows a document by a recorded text or by its title. In each tree below, that is not enough
    to say where every document went. A number can then name another document with no finding, or a `next:` can leave
    out one of two meanings:
    - a document whose text and title have both changed since the Ledger recorded them. So exchange first, run the
      lines, then retitle;
    - two documents with no title, or with one title, that exchange names and are both edited: no finding. Landed so
      after another change of names, their choice can leave out one of the two entries;
    - a document with no title, edited too, in a shift. Its Entry is unbound with no word of where the document stands,
      and AC-30's choice can offer that Entry another document;
    - one document put over another's, active or retired, once it has landed, or with a new text at its old name. The
      branch alone tells it, by the notice on a title that is another Entry's (below). Where neither the document nor
      the new text has a title, the tree reads as an exchange with one file edited, and neither action of its choice is
      true;
    - a new document written in an Entry's file: it is an edit of it;
    - a document renamed to a retired Entry's path, under a new text at its old name: the Entry stays with the new text,
      and the file reads as the retired one's;
    - two moved documents whose texts are equal, as two empty files are, and a document that stands at two paths, as a
      merge can leave it. The rule cannot say that such a document moved, so a whole turn that takes it in is unseen;
    - a document that the default branch holds at another path too, as an archived copy or as a file that a merge kept
      twice. Renamed under a new text, it is offered its adoption alone;
    - a document with no title or under a new one, edited, and renamed to a name that the Ledger never had for it, while
      a new text takes its old name; and one renamed so, unedited, on a branch that is behind a default branch that
      edited it: each is offered its adoption alone;
    - an exchange landed with no check, then a move of one of the two files that a build without this rule recorded: the
      Ledger holds that document's text for both numbers, and nothing says whose it is;
    - a number that two histories of a Ledger gave to two documents at one path: once a reset has joined them, both
      titles are the Entry's by the record. The plan of the reset names it (ADR-13.2), and nothing else does;
    - a retired Entry's document adopted again under a new number, then exchanged and landed with no check: the branch
      is refused, and the default branch is not;
    - names changed again on a default branch that is red for a document renamed under a new text, its choice never
      answered: the new text is taken for the Entry's document, and the document itself can be offered its adoption
      alone, a second number. So answer a red default branch first, or run `tessr relink <id> <its document's path>`;
    - an exchange that lines of an earlier one answer, though nobody wrote them for it: the notice alone tells it;
    - an exchange made again while the landed lines of the first one are not recorded: the `next:` is to edit or delete
      them, and does not say that a new title in each file answers too;
    - an old line whose path holds a new text, while no file stands at its Entry's recorded path: the line takes that
      text for the Entry's document;
    - a new file at the path of a number given on a branch that has not landed, where nothing says that the file may be
      another Entry's: it reads as that number's, and a later change of names offers it that number's relink. Give the
      file a name of its own, `git mv <path> <a new name>`, and adopt it there. A number given in this clone and
      retitled before its first commit leaves the same tree. When both branches land, git's own merge conflicts at that
      path;
    - a page given a number, then moved and retitled before any commit holds it, or moved and edited where it has no
      title or shares one. Nothing ties the file to its number, and its adoption is offered alone: it would give the
      page a second number, and each Citation of the first would stay refused. Run `tessr relink <id> <path>` in its
      place, or commit the page before it changes;
    - two documents with no title, or with one title, exchanged with their lines, one of them edited, then exchanged
      back with no line before `tessr sync` records those lines, the same one edited again. The branch is refused.
      Landed all the same, the default branch passes with each number on the other document, and `sync` keeps it so.
      Before the landing, delete the two lines. After it, exchange the two files on a branch and give each a new title;
    - a move landed with no line, which git alone follows, then an exchange of that file with another, landed with no
      check before `tessr sync` records the move. The two documents have no title, or one title, and one of them is
      edited. The default branch is refused, but it can offer a `git mv` or a `tessr retire` in place of the two relinks
      that the branch had. Run the `git mv`: the retirement would end a number whose document stands;
    - a document with no title, or that shares one, whose names change twice, each change recorded by `tessr sync`, and
      that is edited with the second. A branch that cited one of its sections before both, then merges the default
      branch, can get one `E-CITE-IDENTITY` for a section that nobody edited. No number is wrong: `tessr fix confirm`
      of that Address answers it;
    - a row written on a branch between two changes of names that both move the document it cites, then landed by a
      merge commit: `check` is green on the branch and asks about the row on the default branch, though nobody edited
      its section. Write a word more in that row, or land the branch by a squash or a rebase.
  - **A version that a reader fails on** is passed over in this rule, but where it asks whether a rename needs a line
    (ADR-40.2.5).
  - **A File registry is outside this rule.** A row's key is its identity (UGD-9.5), so its `relink` lines are read one
    by one.
  - **The cost.** The record is read in one request for a Registry. It is kept in the Derived index under the Ledger's
    head, with each title read from a text, and read again only when that head changes. A warm `check` with no name
    changed runs no more git processes than without this rule, and reads no document again. The history of
    `.tessera/moves` is read only where a step of the history changed names, in one log and one request.
  - **What breaks if this is wrong.** Each Citation of the two numbers leads to the other document, and every check
    passes. Refused too much, an honest author answers a question he does not need.
- **A place keeps its Entry's document.** Two branches can each write `COIN-3`: one minted it, the other counted the
  rows and typed it. Whichever lands second must not take the number. The rule judges the places that say only the
  number: a file that a `file_name` with no `{title}` names, and a row keyed by its id. Any other name says the title
  too, so a second document does not land on it by accident.
  - **The rule.** (1) A document that the branch has from the default branch, from its fork or by a merge, is the
    Entry's: left as it was, whatever the default branch made of it since, or edited in any way. (2) A document that the
    branch added there itself is the Entry's when it has the text or the title recorded for the number, or had one of
    them in a commit of that branch. Those recorded are the ones the number was granted under and those that the default
    branch holds, or has held, at the place. (3) Any other is another document, and binds nothing.
  - **The title** is the one every read gives the document, and the texts are compared as bytes. Titles are compared
    with each run of blanks, control characters and line separators written as one space. Where one side has no title,
    the rule cannot know, and nothing is judged.
  - **The branch's history** is read back from the judged tree to the default branch's commit. This is the one point
    where the rule reads a branch's commits, so it is where a judge is told the commits that a rebase, an amend or a
    squash replaced. Told those commits, the walk reads them too, and rule (1) does not cover a document that they show
    the branch added itself, under the text or the title it has in the judged tree. What the default branch has held is
    read in its first-parent history. At a merge the walk follows the parent whose text the result kept, else the one
    whose title it kept, else each parent that holds the place. A document that the branch deletes and writes again is
    an edit, which is what its squash shows. The place is read in each commit as the judged tree's configuration gives
    it, else as the default branch's does, so a change of path, of prefix or of row form takes no document from its
    number.
  - **The Entry's state** is the one it has with the place empty: retired; unbound, where the judged tree's history on
    the default branch holds its document, or where that branch deleted it; else pending. The branch's own commits that
    held another document there count for nothing. So a file that follows a second document by an exact move is not the
    Entry's either.
  - **The finding** is `E-ENTRY-UNREGISTERED`, at the second document. Its message names both titles, and every other
    finding or refusal that the place causes gives the same message and the same `next:` (ADR-26.2.24.7): a Citation of
    the Entry, `resolve` and `brief`. The Entry's own `E-ENTRY-UNBOUND` is not given beside it, since its restore would
    write over the second document. The hook withholds the document, and `tessr adopt` of it or of its folder is refused.
  - **The citations follow the document.** Once the second document has a number of its own, a Citation of the first
    number that meant it would lead to the Entry's document, and every check would pass. No input says which document a
    Citation means, so the `next:` tells the author to change each one that means his.
  - **The line for an author whose own document it is.** `tessr relink <id> <its recorded place>` writes the relink line
    there, and the Entry is bound, relinked. It is accepted for a second document, and for a document of rule (2) under
    a changed title, only where the default branch holds no document at the place and the Entry is not retired. At any
    other second document it is refused `E-RELINK-TARGET`, with the place's `next:`. Typed again, it adds no second
    line. The line counts only while the default branch holds no document at the place. With `--now` it is refused
    `E-RELINK-BOUND` in every case, writes nothing, and its `next:` is the same command without `--now`: a Ledger
    written at once would give the number to a text that no review has seen, and every check would then pass.
  - **A changed title is told, never refused.** `check` prints `notice[title]` where rule (1) or (2) keeps a document
    whose title the branch changed, to one that is none of the recorded ones. A title that the branch left as it had it
    from the default branch gets no notice, even where the default branch has changed its own since. The notice names
    the title a reader can find: the one that the default branch holds at the place, else the last one it held there,
    each `was "<title>" on <default branch>`. Only where that branch never held the document does it name the first
    title recorded, `was given to "<title>"`. Where the default branch holds the document, the notice is one line:

    ```
    tessr: notice[title]: COIN-3 was "Gamma" on origin/main and is "Delta" here; if this is another document, it needs a number of its own
    ```

    Elsewhere it has two lines, the second a choice between the relink line and a number of its own:

    ```
    tessr: notice[title]: COIN-3 was given to "Gamma" and is "Renamed" here: once a squash or an amend of yours erases the first title, check asks whose document it is
      next: if it is still that document: tessr relink COIN-3 docs/coins.md#COIN-3; if it is another: move its text into the row that this writes, delete it here, and change each citation of COIN-3 that means it: tessr mint coins Renamed
    ```

    The author may run the first action at once or wait for the question. A squash by the host asks nothing: the default
    branch then holds the document. The line answers the question and hides no title: in a tree that holds it, a title
    that is none of the recorded ones is told in one line, with no `next:`.

    ```
    tessr: notice[title]: COIN-3 was given to "Gamma" and is "Renamed" here; if this is another document, it needs a number of its own
    ```

    A retired Entry's notice is always one line, with no `next:`: `relink` is refused for a retired Entry.

    The default branch's own commit gets no notice, nor does an Entry that an `E-ENTRY` finding names. The hook prints
    the notice when it passes, and `--changed` keeps those of the files it judges. `--json` lists them under `retitled`,
    `{"id", "path", "was", "title"}`, with `"on"`, the default branch, where `was` is a title that branch holds or held,
    and `"next"` where the notice has one.
  - **A title that is another Entry's is told whatever the names.** A branch can put one Entry's document over another
    Entry's file: a retired page over an active one, a page copied as the start of another, two titles exchanged. An
    honest act leaves each of these trees, so none is refused. The file of an active Entry, under any `file_name`, that
    has on the branch the title of another Entry's document, and had another title on the default branch, gets the one
    line. It names that Entry, and its `--json` item holds `"of": <id>`:

    ```
    tessr: notice[title]: DEC-6 was "Night shift" on origin/main and is "Cold store" here, the title of DEC-5; if this is another document, it needs a number of its own
    ```
  - **What an adoption records.** `tessr adopt`, the hook's adoption and a validated drafted one write, for each number,
    the title of its document in the Ledger commit, as a mint does: one `op` line `title <n> <title>`. A document with
    no title has no line. The creation of a Ledger writes none: the default branch holds its documents.
  - **Two rows with one key.** Where one of the two has the title that the default branch gives the Entry's document,
    else the one its number was given under, and the other does not, `E-FORM-ROWS` stands at the other and says which is
    the Entry's (ADR-9.2). Its `next:` is a choice, since the other may be the Entry's row too, under a title that the
    branch changed. This rule does not judge a key that two rows have.
  - **Which rule speaks first.** The rule on names compares whole documents, and speaks first. An Entry that it names
    gets neither the finding nor the notice of this one.
  - **Where it holds.** A tree that drafts is judged the same, for the numbers typed in it; a Provisional id is no
    number. In Local mode the default branch is the local one. A shallow clone gets no verdict at all
    (`E-CHECK-SHALLOW`).
  - **The limits.**
    - Three trees are those of an honest retitle, so they are told and not refused: a rebase that keeps the second
      author's side, where `check` is not told the commits it replaced; one commit that writes another document over a
      landed one; and a second document merged, then put in place of the first.
    - Two documents with one title are one to this rule.
    - `tessr mint` reads the default branch's configuration. On a branch that changes a prefix, before it lands, it
      writes the id under the former prefix. `check` then refuses that id `E-CITE-STALE`, and its `tessr fix` writes the
      new prefix: one number, one document.
    - A second document that lands with no check is the default branch's. The first author, whose branch still holds his
      own, is told nothing before he merges.
    - A number adopted with no `title` line, as builds that write none leave it, is not judged until its document lands,
      and no output says so.
    - The relink line names a place and no document. Until the default branch holds a document there, the line admits
      any text at the place, and the notice tells its title. A landed line admits one again where the default branch
      deletes the document before `sync` deletes the line.
    - One Entry's document put over another's file is told on the branch alone. Once landed, it is what the default
      branch holds, and nothing tells it there.
    - A build older than this rule deletes the line at its first `sync` on the branch, since the place is the recorded
      one. After a squash, `check` then asks the author again.
  - **The cost.** A place is suspect when its title is not the default branch's, or, where that branch holds none, when
    neither its title nor its text is one its number was granted under. With nothing suspect, a warm `check` runs no git
    process for this rule. Else it runs at most six more, whatever the number of suspect places and the length of the
    branch. A branch pays four of them at most at each `check`, from the retitle of a landed document on the default
    branch until it merges it. What the default branch has held is read, for every place at once, only where it holds no
    document at a suspect place, or where a document would else be refused. A file is read once per commit, whatever
    the number of rows it holds.
  - **What breaks if this is wrong.** Refused too little, a number passes to a second document, its citations lead
    there, and every check passes. Refused too much, an edit is stopped, and an author learns to answer the question
    unread.
- **A link destination is not part of an Entry's identity** (RUL-125). Two blobs whose
  canonical forms are equal once every markdown link destination is replaced by one NUL byte (each inline link's,
  image's and reference definition's, outside code, as the reader with the table extension reads the file, the
  whole written range, angle brackets included) are the same Entry. The masked form is read only when the
  canonical form finds no copy among the step's added paths, only for a `.md` Entry, and only for a blob that is
  valid UTF-8 and holds no NUL; a step with one canonical copy follows it whatever the masked form finds, and two
  masked copies with no canonical one end the chain. `tessr registry move` therefore rewrites the links inside the entries
  it moves as it rewrites every other link, and before writing proves that each rewritten Entry is the same Entry
  under the masked form (`E-MOVE-IDENTITY` otherwise); a cited node's title is compared under the same mask
  (ADR-6.2). Citation identity's backward reading of a move uses the same two forms.
- **A blob that the comparison needs and the clone cannot read** is refused `E-GIT`, exit 2, naming the blob, its
  `next:` the line that repairs the clone (ADR-29.2.5, AC-40). It is never read as no move: the Entry would read
  unbound, and the user would be offered its retirement.
- **Supersession is an edge the Ledger records**. `tessr retire <id> --by <address>
  [--reason <text>]` retires an Entry and names its successor in one Ledger commit. On an Entry already retired,
  the same command records its successor, the first or a correction, the one change a retired Entry admits
  (decided on 2026-11-11, from the review of UG-2.1): the Ledger's `superseded` file holds the last one, every read follows
  it, and the commits before it keep each earlier one. A correction carries no reason of its own, since the reason
  is the tombstone's; naming the recorded successor writes nothing. `retire --plan` prints what the retire would
  record, the successor it would replace included, and writes nothing. A successor the Ledger recorded in a
  prefix since changed is read with that former prefix as the declared one (ADR-1.2), so a prefix change orphans
  no chain, while an address a person types after it, `--by`'s or `relink`'s id, is refused in a former prefix
  with its rewrite, as `resolve`'s argument is. The successor must
  be bound in the default branch's tree, of any declared Registry, and neither the Entry nor an Address inside
  it (`E-RETIRE-BY`). An Entry that a `retire` line ends, in the default branch's moves file or in the working tree's,
  is retired here, recorded or not (AC-210): two entries of one uncommitted tree never retire each other. Since a
  successor is bound when it is named and a retired Entry is never bound, no chain can close on itself. Every read that
  meets a retired Entry follows the chain to its first Entry that is not retired with a successor, listing each hop:
  `resolve` and `brief` (whose retired node carries the chain and `next: tessr brief <last>`), "did you mean" (a retired
  suggestion labelled with its successor, ADR-10.2) and the Prompt hint (ADR-22). A hop that is released, removed or
  unbound ends the chain with its state. A stale document is then never served without its successor.
- **Human ids only** (RUL-33): citations bind to the human id; there is no second machine identity.
- **Watch, never auto-mint** (RUL-14): a local, derived, rebuildable index lives under
  `$GIT_DIR/tessera/`; only explicit commands write the Ledger. An opt-in policy,
  `adopt_on_commit`, lets the commit hook adopt new Registry files: the project's committed consent.
  The consent is read only from a Desired state this tool validates: while a schema bump is in flight
  the hook adopts nothing, and the bump commit refuses an unregistered file as without the policy.
- **The hook adopts no file an existing Entry may own.** It withholds every candidate of a Registry that holds an
  unbound Entry in the staged tree, since only a person can say which unbound Entry a file moved and edited in one step
  is, every candidate at a path the Ledger once recorded for an Entry now pending in the staged tree, which is that
  Entry's earlier file (a relink `sync` recorded in the Ledger before the default branch was rewound past it, or one an
  earlier build wrote there from a branch that never landed), every candidate git proves to be an exact move of the file
  of an Entry of any declared Registry, a retired one's included, which is no new document, and every document that has
  taken an Entry's place, or that can be the document of an Entry whose own file holds another text (above). It prints
  each withheld file with its reason, writes no row for it, and the check that follows refuses the commit, its `next:`
  naming `relink` or the move back: for the pending Entry's earlier file, `tessr relink <id> <path>`, never `tessr
  adopt`, which would give the document a second number. `tessr adopt` run by hand on such a file still adopts it. A
  pending Entry minted on another branch withholds nothing: its recorded file is one no tree of this branch has held.
- **An argument refused in a former prefix keeps the rest of its command.** The `next:` of a verb whose id or
  address is typed in a former prefix (ADR-1.2) gives the whole command, the rewrite in place of that argument
  and every other argument as typed, after the lead every former-prefix refusal gives: `MEMO is a former prefix of
  registry memos: tessr relink NOTE-3 docs/memos/q3.md`.
- **A plan annotates what only a fetch can decide** (AC-219). `adopt --plan` reads the ledgers as last fetched and
  never fetches; a candidate stating a number above its Ledger view's counter is planned `may adopt`, exit 0, with the
  fetch that refreshes the view, and the apply, which fetches first, decides. A place that another clone took since the
  last fetch is not in that view: the plan reads `would adopt`, and the apply is refused `E-ADOPT-KNOWN` (ADR-2.2).
- **Validators never write the user's files** (amended on 2026-11-14): `setup validate`, `check`, `status`, `resolve`, `brief`, every
  `--plan` and the Derived index write no file of the working tree, no git index, no Ledger and no branch. A fetch one
  of them makes moves only the clone's view of the remote: its fetched refs, the default branch's remote-tracking ref
  and the high-water marks. `check`, `brief` and `resolve` fetch the ledgers once for a number above that view
  (ADR-26.2.8), and a plan that needs the remote, such as `sync --plan` or `setup converge --plan`, fetches as its act
  does (ADR-26.2.9).
- **A live Entry is withdrawn only with `--force`; a Supersession needs none** (decided on
  2026-11-14). `tessr retire <id>` first fetches the default branch with the ledgers, as `tessr
  sync` does (nothing in Local mode), then judges the Entry in the default branch's commit just fetched. When that
  commit binds it, bound or followed to its file, a bare retirement, one with no `--by`, is refused
  **`E-RETIRE-BOUND`**, exit 1, writing nothing, unless the command carries `--force`:

  ```
  $ tessr retire ADR-3
  tessr: error[E-RETIRE-BOUND]: ADR-3: origin/main binds ADR-3 at docs/adr/ADR-3.md, and a retirement ends it for every reader; expected a successor named with --by, or --force to withdraw it, found neither.
    next: if ADR-3 is superseded: tessr retire ADR-3 --by <its successor>; if it is withdrawn for good: tessr retire ADR-3 --force
  ```

  - **A supersession is guarded already.** `tessr retire <id> --by <successor>` of an Entry the default branch binds
    needs no `--force`: its successor must be bound on the default branch's tree, or the retirement is refused
    `E-RETIRE-BY` (above), so the record it ends stays reachable through the successor every read follows. `--force`
    beside `--by` is accepted and changes nothing.
  - **The `next:`** offers the Supersession first, then the withdrawal: each is the command as given, with `--by
    <its successor>` or with `--force` added, its options in the order `--by`, `--reason`, `--release`, `--force`,
    `--now`, `--plan`, each operand written as a suggested command writes it (UG-20.1). In Local mode the message names
    `main`, not `origin/main`; a File registry's row reads `at docs/tasks.md#JOB-4`. `--plan` is refused the same
    way, since a plan previews the act as typed.
  - An Entry the default branch's commit holds retired, pending or unbound is retired as today, and `--force` beside
    it changes nothing. `tessr retire --name` is outside the rule: a name's retirement is a rename's act, never the end
    of a record, and `--force` beside `--name` is `E-CLI-USAGE`.
  - **The `next:` lines that offered `tessr retire`, for a clone whose view is stale.** `E-ENTRY-UNBOUND` of a
    directory Registry's Entry, and of a Global entry, names no `tessr retire` when the default branch, as last
    fetched, binds the Entry: the first reads `<ref> binds <id> at <path>: git checkout <ref> -- <path>, or tessr
    relink <id> <its file>`, `<ref>` `origin/main` or, in Local mode, `main`; the second, the restore of its
    declaration alone. A File registry's row already names none. `E-MIGRATE-STATE`'s retire alternative is the
    conversion's, and leaves with it (ADR-1.2, item 8). `E-CONVERGE-REMOVED` keeps `tessr retire <id>`: removing a
    Registry is the choice, and following that `next:` meets this refusal, whose own `next:` names `--by` or
    `--force`.
    `E-MINT-EXISTS` names the retirement of a number just granted, which no default branch binds.
  - **Why.** A retirement ends a record every clone relies on, and only `tessr ledger restore` returns it, to the
    same holder (ADR-34.2.3). From a clone behind the default
    branch, a teammate's landed Entry reads as pending, and a `next:` led an agent to retire one; the
    fetch first closes the stale view, and `--force` makes a withdrawal, the one retirement no successor answers
    for, a word its caller typed. **The cost:** withdrawing a live Entry takes `--force`; superseding one takes
    nothing new. **What breaks if this is wrong:** without the fetch, a clone that never fetched the commit binding
    the Entry withdraws it with no `--force`; without the refusal, one pasted `next:` ends a live record for every
    clone; with `--force` required on `--by` too, every supersession would type it, and the word would stop meaning
    a choice.
- **Adoption across registries is all-or-none per Registry** (RUL-67): one invocation is checked
  whole, then lands one Ledger commit per Registry. The commits are pushed in one push, each with its own lease, and
  each Registry lands or not on its own read-back, a later Registry possibly where an earlier one did not (ADR-2.2,
  *One push for several ledgers*; RUL-207). A refusal after a Registry landed names each Registry that landed, with its ids, and each that did not.
- **Getting started** (RUL-11, RUL-17, RUL-111, ADR-26.2.14): `tessr init` drafts the configuration file from the
  recognised folders, `adr` alone when it recognises none (built, ADR-26.2.21: a folder is recognised by its
  last component, a numbered folder is reported, `adr` is drafted only in a repository holding no folder of
  documents, and with folders of documents and none recognised the draft refuses `E-INIT-EMPTY`), and a preset's registries when one is named, and prints
  the commit, and the `tessr init` run again after it, that make them the Desired state, converge it and install the
  commit hook;
  `tessr setup agents` writes the instructions that make agents mint and adopt
  through Tessera; a mapping skill drafts the declarations of an existing documentation set that a detector cannot
  invent, takes every form from `tessr setup detect` and never writes one by hand, and previews its adoption, the human
  accepting the proposal and committing it. When a Global registry is declared, the files
  `setup agents` writes name it and how a name is declared: an agent that reads only those files would
  otherwise meet addresses and declared names that no listed Registry owns, and never learn how a name
  is declared.
- **What `tessr setup agents` writes is under MIT-0**, so an adopter's copy carries no condition of the engine's
  licence (AC-239). The instruction block it writes into a file the adopter owns carries no licence identifier,
  since one there would claim the whole file.

## 3. Why

- Zero changes to the documents is what makes adoption reversible and cheap: uninstalling Tessera
  leaves plain markdown files, so there is no lock-in.
- Deriving states per tree, instead of storing them, is what lets one shared Ledger serve every
  branch: a file lives on branches, the Ledger does not.
- `pending` is required by the shared Ledger: a number minted on a feature branch is in the Ledger
  at once, and without `pending` the default branch would go red whenever anyone minted elsewhere.
- Following only what git proves keeps every id honest: a deletion can be an accident or a
  half-done refactor, and only a human or an agent can say "same document". Auto-retiring would
  break citations of a document that merely moved and was edited.
- In Tessera the human id is already stable: allocated atomically, reused only where the
  Horizon has moved past it (ADR-6.2), never written into the document by adoption, and mapped to its file by the
  Ledger. Everything a machine identity gives (renaming, retitling, moving, refactoring through `relink`) is already
  free; what it would add is freedom to renumber, which Tessera forbids.
- A first Ledger read from a working tree depends on which clone converged first and on what that
  clone held untracked: a scratch file named like an Entry would take a number for good. The files a
  first convergence adopts must be the files every clone sees.
- `init` converging is the one place where that rule had no commit to read: its Desired state is the
  files it has just written, before anything is committed. Measured on 2026-10-28: an `init`
  whose preset the user then discarded had created two empty directories and pushed two Ledger refs,
  one initialised empty against an empty folder (so its existing documents were never adopted at
  creation), the other listed as undeclared by every `tessr status` after it. Deferring convergence to
  after the commit removes both side effects and the exception together.
- **A link destination names a path, and a move changes paths.** RUL-125 ruled that `move` rewrites exact
  links, and RUL-104 asked that a Registry support what `std::move` does for a value. With identical bytes
  as the only proof, a link inside a moving Entry could not be rewritten without unbinding it, so it was listed
  instead; a move that changed its depth (a relative link out of the storage) or its template (a sibling Entry's
  old file name) then left a dead link in the one commit that could keep the move exact, and the links arm C5
  refused that commit (ADR-8.2): no commit could both keep the ids and pass `check`. Masking the destinations
  removes exactly the bytes a move must change and no other: what stays compared is every byte of the text,
  every link's text and title, the headings, the declarations and the positions of the links. The rule stays a
  proof, not a guess: equality of a declared form, computed from one parse that `registry move`, C5 and the masked form
  share, never a measure of similarity.
- **What the mask lets through is a document whose links alone point elsewhere**, and that is the same Entry.
  Every Citation of it names an Address its text still defines; its declared id is in its unmasked heading; a
  reader who opens it reads the same words. A step that deletes an Entry and adds, in the same commit, a file
  identical to it but for its link targets, which a person may mean as a new document, is followed rather than
  read unbound plus unregistered; the person who meant it as a new document mints it, which a copy needs anyway
  to stop declaring the old id. Never following it would leave uncommittable every move that must change a link inside a moving
  Entry, a worse failure on the path every user takes.
- **Supersession lives in the Ledger**, never in the document: a retired Entry's file may be gone, so the
  Ledger is the one place left that can name its successor, and the successor is recorded by the same act that
  retires. A bound document carrying a "superseded" field would be a second, editable notion of retired that
  could disagree with the Ledger; a set adopted with its superseded documents in place, as decision records are
  often kept, has each one retired with `--by`, its file untouched. Supersession was
  prompted by the list of limits of Glitch Cat Club, graph-memory-starter
  (https://github.com/Glitch-Cat-Club/graph-memory-starter, MIT).
- A watcher that mints would fill the permanent Ledger with ids for scratch drafts, editor temp
  files and branches that never merge.
- **The hook's consent is to number new documents.** A file moved and edited in one step is an existing Entry at a
  new path. Adopted, it takes a number for good, its new id holds the file, and `relink` refuses a target another
  Entry holds, so the document keeps two ids, joined at best by `retire --by`. The check refuses that commit anyway
  while the old Entry is unbound, so withholding costs nothing the commit could have kept. A retired Entry's file
  moved byte for byte is a superseded document, and a new active number would serve it as current.
- **A place is judged by descent, then by a recorded title, never by its content alone.** Any edit changes the content,
  so a rule on content would stop ordinary work. What the default branch holds is settled, and an edit of it is the
  author's right. What a branch adds has one witness, the title its number was granted under, and a branch's own commits
  tell a retitle from a second document. The one honest act they cannot tell is a new number whose title changes before
  its first commit, or before its author's squash or amend erases that commit. He answers once, by the relink line. A
  draft's title may change until its validation, which reads it at the grant.
- **`may adopt` is not a refusal**: a refusal would never lift for a number written by hand, which stays above the
  counter after any fetch, and would end every plan of a numbered adoption in a view that is already current.

## 4. Consequences

- **Squash merges** turn a move-then-edit branch into unbound plus unregistered; the remedy is one
  `relink`.
- **History cost**: following moves walks first-parent history per absent locator; cached, and
  shortened by `sync`'s recorded moves.
- **Shallow clones** cannot judge a state that needs history: "cannot judge" (exit 2), never a
  guessed state; `setup detect` proposes no rename in a Registry holding such a row, each file withheld `shallow`.
- **The hook is bypassable** (`--no-verify`); `check` in CI is the gate that cannot be skipped.
- **Network in the hook**: with `adopt_on_commit` in remote mode, an unreachable remote blocks
  commits that add Registry files.
- **A move and an edit under `adopt_on_commit`**: the commit adopts nothing in that Registry, a new file beside the
  move included, until `relink` (or `retire`, or the file restored) leaves no Entry unbound. A retired Entry's file
  moved and edited in one step is no proven move, and the hook adopts it as a new document.
- **A bump lands without new entries** under `adopt_on_commit`: the files it would have adopted are
  adopted by the next commit, once the bump is the Desired state.
- **A line-ending flip is not an edit for a move**: a file moved and flipped from LF to CR LF (or bare
  CR) in one step is followed, as the identity of its cited sections already is (ADR-6.2); two new
  copies equal under that form end the chain, as two exact copies do.
- **A move rewrites links inside its own entries** and its commit passes C5 (RUL-125). The links a move
  leaves listed and unrewritten are in history and in excluded files, neither of which C5 judges.
- **The masked form costs a parse, never a read**: only on a step where a `.md` Entry's blob is deleted and no
  added candidate is its canonical copy, over bytes that step's one batched read already holds, and none for a
  blob with no `](` or `]:`. The walk's version moves to 4, so tracks stored by an older walk are recomputed.
- **The tier is visible in one case**: a step adding a byte-identical copy and a link-rewritten copy follows
  the first, where two masked copies alone end the chain; the canonical copy is the stronger proof, since it
  is equal under both forms.
- **The Claude Code plugin follows Claude Code's plugin format**, which may change between Claude Code
  releases. `tessr setup agents` generates its files, so a format change is a change in one place, and
  an adopter takes it by running the command again.
- **A wrongly retired document** is adopted again under a new id.
- **Should renumbering ever be required** (merging two registries), every Citation needs a scoped
  rewrite, by the same exact-token rewriter migrations use.

## 5. Alternatives rejected

- **Renaming files to carry their ids.** Friction on every existing set, and a dirty working tree.
- **Withholding untracked files from the rename proposal.** It would hide the commonest case, a folder
  nobody has committed yet, to keep one command form; `mv` is the command such a file needs.
- **Withholding one Entry from `move --template`.** The move's commit would leave the Registry under two
  conventions, its `file_name` describing only some files, with nothing on the plan saying which.
- **Stating the contradicted number on the plan line only.** A fact on a plan line is read by the careful
  user alone, and the number it warns about is granted for good once applied.
- **Symlinks or front-matter ids as the mapping.** Git tracks a symlink as a link, Windows handles
  them poorly, a symlink gives one document two paths; front matter edits every file.
- **Tombstoning a vanished file automatically.** Breaks the citations of a document that moved.
- **Similarity matching** to follow a moved and edited file. A guess presented as a fact.
- **Following a move onto a file that the same step replaces.** It would need no line. The walk of moves and the citation
  identity's reading of them would both change, for a branch that one line already lands.
- **Landing each move of a shift alone, `sync` between two.** It works with no new rule, but takes two landings for a
  shift and three for an exchange.
- **`sync` writing the lines of a shift or an exchange.** In a tree that drafts, `sync` writes nothing, so the branch
  could not commit before its validation.
- **Staying silent on a shift whose first name holds another text,** since a page rewritten in place, its old text
  put over a second page, gives the same tree. The second Entry loses its document in both stories, and `check` passed.
- **`git merge` for every file at a path that the Ledger once recorded.** A name is free once its document has left it.
  A new page written there on a branch that lacks the default branch's last commit would be refused.
- **Reading in git's commits which document a number names.** A commit says what stood at a path. After an exchange with
  no line, or a page put at a name that another left, the path holds another Entry's document. Each history of that kind
  needed a rule of its own, and a longer one always came. The Ledger records whose each document is.
- **A number on a relink line,** the times the Ledger had recorded that relink. It tells an old line from a new one with
  no question, but nobody who edits the file by hand can know what to write, a line typed without it was dropped, and
  each older build refused the longer line. The document at the path says the same.
- **A relink line that is old as soon as the Ledger has recorded it.** A third exchange of the same two files needs the
  line that the first one wrote, and its author could write none that counts.
- **Giving an exchange its two relinks alone.** Two titles exchanged in place, the bodies rewritten since, leave the
  same files, and the line would then move two numbers that were right.
- **A line that says a number is right where it stands,** in place of new titles. Its bytes would be those of the line
  that brought the document there once, which a branch may still hold.
- **Putting names back with `git checkout`.** It takes the default branch's files whole, and drops the edits that are
  not staged.
- **Accepting the relink on a branch that is behind.** The branch passes, and git's own merge then puts one document's
  text at the other's name.
- **Refusing a file that has another Entry's title.** Two headings exchanged, a page begun as a copy, and a new page
  under a retired one's title are honest work.
- **Following each document wherever its text stands.** A template filled in and copied again would lead its number to
  the blank copy.
- **The hook relinking the one candidate beside the one unbound Entry.** A guess written to the Ledger, where
  `check`'s `next:` only proposes it to the person who knows.
- **The hook adopting, and the two ids joined by `retire --by`.** Every Citation of the old id then reads retired,
  and the document's first number is gone for good.
- **Reading a consent from a configuration of another schema** during a bump. A file this tool does not
  validate grants nothing, and the staged configuration, the one it can read, is the branch's own.
- **Byte-exact moves only.** A move and a line-ending flip in one step (an editor's save, a contributor
  without autocrlf) read unbound plus unregistered, a difference no reader of the text can see, which
  the identity of cited sections already stopped counting (ADR-6.2).
- **Listing the links of a moving Entry, never rewriting them** (the first build of RUL-125). It keeps
  identical bytes as the only proof and makes every move that changes a moving Entry's link uncommittable: the
  move's own commit is refused by C5, and a second commit that fixes the link cannot precede it.
- **Moving in one commit and rewriting in the next.** The first commit holds the dead links and is refused by
  C5; a C5 exemption for a relocation would let a commit ship dead links the tool itself made.
- **Recording the move in the Ledger when the move writes.** A working tree's change would write the shared Ledger
  before it is reviewed or merged, against moves staying derived on a feature branch.
- **The masked form as the only form, line-ending equality its special case.** It would end the chain on a
  step adding a byte-identical copy and a link-rewritten one, and it would parse every candidate of every step
  that reads blobs, where the tier parses only when the canonical form found nothing.
- **Masking more than destinations** (link text, titles, autolinks, raw HTML attributes). `registry move` rewrites none
  of them, so the mask would admit edits no move makes: similarity by another name.
- **A separate machine identity** (as some tools keep beside a presented id). A second namespace
  that citations either carry or translate on every read.
- **The first adoption from the converging clone's working tree** (the behaviour before RUL-109). Two
  clones could write different first ledgers, and the projection of a declaration could disagree with
  the Ledger written after it.
- **Adopting from the working tree only when the Desired state came from it** (`init`'s convergence),
  the default branch's commit otherwise. Two rules for one act, and the working-tree one keeps every
  hazard RUL-109 removed for the clone that runs `init`: untracked scratch files numbered for good, and
  ledgers pushed for a configuration nobody has reviewed.
- **`init` initialising every Ledger empty** (adopting nothing). The Ledger would exist before the
  declaration lands, so a folder's existing numbered files would never be adopted at creation, the
  defect measured on 2026-10-28 exactly, and the side effects on the remote would remain.
- **`init` adopting from `HEAD`.** `HEAD` holds no `.tessera/` at `init`, so the Ledger would be
  initialised under a configuration no commit states, and in remote mode `HEAD` need not be the default
  branch's commit at all.
- **`init` reporting the folders its preset does not declare** (the behaviour before RUL-111). A
  folder `init` recognised but left out of the draft was declared by nobody: measured on 2026-10-28,
  `docs/decisions` reported and never declared, so its documents stayed outside every Registry until
  the user noticed the report.
- **Drafting a second Registry of one kind under a derived prefix** (`ADR2` for a second `adr`
  folder). The prefix is the part of every Citation a team writes by hand; choosing it is the
  declaration's one decision `init` must not make for them.
- **A "superseded by" field declared in the document.** A bound Entry would be both current and superseded,
  and a field is text that can disagree with the Ledger's state.
- **A successor that never changes.** A wrong successor could then be fixed only by retiring the live document it
  named, `--by` the right one, which retires a document nobody meant to retire. A reader who followed the chain once
  meets the correction at the next read, and the Ledger's history says what it was before.
- **A relink written to the Ledger at once.** See the relink bullet of section 2: it reddens every clone's default
  branch while its branch is open, and keeps an abandoned branch's locator for good.
- **An `unretire` verb that gives an ended number to another holder.** A retired id would stop meaning one
  document. `tessr ledger restore` returns an ending to its same holder only (RUL-180, ADR-34.2.3), so a restored id
  cites what it always cited.
- **Comparing a place with the text its number was granted for.** Every edit would be a finding.
- **Refusing a second document only in a clone that did not grant the number.** CI is never that clone, and a clone with
  no hook would land the document.
- **A line in the tree for each grant**, saying which document it was given to. No honest act would be asked anything,
  but every grant of every repository would write one. The relink line does the same work, for the one author who needs
  it.
- **Refusing a landed document that keeps none of its lines under a new title.** It would catch a rebase that keeps the
  second author's side, and refuse a page rewritten whole, which is ordinary work.
- **Judging what landed, and only telling the rest.** Two branches that each write one number are the most ordinary case
  of all, and it would pass.

## 6. Acceptance criteria

- AC-20 — Init
- AC-21 — Agents
- AC-22 — Adoption in place
- AC-23 — Zero-change adoption
- AC-24 — Recorded, never recomputed
- AC-25 — Adoption refusals
- AC-26 — State matrix
- AC-27 — No inference
- AC-28 — Relink
- AC-29 — Retire
- AC-210 — Supersession recorded on retire, and corrected by a later retire --by
- AC-211 — Supersession followed by every read
- AC-30 — Commit gate
- AC-37 — Validators never write
- AC-38 — Mapping skill
- AC-45 — Detect
- AC-46 — Detect proposes both forms
- AC-140 — The first Ledger is read from the default branch
- AC-172 — Discovered registries are drafted with links unjudged
- AC-174 — Adopting under a number the name contradicts is refused
- AC-draft-38e81b-3 — An adoption never gives another number to a document that bears one, and says so once for a folder
- AC-200 — A move with a line-ending flip is followed
- AC-212 — A move that rewrites its entries' links keeps every id
- AC-213 — Detect's rename lines run as printed and withhold what could be false
- AC-239 — Every licence copy is the licence it names
- AC-305 — tessr retire fetches the default branch first and refuses a bare retire of an entry it binds unless given --force, and no next line offers a bare retire of an entry the default branch binds
- AC-338 — A first adoption records each number its folder's history removed, and a Citation of one outside history is refused as removed
- AC-351 — On a repository shaped as a real documentation repository, the next lines from tessr init adopt its decision records and design notes in place, with no document modified
- AC-355 — A history read never gives one number two documents: a number held again after a gap by another document is refused, and the same document restored is adopted
- AC-386 — setup converge --plan on a registry with no ledger lists each removed number its creation records
- AC-465 — A Registry shares its folder, the root included: its candidates are exactly the files its file-name template names, and init adopts the records at the root where they stand
- AC-512 — A history read reports at once every number given to two documents, with the Horizon that clears them all, and setup declare refuses with them before it writes
- AC-513 — A number declared reused is adopted for the document that states it last, its earlier history unread, and an entry that waives nothing is refused
- AC-619 — A path belongs to the innermost Registry whose storage holds it, whatever the order of the keys
- AC-648 — A number never passes to a second document that takes its place in a file or a table: check refuses it, whichever lands first
- AC-649 — A document that keeps its number under a changed title is told in one notice, and its author answers once where his squash or his amend erased the first title
- AC-650 — An adoption records the title of each document it numbers, which every build of schema 15 reads
