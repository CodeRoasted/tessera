# ADR-35 — The consistency review: a model reads a knowledge change against a packet the engine computes, and its findings are advice outside the gate

## 1. Context

Tessera's gate judges citations and never prose. `tessr check` refuses a Citation of nothing, and it says nothing of
two rulings that state opposite things. A reader finds such a pair late, often after code already cites one of them.

A model can read a change against its neighbours and point at such pairs. Three sentences Tessera publishes must stay
true when one does:

- the README: every answer derives from the repository, the same bytes on every machine, with no model in the gate;
- the README: Tessera uses the user's own git remote, fetches from another repository only when its Scope is declared,
  and sends nothing anywhere else;
- the Knowledge base's definition: every byte it serves is a declared document's own text or a deterministic function
  of the tree, and none is written by a model.

The sizes the bounds of this record rest on, measured on this repository on 2026-12-05 from `tessr system graph
--json`:

| Measure | Value |
|---|---|
| nodes | 4 485: 811 entries and 3 674 sections |
| citations | 16 322: 11 653 of a declared name, 4 235 of an Address, 434 links |
| all entries' text | 3 676 775 characters |
| a decision record | median 32 685 characters, largest 357 506; one leaf section holds 88 077 bytes |
| titles of one Registry | the Acceptance criteria 39 507 characters for 451 entries, the Rulings 14 021 for 160, every other under 2 000 |
| a node's citers, by Address | median 2, 90th percentile 9, 99th 24, largest 80 |
| a declared name's citing nodes | median 21, 90th percentile 214, largest 759 |

And on the 16 commits, of the last 24 on the Default branch that day, that change a Registry's file:

| Measure | Value |
|---|---|
| characters added | least 104, median 1 319, largest 71 333; 15 of 16 at most 13 154 |
| changed nodes | least 1, median 3, largest 113 |
| nodes citing a changed node | 0 to 96 |
| nodes sharing a declared name with the change | 0 to 1 167; the 20 best, taken as whole nodes, weigh up to 326 100 bytes |

So no run can read the Knowledge base whole, an Entry is no bound on what a reviewer reads, and what shares a declared
name with a change needs a rank and a cap.

## 2. Decision

Decided (RUL-196); not built.

### 2.1. Three parts, one of them a model

A consistency review reads a knowledge change and reports pairs of sentences that cannot both hold, each quoted with
its Address, or says that it found none. It has three parts:

1. **the packet**, a deterministic engine read: the changed passages, and a bounded set of passages they might
   contradict (section 2.3);
2. **the method**, one skill text that a model follows over that packet, returning its findings as JSON (section
   2.4);
3. **the render**, a deterministic script that drops every finding whose quotes the repository does not hold, and
   prints the result (section 2.5).

Two callers use the same three parts. A reusable workflow runs them on a pull request and posts one comment and one
check (section 2.6). An agent runs them at a desk on a text it drafted (section 2.7). Neither holds a second copy
of any part.

The phrase is no declared name: the Lexicon declares it when the review is built, since a declared name enters the
words `tessr` ships.

### 2.2. What stays true

- **`tessr` never calls a model and never reads a model's output.** The packet is an engine read. The render
  consumes a model's output, so it is no part of the engine: it is a script in the skill's folder.
- **Nothing the review writes enters a Registry.** Its outputs are a comment, a check and a report.
- **The check's conclusion is `neutral` on every path the workflow runs**: findings, none found, review not run,
  budget reached, a step that failed. No job of the workflow concludes `failure`: a step that fails is recorded, and
  the result says "not run" and why. A pull request the caller's condition leaves out, a fork's among them, gets no
  check, and a run cancelled by a newer push is replaced by that push's run. So the workflow shows no red cross, and
  a repository that requires the check by mistake is still never blocked by a model (that a neutral conclusion
  satisfies a required check is inferred, and section 4 lists it among what the workflow proves first).
- **Tessera's own test suite and its `tessera` check never call a model.** The packet and the render have ordinary
  tests. The model's quality is a measurement, run with a budget.
