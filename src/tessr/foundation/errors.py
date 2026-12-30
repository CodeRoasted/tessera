"""The error model: stable codes, one message shape, three exit codes."""

from __future__ import annotations

import contextvars
import json
import os
import re
import shlex
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Iterable

from . import deal

EXIT_OK = 0
EXIT_REFUSED = 1
EXIT_ENVIRONMENT = 2

IGNORE = "tessr:ignore"
"""The directive that takes its own line out of the Citation scope (ADR-7.2): written here, below every domain, since
the catalog names it (`E-CITE-UNKNOWN`) and `foundation` imports no other domain (ADR-19)."""
NEXT_LINE = IGNORE + "-next-line"
"""The directive that takes the line after its own out of the Citation scope (ADR-7.2)."""

@dataclass(frozen=True)
class Code:
    """One code of the catalog: the exit a refusal carrying it ends with, what it means in one to three sentences,
    and `see`, the path in Tessera's repository of the user guide's text that details it, with the anchor of its
    section when the detail is a section. `tessr explain <code>` prints all three; every code a refusal can carry is
    in the catalog, and the user guide's error tables list the same codes with the same exits."""

    exit: int
    meaning: str
    see: str


CATALOG: dict[str, Code] = {
    "E-CONFIG-SYNTAX": Code(
        EXIT_REFUSED,
        (
         "The configuration file, .tessera/registries.toml, is not valid TOML. Nothing is read from it "
         "until it parses."),
        "docs/user-guide/015-configuration.md#1-changing-it"),
    "E-CONFIG-SCHEMA": Code(
        EXIT_REFUSED,
        (
         "The configuration holds a missing or unknown key, a value of the wrong type or pattern, or a "
         "schema version this build does not read. In Local mode it also names a project.default_branch "
         "that is missing, or present while a remote is declared."),
        "docs/user-guide/015-configuration.md#1-changing-it"),
    "E-CONFIG-SEMANTIC": Code(
        EXIT_REFUSED,
        (
         "The configuration parses and fits the schema, but breaks a rule across its keys, such as two "
         "registries declaring one prefix or one storage path."),
        "docs/user-guide-depth/015-configuration-keys.md"),
    "E-CONFIG-LAYOUT": Code(
        EXIT_REFUSED,
        (
         "A command must rewrite a declaration written in a layout its editor does not write, such as a "
         "storage table outside the inline table or dotted keys. Nothing is written; edit it by hand, or "
         "rewrite it in a layout the command writes."),
        "docs/user-guide/020-errors.md#1-the-shape-of-an-error"),
    "E-CONFIG-SOURCE": Code(
        EXIT_REFUSED,
        (
         "The configuration cannot be read where it must be: the default branch or its configuration file "
         "is absent, the remote's HEAD is unknown or names another branch, the branch this clone recorded is gone "
         "from the remote, or another remote is declared there."),
        "docs/user-guide/001-start-here.md#4-the-rule-behind-most-surprises"),
    "E-CONVERGE-REMOVED": Code(
        EXIT_REFUSED,
        (
         "A Registry was removed from the configuration while its Ledger still holds an active row, or "
         "owns a number and records no prefix. End its entries first, or keep it declared."),
        "docs/user-guide/016-changing-a-registry.md#5-dropping-a-registry"),
    "E-CONVERGE-PREFIX": Code(
        EXIT_REFUSED,
        (
         "A declared prefix is recorded or owned by another Registry's Ledger, or a removed Registry's "
         "prefix is declared again under another key. A prefix belongs to one Registry for good."),
        "docs/user-guide/016-changing-a-registry.md#5-dropping-a-registry"),
    "E-CONVERGE-DUPLICATE": Code(
        EXIT_REFUSED,
        (
         "Two existing files a new Ledger would adopt carry the same number."),
        "docs/user-guide/002-existing-documents-and-debt.md#1-adopting-what-is-there"),
    "E-FORM-NAME": Code(
        EXIT_REFUSED,
        (
         "A file name matches its Registry's file-name template but states a number the template cannot "
         "render."),
        "docs/user-guide-depth/016-changing-a-registry-in-depth.md#1-file-names-templates-slugs-and-portable-names"),
    "E-FORM-PORTABLE": Code(
        EXIT_REFUSED,
        (
         "A file's name is not portable to every OS, or collides with another tracked path of its storage "
         "once case and Unicode normalisation are folded."),
        "docs/user-guide-depth/016-changing-a-registry-in-depth.md#1-file-names-templates-slugs-and-portable-names"),
    "E-DETECT-MIXED": Code(
        EXIT_REFUSED,
        (
         "tessr setup detect would add its proposal to a configuration change that has not landed, making "
         "a mixed change check refuses. Nothing is written; land the change in flight first."),
        "docs/user-guide/015-configuration.md#1-changing-it"),
    "E-DECLARE-PATH": Code(
        EXIT_REFUSED,
        (
         "tessr setup declare names a path it cannot declare: no folder, the root of the working tree, a "
         "path under .git or .tessera, or one holding a tab or a line break."),
        "docs/user-guide/002-existing-documents-and-debt.md#1-adopting-what-is-there"),
    "E-DECLARE-PREFIX": Code(
        EXIT_REFUSED,
        (
         "tessr setup declare cannot choose a prefix or a key for this folder: the folder is not one tessr"
         " init recognises, or its name gives no key. Run the command again with --prefix."),
        "docs/user-guide/002-existing-documents-and-debt.md#1-adopting-what-is-there"),
    "E-DECLARE-TAKEN": Code(
        EXIT_REFUSED,
        (
         "tessr setup declare names a key or a prefix that a Registry or the Global registry already "
         "declares, or that a Ledger records. Choose another, or move the Registry that holds it."),
        "docs/user-guide/002-existing-documents-and-debt.md#1-adopting-what-is-there"),
    "E-DECLARE-KNOWN": Code(
        EXIT_REFUSED,
        (
         "tessr setup declare names a folder that a Registry of the working tree is already declared at."),
        "docs/user-guide/002-existing-documents-and-debt.md#1-adopting-what-is-there"),
    "E-DECLARE-MIXED": Code(
        EXIT_REFUSED,
        (
         "tessr setup declare would add a Registry while the working tree's configuration already differs "
         "from the default branch's by more than the registries it adds. Land that change first."),
        "docs/user-guide/002-existing-documents-and-debt.md#1-adopting-what-is-there"),
    "E-DECLARE-ASK": Code(
        EXIT_REFUSED,
        (
         "tessr setup declare would bring findings in folders whose outcome no option answers, and has no "
         "terminal to ask, or its input ended before every folder was answered. Nothing is written."),
        "docs/user-guide/002-existing-documents-and-debt.md#1-adopting-what-is-there"),
    "E-DECLARE-RECORD": Code(
        EXIT_REFUSED,
        (
         "tessr setup declare --record names a file that holds no number two files of the folder state, or two "
         "files of one number. Nothing is written."),
        "docs/user-guide/002-existing-documents-and-debt.md#1-adopting-what-is-there"),
    "E-CONVERGE-PATH": Code(
        EXIT_REFUSED,
        (
         "A Registry's storage path is taken: by a file, or by a folder where the Registry is one file; or its folder "
         "cannot be made. Or the folder that git runs this clone's hooks from cannot be made, read or written, or a "
         "hook in it cannot be read or is a folder."),
        "docs/user-guide/015-configuration.md#1-changing-it"),
    "E-ALLOC-MARK": Code(
        EXIT_REFUSED,
        (
         "This clone's High-water file, its record of the Ledger heads it saw, does not read. Every command "
         "that writes refuses it before any fetch: rebuild it from this clone's Ledger view with tessr system "
         "fetch --rebuild-marks. Or it could not be written after a grant: each number the message names is yours, "
         "but those it says are not; fix the cause, then run what the next: line says."),
        "docs/user-guide/017-the-ledger.md#6-when-your-clone-seems-confused"),
    "E-ALLOC-REGRESSION": Code(
        EXIT_REFUSED,
        (
         "A Registry's Counter ref is absent, does not descend from the last head this clone saw, holds a "
         "commit that is not a Tessera Ledger commit, or holds another Registry's Ledger. Numbers already "
         "granted could be granted again, so nothing is granted, and nothing is read from it either, until the "
         "Ledger this clone saw is put back or its owner resets it."),
        "docs/user-guide/017-the-ledger.md#5-when-the-ledger-on-the-remote-moves-backwards"),
    "E-ALLOC-CONTENTION": Code(
        EXIT_ENVIRONMENT,
        (
         "Other clones won every race for the next number until the retry budget had passed and eight attempts had "
         "lost. Run the command again."),
        "docs/user-guide/010-working-in-a-team.md#2-numbers-do-not-live-on-branches"),
    "E-ALLOC-ABSENT": Code(
        EXIT_REFUSED,
        (
         "A command would write in a Registry that has no Ledger, and nobody has said that its numbers may start: the "
         "Ledger may be one nobody started, one that a fork or a copy did not take along, or one that was lost, and in "
         "the last two a new one gives again every number the other gave. In a fork or a copy, make the repository "
         "that holds the ledgers your configuration's remote with git remote rename origin fork && git remote add "
         "origin <the URL of the repository you forked> && git fetch origin && git remote set-head origin --auto && "
         "tessr system fetch, then push your branches with git push fork <branch>, or, with no push rights on that "
         "repository, draft with tessr draft start. If another clone of this repository still holds the Ledger, tessr "
         "system fetch there refuses E-ALLOC-REGRESSION and says how to put it back; if none does, whoever owns the "
         "numbers starts one, at a terminal with tessr setup converge, which asks, or, where a landed number leaves "
         "nothing to ask, as tessr setup converge --help says, and an agent stops and asks its user."),
        "docs/user-guide/017-the-ledger.md#1-where-numbers-live"),
    "E-ALLOC-LANDED": Code(
        EXIT_REFUSED,
        (
         "A number of a Registry landed on the default branch above its Ledger's counter, and the act would give one "
         "at or below it, which may be given already: either the Ledger lost its grants, or the number was written by "
         "hand. Whoever landed it runs tessr system fetch in the clone that did it: refused E-ALLOC-REGRESSION there, "
         "the Ledger lost grants, and that refusal's next: line repairs it; answered there, the number was written by "
         "hand. A record written by hand is claimed for good by tessr adopt, as the refusal's next: line plans it, and "
         "a mistake is taken out and that landed, its file listed in registries.<key>.storage.exclude, its row "
         "corrected or removed in a Registry kept in one file, or, where the file is already gone, its number declared "
         "in registries.<key>.reused, which keeps it from every other document, while a draft waits for none of this: "
         "tessr draft start."),
        "docs/user-guide/017-the-ledger.md#5-when-the-ledger-on-the-remote-moves-backwards"),
    "E-ALLOC-PUBLISH": Code(
        EXIT_REFUSED,
        (
         "Publishing a local Ledger met a different history on the remote, or the remote's refs moved "
         "while it was published. Nothing of the publish landed."),
        "docs/user-guide/017-the-ledger.md#4-working-with-no-remote"),
    "E-INIT-EXISTS": Code(
        EXIT_REFUSED,
        (
         "tessr init --preset runs in a repository whose working tree already holds "
         ".tessera/registries.toml."),
        "docs/user-guide/001-start-here.md#2-the-first-minutes"),
    "E-INIT-EMPTY": Code(
        EXIT_REFUSED,
        (
         "tessr init without --preset found folders of documents and recognises none of them, and none was"
         " declared. Nothing is written."),
        "docs/user-guide/001-start-here.md#2-the-first-minutes"),
    "E-INIT-ASK": Code(
        EXIT_REFUSED,
        (
         "tessr init has a question to ask and no terminal to ask it on, or its input ended before the last "
         "answer. Nothing is written."),
        "docs/user-guide/001-start-here.md#2-the-first-minutes"),
    "E-AGENTS-ASK": Code(
        EXIT_REFUSED,
        (
         "tessr setup agents would add its block to a file the project holds, with no terminal to ask and no "
         "answer given for that file, or its input ended at its question. Nothing is written."),
        "docs/user-guide/006-your-agent.md"),
    "E-ALLOC-REMOTE": Code(
        EXIT_ENVIRONMENT,
        (
         "The remote is unreachable, or refused the push for a reason other than a race, such as "
         "permissions or a host refusing the ref namespace. Git's own words are quoted."),
        "docs/user-guide/018-recovery-and-leaving.md#2-reset-an-adoption-gone-wrong-or-a-ledger-with-two-histories"),
    "E-ALLOC-REMOTE-RULESET": Code(
        EXIT_REFUSED,
        (
         "The host's push rules refused the update of a Ledger ref. A repository admin must let pushes of "
         "refs/tessera/* pass."),
        "docs/user-guide/018-recovery-and-leaving.md#2-reset-an-adoption-gone-wrong-or-a-ledger-with-two-histories"),
    "E-ALLOC-REMOTE-ARCHIVED": Code(
        EXIT_ENVIRONMENT,
        (
         "The remote repository is archived, so no number can be granted on it."),
        "docs/user-guide/018-recovery-and-leaving.md#2-reset-an-adoption-gone-wrong-or-a-ledger-with-two-histories"),
    "E-MINT-REGISTRY": Code(
        EXIT_REFUSED,
        (
         "The Registry key given is not declared, or a name is to be bound while the default branch "
         "declares no Global registry. A prefix or a key in another case gets the whole command under the "
         "right key as its next line. When tessr setup detect is given a folder of documents, declare it "
         "first with tessr setup declare."),
        "docs/user-guide-depth/020-errors-by-code.md#2-the-general-codes"),
    "E-MINT-NUMBERING": Code(
        EXIT_REFUSED,
        (
         "The Registry has no grant yet, and the working tree holds another numbering of its prefix: numbered files "
         "outside its folder, or under a name its template does not number, or padded ids in prose. A first grant "
         "would start a second numbering beside them, for good. Run the next: line, which numbers those files in the "
         "Registry under the numbers their names state; or, if they are another numbering you keep apart, add them to "
         "citations.history, or to citations.exclude, then mint again."),
        "docs/user-guide-depth/020-errors-by-code.md#2-the-general-codes"),
    "E-MINT-TITLE": Code(
        EXIT_REFUSED,
        (
         "The title is empty, too long, or holds a line break, the file name it renders is too long or "
         "not portable, or the row it would write is read as no entry."),
        "docs/user-guide/016-changing-a-registry.md#1-how-files-are-named"),
    "E-MINT-EXISTS": Code(
        EXIT_REFUSED,
        (
         "The file a mint would write already exists, a tracked path equals it once case is folded, or an Entry of "
         "the Ledger, on any branch, holds that path or that row's key. "
         "Found before the grant, nothing is granted; found after, the number is granted and that file is "
         "its document."),
        "docs/user-guide-depth/020-errors-by-code.md#2-the-general-codes"),
    "E-MINT-WRITE": Code(
        EXIT_ENVIRONMENT,
        (
         "The number is granted, and its file, or its row, cannot be written: a full disk, or a folder that cannot be "
         "written. Fix the cause, then write by hand the first line, or the row, that the message expects. Do not mint "
         "again: a second mint takes another number, or is refused."),
        "docs/user-guide-depth/016-changing-a-registry-in-depth.md#1-file-names-templates-slugs-and-portable-names"),
    "E-NAME-SHAPE": Code(
        EXIT_REFUSED,
        (
         "A name breaks the name grammar, in a declaring row or given to mint or adopt. Nothing is "
         "allocated."),
        "docs/user-guide/012-names-and-glossaries.md#1-declaring-a-glossary"),
    "E-NAME-DUPLICATE": Code(
        EXIT_REFUSED,
        (
         "Two declaring rows hold colliding names, or one row holds names of two entries, or a name to "
         "bind collides in the working tree or is given twice."),
        "docs/user-guide-depth/012-file-registries-and-names.md"),
    "E-NAME-UNBOUND": Code(
        EXIT_REFUSED,
        (
         "A name the Ledger binds as active is declared by no row of the Judged tree, though a declaring "
         "file in its history declared it."),
        "docs/user-guide/012-names-and-glossaries.md#1-declaring-a-glossary"),
    "E-NAME-RELEASED": Code(
        EXIT_REFUSED,
        (
         "A declaring row holds a name the Ledger records as released, and the default branch no longer "
         "declares it. Merge the default branch."),
        "docs/user-guide/012-names-and-glossaries.md#4-renaming-or-correcting-a-name"),
    "E-NAME-UNREGISTERED": Code(
        EXIT_REFUSED,
        (
         "A staged tree or a commit declares a name no Ledger row binds. Bind it with tessr mint or tessr "
         "adopt."),
        "docs/user-guide/012-names-and-glossaries.md#1-declaring-a-glossary"),
    "E-NAME-TAKEN": Code(
        EXIT_REFUSED,
        (
         "A name to bind collides with a name the Ledger binds to another Entry, in any state. It is "
         "refused, never retried."),
        "docs/user-guide/012-names-and-glossaries.md#1-declaring-a-glossary"),
    "E-CITE-NAME-RETIRED": Code(
        EXIT_REFUSED,
        (
         "A staged or committed Citation names a retired name that the tree no longer declares. With a "
         "successor the Ledger records, tessr fix name rewrites the Citation; with none, write the word as "
         "a common word. To cite another name in its place, run tessr fix name \"<old name>\" \"<new "
         "name>\", and to quote the former name, write it in a code span."),
        "docs/user-guide/012-names-and-glossaries.md#4-renaming-or-correcting-a-name"),
    "E-SYNC-MOVED": Code(
        EXIT_REFUSED,
        (
         "tessr sync --digest names a plan that is no longer the plan: a Ledger, the default branch or the "
         "working tree moved since it was printed. Nothing is written; read the plan again."),
        "docs/user-guide/003-drafts-and-agents.md#1-the-route-of-a-drafting-branch"),
    "E-DRAFT-SHARED": Code(
        EXIT_REFUSED,
        (
         "This tree drafts: its .tessera/moves holds the line \"drafting\", and the command writes a Ledger or a "
         "ref of the remote, which nothing does before the draft's owner validates it with tessr draft stop. "
         "Nothing is written."),
        "docs/user-guide/003-drafts-and-agents.md#1-the-route-of-a-drafting-branch"),
    "E-DRAFT-FINDINGS": Code(
        EXIT_REFUSED,
        (
         "The validation of a draft grants numbers and binds names for good, so it runs only on a tree whose "
         "commit would pass: tessr check lists what stands in the way. Nothing is written."),
        "docs/user-guide/003-drafts-and-agents.md#1-the-route-of-a-drafting-branch"),
    "E-MOVES-DRAFTING": Code(
        EXIT_REFUSED,
        (
         "The line \"drafting\" of .tessera/moves stands in a tree that lands: the Default branch's, a commit's, or "
         "a staged tree on the Default branch or with HEAD detached; or tessr draft start runs on the Default "
         "branch. A drafting branch leaves the mode by its validation, tessr draft stop, before it lands."),
        "docs/user-guide/003-drafts-and-agents.md#1-the-route-of-a-drafting-branch"),
    "E-DRAFT-CONFLICT": Code(
        EXIT_REFUSED,
        (
         "A drafted act of .tessera/moves is contradicted by the Ledger: another act was recorded at its "
         "generation, its Entry or name cannot take it there, or its successor was retired. Edit or delete "
         "the line. Or an Entry of the Ledger holds the path or the row's key of a draft, which takes another."),
        "docs/user-guide/003-drafts-and-agents.md#1-the-route-of-a-drafting-branch"),
    "E-SYNC-CONFLICT": Code(
        EXIT_REFUSED,
        (
         "tessr sync cannot give a draft its number: the draft's first line no longer carries its "
         "Provisional id, or the final path is held by another file, or a file cannot be written once the number is "
         "granted. What was granted is recorded, and nothing else is: each document stays whole in its draft file or "
         "its final file. Leave both, and run the same command again."),
        "docs/user-guide/003-drafts-and-agents.md"),
    "E-ENGINE-UNREACHABLE": Code(
        EXIT_ENVIRONMENT,
        (
         "No engine answered within 15 s of being started, this process cannot create the socket it reaches its"
         " engine with, a directory stands where the engine writes its state file, a link leads a file that Tessera"
         " names itself out of the clone or into its git directory, root's command met a clone, a remote or a file that"
         " another account controls, the system does not tell the current folder, or, on Windows, a .. follows a link in"
         " the path of the hooks folder. The refusal's next: line says what to do."),
        "docs/user-guide/019-engine-and-command-line.md#1-the-engine"),
    "E-ENGINE-VERSION": Code(
        EXIT_ENVIRONMENT,
        (
         "The running engine is of another API version or build and did not stop when asked. Find and stop"
         " the process holding the clone's engine lock."),
        "docs/user-guide/019-engine-and-command-line.md#1-the-engine"),
    "E-ENGINE-LOST": Code(
        EXIT_ENVIRONMENT,
        (
         "The answer to a request was lost or did not come in time, so a write may have happened. Read the"
         " state before sending it again."),
        "docs/user-guide/019-engine-and-command-line.md#1-the-engine"),
    "E-ENGINE-STOP": Code(
        EXIT_ENVIRONMENT,
        (
         "tessr system engine stop asked the engine to stop, and it still held its lock 15 s later, or on Windows its"
         " process still ran then."),
        "docs/user-guide/019-engine-and-command-line.md#1-the-engine"),
    "E-CONFIG-ENV": Code(
        EXIT_REFUSED,
        (
         "An engine setting in the environment, TESSR_ENGINE_IDLE_SECONDS, TESSR_MINT_RETRY_SECONDS or "
         "TESSR_RECORD_CACHE_BYTES, holds no value of its kind. Set it to a valid value, or unset it for "
         "the default."),
        "docs/user-guide/019-engine-and-command-line.md#1-the-engine"),
    "E-CLIENT-STALE": Code(
        EXIT_ENVIRONMENT,
        (
         "The tessr package changed on disk after this command started, so no engine it could start would "
         "be of its build. Run the command again."),
        "docs/user-guide/019-engine-and-command-line.md#1-the-engine"),
    "E-CLI-USAGE": Code(
        EXIT_REFUSED,
        (
         "The command line is malformed: an unknown command or option, a missing or extra operand, or "
         "options that cannot go together. A request body the engine cannot read is refused with it too."),
        "docs/user-guide/019-engine-and-command-line.md#4-the-command-line"),
    "E-ROOT-CLONES": Code(
        EXIT_REFUSED,
        (
         "The command ran in a folder that is no Tessera clone, and several Tessera clones lie 1 or 2 levels "
         "below it: none is chosen. Run the command inside the clone it is about."),
        "docs/user-guide/019-engine-and-command-line.md#5-a-folder-above-your-clones"),
    "E-ROOT-WIDE": Code(
        EXIT_REFUSED,
        (
         "The command ran in a folder that is no Tessera clone, and the search for one below it read more than "
         "10 000 directory entries, so no clone is read. Run the command inside the project's clone."),
        "docs/user-guide/019-engine-and-command-line.md#5-a-folder-above-your-clones"),
    "E-ROOT-WRITE": Code(
        EXIT_REFUSED,
        (
         "The command ran in a folder that is no Tessera clone, above the one it reads, and it would change that "
         "clone: from there tessr only reads. Run it inside the clone."),
        "docs/user-guide/019-engine-and-command-line.md#5-a-folder-above-your-clones"),
    "E-GIT": Code(
        EXIT_ENVIRONMENT,
        (
         "A git command failed for a reason no other code names. Git's own words are quoted. Or this clone lacks an "
         "object, or cannot read a ref, that the answer needs: `next:` gives the command that brings it back; or a file "
         "of the git directory, such as `SQUASH_MSG`, is a link, a folder or a pipe, or cannot be read: its path is named."),
        "docs/user-guide/020-errors.md#1-the-shape-of-an-error"),
    "E-ENGINE-INTERNAL": Code(
        EXIT_ENVIRONMENT,
        (
         "The engine or the command failed unexpectedly: a defect of tessr. Report it, with the engine log where"
         " it is the engine; if a write was running, read the state before retrying."),
        "docs/user-guide/020-errors.md#1-the-shape-of-an-error"),
    "E-INSTALL": Code(
        EXIT_ENVIRONMENT,
        (
         "This copy of the tessr package has no version metadata: it was never installed. Install it with "
         "pip."),
        "docs/user-guide/020-errors.md#1-the-shape-of-an-error"),
    "E-ENGINE-EXHAUSTED": Code(
        EXIT_ENVIRONMENT,
        (
         "The engine admitted the request, then could not get a file descriptor, a thread, a process or the disk space "
         "to serve it. Raise or free the limits, or free the disk that holds the file found names, then do what the "
         "next: line says."),
        "docs/user-guide/019-engine-and-command-line.md#1-the-engine"),
    "E-ADOPT-OUTSIDE": Code(
        EXIT_REFUSED,
        (
         "The path is outside every Registry, excluded by its Registry, or not a file its template "
         "numbers."),
        "docs/user-guide/002-existing-documents-and-debt.md#1-adopting-what-is-there"),
    "E-ADOPT-MISSING": Code(
        EXIT_REFUSED,
        (
         "The path does not exist in the working tree, or no declaring row or Registry holds the name "
         "given."),
        "docs/user-guide/002-existing-documents-and-debt.md#1-adopting-what-is-there"),
    "E-ADOPT-SYMLINK": Code(
        EXIT_REFUSED,
        (
         "The path is a symbolic link, which is never adopted."),
        "docs/user-guide/002-existing-documents-and-debt.md#1-adopting-what-is-there"),
    "E-ADOPT-KNOWN": Code(
        EXIT_REFUSED,
        (
         "A row already resolves to this path, or every name given is already bound."),
        "docs/user-guide/002-existing-documents-and-debt.md#1-adopting-what-is-there"),
    "E-ADOPT-NUMBER-TAKEN": Code(
        EXIT_REFUSED,
        (
         "The number that the document states belongs to another: a row of the Ledger holds it, a Ledger head that this "
         "clone holds gave it, or the document that bore it was removed, and a removed number is never given again."),
        "docs/user-guide/002-existing-documents-and-debt.md#1-adopting-what-is-there"),
    "E-ADOPT-NAME-NUMBER": Code(
        EXIT_REFUSED,
        (
         "The declared template does not number this file, though its name looks numbered."),
        "docs/user-guide/002-existing-documents-and-debt.md#1-adopting-what-is-there"),
    "E-ADOPT-DUPLICATE": Code(
        EXIT_REFUSED,
        (
         "Two files to adopt state one number, or two rows one key."),
        "docs/user-guide/002-existing-documents-and-debt.md#1-adopting-what-is-there"),
    "E-ADOPT-CASE": Code(
        EXIT_REFUSED,
        (
         "Two files to adopt are equal once case and Unicode normalisation are folded."),
        "docs/user-guide/002-existing-documents-and-debt.md#1-adopting-what-is-there"),
    "E-ADOPT-FLOOR": Code(
        EXIT_REFUSED,
        (
         "The file or row states a number at or below its prefix's floor, which a purge or a reset keeps "
         "from being given again."),
        "docs/user-guide/018-recovery-and-leaving.md#3-purge-the-ledger-of-a-registry-you-no-longer-declare"),
    "E-ADOPT-CONFIG": Code(
        EXIT_REFUSED,
        (
         "The working tree's configuration changes this Registry's storage, which has not landed. Land "
         "that change, then adopt again."),
        "docs/user-guide/002-existing-documents-and-debt.md#1-adopting-what-is-there"),
    "E-RELINK-BOUND": Code(
        EXIT_REFUSED,
        (
         "tessr relink --now would record a new locator while the default branch still binds the Entry at "
         "its recorded file, leaving it pending there. Draft the relink instead, unless it gives a number back to the document "
         "that landed with it. Nothing is written."),
        "docs/user-guide/003-drafts-and-agents.md#1-the-route-of-a-drafting-branch"),
    "E-RELINK-STATE": Code(
        EXIT_REFUSED,
        (
         "The Entry is neither unbound nor pending, and its number did not land in the file named, so there is "
         "nothing to relink."),
        "docs/user-guide/009-moving-replacing-ending.md#2-renaming-or-moving-a-file"),
    "E-RELINK-TARGET": Code(
        EXIT_REFUSED,
        (
         "The relink's target is held by another Entry, excluded, in another Registry, or numbered by the "
         "template with another number."),
        "docs/user-guide/009-moving-replacing-ending.md#2-renaming-or-moving-a-file"),
    "E-RETIRE-STATE": Code(
        EXIT_REFUSED,
        (
         "The Entry, or the name, cannot be retired in its state: unknown, already retired, relinked by "
         "the moves file, or with nothing left to release."),
        "docs/user-guide/009-moving-replacing-ending.md#3-replacing-a-document"),
    "E-RESTORE-STATE": Code(
        EXIT_REFUSED,
        (
         "Nothing can be restored: the Entry or the name is active, the Ledger never recorded it, the number "
         "is a Released or a removed one, or a global entry's retirement retired no name of its own."),
        "docs/user-guide/009-moving-replacing-ending.md#6-undoing"),
    "E-RESTORE-UNBOUND": Code(
        EXIT_REFUSED,
        (
         "The Default branch holds no document of the retired Entry at its recorded path, or at a path it "
         "followed, so the restored Entry would bind nothing. Put the file back at its recorded path, land "
         "that commit, then restore again."),
        "docs/user-guide/009-moving-replacing-ending.md#6-undoing"),
    "E-RESTORE-TREE": Code(
        EXIT_REFUSED,
        (
         "Your working tree declares no row of the name, or of any name the global entry returns with. Put "
         "the declaring row back, then restore again."),
        "docs/user-guide/009-moving-replacing-ending.md#6-undoing"),
    "E-RESTORE-CONFIRM": Code(
        EXIT_REFUSED,
        (
         "A restore was applied without the Registry's key typed, with another key, or with no digest."),
        "docs/user-guide/009-moving-replacing-ending.md#6-undoing"),
    "E-RESTORE-MOVED": Code(
        EXIT_REFUSED,
        (
         "The restore's plan changed since it was shown, or the Ledger moved before the restore landed. Read "
         "the new plan and confirm again."),
        "docs/user-guide/009-moving-replacing-ending.md#6-undoing"),
    "E-RETIRE-BY": Code(
        EXIT_REFUSED,
        (
         "The successor named by --by is not bound on the default branch, or is the Entry itself or an "
         "Address inside it."),
        "docs/user-guide/009-moving-replacing-ending.md#3-replacing-a-document"),
    "E-RETIRE-BOUND": Code(
        EXIT_REFUSED,
        (
         "The default branch still binds this Entry, so retiring it needs either a successor, --by, or "
         "--force when it is withdrawn for good. Nothing is written."),
        "docs/user-guide/009-moving-replacing-ending.md#3-replacing-a-document"),
    "E-RETIRE-NAME": Code(
        EXIT_REFUSED,
        (
         "Retiring this name would leave its Entry with no active name. Retire the Entry, or give it a new"
         " name."),
        "docs/user-guide/012-names-and-glossaries.md#4-renaming-or-correcting-a-name"),
    "E-RETIRE-RELEASE": Code(
        EXIT_REFUSED,
        (
         "A name to release is still declared in the working tree. Delete its row, then release it."),
        "docs/user-guide/012-names-and-glossaries.md#4-renaming-or-correcting-a-name"),
    "E-ENTRY-UNBOUND": Code(
        EXIT_REFUSED,
        (
         "The Judged tree holds an Entry whose recorded file is gone and no move explains it. Restore the "
         "file, or tie it to its new place with tessr relink."),
        "docs/user-guide-depth/020-errors-by-code.md"),
    "E-FORM-ANCHOR": Code(
        EXIT_REFUSED,
        (
         "An anchor of the default Document form is malformed, duplicated, ambiguous, doubled on one "
         "heading, or on the title."),
        "docs/user-guide/008-citing.md#3-keeping-an-address-when-the-heading-changes"),
    "E-FORM-LABEL": Code(
        EXIT_REFUSED,
        (
         "A declared Document form's labels clash: two rules on one heading, two headings with one "
         "Address, a required label missing, or a label on the title."),
        "docs/user-guide/016-changing-a-registry.md#3-addressing-your-own-labels"),
    "E-RESOLVE-ADDRESS": Code(
        EXIT_REFUSED,
        (
         "The Address does not parse, is in the wrong case, is written in a former prefix, or uses a "
         "prefix no Registry declares."),
        "docs/user-guide/008-citing.md#2-pointing-at-a-section"),
    "E-RESOLVE-UNKNOWN": Code(
        EXIT_REFUSED,
        (
         "The id was never allocated in its Registry. Its suggestions name addresses to ask for, never an "
         "answer."),
        "docs/user-guide/004-brief.md#4-its-neighbour-tessr-resolve"),
    "E-RESOLVE-SECTION": Code(
        EXIT_REFUSED,
        (
         "The Entry resolves, but the section or position asked for does not. Read the Entry with tessr "
         "brief to find the right one."),
        "docs/user-guide/004-brief.md#4-its-neighbour-tessr-resolve"),
    "E-RESOLVE-PENDING": Code(
        EXIT_REFUSED,
        (
         "The Entry's recorded file or row is not in this tree: it was minted on a branch that has not "
         "landed here, or the id is a Provisional id no draft of this tree states."),
        "docs/user-guide/009-moving-replacing-ending.md#1-the-state-of-a-document"),
    "E-RESOLVE-SHALLOW": Code(
        EXIT_ENVIRONMENT,
        (
         "The judgement needs history the clone lacks: a shallow boundary, or a grafts file. Fetch the "
         "full history."),
        "docs/user-guide/019-engine-and-command-line.md#2-the-cache"),
    "E-MIGRATE-FORM": Code(
        EXIT_REFUSED,
        (
         "tessr registry migrate has no migration for this pair of forms, or a generated label would pass "
         "32 characters, or the Registry is the Global registry."),
        "docs/user-guide/016-changing-a-registry.md#3-addressing-your-own-labels"),
    "E-MOVE-PATTERN": Code(
        EXIT_REFUSED,
        (
         "After the move, a citations.exclude or citations.history pattern would match a file it did not "
         "match before, loosening the judgement. Nothing is written."),
        "docs/user-guide/016-changing-a-registry.md#2-renaming-or-moving-every-file"),
    "E-REWRITE-DIRTY": Code(
        EXIT_REFUSED,
        (
         "tessr registry move, registry migrate or the first run of setup clear would write a file that has an "
         "uncommitted change or that git is told to skip, or stage files during a merge, a rebase or another git "
         "operation, whose commit would take them. Nothing is written; do what the next: line says, then run it "
         "again."),
        "docs/user-guide/016-changing-a-registry.md#2-renaming-or-moving-every-file"),
    "E-MIGRATE-TARGET": Code(
        EXIT_REFUSED,
        (
         "A move or a migration would write to a path that already holds a file, or two entries would "
         "render one path."),
        "docs/user-guide/016-changing-a-registry.md#2-renaming-or-moving-every-file"),
    "E-MOVE-TITLE": Code(
        EXIT_REFUSED,
        (
         "A new template renders a title for an Entry whose old name and document hold none. Every such "
         "Entry is listed, and nothing is written."),
        "docs/user-guide/016-changing-a-registry.md#2-renaming-or-moving-every-file"),
    "E-MOVE-KIND": Code(
        EXIT_REFUSED,
        (
         "tessr registry move --template names a File registry, which has no file-name template."),
        "docs/user-guide/016-changing-a-registry.md#2-renaming-or-moving-every-file"),
    "E-MOVE-IDENTITY": Code(
        EXIT_REFUSED,
        (
         "A link rewrite inside a moving Entry would change it outside its link destinations, so it would "
         "no longer be the same Entry. Nothing is written."),
        "docs/user-guide/016-changing-a-registry.md#2-renaming-or-moving-every-file"),
    "E-MIGRATE-STATE": Code(
        EXIT_REFUSED,
        (
         "The Registry holds unbound or unregistered entries, which must be settled before a move or a "
         "migration; or a migration meets a prefix change that has not landed, which lands alone first."),
        "docs/user-guide/016-changing-a-registry.md#2-renaming-or-moving-every-file"),
    "E-MIGRATE-ORPHAN": Code(
        EXIT_REFUSED,
        (
         "A cited section has no Address under the target form, so its citations would lead nowhere."),
        "docs/user-guide/016-changing-a-registry.md#3-addressing-your-own-labels"),
    "E-CITE-STALE": Code(
        EXIT_REFUSED,
        (
         "The cited section moved to another Address, or the Citation is written in a former prefix or "
         "names a Provisional id that has its number. tessr fix rewrites it, unless nothing tells which section "
         "its line means since HEAD, or two documents had that Provisional id: the next: line then asks you."),
        "docs/user-guide-depth/008-citing-in-depth.md#3-identity-of-cited-sections"),
    "E-CITE-IDENTITY": Code(
        EXIT_REFUSED,
        (
         "A Citation of a section whose line of descent breaks: the section changed since the line was "
         "written, and no confirmation or recorded move says the Citation still means it."),
        "docs/user-guide-depth/008-citing-in-depth.md#3-identity-of-cited-sections"),
    "E-CITE-HISTORY": Code(
        EXIT_REFUSED,
        (
         "A Citation was written before the oldest commit whose configuration this build reads, and no "
         "confirmation says what it meant. Confirm it with tessr fix confirm."),
        "docs/user-guide/008-citing.md#4-when-a-cited-heading-is-reworded-or-moved"),
    "E-CITE-DROPPED": Code(
        EXIT_REFUSED,
        (
         "The cited section was dropped on purpose: the moves file records its move to nowhere."),
        "docs/user-guide-depth/008-citing-in-depth.md#3-identity-of-cited-sections"),
    "E-RENUMBER-TARGET": Code(
        EXIT_REFUSED,
        (
         "In tessr fix renumber, a target does not parse or does not resolve in the working tree."),
        "docs/user-guide/008-citing.md#4-when-a-cited-heading-is-reworded-or-moved"),
    "E-RENUMBER-SOURCE": Code(
        EXIT_REFUSED,
        (
         "In tessr fix renumber, a source has no Citation refused for a broken line of descent, or is a "
         "released id whose last document the target is not."),
        "docs/user-guide/008-citing.md#4-when-a-cited-heading-is-reworded-or-moved"),
    "E-READDRESS-TARGET": Code(
        EXIT_REFUSED,
        (
         "In tessr fix name, the new name is not an active name."),
        "docs/user-guide/012-names-and-glossaries.md#4-renaming-or-correcting-a-name"),
    "E-READDRESS-SOURCE": Code(
        EXIT_REFUSED,
        (
         "In tessr fix name, no Citation of the old name is refused as a retired name."),
        "docs/user-guide/012-names-and-glossaries.md#4-renaming-or-correcting-a-name"),
    "E-REWRITE-FILTER": Code(
        EXIT_REFUSED,
        (
         "A file to rewrite in place is changed by git's conversion filters beyond its line endings, so a "
         "rewrite could corrupt it. Nothing is written."),
        "docs/user-guide/008-citing.md#4-when-a-cited-heading-is-reworded-or-moved"),
    "E-MOVES-LINE": Code(
        EXIT_REFUSED,
        (
         "A line of .tessera/moves is of no known kind, holds the wrong number of fields, or names a "
         "draft, a file or an Entry the tree does not hold."),
        "docs/user-guide/008-citing.md#4-when-a-cited-heading-is-reworded-or-moved"),
    "E-MOVES-CONFLICT": Code(
        EXIT_REFUSED,
        (
         "Two lines of .tessera/moves say different things of one section or one Entry, as a merge of two "
         "branches can leave them. Keep the right one."),
        "docs/user-guide/008-citing.md#4-when-a-cited-heading-is-reworded-or-moved"),
    "E-CONFIRM-STATE": Code(
        EXIT_REFUSED,
        (
         "In tessr fix confirm, an Address does not resolve in the working tree, or none of its citations "
         "is refused for a broken line of descent or a history the build cannot read."),
        "docs/user-guide/008-citing.md#4-when-a-cited-heading-is-reworded-or-moved"),
    "E-GIT-VERSION": Code(
        EXIT_ENVIRONMENT,
        (
         "The judgement of cited sections needs git 2.34.1 or later. A command that root runs also needs a git that checks "
         "who owns a clone, or somebody else's program could run with root's rights. Install a newer git, or run root's "
         "command as the account that owns the clone."),
        "docs/user-guide-depth/008-citing-in-depth.md#3-identity-of-cited-sections"),
    "E-FORM-ROWS": Code(
        EXIT_REFUSED,
        (
         "A File registry's file breaks its Row form: a lower-level heading after the first row, another "
         "Registry's id as a Row key, an empty key cell, or two rows with one key; or it ends inside an open "
         "block, where a mint's row would be read as no entry."),
        "docs/user-guide-depth/020-errors-by-code.md"),
    "E-MINT-NO-TABLE": Code(
        EXIT_REFUSED,
        (
         "The file a row or a name would be written into holds no table to write it in, or no aliases "
         "column for --alias. Nothing is allocated."),
        "docs/user-guide/012-names-and-glossaries.md#2-declaring-a-name"),
    "E-ENTRY-NAME": Code(
        EXIT_REFUSED,
        (
         "A bound file's name states another number than its Entry's id."),
        "docs/user-guide-depth/020-errors-by-code.md"),
    "E-ENTRY-UNREGISTERED": Code(
        EXIT_REFUSED,
        (
         "A staged tree or a commit holds a file its Registry's template numbers that no Ledger row "
         "records. Adopt it, or relink it if it is a moved Entry's file. A file that is no entry does not belong in "
         "the folder: move it out, since a number is given for good."),
        "docs/user-guide/007-a-commit-refused.md#5-the-hooks"),
    "E-HOOK-TESSR": Code(
        EXIT_REFUSED,
        (
         "A commit hook Tessera wrote found no tessr on the PATH git gave it, so the commit or the merge is not "
         "checked and is refused. Install tessr where git finds it, or, in a clone that is not to be checked, remove "
         "both hooks Tessera wrote."),
        "docs/user-guide/007-a-commit-refused.md#5-the-hooks"),
    "E-CITE-SCOPE": Code(
        EXIT_REFUSED,
        "A Citation of another repository, <scope>::<Address>, names a scope no [scopes] table of the configuration declares, or the repository declares no project.scope. Declare the scope with its url, or correct it.",
        "docs/user-guide/008-citing.md#1-where-an-id-is-a-citation"),
    "E-SCOPE-UNFETCHED": Code(
        EXIT_REFUSED,
        "A read of another repository's Address or name, <scope>::<Address>, names a declared scope whose store was never fetched, or holds no tip whose configuration this build reads. Its next: brings one: the fetch, a newer tessr, or the scope's own move to this build's schema.",
        "docs/user-guide/008-citing.md#1-where-an-id-is-a-citation"),
    "E-CITE-UNKNOWN": Code(
        EXIT_REFUSED,
        (
         "A Citation names an id the Ledger view of its Registry does not hold. Above the view, the number may "
         "have been granted in another clone since the last fetch, so fetch before anything else, and never mint "
         "to make it resolve: a mint grants the next number, never the one cited. An id written as an example "
         f"goes in a code span, a line of fixtures takes {IGNORE} <reason>, and a file of fixtures goes in "
         "citations.exclude."),
        "docs/user-guide-depth/020-errors-by-code.md#37-citations-and-links"),
    "E-CITE-SECTION": Code(
        EXIT_REFUSED,
        (
         "A Citation's Entry resolves, but its section did not resolve when the line was written and does "
         "not now."),
        "docs/user-guide-depth/020-errors-by-code.md#37-citations-and-links"),
    "E-CITE-PADDED": Code(
        EXIT_REFUSED,
        (
         "An id is written with leading zeros, as its file name pads it, so it cites nothing. Write it "
         "without them."),
        "docs/user-guide/008-citing.md#1-where-an-id-is-a-citation"),
    "E-CITE-WIDTH": Code(
        EXIT_REFUSED,
        (
         "An id is padded to another number of digits than its Registry pads to, so it may cite another "
         "numbering. tessr fix never rewrites it."),
        "docs/user-guide/008-citing.md#1-where-an-id-is-a-citation"),
    "E-CITE-PENDING": Code(
        EXIT_REFUSED,
        (
         "A Citation names an Entry whose recorded file this tree never held: it was minted on a branch "
         "that has not landed here. Merge that branch first."),
        "docs/user-guide-depth/020-errors-by-code.md#37-citations-and-links"),
    "E-CITE-PROVISIONAL": Code(
        EXIT_REFUSED,
        (
         "A staged or committed Citation names a Provisional id that has no number, or one no draft of the"
         " working tree states."),
        "docs/user-guide/003-drafts-and-agents.md"),
    "E-CHECK-LEDGER": Code(
        EXIT_ENVIRONMENT,
        (
         "A declared Registry's Ledger ref is absent from this clone and its initialisation does not decide "
         "the tree, so check cannot judge, and no read answers what needs it. Fetch the ledgers, or "
         "decide what the next: line names."),
        "docs/user-guide/007-a-commit-refused.md#1-reading-a-finding"),
    "E-CHECK-SHALLOW": Code(
        EXIT_ENVIRONMENT,
        (
         "This clone is shallow, so the identity of cited sections cannot be judged. Fetch the full "
         "history."),
        "docs/user-guide/007-a-commit-refused.md#1-reading-a-finding"),
    "E-CHECK-BUMP": Code(
        EXIT_REFUSED,
        (
         "A change of the configuration's schema version also changes a key that lands apart, the identity baseline "
         "among them, or moves from a schema no release carried with no identity baseline that reaches it. Its next: "
         "gives the order of the landings."),
        "docs/user-guide-depth/007-check-and-the-commit-hook.md#1-check-arms-verdicts-and-the-configuration-that-judges"),
    "E-CHECK-BASELINE": Code(
        EXIT_REFUSED,
        (
         "The declared identity baseline is not a first-parent commit of the default branch, does not "
         "descend from the current one, is of a schema this build judges no tree of, or does not judge cleanly."),
        "docs/user-guide-depth/007-check-and-the-commit-hook.md#1-check-arms-verdicts-and-the-configuration-that-judges"),
    "E-CHECK-RELOCATE": Code(
        EXIT_REFUSED,
        (
         "A tree relocates a Registry's storage and changes something else in the same commit. A "
         "relocation lands alone."),
        "docs/user-guide-depth/007-check-and-the-commit-hook.md#1-check-arms-verdicts-and-the-configuration-that-judges"),
    "E-CHECK-DECLARE": Code(
        EXIT_REFUSED,
        (
         "A tree adds or removes a Registry, or changes its title, names, description or prefix, together "
         "with another change of the configuration. A declaration lands alone."),
        "docs/user-guide-depth/007-check-and-the-commit-hook.md#1-check-arms-verdicts-and-the-configuration-that-judges"),
    "E-CHECK-FORM": Code(
        EXIT_REFUSED,
        (
         "A tree changes a kept Registry's Document form or Row form together with another change of the "
         "configuration. A form change lands alone."),
        "docs/user-guide-depth/007-check-and-the-commit-hook.md#1-check-arms-verdicts-and-the-configuration-that-judges"),
    "E-CHECK-CONFLICT": Code(
        EXIT_REFUSED,
        (
         "A markdown file holds an unresolved git conflict, which no one code block shows whole. Resolve the "
         "conflict. git show :2:<file> prints your side whole, and git show :3:<file> the other one; neither "
         "writes anything."),
        "docs/user-guide-depth/007-check-and-the-commit-hook.md#1-check-arms-verdicts-and-the-configuration-that-judges"),
    "E-CHECK-DEPTH": Code(
        EXIT_REFUSED,
        (
         "A markdown file holds more than 32 block quotes and list items, images, or parentheses of a link "
         "destination, inside one another. What passes that is read as plain text, not as a page shows it, so a "
         "Citation could hide there. Nest it less."),
        "docs/user-guide-depth/008-citing-in-depth.md#283-a-file-nested-very-deep"),
    "E-CHECK-BINARY": Code(
        EXIT_REFUSED,
        (
         "A markdown file holds a NUL byte in its first 8,000 bytes, so git calls it binary and its citations are "
         "not read. Save it as UTF-8 text with no NUL byte."),
        "docs/user-guide-depth/008-citing-in-depth.md#284-a-markdown-file-with-a-nul-byte"),
    "E-DEBT-STALE": Code(
        EXIT_REFUSED,
        (
         "An item of citations.debt names a file that holds no finding counted as debt: none is left, the "
         "file does not exist, or citations.exclude or citations.history matches it. Remove the item. An item "
         "names a file: one naming a folder is replaced by the path of each of its files that holds a finding."),
        "docs/user-guide/015-configuration.md#1-changing-it"),
    "E-BRIEF-TERM": Code(
        EXIT_REFUSED,
        (
         "The argument of tessr brief is neither an Address nor a name the repository's Global registry "
         "declares, or the project declares no Global registry."),
        "docs/user-guide/004-brief.md#1-what-you-can-ask-for"),
    "E-FIND-REGISTRY": Code(
        EXIT_REFUSED,
        (
         "A query of tessr find names no Registry and is no plan, or names a second Registry, a key the "
         "configuration does not declare, or a path. A query reads one declared Registry."),
        "docs/user-guide/004-brief.md#5-searching-a-registry-by-words"),
    "E-FIND-FIELD": Code(
        EXIT_REFUSED,
        (
         "A predicate of tessr find reads a name the Registry's Entry shape does not declare. A predicate "
         "reads a declared field, state or superseded-by."),
        "docs/user-guide/004-brief.md#5-searching-a-registry-by-words"),
    "E-FIND-VALUE": Code(
        EXIT_REFUSED,
        (
         "A predicate of tessr find compares with a value its name cannot hold: one outside the declared "
         "enum, no calendar date, an Address of a Registry the field's cites does not list or written with "
         "another repository's scope, or no state."),
        "docs/user-guide/004-brief.md#5-searching-a-registry-by-words"),
    "E-FIND-OP": Code(
        EXIT_REFUSED,
        (
         "A predicate of tessr find uses an operator the kind of its name does not take."),
        "docs/user-guide/004-brief.md#5-searching-a-registry-by-words"),
    "E-FIND-WHERE": Code(
        EXIT_REFUSED,
        (
         "A predicate of tessr find is none of its three forms: a name, an operator and a value; a name "
         "alone; or a name after an exclamation mark."),
        "docs/user-guide/004-brief.md#5-searching-a-registry-by-words"),
    "E-FIND-SECTION": Code(
        EXIT_REFUSED,
        (
         "A --section of tessr find names a section a closed Entry shape does not declare, or a filter of "
         "the Document form is written for a Registry whose entries are table rows."),
        "docs/user-guide/004-brief.md#5-searching-a-registry-by-words"),
    "E-FIND-PATTERN": Code(
        EXIT_REFUSED,
        (
         "A pattern of tessr find is outside its dialect, or its expanded size passes 4096."),
        "docs/user-guide/004-brief.md#5-searching-a-registry-by-words"),
    "E-FIND-RANGE": Code(
        EXIT_REFUSED,
        (
         "A range of numbers of tessr find does not parse, or --offset, --max-results or --max-bytes is "
         "outside its bounds."),
        "docs/user-guide/004-brief.md#5-searching-a-registry-by-words"),
    "E-FIND-KIND": Code(
        EXIT_REFUSED,
        (
         "A --kind of tessr find is none of entry, heading and item."),
        "docs/user-guide/004-brief.md#5-searching-a-registry-by-words"),
    "E-FIND-ORDER": Code(
        EXIT_REFUSED,
        (
         "An --order of tessr find is neither rank nor address, or asks for rank with no word to rank by."),
        "docs/user-guide/004-brief.md#5-searching-a-registry-by-words"),
    "E-FIND-QUERY": Code(
        EXIT_REFUSED,
        (
         "A query of tessr find holds words with --regex, --any with no word, an empty word, or an input "
         "of the wrong type."),
        "docs/user-guide/004-brief.md#5-searching-a-registry-by-words"),
    "E-FIND-BUDGET": Code(
        EXIT_REFUSED,
        (
         "The patterns of a query of tessr find would read more than its work budget allows: the bytes "
         "each would read, times its expanded size, pass 67108864. It is refused before any pattern is "
         "matched."),
        "docs/user-guide/004-brief.md#5-searching-a-registry-by-words"),
    "E-LSP-RENAME": Code(
        EXIT_REFUSED,
        (
         "An editor's rename names an id or a slug, or a new name that breaks the label shape or collides."),
        "docs/user-guide/005-your-editor.md#1-what-you-see"),
    "E-MCP-BOUND": Code(
        EXIT_REFUSED,
        (
         "An answer of the MCP door exceeds its byte bound even with every bounded list emptied."),
        "docs/user-guide/006-your-agent.md#4-the-mcp-door"),
    "E-MCP-CLIENT": Code(
        EXIT_REFUSED,
        (
         "The MCP client's name is not admitted by the default branch's configuration, mcp.clients."),
        "docs/user-guide/006-your-agent.md#4-the-mcp-door"),
    "E-MCP-LAUNCH": Code(
        EXIT_REFUSED,
        (
         "tessr system mcp was launched without --client, or with a client name that is not valid."),
        "docs/user-guide-depth/006-mcp-door-and-prompt-hint.md"),
    "E-MCP-CLOSED": Code(
        EXIT_REFUSED,
        (
         "The MCP door is closed in this clone. tessr system mcp open opens it."),
        "docs/user-guide/006-your-agent.md#5-cutting-an-agents-access"),
    "E-MCP-READONLY": Code(
        EXIT_REFUSED,
        (
         "A request through the MCP door names an endpoint the read-only door does not serve."),
        "docs/user-guide/003-drafts-and-agents.md#2-what-drafting-guarantees-and-what-it-does-not"),
    "E-HINT-READONLY": Code(
        EXIT_REFUSED,
        (
         "A request through the hint door names an endpoint other than the hint, the one it serves."),
        "docs/user-guide/021-engine-protocol.md#1-transport"),
    "E-MCP-RATE": Code(
        EXIT_REFUSED,
        (
         "The MCP door's calls per minute, mcp.max_calls_per_minute, would be exceeded. Wait and call "
         "again."),
        "docs/user-guide-depth/006-mcp-door-and-prompt-hint.md"),
    "E-RESET-CONFIRM": Code(
        EXIT_REFUSED,
        (
         "A reset was applied without the Registry's key typed, with another key, or with nothing to "
         "reset."),
        "docs/user-guide/018-recovery-and-leaving.md#1-what-every-red-button-asks"),
    "E-RESET-MOVED": Code(
        EXIT_REFUSED,
        (
         "The reset plan changed since it was shown, or the Ledger moved before the reset landed. Read the"
         " new plan and confirm again."),
        "docs/user-guide/018-recovery-and-leaving.md#2-reset-an-adoption-gone-wrong-or-a-ledger-with-two-histories"),
    "E-RESET-INCLUDE": Code(
        EXIT_REFUSED,
        (
         "An --include names an object that is absent or is not a Ledger commit of this Registry."),
        "docs/user-guide/018-recovery-and-leaving.md#2-reset-an-adoption-gone-wrong-or-a-ledger-with-two-histories"),
    "E-RESET-HISTORY": Code(
        EXIT_REFUSED,
        (
         "This clone saw numbers granted that no reachable Ledger history records. Fetch that history, or,"
         " if it is lost, reset with --unknown released."),
        "docs/user-guide-depth/018-reset.md"),
    "E-PURGE-CONFIRM": Code(
        EXIT_REFUSED,
        (
         "A purge was applied without the Registry's key typed, or with another key."),
        "docs/user-guide/018-recovery-and-leaving.md#3-purge-the-ledger-of-a-registry-you-no-longer-declare"),
    "E-PURGE-MOVED": Code(
        EXIT_REFUSED,
        (
         "The purge plan changed since it was shown, or a ref or the default branch moved before the purge landed. "
         "Nothing was deleted. Read the new plan and confirm again."),
        "docs/user-guide/018-recovery-and-leaving.md#3-purge-the-ledger-of-a-registry-you-no-longer-declare"),
    "E-PURGE-DECLARED": Code(
        EXIT_REFUSED,
        (
         "tessr ledger purge names a Registry the default branch still declares. Remove its declaration "
         "and land that change first."),
        "docs/user-guide/018-recovery-and-leaving.md#3-purge-the-ledger-of-a-registry-you-no-longer-declare"),
    "E-PURGE-PREFIX": Code(
        EXIT_REFUSED,
        (
         "The Ledger to purge granted numbers and records no prefix, so neither its floor nor its freed "
         "ids can be named."),
        "docs/user-guide/018-recovery-and-leaving.md#3-purge-the-ledger-of-a-registry-you-no-longer-declare"),
    "E-CITE-RELEASED": Code(
        EXIT_REFUSED,
        (
         "A Citation names a released id: the number no longer names the document it named."),
        "docs/user-guide/018-recovery-and-leaving.md#2-reset-an-adoption-gone-wrong-or-a-ledger-with-two-histories"),
    "E-RESOLVE-RELEASED": Code(
        EXIT_REFUSED,
        (
         "The id asked for was released, so it names no document."),
        "docs/user-guide/018-recovery-and-leaving.md#2-reset-an-adoption-gone-wrong-or-a-ledger-with-two-histories"),
    "E-CITE-REMOVED": Code(
        EXIT_REFUSED,
        (
         "A Citation names a removed Entry from a place its Registry's Cite-from policy does not admit. "
         "The message names the commit that removed it."),
        "docs/user-guide/013-task-lists.md#2-closing-a-task"),
    "E-RESOLVE-REMOVED": Code(
        EXIT_REFUSED,
        (
         "The Entry asked for was removed, so it resolves to no file. git show prints its last text, and "
         "tessr brief prints it too."),
        "docs/user-guide/013-task-lists.md#2-closing-a-task"),
    "E-CITE-FROM": Code(
        EXIT_REFUSED,
        (
         "A staged or committed Citation comes from a place the cited Registry's shape, cited_from, does "
         "not admit."),
        "docs/user-guide/014-entry-shapes.md#4-the-other-keys"),
    "E-LINK-TARGET": Code(
        EXIT_REFUSED,
        (
         "A relative markdown link names a path that is not tracked in the Judged tree."),
        "docs/user-guide-depth/007-check-and-the-commit-hook.md#1-check-arms-verdicts-and-the-configuration-that-judges"),
    "E-LINK-ANCHOR": Code(
        EXIT_REFUSED,
        (
         "A link's anchor names no heading or id of its target file."),
        "docs/user-guide-depth/007-check-and-the-commit-hook.md#1-check-arms-verdicts-and-the-configuration-that-judges"),
    "E-SHAPE-SECTION": Code(
        EXIT_REFUSED,
        (
         "A staged or committed Entry misses a required section, holds one twice or out of order, holds an"
         " empty one, or an undeclared heading where headings are closed."),
        "docs/user-guide/014-entry-shapes.md#1-a-shape-that-fits-what-you-have"),
    "E-SHAPE-FIELD": Code(
        EXIT_REFUSED,
        (
         "A staged or committed Entry misses a required field, holds one twice, or holds a value that does"
         " not fit its kind."),
        "docs/user-guide/014-entry-shapes.md#2-tightening-it"),
    "E-SHAPE-LINES": Code(
        EXIT_REFUSED,
        (
         "A staged or committed Entry or section is longer than its shape's max_lines."),
        "docs/user-guide/014-entry-shapes.md#4-the-other-keys"),
    "E-SHAPE-BYTES": Code(
        EXIT_REFUSED,
        (
         "A staged or committed Entry, section or table row holds more bytes than its max_bytes, or a heading's own "
         "text, up to the next heading of any level, more than its shape's section_max_bytes, a line break counted "
         "as one byte. Divide an own text with headings, which loses no text; when a title or a required line alone "
         "is longer than section_max_bytes, raise the cap."),
        "docs/user-guide/014-entry-shapes.md#4-the-other-keys"),
    "E-SHAPE-SECTIONS": Code(
        EXIT_REFUSED,
        (
         "A staged or committed Entry holds more direct child sections than its shape's max_sections."),
        "docs/user-guide/014-entry-shapes.md#4-the-other-keys"),
    "E-SHAPE-COUNT": Code(
        EXIT_REFUSED,
        (
         "A staged or committed tree holds more entries than its Registry's shape allows, "
         "shape.max_entries."),
        "docs/user-guide/014-entry-shapes.md#4-the-other-keys"),
    "E-MINT-COUNT": Code(
        EXIT_REFUSED,
        (
         "The Registry already holds as many entries as its shape allows, shape.max_entries. Nothing is "
         "allocated."),
        "docs/user-guide/014-entry-shapes.md#4-the-other-keys"),
    "E-IGNORE-CODE": Code(
        EXIT_REFUSED,
        (
         "An item of .tessera/ignore.toml names a code that cannot be ignored."),
        "docs/user-guide/007-a-commit-refused.md#3-when-the-finding-is-wrong"),
    "E-IGNORE-DUPLICATE": Code(
        EXIT_REFUSED,
        (
         "Two items of .tessera/ignore.toml name one code, path and address."),
        "docs/user-guide/007-a-commit-refused.md#3-when-the-finding-is-wrong"),
    "E-IGNORE-STALE": Code(
        EXIT_REFUSED,
        (
         "An item of .tessera/ignore.toml expects its finding more times than the tree holds it. Lower "
         "its count, or remove it."),
        "docs/user-guide/007-a-commit-refused.md#3-when-the-finding-is-wrong"),
    "E-IGNORE-UNUSED": Code(
        EXIT_REFUSED,
        (
         "A directive takes nothing out: the line it names holds no citation, name or link, or it names no line, "
         "standing last in its file. Remove it, since it would take out whatever is written there next."),
        "docs/user-guide/008-citing.md#7-taking-one-line-out"),
    "E-IGNORE-REASON": Code(
        EXIT_REFUSED,
        (
         "A directive states no reason: after its word, on its line, nothing holds a letter or a digit. Write why "
         "its line cites nothing after the directive."),
        "docs/user-guide/008-citing.md#7-taking-one-line-out"),
    "E-EXPLAIN-UNKNOWN": Code(
        EXIT_REFUSED,
        (
         "tessr explain defines no word or code by that name, or no case or question at that address. "
         "tessr explain alone lists every word and code it defines, then every case."),
        "docs/user-guide/020-errors.md#3-the-families-and-where-each-is-at-work"),

    "E-CITE-NAME-NUMBER": Code(
        EXIT_REFUSED,
        "A number of the Global registry is written outside markdown code, where a person reads a name by its name. Write the name in its place, or cite the entry of another Registry that succeeded it.",
        "docs/user-guide/012-names-and-glossaries.md#1-declaring-a-glossary"),
    "E-HISTORY-NUMBER": Code(
        EXIT_REFUSED,
        "The first adoption's history read finds a number stated by one document, deleted, then stated by another, so the number would name two documents.",
        "docs/user-guide-depth/020-errors-by-code.md"),
    "E-HISTORY-REUSED": Code(
        EXIT_REFUSED,
        "A number declared reused names no deletion of its earlier document: the reused table's commit deletes no file stating it, or setup declare's --reused names a number the history read gives to one document.",
        "docs/user-guide-depth/020-errors-by-code.md"),
    "E-CONVERGE-START": Code(
        EXIT_REFUSED,
        "The default branch's configuration declares an older horizon than a Ledger records, or none beside one.",
        "docs/user-guide/018-recovery-and-leaving.md#5-the-horizon"),
    "E-CHECK-START": Code(
        EXIT_REFUSED,
        "A judged tree moves the horizon back or removes it, or names a horizon its history cannot hold: no first-parent commit of the default branch, beyond the identity baseline or a record no Ledger holds, or moved with another change.",
        "docs/user-guide/018-recovery-and-leaving.md#5-the-horizon"),
    "E-HORIZON-REMOVED": Code(
        EXIT_REFUSED,
        "A move of the horizon passes the removal of a document whose number no row of the Ledger and no line of registries.<key>.reused holds, so nothing would show any more that the number was given.",
        "docs/user-guide/018-recovery-and-leaving.md#5-the-horizon"),
    "E-HORIZON-MIXED": Code(
        EXIT_REFUSED,
        "tessr setup horizon was run while the working tree's configuration also changes something else; a move of the horizon lands alone.",
        "docs/user-guide/018-recovery-and-leaving.md#5-the-horizon"),
    "E-CLEAR-CONFIRM": Code(
        EXIT_REFUSED,
        "tessr setup clear was applied without the project's name typed, with another name, or without the plan's digest.",
        "docs/user-guide/018-recovery-and-leaving.md#6-leaving-tessera"),
    "E-CLEAR-MOVED": Code(
        EXIT_REFUSED,
        "tessr setup clear was applied with a digest other than the plan computed again now, or a ref or the default branch moved before the clear landed. Nothing was deleted. Read the new plan and confirm again.",
        "docs/user-guide/018-recovery-and-leaving.md#6-leaving-tessera"),
    "E-KB-POLICY": Code(
        EXIT_REFUSED,
        "The view policy file, or the view it names, is not one tessr kb export writes: a key, a string or a policy it cannot read. Correct the view as the message says.",
        "docs/user-guide-depth/020-errors-by-code.md#312-the-knowledge-base"),
    "E-KB-TREE": Code(
        EXIT_REFUSED,
        "A knowledge base file is exported at a commit, and the tree named is none. Export the default branch, HEAD or a commit.",
        "docs/user-guide-depth/020-errors-by-code.md#312-the-knowledge-base"),
    "E-KB-CHECK": Code(
        EXIT_REFUSED,
        "tessr check refuses the commit exported, so no file is written. Run the check it names and fix what it finds.",
        "docs/user-guide-depth/020-errors-by-code.md#312-the-knowledge-base"),
    "E-KB-IDENTITY": Code(
        EXIT_REFUSED,
        "The repository has no fingerprint, so its knowledge base file could not name it. Create it with tessr system identity.",
        "docs/user-guide-depth/020-errors-by-code.md#312-the-knowledge-base"),
    "E-KB-SCOPE": Code(
        EXIT_REFUSED,
        "A scope the view keeps open was never fetched, so its citations could never bind. Fetch it, or take it out of the view's open list.",
        "docs/user-guide-depth/020-errors-by-code.md#312-the-knowledge-base"),
    "E-KB-DANGLING": Code(
        EXIT_REFUSED,
        "Citations leave a view whose policy is block, so no file is written. Each is listed: include their targets, or choose another policy.",
        "docs/user-guide-depth/020-errors-by-code.md#312-the-knowledge-base"),
    "E-KB-RESIDUE": Code(
        EXIT_REFUSED,
        "Something the view withholds stands in the file's text or fields where no Citation is cut, so no file is written. Each place is listed under what to do about it; next: gives the first one's way out.",
        "docs/user-guide-depth/020-errors-by-code.md#312-the-knowledge-base"),
    "E-KB-CONFIRM": Code(
        EXIT_REFUSED,
        "The question asked before a view's file is written got no yes, so no file is written. Read the lines that hold what it names, then export again.",
        "docs/user-guide-depth/020-errors-by-code.md#312-the-knowledge-base"),
    "E-KB-MEMBER": Code(
        EXIT_REFUSED,
        "The file is not a whole knowledge base file: it cannot be read, is no zip archive, holds other bytes or members than its five in order, a member past the load bound, or a member whose size or SHA-256 differs from its manifest's. Name the file tessr kb export wrote.",
        "docs/user-guide-depth/020-errors-by-code.md#312-the-knowledge-base"),
    "E-KB-FORMAT": Code(
        EXIT_REFUSED,
        "The knowledge base file is of a format this build does not read. Read it with a tessr that reads it, or export it again.",
        "docs/user-guide-depth/020-errors-by-code.md#312-the-knowledge-base"),
    "E-KB-REQUIRES": Code(
        EXIT_REFUSED,
        "The knowledge base file requires a feature this build does not implement, so it would misread the file. Read it with a tessr that implements it.",
        "docs/user-guide-depth/020-errors-by-code.md#312-the-knowledge-base"),
    "E-KB-EXPECT": Code(
        EXIT_REFUSED,
        "The knowledge base file's SHA-256 is not the digest --expect pinned. Download the file again, or pin the digest its publisher printed.",
        "docs/user-guide-depth/020-errors-by-code.md#312-the-knowledge-base"),
    "E-KB-SIGNATURE": Code(
        EXIT_REFUSED,
        "No key the trust file pins verifies the part's signature: it has none, a key no team pins signed it, or the key's scopes leave out the part's scope. A file of the knowledge folder is read unsigned only when the trust file marks it trusted.",
        "docs/user-guide-depth/020-errors-by-code.md#312-the-knowledge-base"),
    "E-KB-TRUST": Code(
        EXIT_REFUSED,
        "The trust file holds a key its schema does not declare, a team with no key, a key that is not Ed25519, or a value it does not accept, so nothing is served. Correct the line it names.",
        "docs/user-guide-depth/020-errors-by-code.md#312-the-knowledge-base"),
    "E-KB-STALE": Code(
        EXIT_REFUSED,
        "The part's commit is older than the trust file's not_before date, so it is left out. Download a newer file of that part.",
        "docs/user-guide-depth/020-errors-by-code.md#312-the-knowledge-base"),
    "E-KB-READONLY": Code(
        EXIT_REFUSED,
        "This engine serves an imported knowledge base, which is read-only, and no repository is here. Run the command in a clone of the part's repository.",
        "docs/user-guide-depth/020-errors-by-code.md#312-the-knowledge-base"),
    "E-KB-EMPTY": Code(
        EXIT_REFUSED,
        "The knowledge folder serves no knowledge base file: it holds none, or the import refused each one, with the code named beside it. Verify a refused file with tessr kb verify, or place a file and its signature in the folder.",
        "docs/user-guide-depth/020-errors-by-code.md#312-the-knowledge-base"),
    "E-KB-ABSENT": Code(
        EXIT_REFUSED,
        "What was asked is not in this knowledge base: its repository never allocated or declared it, or this file's view does not show it. An address or a name is looked up with hint, find or list; a registry is named among those the file shows.",
        "docs/user-guide-depth/020-errors-by-code.md#312-the-knowledge-base"),
    "E-KB-IN-CLONE": Code(
        EXIT_REFUSED,
        "A file was imported into a clone's engine, which serves the clone's own tree, or tessr kb merge named no folder inside a clone. Name the knowledge folder: tessr kb import <file> --kb <folder>, a door started with --kb <folder>, or tessr kb merge <folder>.",
        "docs/user-guide-depth/020-errors-by-code.md#312-the-knowledge-base"),
    "E-KB-MERGE": Code(
        EXIT_REFUSED,
        "Files of the knowledge folder cannot be served together: two parts of one scope or of one identity not declared same_repository, a scope a citation writes naming another part, or a rename naming no part. Rename a part in the trust file.",
        "docs/user-guide-depth/020-errors-by-code.md#312-the-knowledge-base"),
    "E-KB-AMBIGUOUS": Code(
        EXIT_REFUSED,
        "Several parts of the merged knowledge base declare the bare argument: its prefix, its registry key or its name. Ask again with one of the scoped candidates the refusal names.",
        "docs/user-guide-depth/020-errors-by-code.md#312-the-knowledge-base"),
    "E-KB-NO-PART": Code(
        EXIT_REFUSED,
        "No part of the knowledge base has the scope the argument names. Name a part by one of the scopes the refusal lists.",
        "docs/user-guide-depth/020-errors-by-code.md#312-the-knowledge-base"),
}


