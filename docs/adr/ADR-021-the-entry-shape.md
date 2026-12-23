# ADR-21 — The Entry shape

## 1. Context

A Registry already declares how its entries are named (the Registry form) and how their insides are
addressed (the Document form or the Row form, ADR-4, ADR-9). It does not declare what an Entry must
**hold**. A Temporary registry of tasks is written to a convention (a `**Done when:**` line in every
row, an optional `**After:**` line naming other tasks), this repository's rulings to another (a bold label
opening each field, the date, the quoted field, the decision and what it informs, in each of 114 rows,
measured on 2026-10-28), and its 20 decision records to a third (the same six numbered sections, in the same
order, in every one); nothing but a reviewer's attention holds any of them. A Registry's form must be able to
state how the Registry is written (RUL-115).

Three parts of that contract were already specified and not built, each with its own key and its own
codes: required row fields and two caps for temporary heading rows, and the Cite-from policy that
generalises rooting (RUL-113). They are one subject, the written contract of a Registry's entries, and
three mechanisms for it would be three things to configure, roll out and gate.

A cap must also bound an Entry that already exists. A Registry grows inside its old entries as much as by new
ones, and this repository's decision records and criteria grew most where no Entry was added. A cap in lines counts a
paragraph written on one line as one line, so it bounds nothing in a repository that writes a paragraph to a line,
and a cap enforced on new entries alone never judges the old entries it is most needed on.

A cap on a section serves the agent that reads one section at a time. Counted with all that stands under it, a long
section stays over its cap however well headings divide it.

The contract must reach the agent before the write (RUL-115): a plugin, mod or tool that, once installed,
keeps an agent from writing a document the wrong way, or a Citation that rots. A rule that only `check` applies
reaches the agent after the bytes are written; the same rule applied before the write refuses them.

## 2. Decision

- **A Registry may declare an Entry shape**, `[registries.<key>.shape]` (schema 7), the third
  declaration beside the Registry form and the document or Row form. It holds what an Entry must
  contain and where the Registry may be cited from, and nothing else; absent, nothing is required of an
  Entry and the cite-from default applies. A shape reads the Entry through its Registry's form: a
  directory Registry's Entry is its document, rooted at its title; a File registry's heading row is the
  row, rooted at its heading; a table row is one node, so a shape on a Registry of table rows may hold
  only `cited_from`, `max_entries`, `max_bytes` and `enforce`.