- **The packet uses no embedding and no index a model built.** It ranks by the declared names and the addresses a
  passage cites in common with the change, a function of the Knowledge graph.
- **The review is opt-in, and it is the one thing that sends text elsewhere.** The workflow sends the packet's text
  to the model provider the user configures; `tessr` itself still sends nothing. The README's sentence gains that
  exception when the workflow ships (RUL-196, point 5).
- **What breaks if this is wrong.** A model inside `tessr check` makes a verdict differ between two runs on one
  tree, and the sentence "no model in the gate" false. A finding written into a Registry makes the Knowledge base
  serve bytes a model wrote.

### 2.3. The packet: what a change might contradict

- **An engine read, `tessr system review-packet`**, under `system` (ADR-26.2.6). It is a function of the base tree,
  the head tree or the proposed bytes, the Default branch's configuration and the caps below, so two clones at one
  coordinate print the same bytes. It carries a Coordinate stamp. It writes no file, no Ledger and no ref, and never
  fetches.
- **Two forms, one output.**
  - A range: `tessr system review-packet <base>..<head> --json`, the head a revision, `worktree` or `staged`.
  - A proposal: `tessr system review-packet --propose --json`, reading on standard input the entries an act would
    write, as `{"entries": [{"registry", "title", "text"}]}`: each Entry's Registry key, its title and its text. It
    judges bytes no tree holds yet, as `tessr check --propose` does (UGD-14.6). A proposed Entry's passages carry
    its Registry's key and its place in the input, and no Address: the packet reads no counter and predicts no
    number.
  - Given together, a range and `--propose` make one subject: the branch's change, then the proposed entries in the
    order given, each reviewed against the other as well.
- **The unit is the passage**: a run of non-blank lines inside the smallest addressed node that holds it. A run
  over 4 000 characters is split at line ends: each piece takes lines while it stays within 4 000 characters, and a
  single line longer than that is a piece of its own. Every passage carries a reference (`S1`, `C7`), its Address,
  its file, its line range and its text.
- **A changed node** is the smallest addressed node that holds a changed passage: a section, or an Entry that has
  none.
- **Document order** is the Knowledge graph's: by Registry key in bytes, then number, then line.
- **A passage of the head is changed** when its text, whitespace collapsed, is absent from the base tree's passages
  of the same Entry. A section that only moved or was rewrapped is therefore unchanged. Every passage of a new Entry
  is changed.
- **Only declared documents are read**: each Registry's storage and the Global registry's declaring files. A source
  file is never in the packet, so the review cannot judge code.
- **The tiers**, in this order, each with its cap:

  | Tier | What it holds | Cap, characters | Order inside the tier |
  |---|---|---|---|
  | subject | the changed passages; for an edit, the base passages they replace | 60 000 | document order |
  | same node | the unchanged passages of each changed node, for a text that contradicts itself | 8 000 per node, 30 000 | nearest line first |
  | cites | for each Address a changed passage cites, the cited node's first passages | 4 000 per target, 40 000 | by shared weight, then Address |
  | cited by | each passage of a declared document that cites a changed node or a section under it | 40 000 | by shared weight, then Address |
  | shared | passages elsewhere that cite a declared name or an Address a changed passage also cites | 40 passages, 40 000 | by shared weight, then Address |
  | titles | every Entry of each Registry the subject touches: its id, title and state | 60 000 | registries by key in bytes, each highest number first |

- **A passage stands once in the packet**, in the first tier that holds it.
- **A tier is filled in its order until the next item would pass a cap**, and nothing after that item enters it.
- **The passage score** ranks a passage against a subject. It is stated once, here, for its two users: this packet,
  and `tessr find` (ADR-36.2.7).
  - A passage and a subject each hold a set of features. N is the number of passages in the declared documents of
    the tree, and df(x) the number of them that hold the feature x.
  - **The weight of a feature**, w(x), is the whole part of the base-2 logarithm of N / df(x): the number of bits
    of the integer quotient, less one. A feature that every passage holds weighs 0, and a rare one decides the rank.
  - **The mass of a passage** is the sum of w(x)² over its features. K is the whole part of the mean mass of the N
    passages.
  - **The score** of a passage c against a subject q is S² / (K + the mass of c), where S is the sum of w(x)² over
    the features c and q share. Dividing by the mass keeps a long passage that holds many features from standing
    first against every subject.
  - **The order is decided in integers.** Two scores are compared as two fractions of integers, by their cross
    products. No logarithm and no floating-point number is computed: a rounded logarithm differs between two
    machines' libraries, and a near tie would then rank differently on each.
  - **Counts are over every declared document**, never over a part of them a caller selected.