@dataclass(frozen=True)
class Rewrite:
    """One rewrite of a finding's text that its `next:` names: on line `line` of `path`, the characters
    `start` to `end` of the decoded line, which read `old`, become `new`. `follows`, the paths of the judged tree
    whose change the rewrite follows: a commit of the rewritten line without that change commits a Citation its own
    tree cannot resolve, so the `next:` of an act that writes the rewrite stages each of them the index does not hold
    yet."""

    path: str
    line: int
    start: int
    end: int
    old: str
    new: str
    follows: tuple[str, ...] = ()

    def to_json(self) -> dict[str, Any]:
        return {"path": self.path, "line": self.line, "column": self.start + 1, "old": self.old, "new": self.new}


NOWHERE = ""
"""`Diagnostic.path` of a defect located in no file of the judged tree."""
CLONE: contextvars.ContextVar[str | None] = contextvars.ContextVar("tessr_clone_from_folder", default=None)
"""The clone's path from the folder a request's door started in, when that folder lies above the clone (ADR-37.2.3):
set by the engine for the request it serves, so that every path an answer writes is written from that folder. None
in the clone, and outside the engine."""


def from_folder(path: str) -> str:
    """`path`, a path of the clone from its root, written from the folder of the request served (`CLONE`)."""
    clone = CLONE.get()
    return path if clone is None else f"{clone}/{path}"