- **Sections** (`[[registries.<key>.shape.sections]]`): the direct child headings of the Entry's root,
  each declared by `title` (the heading's text, its label syntax removed when the form labels it), by
  `label` (a label the Document form's heading rules read), or by both. A declared section is
  `required` unless `required = false`. Declared sections appear at most once each, in the declared
  order; a required one is present and holds a non-blank line below its heading; `headings = "closed"`
  makes every direct child heading a declared section, `"open"` (the default) lets undeclared headings
  stand anywhere. This rule judges no heading below a section.
- **Fields** (`[[registries.<key>.shape.fields]]`): labelled lines `**<Name>:** <value>` at the start of
  a line of the Entry's **lead**, its direct body before its first child heading. A declared field is
  `required` unless `required = false`, and appears at most once. Its value is the rest of the line and
  the lines that continue its paragraph, up to the first blank line, line that starts another block,
  field-shaped line (a `**<Name>:**` line of the name grammar, declared or not) or the lead's end; each
  line trimmed, joined with one space, one final full stop dropped. An empty rest makes the value the
  block that follows, up to the next field-shaped line, the first child heading or the Entry's end.
  Every reader of a value (`check`, `setup detect`, `--propose`) reads it by this rule. Its `value` kind:
  - `text` (the default): not empty;
  - `date`: `YYYY-MM-DD`, a real calendar date;
  - `granted`: the Entry's grant day as its Ledger records it (ADR-2), which replaces the special
    `Minted` field;
  - `enum`: exactly one of the declared `values`;
  - `addresses`: one or more addresses separated by `, ` and nothing else.
  A field's **Address type**, `cites` (a list of Registry keys), on `text` and `addresses`: every Citation
  in the value is an Address of one of those registries. A Citation in a field is still a Citation: C4
  judges whether it resolves; the shape judges only its Registry.
  - **A field takes two more keys, `default` and `inherit`.**
    - **`default`**, on an `enum` field declared `required = false`: one of its `values`. An Entry that writes no
      line of the field holds that value, for every reader of a value. `mint` writes no line for it.
    - **`inherit = true`**, on any field: the line may also open the lead of any heading section of the Entry, the
      text from the line after that heading to its first child heading. A node holds the line at most once. A
      node's value is that of its nearest enclosing node that writes the line, the Entry last, then the `default`.
      `required` still asks for the line in the Entry's own lead, and a line in a list item is still no field.
    - **C6 judges each written line** by the field's kind, wherever it stands, and refuses it twice in one node.
    - **One reader of a value.** `check`, `setup detect`, `--propose` and `tessr find` (ADR-36)
      read every node's value through it, the two keys included, so a query and the gate cannot disagree on what a
      node holds.
    - **`setup detect` proposes neither key**: each is a policy, which the documents cannot show.
    - **Each is refused `E-CONFIG-SCHEMA` where it cannot hold**: a `default` on a required field, on another
      kind or outside `values`. The keys enter the schema as ADR-1.2 has a key added.
    - **What breaks without them.** A status that differs by section has no declared home and stays prose, which
      no read can list. A rule such as "built unless marked" stays a sentence, and a query for the unmarked value
      finds only the nodes that write it.
- **Caps** count a range from a heading to the last non-blank line of the range: `max_lines` its lines, and
  `max_bytes` its bytes, the UTF-8 bytes of each line without its line ending plus one byte for each line break
  between two of its lines. A line ending of `\r\n` and one of `\n` count alike, so a working tree that checks a
  file out with two-byte line endings and the commit that stores one give one verdict.
  - **On the shape**, `max_lines` and `max_bytes` bound the Entry, and `max_sections` bounds how many direct child
    headings the Entry's root holds. **On a declared section**, `max_lines` and `max_bytes` bound every direct child
    heading the declaration reads as that section, a second heading of its title or label included, with all that
    stands under it.
  - **`section_max_bytes` bounds each heading's own text**, at every depth, and beside a declared section's
    `max_bytes` (RUL-215): from the heading's first line to the last non-blank line
    before the next heading of any level.
    - The Entry's title is one of the headings. With no title heading, the opening text, from the document's first line
      to its first heading, is bounded too.
    - Every line of the Entry counts, code, comments and declared fields included. An Entry starts at its title, so no
      cap counts what stands above it.
  - **A table row** is one node with no heading below it, so a Registry of table rows takes `max_bytes` alone of the
    caps, the bytes of the row's line.
  - **`max_entries`**, on a Temporary registry only, bounds the entries present in a tree, and `mint` refuses before
    allocating when the working tree already holds that many. A durable Registry never removes an Entry, so a cap
    on its count would one day refuse every mint. `mint` reads no other cap.
- **Cite-from belongs to the shape**: `shape.cited_from`, the places this Registry's entries may be
  cited from (declared Registry keys and `"unregistered"`), its own entries always admitted. Absent, a
  durable Registry may be cited from anywhere and a temporary one from the entries of every Temporary
  registry: rooting exactly (ADR-16). It is judged by C4, as one verdict of the Citation (`E-CITE-FROM`);
  the citations of history are never judged by it (ADR-7).
- **One arm, one finding family.** `check`'s arm C6 judges every Entry of every Registry declaring a
  shape: `E-SHAPE-SECTION`, `E-SHAPE-FIELD`, `E-SHAPE-LINES`, `E-SHAPE-BYTES` (an Entry, a section or an own text
  over its byte cap), `E-SHAPE-SECTIONS` (more direct child sections than `max_sections`), `E-SHAPE-COUNT`, each located, each
  naming the rule, what was expected and what was found. Like an unregistered candidate, a shape finding is
  refused in a staged tree and a commit and allowed in the working tree, so a draft is never red; the
  shape is read with the configuration C2–C4 use, so a commit that declares or tightens a shape is judged
  by the one it replaces, and the shape lands in its own commit before the entries it governs.
- **`mint` writes the skeleton**: after the heading it writes, in the declared order, one line per
  required field (a `granted` field filled, every other value empty) and one heading per required
  section, rendered through the form (a labelled section through the first heading label rule whose
  shape admits its label). An unfilled skeleton is red at the commit that would add it, so the author
  owes the content at that commit, not later.
- **A staged rollout**: `shape.enforce = "all"` (the default) or `"new"`. Under `"new"`, the baseline B is the commit
  before the one that set it: the first parent of the oldest commit of the unbroken first-parent run, ending at the
  Desired state's commit, whose configuration declares `enforce = "new"` for the Registry (a root commit that declares
  the Registry is its adoption, below). A Judged tree that adds a shape under `"new"`, read from the tree as a
  tightening (ADR-8.2), has an empty run, and B is the Desired state's commit. **An adoption sets what is old**: when
  the run starts at the Registry's adoption commit A_K (ADR-6.2), the commit that declares the Registry and sets `"new"`
  together, B is A_K itself, so every Entry the first adoption adopts in place is grandfathered, a fresh snapshot's root
  commit included, where no earlier commit exists. A_K is derived, never stored, and a Judged tree that does not contain
  it, the declaring tree before it lands, stands for it (ADR-6.2), so the declaring commit and the default branch once
  it lands grandfather the same entries. `check --json`'s `"baselines"` names B by its 40-hex id, and `"tree"` where the
  Judged tree stands for A_K, as for any tree that is its own baseline (UG-14.3). The cost: an Entry added in the
  adoption commit itself is old too, since the adoption is the moment that decides what was there. A shape's findings
  are an Entry's, never debt (ADR-7.2): debt holds what old text cites, grandfathering what old entries are, and an
  adoption's remaining findings are the citations and links debt classifies. So the branch that declares it and the
  default branch once it lands grandfather the same entries, and a shape that existing entries break lands in one commit
  (from a usage audit of UG-14.1). **What breaks if this is wrong:** with B the commit that set it, a tree that newly
  declares `"new"` has no B and judges every Entry, so the rollout takes two commits, the shape first; and an Entry
  added in the commit that set it is grandfathered, never judged by the shape that commit declared. This repository's
  one such commit, made on 2026-10-29 for its registry of tasks, touched the configuration alone, so its grandfathered
  entries are the same under either B. A Citation of the Registry whose line `git blame` attributes to B or an ancestor
  of B is grandfathered from `cited_from`. Which entries are grandfathered is the next item's. B is a function of the
  default branch's history, so every clone at one coordinate grandfathers the same entries. `tessr status` prints one
  `notice[shape]` per Registry under `"new"`, with the count of grandfathered entries and citations the shape would
  refuse at the default branch's commit, an Entry that passes only because its text is unchanged included, until
  `enforce = "all"` lands: a staged rollout is a debt the state verb shows, never a silence (ADR-1).
- **What is old under `"new"`** (schema 15, ADR-1.2; RUL-draft-26e73e-4). Three sentences, asked in this order:
  1. **What stood in the Registry in B's tree is never refused while it is unchanged**, whatever its number or place
     today: no rule of the shape on an Entry, a cap included, refuses it.
  2. **An Entry is old when B held it**: a document there states its number, holds a text the Ledger recorded for it, or
     stands at a place the Ledger recorded for it. It is **grandfathered**: C6 judges it by its caps alone, under
     the ratchet below, and by no section, field or heading rule.
  3. **Everything else is new** and meets the whole shape.

  How each is read:
  - **Unchanged** compares a whole document, or a whole row, with each one that B's tree held in the Registry's storage,
    an Entry's or not: byte for byte, apart from line endings and what is blank at its end. It covers a draft too, and a
    second copy. It reads two trees and no Ledger, so no state of a Ledger makes the shape refuse such a text.
  - **The storage is the one that B's configuration declares.** A locator is read relative to it, so a Registry whose
    storage moved since B keeps its old entries.
  - **An old Entry has one document in B's tree**, the first found below. Its size there, its sections there and its own
    texts there are that document's, for every cap below.
    1. **The one that states its number**, in its file name or its row, when it is the only one to state it.
    2. **The one its own records give it**, the oldest record first, its grant: for each, the document that holds the
       text recorded, else the one at the place recorded.
  - **A record never takes room away**, except across a reset. No other Entry's record is asked, and a later one of its
    own never changes the document found: it can only give one to an Entry that had none.
  - **A document holds a recorded text** when its blob is the recorded one, whichever its line endings. Here blank lines
    at its end count. A row's blob leaves out its last line break. Of several, the one at the recorded place answers,
    else the first in path or row order.
  - **How the Ledger's commits are ordered**: by the length of the longest path from a commit with no parent, then by
    commit id. Each parent of a reset is read, and their order is not. A commit that is no Ledger commit records
    nothing, and its parents are still read. A reset that joins two Ledgers may so put a new record first.
  - **No date and no rename is read.** The rule asks nothing of the Default branch's history but B, so a full clone, a
    shallow one and a rewritten branch give one answer.
  - **A draft is judged as the Entry its grant would make**, a drafted adoption (ADR-34.2.9) included: by the number it
    states, by its text, then by its place. So a branch gives before the validation the verdict it gives after it,
    unless another clone has granted its file with another text, or a file name of B's tree states its number.
  - **The Ledger's older commits are read only for an Entry the whole shape refuses**, whose text B's tree does not hold
    and whose number it does not state.
  - **Who is old depends on B, the Desired state's commit, the Ledger and the Judged tree**, never on the steps
    between: with one Ledger, a branch and the default branch it lands on, however it lands, hold the same old entries.
  - **What it does not see.** Each is refused as new text is, and only once it is edited:
    - An Entry whose own text states the new number it was given, in its heading or its row.
    - A document that stood in B's tree with no number, moved or renamed, and edited before its number was granted. What
      is adopted in a draft is granted its number at the validation.
    - An Entry whose file states no number, when B's tree holds none of its recorded texts and no document at its
      recorded places. It was moved and edited before B, and the Ledger has not recorded that move, or its Ledger was
      begun again or lost those records (ADR-2.4).
    - An Entry whose file states no number, where `check` has no Ledger and reads the files alone (ADR-8.2).
  - **The way out**: put the text back as B held it, and it passes, or fit it to the shape. A row whose id
    changed holds the new one in its text, so it has no text to put back. The document put back may be
    edited as an old Entry once the Ledger has recorded that text: have its number granted, or land a move of its file
    without the edit and run `tessr sync`. Or move B (section 4).
  - **What takes another document's room**, and passes within that document's size:
    - a new text written over an old file, or a document adopted at the name of an old one;
    - a new Entry moved to the name of an old document, once `tessr sync` has recorded the move, and refused until then;
    - a text adopted from a copy of an old one, then edited;
    - an Entry whose number one file name of B's tree states for another document;
    - an Entry edited before B, when another document stood at a place recorded for it, or a copy of its recorded text
      stood anywhere: its room may then be smaller than its own size in B's tree;
    - an Entry not found in B's tree, relinked after B to another old document, once the Ledger has recorded it.
- **The ratchet: under `"new"`, an old Entry may shrink and never grow** (schema 15, ADR-1.2). Each cap but
  `section_max_bytes`, whose rule is below, judges a grandfathered Entry against the larger of the cap and what that
  Entry measured in B's tree, and each declared section of it against the larger of the section's cap and what the same
  section measured there. So under those caps the Entry may stay as large as it was in B's tree, and shrink by any
  count, and a tree in which it is larger is refused, the finding naming the cap, the size in B's tree and the size
  found. When the size in B's tree is not above the cap, the cap alone is the bound, and the finding is the plain cap's,
  naming no size in B's tree.
  - **The bound is the size in B's tree**, never the smallest size since: an Entry shortened and grown back to that
    size passes. B is a function of the default branch's history (above), so every clone at one coordinate judges
    against the same sizes, and an Entry's size in B's tree is read once, from the blob that holds it, and kept in
    the Derived index by that blob.
  - **A declared section is followed by its label, else its title**, as the shape reads sections, the k-th section of
    one label or title matched to the k-th in B's tree. A section that B's tree does not hold under that label or title
    is new and takes the plain cap.
  - **Under `section_max_bytes`, an old text over the cap passes only while it is unchanged**
    (RUL-215). Once changed, it must meet the cap as new text does.
    - **Unchanged**: the lines under its heading are, byte for byte apart from line endings, the lines under one heading
      of the Entry's document in B's tree, whatever that heading's title, level and place. An opening text is compared
      from its first line. The heading may change while its lines, a Setext underline included, hold at most 300 bytes.
      A longer one must be unchanged too.
    - **Each text of that document, over the cap or not, excuses one text over the cap** that is the same.
      Those under the same heading, level included, are excused first, then the others, each group in document order.
      What is left is refused.
  - **What is new takes the plain caps**, a draft (ADR-34.2.11) of a new Entry included. In the tree that stands for a
    Registry's adoption commit, every Entry is old and B's tree is that tree, so its sizes there are its sizes now.
  - **Under `"all"` there is no ratchet**: every Entry is judged by the plain caps.
  - **A shape that declares no cap pays nothing for the caps.** It reads no size in B's tree, counts no byte and starts
    no more git processes than before the byte caps existed (AC-595). Its verdicts are the same too, but for who is old.
- **`setup detect` proposes a shape** from the entries already there, as a diff to review: a field or section
  present in every Entry is proposed `required`, one present in at least two optional; a value kind is
  the narrowest that every observed value fits (`date`, then `addresses`, then `text`), and `cites` is
  proposed when every Citation in the values belongs to one Registry; sections in the order every Entry agrees on; and
  `headings = "closed"` when no Entry holds an undeclared heading. It never proposes a cap, `enum`,
  `granted` or `cited_from`, which are policies, not observations; it prints the observed maximum in lines,
  bytes and sections, and the largest own text of a heading.
  When the proposal would refuse an existing Entry, it proposes `enforce = "new"` with the count; a
  declared shape is never changed, only reported against. Shape
  detection reads a File registry's declared rows and does not propose row forms, which stay deferred
  (ADR-9).
- **The judging seam is core**: `tessr check --propose <path>` reads the proposed bytes of one file from
  standard input and judges the working tree with that file replaced (or added, when the disk does not
  hold it) under the staged tree's policy, scoped as `--changed` scopes, writing nothing. Its findings
  are exactly those `check --tree staged --changed` would give once those bytes were written and staged,
  except that under `policy.adopt_on_commit = true` an unregistered candidate is not refused, since the
  commit would adopt it. It is the language server's buffer overlay (UGD-5) opened to the CLI, with the commit's
  policy instead of the draft's.
- **The write-time gate, named only** (the agentic layer). An agent plugin's hook, before an edit lands,
  computes the file the edit would produce and runs `check --propose` on it; a refusal blocks the edit
  and hands the agent the findings and their `next:` lines. The same shape and Citation rules then refuse
  rot before it is written, with no rule of its own. Which edits it intercepts, how it composes an edit
  into a file, and what it does when the engine cannot judge are the agentic layer's to specify.

## 3. Why

- **One subject, one declaration.** The shape and the Cite-from policy answer one question, "what may an
  Entry of this Registry look like, and who may lean on it?", and share one rollout, one seam and one
  place an agent reads. Row fields and caps on `rows`, and `cited_from` beside them, would have been two
  mechanisms with two migrations; folded, the rows table keeps the Row form only.
- **Declared, never inferred at runtime** (ADR-4): `setup detect` proposes, a human commits, and only the
  declared shape judges; one oddly written Entry never changes what another must hold.
- **A value is the paragraph its label opens**, because that is how its author and every markdown
  renderer read it. Measured on 2026-10-29, 6 of this repository's 121 rulings wrap `Informs` onto
  following lines, and 7 of their citations stood outside a value read as one line: an Address type that
  any line break escapes judges nothing an author cannot dodge by reflowing. A one-token kind (`date`,
  `granted`, `enum`) gains no wrapped form; continued, it holds a space and is refused, which is the
  finding a line of prose under a date deserves. A field-shaped line ends the value whether or not it is
  declared, so declaring a field never shrinks the one above it.
- **Lines, not regular expressions.** A shape names sections, fields and a handful of value kinds, read
  by Tessera's own parser: every rule is deterministic on every runtime and explains its own finding,
  where a free pattern per field would explain nothing and vary with each regular-expression engine.
- **Own text names the text to divide**: the finding stands at the heading whose text is too long. At a cap of 8 000
  bytes, 52 of the 461 headings of this repository's decision records are over it on 2026-12-22.
- **An old text is unchanged or it is not.** Every way to match a changed text to its old one fails somewhere (section
  5). The price: up to 2026-12-22, 200 changes to a decision record on the default branch touched a text over 8 000
  bytes. A limit on size would refuse 168 of them too, since they added bytes.
- **300 bytes for a heading** is above the longest of this repository's, 262 bytes on 2026-12-22.
- **Bytes, beside lines.** A count of bytes is exact at a coordinate and the same on every machine, a rewrap leaves
  it unchanged, and it is the unit an agent's context is budgeted in. A person does not count bytes, so every
  finding prints the count. A count in words would need a rule for a word that is the same on every runtime, and a
  split on white space counts a paragraph of Japanese as one word.
- **The ratchet bounds what exists without rewriting it.** Adoption in place never edits a document to fit the tool
  (ADR-5), so an old Entry over a cap stays as it is. Grandfathered whole, it grew with no bound; under the ratchet
  it keeps its size, for one size read per old Entry in B's tree. The bound is the size in B's tree, a tree every
  clone holds, where the smallest size since B would be a walk of the history for every Entry.
- **What did not change is asked first, and of the two trees alone.** The harm of a staged rollout is a refusal of a
  document nobody edited. Every way to find an Entry again in B's tree fails somewhere, a move or a renumbering at a
  time, and equal bytes need none of them.
- **The number, then the grant, then the texts of the moves.** Each is a fact written once, so no clone reads it another
  way. A guess from likeness, or from the moves since, would give a branch and the default branch two answers. A text
  names its document wherever it stands. A place names whatever stands there, so it is asked after the text.
- **The oldest record first, and no other Entry's.** The Ledger does not say which records came after B. Read first, one
  that did would change an old Entry's limit. A record of another Entry would take the room of a draft that waits.
- **Allowed while drafting, refused at commit**, as an unregistered candidate is: an agent or a person
  writing an Entry passes through states that break its shape, and only the committed state must hold it.
- **The staged rollout is how a shape lands on a corpus that violates it**: adoption in place (ADR-5)
  never edits a document to fit the tool, so a shape declared over 114 existing rulings must not red the
  first commit after it, and the old entries must not be forgotten either. Grandfathering reads the
  baseline's tree, and citations blame, a fact `check` already derives. A Citation is
  grandfathered only when the Registry declares `cited_from` too: a Registry that declares
  `enforce = "new"` and no `cited_from` pays no blame, and a Temporary registry's default policy,
  rooting, is never grandfathered.
- **`check --propose` is the language server's buffer overlay opened to the command line**, with the
  commit's policy in place of the draft's, so a tool about to write a file can ask whether the commit
  would take it; the write-time gate of an agent plugin is its first user (section 2).
- **The two examples UGD-14 starts from** were read from this repository on 2026-10-29: the Rulings
  registry's 122 rows, each holding its four fields once, `Date` always a date followed by a full stop,
  the quoted field always a block, no row holding a child heading, the longest row 48 lines, and the
  citations in `Informs` spanning four registries, so `setup detect` proposes no `cites` (the four are the
  owner's choice); the 49 rows of a Temporary registry of tasks, every one with `Done when`, 23 with `After`,
  22 of them a bare list of addresses and one with a clause after it, so its kind is `text`, no child
  heading, the longest row 14 lines.
- **What ubCode's schema rules taught** (read 2026-10-28 from
  `https://sphinx-needs.readthedocs.io/en/latest/schema/index.html`, the schema ubCode validates, and
  ubCode's `https://ubcode.useblocks.com/reference/config/needs.html` and
  `https://ubcode.useblocks.com/configuration/linting.html`; documented, not measured: ubCode's schema
  validation was not run). Taken: per-field value constraints (`enum`, a `date` format, `const`
  becomes a one-value `enum`), required fields, a link's target-type restriction (`target_types`, here
  `cites`), allowlists (`needs.statuses`, here `enum`), one declaration per kind of item (`needs.types`,
  here one shape per Registry), and the closed-object rule (`unevaluatedProperties: false`, here
  `headings = "closed"`). Left out: severities (`violation`, `warning`, `info`), since `check` is binary
  (ADR-1) and a staged rollout plus a notice does what a warning would; `select` filters, since a
  Registry is already the kind an Entry belongs to; network rules over linked items (`validate.network`,
  `network_back`, `contains` with `minContains`, chains to depth 4), since typed relations wait for evidence
  that they are needed; JSON Schema as the authoring language and free `pattern`s, for the reason above;
  numeric and array keywords, since a field is a line of prose. ubCode documents no rule on sections,
  heading structure or length; sections, closed headings and line caps are Tessera's own, because a
  document's structure, not an object's fields, is what a markdown Registry holds.