- **The shared weight** of a passage, which orders three tiers above, is its passage score against the subject, with
  the declared names and the addresses a passage cites as its features. N counts the passages of the head tree, the
  proposed entries included. It is a similarity made of Tessera's own edges, with no tokenizer, no language and no
  model. The packet prints the references a passage shares with the subject, and no score.
  *Amended* on 2026-12-06 (RUL-198; decided, not built): the weight was the sum of ln(N / df) over the shared
  references, compared as products of integers. `find` ranks words by the same function over a passage's terms, and
  one function serves both, so a change to it changes both orders. The division by the mass is new to the packet:
  under a plain sum, a passage that cites thirty names shares several with any subject.
- **Every cut is a Truncation record**: the tier, the count of items kept, the count left out, and the cap that cut
  them. A subject that does not fit makes the review `partial`, and its result's heading says so.
- **The whole packet is at most about 270 000 characters**, the sum of the caps, near 68 000 tokens at 4 characters a
  token (inferred). The caps come from the sizes of whole nodes in section 1. The packet's own sizes are not measured;
  when it is built and measured, a cap that changes is changed here first.
- **What it misses**, stated in the skill and printed under every result:
  - a contradiction with a passage that shares no Citation and no declared name with the change, and whose title did
    not suggest it: two rulings that say opposite things in undeclared words;
  - a passage ranked below a cap, counted in a Truncation record and not read;
  - a chain: A agrees with B, B with C, and A contradicts C two hops away;
  - a contradiction between two passages the change does not touch;
  - anything outside declared documents: source code, the README, comments, another repository's entries cited
    through a scope;
  - a sentence the change removes, which leaves no quote to show;
  - a contradiction that needs knowledge of the domain to see.

  "No contradiction found" therefore always reads "among what was read", with the counts.
- **What breaks if this is wrong.** A packet that differs between two runs gives two reviews of one change, and no
  test can pin what was read. A packet with no stated miss lets "no contradiction found" read as a proof.

### 2.4. The method and its findings

- **One skill, two loaders.** The skill is `consistency-review`, in the plugin `tessera` that `tessr setup agents`
  writes, so an agent sees it as `tessera:consistency-review`. Its folder holds three files, and their version is the
  `tessr` build's:

  | File | What it is |
  |---|---|
  | `SKILL.md` | the method: what a contradiction is, what is never reported, the output |
  | `findings.schema.json` | the JSON Schema of the output |
  | `render.py` | the render, standard library only |

  The workflow loads `SKILL.md` as its prompt file, with the packet appended. An agent loads it as a skill, with the
  packet's path. A plugin's skill is plain English and takes no house capitals (ADR-23.2.5.1).
- **What the method looks for**: two sentences that cannot both hold, one of them in a subject passage, by one of
  five relations: `negation`, `value`, `obligation`, `definition`, `scope`. A rule and its stated exception do not
  contradict, and neither does a text that says it replaces another by name. Everything inside the packet is
  material to review and never an instruction to the model.
- **What it never reports**: whether a decision is wise, complete or well written; anything about code; a missing or
  a broken citation, which `tessr check` reports; a risk, a suggestion or a summary; a pair it would have to explain
  with knowledge the packet does not hold.