@dataclass(frozen=True)
class AfterFetch:
    """A finding's texts in both forms (ADR-26.2.8): `built_message`, `built_found` and `built_next`, as written with
    the ledgers as last fetched; `message`, `found` and `next`, as `check --fetched` writes them."""

    built_message: str
    built_next: str
    message: str
    next: str
    built_found: str
    found: str


@dataclass(frozen=True)
class Diagnostic:
    """One defect. `rule` orders validation output and is not part of the wire shape; `suggestions`, a resolution
    refusal's nearest addresses, is on the wire only when there are any. `rewrites`, the rewrites of its
    text its `next:` names, or of an `E-CITE-FROM` in the working tree the identity judge's one certain rewrite of its
    Address (ADR-8.2), is on the wire of `tessr fix` only. `path`, the repository path the defect is
    located in, is held beside `location` and never cut from it, since a path may hold `:` or `#` (ADR-8.2): `check
    --changed` asks the base about a finding by it. `NOWHERE` states a defect located in no file of the judged tree (a
    ref, a configuration key), and None states no path: a refusal of a verb, a defect read back from the wire, which
    never carries it, or a finding whose producer did not say. `--changed` always keeps both, so a producer that omits
    its path over-reports instead of dropping a finding."""

    code: str
    location: str
    message: str
    expected: str
    found: str
    next: str
    rule: str = ""
    suggestions: tuple[dict[str, Any], ...] = ()
    rewrites: tuple[Rewrite, ...] = ()
    choice: bool = False
    """Whether its one rewrite is one answer of a choice its `next:` offers beside a decision no rewrite takes, an
    exclusion (ADR-7.2): listed in `fix_plan.rewrites`, never planned by `tessr fix`."""
    path: str | None = None
    then: tuple["Diagnostic", ...] = ()
    """The verdicts after this one in C4's order, at its Citation, shown when an ignore entry accepts this one
    (`ignore.apply`, ADR-8.2): an entry accepts one verdict, not the Citation. Never on the wire."""
    after_fetch: "AfterFetch | None" = field(default=None, compare=False)
    """The message and `next:` `check --fetched` writes for this finding, when they depend on whether the ledgers were
    just fetched (ADR-26.2.8): what a lazy fetch that moves nothing answers in place of a second judgement
    (`as_fetched`). Never on the wire."""
    after: str = ""
    """A line printed after its `next:` line, on the wire as `after` when it holds one: the `history:` line that
    follows a history read's last `E-HISTORY-NUMBER` (ADR-5.2)."""
    wrapped: tuple["Diagnostic", ...] = ()
    """The findings this stop wraps, in its order, when its `found` is their join (ADR-26.2.25.2): an
    `E-CHECK-LEDGER` whose initialisation convergence would refuse. The debt record carries them as data, never
    parsed back out of `found`. Never on the wire of the stop itself."""
    exit: int | None = field(default=None, compare=False)
    """The exit code this finding gives when it is not its code's (`CATALOG`): `E-CHECK-START` gives 2 when the
    records of the horizon are not one chain (ADR-6.2), 1 otherwise. Never on the wire."""
    about: tuple[Any, ...] = field(default=(), compare=False)
    """What this finding is about when its code and its location alone do not say it (`subject`). Never on the wire."""
    hides: str = field(default="", compare=False)
    """The code of the finding this one hides at its place: the name or the file waits for its number too, which is said
    once this refusal goes (ADR-8.2). Never on the wire."""
    earlier: bool = field(default=False, compare=False)
    """Whether it rests on what an earlier fetch of the ledgers answered, which a fetch of the run's own may change
    (ADR-26.2.8). Never on the wire."""
    excess: int = field(default=0, compare=False)
    """How far a finding that counts is from what is expected, the greater the worse; 0 for one that counts nothing.
    Never on the wire."""

    def __post_init__(self) -> None:
        """No command of its `next:` holds a name that a line cannot show (`worded`), whichever door gives it."""
        if not self.next.isprintable():
            object.__setattr__(self, "next", worded(self.next))

    @property
    def subject(self) -> tuple[Any, ...]:
        """What makes a finding of the base and one of the judged tree the same, never its words (ADR-8.2): `about` where
        its producer states it; else its place, with its code, or for a Citation or a link, which has one verdict, the
        family of its codes."""
        family = next((family for family in ("E-CITE-", "E-LINK-") if self.code.startswith(family)), self.code)
        return self.about or (family, self.location)

    @property
    def exit_code(self) -> int:
        return self.exit if self.exit is not None else CATALOG[self.code].exit

    def as_fetched(self) -> "Diagnostic":
        """This finding as `check --fetched` gives it (ADR-26.2.8): its message, `found` and `next:` in their after-fetch form
        (`after_fetch`) wherever they still read as their producer wrote them; a text a later step rewrote (an
        in-flight route, an ignore entry's `next:`) is that step's, which runs alike after a fetch, and is kept; and
        each verdict of `then` the same way."""
        then = tuple(found.as_fetched() for found in self.then)
        form = self.after_fetch
        if form is None:
            return replace(self, then=then) if then != self.then else self
        return replace(self, message=form.message if self.message == form.built_message else self.message,
                       found=form.found if self.found == form.built_found else self.found,
                       next=form.next if self.next == worded(form.built_next) else self.next, then=then, after_fetch=None)

    def to_json(self) -> dict[str, Any]:
        """The wire shape; a location in a file of the judged tree, which starts with its `path`, written from the
        folder of the request served (`from_folder`)."""
        located = bool(self.path) and self.location.startswith(self.path)
        out: dict[str, Any] = {
            "code": self.code,
            "location": from_folder(self.location) if located else self.location,
            "message": self.message,
            "expected": self.expected,
            "found": self.found,
            "next": self.next,
        }
        if self.suggestions:
            out["suggestions"] = [dict(item) for item in self.suggestions]
        if self.after:
            out["after"] = self.after
        return out

    @staticmethod
    def from_json(data: dict[str, Any]) -> "Diagnostic":
        return Diagnostic(
            code=data["code"],
            location=data["location"],
            message=data["message"],
            expected=data["expected"],
            found=data["found"],
            next=data["next"],
            suggestions=tuple(data.get("suggestions", ())),
            after=data.get("after", ""),
        )

    def render(self, command: str | None = None) -> str:
        """The one message shape; every suggestion is printed alone on a `did you mean:` line of its own
        (ADR-26.2.24.8), a suggested command first; any other suggestion is printed as `command` then its address, one
        operand (the address alone without a command), and nothing after it, so the item pasted at a prompt runs; the
        line under it (`_named`) holds its title, and `(retired)` for a retired
        number (`(removed)`, `(released)` for those states, ADR-26.2.24.2), `(retired; superseded by <last>)`
        when the ledger names its successor, `<last>` the chain's last hop. The first line is one
        line ending in one period, whatever each part quotes: a `found` of several lines, as git's own words often are, is
        folded by `one_line`, each character that a terminal obeys is written as its escape (`visible`), and no period is
        added after one that already ends in one."""
        found = visible(one_line(self.found))
        end = "" if found.endswith(".") else "."
        lines = [f"tessr: error[{self.code}]: {visible(self.location)}: {visible(self.message)}; "
                 f"expected {visible(self.expected)}, found {found}{end}"]
        commands = [item for item in self.suggestions if item["why"] == COMMAND_SUGGESTION]
        lines += [f"  did you mean: {visible(worded(item['address']))}" for item in commands]
        for item in self.suggestions:
            if item["why"] != COMMAND_SUGGESTION:
                shown = item.get("name") or item["address"]
                lines.append(f"  did you mean: {command} {operand(shown)}" if command and plain(shown) and _ESCAPE.search(shown) is None
                             else f"  did you mean: {visible(shown)}")
                named = visible(_named(item))
                if named:
                    lines.append(" " * SUGGESTION_INDENT + named)
        lines.append(f"  next: {self.next}")
        if self.after:
            lines.append(visible(self.after))
        return "\n".join(lines)


