# Rulings

One row per ruling of the Founder: its date (UTC); the decision as it stands; and the subject it informs. In the
private half of this repository a row also holds his words, quoted exactly as he wrote them, typing slips kept (an
ellipsis marks an omitted passage, and a word in brackets replaces the one he wrote); the public half carries none
of them (RUL-190), and a number missing from it is a ruling the private half keeps or a retired one. A ruling he
changes is rewritten in place, with no marker. A ruling no longer true is retired with its successor, which holds
whatever part of it stays true, and its row leaves this file (RUL-139).

## RUL-2 — The configuration is TOML

**Date:** 2026-10-24.

**Decision:** Both configuration files are TOML.

**Informs:** ADR-1 (declared Desired state, read from the default branch).

## RUL-3 — Allocation on git refs, outside every branch

**Date:** 2026-10-24.

**Decision:** A number is allocated by pushing a ref on the team's own git remote, outside every branch, so two branches, clones or agents can never receive the same number; offline, an id is provisional and resolved against the remote later.

**Informs:** ADR-2 (one Ledger per Registry; never twice; Local mode; group commit).

## RUL-4 — One execution engine handles concurrency and side effects

**Date:** 2026-10-24.

**Decision:** One engine instance serves every client of a clone and owns concurrency, stable ids and every side effect; clients are thin.

**Informs:** ADR-3 (one engine per clone, thin doors).

## RUL-5 — An editor language server is part of the product

**Date:** 2026-10-24.

**Decision:** Tessera ships a language server, so addresses resolve inside editors.

**Informs:** ADR-3 (one engine per clone, thin doors).

## RUL-7 — The engine's transport is localhost HTTP with a token and a Host check

**Date:** 2026-10-25.

**Decision:** The engine listens on localhost HTTP; a client authenticates with a token file and the engine checks the `Host` header.

**Informs:** ADR-3 (one engine per clone, thin doors).

## RUL-9 — Rows in one file are a storage kind of their own

**Date:** 2026-10-25.

**Decision:** Registries whose entries are short and read together (a roadmap, work in progress) get a second storage kind, rows in one file (a row is a form).

**Informs:** ADR-9 (file registries).

## RUL-10 — Offline, a mint refuses unless a Provisional id is asked for

**Date:** 2026-10-25.

**Decision:** When a declared remote is unreachable, `mint` refuses, unless `--provisional` is passed.

**Informs:** ADR-2 (one Ledger per Registry; never twice; Local mode; group commit).

## RUL-11 — Local mode, init and agent instructions remove the first-use friction

**Date:** 2026-10-25.

**Decision:** All three are built: Local mode (a repository with no remote works from the first command once its owner has answered `y` to the one question that starts its numbers, its counter history published unchanged when a remote appears); `tessr init` (both configuration files drafted from a preset, a Registry declared for every folder it recognises, the next command printed, nothing converged and nothing committed: narrowed by RUL-111, so the first convergence after the declaring commit creates the ledgers from that commit); and `tessr init --agents` (instructions for agent hosts, so agents mint through Tessera from their first session).

**Informs:** ADR-2 (one Ledger per Registry; never twice; Local mode; group commit).

## RUL-12 — Existing documentation is adopted in place, never renamed

**Date:** 2026-10-25.

**Decision:** Adoption records a path and a blob hash in the Ledger and never changes the working tree. A numbered file
takes the number that its Registry's declaration reads in its name: by the file-name template or, where it is declared
so, in a name of any form; unnumbered files receive ids in a deterministic first-adoption order (sorted path), recorded
and never recomputed. Minted entries are named by the template (by default by id); adopted files keep their names.
Symlinks and front-matter ids are rejected as mapping mechanisms.

The words on a numbered file are of 2026-12-30.

**Informs:** ADR-5 (adoption in place; derived states; retire; human ids only).

## RUL-13 — Entry states and explicit transitions; nothing is inferred

**Date:** 2026-10-25.

**Decision:** An Entry is bound, unbound, retired or unregistered (pending was added the same day). The transitions are `adopt`, `relink` and `retire`; an exact move is followed because git proves it, unless it leads to another document than the Entry's; a document that a branch adds at a number's place, or that changes names with other Entries' documents, is the Entry's when it has the text or the title recorded for that number; nothing else is inferred and no similarity matching is ever used; retiring is never automatic; an opt-in setting lets the commit hook adopt new Registry files. A file added without an id may exist while drafting and is refused at commit.

**Informs:** ADR-5 (adoption in place; derived states; retire; human ids only).

## RUL-14 — Watch, never auto-mint

**Date:** 2026-10-25.

**Decision:** A local, derived, rebuildable index lives under `$GIT_DIR/tessera/`; only explicit commands write the Ledger.

**Informs:** ADR-5 (adoption in place; derived states; retire; human ids only).

## RUL-15 — Markdown first; addresses inside documents

**Date:** 2026-10-25.

**Decision:** Markdown is the first and, for now, the only document kind: headings and list items are addressable inside an Entry, and explicit anchors are the opt-in stable upgrade. RST is a later form.

**Informs:** ADR-4 (two forms; the slug policy; no shared forms).

## RUL-16 — Form migrations, with a preview

**Date:** 2026-10-25.

**Decision:** Tessera migrates a Registry from one Document form to another: `--plan` writes nothing and prints a diff, `--apply` writes, and both are idempotent. Validators never write.

**Informs:** ADR-4 (two forms; the slug policy; no shared forms).

## RUL-17 — A mapping skill drafts the configuration for existing documentation

**Date:** 2026-10-25.

**Decision:** An agent skill, an extension of `tessr init --agents`, drafts the two configuration files for an existing documentation set and previews its adoption; the human reviews and commits.

**Informs:** ADR-5 (adoption in place; derived states; retire; human ids only).

## RUL-18 — Acceptance criteria are a Registry

**Date:** 2026-10-25.

**Decision:** Tessera's acceptance criteria are entries of its own Registry, prefix `AC`.

**Informs:** ADR-17 (the acceptance registry as single source of truth).

## RUL-19 — Contention between clones: group commit and a time budget

**Date:** 2026-10-25.

**Decision:** A mint cycle allocates every request of one environment waiting in the engine's queue in one Ledger commit, so a burst from one environment costs one push; a lost race is retried within a time budget (30 s by default) instead of a fixed count of attempts.

**Informs:** ADR-2 (one Ledger per Registry; never twice; Local mode; group commit).

## RUL-20 — Three allocator choices made while building, confirmed

**Date:** 2026-10-25.

**Decision:** The configuration is committed between `init` and the first mint (the Desired state is the default branch); publishing a local counter history fast-forwards a remote holding an earlier version of the same history; a Ledger's starting counter is the larger of `counter_start − 1` and the highest adopted number.

**Informs:** ADR-2 (one Ledger per Registry; never twice; Local mode; group commit).

## RUL-21 — Slug behaviour belongs to the declared form

**Date:** 2026-10-25.

**Decision:** Anchors and slugs are declared properties of a Registry's form, not behaviour Tessera guesses.

**Informs:** ADR-4 (two forms; the slug policy; no shared forms).

## RUL-22 — The slug policy is one project-wide key, absent means ascii

**Date:** 2026-10-25.

**Decision:** `slugs` is one project-wide key, never per Registry; absent means `"ascii"`; a project written without Latin letters declares `slugs = "unicode"` once.

**Informs:** ADR-4 (two forms; the slug policy; no shared forms).

## RUL-23 — Two forms per Registry: the Registry form and the Document form

**Date:** 2026-10-25.

**Decision:** A Registry has a Registry form, which names its documents (a reversible file-name template, the Address prefix declared apart), and a Document form, which addresses their inside: undeclared, plain markdown read best effort; declared, the team's own labels with native nesting, which replace slug detection.

**Informs:** ADR-4 (two forms; the slug policy; no shared forms).

## RUL-24 — Autodetection only at init and on demand

**Date:** 2026-10-25.

**Decision:** Forms are detected only by `tessr init` and `tessr detect`, never at runtime; detection proposes a declaration diff the user reviews and commits.

**Informs:** ADR-4 (two forms; the slug policy; no shared forms).

## RUL-25 — No shared forms

**Date:** 2026-10-25.

**Decision:** Each Registry declares its own Document form; the repetition is accepted.

**Informs:** ADR-4 (two forms; the slug policy; no shared forms).

## RUL-26 — The identity of a cited section is judged, never guessed

**Date:** 2026-10-25.

**Decision:** Only cited sections are judged. A Citation means the title its Address held at the commit that introduced the citing line (plain blame); exact proofs (renamed in place, moved) are followed; any other change of a cited section is refused with a named choice between `tessr renumber` and `tessr confirm`, whose record lives in the Registry's Ledger; messages speak at commit time to the commit's author.

**Informs:** ADR-6 (identity of cited sections; the git floor).

## RUL-27 — Rewriting a citing line re-affirms the Citation

**Date:** 2026-10-25.

**Decision:** Accepted as a stated limit: plain blame credits the commit that rewrote the citing line, so the Citation then means what its Address holds at that commit.

**Informs:** ADR-6 (identity of cited sections; the git floor).

## RUL-28 — A pending state for entries not yet landed

**Date:** 2026-10-25.

**Decision:** An Entry minted or adopted whose file has not landed in the Judged tree is pending, a fifth state that is not red, so minting on a feature branch never reds the default branch.

**Informs:** ADR-5 (adoption in place; derived states; retire; human ids only).

## RUL-29 — Proven moves are recorded from the default branch only

**Date:** 2026-10-25.

**Decision:** `sync` records the moves proven on the default branch; moves on feature branches stay derived.

**Informs:** ADR-5 (adoption in place; derived states; retire; human ids only).

## RUL-30 — An anchored node has one Address

**Date:** 2026-10-25.

**Decision:** Once a heading is anchored, its slug path stops resolving, and the migration rewrites citations of the changed addresses.

**Informs:** ADR-4 (two forms; the slug policy; no shared forms).

## RUL-31 — List items may carry anchors

**Date:** 2026-10-25.

**Decision:** An anchor is accepted as a list item's first token, so decision slots can be list items.

**Informs:** ADR-4 (two forms; the slug policy; no shared forms).

## RUL-32 — Unnumbered rows are keyed by their heading slug

**Date:** 2026-10-25.

**Decision:** A row without a number is keyed by its heading slug, and duplicate keys are refused at adoption.

**Informs:** ADR-9 (file registries).

## RUL-33 — Human ids only, no second machine identity

**Date:** 2026-10-25.

**Decision:** Citations bind to the human id; Tessera keeps no separate machine identity.

**Informs:** ADR-5 (adoption in place; derived states; retire; human ids only).

## RUL-36 — The minimum git version is 2.34.1

**Date:** 2026-10-25.