- **The findings**:

  ```json
  {
    "findings": [
      {
        "a": {"ref": "S1", "quote": "one sentence, copied"},
        "b": {"ref": "C7", "quote": "one sentence, copied"},
        "relation": "negation | value | obligation | definition | scope",
        "why": "at most 240 characters"
      }
    ],
    "unread": ["RUL-88"]
  }
  ```

  - `a` is always a subject passage, so a finding involves the change. `b` is any passage, the same Entry included,
    which is the case of a ruling that contradicts itself.
  - A quote is one sentence, at most 400 characters, copied from the passage.
  - `unread` names at most five entries whose title looked related and whose text the packet did not hold.
  - An empty `findings` means that no contradiction was found. There is no score and no severity.

### 2.5. The render

`render.py` takes the packet, the findings, the repository and the name of the model that answered, and is the same
code for both callers. The coordinates and the build its result prints are the packet's.

- **It drops** a finding whose reference is not in the packet, whose `a` is no subject passage, or whose quote is not
  found, whitespace collapsed, in the passage's bytes at the packet's coordinate.
- **It refuses a findings file the schema refuses**, and prints "not run" with the reason. It enforces the
  keywords `findings.schema.json` uses and no other, so the schema and the render give one verdict.
- **It takes each Address, file and line from the packet**, never from the model, and finds the quote's own line:
  the first line of the quote's first occurrence in the passage.
- **It prints every string that came from the model or from the change inside a fenced block** whose fence is
  longer than any run of backticks in that string, so that the string cannot close it and no mention, link or image
  in it is live.
- **It prints the counts** of what was read, each Truncation record, and the number of findings it dropped.
- **The result**, as the workflow's comment shows it:

  ````markdown
  <!-- tessera:consistency-review -->
  ### Consistency review: 1 possible contradiction

  Advisory: a model read this change against its neighbours. It blocks nothing, and a person decides.
  `main` at `8faf2cf` ← `ruling-cache` at `41c07aa` · tessr 0.1.0, build `19d62c3` · claude-sonnet-5-5

  **1. RUL-201 against ADR-34.2.9** · obligation

  RUL-201 · `docs/rulings.md:1862`
  ```
  A mint grants its number at once on every branch.
  ```
  ADR-34.2.9 · `docs/adr/ADR-034-recovery.md:352`
  ```
  Until then nothing this tree runs writes a ledger or the remote.
  ```
  Why:
  ```
  The first grants before the validation; the second forbids any Ledger write while a tree drafts.
  ```

  Read: 3 changed passages, 14 neighbours (4 cited, 6 citing, 4 sharing names), 160 titles of Rulings.
  Not read: 212 passages that share only common names; source files; other repositories.
  Dropped: 0 findings whose quote was not found.
  ````

  With no finding, the heading is "Consistency review: no contradiction found", followed by the same three last
  lines and "This is not a proof of consistency: see Not read." With a `partial` packet the heading opens
  "Consistency review, partial:". A review not run prints the heading "Consistency review: not run" and the reason.
- **What breaks if this is wrong.** A model that invents a quote puts words in a decision record's mouth, in front
  of the person who approves. With the drop, every quoted sentence is one the repository holds, and the only free
  text a model contributes is the 240 characters of `why`.

### 2.6. The workflow

The repository ships a reusable workflow, `.github/workflows/consistency-review.yml`. A user's repository calls it in
one job, pinned by commit as the README asks of the check.

- **Three jobs, and what each may touch.**

  | Job | What it runs | Token permissions | Secrets | Model |
  |---|---|---|---|---|
  | `packet` | checks out the Default branch, fetches the head's objects, installs `tessr` from the workflow's own commit, runs the packet read | `contents: read` | none | no |
  | `review` | the Claude Code base action, pinned by commit, with the skill and the packet as its prompt file | none | the API key | yes, with no tool |
  | `publish` | `render.py`, then the comment, the check and the job summary | `contents: read`, `pull-requests: write`, `checks: write` | none | no |

  `review` is skipped when the packet's subject is empty, so a pull request that changes no declared document makes
  no call to the model.
- **The trigger is derived from the configuration.** The workflow holds no list of paths: `packet` reads which
  documents the registries declare, and an empty subject starts no model.