def one_line(text: str, between: str = " | ") -> str:
    """`text` on one line: as it is when it holds no line break; else each of its lines stripped, the blank ones left
    out, the rest joined by `between`, ` | ` as git's words are (UGD-20.1). A line ends at a line feed or a carriage
    return, as git's do; a run of blanks inside a line is kept as written."""
    lines = text.replace("\r", "\n").split("\n")
    return text if len(lines) == 1 else between.join(line.strip() for line in lines if line.strip())


_SHELL_SPECIAL = re.compile(r"[\s|&;<>()$`\\\"'*?\[\]{}!]|^[#~=]|=.*~|^$")
"""What a POSIX shell reads as more than one literal word: a blank, an operator, a quote, an expansion, a glob, a brace,
bash's history `!`, a word-initial `#` (a comment), `~` (the home directory, after a `=` too) or `=` (a program's path, for
zsh), and the empty word."""
_DOUBLE_QUOTED_SPECIAL = re.compile(r'["$`\\!]')
"""What stays special between double quotes: the quote itself, an expansion, the escape and bash's history `!`."""


def operand(word: str) -> str:
    """One operand of a command a message suggests, written so that a shell reads it back as `word` and a
    pasted suggestion runs as written: as it is when no character of it is special to the shell, else `quoted`."""
    word = as_written(word)
    return word if _SHELL_SPECIAL.search(word) is None else quoted(word)