**Decision:** Git 2.34.1 (Ubuntu 22.04's) was measured before any version was excluded; it matched, so it is the floor, refused below with `E-GIT-VERSION`.

**Informs:** ADR-6 (identity of cited sections; the git floor).

## RUL-37 — File registries: a Registry contained in one file

**Date:** 2026-10-25.

**Decision:** A Registry may be one file; its Row form is declared (mandatory, since a file has no names to number); rows are headings or markdown table rows keyed by a declared column; a real glossary works by declaring its form, with no edit to the file.

**Informs:** ADR-9 (file registries).

## RUL-38 — check is the gate

**Date:** 2026-10-25.

**Decision:** `tessr check` judges a tree: every Address resolves or is refused, the identity of cited sections is judged, an unregistered file is refused at commit, the configuration is valid; a pre-commit hook runs it on the staged tree, and editors receive the same verdicts.

**Informs:** ADR-8 (check, the only tree gate).

## RUL-39 — brief, long first, deterministic

**Date:** 2026-10-25.

**Decision:** `tessr brief <term>` is built first, long, deterministic and stamped with its commit, with no markers in the documents; `--short` is designed with it and built after it.

**Informs:** ADR-10 (the long brief).

## RUL-40 — The language server resolves every Address

**Date:** 2026-10-25.

**Decision:** Hover gives an Address's card, go-to-definition reaches it, references are its citers, rename is `tessr renumber`, completion works on prefixes and diagnostics are `check`; the same server serves a Claude Code plugin.

**Informs:** ADR-3 (one engine per clone, thin doors).

## RUL-41 — Tessera's own documentation moves into its registries, last

**Date:** 2026-10-25.

**Decision:** Tessera's own documentation is migrated into Tessera's registries, with slightly looser rules, once the registries are mature; it is the integration test of the registries.

**Informs:** ADR-17 (the acceptance registry as single source of truth).

## RUL-42 — Going public once the registries work perfectly

**Date:** 2026-10-25.

**Decision:** The repository goes public only once the registries work perfectly on real repositories.

**Informs:** no ADR: it orders the work, which the Tasks registry carries.

## RUL-43 — validate is configuration-only; check judges every tree

**Date:** 2026-10-25.

**Decision:** `validate` judges configuration only, and every tree judgement is `check`'s: one gate, which the hook and CI both run.

**Informs:** ADR-8 (check, the only tree gate).

## RUL-44 — Markdown code is not a Citation

**Date:** 2026-10-25.

**Decision:** Tokens inside markdown code spans and code blocks are examples, not citations, for `check`, the rewriter and `brief` alike.

**Informs:** ADR-7 (one Citation definition).

## RUL-46 — Pending citations are refused

**Date:** 2026-10-25.

**Decision:** A Citation of a pending Entry is refused, so the default branch never holds a reference nobody can follow.

**Informs:** ADR-8 (check, the only tree gate).

## RUL-47 — List-item rows and row-form detection wait for public corpora

**Date:** 2026-10-25.

**Decision:** Rows on list items and the detection of row forms are deferred until public repositories show whether they are needed. The deferral does not cover `detect` proposing an Entry shape for a File registry from the rows its declared Row form gives, which is allowed (RUL-118).

**Informs:** ADR-9 (file registries).

## RUL-48 — A minimal VS Code extension

**Date:** 2026-10-25.

**Decision:** A minimal VS Code extension is built with the language server and published only with distribution.

**Informs:** ADR-3 (one engine per clone, thin doors).

## RUL-49 — Section numbers with a letter get their own label shape

**Date:** 2026-10-25.

**Decision:** Numbering such as `7a`, `7a.1` or `14a` is read by a new label shape, `section`, beside `number`; documents are not renumbered to fit the tool.

**Informs:** ADR-4 (two forms; the slug policy; no shared forms).

## RUL-51 — A file name written as an Address is refused

**Date:** 2026-10-25.

**Decision:** An Address whose segment is a file extension, such as `ADR-12.md` in prose, is refused `E-CITE-SECTION`, with the code-span fix in `next:`.

**Informs:** ADR-7 (one Citation definition).

## RUL-52 — The CI entry point is built beside the MCP door

**Date:** 2026-10-25.

**Decision:** A GitHub Action running `tessr check` is built with the MCP door, as the third door over the engine.

**Informs:** ADR-14 (the CI gate).

## RUL-53 — What a reset releases

**Date:** 2026-10-26.

**Decision:** A reset releases exactly the active rows whose number the document does not state, and the rows two histories granted differently; numbered and retired rows are kept. A file states its number when its path holds it as digits, and a row when its id does. A number kept by chance is listed in the plan, and `tessr retire` ends it.

**Informs:** ADR-13 (red buttons and reset).

## RUL-54 — A reset also reconciles lost or divergent histories

**Date:** 2026-10-26.

**Decision:** A reset makes every known history of the Ledger a parent of the reset commit, so a deleted Ledger on which a fresh clone has minted is recovered without editing refs by hand.

**Informs:** ADR-13 (red buttons and reset).

## RUL-55 — A Citation of a released id is refused

**Date:** 2026-10-26.

**Decision:** A Citation of a released id is refused, `E-CITE-RELEASED`, naming the former document, rather than resolved as a tombstone.

**Informs:** ADR-13 (red buttons and reset).

## RUL-56 — Non-interactive confirmation of a red button

**Date:** 2026-10-26.

**Decision:** Beside the interactive prompt, `--confirm <registry>` with the plan's `--digest` confirms a red button, the digest checked by the engine.

**Informs:** ADR-13 (red buttons and reset).

## RUL-57 — Clients are allowed by exact name

**Date:** 2026-10-26.

**Decision:** The MCP door admits clients by exact name from the Desired state, re-checked on every request; no per-client tokens on stdio.

**Informs:** ADR-12 (the MCP door).

## RUL-58 — The MCP door denies by default

**Date:** 2026-10-26.

**Decision:** With no `[mcp]` table, no client is admitted.

**Informs:** ADR-12 (the MCP door).

## RUL-59 — Bound defaults and fill order

**Date:** 2026-10-26.

**Decision:** Responses default to 100 items per list and 65 536 bytes per response, neighbours filled before the node's text.

**Informs:** ADR-12 (the MCP door).

## RUL-60 — The kill switch is per clone and ends sessions

**Date:** 2026-10-26.

**Decision:** The kill switch is per clone, persisted in the runtime state; open sessions end at their next call.

**Informs:** ADR-12 (the MCP door).

## RUL-61 — The MCP door is stdio only

**Date:** 2026-10-26.

**Decision:** The door uses stdio only; the HTTP transport, its authentication and the public door's limits are designed with the public door.

**Informs:** ADR-12 (the MCP door).

## RUL-62 — check refuses any shallow repository

**Date:** 2026-10-26.

**Decision:** In a shallow repository `check` exits 2, `E-CHECK-SHALLOW`, before judging, for every tree, so its verdict never depends on which citations need history.

**Informs:** ADR-14 (the CI gate).

## RUL-63 — CI judges the merge commit

**Date:** 2026-10-26.

**Decision:** On a pull request, CI judges the merge commit the checkout produces, the tree the default branch would hold.

**Informs:** ADR-14 (the CI gate).

## RUL-66 — The watching clause moves to the first surface needing a warm index

**Date:** 2026-10-26.

**Decision:** AC-31's watching clause (no Ledger ref moves while the engine watches) moves to the surface that could first need a warm index; the criterion tests the index writer that exists, a query after each edit.

**Informs:** AC-31; ADR-15 (the kept state, whose watch fills no index).

## RUL-67 — adopt across registries is all-or-none per Registry

**Date:** 2026-10-26.

**Decision:** One `adopt` naming files of several registries is checked whole before any write, then lands one Ledger commit per Registry in registry-key order; a refusal after an earlier Registry landed names what landed.

**Informs:** ADR-5 (adoption in place; derived states; retire; human ids only).

## RUL-68 — An engine of another build is restarted, not refused

**Date:** 2026-10-26.

**Decision:** A client meeting an engine of another build stops it and starts its own, instead of refusing; `shutdown` is accepted from a client of any build.

**Informs:** ADR-3 (one engine per clone, thin doors).

## RUL-69 — A retired Entry declares its own id

**Date:** 2026-10-26.

**Decision:** A retired Entry whose recorded file or row the Judged tree still holds declares its own id there, as a bound one does, so its heading is never counted among its citers.

**Informs:** ADR-7 (one Citation definition).

## RUL-70 — Go-to-definition on a retired id reaches its tombstone

**Date:** 2026-10-26.

**Decision:** On a Citation of a retired id, definition returns the retired Entry's declaration site when the Judged tree still holds its recorded file or row, otherwise no location.

**Informs:** the User guide's chapter on the LSP door.

## RUL-71 — This repository's Citation scope and Registry set

**Date:** 2026-10-26.

**Decision:** The Citation scope excludes the fixtures (`tests/fixtures/**`) and keeps the rest of `tests/**` and `src/**`; the empty registries whose prefixes were the fixtures' vocabulary are withdrawn, and a prefix is checked against `tests/`, its fixtures included, before it is declared.

**Informs:** no ADR: it governs this repository's own documentation.

## RUL-74 — The MCP door serves the current protocol revision

**Date:** 2026-10-26.

**Decision:** The door serves the current MCP revision, `2026-07-28`, beside the older handshake revisions that clients still use; stdio only, the network transport and its authentication still deferred.

**Informs:** ADR-12 (the MCP door).

## RUL-75 — A client is admitted by its launch argument

**Date:** 2026-10-26.

**Decision:** The name checked against `mcp.clients` is the `tessr mcp --client <name>` argument the project's plugin file sets, in both protocol eras, never the self-reported `clientInfo`; this is not authentication.

**Informs:** ADR-12 (the MCP door).

## RUL-76 — The stdio door has a configurable rate limit

**Date:** 2026-10-26.

**Decision:** Rate limiting is not deferred: one `tessr mcp` process serves at most `mcp.max_calls_per_minute` tool calls in any 60 s window, the default fixed from recorded real sessions.

**Informs:** ADR-12 (the MCP door).

## RUL-77 — The schema-bump commit is judged by its own configuration

**Date:** 2026-10-26.

**Decision:** `check` judges with the Desired state when the tool can read it, otherwise with the Judged tree's own configuration, and the stamp says which; only a schema change triggers it, and a commit that bumps the schema and also changes the Registry set, `citations.exclude` or a Document form is refused `E-CHECK-BUMP`.

**Informs:** ADR-8 (check, the only tree gate).

## RUL-78 — A row-form change during a bump is not refused

**Date:** 2026-10-26.

**Decision:** Only a Document form counts as a form for the bump rule; a change to a Row form is judged by its own configuration and is loud, not silent.

**Informs:** ADR-8 (check, the only tree gate).

## RUL-79 — The rate limit's default comes from the agents' own sessions

**Date:** 2026-10-26.

**Decision:** The sessions that fix the rate limit's default are recorded from agents doing their ordinary work over this repository through the door, never from scripted bursts.

**Informs:** ADR-12 (the MCP door).

## RUL-80 — The documentation review follows the MCP door, red buttons and CI

**Date:** 2026-10-26.

**Decision:** The review and rework of Tessera's documentation as a whole comes once the MCP door, red buttons and CI are built, before the public repositories.

**Informs:** no ADR: it orders the work, which the Tasks registry carries.

## RUL-81 — Branch protection makes the check required, with no exemption

**Date:** 2026-10-27.

**Decision:** This repository's default branch requires the `tessera` check for everyone, administrators included; getting past it is a visible act: the protection is turned off, the change lands, and the protection is turned back on.

**Informs:** ADR-14 (the CI gate).

## RUL-82 — CI fails on findings by default, configurably

**Date:** 2026-10-27.

**Decision:** The CI gate runs on the branches its workflow triggers it for; findings fail the job by default, and a project may choose to report them without failing; a run that cannot judge always fails.

**Informs:** ADR-14 (the CI gate).

## RUL-83 — False positives go to an ignore list

**Date:** 2026-10-27.

**Decision:** A finding the project judges a false positive is ignored by name in a declared, reviewed list read from the default branch; each entry names one finding by code, path and Address with a count, never a whole code, path or pattern; an entry that no longer matches is itself a finding; nothing else silences `check`.

**Informs:** ADR-11 (an ignore list, not a bypass).

## RUL-85 — The ignore list is .tessera/ignore.toml

**Date:** 2026-10-27.

**Decision:** The list is its own file, `.tessera/ignore.toml`, with its own schema; "accepted" was rejected as ambiguous.

**Informs:** ADR-11 (an ignore list, not a bypass).

## RUL-86 — CI severity is an Action input

**Date:** 2026-10-27.

**Decision:** The severity is the Action input `on-findings`, `fail` by default or `report`, set in the workflow file, so the commit hook and a local `check` keep failing on findings.

**Informs:** ADR-14 (the CI gate).

## RUL-88 — This repository's CI keeps its triggers and runs again

**Date:** 2026-10-27.

**Decision:** The `tessera` workflow runs again, on pull requests and on pushes to the default branch only, with no trigger on every branch.

**Informs:** ADR-14 (the CI gate).

## RUL-89 — Branch protection is enabled after the documentation refactor

**Date:** 2026-10-27.

**Decision:** The required check is switched on once the documentation refactor is done, not when CI resumed.

**Informs:** ADR-14 (the CI gate).

## RUL-90 — All documentation lives under docs/

**Date:** 2026-10-27.

**Decision:** Every document of the repository's registries lives under `docs/`.

**Informs:** no ADR: it governs this repository's own documentation.

## RUL-91 — The acceptance criteria are one file of rows

**Date:** 2026-10-27.

**Decision:** The acceptance registry becomes one file of heading rows, `docs/acceptance-criteria.md`, and Tessera itself must handle the conversion.

**Informs:** ADR-17 (the acceptance registry as single source of truth).

## RUL-92 — Relocation and a change of storage kind keep every id

**Date:** 2026-10-27.

**Decision:** A storage relocation or kind change is judged by its own configuration when nothing else changes with it; `tessr relocate` performs the exact moves and rewrites; a locator of the other storage kind binds by the number it states; one migration pair, directory to heading-row file.

**Informs:** ADR-8 (check, the only tree gate).

## RUL-93 — The plugin test validates what is installed

**Date:** 2026-10-27.

**Decision:** The plugin criterion's test runs the full validation at whatever Claude Code version is installed and fails only when validation fails; a version differing from the recorded one passes and prints a line asking to record it.

**Informs:** the User guide's chapter on convergence, init, agents and the plugin.

## RUL-94 — The acceptance registry is the single source of truth

**Date:** 2026-10-27.

**Decision:** Each criterion's text stands alone in the acceptance registry and cites no document; the documents cite the criteria, each criterion from exactly one place.

**Informs:** ADR-17 (the acceptance registry as single source of truth).

## RUL-95 — Temporary registries

**Date:** 2026-10-27.

**Decision:** A Registry may be temporary (`lifetime`, a schema 6 bump landed alone): an Entry is removed by deleting it, with no verb; a durable file citing a temporary Entry is refused at commit; a temporary Entry is cited without rooting only from other temporary entries.

**Informs:** ADR-16 (temporary registries and rooting).

## RUL-96 — The documentation is drained into four registries

**Date:** 2026-10-27.

**Decision:** The specifications, the design note and the architecture document are drained into a user guide, ADRs, rulings and one tasks file, following the approved map; what fits none waits in `docs/leftover.md`.

**Informs:** no ADR: it orders the work, which the Tasks registry carries.

## RUL-97 — Only the Tasks registry orders the plan

**Date:** 2026-10-27.

**Decision:** No document but the Tasks registry carries the plan; references to numbered steps and phases leave every other document.

**Informs:** no ADR: it orders the work, which the Tasks registry carries.

## RUL-98 — Each criterion's one citing home is an ADR

**Date:** 2026-10-27.

**Decision:** Each acceptance criterion is cited by exactly one list item, in the ADR whose decision it proves, as the approved map assigns them.

**Informs:** ADR-17 (the acceptance registry as single source of truth).

## RUL-99 — An absent Ledger with nothing to judge reads as empty

**Date:** 2026-10-27.

**Decision:** A declared Registry whose Ledger ref is absent is judged against the empty Ledger when the clone shows the ledgers were fetched (or runs in Local mode) and the Judged tree holds nothing that Ledger would decide (no Entry candidate or row in its storage, no Citation of its prefix); the stamp line states it; every other absent Ledger stays `E-CHECK-LEDGER`, exit 2. Widened on 2026-10-28 by RUL-109: the empty Ledger is the case with nothing adopted of the projection, the initial Ledger commit convergence would write, against which an absent Ledger is judged whenever that projection decides everything the Judged tree gives it.

**Informs:** ADR-8 (check, the only tree gate).

## RUL-100 — Quoted words stay verbatim; the no-step rule binds prose

**Date:** 2026-10-27.

**Decision:** A ruling quotes the Founder as he wrote, including mentions of numbered steps or phases; the rule that only the Tasks registry names the plan binds the documents' own prose, not quoted words.

**Informs:** no ADR: it governs this repository's own documentation.

## RUL-101 — check flags a zero-padded lookalike of an Address

**Date:** 2026-10-27.

**Decision:** `check` reports a token that reads as a declared prefix, a dash and a zero-padded number (for example `ADR-001.2`), naming the real Address (`ADR-1.2`), instead of leaving it silently inert.

**Informs:** ADR-7 (one Citation definition).

## RUL-102 — The inferred attributions stand as recorded

**Date:** 2026-10-27.

**Decision:** The attributions recorded in RUL-36 and RUL-43 to RUL-52, where a bare acceptance was matched to the questions it answered by the order in which they had been put, stand.

**Informs:** no ADR: it governs this repository's own documentation.

## RUL-103 — A fully retired Registry may be withdrawn, and a red button purges a Registry's history

**Date:** 2026-10-27.

**Decision:** A Registry whose Ledger holds no active row may be withdrawn from the declaration, and convergence accepts it while its Ledger ref keeps every number it ever granted; a second red button, `tessr purge`, deletes an undeclared Registry's Ledger history explicitly, leaving a floor per prefix so no number is granted twice.

**Informs:** ADR-1 (convergence and withdrawal) and ADR-13 (red buttons).

## RUL-104 — One move verb changes a Registry's storage path and file names

**Date:** 2026-10-27.

**Decision:** One verb, `tessr move`, changes a Registry's storage path, its file-name template, or both, moving every file so every id is kept, and replaces `tessr relocate`; its first use moves the User guide to `docs/user-guide/registries/` under the template `{n:03}-{title}.md`.

**Informs:** ADR-8 (the relocation rule).

## RUL-106 — The documentation refactor's leftovers are dropped

**Date:** 2026-10-28.

**Decision:** Every passage of `docs/leftover.md` is dropped as history git keeps, and the file is deleted.

**Informs:** no ADR: it governs this repository's own documentation.

## RUL-107 — The code is laid out in domain packages that the tests mirror

**Date:** 2026-10-28.

**Decision:** The package is nine domain packages (`foundation`, `documents`, `config`, `registries`, `citations`, `migrations`, `recovery`, `engine`, `doors`) in one import order; `tests/` mirrors them per folder, every test file named after a module of its domain; the configuration schema is kept once, inside the package; the build digest covers the whole package; `service.py` and `markdown.py` move whole, not split.

**Informs:** ADR-19 (domain packages, and tests that mirror them).

## RUL-108 — Audits in their own Registry, one audit at a time; the private predecessor is not named in the public half

**Date:** 2026-10-28.

**Decision:** A durable Registry `audit` (prefix `AUD`, directory `docs/audit`, file names `{PREFIX}-{n:03}-{title}.md`, numbered section headings) holds the audits; the audit comparing Tessera with the private tool states only what it does that Tessera does not and what Tessera does that it does not, and says nothing more about it (the other audits carry no such comparison); one audit runs at a time, each on the Founder's approval; the private tool, Tessera's predecessor, is not named in the public half, and its name left the Lexicon (RUL-171.6). The audit entries' storage form and heading labels were changed by RUL-110.

**Informs:** no ADR: it governs this repository's own documentation.

## RUL-109 — Absent ledgers judged as their initialisation, declarations judged on their own configuration, first adoption from the default branch

**Date:** 2026-10-28.

**Decision:** An absent Ledger, in a clone that shows the ledgers were fetched, is judged against its projection, the initial Ledger commit convergence would write, when that projection decides everything the Judged tree gives the Ledger, and `E-CHECK-LEDGER` (exit 2) otherwise; a tree whose configuration only adds registries is judged by its own configuration, and refused `E-CHECK-DECLARE` when its configuration changes anything else; the adoption that initialises a Ledger reads the Registry's storage in the default branch's commit, never a working tree, so the first Ledger is a function of the Desired state and equals the projection of that commit.

**Informs:** ADR-8 (check, the only tree gate), ADR-1 and ADR-5 (convergence and adoption).

## RUL-110 — Audits are folder entries, and their sections may be dotted

**Date:** 2026-10-28.

**Decision:** The `audit` registry's entries are folders, `docs/audit/{PREFIX}-{n:03}-{title}/README.md`, the baseline's form: an audit's attached files live in its folder beside `README.md`, and the sibling-folder convention (a folder named as the Entry file without `.md`) is removed with its Citation exclude and its dogfood exception; the Citation exclude names the attached files' kinds inside an audit folder, as the baseline's does. The audit Document form takes the Measurements registry's labels, a heading's `section` label (`1.`, `4.1`) with no label required, so the usage-fatigue audit's subsections 4.1 to 4.3 are headings again.

**Informs:** no ADR: it governs this repository's own documentation.

## RUL-111 — init writes the configuration files only, with a Registry drafted for every folder it recognises

**Date:** 2026-10-28.

**Decision:** `tessr init` writes `.tessera/registries.toml` and `.tessera/storage.toml` and nothing else: no
storage directory, no Ledger, no ref, no push, no commit; the first convergence after the declaring commit lands
on the default branch creates the directories and the ledgers, adopting the numbered files of that commit. The
configuration it drafts declares a Registry for every folder it recognises that holds markdown files, the
preset's own registries included, each with its detected file-name template, excludes and Document form; a
recognised folder whose Registry the draft already declares at another folder holding files is reported, never
declared under an invented prefix. The user reviews the drafted files before committing them.

**Informs:** ADR-5 (adoption in place; getting started), ADR-1 (every convergence reads a committed Desired
state).

## RUL-113 — Five Registry capabilities from the private tool's audit are adopted; an Entry's age only warns, in tessr status

**Date:** 2026-10-28.

**Decision:** The five capabilities are specified, in their owning records: citations in files declared as
**history** (once called records) are resolved and listed, never a finding and never rewritten (ADR-7); a Registry may declare **from
where it may be cited**, which generalises rooting (ADR-16); a Temporary registry of heading rows may declare
**required row fields, an open-row cap and a per-row line cap**, all `check` findings (ADR-16); relative markdown
**links and their anchors** must land (ADR-8); **`list` and `kinds`** read every Registry from the CLI and the MCP
door (ADR-12). The **age limit** is opt-in per Registry (`max_age`, in days) and is never a finding: it is a
notice of `tessr status` only, which already exists and is extended, and `check` stays binary (ADR-1). A notice
fires for an Entry present in the default branch's commit that `status` reads when the Entry's grant date, as
its Ledger records it, is more than `max_age` days before that commit's committer date (both as UTC calendar
days), never against the wall clock, so it is a function of the commit and the Ledger heads. Every Ledger
records each row's grant date, a Ledger written before that record is stamped once by convergence, and the
notice names the id, its age, the limit and its `next:` (close it, or move it to a durable Registry).