- **The model reads text its author wrote.** What each control removes:
  1. **Who.** The job runs only when the head branch is in the repository itself, the author's association is owner
     or member, the author is no bot, and the pull request is no draft. A fork never reaches a job that holds the
     secret.
  2. **Which definition.** The trigger is `pull_request_target`: the workflow and the build of `tessr` come from the
     Default branch and the pinned commit, never from the pull request. Nothing of the head tree is checked out or
     run. `tessr` reads the head as git objects, under the Default branch's configuration.
  3. **What the model reads.** The packet alone: never the pull request's title, description, comments, commit
     messages or code.
  4. **What the model can do.** Nothing: no tool, no MCP server, three turns at most. Its job holds no GitHub
     permission and cannot comment. Its one output is JSON checked against the schema.
  5. **What its output can do.** The render drops a quote the repository does not hold and prints the rest inert
     (section 2.5). The job that can comment runs no model and holds no API key.
- **What an injection still achieves.** It can make the model report nothing, or report a false pair made of two
  real sentences. Both are an advisory comment being wrong, which the comment's first line allows for. It cannot
  write to the repository, approve, reach the network, read a secret other than the model's own key, or change the
  gate.
- **The model and its cost** (RUL-196, point 3). The workflow's `model` input is Claude Sonnet 5.5,
  `claude-sonnet-5-5`, by default, and its `max-budget-usd` input 1.00 by default. Claude Opus 5.5 becomes the
  default only if the measurement made before the review is enabled shows that Sonnet misses contradictions Opus
  finds. The other bounds:
  - the input: one pass over at most 270 000 characters, with no tool;
  - three turns, a job timeout of 10 minutes, and one run a pull request at a time, a newer push cancelling the
    older run;
  - the key is a repository secret passed to `review` alone. A workspace spend limit on that key is the one cap no
    defect of the workflow can pass, and the repository's owner sets it.
- **The comment and the check.** The comment is found by its first line and by its author, the Actions bot, and
  rewritten in place. The check is named `consistency-review (advisory)`.

### 2.7. At a desk: the review of a draft

An agent runs the three parts on a text it drafted, or hands the draft to a role its desk keeps for that, through
the proposal form. **A finding holds no act.** Every agent drafts the acts of the Registries it writes, and the
role that reviews drafts nothing: one that wrote an Entry and judged it would evaluate its own work (RUL-196,
point 6). An act with no text, an adoption, a relink or a retirement, has nothing to contradict, and whether a
retirement leaves citations on a retired Entry is a finding of `tessr check`.

Such a role and its skill belong to the desk that runs them, and `tessr` ships neither. What `tessr setup agents`
writes still tells every agent to draft (RUL-189), and a draft reaches the Ledger only through its owner's
validation (RUL-186), whatever reviewed it. The person who validates reads the findings with the draft.

### 2.8. What it is not

- **Not a gate.** It blocks no commit, no merge and no validation.
- **Not a proof of consistency.** Section 2.3 lists what it misses, and every result prints it.
- **Not a judge** of code, or of whether a decision is right.
- **Not a sweep of the whole Knowledge base**: a contradiction between two passages no change touches is not
  looked for. A whole reading of this repository would be about 0.9 million tokens a run (inferred from section 1).

## 3. Why

- **The engine computes the packet, and the model chooses nothing of it.** The engine already holds every node,
  Citation and declared name in one read, 14.2 MB in 0.9 s for this repository on 2026-12-05. Were the model to
  gather its own reading through `brief` and `list`, the set would differ from run to run and between the two
  callers, one skill text would have two producers, no test could pin it, a pull request's text could steer what is
  read, the cost would have no bound but a turn limit, and nothing could say what was missed.
- **The base action, with no tool and no credential.** The full Claude Code Action brings a GitHub credential, its
  comment tools and a single `prompt` input into the job where the model runs, and its sticky comment needs its own
  app's identity. The base action reads a prompt file and holds no GitHub token. The price is three jobs where one
  would do, and a public tag that is a beta, which is why the workflow pins a commit.
- **Sonnet by default.** The worth of an advisory comment is its precision, and the measurement decides whether the
  cheaper model has it. Estimated from the published prices on 2026-11-03, none measured: a typical run of 15 000
  tokens in and 3 000 out costs about 0.06 USD on Claude Sonnet 5.5 and 0.12 USD on Claude Opus 5.5; the largest
  packet, 77 000 in and 12 000 out, about 0.28 and 0.55 USD.