def file_operand(path: str) -> str:
    """The file or the folder `path`, from the root, as an operand that no command reads as an option, in a line whose options
    others add after it: `tessr` reads `./-x.md` as that file. Any other line is `command`'s."""
    path = as_written(path)
    return operand(f"./{path}" if path.startswith("-") else path)


class Blank(str):
    """An operand of a `command` as it is printed: a placeholder that the reader fills in, or words already quoted."""


def command(verb: str, operands: Iterable[str], *options: str) -> str:
    """`verb` run on `operands`, then `options`; the options first and the operands after `--` where one starts with
    `-`, which `tessr`, `git mv` or `mv` else reads as an option."""
    named = [as_written(word) for word in operands]
    words = [word if isinstance(word, Blank) else operand(word) for word in named]
    dashed = any((word.lstrip("\"'") if isinstance(word, Blank) else word).startswith("-") for word in named)
    return " ".join([verb, *options, "--", *words] if dashed else [verb, *words, *options])


def flagged(flag: str, value: str, write: Callable[[str], str] = operand) -> str:
    """`flag` with `value`, as `write` quotes it: joined by `=` where the value starts with `-`, which `tessr` else reads
    as an option of its own."""
    return f"{flag}{'=' if as_written(value).startswith('-') else ' '}{write(value)}"