## 4. Consequences

- **A shape tightened under `enforce = "new"` keeps its baseline**: every Entry added since B is judged
  by the tightened shape, so the next full `check` after the tightening lands reds those that do not fit;
  fix them in the commit that follows, or tighten with the fixes ready.
- **A field label is bold markdown**: a renderer shows `**Done when:**` as the team wrote it, and a field
  written in another syntax (a table, a front-matter key) is not a field.
- **The lead holds the fields**: a field written under a section heading counts only when the field is declared
  `inherit` (section 2), so an Entry whose convention puts metadata at its end declares no field for it.
- **An old Entry over its `max_bytes` takes no new byte.** An author who must add a true sentence to it moves as much
  out first, in the same commit or an earlier one. A repository that declared a cap under `"new"` before schema 15
  meets the ratchet at the bump (ADR-1.2), at each old Entry that grew past both its cap and its size in B's tree.
- **A renumbered Entry is edited under the whole shape.** In a heading-row or table-row Registry, or where the title
  states the number, the renumbering itself changes the text. A repository that renumbers old entries sets
  `enforce = "new"` after it, or moves B.
- **B moves in two commits of the default branch**: the first removes the Registry's shape, the second declares it again
  under `"new"`. Neither is refused for a shape, since no shape judges the first. Every Entry that stands at the first is
  then old, one that broke the shape included. Removing the key `enforce` alone would put the first commit under `"all"`,
  and a full `check` of it refuses each old Entry that breaks the shape.