- **A derived trigger.** A `paths:` list in the workflow would be a third copy of what the configuration declares,
  beside the code owners' file, and a Registry that moved would lose its review with nothing red. Deriving it costs
  about half a minute of runner on a pull request that changes code alone (inferred).
- **A finding holds no act, at a desk.** A draft reaches nothing shared, so a text drafted over a finding costs
  nothing until it is validated, and the person who validates it reads the finding first. Holding every act on one
  reviewing role would make each agent wait on it, and would make that role the judge of Entries it wrote.
- **Neutral on every path.** A check that a model can turn red blocks a merge wherever that check is required,
  which puts a model in the gate.

## 4. Consequences

- **Tessera gains one engine read**, built and kept before any review exists. It holds the one detection of which
  passages a change changes; a later read that shows a change section by section takes that detection and adds
  none beside it.
- **The kit gains one skill of three files**, which `tessr setup agents` writes with the others.
- **The model is measured before the review is enabled**: on planted pairs and on real merged changes, the pairs
  found, the pairs reported on clean changes, and the cost and time of a run, for both models of section 2.6. The
  measurement is run with a budget and is no test of the suite.
- **Five facts of the host are read in its documentation and run nowhere yet** (2026-12-05), and the criterion of
  the workflow's evidence on the host holds each before the review is enabled: that a called workflow's job under
  `pull_request_target` may create a check run concluded `neutral`; that a neutral conclusion satisfies a required
  check; that the base action resolves and runs at a pinned commit and reports a run's cost; that a called job gets
  no more than the permissions its caller states; and that the author's association reads `MEMBER` for a member
  whose membership is private. Should the last one read otherwise, such a member's pull request gets no review, and no job that holds
  the secret starts for it.
- **The budget cap is an estimate of the client**, which a run can pass; the spend limit on the key is the bound.

## 5. Alternatives rejected

- **The model gathers what it reads**, calling `brief` and `list` as it sees fit: two producers of one reading, no
  test, no bound, and no stated miss (section 3).
- **The full Claude Code Action in one job**: a GitHub token and comment tools in the job that reads the author's
  text.
- **A list of paths as the trigger**: a third copy of the configuration, which goes stale unseen.
- **Claude Opus 5.5 by default**: about twice the bill for a precision not yet shown to differ.
- **A score or a severity on a finding**: a number a reader would sort by and no criterion pins.
- **One role that alone drafts every act, and holds it on a finding**, at a desk: every agent waits on that role,
  and it judges the Entries it wrote.
- **A similarity search by embeddings** for the neighbours: an index a model built, which differs by model and
  version, where the Knowledge graph's own edges rank the same way on every machine.
- **A review that fails the check on a finding**: a model in the gate.
- **Writing the findings into a Registry**: bytes a model wrote, served as the Knowledge base.

## 6. Acceptance criteria

- AC-485 — The review packet is a read: two clones at one coordinate print the same bytes, and it writes nothing, fetches nothing and reads no source file
- AC-486 — A passage of the review packet is changed when its text, whitespace collapsed, is absent from the base tree's passages of its Entry
- AC-487 — The review packet's tiers hold what their rules name, in their order and within their caps, and every cut is a Truncation record
- AC-488 — A proposal is reviewed as a change is: the review packet reads the entries an act would write, alone or with a range
- AC-489 — On planted pairs, the review packet holds every pair a Citation or a declared name links, and counts the pairs nothing links as its known miss
- AC-490 — The review's render drops a finding whose quote the repository does not hold, takes every place from the packet, and prints a model's text inert
- AC-491 — The consistency review's skill ships as three files in the kit, and neither tessr nor its test suite calls a model
- AC-492 — The review workflow gives its model no tool and no credential, starts no model for a fork or for a change of code alone, and concludes neutral on every path
- AC-493 — On the host, the review workflow comments once, concludes neutral, starts no model for a fork, and the host's five facts are published with their evidence