def adoption(*operands: str) -> str:
    """The plan of the adoption of `operands`, which every line names in place of the adoption (ADR-26.2.24.7)."""
    return command("tessr adopt", operands, "--plan")


def renaming(tracked: bool, files: Iterable[str]) -> str:
    """The command that renames `files`, the new name or the folder last: `git mv` for files the index holds
    (`tracked`), which refuses a taken name by itself, else `mv -n`, which replaces no file (ADR-26.2.24.2)."""
    return command("git mv" if tracked else "mv -n", files)


def declaration(folder: str, *options: str) -> str:
    """`tessr setup declare` for `folder`, with `options`, each written as the line prints it."""
    return command("tessr setup declare", [folder], *options)


def quoted(word: str) -> str:
    """`word` quoted as one operand of a suggested command, whatever it holds: between double quotes, the form a
    declared name takes in a suggestion, unless a character of it stays special there, else in the single-quoted form
    of `shlex.quote`. A line that holds one with a character a line cannot show is words (`worded`)."""
    word = as_written(word)
    return f'"{word}"' if _DOUBLE_QUOTED_SPECIAL.search(word) is None else shlex.quote(word)


def is_utf8(name: str) -> bool:
    """Whether `name`, as Python reads a path or an argument, holds no byte that is no UTF-8: a lone surrogate."""
    return re.search("[\ud800-\udfff]", name) is None