- **`max_bytes` and `max_lines` count the headings a division adds.** An old Entry already at its limit loses as much
  elsewhere.
- **`max_sections` and `headings = "closed"` can refuse a division** whose headings stand directly under the title.
- **The `next:` of an own text over the cap says to shorten it**, its one action (ADR-26.2.24.7).
  `tessr explain E-SHAPE-BYTES` names dividing first, which loses no text, then raising the cap, the way out when a
  title or a required line alone is longer than it.
- **A required line longer than the cap is an exception to ADR-26.2.24.2.** The `next:` says to shorten the text, and
  shortening cannot be enough there, since the line must stay.
- **An old text over `section_max_bytes` is brought within the cap in one commit.** A commit that corrects a word, or
  shortens or divides the text part of the way, is refused.
- **A declared section's caps follow its label or title.** Retitled to one that no declaration reads, a section
  leaves them behind.
- **A command's rewrite changes a text too.** An old text over `section_max_bytes` is refused once `tessr registry
  move`, `tessr registry migrate` or `tessr fix` rewrites a link or a Citation in it.
- **`--propose` judges one file per call**; an edit that rewrites two files is two calls, and a
  finding caused only by their combination is caught by the commit hook, not before the write.
- **A policy that names a Registry follows its key**: renaming a Registry's key rewrites every `cites`
  and `cited_from` naming it, in the same commit.
- **Under `enforce = "new"`, `cited_from` blames the citations of that Registry**, a cost paid only by
  the registries that declare both.

## 5. Alternatives rejected

- **Row fields and caps on the Row form** (RUL-113's first specification). Two mechanisms for one
  contract, and nothing for directory registries.
- **A shape on the Document form's table.** A default form has no table to hold it, and `cited_from`
  is not a form; one `shape` table serves both storage kinds.
- **A JSON Schema per Registry**, ubCode's and Sphinx-Needs' authoring language. It describes objects,
  not prose, and every team would write a second language to say "this section exists".
- **Warnings for shape findings.** Every warning becomes noise or an unread red; the staged rollout's
  notice is the honest form.
- **Grandfathering by grant date.** A day cannot order an Entry against the commit that landed the
  shape; a tree can.
- **Old by its number at the place its Ledger row records today.** The place moves after B, so an untouched document was
  refused once another stood at its new place in B's tree, and a new one passed as old where an old one had stood.
- **A date recorded with each place**, the commit of the default branch that its writer had read. It tells what the writer
  had read, never when it wrote, and a Ledger begun by an older build holds none. A later record could still
  turn a right answer wrong.
- **The newest record first.** A later record could change an old Entry's limit, or make it new.
- **The place of the grant alone.** It kept every new Entry new, and refused many edits of old documents that had been
  moved, then edited, before B.
- **A place kept for the first Entry recorded there.** A new document adopted at an old name was new, and an adoption in
  one clone could turn a draft of another from old to new.
- **The Ledger's head written in the configuration with the shape.** It misses each move recorded after B that was made
  before it, and its author must write it again each time B moves.
- **An old Entry followed from B, step by step, to the tree judged.** A branch and the default branch take different
  steps, so a restore, a relink or a squash gave them two verdicts.
- **A drafted adoption judged as new.** The branch would give another verdict than its landing.
- **Debt for the old entries over a cap**, as for citations. Debt lists the files whose old text cites badly, a
  shape's findings belong to an Entry (ADR-7.2), and the ratchet bounds the Entry where debt would only count it.
- **Whole grandfathering under `"new"`**, as before schema 15. An old Entry was never judged, so the entries a cap
  was declared for were the ones it never bounded.
- **The smallest size since B as the bound.** Tighter, and a walk of the default branch's history for every old
  Entry at every check, where B's tree is read once.
- **Own text for a declared section's `max_lines` and `max_bytes` too.** A release has carried `max_lines` counting the
  whole section, so its count stays, and `max_bytes` beside it must count the same range.
- **Own text without the heading's line.** Every other cap starts at the heading, and an agent reads it too.
- **An old text that may shrink, or be divided in steps.** Matching it by heading fails when a heading is retitled.
  Matching by size lets new text use the bytes another text gave up. Matching by lines or words confuses two old texts
  that share them.
- **Re-baselining at every tightening.** It would silently stop judging the entries the previous shape
  held.
- **A write-time rule set of its own for agents.** Two rule sets drift; the seam judges with `check`'s.

## 6. Acceptance criteria

- AC-161 — A Registry declares where it may be cited from
- AC-162 — Required fields and their values
- AC-163 — The Entry cap
- AC-164 — The Entry and section line caps
- AC-179 — Required sections, their order and closed headings
- AC-180 — A shape enforced on new entries, and its notice
- AC-181 — detect proposes an Entry shape
- AC-182 — check judges a proposed file before it is written
- AC-439 — Under enforce new, the entries a Registry's first adoption adopts are old, so an adoption that sets the shape grandfathers them
- AC-508 — A field declared inherit may open the lead of any heading section; the value of a part is that of its nearest enclosing node, then the declared default
- AC-591 — An Entry is capped in bytes and in sections, a byte counted as UTF-8 with one for each line break
- AC-592 — Under enforce new, each cap but section_max_bytes judges an old Entry against the larger of the cap and its size at the baseline
- AC-593 — Schema 15 is schema 14 with the ratchet and with section_max_bytes counting each heading's own text, and a repository at schema 14 bumps once no Entry exceeds what schema 15 allows
- AC-594 — A draft is judged by its Registry's caps as the Entry its grant would make
- AC-595 — A configuration that declares no cap is judged as the build before the byte caps judged it, with no more git processes
- AC-596 — With no cap declared, each timed row of the build with the byte caps stays within 3 % of the build before them
- AC-597 — section_max_bytes caps each heading's own text, up to the next heading of any level
- AC-598 — Under enforce new, an old text over section_max_bytes passes only while it is unchanged
- AC-draft-26e73e-2 — Under enforce new, a text its Registry held at the baseline is never refused, and an Entry is old when the baseline held its number, or a text or a place recorded for it
- AC-draft-26e73e-3 — An Entry whose file states no number is found at the baseline by the texts and places recorded for it, the oldest first, and no record takes room away