**Informs:** ADR-1 (no warnings in any verdict), ADR-2 (the Ledger's grant dates), ADR-7, ADR-8, ADR-12, ADR-16.

## RUL-115 — A Registry declares the shape of its entries, and an agent's write meets the same rules before it lands

**Date:** 2026-10-28.

**Decision:** A Registry may declare an **Entry shape**, the written contract of its entries, beside its
naming form and its document or Row form (ADR-21): required sections matched by label or title, in their
order, with closed or open headings; required fields written as labelled lines, each with a value kind
(text, date, the Ledger's grant day, an enumeration, a list of addresses) and an Address type naming the
registries its citations must belong to; line caps per Entry and per section; a count cap for a Temporary
registry; and where the Registry may be cited from, which absorbs the Cite-from policy, rooting being its
temporary default. The row fields and caps specified for temporary heading rows (RUL-113) become this one
model; there is no second mechanism. `check` judges a shape as its own arm, refused at commit and allowed
while drafting; `mint` writes the skeleton; `detect` proposes a shape from the entries already there; and
`enforce = "new"` rolls a shape out to the entries written after it, with a `tessr status` notice counting
the older entries it would refuse. The seam the write-time gate needs is core and cheap: `tessr check
--propose <path>`, which judges a proposed file's bytes as the commit would before they are written. The gate
itself, an agent plugin's hook that refuses an edit the commit would refuse, is named and left to the agentic
layer.

**Informs:** ADR-21 (the Entry shape), ADR-4 (a third declaration), ADR-8 (arm C6, `--propose`), ADR-16
(rooting as the default of cite-from), ADR-1 (the shape notice).

## RUL-116 — Windows is its own track, sooner than the signed binary

**Date:** 2026-10-28.

**Decision:** Windows support leaves the signed-binary work and becomes its own track, ahead of it: first a
survey of what blocks the Python package on Windows, then the package itself running there (installed as on
Linux and macOS, passing the same acceptance suite, the Action no longer refusing a Windows runner), then a
Windows leg in continuous integration. That leg is scheduled for when the repository is public, because a
hosted Windows runner's minutes cost twice a Linux runner's while it is private; until then the port is
proven by runs on a Windows machine, published with their coordinates. The signed binaries keep only signing
and distribution, Windows among their platforms.

**Informs:** no ADR: it orders the work, which the Tasks registry carries.

## RUL-118 — The Entry shape on tessr's own Tasks registry, and detect over declared rows

**Date:** 2026-10-28.

**Decision:**

1. The Tasks registry declares no `max_entries` cap.
2. The Tasks registry's shape gains `Size`, an `enum` field of `S`, `M` and `L`, under `enforce = "new"`:
   every task written after the shape lands carries it, the rows written before are grandfathered and
   counted by the shape notice.
3. RUL-47 defers row lists on list items and the detection of row forms only. `detect` proposing an Entry
   shape for a File registry, read through the rows its declared Row form already gives, is allowed: the
   ADR-21 decision that shape detection reads declared rows and never proposes a Row form stands.

**Informs:** ADR-21 (shape detection over a File registry's declared rows); the Tasks registry's shape,
declared when this repository declares its entry shapes; RUL-47's scope.

## RUL-119 — Three reads answer from memory, with small native programs where speed needs them; Python stays the language

**Date:** 2026-10-28.

**Decision:**

1. **The engine may watch files for `tessr find`, `tessr brief` and the prompt hint only**, asked from the command
   line, the hook or the MCP door. Agents wait on these three all day. When the watch proves that nothing changed
   since the engine last read the files, the engine answers from memory.
   - **Never a stale answer.** A write that finished before the question is in the answer. When the watch proves
     nothing, the engine reads the files again: the same answer, slower. One limit is the watch's own: a program that
     writes through a shared memory mapping is seen once it has unmapped and closed the file.
   - **The target**, when nothing changed since the last question: 1 ms in the engine, 10 ms for the whole command.
     Just after a write, the time to read what changed is added.
   - **No gate relies on it.** `tessr check` and every command that writes read the files afresh.
     A check may come to rely on the watch only when a measurement shows that it needs that speed and that no
     alternative gives better results.
   - **Linux first**, WSL's own disk included. macOS and Windows give the same answers without a watch, until one is
     measured there.
   - A watcher that fills the Derived index stays withdrawn (ADR-15.5).
2. **Python stays the language, with small native programs for these three reads**, wherever a measurement shows that
   Python misses the target.
   - The engine, the doors and the rules stay in Python. A native program does one measured routine and nothing else.
   - Where no native build exists, Python gives the same answer, slower.
   - The program that starts `tessr` may be native. It hands every other command to Python unchanged.
   - Beyond that start, every other command runs in Python alone. The question reopens on the evidence thresholds of
     ADR-3.
3. **The four fixes come next**: index records written without `fsync`, Entry reads in one batch, one history
   pass for every timeline, and a record cache in the engine. They are the next work after the two
   correctness defects the Windows survey found on Linux (the start deadline, AC-183, and the bytes git would
   commit, AC-184), ahead of every feature. Each is done when the performance audit's rows are re-measured with the
   published generator and the result is published.
4. **Fewer, bigger pushes.** A contributor commits locally as often as needed and pushes once, at the end of the
   work, because every push to the remote runs this repository's workflows and bills their minutes.

**Informs:** ADR-15 (the watch); ADR-3 (the language); ADR-22 (the prompt hint); ADR-25.2.10 (the kept state).

## RUL-125 — tessr move rewrites exact markdown links to the files it moves; prose mentions stay listed

**Date:** 2026-10-29.

**Decision:** `tessr move --apply` rewrites every markdown link destination (inline links, images and reference
definitions, outside code) of a tracked markdown file whose resolved target the move relocates, to the target's new
path, keeping the link's form (relative to the linking file's directory, or root-relative when written with `/`)
and its `?query` and `#fragment` as written; `--plan` lists each rewrite, its file, line and column and its old and
new destination. A record (`citations.record`) and a file outside the Citation scope are listed, never rewritten,
and so is the file of an Entry that moves, whose move stays exact so that it keeps its id. A prose mention of a path
is listed, never rewritten. A file whose git conversion changes more than its line endings is refused
`E-REWRITE-FILTER`, as `renumber` refuses it. The move's commit then passes C5 as it passes C2 to C4.

**Informs:** ADR-8 (the move's commit and C5); AC-131 (the README link rewritten).

## RUL-128 — tessr status compares its Ledger view with the default branch, with no clock and no network

**Date:** 2026-11-01.

**Decision:** `tessr status` reads no wall clock and makes no network call to say how far its Ledger view can be
trusted. It compares the two coordinates a clone already holds: when the default branch's commit it reads states a
number above the counter of a Registry's Ledger as last fetched, it gives one advisory view notice for that
Registry, saying the number may have been granted and naming the fetch that refreshes the view. A number minted on
the remote and not yet on the default branch stays unseen until the next refresh: that limit is accepted, because
closing it would take the network, and an age of the view would take the clock and break the byte-identical
`status --json` of two clones.

**Informs:** ADR-1 (a fourth kind in the notices of `tessr status`, a function of that commit and the Ledger heads);
AC-2 (the advisory notices named); AC-7 (byte-identical `status --json`); AC-216 (the view notice).

## RUL-130 — Hover answers only on a Citation that reads as a link, never on a definition

**Date:** 2026-11-02.

**Decision:** Hover and definition answer only on a Citation that opens (UG-5.1), the one an editor shows as a link,
blue and underlined in VS Code's default themes (UG-5.2). Anywhere else both answer nothing: on a node's own line, its
definition span (purple) included, the reader is already at the node; on a Citation with no location, which is not
coloured either, the refusal of a Citation that does not resolve stays `check`'s, published as a diagnostic. References
keep answering on a node's own line, with the node first under `includeDeclaration`. A branch that adds Tessera before
it lands, whose default branch holds no configuration, gets reads that answer nothing and the configuration error as a
diagnostic, never an error response. Every Address in an Entry's front matter is a Citation, the Entry's own id
included, since an Entry declares its id only on its title heading line. A failure of the engine answers the reads
with nothing and is shown once, again only after a read has been answered or the failure has changed.

**Informs:** AC-83 (hover and definition on a node's own line and on a Citation with no location answer nothing;
references keep a node's own line); AC-217 (hover on a Citation with no token answers nothing); AC-221 (front matter);
AC-222 (an editor outside a Tessera clone, the engine's failure, a branch adopting Tessera).

## RUL-131 — Broken citations read red and retired ones grey, without hovering

**Date:** 2026-11-02.

**Decision:** A Citation that opens nothing reads, without hovering, red when `check` refuses it where it stands, and
a muted grey when it cites a retired Entry whose file or row the Judged tree no longer holds. Neither shows a hover
card or opens a definition (RUL-130); a red Citation's refusal stays `check`'s, published as a diagnostic. The server
marks the two with token modifiers, LSP's standard `deprecated` for the retired case and one of Tessera's own for the
refused case, and the colours are defaults of the VS Code extension's manifest, which a user setting changes. Which
citations fall in each set, the modifiers' names and the colours are the design's (UG-5.1, UG-5.2), not part of this
ruling.

**Informs:** AC-223 (the two tokens, their defaults and the user settings); AC-217 (a Citation with no location has a
token when it cites a retired Entry or `check` refuses it, and the legend gains two modifiers); AC-220 (the legend).

## RUL-132 — Citations in Claude Code: the mod draws the Address itself as a link, on a branch, one piece of work at a time

**Date:** 2026-11-03.

**Decision:** In Claude Code, a registry Address an agent writes is drawn as a link by a mod that rewrites the reply's
drawing, the Address itself being the link, never a path appended after it; the display hook that appends paths is
dropped. The links appear while the reply is written, not only when it ends. A plain click and a ctrl-click both open
the cited file at its line. Pointing at a link shows the card the LSP door's hover shows, where Claude Code allows it.
A difference between WSL, Windows and Linux is settled by a setting the user chooses, not by the mod guessing. The
work happens on a branch of this repository, starting from the prototype an unattended run made, one piece of work
at a time.

**Informs:** AC-217 (the hover card and the Citation that opens, as the editor shows them).

## RUL-133 — In VS Code the extension links registry addresses in every terminal, ctrl-click over plain click

**Date:** 2026-11-03.

**Decision:** In VS Code, Tessera's extension provides the links of registry addresses in every terminal, found and
placed by the engine, the extension parsing nothing; a ctrl-click opens the cited file at its line in a normal tab of
the workspace's side. The extension's declaration, an environment variable in its terminals, makes the Claude Code mod
draw no link there: it colours each Address that opens, as text, so the pointing and the ctrl-click stay the
extension's; this refines RUL-132's "a setting the user chooses": a fact the editor declares is not the mod
guessing. Inside VS Code the plain click gives way to the ctrl-click; outside VS Code the mod keeps both its drawing
and its plain click. The tooltip is one line of text: the card's first two lines joined, the Address, its title, its Registry, its path and line, and its state. The drive-letter link target is dropped.

**Informs:** AC-217 (a Citation that opens, as the editor shows it); AC-225 (the hover budget a terminal sweep must keep).

## RUL-134 — In a Claude Code reply a retired Address reads in italics and a refused one plain; the italics are an option

**Date:** 2026-11-03.

**Decision:** In a Claude Code reply, an Address that opens is drawn as a link (RUL-132, RUL-133); an Address of a
retired Entry whose file or row is gone is drawn in italics by default, and a user option turns it back to plain text;
an Address `check` refuses is drawn as plain text, whatever the option. The strikethrough first chosen for it is not
drawn: Claude Code shows Markdown's as written, and the only strike it draws stays in a copy of the text. Which
addresses are retired or refused is the editor's classification (UG-5.1), answered by the engine for a reply's text;
the option's name and the marks' syntax are the design's (UG-5.2), not part of this ruling.

**Informs:** AC-227 (each Address of a text answered with its kind, as the editor's tokens classify it); AC-229 (a
reply's link, italics and plain text, and the option).

## RUL-135 — The Markdown preview shows the editor's colours and links, built once a speed gate passed; VS Code's link default kept

**Date:** 2026-11-03.

**Decision:** VS Code's own Markdown preview shows the editor's colours: a Citation that opens, a definition, a
Citation `check` refuses and one of a retired Entry whose file is gone read as in the editor, and a Citation that opens
is a link to its definition; no viewer of Tessera's own is built. The extension contributes a markdown-it plugin and a
preview stylesheet; the plugin places the spans the server answers and parses no Address, so the preview cannot
classify an Address apart from the editor. The server's side was built and gated first, on the condition that preview
work never delays a gesture; the extension was built once that gate passed. A link to another document follows VS
Code's own setting, whose default is kept: the extension's manifest declares no default of its own for it, and the guide
documents the value that opens the target in the editor at the definition's line.

**Informs:** AC-230 (preview work never delays a gesture, the gate); AC-231 (the preview's spans and the editor's
tokens, one classification); AC-232 (the preview's colours and links, VS Code's own HTML).

## RUL-139 — Rewrite everywhere, never amend: a document states what holds now, and what is no longer true is retired with its successor

**Date:** 2026-11-06.

**Decision:**

1. **A document states what holds now.** A change overwrites the text in place, with no marker, no date and no
   account of what it said before. A reason that is still true is part of the text, in the present tense.
2. **What is no longer true is retired with its successor.** A ruling or an Entry that a later decision makes false
   is retired (`tessr retire --by`), its reason in the Ledger. When part of it stays true, a successor holds that
   part, in the Founder's original words. A retired row leaves its file; its tombstone answers for it.
3. **History lives in git and in the Ledger**, never in the documents.
4. **Audits and measurements keep their dates**: there a date is the coordinate the Entry describes, not a change
   log.

**Informs:** RUL-140 and RUL-142 (what stays true of the rulings retired).

## RUL-140 — Did you mean answers term misses and Address misses by Address and title; a short brief's coverage collapses to counts

**Date:** 2026-11-06.

**Decision:** "Did you mean" answers term misses as well as Address misses: a resolution refusal names the nearest
addresses to ask for, by Address and title only, never their content, and never resolving one. A short brief's
coverage collapses to counts. This is what stays true of `RUL-112`, retired with this ruling as its successor
(RUL-139); the knowledge cache that ruling gated is retired.

**Informs:** ADR-10 (resolution and "did you mean").

## RUL-142 — No catalogue of everything in the agent's context; a prompt hook points at declared addresses

**Date:** 2026-11-06.

**Decision:**

1. **No catalogue of everything.** A listing of every Entry in the agent's context is not built: its size grows with
   the repository.
2. **The prompt hook is built, ungated**: a deterministic, best-effort match of the user's prompt against declared
   addresses, names and Entry titles, injecting a short note of pointers, never an answer, silent on no match and on
   any failure (ADR-22).

This is what stays true of `RUL-123`, retired with this ruling as its successor (RUL-139); the agent's own catalogue
was retired with the knowledge cache.

**Informs:** ADR-22 (the Prompt hint).


## RUL-146 — The declaring commit signs the Registry bindings of the global ledger's creation; no name matches ignoring case

**Date:** 2026-11-07.

**Decision:**

1. **The declaring commit signs the Registry bindings of the global ledger's creation.** The creation is a function
   of the default branch's commit, authored by Tessera's fixed identity, and binds exactly the registries that
   commit declares; the person who signs them is that commit's author, since committing the declaration is the act
   that declaring requires. A creation signed by the first clone to converge is rejected: two clones would
   build different objects, and the signer would be whoever converged first. A creation that binds no Registry,
   followed by a signed `adopt`, is rejected: the default branch would be red from the merge until the act.
2. **No name matches ignoring case.** A declaration lists each spelling it signs for, and an alias is the way to
   add one ("ubCode" with the alias "ubcode"). A per-name case flag would declare forms no one wrote and that the
   preview cannot list. The question reopens only on evidence from the evaluation of declared names on a private dogfood
   repository.

**Informs:** ADR-23 (the creation's signer, and the per-name case flag among the rejected alternatives); AC-259 (every Registry is an Entry of the Global registry).

## RUL-147 — Tessera is two towers of five floors: the policies of the Knowledge base, and beside them what agents can do

**Date:** 2026-11-07.

**Decision:**

1. **Positioning: determinism, not RAG.** Every byte Tessera serves is a document's own text, or derived from it
   deterministically. One mechanism works on every floor: an Address, a declared policy, a gate that
   refuses.
2. **Two towers of five floors, joined on every floor by a bridge** (MCP, plugins, the harness). The left tower is
   Tessera, the policies of the Knowledge base; the right tower is the agentic layer, what agents can do, beside
   Tessera and never on top of it.
   1. **Registries**, numbered and addressable knowledge, beside **the brief** (`brief`, `hint`, the MCP door).
      Built.
   2. **Snapshot and view policies**: deploy a controlled snapshot of the Knowledge base, each view showing what its
      owner chooses, from one source; beside it, the same Address everywhere. Planned.
   3. **Writing policies**: what agents write stays in a form the user can understand and validate at every step;
      beside it, each write checked as it happens, so nothing malformed or unresolved lands. Planned; its first
      stone is temporary and durable registries (ADR-16).
   4. **Graduation policies**: agents write fast in temporary registries, and the user decides what graduates;
      beside it, nothing durable until it graduates. Planned.
   5. **Execution policies**: a human-readable runbook, a Registry, and an executor skill pointing at it produce a
      runlog, every step certified by scripts, gates and hashes and recorded; beside it, a harnessed agent in a
      controlled environment exposing only the tools chosen. Planned.
3. **Floors 1 to 4 are one repository, not one engine.** Floor 5 is the most decoupled, and rests on the Knowledge base.
4. **The words every public surface keeps:**
   - "policies", never "rules", which also keeps the floors apart from the Rulings registry;
   - "references can't rot", never "facts can't rot": Tessera checks citations, not truth;
   - "nothing malformed or unresolved", never "nothing wrong";
   - floor 5 promises traceability and a controlled environment, never rollback: the world cannot be rolled back;
   - never "No Bash".
5. **Out of the vision**: storage abstraction (the former second floor, which put git, SQL or a cloud store behind
   semantic actions) is dropped, since a section's identity rests on `git blame` and another backend would
   reinvent history, and no user needs it; the second floor is the controlled snapshot instead. A private tool is the
   predecessor and prototype, not named in the public half, and no component. A private product is a special case,
   outside the vision.

**Informs:** the README's section "Two towers" and `docs/images/tessera-two-towers.png`; ADR-16 (temporary and
durable registries, the third floor's first stone); RUL-148 (storage's configuration
merged into `registries.toml`, and git the only storage).

## RUL-148 — One configuration file: storage is declared in registries.toml, and git is the only storage

**Date:** 2026-11-07.

**Decision:**

1. **The declaration is the Desired state.** Tessera validates its configuration strictly and refuses to run on an
   invalid one; otherwise it converges to the declaration (it creates the storage, initialises each Registry's
   counter).
2. **One configuration file.** `.tessera/registries.toml` declares the project, its registries, where each lives
   (its `storage` table: kind, path, file-name template, exclusions), the remote that holds the ledgers and the
   Global registry with its declaring files. `.tessera/storage.toml` is removed.
3. **Git is the only storage.** No other backend is supported or planned: a section's identity rests on
   `git blame`, and another backend would reinvent history.
4. **`RUL-1` is retired with this ruling as its successor**, which holds the part of it that stays true.

**Informs:** ADR-1 (one configuration file, its schema and the migration); ADR-4, ADR-5, ADR-8, ADR-9 and ADR-23
(the configuration they name); RUL-147 (storage abstraction out of the vision); AC-3 and `AC-264` (the configuration
and the bump that merges it).

## RUL-150 — Text output is coloured only on a terminal: yellow for a notice, red for an error or a destructive confirmation, green and blue unused until a line earns them

**Date:** 2026-11-09.

**Decision:**

1. **Colour marks only what asks for attention, and only its label.** Yellow marks a warning: the
   `notice[<kind>]` label of each notice `tessr status` prints. Red marks danger: the `error[<CODE>]` label of every
   refusal, and the confirmation line `tessr reset` and `tessr purge` ask you to answer by typing, the last moment
   before an apply that cannot be undone. The sentence after a label stays plain, since yellow text reads poorly
   on a light terminal theme and the label alone draws the eye. No data row, header, stamp label or `next:` line is
   coloured.
2. **Green and blue stay unused until a line earns them.** No command prints a line that states a clean verdict
   (a clean `check` prints its stamp alone), and a colour no line uses is not defined. A line that later states a
   verdict worth marking is ruled when it comes.
3. **Colour only on a terminal.** It is decided for each stream on its own, in the CLI process, by the first rule
   that applies: `--color=never` gives none and `--color=always` gives colour, `--color=auto` being the default;
   `NO_COLOR` set to a non-empty value gives none (no-color.org); `TERM=dumb` gives none; then a stream that is a
   terminal gets colour, and a pipe, a file or a CI log gets none. A Windows console whose virtual terminal
   processing cannot be turned on gets none. `FORCE_COLOR` is not read: its values mean different things in
   different ecosystems, and `--color=always` forces colour with one meaning.
4. **Never on `--json` or the doors.** `--json` carries no colour whatever `--color` says, and neither do the MCP
   door, the LSP door and the Prompt hint. The engine never colours: it answers JSON, and the CLI process that
   renders the text applies the colour, so colour depends on the reader's terminal and environment, never on those
   of the process that started the engine.
5. **A pure overlay over the plain bytes.** A span is preceded by `ESC[33m` (yellow) or `ESC[31m` (red) and
   followed by `ESC[0m`, and it ends on the line it starts on. Removing those sequences from a coloured output gives,
   byte for byte, the output of the same command under `--color=never`; widths are counted on the plain text, so
   colour moves no column. Every byte-identity promise is a property of the plain output.
6. **Colour moves nothing between streams.** A refusal goes to standard error, and every other line, each notice
   included, to standard output, as before.
7. **Where the rule is stated.** UG-19.4 states it, written from this ruling; UG-13.4 gives the notice its label,
   UG-18.1 the confirmation `reset` and `purge` ask for, and UG-7.1 states the byte identity of `check`'s output
   as a property of the plain output.

**Informs:** `AC-266` (the criterion that proves every decision above); AC-265 (the `tessr status` whose notice
label is the first yellow span).

## RUL-151 — Writing rules: the User guide holds reference and no history, a decision record keeps history to the bare minimum, measurements and rulings are history by nature

**Date:** 2026-11-10.

**Decision:**

1. **The writing rules are stated once, in ADR-24.2**, one section for each kind of Registry, with how a writer
   tells reference from history; a skill points every writing agent to it, as the house wording skill points to
   ADR-23.2.5.1.
2. **The User guide holds reference and no history, as a hard rule**: for the user, tight, task-first, with short
   examples; it cites the criterion or the decision behind a behaviour where relevant; no date, commit id,
   measurement or account of how a behaviour came to be.
3. **The exact reference material stays in the guide**: help texts, error tables, output formats, option lists.
4. **Nothing is lost**: a fact leaves the guide only once it lives in a MEAS, ADR or RUL Entry, and the guide
   cites it there; provenance alone is the exception (decision 8 of this ruling).
5. **UG-5.1 is the trial chapter**, reviewed by the Founder in full; the other chapters follow in batches reviewed from
   a sample.
6. **A decision record keeps prose and history to the bare minimum, as a soft rule**: it states the decision
   as state and is not purged, until design notes, the Temporary registry of decisions, and their graduation exist.
7. **A measurement and a ruling are history by nature**: prose is expected there, kept short as hygiene.
8. **Provenance alone goes to git**: the commit that built or changed a behaviour, or the day it landed, leaves
   the guide with no new home and no Citation, since git's history keeps it.
9. **An audit and a baseline are history by nature**, as a measurement and a ruling are.
10. **A criterion, a task and a Lexicon row's Meaning hold no history**: a criterion states a property a test
    proves, a task states work, and a Meaning states what the name means.
11. **Each User guide chapter opens with what the user gets, then a walkthrough, then the reference**: a short,
    concrete example such as a before and after, then a short numbered walkthrough of the task; the reference
    follows, holding what decision 12 of this ruling says.
12. **The User guide holds only the user's and the integrator's side**: how to use the tool and how it behaves
    from where they stand, what an editor-plugin author needs included, such as the token legend. Mechanism prose
    does not belong there: a sentence that states a guarantee becomes a tested criterion, one that states a reason
    goes to the ADR, and the rest is dropped, the code being the authority on how it works. Mechanism prose needs no
    home.
13. **No technical specification Registry beside the User guide**: it would be a second description of each
    behaviour, kept in step by hand, with nothing testing it. Knowledge that fits nowhere else and is not plain from
    the code goes in the code, as a comment at the site where it is needed, as close to it as possible. A
    doctrine for code comments and for linking code to the documents is not designed for Tessera yet, a closed
    set of comment forms whose citations are checked being its end direction; until it is, such a comment is
    plain and short, at its site.
14. **A User guide chapter's prose cites no ADR, AC, MEAS or RUL**. Its closing sections list them: its acceptance
    criteria, then a last section, "Decisions and measurements", one row per section. A reference to another chapter
    of the guide stays inline where the reader needs it.
15. **A User guide chapter is written in plain sentences**: one idea per sentence, and a list or a table rather
    than a chain of colons, semicolons and appositions.
16. **A User guide chapter holds no glossary**: hovering a declared name, or `tessr brief`, defines it.
17. **A User guide section's title says what the reader finds there, and a section is retitled, never renumbered by
    hand**. A retitle lands in a commit of its own, apart from any change to the section's text. Renumbering,
    emptying or splitting a section goes through `tessr renumber`, which records where each cited section went
    (RUL-153).

**Informs:** ADR-24 (section 2, the writing rules, written from this ruling).

## RUL-152 — The Prompt hint's line labels each item, its name class takes the longest name and skips paths, and a per-name case setting waits for a second sample

**Date:** 2026-11-10.

**Decision:**

1. **The line labels each item it shows.** An item of the name class shows the words of the prompt that matched
   it. An item of the address or title class shows the Entry's title. Every label is cut at 32 bytes of UTF-8, at
   a code-point boundary, and ends with `…`. The rule counts bytes, not characters, as the note's
   own cut does, and the two are the same for an ASCII title.
2. **Items fit a 96-byte line, by need, each with its label or not at all.** Items are tried by class, the name
   class first, then the title class, then the address class, each class in the note's order. An item is shown
   only when the line, counted whole with its closing `(+k more)`, stays within 96 bytes of UTF-8 with it.
   Otherwise it leaves the line, and the next one is tried. An item with no label to give, the Address of a
   retired global entry, is never shown. `<N> relevant` counts every match of the note, shown or not, and
   `(+k more)` counts those the line leaves out. A line that shows no match reads `tessr: <N> relevant`. The
   near-miss groups keep their form, each span quoted: they are never cut or left out, and the matches fit in the
   room they leave.

   On the prompt this rule was first applied to, the line shows `TERM-68`, `TERM-17` and `TERM-1`, each with its
   label, in 92 bytes, and counts
   `TERM-47` and `UG-12.5` as `(+2 more)`. Once the bare addresses take no room, the label of `TERM-1`, the 8 bytes of
   the word that matched it, is tried before the label of `TERM-47` and fits.
3. **The name class takes the longest-name rule and the path rule.** The prompt is read from the left, and at
   each position the longest declared name that matches there is taken. No name matches next to `/` or `\`, or
   when it is followed by `.` and a word character. Case-folding stays.
4. **No per-name case setting for now.** The question is reopened when a sample from a repository where Tessera
   is not the subject, labelled the same way, shows that common words are a material share of the false
   pointers.

**Informs:** ADR-22 (section 2, the name class and the line); ADR-23.2.1 (the Prompt hint's row); AC-201; AC-202.

## RUL-153 — Refactoring has two ways, sync and replace; a grant is recorded on the Ledger and every move in the tree; a mint never finalises a draft

**Date:** 2026-11-10.

**Decision:**

1. **Refactoring has two ways.** A user works ahead of the Ledger, in a draft: a branch that holds provisional
   ids, moved sections and, with the second step, structural changes. The draft comes back by `tessr sync`, a
   merge, or by `tessr replace`, a force. No draft stays outside both, and a draft may come back by `replace`: its
   provisional ids are then numbered in the new history.
2. **When a user drafts.** A mint against an unreachable remote refuses unless `--provisional` is passed. With a
   reachable remote, `--provisional` is the explicit choice to refactor, and it grants a Provisional id. Local mode
   never needs a draft, since the clone's Ledger is the authority and publishing it later keeps every number;
   `--provisional` works the same there.
3. **A mint never finalises a draft.** Only `tessr sync` does, and it may write the working tree for the user.
4. **Every refactor produces an Address map**, old Address to new Address. Tessera computes it, shows every
   Citation it moves, and applies it in one command. A pair that grants a number, a Provisional id to its final
   id, is recorded in the Ledger of its Registry, since grants are the Ledger's job. Every other pair is recorded
   in the tree, in a moves file that is reviewed, reverted and abandoned with the change that makes it, as
   Terraform's `moved` blocks and Antora's page aliases are.
5. **`tessr sync` is the merge.** It grants each Provisional id the working tree states the next number, renames
   its file, rewrites every Citation of it, and records the pair. A recorded draft keeps its number if it has,
   or had in an earlier commit of its branch that this clone holds, the title it was granted under, or, for a
   file drafted for adoption, its path or row, unless the Ledger released that number. Any other draft under that
   id gets a new number. Sync also rewrites every Citation that a move of the tree's moves file covers. It never
   changes what a granted id means. This replaces `RUL-35`.
6. **`tessr renumber <from>=<to>` records a section move in the moves file.** A User guide section may be
   renumbered, emptied or split, provided the restructure lands with its `tessr renumber`. This replaces decision
   17 of RUL-151 for renumbering; its retitle rule stands.
7. **A draft may be committed on a branch other than the default.** On such a branch the commit hook warns instead
   of refusing. The default branch, and a check of a commit such as a pull request's, keep refusing the draft
   until `tessr sync` has granted its number.
8. **`tessr replace` is the force, and a red button.** Its first version is a quiet start-over. It makes a
   branch's numbering of one Registry its history from `counter_start`, written as a Ledger epoch, so that no clone
   reads it as a Ledger moving backwards. Its plan scans the open branches, and `--abort` undoes it until the
   branch lands. Its apply needs the Registry name, the plan's digest and the highest old id it grants again, each
   typed. Never twice is given up, on purpose, across a replace. There are no generations yet: `check` does not
   judge a Citation by the history it was written against, so a Citation an open branch wrote against the replaced
   history, and that the scan did not list, is a stated limit.
9. **Any major change is part of drafting.** A tree is read in the Document form it declares, and a form change
   is a refactor: `migrate` records its Address map in the moves file and writes no Ledger. With the second step a
   draft also carries a Registry's declaration, its relocation and its prefix, each judged from the tree that
   declares it.
10. **`reset` and `purge` become plumbing**, `tessr ledger reset` and `tessr ledger purge`. `--forget-numbers`
    leaves the refactor path.
11. **`--provisional` becomes `--draft`, and Provisional id becomes Draft id**, in one renaming batch.
12. **Two steps.** The first ships decisions 1 to 7 and the moves file. The second ships decisions 8 to 10.
    Generations, and the measurement of blame against the 2 s edit-time budget that would gate them, wait for a
    case a quiet start-over does not serve.

**Informs:** ADR-2 (section 2, drafts and sync); ADR-6 (section 2, the moves file); ADR-1 (section 2, a draft
carries structure, second step); ADR-13 (section 2, `tessr replace`, second step); ADR-24.2 (a section is
renumbered with its `tessr renumber`); AC-12; AC-58; AC-170; AC-274; AC-275; AC-276; AC-277; AC-278.


## RUL-155 — Floors 1 to 4 are one repository, not one engine; the second floor is a sidecar exporter of a Knowledge base, read like the MCP door

**Date:** 2026-11-14.

**Decision:**

1. **Floors 1 to 4 are one repository, not one engine,** as RUL-147.3 states.
2. **The second floor is a sidecar,** in the manner of a metrics exporter beside the service it reads: it runs next to
   Tessera and depends on it through the engine's protocol only, never by importing Tessera's code. A change to the
   sidecar reruns the sidecar's tests; a change to Tessera reruns its own tests and the sidecar's contract with it.
3. **What the sidecar makes:** a compressed Knowledge base in a format still to be defined, deployable anywhere and
   read as the MCP door reads Tessera today.
4. **Where view policies live:** in the sidecar, as a declarative file saying what each view shows (public,
   private). Deploying that file by GitOps, per the policies it states, is the direction, not a decision.
5. **Not now:** nothing of the second floor is designed or built until the Founder opens it.
6. **A Citation that crosses a view's boundary**, a public Entry citing a private one, is decided by a policy the
   user chooses per view: block, remove, allow or redact. The writing policies of the third floor make it rarer,
   since they can state which registry may cite which, but they are not a prerequisite of the second floor.

**Informs:** RUL-147; ADR-3 (one engine per clone, thin doors), whose protocol is the sidecar's boundary; the README's
section "Two towers".

## RUL-156 — The first adoption of a private dogfood repository: deleted entries removed and ready to graduate, the Document form covers any declared convention, history excluded, a title cites nothing

**Date:** 2026-11-16.

**Decision:**

1. **Entries a folder once held and no longer holds.** Declaring a Registry over an existing folder reads the
   folder's history: every number a file of the Registry's form once held, and no longer holds, is recorded as granted
   and removed, so a citation of it is judged against that state instead of refusing the declaration. Graduation, an
   entry of one Registry carried into another, is the tower's fourth floor (RUL-147) and is not built; the record of a
   removed entry is shaped so that it can later name the entry it graduated into.
2. **The Document form covers anything a user can declare.** A heading convention a user writes, including one that
   repeats the entry's own id before its label, is declarable, and an Address resolves through it.
3. **A history renumbered under the same prefix is excluded** from judgement (`citations.exclude`), the mechanism the
   adopting repository already uses; the limit is stated where the User guide discusses history.
4. **An entry's own title is not a citation of itself**, padded or not; a padded citation elsewhere stays a finding.

**Informs:** RUL-147.

## RUL-157 — The second floor's design: a hint and a title lookup instead of search, pointers first on every surface, Claude's plugin first, MCP for the rest

**Date:** 2026-11-16.

**Decision:**

1. **No full-text search over a Knowledge base's whole text.** An agent finds its way in through pointers: a `hint` tool that answers the declared addresses and names a text mentions, and a lookup of titles and names that answers addresses and titles, never a node's text. Reading stays the brief of an Address. A search inside the parts that one Registry's declarations select, each hit returned in its node with its Address, is `tessr find` (RUL-198).
2. **Pointers first, on every surface that can carry it**: the tools' own descriptions, which every MCP client shows its agent; a skill, which Claude's surfaces load where a plugin's hook does not run; and the server's instructions, where a client reads them. Tessera's own MCP door gains the same `hint` tool and the same habit.
3. **The second floor's other choices are those recommended with its design and by a market audit of it**: the reader also serves stateless MCP over HTTP; a Knowledge base fetched by URL is pinned by its expected identity; the policy digest stays out of the published file; `export --plan` is the first step; the four cuts that audit proposed; the name `tessr-kb`; `block` by default; `history = false`; a permissive reader and plugin, the exporter under the product's licence, with a permissive copy of the slug function in the reader.
4. **The consumer plugin targets Claude first**; other agents read a Knowledge base through MCP.

**Informs:** RUL-155; RUL-147.

## RUL-158 — One horizon for the repository: Tessera reads nothing behind it, it only moves forward, and moving it is how a registry's numbers restart

**Date:** 2026-11-16.

**Decision:**

1. **History wins.** A number a registry's folder once held stays taken: a purge does not free it.
2. **One horizon for the repository**, declared in the configuration. No history read of Tessera looks behind it. It is not the identity baseline, which only makes `check` faster and never changes a verdict. There is no per-registry start: the registries cite each other, so they share one past.
3. **The start only moves forward.** A move to a commit that does not descend from the current start is refused.
4. **Restarting a registry's numbers** is done by purging its ledger and moving the start past the purge. The move names every number it frees, in every registry, and every numbered folder not yet declared. A reviewed commit is the confirmation: no number is typed.
5. **`--forget-numbers` goes** with it: moving the horizon replaces it.
6. **Built as its own step**, before the repository goes public.

**Informs:** RUL-156.

## RUL-159 — Clearing Tessera is one verb, never an uninstall and reinstall, and a reinstall starts from the newest horizon ever declared

**Date:** 2026-11-16.

**Decision:**

1. **Two acts are destructive**: moving the horizon forward (RUL-158), and clearing Tessera. **One act frees numbers**: moving the horizon. Clearing removes Tessera's state and frees none: a reinstall rebuilds the same numbers from history, and the clear's plan names the move that would free them. Retiring an entry, withdrawing a registry, purging a withdrawn registry's ledger and resetting a registry's bindings stay, and none of them frees a number.
2. **Clearing Tessera is one verb**, `tessr setup clear`, run by a human, its plan shown first. It removes what Tessera installed in the repository and on the remote, and leaves one witness ref recording the clear and the horizon in force. Nobody has to uninstall and reinstall Tessera to reset its state. The horizon moves with `tessr setup horizon`.
3. **A reinstall starts from the newest horizon ever declared** on the default branch, read from git history, never from the first commit. Only a rewrite of git history can take it further back.
4. **A history read never gives one number two identities.** If, within the history it reads, a number was held by one document, deleted, and later held by another, the read refuses and names the commits. Its next step is the owner's: declare the number reused, which keeps the history of every other number, or declare the horizon past the deletion (RUL-199). A document restored with an edit counts as another document: the comparison is exact, and stays so (RUL-199).

5. **Built with RUL-158's horizon.** A purge's `--forget-numbers` left with it: moving the horizon is the only act that frees numbers.

**Informs:** RUL-158.

## RUL-160 — Shell completion: everything tessr takes completes, from the first letter of a verb to the ids and titles of the documents

**Date:** 2026-11-17.

**Decision:**

1. **`tessr` completes in the shell.** It prints its own completion script, which a user loads once, and the script asks `tessr` itself what completes at each Tab.
2. **Everything completes**: every group and verb from its first letters (`tessr sys` proposes `system`), every flag, every registry key, and every allocated id with its title.
3. **Built before the repository goes public.**

**Informs:** RUL-158.

## RUL-161 — Many Knowledge bases for one agent across a company; no generated or disposable Knowledge base; a code map skill proposes and the user acknowledges

**Date:** 2026-11-17.

**Decision:**

1. **One agent may read many Knowledge bases**, each published by the team that owns it, so an agent working across a company answers from the right team's knowledge. A Knowledge base is read where the code is, wherever the documents live.
2. **No Knowledge base is generated and thrown away.** Teams write their registries and export them themselves; what an agent did not see decided is never published as knowledge.
3. **A "code map" skill helps a user map a codebase**: it proposes, and the user acknowledges before anything is written.
4. **Built after the second floor ships a single Knowledge base**, as its next step.

**Informs:** RUL-155; RUL-157.

## RUL-162 — At adoption, numbers are read from history but section identity is judged from the adoption commit on; padding of another width is never rewritten

**Date:** 2026-11-17.

**Decision:**

1. **A first adoption still reads its folder's history for the numbers it removed**, so no number is granted twice and a removed note's last text stays readable.
2. **Section identity is judged from the adoption commit on.** A Citation that resolves at adoption is taken as resolving there; every rename after adoption is judged as before. Tessera promises references cannot rot from the moment it is adopted, not before.
3. **A padded id whose padding differs from its registry's own width is never rewritten by `tessr fix`**, and no `next:` offers to: it may be another numbering of the same prefix. `tessr init` recognises a history titled in another numbering of a drafted prefix, `ADR 0001:` included, and names its exclusion.

**Informs:** RUL-156; RUL-158.

## RUL-163 — A padded id in an unpadded registry is never rewritten, and a short brief counts its citers instead of listing them

**Date:** 2026-11-17.

**Decision:**

1. **A padded id in a registry whose template pads no number is never rewritten**: it may cite another numbering, and Tessera has no width to read it against. The message says what to write.
2. **`tessr brief --short` counts a node's citers and cited nodes per registry**, with a line that names how to list them, instead of printing every one.

**Informs:** RUL-162.

## RUL-164 — tessr init asks on a terminal: each drafted line is a default the user confirms or changes, and an unknown folder is declared, excluded or judged as it stands, as the user decides; an adoption ends safe and true, not green

**Date:** 2026-11-18.

**Decision:**

1. **An adoption ends safe and true, not green.** It modifies no document, no `next:` on its route damages anything, and every finding left is real and says what to do. `tessr check` need not exit 0.
2. **`tessr init` asks.** Each line the draft would hold is a default the user confirms or changes: a Registry's key and prefix, whether a recognised folder is declared at all, and whether a default Registry is created where no folder of documents exists.
3. **A folder Tessera does not recognise is the user's to decide**: declared by him, excluded, or judged as it stands (RUL-165.2). Tessera does not guess a folder's intent from its name.
4. **Every answer has a written form**, so a user who is not at a terminal, an agent among them, reaches the same configuration without being asked.

**Informs:** RUL-156; RUL-162.

## RUL-165 — init refuses to decide without a terminal, an unknown folder may be judged as it stands, and a short brief outlines its text

**Date:** 2026-11-18.

**Decision:**

1. **With no terminal and no draft, `tessr init` decides nothing**: it refuses, and names how to answer, at a terminal or by writing the answers into the draft. `tessr init --defaults` accepts every default, for a script that chose to.
2. **A numbered folder Tessera does not recognise has a third answer, "judge it as it stands"**: neither declared nor excluded, its citations judged as any file's. It is the default where nothing shows the folder is another numbering.
3. **`tessr brief --short` outlines a node's text** (its sections, their Addresses and sizes) instead of printing it; the long brief prints the text.

**Informs:** RUL-164; RUL-163.

## RUL-166 — The adoption route tested on a private dogfood repository is accepted once two refusals name the exclusion; the rulings and the Lexicon are aligned to what was decided since

**Date:** 2026-11-18.

**Decision:**

1. **The adoption route, tested on read-only clones of a private dogfood repository, is accepted**; that repository itself is not adopted or changed. It is accepted once `E-CITE-PADDED` and `E-CITE-UNKNOWN` name the exclusion beside the rewrite or the correction, as `E-CITE-WIDTH` does, so that no `next:` silently damages a deliberate fixture; `init` stops advising an exclusion its draft already holds; a dead link whose target exists but git ignores says so; and the replay shaped like that repository holds a script of such fixtures. No fifth dry run on it is required.
2. **A ruling is amended in place**, never by a later one (RUL-139): RUL-147.3, RUL-155.1 and RUL-164.3 are rewritten to what was decided, and RUL-159 states when it is built.
3. **The Lexicon is a Registry of declared names**, of which this repository's file `docs/lexicon.md` is one.
4. **`AC-142` is retired**: it records a measurement, not a requirement.
5. **The nineteen mechanical inconsistencies an audit of the registries found are corrected** as that audit proposed.

   One of them gave the decision records a single convention for build state (ADR-1.2), which RUL-198
   replaces: build state is computed, and a decision record holds none.

**Informs:** RUL-139; RUL-147; RUL-155; RUL-159; RUL-164.

## RUL-167 — What a newcomer learning tessr from its own output met: no next line may create an error, setup agents asks before editing a file the project owns, and the help explains itself

**Date:** 2026-11-18.

**Decision:**

1. **No `next:` creates an error or damages a file.** A rewrite `tessr fix` would plan onto a removed or retired Entry is a choice, never applied by itself, and its finding says the target is removed.
2. **Every `next:` does what it says**, run as printed, from the state the finding describes.
3. **No finding is hidden behind another**, and a read such as `tessr system hint` names what it cannot resolve rather than dropping it.
4. **A `--plan` changes nothing and refuses nothing it would not refuse for real.**
5. **`tessr setup agents` asks before it edits a file the project already holds**, as `tessr init` asks (RUL-164), and every answer has a written form.
6. **The command line explains itself**: each command's help says what it does, with an example, and a link to fuller examples held in a registry of Tessera's own repository, at the version of the build. Every word the output uses is defined where a newcomer can find it.
7. **Whether findings older than an adoption stop a commit is decided apart**, in a later ruling.
8. **A plan reads, it never moves the clone's view**: `tessr sync --plan` fetches nothing, and a `next:` that only refreshes the view names `tessr system fetch`. `tessr sync` itself still fetches before it numbers drafts.
9. **The prompt hint names the ids it cannot resolve**, an undeclared prefix included.
10. **A commit whose own configuration is valid is judged by it** while the default branch's configuration is broken, so that the repair can land; what loosens judging comes from the newest configuration that was valid.

**Informs:** RUL-164; RUL-166.

## RUL-168 — Debt: at adoption the user decides, per folder, exclude, history, debt or normal; debt is judged, measured and never blocks, and its growth is never silent

**Date:** 2026-11-18.

**Decision:**

1. **Every folder of a repository is one of four outcomes**, decided by the user:

   | Outcome | In the graph | Judged | Blocks a commit | Counted as debt |
   |---|---|---|---|---|
   | exclude | no | no | no | no |
   | history | yes | no | no | no |
   | debt | yes | yes | no | yes |
   | normal | yes | yes | yes | no |

   History is today's record, now read and never judged: it produces no finding.
2. **Debt is held per file or folder.** A finding in a debt file never blocks; a finding in a file that holds no debt blocks as before. Adding a file to debt is an explicit configuration change.
3. **Debt is never silent.** A commit that adds findings to a debt file says so in a notice; `tessr status` shows the debt and how it moved since the adoption; `tessr check` lists debt apart from errors.
4. **The debt is computed each time a Registry is declared**, at `tessr init` and `tessr setup declare`, and the user decides there: accept it as debt, record the folder as history, exclude it, or refuse it and fix it.
5. **The four outcomes, as the table above, are stated in the User guide** where a user meets them.

**Informs:** RUL-164; RUL-167.

## RUL-169 — Debt is held per file and counted from when each file became debt; the history start is named the horizon; the help prints lowercase examples from the installed manual

**Date:** 2026-11-18.

**Decision:**

1. **Debt is held per file.** The owner answers per folder; the answer lists the folder's files as they stand. A file created later is not debt until a configuration change says so.
2. **The commit Tessera never reads behind is the horizon** (`[horizon] start`, `tessr setup horizon`); "history" names only a folder kept in the graph and never judged. RUL-158 and RUL-159 say so in place.
3. **A file's debt is counted from the commit that first made it debt**; nothing resets that count.
4. **The examples the help prints are read from the installed package**, from a registry held in Tessera's repository, so the help and the examples a link names are one source.
5. **The help writes `examples:` and `see:` in lowercase**, as it writes `options:` and `next:`.
6. **The glossary is declared with `tessr setup declare <file> --global`.**
7. **What RUL-113 called records is history** (RUL-168.1); RUL-113 says so in place.

**Informs:** RUL-113; RUL-158; RUL-159; RUL-167; RUL-168.

## RUL-170 — Going public: a fresh public repository from a snapshot of this one, CodeRoast's material kept private, and a licence made appropriate without counsel

**Date:** 2026-11-18.

**Decision:**

1. **Tessera is published as a fresh public repository**, made from a curated snapshot of this one, never by making this repository's history public. It starts with fresh Ledgers after the 0.1 tag: its documents are adopted in place under the numbers their names state, and a number granted only here, a retired one included, is not carried across. This repository is then removed, at the Founder's order given when that step comes; a local backup is kept until he says otherwise.
2. **CodeRoast is the company that makes Tessera, and its product material is private**: the public repository holds no name, prompt, path or audit of CodeRoast's products or tools. A neutral fixture shaped like a real documentation repository stays.
3. **The licence is made appropriate without counsel**: the Business Source License's own text, Notice included, kept verbatim; an Additional Use Grant that only adds to the base grant; a Change Date stated for each release.
4. **No comparison with another tool is published**: comparison records stay private.
5. **The publication itself, the removal of this repository and any tag are each the Founder's order**, given when that step comes.

**Informs:** RUL-158; RUL-160.

## RUL-171 — Scopes: one knowledge base across repositories, each repository judging its own citations, the public half never citing the private one

**Date:** 2026-11-18.

**Decision:**

1. **A Knowledge base is not bounded by one repository.** Every address belongs to a scope. A scope not declared is the repository's own name; the configuration may declare it, so a repository's rename changes no address.
2. **A foreign address** names another scope (`<scope>::<address>`). An address written without a scope is this repository's own.
3. **Each Ledger allocates only for its own repository.** Each Registry has one home repository; no Ledger belongs to an entity above repositories.
4. **My citations, my checks.** A repository judges its own citations of foreign addresses: verified when the foreign scope answers, at the coordinate it was read; refused when the foreign scope holds no such address; unverified, the default, when the foreign scope cannot be read. It never judges the foreign repository's own documents and never proposes a fix to them.
5. **A foreign scope is reached through the configuration**, shared by the whole team; a local setting, never committed, may say where a clone of it already is, so that editors, the language server and plugins open its files.
6. **Public Tessera holds no Measurements, Audits or Baselines registry**: they are the private half of Tessera's Knowledge base, which cites the public half and is never cited by it. The Lexicon's name of the private predecessor tool leaves it.
7. Exporting a Knowledge base (the second floor, RUL-155) exports one scope, the repository's own, under that repository's view policy; the Knowledge base of n repositories is the merge of their files, which judges each file's citations of another scope by the three verdicts of point 4.

**Informs:** RUL-170.

## RUL-172 — A declared name is its own identity: it is cited by its name, never by a number

**Date:** 2026-11-18.

**Decision:**

1. **A declared name is its own identity.** A document cites a name by writing the name or one of its aliases, never by a number. How a rename treats the old name is unchanged by this ruling.
2. **A name's number is never written in a document**: writing one is a finding whose `next:` names the name.
3. **Whether a name has a number at all** is designed next: the design proposes keeping it only as an internal handle, or removing it, with what each costs, and the Founder rules.
4. **No column, key or schema change makes a name's number survive a new Ledger.**
5. RUL-159's promise that a reinstall rebuilds the same numbers holds for documents, whose numbers their files state; a name keeps its identity by its name.

**Informs:** RUL-159.

## RUL-173 — A declared name is scoped: another repository's names are cited with their scope, never imported, and a foreign name that holds spaces resolves

**Date:** 2026-11-19.

**Decision:**

1. **A declared name belongs to its scope.** Declaring a foreign scope imports none of its names: in a citing repository, a name another repository declares is cited with that repository's scope, `<scope>::<name>`.
2. **A repository that wants the bare name declares it in its own Global registry**, an ordinary row whose meaning may cite the foreign name (`Ledger`, meaning: see `tessera::Ledger`). Nothing in Tessera treats such a row apart. The User guide documents the pattern.
3. **A foreign name resolves however it is written**, a name holding spaces or differing in case included (`tessera::Desired State`): the design states where such a token ends, and it is judged as every foreign Citation is (RUL-171.4).

**Informs:** RUL-171; RUL-172.

## RUL-174 — The licence grant stands as rewritten, a name's number is an internal handle, a broken configuration is repaired through the hook, and three smaller confirmations

**Date:** 2026-11-19.

**Decision:**

1. **The licence's Additional Use Grant stands as rewritten**: it only adds to the base grant, evaluation is non-production use with no time limit, and production use by an organisation at or above the US$1,000,000 threshold needs a commercial licence.
2. **A declared name's number is an internal handle** (RUL-172.3): the Ledger keeps it and JSON carries it; no text a person reads shows it.
3. **A configuration on the default branch that is not valid TOML is repaired through the hook** as one that parses and fails validation is, so that no repair needs a push that skips it.
4. **`mint --provisional --plan` stays refused**, as `adopt --provisional --plan` is.
5. **The licence's Unicode Data clause names the tables' new path** in the commit that moves them; its terms are unchanged.
6. **`status --json` names a no longer declared Ledger `undeclared`**; "withdrawn" keeps one meaning.

**Informs:** RUL-167; RUL-170; RUL-172.

## RUL-175 — A Registry being declared has no Ledger anywhere, so a Citation of a number it never granted is unknown, not undecided

**Date:** 2026-11-19.

**Decision:**

1. **A Registry the Judged tree declares and the Desired state does not has no Ledger anywhere**: a Citation of its prefix naming a number its projected Ledger does not hold is refused as unknown (exit 1), not left undecided, and the outcome lists classify it as any other finding.
2. **RUL-99 stands for every Registry the Desired state declares**: there an absent or stale Ledger still gives no negative verdict.

**Informs:** RUL-99; RUL-168.

## RUL-176 — A command example's output is the execution's: an entry's examples run in the order its page shows, on one state, and match byte for byte

**Date:** 2026-11-20.

**Decision:**

1. **An entry's examples run in the order its page shows them, on one state**, from the entry's Setup, as a person typing the page from the top would; no example runs alone. The help's first examples are the start of that sequence.
2. **Every output in an entry is the execution's, never written by hand**: the replay writes each block from the run, and the check fails on any byte that differs.
3. **The manual stays under `src/tessr/manual/`**, since it ships with the package; the User guide's overview and the README carry a line leading to it.

**Informs:** RUL-167.

## RUL-177 — This repository is the private half; the public half is a fresh repository cut from it, so no Ledger act moves the other tools or the comparisons out

**Date:** 2026-11-21.

**Decision:**

1. **This repository is the private half of Tessera's Knowledge base.** The public half is the fresh repository cut from it (RUL-170.1), with Ledgers of its own.
2. **No Ledger act serves the split.** The names of other tools, the comparison records and the comparison tasks stay declared and bound here; the cut leaves them out, and the public repository never declares them.
3. **The split is made properly with foreign addresses** (RUL-171): once the public repository exists, this repository cites the public half through its scope, and the public half cites nothing here.
4. Comparisons with other tools (their decision record, its baseline criteria, and the published-baselines condition of the task that closes the going-public work) stay in the private half; the measurement of the brief against a baseline remains the gate for any communication, its results published as a report, not as a public record; neutral mentions of other tools stay in public prose; figures measured on the private corpus leave the public decision records.

**Informs:** RUL-170; RUL-171.

## RUL-178 — An adoption binds the names its declaring files hold and sets what is old; the security policy's two lines stand

**Date:** 2026-11-22.

**Decision:**

1. **RUL-146 extends to declaring rows:** the Global registry's first Ledger binds every row its declaring files hold at the declaring commit, after its registries, in file and row order; a row the tree refuses keeps its own finding; a row added once the Ledger exists still needs `mint` or `adopt`. The plan of `init` and `converge` lists every name it binds before anything is written.
2. **An adoption sets what is old:** under `enforce = "new"`, the entries a Registry's first adoption adopts count as existing.
3. **The security policy's two lines stand**: a fix lands on the default branch and in the next release, and no earlier version receives one; a report that needs write access to the reporter's own repository, remote or machine account is out of scope.

**Informs:** RUL-146; RUL-174.

## RUL-179 — The MCP door exposes entries and names as resources for the @ picker, attaching the short brief; the prompt hint marks an attached address

**Date:** 2026-11-26.

**Decision:**

1. **The MCP door exposes resources**, lifting ADR-12's non-goal: every bound Entry and every declared name is a resource the host's `@` picker lists; a section is not listed.
2. **A resource read attaches the short brief**, the pointer-first answer; the long brief stays a tool call.
3. **The listing stays cheap**: an address and a title per row, paged, no content.
4. **The prompt hint reads a Tessera resource link as one token** (its scheme word matches no name) **and marks the address it carries as attached**, with no invitation to brief it.
5. **Built after going public**; the contract is the design's.

**Informs:** RUL-142; RUL-157.

## RUL-180 — Every Ledger act has a previewed way back; an act that changes what a citation means is drafted by default, a fresh number is granted at once

**Date:** 2026-11-27.

**Decision:**

1. **Every way a Ledger goes wrong has one previewed command back**, for a numbered Registry and for the Global registry alike; no gap is left to a hand-made push or an internal error.
2. **A retired Entry or a retired or released name can be restored** to its same holder, never to another, by a red-button act (plan, digest, typed key); this relaxes the finality a retirement and a release had.
3. **A draft is a fork of the Ledger's acts held in the tree** (the Moves file), applied by `tessr sync` once it lands; the drafter resolves its conflicts; an abandoned draft leaves no trace. A name may be drafted.
4. **An act that ends or rebinds what a citation means** (retire, release, relink, restore, a name's retirement) **is drafted by default**; `--now` applies it at once. **A grant of a fresh number** (mint, adopt) **is immediate**; `--provisional` drafts it, and a policy may draft every act. Red buttons keep their own confirmation.
5. **A name bound to the wrong Entry stays a stated limit**: it is released, and the right Entry takes another spelling.
6. **Built before going public.**

**Informs:** ADR-34.

## RUL-181 — The User cases registry answers each case a user or an agent meets, ships in the package, and is read through tessr explain

**Date:** 2026-11-27.

**Decision:**

1. **A User cases Registry, prefix `UC`, answers each case a user or an agent meets**: one Entry per theme, one numbered section per question in the reader's words, a short answer that names what Tessera offers and points to the guide and the manual, no mechanism, nothing unbuilt.
2. **It ships inside the package**, beside the manual, and points by relative links.
3. **`tessr explain` is its door**: `tessr explain cases` lists every question, and `tessr explain` of a case's address prints that theme or that answer with its links.
4. **A question with no good answer is a gap**, recorded as a task.

**Informs:** none.

## RUL-182 — A Registry may share a folder, the root included, with files its template does not name; a citation reads an id whatever its padding unless the Registry's cite policy is strict

**Date:** 2026-11-29.

**Decision:**

1. **A Registry may live in a folder it shares with other files, the root included**: its candidates are the files its file-name template names, and no other file of that folder is one. Existing records are adopted where they stand.
2. **A Registry's cite policy is `relaxed` by default**: a Citation reads the number after the prefix whatever its leading zeros, so `ADR-5`, `ADR-05` and `ADR-005` cite the same Entry. **`strict`** keeps today's refusal of a padded id (`E-CITE-PADDED`, `E-CITE-WIDTH`).

**Informs:** none.

## RUL-183 — init drafts a strict cite policy where the tree shows a second numbering, and a file that states the prefix outside its Registry's template is flagged with a rename

**Date:** 2026-11-29.

**Decision:**

1. **Where the tree shows a second numbering of a prefix, `init` drafts `cite_policy = "strict"` for its Registry**; the default stays `relaxed`, and the line can be changed.
2. **A file of a Registry's folder that states its prefix but does not match its template is a finding whose `next:` renames it**; it is never adopted on its own.

**Informs:** RUL-182.

## RUL-184 — tessr fix leaves the files the owner keeps as debt unless a path names them

**Date:** 2026-11-29.

**Decision:**

1. **`tessr fix` with no path leaves the files `citations.debt` lists**; `tessr fix <path>…` rewrites inside the named paths only, debt files included.
2. **Its `fixed:` line counts what it left in debt**, and a debt finding's `next:` is `tessr fix <its path>`.
3. **`tessr sync`, `tessr fix renumber`, `tessr registry move` and `migrate` keep rewriting inside debt files**, since a stale draft id or a moved Registry would otherwise break.

**Informs:** RUL-168; RUL-169.

## RUL-185 — Each version's Change Date is four years from its first public distribution, with no fixed date, and a licence FAQ explains production use

**Date:** 2026-11-30.

**Decision:**

1. **The licence FAQ ships beside the licence**, explaining production use without narrowing anything; the licence prevails.
2. **The Change Date is four years from the date each version is first publicly distributed**, with no fixed date in the licence and nothing for a release to write in it.
3. **Each release keeps the date of its first public distribution verifiable** (its tag and its package upload).

**Informs:** RUL-170; RUL-174.

## RUL-186 — While a tree drafts, nothing it does reaches the shared Ledger until its owner validates the draft

**Date:** 2026-12-01.

**Decision:**

1. **While a tree drafts, nothing it does reaches the shared Ledger**: no act, no `--now`, no sync, no red button writes a Ledger or a ref others read, whoever runs it, a person or an agent.
2. **The owner's validation is the one door out**: `tessr draft stop`, after review, ends the draft, and only from then does what the draft holds reach the Ledger, for everyone.
3. **A User case answers a newcomer who fears breaking things**: start drafting, work freely, review, validate.

**Informs:** RUL-180; RUL-184.

## RUL-187 — A commit about to be refused for a number above the clone's view fetches the ledgers once before it is refused

**Date:** 2026-12-02.

**Decision:**

1. **A commit about to be refused only for numbers above the clone's view fetches the ledgers once**, within a bound, then gives its final verdict; offline it fails soft, at most once a minute.
2. **A commit that passes never reaches the network.**
3. **The proposal written in ADR-26.2.8 is decided.**

**Informs:** RUL-186.

## RUL-188 — A daily mint against a hosted remote has a 2.5 s median budget, and pushing on the last read-back's view is built before going public

**Date:** 2026-12-02.

**Decision:**

1. **A daily mint against a hosted remote has a budget of a 2.5 s median**, measured as the hosted-mint measurement of 2026-12-02 measured it.
2. **Before going public, a mint pushes on the view its clone's last read-back left**, with no fetch first; the push stays a compare-and-swap and the read-back stays, so no number is granted twice.
3. **The throwaway repository of that measurement is deleted**, by the Founder.

**Informs:** RUL-187.

## RUL-189 — Drafting holds against an agent: its exits close, policy.draft all is the opt-in repository-wide guarantee, and every reader learns to draft when an agent handles Tessera

**Date:** 2026-12-02.

**Decision:**

1. **Every finding of the audit of drafting from an agent's side is fixed before going public**: a validation never leaves a refused commit behind a written Ledger, drafting has no exit by editing the Moves file, the rule reaches every agent, and no refusal points an agent to the validation.
2. **`policy.draft = "all"` is the opt-in, repository-wide form of the drafting guarantee**: on every branch, nothing writes what others share until a validation.
3. **Whatever an agent reads about Tessera, and the User guide, the command examples and the User cases, say plainly: if you let an agent handle Tessera, you should probably draft.**

**Informs:** RUL-186.

## RUL-190 — The public repository keeps the decision records, criteria and rulings, and carries none of the Founder's own words

**Date:** 2026-12-03.

**Decision:**

1. **The public repository keeps the decision records, the acceptance criteria and the rulings.** Tasks, measurements, audits, baselines and design notes stay private.
2. **No public file carries the Founder's own words**: the field of each ruling that quotes him, and any quotation of him elsewhere, is left out of the cut; a ruling keeps its date, its decision and what it informs.

**Informs:** RUL-174; RUL-185.

## RUL-191 — The publication pass's calls: what the cut drops and rewords, the reading gate's boundary, and the Founder's words kept nowhere but history

**Date:** 2026-12-03.

**Decision:**

1. **The public cut leaves out the benchmark and competitor rulings**, whose numbers stay gaps; CodeRoast's products are named as a private dogfood repository; a commit id in a public record becomes a date, and a machine where it matters.
2. **A ruling keeps the command names of its day** as dated history, and a decision record keeps its dated amendment notes.
3. **The ruling that gates reading on an agent's behalf stands with its boundary stated**: a reading tool hands a reader what the repository declares on the reader's own request; what reads on an agent's behalf unasked stays gated. RUL-179 fits inside it.
4. **`RUL-105` is retired by RUL-158.**
5. **The Founder's words on a published ruling are kept nowhere but this repository's history**: no file and no second registry holds them.

**Informs:** RUL-190; RUL-179.

## RUL-192 — The Founder validates the registries and every tool, and Tessera goes public

**Date:** 2026-12-04.

**Decision:**

1. **The Founder validates the registries and every tool** on the stabilized state: the User guide and its depth, the command examples, the user cases, the decision records, criteria and rulings, the README, the command line, the editor, the agent plugin, the commit hook and the Action.
2. **Tessera goes public** as `CodeRoasted/tessera`, a pre-alpha, its code and public registries living there alone.

**Informs:** RUL-190; RUL-191.

## RUL-193 — Mint headroom: the 2.5 s budget holds at any number of registries, one push for several ledgers, batch mint with --also, and the read-back stays

**Date:** 2026-12-04.

**Decision:**

1. **The floor is accepted.** A single mint against GitHub stays at about 2.25 to 2.45 s at the median with stock git, since about 1.1 s of it is the host's own write. RUL-188's 2.5 s budget stands and is not tightened, and the engine does not speak git's network protocol itself.
2. **The budget holds at any number of registries,** not at one alone: a criterion measures it with several registries declared. The first slice reads every Ledger of `refs/tessera/` in one listing per ref state, the whole namespace and never a list of prefixes.
3. **One operation that writes several ledgers pushes them in one push,** each ref with its own lease, without an all-or-nothing atomic push, then reads them back once and judges each ref from the read-back, never from git's exit status. This amends ADR-2.2 and RUL-67's order of landing.
4. **Batch mint:** `tessr mint <registry> "<title>" --also "<title>"…` grants several numbers in one Registry, in the order typed, whole or not at all.
   Where a purge or a clear, found once the numbers are given, already recorded some of them, those titles alone take later numbers, and the others keep theirs.
5. **A draft mint makes no fetch,** since it grants nothing until the draft is validated.
6. **The read-back after every push stays on every path.** Dropping it would save about 0.6 s and let two clones own one number.

None of these changes what grants a number. They are built after the engineering tasks open on 2026-12-04, at the Founder's pace.

**Informs:** RUL-188; RUL-67; ADR-2.2; AC-475.

## RUL-194 — Tessera's Python floor is 3.12

**Date:** 2026-12-04.

**Decision:**

1. **Tessera needs Python 3.12 or later**, on every platform: the package declares it, the Action refuses an older
   interpreter naming the version found, and every page that states the floor states 3.12.
2. **The tests workflow runs the floor, 3.12, on both legs**, Linux and Windows; no job and no pinned wheel serves 3.11
   any more, and code kept only for 3.11 goes.

The first Windows run of the tests workflow found a door that cannot start on Windows under Python 3.11:
`os.set_blocking` takes a pipe there only from Python 3.12.

**Informs:** RUL-116.

## RUL-195 — On Windows the engine starts git's own binary for a call that stays in the clone and the git PATH names for a call that reaches a remote; one file is git, found on PATH alone

**Date:** 2026-12-05.

**Decision:**

1. **On Windows the engine starts git's own binary for a subcommand that stays in the clone, and the `git` that
   PATH names for one that reaches a remote.** Behind a launcher of Git for Windows, a `cat-file`, a `rev-parse` or
   a `blame` is then one process where it was two. A `fetch`, a `push`, an `ls-remote` or a `remote` still goes
   through the file a user's own `git` command runs, so it finds `ssh`, a credential helper, a proxy or a company's
   wrapper as it does today.
2. **One file is git, and PATH alone names it.** Each Tessera process starts git by the absolute path of the first
   git among the directories PATH names, and never runs a file of the current directory. The rule is part of this
   decision and waits for no security rating: the engine cannot look behind a launcher before it knows which file
   `git` is.
3. **The engine looks behind a launcher only when it is one of Git for Windows' own two**, and it finds the binary
   by asking git where its installation is, never by a directory's name. A launcher it does not recognise, a package
   manager's shim or a company's wrapper, stays in the path of every call, which costs a process and changes nothing
   git does. A Scoop install therefore keeps three processes a call for now.
4. **Every git subcommand the engine runs is declared with its reach**, the clone or a remote, and one that is not
   declared is refused on every platform.

Two doors serving one clone do not hang the engine on Windows. Measured on 2026-12-04, on a Windows 11 desk and on
the hosted Windows runner, every request was answered, and no pipe was held open. The replies came twice as slowly
through the launcher as by the real binary, since a git started through the launcher is two processes: 17.3 ms a
call at the median against 9.0 ms. A test that gave its last reply 60 s ran out of time.

**Informs:** ADR-29.2.3; ADR-29.4.1; AC-484.

## RUL-196 — The consistency review is advisory and outside the gate: the engine computes what a model reads, the model has no tool and no credential, and every agent drafts the acts of the Registries it writes

**Date:** 2026-12-05.

**Decision:**

1. **The engine computes what the reviewer reads.** The passages a consistency review reads are a deterministic
   engine read over the change, the same for every caller, and the model chooses none of them.
2. **The model runs with no tool and no GitHub credential**, through the Claude Code base action pinned by commit.
   A separate job, which runs no model and holds no API key, writes the comment and the check.
3. **The model is Claude Sonnet 5.5, capped at 1.00 USD a run.** Claude Opus 5.5 replaces it only if the
   measurement made before the review is enabled shows that Sonnet misses contradictions Opus finds.
4. **The workflow's trigger is derived from the configuration.** The workflow keeps no list of paths: a change that
   touches no declared document starts no model.
5. **The README's sentence that Tessera sends nothing anywhere but the user's own git remote gains the workflow's
   exception** when the workflow ships: the review is opt-in, and it sends the text it reviews to the model provider
   the user configures.
6. **Every agent drafts the acts of the Registries it writes, and a finding holds no act.** A role that reviews
   drafts nothing: one that wrote an Entry and judged it would evaluate its own work. Every branch drafts
   (RUL-189), so nothing an agent mints, adopts, relinks or retires reaches the Ledger before the draft's owner
   validates it (RUL-186), and the person who validates reads the review's findings with the draft.

The review is advice. It blocks nothing and writes nothing into a Registry, and a person decides.

**Informs:** ADR-35; RUL-186; RUL-189; RUL-193.

## RUL-197 — The second floor is opened for building on three use cases; a Knowledge base of several repositories is a merge of files each exported by its owner, and the format becomes 3 before any file ships

**Date:** 2026-12-05.

**Decision:**

1. **A Knowledge base of several repositories is made by merging files, each exported by its own repository under
   its own view policy.** An export holds one scope. No export reads several repositories, so no team's policy file
   decides what is shown of another team's text. RUL-171's point 7 is rewritten to say so.
2. **The format becomes 3 before any file ships.** The graph's answer and the file's stamp name the repository's
   scope. A Citation of another scope is listed with its scope and its verdict, and a view declares the foreign
   scopes its citations may stay open into. A node's case variants leave the answer and the file. No file exists at
   format 2, so the change costs no second export and no deployed reader.
3. **A merge judges by the three verdicts of RUL-171's point 4.** A source that is absent leaves its citations
   unverified: the merge succeeds and says so, and a strict option refuses instead. A source that is present and
   lacks a cited Entry is refused: the merge fails by default.
4. **The second floor is opened for building** (RUL-155, point 5). Its acceptance is three use cases, each proved
   first on Tessera's own two halves:
   - one repository exports its Knowledge base to one file, and an agent with no repository, no git and no engine
     reads every Registry the file shows;
   - each repository of a collection exports its own file, the files are merged, and one agent reads the whole, a
     Citation from one repository to another answered in both directions;
   - a merged file is served to a deployed remote agent at a URL, pinned by its digest, and replaced or restored by
     changing that digest.

   The floor-two task holds the build's slices.

**Informs:** RUL-155; RUL-161; RUL-171; ADR-30; ADR-33.2.8; ADR-33.2.9.

## RUL-198 — tessr find is opened: a read of one Registry a query, filtered by what its configuration declares, in a repository and over a Knowledge base file; build state is computed from the tests, and the one word written is postponed

**Date:** 2026-12-06.

**Decision:**

1. **`tessr find` is opened: a read of one Registry a query, in four stages, each read from one declaration.** The
   Registry form gives the number and the title, the Document form the parts, the Entry shape the fields and their
   values, with the Ledger's state and successor, and the last stage searches text inside the parts kept. It exposes
   nothing that is not declared: a field or a value the shape does not declare is refused, and the refusal names the
   declared ones.
2. **RUL-157's point 1 is lifted in part**, and rewritten to say so. It stands for a search of a Knowledge base's
   whole text. What is lifted is a search inside the parts one Registry's declarations select, each hit returned in
   its node with its Address, its state and its declared values, bounded. Patterns are included, on the MCP door and
   on the second floor, and every pattern is matched in time linear in the text.
3. **A title filter reads the Entry's title**, never the title part of its file name, which a retitled document
   keeps.
4. **A field not written satisfies an exclusion.** Asked to leave out one value, the answer keeps an Entry that
   states nothing, and the filter's row counts the entries that do not write the field.
5. **Words are ranked, and everything else is answered in Address order.** A filter removes hits and never reorders
   them.
6. **A state that the graph can compute is never written in prose.** Whether a criterion is built is computed from the
   tests that cite it. One word is written, `postponed`, on a criterion, because it states an intention that the graph
   cannot know. A test of this repository's own suite judges the rest:
   - nothing written and a test cites it: built;
   - `postponed` and no test cites it: postponed, on purpose;
   - nothing written and no test cites it: forgotten, and refused;
   - `postponed` and a test cites it: a false mark, and refused.

   Whether a test proves what it cites stays a reviewer's judgement. A decision record, a ruling and a guide hold no
   mark: what they say is as built as the criteria they cite. A clause whose build has not come becomes a criterion of
   its own. What only a published document can meet, and no test can, is no criterion.

   The marks in prose leave last: those of decision records, rulings and guides only once `tessr brief` shows
   `postponed` beside a cited criterion. ADR-1.2 says what holds until the migration ends.
7. **What reminds a pull request to update the records** is the test of point 6, then an advisory tier of the
   consistency review. The product gains no notice for it now.
8. **`find` follows one hop along citations, on request.** It walks local citations of an Address and links,
   between two entries, never a declared name and never a foreign Citation. The parts it reaches stand in a list
   of their own after the hits, each with how it was reached, under caps of their own.
9. **What `find` claims.** Read under the same reporting rules, it is as accurate as grep, and no more accurate. It
   works on any repository and on any Knowledge base file. It filters by what the configuration declares. The
   measurements behind these three sentences stay private (RUL-170, point 4).

The decisions rest on the briefing measurements of December 2026, made with four prototypes on this repository's own
records and on a public corpus of numbered documents.

**Informs:** RUL-157; RUL-166; RUL-170; ADR-36; ADR-1.2; ADR-10.2; ADR-12.2; ADR-17.2; ADR-21.2; ADR-24.2.1;
ADR-26.2.1; ADR-30; ADR-35.2.3.

## RUL-199 — Adopting public repositories: a reused number is declared so, a nested Registry is declared by commands, number 0 and one numbering across folders stay limits, and a Registry may declare its id width

**Date:** 2026-12-06.

**Decision:**

1. **A number that history gave to two documents is adopted once its owner declares it reused.** The declaration names
   the number and the commit that deleted its earlier document, and the history read then looks behind that commit for
   no part of that number. Every other number keeps its history, which a move of the Horizon gives up. The Horizon
   stays, for an owner who wants no history behind a commit. This holds for what the history did before the first
   Ledger. Once the Ledger exists, a removed number is never given again, not by an adoption either.
2. **A history read reports every such number at once**, with the Horizon that would clear them all and what it leaves
   read. `tessr setup declare` makes that read before it writes, and refuses with all of them.
3. **The comparison of RUL-159's point 4 is decided: it stays exact.** A document restored with an edit is another
   document, and the declaration of point 1 covers it. RUL-159.4 is rewritten to say so.
4. **A Registry may sit inside another's folder**, as RUL-182's point 1 already allows where the outer Registry holds
   only the files its template names. `tessr setup declare` writes that setting on request, and by itself where the
   folder holds another numbering, so no such configuration is written by hand.
5. **An id's number is at least 1.** A file whose name states 0 holds no number. The drafts keep the template that
   numbers the folder's other files and exclude that file, and its refusal names an action that works.
6. **One Registry is one folder and one file-name template.** One numbering spread over several folders is a stated
   limit, and no template field is decided for it.
7. **A Registry may declare the width its ids are written at.** Its identity stays the number, read whatever its
   padding; Tessera then prints and writes every id of that Registry at the declared width.

The decisions rest on the adoption measurement of six public repositories, December 2026. Point 7, and the drafts
and the refusal of point 5, are decided and not built.

**Informs:** RUL-159; RUL-182; ADR-4.2; ADR-5.2; ADR-7.2; ADR-26.2.19.

## RUL-200 — A link to an Entry's document is an edge its readers list and no Citation; the first day has one order, and init names what is left to adopt

**Date:** 2026-12-06.

**Decision:**

1. **A link is no Citation.** A Citation stays one token, judged by `check`'s citations arm and rewritten by the
   exact-token rewriter. Nothing of that arm judges a link, and a link's destination is still read as a path.
2. **A link that lands on an Entry's document is an edge to that Entry, of the kind `link`.** With a fragment that is
   the anchor of a heading, the edge is to the node that heading declares. The graph answer already holds this edge.
   `brief`, the citers and cites answers, the MCP door and the LSP door list it too, between two entries, each marked
   by its kind. A link whose own text cites the Entry it lands on is listed once, as that Citation.
3. **The edge is read wherever a Citation is read, judged or not.** In history, and in the files of a Registry that
   leaves its links unjudged, a link is read and never judged. What a tree's readers list does not depend on what its
   configuration judges.
4. **A link has the two findings of the links arm, and no other.** It is given no verdict of a Citation, the Cite-from
   policy's included, and it records no identity of the section it names.
5. **A link is rewritten as a path.** An act of Tessera that renames a file rewrites the links to it, as built. A link
   left dead because its Entry's file moved, where git proves the move, has one rewrite, which `tessr fix` applies. A
   link's fragment is never rewritten: a section that moves is followed by its citations, and its links are repaired
   by hand.
6. **Four limits stand.** A link into a File registry's file is no edge. A link to an HTML `id` is no edge. A declared
   field that cites, and the `cites` predicate of `tessr find`, read citations alone. A link whose text cites one
   Entry and whose destination lands on another has no finding.
7. **The first day has one order: land the configuration, then `tessr init`.** While the Default branch holds no
   configuration, every `next:` ends on that command, the one `tessr setup declare` prints included.
8. **`tessr init` names the adoption plan while a document of a declared Registry has no number**, and it answers
   that nothing is left to run only when none remains. It grants no number to a file that states none: such a grant
   is for good, and its owner reads the plan first.

The decisions rest on the adoption measurement of six public repositories, December 2026, read again on three of the
pinned clones and on a fixture for this ruling. Points 2 and 3, and the rewrite of point 5 that `tessr fix` applies,
are decided and not built.

**Informs:** RUL-113; RUL-125; ADR-7.2; ADR-7.5; ADR-8.2; ADR-26.2.3; ADR-26.2.21; ADR-30.2.1; ADR-36.2.9.

## RUL-201 — A lost race is refused on time and tries together, a write that retries sends interim answers, and the winner's wait is unchanged

**Date:** 2026-12-07.

**Decision:**

1. **A lost race is refused on time and tries together.** A write of a Ledger that keeps losing is refused
   `E-ALLOC-CONTENTION` only once the retry budget has passed, 30 s by default, and eight of its attempts have lost.
   Until both hold, it retries at once. This amends RUL-19, whose budget was a time alone, and ADR-2.2.
2. **Eight is a constant, with no setting.** The budget stays the user's, `TESSR_MINT_RETRY_SECONDS`. The number
   changes by a measurement.
3. **A write that retries tells its clients.** Each request it serves, and each request waiting behind it on the
   engine's queue, receives an interim answer once an attempt has ended lost, at most every 10 s. The answer bound
   keeps its value and its formula, and no longer has to cover a whole write that retries. This amends ADR-3.4.
4. **The winner's wait is not changed,** and is not sized on the slower clone. The question reopens on a
   measurement of two clones of unequal speed in which the slower one loses retries.
5. **AC-8 is not eased.** Its two series keep 500 mints each, the default budget and no retry by the harness, on
   every platform, and its test checks the budget.

The decisions rest on AC-8's refusal on a hosted Windows runner, 3 lost attempts in 38.5 s, and on its two series
measured on a Windows desk under load, both on 2026-12-07. Points 1 and 3, and the check of point 5, are decided and
not built.

**Informs:** RUL-19; ADR-2.2; ADR-2.5; ADR-3.4; AC-8; AC-473; AC-474; AC-520.

## RUL-202 — An inline directive takes one line out of the Citation scope and states its reason, an unused one being refused; a scope declared without a source is never judged, and an undeclared one stays refused

**Date:** 2026-12-09.

**Decision:**

1. **A writer takes one line out of the Citation scope with a directive**, written on that line or on the line
   before it. The two directives are the words `tessr:ignore`, for the line it is written on, and
   `tessr:ignore-next-line`, for the line after. No form opens and closes a block.
2. **A directive is a word of its own, anywhere on its line**, in any file of the scope: in a comment of the file's
   language, and in a markdown file in an HTML comment, so that it does not render. It is not read in markdown code.
3. **A directive states its reason**, written after it on its line: `tessr:ignore <reason>` and
   `tessr:ignore-next-line <reason>`. A directive with no reason is a finding, `E-IGNORE-REASON`. Only its
   presence is judged, never its length or what it says.
4. **The line is not read.** Nothing on it is a Citation, a declared name or a link: no reader lists it, no arm
   judges it and no rewriter changes it. A directive is not a waiver of a finding, and it names no code.
5. **What a line declares stays**: an Entry's own id, a heading, a row's key.
6. **A directive that takes nothing out is a finding**, `E-IGNORE-UNUSED`, and `check` counts the directives of a
   tree in every run, each listed with its reason.
7. **A directive takes effect in the tree that holds it**, as a code span does. The ignore list keeps its rule: an
   item applies once it is on the default branch.
8. **The directive is built before any Registry is read without a separator.**
9. **A scope is declared with its source or as not judged, and an undeclared one stays refused.** A scope
   declared with its `url` is fetched, and its addresses are judged as foreign addresses, as built. A scope declared
   with `judged = false` and no `url` is never fetched: a token written after it is not judged, makes no edge and is
   kept as written. A token of a scope no table declares is refused, `E-CITE-SCOPE`, as built.
10. **A scope is never unjudged by omission.** A scope's table holds its `url` or `judged = false`: a table with
    neither is refused, and so is one with both.
11. **The two divide the work.** An identifier named like an id is renamed, or its line takes a directive. An id of
    another numbering written in prose takes a scope declared as not judged, `adrs::ADR012`, which says what the
    token is and leaves the rest of its line read.

The decisions rest on a count run on 2026-12-09 over the tracked text of eleven repositories, 96 200 text files,
none of which holds the letters `tessr:ignore`; on the adoption of adr/madr, whose three findings are one
placeholder in the front matter of three templates, where no markup exempts a token; and on the 494 tokens without
a separator checked by hand that day, 4 of which are an id of another numbering. Every point is decided and not
built.

**Informs:** RUL-44; RUL-83; RUL-168; RUL-171; ADR-7.2; ADR-7.5; ADR-8.2; ADR-11.2; ADR-25.2.5; ADR-33.2.3; ADR-33.5; AC-523; AC-524; AC-525.

## RUL-203 — A Registry may write its ids without a separator, read at exactly the digits Tessera writes; either separator is read only where declared, and no rewriter changes one

**Date:** 2026-12-09.

**Decision:**

1. **A Registry may declare that its ids are written without a separator.** With `id_separator = ""`, Tessera writes
   the id of number 277 as `E277`, and as `E0277` where the Registry declares a width of four digits. The dash stays
   the default, and no Registry is read without one unless its configuration says so. Identity stays the number.
2. **Without a separator, a token is read only at exactly the digits Tessera writes**: the declared width, or no
   leading zero where none is declared. A Citation's boundaries, its segments and its scope are unchanged, and the
   cite policy's leading zeros stay the dashed form's.
3. **A Registry reads one form, the one it writes, unless it declares `cite_separator = "either"`.** A token of
   either separator is then a Citation of it. `either` is never a default, and no draft proposes it.
4. **No rewriter changes a separator, and `tessr fix` plans none.** A rewriter that changes a token's prefix or its
   segments keeps the separator and the digits its writer chose. The ids Tessera writes itself, in every answer and
   at a mint, are in the Registry's declared form.
5. **A prefix read without a separator ends in a letter, and no other declared prefix is that prefix followed by a
   digit**: the configuration is refused otherwise, as it is beside the cite policy `strict`. A Provisional id keeps
   its dashes.
6. **A foreign Address written without a separator is read only after a declared scope**, and is judged by that
   scope's configuration.
7. **An address given as an argument is read in the forms its Registry reads.** In the other spelling it is refused,
   and the refusal names the Address.
8. **The drafts propose the separator from the tree**, by the majority of the tokens of the prefix.
9. **The separator is built with the id width, in one change**: one function writes an id where it leaves Tessera,
   from its width and its separator.

The decisions rest on a prototype tokenizer run on 2026-12-09 over the pinned clones of rust-lang/rust,
ethereum/EIPs, ethereum/ERCs and rust-lang/rfcs and over Tessera's source repository, and on a hand check of seeded
samples of its candidates. Every point is decided and not built.

**Informs:** RUL-182; RUL-199; ADR-4.2; ADR-7.2; ADR-7.5; ADR-33.2.2; AC-526; AC-527;
AC-528.

## RUL-204 — The heading rules a Document form marks required are one set: every heading carries the label of one of them, and a heading rule left out of the set beside it is refused

**Date:** 2026-12-09.

**Decision:**

1. **The heading rules a Document form marks `required` are one set.** Every heading below the title carries the
   label of one of them. A form with one such rule reads and refuses its documents as before.
2. **A heading rule not marked `required` beside one that is is refused when the configuration is read**, at that
   rule. Under the set it could label no heading without that heading being refused.
3. **A heading that carries none of the set's labels gets one `E-FORM-LABEL`**, whose `next:` names the syntax of
   every rule of the set, in the order the form declares them.
4. **Schema 15 carries the change.** A build that reads schema 14 refuses a configuration of schema 15 once, at its
   `schema` key. It never reads the file and refuses every heading of a form whose two rules are required.
5. **`tessr setup detect` proposes as before.** It never proposes a required heading rule beside another heading
   rule, so it proposes no form that point 2 refuses, and no set of two required rules.
6. **Not chosen:** a Document form per document, an opt-in report of the headings no rule reads, the gap left as a
   stated limit, and one rule that reads two syntaxes.

On the clones of ethereum/EIPs, ethereum/ERCs, rust-lang/rfcs, swiftlang/swift-evolution (two registries),
kubernetes/enhancements (sig-node), adr/madr and rust-lang/rust (error codes) counted on 2026-12-09, no registry
declares a Document form, and none would get one from `tessr setup detect`. The 20 of their documents that number their
headings in two syntaxes use both inside one document and choose by depth, `## 1. Terminology` beside `### 3.1 Data
model`, in each of their 563 numbered headings. It is one convention, declared as two rules, and only a required set of
rules checks that every heading carries a label. A Document form chosen per document helps none of them, since each
holds both syntaxes. Every point is decided and not built.

**Informs:** ADR-1.2; ADR-4.2; ADR-4.4; ADR-26.2.9; AC-529; AC-530; AC-531;
AC-532.

## RUL-205 — Before the first release, a schema absorbs a new meaning of a value it accepts; schema 14 carries the required heading set, and no bump lands

**Date:** 2026-12-09.

**Decision:**

1. **A schema no release has carried absorbs a new meaning of a value it accepts**, as it absorbs a key. Its only
   readers are builds of Tessera's source repository, and the meaning lands only when no configuration those builds
   are known to judge holds the value under its earlier meaning. From the first release, a new meaning bumps the
   schema: a released build of the same number would read the file without a refusal and judge its documents
   another way.
2. **A key moved or removed, or a configuration file added or removed, still bumps the schema** whether or not a
   release has carried it. The tool that reads the new shape cannot read the old one; a new meaning leaves the old
   file readable.
3. **Schema 14 carries RUL-204's required heading set**, in place of RUL-204's point 4. The build that reads the set
   reads schema 14, and `tessr init` writes `schema = 14`. AC-532, which states the bump, is withdrawn and never
   built, for its owner to retire.
4. **The set refuses no document that passed before it.** Read before it, each required heading rule demanded its
   own label of every heading, and a heading carries at most one, so a form of two required heading rules refused
   every heading below the title. A heading rule left out of the set beside it, which the set refuses when the
   configuration is read, labelled no heading that was not refused.
5. **How Tessera's source repository lands a bump of its own schema is open**, and is decided before the next bump of
   any kind, a key moved or removed included.
6. **Not chosen:** schema 15 landed on its own, which the source repository's gates refuse (point 5); a build that
   reads schemas 14 and 15 for one release, the compatibility path ADR-1.2 rules out.

On 2026-12-09, the configurations a build of schema 14 is known to judge, those of Tessera's source repository (five
Document forms), of the private documentation repository its builds also judge (four) and of two scratch repositories
(none), held no form with two heading rules marked `required` and none with a heading rule beside a required one.
A rehearsal of the bump on a copy of the source repository found three refusals. The commit hook and the gate refuse
a bump that carries anything beside the configuration, and the bump's build, tests and guide examples land with it.
The suite replays guide examples whose configurations state the schema. And every build that reads schema 15 refuses
`tessr system fetch`, the lazy fetch of `check` and `tessr sync` while the default branch is at schema 14, the
Desired state they read first being of another schema; the shipped Action runs `tessr system fetch` before `check`.
Every point is decided and not built.

**Informs:** RUL-204; ADR-1.2; ADR-4.2; AC-529; AC-530; AC-531; AC-532.

## RUL-206 — An inline directive's two open points: E-CITE-UNKNOWN names no exemption in text read whole, and the token count counts what the line would cite

**Date:** 2026-12-09.

**Decision:**

1. **`E-CITE-UNKNOWN` names no exemption, in a text read whole as anywhere**, as AC-369 states and ADR-26.2.24.7
   rules for every `next:`. Its `next:` is the fetch or the correction. AC-524's clause naming the directive in that
   `next:` is withdrawn, never built, and `tessr explain E-CITE-UNKNOWN` names `tessr:ignore <reason>` beside the
   code span and `citations.exclude`. Its actions rewrite nothing, so no choice is needed to keep `tessr fix` off a
   fixture, as `E-CITE-PADDED`'s is. An agent acts on a `next:` alone, and a directive offered there for an unknown id
   would make the default of a risk ADR-7.2 only accepts: a wrong id taken out in place of the right one.
2. **ADR-7.2's paragraph that gave `E-CITE-UNKNOWN` the exclusion in a text read whole, and the code span in a
   markdown file's body, is rewritten to point 1.** ADR-26.2.24.7 and AC-369 had already replaced it.
3. **The token count of the `directives:` line counts what the named lines would cite were they read**, each once,
   by its path, kind, line and column. A foreign name is one name, written as its span. A declared name inside that
   span is no second one, since on a read line it is no name Citation (AC-424).
4. **A directive on a line that holds a foreign name is a defect of the build.** AC-533 states what it
   does.

On 2026-12-09, at the merge of #118 (8e33485), `tessr check` of a staged markdown line holding a foreign name of a
fetched scope and a `tessr:ignore` directive, or below a `tessr:ignore-next-line`, ended `E-ENGINE-INTERNAL`, exit
2, in the did-you-mean of `E-CITE-UNKNOWN` of a foreign name, for the line with the foreign name alone, `pub::Ledger`,
as for one with a declared name inside its span, `pub::Desired State`. A directive on a line holding only a declared
name was counted as one token. Whether a declared name inside a foreign name's span is counted twice could not be
observed past the crash. Every point is decided and not built.

**Informs:** AC-369; AC-424; AC-524; AC-533; ADR-7.2; ADR-8.2; ADR-26.2.24.7.

## RUL-207 — A draft mint reads nothing from the remote, and a write of several ledgers is one push judged Ledger by Ledger whose next attempt keeps what landed

**Date:** 2026-12-09.

**Decision:**

1. **A draft mint reads nothing from the remote** (RUL-193, point 5). `tessr mint --provisional`, and every mint
   of a tree that drafts, runs no git command against the remote, whether it answers or not, as a drafted name's
   declaration already does. Its Provisional id depends on the configuration and on the clone alone. A Ledger
   regressed on the remote is refused by the validation, which fetches before it grants anything.
2. **A command that writes several ledgers in one step pushes them in one push** (RUL-193, point 3). The steps
   are a mint whose requests span registries, an adoption across registries, and each step of `tessr sync` and of
   a validation: the acts it records, the grants, the relinks, the moves and the removals. Each commit is built and
   every refusal is found on the heads read before that push. Convergence keeps one write per Ledger.
3. **Each Ledger is judged alone, from one read-back.** A Ledger that landed is granted, written and kept, whatever
   happens to the others. The ledgers that lost are built again on the heads the read-back brought and pushed
   together, under the bound a single write has. A refusal stops the command with no further push: a remote that
   refuses one ref, a refusal found while building again, a regression, the bound passed. The refusal names each
   Registry that landed, with the ids it granted there, and each that did not.
4. **The next attempt keeps what landed.** It reads each landed Ledger as every sync reads one: a draft its `map`
   records keeps its number, an `adopt` line whose candidate a row binds is consumed, and an act the Ledger holds is
   inert. It writes no commit to a Ledger that landed, and grants only what did not land, however the attempt
   before it ended, a failed read-back and a stopped engine included.
5. **Not chosen:**
   - an atomic push, where one race lost in any Ledger loses them all, so a validation's chance of losing grows
     with its number of registries;
   - one push per Ledger, which costs a fetch, a push and a read-back for each Registry after the first;
   - one push for every step of a sync, which would change what one Ledger commit records;
   - a draft mint that keeps its fetch, which spends a round trip on a refusal the validation gives anyway.

Every point is decided and not built.

**Informs:** RUL-67; RUL-193; ADR-2.2; ADR-2.4; ADR-5.2; AC-12; AC-275; AC-472; AC-534;
AC-535; AC-536.

## RUL-208 — During a schema bump in flight, a fetch reads no configuration before it fetches, its reads follow the tree check judges, and every writer waits for the landing

**Date:** 2026-12-09.

**Decision:**

1. **A fetch reads the Coordinate, never a configuration, before it fetches.** `tessr system fetch`, the lazy fetch
   (ADR-26.2.8) and the fetch that `tessr sync` starts locate the remote and the Default branch as every command
   locates them, from the working tree's `allocator.remote` and `project.default_branch` read as plain TOML
   (ADR-1.2). They then fetch the Default branch, the ledgers, the reset refs and the floors, and check every Ledger
   head against its High-water mark, before any configuration is validated. Nothing in that fetch depends on a
   schema. In Local mode it has nothing to fetch.
2. **After the fetch, while a bump is in flight, the fetch reads the configuration that `check` judges the bump
   with.** The fetch then reads the Desired state as just fetched. When it is still of an older schema (UGD-7.1.14),
   the working tree's own configuration takes its place, if this tool validates it. From it the fetch reads the
   foreign scopes it fetches and its configuration line: `configuration: worktree (default branch at schema <n>,
   this tool reads schema <m>)`, and under `--json` `{"source": "tree", "tree": "worktree", "default_schema",
   "tool_schema"}`, the form `check` prints for a bump. A fetch writes this clone's view alone: the remote-tracking
   ref, the fetched ledgers, the High-water marks, the stores of the foreign scopes and git's fetch lines. It never
   writes a Ledger or a tracked file, so reading a configuration that has not landed shares nothing.
3. **When this tool validates neither configuration**, what the fetch brought stays fetched. No foreign scope is
   fetched, and no scope store is deleted. The verb exits 1 with `E-CONFIG-SCHEMA` at
   `<ref>:.tessera/registries.toml#schema`, and its `next:` is the one in point 5.
4. **Every writer waits for the landing.** While a bump is in flight, a verb that writes a Ledger or a tracked file
   from the Desired state, or plans such a write, is refused after any fetch it starts, `E-CONFIG-SCHEMA` at the
   Desired state's `schema` key, exit 1, with the `next:` of point 5. These verbs are `tessr sync` and `tessr draft
   stop` (each with `--plan` too), `tessr mint`, `tessr retire`, `tessr adopt`, `tessr setup converge` and the
   `tessr ledger` verbs. The staged adoption keeps its silent no-op (UGD-7.3.3.2). A Ledger write made under a
   configuration that has not landed would change what every clone reads before that configuration lands, so a
   writer reads only a Desired state that this tool validates, as the consent of ADR-5.2 is read.
5. **A Desired state of an older integer schema is no defect to repair.** Its refusal names both schemas and one
   route: the bump landed alone and judged by its own configuration (`tessr check --tree staged`). It never says
   "repair `.tessera/registries.toml`", which today sends the owner of a correct bump to edit a correct file. On a
   newer one, every command that reads it refuses, its `next:` to upgrade `tessr` and leave the number as it is.
6. **A bump that changes `[allocator]`, `[project]` or `[scopes]` is refused `E-CHECK-BUMP`.** The tables are
   compared as plain TOML, as written, after the bump's own renames (as `citations.record` is read as
   `citations.history`). A bump that `check` accepts then locates the same Default branch and declares the same
   scopes as the Desired state, so the fetch of point 2 fetched what the Default branch declares.
   **What breaks without it:** a change of mode or a new Scope rides a commit judged by its own configuration, and
   the fetch brings a Scope that the Default branch never declared.
7. **What breaks if this ruling is wrong.** If a fetch still validated a configuration first, every bump's pull
   request would fail at the shipped Action's `tessr system fetch`, in every repository, and the lazy fetch would
   refuse every `tessr check` of a fresh clone. If a writer followed the tree, a mint or a sync on a bump's branch
   would write the shared Ledger under a configuration that may never land.
8. **Not chosen:**
   - The fetch reads the scopes of the Desired state's file as plain TOML. That binds every later schema to the old
     file's shape: the build of a bump that moves one of those keys could not fetch its own bump. Schema 10's
     bump removed `project.default_branch`.
   - A build that reads schemas N and N + 1. This is the compatibility path that ADR-1.2 rules out.
   - The Action fetches the ledgers with plain git. The lazy fetch and every user's `tessr system fetch` would still
     refuse.
   - `tessr sync` refuses before its fetch. A clone whose record of the Default branch is stale would see a bump in
     flight that has already landed, and the refusal would block its own cure.
9. **Tessera's source repository is only partly settled by this ruling** (RUL-205, point 5). This ruling settles
   the `tessr system fetch` of its own gate, which runs the Action at the pull request's commit. It leaves four
   points open:
   - **(a) The bump carries its build.** `E-CHECK-BUMP` refuses a bump whose tree changes a judged path since its
     identity baseline. The build and its guide examples (UGD-8 replays configurations that state `schema = 14`)
     are judged paths, and the repository declares no identity baseline.
   - **(b) The dogfood test's `check --tree default`** runs with the pull request's build and is refused, by design
     (AC-119), while the Default branch is of the old schema.
   - **(c) The pinned build of the validation and the verdict workflows.** A pin of the old schema refuses the
     Default branch once the bump lands. A pin of the new schema is a writer that point 4 refuses until the bump
     lands, and it cannot read the bump's head before that.
   - **(d) The order of those three moves**, which one ruling decides.

On 2026-12-09, in scratch repositories, with the build of `815bc55` and the same build reading schema 15, in a fresh
clone of a branch holding only `schema = 15` over a Default branch at schema 14 with an identity baseline at its tip:

- **Remote mode.** `tessr system fetch`, `tessr check` (its lazy fetch) and `tessr sync --plan` each exited 1 with
  `E-CONFIG-SCHEMA` at `origin/main:.tessera/registries.toml#schema` and the repair's `next:`.
  `tessr check --tree HEAD --fetched` exited 2 with two `E-CHECK-LEDGER`, whose `next:` is the `tessr system fetch`
  that refuses.
- **Local mode.** `tessr system fetch` exited 1 the same way, at `main:`.
- **After the fetch.** Once the build of schema 14 had fetched in the same kind of clone,
  `tessr check --tree HEAD --fetched` of the schema 15 build exited 0 with 0 findings. What the fetch writes is the
  same whichever build runs it.

Every point is decided and not built.

**Informs:** ADR-1.2; ADR-8.2; ADR-26.2.8; RUL-205; AC-119; AC-537.

## RUL-209 — An ending lands with its row or file removed, every reader of a tip reads the endings it drafts, and its recording waits for the next validation

**Date:** 2026-12-09.

**Decision:**

1. **The pull request that drafts an ending removes the ended Entry's row or file, in Tessera's source repository.**
   AC-17 admits only active Entries in its registries' files. A row or Entry file kept beside the line of the same
   tree's Moves file that retires it is a finding of the `tessera` job, so the kept row is refused on its
   own pull request. Before, the refusal came after an unrelated validation recorded the ending, and it reached
   every branch at once. `tessr check` admits the removal: a tree's judgement reads its drafted lines, so the Entry
   reads as retired, and a retired Entry whose file or row is gone is cited as before (UG-9.4 already says to delete
   the file in the same commit).
2. **In the window before the recording, every reader of the Default branch's tip reads its drafted endings.**
   - **The tip's own judgement** (`check`, `resolve`, `brief`) already reads
     them.
   - **A foreign judgement** (ADR-33.2.4) must read the same: the Scope's tip with the Scope's own Moves file,
     its drafted endings and relinks applied to the Scope's Ledger heads as the Scope's own judgement of its
     Default branch applies them. Today it reads them only to propose a rewrite.
   **What breaks without it:** between the landing and the recording, each Citation of the ended Entry in every
   repository that cites it through a Scope is `E-CITE-PENDING`. Its `next:` there is "cite it once its document
   has landed", which is false. Meanwhile the Scope's own `check --tree default` of the same tip passes.
3. **No new writer records a landed ending promptly, for graduation or anything else.** With point 2, the time of
   the recording changes no verdict at any tip. The recording stays where ADR-34.2.11.7 and the validator put it:
   the next validation records every ending the Default branch drafts, and names it in its commit and its
   attestation. A graduation (a temporary Entry retired by a durable successor) then lands in one pull request.
   The successor is drafted, the validation grants it and binds the line to it, and the ended Entry's file leaves
   in the same tree.
   **What breaks if this is wrong:** a reader of the Ledger that reads no tip would see the ending late, by the gap
   between two validations (hours in this repository, days in a quiet week). None is known on 2026-12-09. The
   remedy for one found later is that reader reading the tip as point 2 does, not a writer racing the landing.
4. **Until point 2 is built,** an ending of an Entry that another repository cites through a Scope is followed,
   once it lands, by one validation (any open pull request's, or a dispatch of the validator) that records it. The
   citing repository's CI is red from the landing until that recording.
5. **Not chosen:**
   - **The row kept until the recording, then removed by a second pull request (as for AC-532).** The Default
     branch and every branch are red from the recording until the second landing. That is one red window per
     ending, opened by whichever validation comes next.
   - **A workflow on the push to the Default branch that records at once.** It is a new privileged path that writes
     the Ledger with no review at that moment. It only narrows the window of point 2, and a fetch made inside the
     window still reads it.
   - **A validation that records the ending before the merge.** An ending changes what other people's Citations
     mean, so it waits for the landing (ADR-34.2.11.7). A recorded ending of a branch that never lands would end
     the Entry for every reader.

On 2026-12-09, in scratch repositories, with the build of `815bc55`:

- **The cited repository.** A Scope `pub` drafted `retire DEC-1 --by DEC-2`, deleted DEC-1's file in the same
  commit and landed it unrecorded. Its `tessr check --tree default` printed 0 findings.
- **The citing repository.** After `tessr system fetch`, at the same tip, the repository citing `pub::DEC-1`
  exited 1 with `E-CITE-PENDING`.
- **After the recording.** Once `tessr sync` in `pub` recorded the retirement, the citing repository's fetch and
  check exited 0, at the same tip.
- **Tessera's source repository.** A copy at `815bc55` that drafts `retire AC-20` and deletes AC-20's row in the
  same tree passed `tessr check` with 0 findings.

Every point is decided and not built.

**Informs:** ADR-33.2.4; ADR-34.2.11.7; AC-17; AC-482; AC-538.

## RUL-210 — A Registry may read its ids written with a space, and never writes one; a file named in prose with a section is no Citation, for good

**Date:** 2026-12-10.

**Decision:**

1. **A Registry may declare that its ids are cited with a space too**, `cite_separator = "space"`. A token of its
   prefix, one space and a number is then a Citation of it, beside the form it writes. The value is a third one of
   the key RUL-203 decided, beside `"written"` and `"either"`. It is never a default, no repository default exists,
   and the Global registry takes none.
2. **Tessera never writes the space.** `id_separator` stays the dash or nothing, and every id Tessera prints or
   writes is in the Registry's declared form. An id is one word wherever it leaves Tessera: in a command, a `next:`
   line, an answer and the Knowledge base.
3. **The token is the prefix, exactly one space (U+0020) and the number, on one line**, then the segments of any
   Citation, under the boundaries of the one definition. The number is read as the dashed form reads it under the
   Registry's cite policy: `ADR 7`, `ADR 29` and `ADR 0029` are citations of their Entry. There is no minimum of
   digits and the width is not applied. Two spaces, a tab, a no-break space or a line break between the prefix and the
   number make no token.
4. **Refused beside `cite_policy = "strict"`**, as the separator's keys are (rule S19). Rules S17 and S18 do not
   apply to it, since the space bounds the prefix. Any other value of the key stays `E-CONFIG-SCHEMA`.
5. **Everything else is the one definition, unchanged.** The scope, markdown code, link text and destinations, the
   declarations, the Former prefixes, history and the Cite-from policy apply to the token. No rewriter changes its
   separator and `tessr fix` plans none. A false Citation is taken out by the directive of RUL-202. `E-CITE-UNKNOWN`
   keeps its one `next:`, the fetch or the correction, as RUL-206 rules it.
6. **A token with a space is printed whole.** A finding names the token as written, its space included, quoted as
   one value, and the Entry in its Registry's declared form. Written as an operand of a suggested command it is
   quoted as one operand. In the language server it is one range, its first character to its last, the space
   included, and no character opens completion after the prefix.
7. **An address given as an argument is read in the forms its Registry reads** (RUL-203.7): `tessr brief "ADR 29"`
   answers for a Registry that declares `"space"`, and in the other spelling it is refused as built.
8. **A foreign token with a space is read after a declared Scope, as RUL-203.6 reads one without a separator.** After a
   Scope declared with its `url` it is a foreign Citation judged by that Scope's configuration. After a Scope declared
   `judged = false` it is that Scope's token: `ietf::RFC 2119` cites nothing and is kept as written. After any other
   word it is no token.
9. **The drafts propose `"space"` only on evidence counted in the tree.** `init` and `setup declare` write it when
   the tokens of the prefix written with a space name at least 3 distinct numbers and every number they name is an
   Entry of the draft. They print the count when they write it and when they hold it. They never propose it beside
   a drafted `strict`. Tokens with a space do not count towards `id_separator`, and no draft writes `"either"`.
10. **A file's name or a word followed by a section or a slot is no Citation, for good.** `web-client.md §4.1`,
    `scheduler.md D3` and `roadmap §14` cite a file, which may be a Registry's, and no Entry of a Registry. The one
    definition states it as a non-goal. The writer writes the Address, or links the file and its heading. A `§` after
    an Address is text: `ADR 29 §2` cites the Entry `ADR-29`, and its section is written `ADR 29.2`.
11. **Built with the width and the separator, in one change** (RUL-203.9). The tokenizer that change rewrites reads
    the third form too.

The decisions rest on a prototype tokenizer run on 2026-12-10 with the engine's own scope and line scan over a
generated adoption corpus of 57 files and over the pinned clones of ethereum/EIPs, ethereum/ERCs, rust-lang/rfcs,
rust-lang/rust and this repository. It read 822 tokens with a space of the declared prefixes. Of the 120 followed by a
lowercase word, none was a count such as `ADR 2 options`: each names its record. 11 of the corpus's 62 are single
digits, each its Entry. The tokens that land nowhere name a record with no document or one of another numbering. Every
point is decided and not built.

**Informs:** RUL-202; RUL-203; RUL-206; ADR-4.2; ADR-7.2; ADR-33.2.2; AC-544; AC-545;
AC-546.

## RUL-211 — Every field of an API body is declared with its JSON type in the endpoint table, and a field of another type, or one the endpoint does not declare, is refused at the field before anything runs

**Date:** 2026-12-13.

**Decision:**

1. **Each row of the endpoint table declares its body fields** (UGD-21.12): each field's name, its JSON type, whether
   it is required, and, for an object or an array, the shape inside it, nested to any depth. The types are `string`,
   `integer`, `number`, `boolean`, `array of <type>`, an object of named fields, and an object whose keys are free,
   such as `overlay`, `map of <type>`. A row declares one set of fields, even where its handler reads two shapes of
   body: `/v1/init` declares `tessr init`'s fields and `tessr setup agents`' together, and `/v1/brief` its `term` and
   its `path` forms together. A field holds one type: a field that takes a string or a list today is declared
   as one of the two, and its clients send that one. The declaration is the type the endpoint reads; where a handler
   converts a value today, such as a Registry key passed through `str()`, the declaration is the type it meant, and the
   conversion goes, so `"registry": 7` is refused and never read as `"7"`.
2. **The engine checks the declaration before it routes**, in `request_body` and in `_route` alike, once the body reads
   as a JSON object (UGD-21.4.2), so a caller in the engine's own process meets the same check. Nothing runs before
   it: no fetch, no read, no queue.
3. **The refusal is located at the field**, as `include`, `floor`, `units` and `bounds.max_results` are today:
   `E-CLI-USAGE`, exit 1, `location` the field's path in the body, `message` `<endpoint> takes <field> as <type>`,
   `expected` the declared type in the words of point 1, `found` the JSON type sent, `next` `send <field> as <type>`.
   The endpoint is in the message, so the refusal names both. A body that is not a JSON object stays located at the
   endpoint's path, since it has no field.
4. **`found` is the type sent, never the value**: `string`, `integer`, `number` (a JSON number with a fraction or an
   exponent), `boolean`, `null`, `array` or `object`, and `missing` for a required field left out. The type is what
   the caller must change. A value can be a whole document, and the type keeps the refusal one line long.
5. **A nested field is named by its path**: `bounds.max_results` for a named field of an object, `aliases[2]` for an
   item of an array, counted from 0, and `overlay["docs/a.md"]` for a free key, written as a JSON string so that a
   dot or a bracket in a path reads as itself. The first field in the body's order that fails is the one refused, its
   items in order, and the check stops there.
6. **`null` is an optional field left out.** Today's handlers read an absent `index_file`, `units`, `floor` or `include`
   and a `null` one alike, and the clients send `null` for an option not given. A required field sent `null` is refused,
   `found` `null`.
7. **`integer` is its own type.** A JSON `true` or `false` is a boolean, never an integer or a number, though Python reads
   it as one. `1.0` and `1e3` are numbers, refused where an integer is declared.
8. **A field the endpoint does not declare is refused**, located at it, `expected` `a field of <endpoint>: <its fields
   in the table's order>`, `found` `a field it does not declare`. The client and the engine are one build (UGD-21.5),
   so a field one sends and the other does not read is a defect of that build, which the refusal shows at once; a
   misspelt option read as absent would run the operation the caller did not ask for. Nested objects follow the same
   rule, so `bounds` holding a third key is refused at it.
9. **Today's refusals of values run after the type check, and keep their bytes for every value of the declared type**:
   `units`' two values, reset's `include`, `floor` and `unknown`, the range of each bound, `offset`'s position and the
   rows that take it alone, `brief`'s `list`, admit's `door`. Their checks of a type go, since the declaration holds
   it. The refusals of a type fold into the check, their bytes then point 3's: `plan` and `staged_if_policy` (a required
   and an optional `boolean`), init's `plan`, `defaults` and `answers` and setup agents' `plan`, `edit` and `leave`
   (ADR-26.2.23, ADR-26.2.24.4), `bounds` naming other keys than its two (point 8), and `<endpoint> takes no bounds`
   or `no offset` (point 8). `plan`'s refusal moves from the endpoint's path to the field `plan`, with `found` the type
   sent or `missing`: AC-237 is amended to say so, and UGD-21.6's paragraph is rewritten with the build. One location
   for every field is worth the move: a client reads `location` to name the field it must change, and `plan` was the
   one field located elsewhere. The tests that pin the old bytes are amended with the build.
10. **A conditional field is checked whenever it is sent.** `index_file`, read by `adopt` only with `staged_if_policy`,
    is declared on `adopt` and checked whatever the other fields say: a body is judged by its declaration, never by
    which branch of the handler would read it.
11. **The protocol chapter is tested against the declarations, not generated from them.** Each endpoint's request line
    in UGD-21 sections 13 to 15 is written in point 1's notation, `{"registry": string, "offset"?: integer, …}`, and
    a test reads every line and compares it with the declaration both ways: a field, a type, an optional mark or a
    nested shape in one and not the other fails, naming the endpoint. The prose around each line stays written by
    hand, which a generator would freeze. UGD-21.4.2's sentence that fields are read without a type check, and its
    `E-ENGINE-INTERNAL`, are replaced by point 3's refusal when the build lands, as the User guide states what the
    build does.

**What breaks if this is wrong.** A caller's mistake answered `E-ENGINE-INTERNAL` reads as an engine defect, so an agent
retries or reports a bug, and a real defect hides among them. A value converted in silence runs the operation on
another argument than the one sent: `"registry": 7` reads the Registry `7`, and a term sent as `["x"]` is read as the
string `['x']`. Caught in the handlers instead, the conversion errors would turn a real engine defect into a caller's
mistake, the reverse failure. Ignored unknown fields would let a misspelt option run the default.

**Measured** at public main `51fa912`, by the build lane, before this ruling: of 8 bodies with one field of another
type, 3 were answered `E-ENGINE-INTERNAL` (`/v1/locate` `line`, `/v1/mint` `aliases`, `/v1/adopt` `paths`), and 2 were
read as strings (`registry` 7, `term` `["x"]`). Every point is decided and not built.

**The build touches:** `src/tessr/foundation/wire.py` (the declarations on `Endpoint`), `src/tessr/engine/engine.py`
(the check in place of `_fields`; the handlers' `str()`, `bool()` and `tuple()` conversions go),
`src/tessr/engine/bounds.py` (the key and row refusals that fold in), `src/tessr/engine/service.py` (the type halves of
`_reset_includes`, `_reset_floor` and `_units`), the doors that build bodies where one sends a field its endpoint does
not declare (`src/tessr/doors/cli.py`, `mcp.py`, the hint and the language server), `docs/user-guide-depth/021-engine-protocol.md`
(sections 4.2, 12 and 13 to 15), and tests under `tests/engine/` and `tests/support/endpoints.py`.

**Informs:** ADR-3.2; ADR-26.2.23; ADR-26.2.24.4; AC-237; AC-563; AC-564; AC-565;
AC-566.

## RUL-212 — The engine serves an imported Knowledge base through the code that serves a clone, read-only, imported from a folder at start; export and merge are tessr commands, and no separate reader is built

**Date:** 2026-12-13.

**Decision:**

1. **The engine serves an imported Knowledge base through the code that serves a clone** (ADR-30.2.6). Every door,
   endpoint, bound, stamp, the Citation grammar, the slug, the hint and `tessr find` run the engine's own code over
   it. What differs is the source of a judgement: over a clone the engine judges git's tree; over an import it reads
   the judgement the exporting engine wrote, and judges nothing. No second reader is built.
2. **The exporter and the merge are commands of `tessr`**, `tessr kb export`, `merge`, `verify`, `text` and
   `import` (ADR-30.2.8), under Tessera's licence. This replaces RUL-155, points 2 and 3, as far as they make the
   second floor a sidecar package depending on Tessera through its protocol, and the package name `tessr-kb` of
   RUL-157, point 3: the engine must read the format to serve it, so a second package would hold one contract in two
   codebases. The format number still versions a file across Tessera's releases.
3. **Outside a clone, the engine serves a knowledge folder** (ADR-30.2.7): the folder `--kb` names on the command, else
   `TESSR_KB_DIR`, else `.tessera/kb/` in the working directory or its nearest ancestor holding one, refused on Linux
   and macOS where it belongs neither to the account nor to root. It imports and merges every `*.kb.zip` there when it
   starts, for any MCP client, with a cache keyed by the files' digests and a stated start budget. `tessr kb import
   <file>`, and the MCP tool `import`, add one by hand.
4. **Trust is pinned in the folder.** Its `trust.toml` pins each team's SSH Ed25519 key; a file whose parts no pinned
   key verifies is refused unless the trust file marks it trusted by its name.
5. **An imported Knowledge base is read-only.** Every writing command and `check` is refused `E-KB-READONLY`, and
   every answer names each part it read with its commit and the commit's date.
6. **The hint is an MCP tool of the door in this stage** (RUL-157, point 2), as well as the hook, and `tessr find`
   (RUL-198) is built in this stage. The reader's `lookup` of RUL-157, point 1, is not built: over an import the
   engine's hint is whole, its title class included, and `find` searches by words.
7. **Where:** Claude Code on the web, headless and deployed agents (`claude -p`, the Agent SDK, any MCP client). A
   claude.ai chat, which runs no local MCP server, is out of this stage, and so is RUL-157, point 4's plugin for it.
8. **Tessera does no serving and no authentication.** It ships two workflow templates: a team's export, signature and
   publication to its company's own storage, under that storage's access control; and an agent deployment that
   downloads its files into its knowledge folder before it starts.
9. **The end state widens** to three environments, Claude Code on the web with Tessera's plugin, `claude -p` in a fresh
   container, and an Agent SDK or MCP-only client with no hooks, each holding only the merged file of Tessera's two
   halves and its trust file, and each answering the hint, `brief` and `find` as a clone answers them, byte for byte
   outside the stamp (AC-576). The file's `README.md` stays the way in for an agent without the plugin.

**What breaks if this is wrong.** A separate reader answers what the engine would answer only as far as a
cross-package suite holds it, and every MCP revision, bound and grammar change lands twice. An import that writes would
make two copies of one text under two gates. An import with no pinned key serves whatever a storage bucket holds as a
team's knowledge.

**Informs:** RUL-155; RUL-157; RUL-197; RUL-198; ADR-30.2.2; ADR-30.2.6; ADR-30.2.7; ADR-30.2.8; ADR-36.2.10;
AC-333; AC-337; AC-576; AC-581; AC-582; AC-583;
AC-584.

## RUL-213 — Tessera's repository lands a bump of its own schema as one commit of the configuration, its build and its tests, no document beside them, with the validation's pin moved by the same pull request

**Date:** 2026-12-13.

**Decision:** settles RUL-208's point 9, the four points it left open on how Tessera's source repository lands a bump
of its own schema under its own gates.

1. **The bump is one commit that changes no judged path but `.tessera/registries.toml`.** Its configuration changes
   the `schema` line alone. Beside it, the commit carries the build that reads the new number (its schema constant
   and schema file), the tests, and every other file outside the judged paths: `src/` but for the three paths
   Registries declare there (`src/tessr/manual/cases`, `src/tessr/manual/examples`, `src/tessr/manual/words.md`),
   `tests/`, `ci/`, `.github/`, `tools/`. It changes no document of a Registry, no Global registry file, nothing
   else under `.tessera/` and no `.gitattributes`. This is the commit a user makes: the configuration and the tool
   that reads it, together, so that no commit of the Default branch holds a configuration its own build cannot read.
   Point (a) of RUL-208.9 is settled: the bump carries its build, and it carries no document.
2. **A bump's crossing reads the judged paths it changes, not every file** (ADR-6.2).
   The advance and the read point cross a step that changes `.tessera/registries.toml` with the node keys equal and,
   beside it, only files outside every judged path. Each half is crossed alone, a file outside the judged paths
   holding a Citation's line and never its meaning, so the union is crossed too. The same crossing applies outside a
   bump, to a policy change committed with a file outside the judged paths. **What breaks without it:** the build
   refuses every commit of point 1 `E-CHECK-BUMP`, "a commit since it changes a judged path", with a `next:` that
   declares the identity baseline the Desired state already advances to, so following it never ends. A user who
   bumps the configuration with the pinned version of the Action in the same commit is refused the same way.
3. **The bump carries no document, so a change of shape reaches the guide before its bump.** A bump that changes
   a judged path beside its configuration stops the advance: once it lands, the effective identity baseline stays
   on a commit of the schema before it. When no release carried that schema, this build reads that commit at no
   configuration, and ADR-6.2's refusal of such a bump is load-bearing (point 8 says why). When a release carried
   it, the build reads the commit, and only this ruling keeps documents out of Tessera's own bump. Tessera's
   repository therefore never needs a document in its bump:
   - **The guide states no schema number** (AC-586). It writes the schema the build reads as
     `<schema>`, which the replay reads as the build's number. A bump then changes no chapter, and its replayed
     examples pass with the new build unchanged.
   - **A key moved or removed, or a file added or removed, lands as an addition, then a removal.** Before the first
     release, the schema absorbs the new key or file (ADR-1.2), the configuration and the guide move to it, and the
     bump removes the old one: one bump, which the guide no longer names. From the first release, the addition is a
     bump of its own, since a released schema absorbs nothing: two bumps for one move, and a user who skips the
     first migrates once.
   - **A value's meaning never changes under the same spelling** in Tessera's own schema: a new meaning is a new
     value, added, then the old value removed, the same two steps. A key or a value that no configuration holds and no
     release has carried may change its meaning as it stands (ADR-1.2). Among the other values, `enforce =
     "new"` at schema 15 is the one exception (RUL-214): it gains the ratchet, and changes which entries are old.
   - The decision records and criteria lead the build as always, their criteria postponed (ADR-1.2). The word leaves
     after the bump, in an ordinary change judged by its configuration.
   - **While a criterion is postponed, no test cites it.** The suite refuses such a test, and it refuses a criterion
     that neither holds the word nor has a test. So the bump's tests cite no criterion, and the change that removes the
     word makes them cite it. **Not chosen:** an exception in the suite for a bump, read from a list or from the
     history, which would let a stale word pass; and tests that land after the bump, which would land its build unproven.
4. **The dogfood test needs nothing new** (point (b) of RUL-208.9). `clone_under_test` makes the commit under
   test the clone's Default branch, so its `check --tree default` reads the bump's own configuration, with no bump
   in flight in that clone, and with point 2 the advance crosses the bump and reads the identity baseline at it.
   RUL-208.9(b)'s premise, a refusal while the Default branch is of the old schema, does not hold for that fixture.
5. **The pins move in the bump's own pull request** (point (c)). Its second commit sets `TESSR_COMMIT` of
   `.github/workflows/validator.yml` and of the job `drafts` of `.github/workflows/verdict.yml` to the bump's own
   commit, the first one. Both workflows run as the Default branch holds them, so the old pin serves every run
   until the merge, against a Default branch of the old schema, and the new pin every run after it, against the new
   one: there is no window in which a pin and the Default branch disagree. The pull request is merged with a merge
   commit, never squashed or rebased, so the pinned commit is in the Default branch's history, which `fetch_build`
   requires.
   - **The bump drafts nothing.** Every writer waits for the landing (RUL-208.4), so a Provisional id in the bump
     could not be validated by either pin.
   - **Its `drafts` check reads refused, and that is expected.** The old pin plans the bump's head with a tree of
     the new schema and refuses the plan, `E-DRAFT-FINDINGS` over `E-CONFIG-SCHEMA` with `next: set schema = <old>`,
     a `next:` this bump ignores. `drafts` is no required check and a refused plan counts no drafted act, so the
     tests run in full and `verdict` waits only for the required checks and the owner's approval of `.tessera/` and
     `.github/`.
6. **The order** (point (d)):
   0. **Before.** Once: point 2, AC-586 and AC-422's amendment are built on the Default branch. Without that
      amendment, the cut's test refuses every `[identity]` table, since the private repository's names a private
      commit, so it would refuse the public one of step 1. Once per change of shape: the addition of point 3 lands and
      the guide moves to it.
   1. **The identity baseline at the tip.** A change that declares `[identity] baseline = <the Default branch's
      tip>`, alone, judged by the old build (`E-CHECK-BASELINE` verifies it), lands.
   2. **No judged path lands between 1 and 3.** A change of a document stops the advance before the bump's base, and
      the bump, from a schema that no release carried, is refused `E-CHECK-BUMP` until step 1 is made again at the
      new tip. A change outside the judged paths may land: the advance crosses it. A change of the configuration that
      changes the node keys, a Registry declared or dropped, a storage moved, `[global]` or `citations.exclude`
      edited, stops the advance as a document's change does: it lands before step 1 or after step 4, never between
      them.
   3. **The bump's pull request,** two commits on the tip after step 1: the bump of point 1, then the pins of point
      5. It is rebased onto the tip if the tip moves, never updated by a merge of the Default branch into it, so each
      of its commits is a commit of the new schema made on a commit the advance reaches. Its gates: `tessera`, whose
      Action at the merge commit fetches by RUL-208 and judges the bump by its own configuration, read at the bump;
      `linux`, the suite with the new build, the guide replay and the dogfood included; `identity`; `verdict`.
   4. **After the merge,** nothing is declared again: the advance crosses the merge, and the effective identity
      baseline is the merge commit, a commit of the new schema.
7. **What breaks if this ruling is wrong.**
   - **The bump with a document in it,** landed past its refusal: every later identity verdict of a Citation that
     the old-schema baseline holds passes unread. Measured below, it hid an `E-CITE-IDENTITY`.
   - **The bump before step 1, or after a document landed since, from a schema that no release carried:**
     `E-CHECK-BUMP` on its pull request, loud.
   - **The pins in a pull request of their own,** before the bump: the new build plans every drafting pull request
     against a Default branch of the old schema, a writer that waits (RUL-208.4). After it: the old build cannot
     read the Default branch, and its `tessr system fetch` refuses every validation until the pins land. Either way
     no drafted pull request is validated for the time between the two merges.
   - **The bump squashed or rebased on merge:** the pinned commit is in no history of the Default branch, and every
     validation stops at `fetch_build` until a new pin lands.
   - **A Registry declared between step 1 and the bump, from a schema that no release carried:** the advance stops
     at its merge, and the bump is refused `E-CHECK-BUMP` until step 1 is made again at the new tip, loud. Declared
     at any other time, it is an ordinary change of the configuration: the schema is unchanged, every build of that
     schema reads it, no pin moves and no writer waits.
   - **The build first, or the configuration first, in two pull requests:** the Default branch holds a commit whose
     own build cannot read its configuration, and its own Action refuses it, `E-CONFIG-SCHEMA`.
8. **A read point whose configuration this build cannot read covers nothing** (ADR-6.2). When the effective
   identity baseline C is a commit whose configuration is of another, unreleased schema and is not carried to a read point this
   build reads, every Citation with segments that C holds is `E-CITE-HISTORY`, as a line older than its readable
   boundary is, and is never resolved unread. AC-585 states it. Without this rule, such a C gives those citations no
   lineage verdict at all.
9. **Not chosen:**
   - **Reading C with the bump's configuration**, so that a bump could carry its documents and be judged from C
     overlaid with its configuration. It would be the one engine path that only Tessera's repository takes, and a
     key outside the node keys that changes what a line cites would make it wrong in silence.
   - **Relaxing the refusal alone**, to accept a bump on the tip whatever it changes, reading it at C. Measured
     below, it passed the bump that rewrote a cited section with no finding.
   - **Judging Tessera's repository with a pinned build**, the build landing as an ordinary change and the
     configuration later, as a user upgrades. Between the two merges the build under test could not judge its own
     repository, and the Action at the commit (`uses: ./`) would refuse the Default branch.
   - **The pins in a later pull request:** a window with no validation (point 7).

On 2026-12-13, on a copy of the repository (a bare remote holding `main` at `51fa912` and its eight ledger refs,
never the real remote), with the build of `51fa912` and the same build reading schema 15 (its constant, its schema
file renamed, 159 test files rewritten to the new number):

- **The build as it is.** On a Default branch declaring the identity baseline at its tip, a bump carrying its build
  and tests and no document was refused `E-CHECK-BUMP` "a commit since it changes a judged path", its `next:`
  naming the tip the Desired state already advanced to; the same with the guide rewritten to 15 was refused the same
  way. The guide's replay of `004-brief.md` with the new build and the old guide failed at its first step,
  `E-CONFIG-SCHEMA`.
- **Point 2 alone (10 lines in `baseline.py`).** The bump carrying its build and tests passed with 0 findings; the
  bump carrying the guide too was still refused.
- **The silent miss.** With `README.md` citing `ADR-14.1` in a commit the identity baseline advanced to, and a bump
  that also retitled and rewrote `## 1. Context`: the refusal relaxed alone passed it with the two shape findings
  and no `E-CITE-IDENTITY`; the same edit as an ordinary change under the old build gave `E-CITE-IDENTITY`. Landed
  past its refusal, and again with the rewrite in a later ordinary commit, `check --tree default` gave no
  `E-CITE-IDENTITY`, its effective identity baseline the commit of schema 14. After a bump of the configuration
  alone, the same later commit gave `E-CITE-IDENTITY`, the effective identity baseline the bump's merge.
- **The order, rehearsed** with point 2 and the guide's placeholder prototyped: the identity baseline declared at the
  tip passed the commit hook and the Action, 0 findings; the bump of point 1 with the pins of point 5 passed the
  commit hook and the Action at its merge commit, 0 findings, read at the merge commit itself. The old pin's plan of
  the bump's head refused, `E-DRAFT-FINDINGS` over `E-CONFIG-SCHEMA`. The guide's and the manual's replays then
  failed on the commit ids and tree digests their outputs show, which every bump changes, as the configuration's
  bytes change: AC-586 holds those to their shape too.
- **The suite on the bump's merge commit,** every test not marked slow, 8 workers. Without the shape of
  AC-586: 55 failed, 6929 passed, 57 skipped, 1 error, 49 of the failures the guide's and the manual's
  replays. With it prototyped (each commit id the run holds, and the digest in both `<n> paths differ (<digest>)` and
  `(digest <digest>)`), and with three files the rehearsal's bump had missed carrying the new number,
  `tools/measure/perf_corpus.py`, `tools/readme_demo.py` and a test's expected value, each a file point 1 carries:
  1 failed, 6984 passed, 57 skipped, in 27 min 25 s. The one failure is the cut's test refusing the `[identity]`
  table of step 1, which AC-422's amendment settles (point 6, step 0).
- **Declaring a Registry,** on a clone of `51fa912`: `tessr setup declare` wrote the Registry's tables and left the
  `schema` line as it was, and `tessr setup agents` rewrote the three agent files; `check --tree staged` and `check
  --tree HEAD` of the commit gave 0 findings with the commit's own build. On a small repository that drafts every act,
  `tessr mint` into the Registry was refused `E-MINT-REGISTRY` until the declaration landed, `tessr setup converge`
  was refused `E-DRAFT-SHARED`, and the validation's plan of the first draft read `would create ledger` for it.

**Informs:** RUL-208; RUL-205; ADR-1.2; ADR-6.2; ADR-8.2; AC-119; AC-422; AC-440; AC-585; AC-586.

## RUL-214 — Under schema 15, enforce = "new" keeps its spelling and gains the ratchet: the one value in use whose meaning changes under the same spelling

**Date:** 2026-12-22.

**Decision:** settles whether `enforce = "new"` may carry the ratchet of schema 15 (AC-592, AC-593) under its own
spelling, which RUL-213.3.3 rules out for every value of Tessera's own schema.

1. **`"new"` keeps its spelling at schema 15 and gains the ratchet.** A cap judges an old Entry against the larger of
   the cap and its size at the baseline (ADR-21.2), except `section_max_bytes` (RUL-215). Which entries are old is
   RUL-216's. `enforce` accepts
   `"all"` and `"new"`, as at schema 14: no value is added and none is removed.
2. **Why: the value keeps its purpose.** `"new"` still judges by the whole shape what its baseline does not hold,
   and still grandfathers the debt of what it holds: a document nobody changed never has to change to pass.
   The ratchet only stops that debt from growing. A value that let it grow with no bound would go unused.
3. **`"new"` only.** RUL-213.3.3 stands for every other value: a new meaning is a new value, added, then the old
   value removed. `"new"` changes its meaning once, at schema 15: the ratchet, and which entries are old.
4. **What it does to the bump.**
   - **The bump is still the `schema` line alone** (RUL-213.1, AC-593): no configuration rewrites `"new"`.
   - **The guide replay is unchanged, and AC-586 holds.** No chapter shows an old Entry growing under a cap, so every
     chapter replays with the build of schema 15 and no difference.
   - **The guide's prose on `"new"` is rewritten once, after the bump lands** (ADR-1.2), with the removal
     of the marks decided, not built (RUL-213.3): UG-14.3, UGD-14.5 and the C6 row of UGD-7.1.1. Prose is not
     replayed, so no gate sees it.
5. **What breaks if this is wrong.** A reader who holds the meaning of schema 14 expects an old Entry to grow under
   `"new"`. The commit that grows it past its cap is refused, `E-SHAPE-BYTES`, `E-SHAPE-LINES` or `E-SHAPE-SECTIONS`,
   naming the cap and, except under `section_max_bytes`, the size at the baseline when that size is the limit, and the
   bump over such an Entry is refused at the bump (AC-593). The misreading costs a refusal, never a document judged
   another way in silence. A repository that needs old entries to grow past their caps gets a value of its own, added as
   point 3 says.
6. **Not chosen:**
   - **A new value, with `"new"` removed in the bump.** Every configuration under `"new"` would rewrite the value
     in its bump, for a meaning its readers already give the word.
   - **A third value, `"frozen"`, beside `"new"` and `"all"`.** It would go unused.

**Informs:** RUL-213; RUL-216; ADR-1.2; ADR-21.2; AC-586; AC-592; AC-593.

## RUL-215 — section_max_bytes counts each heading's own text, and an old text over it passes only while it is unchanged

**Date:** 2026-12-22.

**Decision:** settles what `section_max_bytes` counts, and how it judges an old Entry under `enforce = "new"`
(ADR-21.2).

1. **It counts each heading's own text**, up to the next heading of any level. No other cap changes. A declared
   section's `max_bytes` applies beside it, no longer in its place.
2. **An old text over the cap passes only while it is unchanged.** Once changed, it must meet the cap as new text does:
   for this key alone, shrinking is not enough (RUL-214.1).
3. **The schema stays 15** (ADR-1.2). No release has carried schema 15 or the key, and no branch of Tessera's public
   and private repositories has ever declared a cap in lines, bytes or sections, so no tree changes verdict. **The
   condition:** neither repository declares `section_max_bytes` until its pins and its installed builds read this
   meaning, since an earlier build of schema 15 counts the subsections and does not refuse the file.
4. **What it costs:** ADR-21.4. **What stays open:** a way for a command's own rewrite to pass, this key included.

**Informs:** RUL-213; RUL-214; ADR-1.2; ADR-8.2; ADR-21.2; ADR-21.5; AC-592; AC-597; AC-598.

## RUL-216 — Under enforce = "new", a document that stood when the shape was set passes until it is edited, and an Entry that stood then may be edited up to its size then

**Date:** 2026-12-23.

**Decision:** settles which documents count as old under `enforce = "new"` at schema 15 (ADR-21.2).

The words used here:

- A Registry's **shape** says what its documents must contain, and its **caps** how large they may be. `enforce = "new"`
  asks the whole shape of new documents only.
- The **baseline** is the Default branch just before the commit that set `enforce = "new"`, or that commit itself when
  it also declares the Registry.
- An **Entry** is a document that has a number, or a numbered row of a file that lists them.
- A **record** is a line the Ledger keeps about an Entry: its text, and its place, which is its file or its row. The
  Ledger writes one when it grants the number, and one each time it learns that the Entry moved.
- The **room** of an Entry is the size it may reach.

1. **A document that stood in the baseline passes while nobody edits it**, whatever its number or place today. So does
   an exact copy of it. A change of line endings, or of blank lines at the end, is no edit.
2. **An Entry that stood in the baseline is old, and may be edited.** Only the caps judge it, and its room under each is
   the larger of the cap and its size in the baseline. `section_max_bytes` alone gives no such room: an old
   text over it passes only while it is unchanged (RUL-215). Tessera finds the document that the Entry was in the
   baseline in this order, and stops at the first found:
   1. the document whose file name or row states the Entry's number, when only one does;
   2. else, for each record of the Entry from the oldest to the newest: a document with the recorded text, or, if there
      is none, the document at the recorded place.
3. **Everything else is new**, and must meet the whole shape.
4. **Why.** Before schema 15, Tessera looked in the baseline only at the place where the Entry stands today. Once a file
   had moved, a document nobody had touched could be refused, and a new document could pass as old. The records say
   where the Entry was before, and with which text.
5. **What follows from it:**
   - An Entry deleted, then put back and edited under its own number, is still old.
   - A document that stood in the baseline with no number is old once it has one. If it was both moved and edited before
     it got its number, it is new. In a draft, it gets its number when the draft is validated.
   - A document whose text holds its new number is new: writing the number there is itself an edit.
   - A branch and the Default branch it lands on give one answer, save for a waiting draft in the two cases below.
   - **A record never takes room away.** Once a move is recorded, an edit that was refused may pass, and none that
     passed is refused. There are three exceptions. A reset of the Ledger that joins two histories may change which
     record is the oldest. A draft that waits for its number may lose its room when another clone first grants a number
     to the same file with another text, or when a file name of the baseline states the number that the draft gets.
   - **The price: some new documents pass as old.** A new document written over an old one's file, given a number at an
     old one's place, or moved there once the move is recorded, takes the old one's room, and the rest of the shape does
     not judge it. The stricter rules that were tried refused more honest edits of old documents.
6. **What breaks if this is wrong.**
   - An edit of an old document is refused as if the document were new. Its author puts the text back, or makes the
     document meet the shape. Or the shape is set again: one commit removes it, the next one declares it, and every
     document that stands there is then old. A row given a new number cannot be put back, since its text holds the
     number.
   - An old Entry gets less room than its own size in the baseline, when another document stood there at a
     place that the Entry had left, or with a text that the Entry had had. This is rare, and accepted.
   - A new document passes in the room of an old one.
   - The shape refuses no document that nobody edited, in any case.

**Informs:** RUL-213; RUL-214; RUL-215; ADR-1.2; ADR-5.2; ADR-21.2; ADR-21.5; AC-439; AC-592; AC-593;
AC-594; AC-595; AC-598; AC-612; AC-613.

## RUL-217 — Every answer of Tessera comes from the state a clone can show, and ambiguity is always resolved by the user

**Date:** 2026-12-24.

**Decision:**

1. Every answer of Tessera comes from the Ledger, the commits and refs, the state git keeps, the pending changes and
   the configuration, the Moves file included. No answer depends on what an earlier command of Tessera left in the
   clone, except: the High-water marks, the clone's id and its draft counter, a door that a person closed, and a fetch
   that has just failed, which is not tried again at once.
2. Ambiguity is always resolved by the user: where one state can mean two things, Tessera asks, and changes nothing.

**Informs:** ADR-2.2; ADR-6.2.

## RUL-218 — Root is refused where its git does not check who owns a clone

**Date:** 2026-12-25.

**Decision:** Tessera refuses to run as root where the git that it would run does not check who owns a clone. The
refusal says why and what to do, and no flag or setting avoids it.

**Informs:** ADR-3.2.2.

## RUL-draft-38e81b-6 — A number belongs to one document, for ever

**Date:** 2026-12-30.

**Decision:** Once the Ledger exists, a number that was removed is never given again, neither by a mint nor by an
adoption. The document that bore it gets it back when it returns unchanged.

**Informs:** ADR-2.2; ADR-5.2; RUL-199.