_UNSEEN = frozenset({"Cc", "Cf", "Cs", "Zl", "Zp"})
"""The categories of the characters that no line of Tessera's holds (ADR-26.2.24.14): a control or a format
character, a separator of lines or paragraphs, and a byte that is no UTF-8, as Python holds it."""
_ESCAPE = re.compile(r"\\(?:[nrt]|x[0-9a-f]{2}|u[0-9a-f]{4}|U[0-9a-f]{8})")
"""An escape that `visible` writes: a command that holds one names another thing than the value."""
UNTYPED = "rename what is written above with an escape, then run the command again"
"""The whole `next:` whose command would hold a name that a line cannot show."""


def _seen(text: str) -> bool:
    """Whether a line shows each character of `text`."""
    return text.isprintable() or not any(unicodedata.category(char) in _UNSEEN for char in text)


def _seen_in_lines(text: str) -> bool:
    """`_seen` of each line of `text`, its tabs and its ends of line, LF or CR LF, aside."""
    return _seen(text.replace("\r\n", "\n").removesuffix("\r").replace("\n", "").replace("\t", ""))


@deal.ensure(lambda text, lines=False, *, result: _seen_in_lines(result) if lines else _seen(result),
             message="a line holds no character that a terminal obeys")
def visible(text: str, lines: bool = False) -> str:
    """`text`, a value that somebody else wrote, a path, a name or git's words, as a line of Tessera's holds it: each character
    of `_UNSEEN` as its escape. `lines`: a text whose own lines and tabs are kept, such as a diff or the fields of an act."""
    if text.isprintable():
        return text
    if lines:
        return "\n".join(_columns(line[:-1]) + "\r" if line.endswith("\r") else _columns(line) for line in text.split("\n"))
    return "".join(char.encode("unicode_escape").decode("ascii") if unicodedata.category(char) in _UNSEEN else char
                   for char in text)


def json_escaped(text: str) -> str:
    """`text`, JSON as `json.dumps` wrote it: each character of `_UNSEEN`, which a string of it alone can hold, in JSON's own
    escape, so that it parses to the same value and no terminal obeys it."""
    if text.isprintable():
        return text
    return text.translate({ord(char): json.dumps(char)[1:-1] for char in set(text)
                           if char != "\n" and unicodedata.category(char) in _UNSEEN})


def _columns(line: str) -> str:
    return "\t".join(map(visible, line.split("\t")))


def worded(line: str) -> str:
    """`line`, what a `next:` gives to be typed: as it is, or words where it holds a character that a line cannot show, since
    the escape of a name names no file."""
    return line if visible(line) == line else UNTYPED


class _Shown(str):
    """A value as a line shows it, with the value itself, which a command that names it needs (`operand`)."""

    of: str


def plain(text: str) -> bool:
    """Whether a line shows `text` as it is."""
    return not isinstance(text, _Shown) and visible(text) == text


def as_written(text: str) -> str:
    """The value itself of a `text` that `shown_answer` may have changed."""
    return text.of if isinstance(text, _Shown) else text


_TYPED = frozenset({"next", "apply", "command"})
"""The fields of an answer that hold what is to be typed."""
_OF_LINES = frozenset({"diff", "draft", "text", "bytes", "asks", "questions", "prompt", "before"})
"""The fields of an answer that hold a text of several lines, each name in it made `visible` where the engine builds it: a
diff, the configuration that `init` drafts, a passage of a document, the file that a mint would write, the questions of a
plan, a question with the files it lists under it, and the lines before one."""
_OF_COLUMNS = frozenset({"line", "lines", "moves", "drafted"})
"""The fields that hold lines of the Moves file, each one line whose own fields tabs part."""
_DOCUMENT = ("text", "table_header")
"""The fields of a brief's node that hold the text of its document."""


def shown_answer(answer: Any, field: str = "") -> Any:
    """An answer of the engine as its text is made of it: each string `visible`, on one line in every field but those of
    `_OF_LINES`, and what is to be typed `worded`, before anything escapes a name in it. The text of a document that a brief
    shows is as it is written, and the JSON form prints the answer itself."""
    if isinstance(answer, str):
        if answer.isprintable() or isinstance(answer, _Shown):
            return answer
        if field in _TYPED:
            return worded(answer)
        text = one_line(answer) if field == "found" else answer  # the words of git, as `render` joins them
        seen = _columns(text) if field in _OF_COLUMNS else visible(text, field in _OF_LINES)
        if seen == answer:
            return answer
        shown = _Shown(seen)
        shown.of = answer
        return shown
    if isinstance(answer, dict):
        shown_fields = {shown_answer(key, "key") if isinstance(key, str) else key: shown_answer(value, key)
                        for key, value in answer.items()}
        if field == "node":
            shown_fields.update((key, answer[key]) for key in _DOCUMENT if key in answer)
        return shown_fields
    if type(answer) in (list, tuple):
        return type(answer)(shown_answer(item, field) for item in answer)
    return answer


TITLE_LENGTH = 80
"""The most code points of a title that a `next:` repeats: read in haste, a long one is an order."""
_IGNORABLE = re.compile("[\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180f\u3164\ufe00-\ufe0f\uffa0\U000e0100-\U000e01ef]")
"""The letters and the marks that Unicode calls default-ignorable, blank or unseen: Python does not give that property."""
_MARKS = 3
"""The most marks that one letter bears in a text that a `next:` repeats."""


def _repeated(text: str) -> bool:
    """Whether the words of a `next:` may repeat `text`, which a stranger may have written (ADR-26.2.24.14): what it
    holds is listed, since nobody lists every character that looks like a quote, a colon or a space."""
    if any(run in text for run in ("''", "&&", ": ")) or text.endswith(":") or _IGNORABLE.search(text):
        return False
    marks = _MARKS
    for char in text:
        kind = unicodedata.category(char)
        if kind[0] == "M":
            marks += 1
            if marks > _MARKS:
                return False
        elif kind in ("Lu", "Ll", "Lt", "Lo") or char in "\u3005\u30fc":
            marks = 0
        elif kind == "Nd" or char in " ,.?'-_/()&:":
            marks = _MARKS
        else:
            return False
    return True


_NO_WORD = re.compile(r"[ ,?'()&]|(?<!\A[A-Za-z]):|:(?!/)")
"""What no single word holds: a plain text with one of these is bounded by its quotes, or its reader takes it for ours. The
colon of a drive, at the start of a path of Windows, is of its word."""


def in_next(text: str, otherwise: str, quotes: bool = False) -> str:
    """`text`, a value that data gives, in the words of a `next:`, of a notice or of a door's instructions, beside their
    commands: as it is where it is one word, else between double quotes, or always so with `quotes`; `otherwise` where it
    is not plain."""
    text = as_written(text)
    return pattern_in_next(text, [text], otherwise, quotes)


def pattern_in_next(shown: str, literals: list[str], otherwise: str, quotes: bool = False) -> str:
    """`in_next` of `shown`, made from a template or a syntax of the configuration, whose braces are ours, which is plain where
    each of its `literals` is."""
    if not all(map(_repeated, literals)):
        return otherwise
    return f'"{shown}"' if quotes or any(map(_NO_WORD.search, literals)) else shown


def file_in_next(path: str, quotes: bool = False) -> str:
    return in_next(path, "the file named above", quotes)


def place_in_next(place: str) -> str:
    """A place in a file: the file as `file_in_next` writes it, then the line and the column, which are ours."""
    path, at = re.fullmatch(r"(.*?)((?::\d+)*)", place, re.DOTALL).groups()
    said = file_in_next(path)
    return said + at if path in said else said


def label_in_next(field: str) -> str:
    """The label of a declared field, copied into the document as it stands: its own marks bound it as quotes would."""
    return f"**{field}:**" if _repeated(field) else "the field named above"


def toml_in_next(text: str, otherwise: str) -> str:
    """A string of a TOML file, whole, its quotes included: `<otherwise>` in them where `text` is not plain."""
    return in_next(text, f'"<{otherwise}>"', quotes=True)


NAMED_CLONE = "which its answers name as clone"
"""What stands for the folder of a clone, from the one above it, that is not plain: an outer repository names the folder of
its submodule."""


def key_in_next(key: str) -> str:
    """A key of a TOML file, inside the name of a table or of a key."""
    return in_next(key, "<the key named above>")


def files_in_next(paths: Iterable[str]) -> str:
    return listed_in_next(paths, "file")


def listed_in_next(names: Iterable[str], what: str) -> str:
    """`names`, each a `what`, in the words of a `next:`: each as `in_next` writes it, or one word for all of them where one
    is not plain."""
    named = [in_next(name, "") for name in names]
    return ", ".join(named) if all(named) else f"the {what}{'' if len(named) == 1 else 's'} named above"


def unrepeated(text: str, words: str) -> str:
    """What `found` adds, after `words`, of a `text` that the `next:` cannot repeat (`in_next`): nothing where it can."""
    return "" if in_next(text, "") else f"{words} {visible(text)}"


def branch_in_next(branch: str, quotes: bool = False) -> str:
    return in_next(branch, "the branch named above", quotes)


def name_in_next(name: str) -> str:
    """A declared name in the words of a `next:`, always between double quotes."""
    return in_next(name, "the name above", quotes=True)


def title_in_next(title: str, otherwise: str) -> str:
    """`in_next` of a title, which always stands between double quotes and has a length to keep."""
    return in_next(title, otherwise, quotes=True) if len(as_written(title)) <= TITLE_LENGTH else otherwise


def literal(text: str) -> str:
    """`text` between double quotes, as a message quotes a value it read and does not vouch for: a line of
    a file, a character, a path component. A backslash and a double quote are written after a backslash, and every
    character that a line cannot show as its escape (`visible`), so the value never breaks the message's line."""
    return '"' + visible(as_written(text).replace("\\", "\\\\").replace('"', '\\"')) + '"'


def sent(value: object) -> str:
    """A value a request or a command line gave, as a refusal's `found` writes it: a string between double
    quotes (`literal`), any other value as JSON writes it, `null`, `true`, a number, a list."""
    return literal(value) if isinstance(value, str) else json.dumps(value)


def rendered(errors: dict[str, Any] | list[dict[str, Any]], command: str | None = None) -> str:
    """The wire's errors, one error or a list, rendered in the one message shape, one after another."""
    return "\n".join(Diagnostic.from_json(error).render(command)
                     for error in (errors if isinstance(errors, list) else [errors]))


ENGINE_S_OWN = frozenset({"E-ENGINE-UNREACHABLE", "E-ENGINE-VERSION", "E-ENGINE-LOST", "E-ENGINE-STOP",
                          "E-CLIENT-STALE"})
"""The codes whose whole text a client writes of its engine: no word of git's, and no value of a variable."""
WITHHELD = "what the answer alone says"


def recorded(errors: dict[str, Any] | list[dict[str, Any]]) -> str:
    """The wire's errors as a log keeps them (ADR-3.2.2, *Secrets*): what a refusal found can quote git, an exception
    or a setting, so of any code but `ENGINE_S_OWN` neither it nor a suggestion is written; nor is the `next` of `E-GIT`,
    which names what git's configuration names."""
    shown = [Diagnostic.from_json(error) for error in (errors if isinstance(errors, list) else [errors])]
    return "\n".join(_untold(found).render() for found in shown)


def _untold(found: Diagnostic) -> Diagnostic:
    if found.code in ENGINE_S_OWN:
        return found
    return replace(found, found=WITHHELD, suggestions=(), after="", next=WITHHELD if found.code == "E-GIT" else found.next)


RETIRED_SUGGESTION = "; retired"
COMMAND_SUGGESTION = "command"
"""The `why` of a suggestion that is a command (ADR-26.2.24.2): its `address` is the whole command, printed on a line
of its own."""
STATE_SUGGESTIONS = {"retired": RETIRED_SUGGESTION, "removed": "; removed", "released": "; released"}
"""What a suggestion's `why` ends with when its Entry is retired, removed or released, by state: the suggestion then
names that state (ADR-26.2.24.2)."""


SUGGESTION_INDENT = len("  did you mean: ")
"""How far the line under a `did you mean:` item is indented (ADR-26.2.24.8): the label's width, so that what the
command names stands under the command."""


def _named(item: dict[str, Any]) -> str:
    """What the command of a `did you mean:` item names, the text of the line under it (ADR-26.2.24.8): its title in
    double quotes, then its state in parentheses when it is retired, removed or released; a global entry, suggested
    by its name alone and never its number (ADR-23.2.10), has no title, so its state alone; empty with neither. It
    stands on a line of its own because a title is a document's text: on the command's line a shell would read it,
    whatever quotes it, as zsh at a prompt reads the words after a `#`. Alone there, a double quote in it ends nothing, so
    none is escaped."""
    said = [f'"{item["title"]}"'] if item["title"] is not None and item.get("name") is None else []
    if item.get("superseded_by"):
        last = item["superseded_by"][-1]
        said.append(f"(retired; superseded by {last.get('name') or last['address']})")
    else:
        marked = next((state for state, why in STATE_SUGGESTIONS.items() if item["why"].endswith(why)), None)
        said += [f"({marked})"] if marked is not None else []
    return " ".join(said)


class TesseraError(Exception):
    """A refusal carrying one diagnostic, or a list for validation; `extra`, what the answer holds beside `error`
    (a history read's report under `history`, ADR-5.2); `listing`, the lines a refusal that lists what it refuses
    prints after its message, whose `--json` answer holds that list in `extra` (ADR-30.2.5)."""

    def __init__(self, diagnostics: Diagnostic | list[Diagnostic], extra: dict[str, Any] | None = None,
                 listing: str = ""):
        self.is_list = isinstance(diagnostics, list)
        self.diagnostics = diagnostics if isinstance(diagnostics, list) else [diagnostics]
        self.extra = extra or {}
        self.listing = listing
        super().__init__("\n".join(diag.render() for diag in self.diagnostics))

    @property
    def exit_code(self) -> int:
        return max(diag.exit_code for diag in self.diagnostics)

    def to_json(self) -> dict | list:
        if self.is_list:
            return [diag.to_json() for diag in self.diagnostics]
        return self.diagnostics[0].to_json()


def fail(code: str, location: str, message: str, expected: str, found: str, next_action: str,
         path: str | None = None) -> TesseraError:
    """A refusal of one defect; `path`, as `Diagnostic.path`, when it is located in a file of the judged tree."""
    return TesseraError(Diagnostic(code, location, message, expected, found, next_action, path=path))


def cause_of(exc: BaseException, root: Path) -> str:
    """Why something could not be read, on one line, for a notice that says so in the place of the refusal: a file, by its
    path from `root` where it is under it, and the system's word; what a git command answered; else the error."""
    if isinstance(exc, OSError) and exc.filename is not None:
        path = Path(os.fsdecode(exc.filename))
        said = f"{(path.relative_to(root) if path.is_relative_to(root) else path).as_posix()}: {exc.strerror}"
    elif isinstance(exc, TesseraError):
        first = exc.diagnostics[0]
        said = first.found if first.code == "E-GIT" else first.message
        said = said if said.startswith(first.location) else f"{first.location}: {said}"
    else:
        said = f"{type(exc).__name__}: {exc}"
    return visible(" ".join(said.split()))
