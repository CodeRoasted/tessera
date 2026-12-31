# UGD-20 — Errors: where each code points, and its cases

In depth for UG-20: what `tessr explain <CODE>` leaves out. Section 1 says where an error points. Sections 2 and 3
give each code's cases, its location and what its `next:` names, area by area, and section 4 details the engine's
refusals. `tessr explain <CODE>` prints what a code means, and the refusal's own `next:` is the fix: take that action
first.

## 1. Where an error points

A code is a stable identifier, and so is an endpoint's path, so neither follows a command's name: the codes
`E-RENUMBER-*` and the endpoint `/v1/renumber` belong to `tessr fix renumber`, and the codes `E-READDRESS-*` and the
endpoint `/v1/readdress` to `tessr fix name`.

**The location.**

| Error | `<location>` |
|---|---|
| A TOML syntax error | `<file>:<line>:<col>` |
| A schema or semantic error of the configuration | `<file>#<dotted.key.path>` |
| An error of a form, a row, an Entry (one numbered document or row) or a Citation | `<path>:<line>:<col>` in the Judged tree, the tree the command judged: a commit, the staged content or the working tree (UG-7.1) |
| Any other | the thing the error is about, by its own name: a Registry key or a prefix, an Address, a ref or a remote, a hook (`pre-commit`), the command or the option you typed (`tessr mint`, `digest`), a setting (`mcp.max_calls_per_minute`, `TESSR_ENGINE_IDLE_SECONDS`), an endpoint's path (`/v1/mint`), a path such as `.git/shallow`, or `engine` |

**The JSON form.** The API, and every command under `--json`, returns the same fields as `{"error": {"code",
"location", "message", "expected", "found", "next"}}`, with `"suggestions"` when a resolution refusal has any. A
refused `tessr setup validate` writes `"error"` as a list of such objects, one per defect, even for one.

**A command in a message runs as written** when pasted into a POSIX shell, so each operand it interpolates, a path, a
Locator, a Registry's title, a declared name, a remote, a ref or an operand you typed, is one word there:

| The operand | Written |
|---|---|
| No character of it is special to the shell | as it is |
| It holds a blank, an operator (`\|`, `&`, `;`, `<`, `>`, parentheses), a single quote, a glob or brace character (`*`, `?`, brackets, braces), starts with `#`, `~` or `=`, or is empty | between double quotes: `tessr adopt ".tessera/registries.toml#Field notes" --plan` |
| A declared name given as an operand of its own | between double quotes, whatever it holds: `tessr fix name "Ledger" "Allocation ledger" --plan` |
| It holds `"`, `$`, a backtick, `\` or `!` | in the single-quoted form of Python's `shlex.quote`: `'Say "hi"'` |

A name that begins with `-` stands after `--`, with every option before that.

**A `next:` repeats a title or a name only where it is plain**: letters, digits and a few ASCII marks, and for a title
80 characters at most. One word, of letters, digits, `-`, `_`, `.` and `/` alone, stands bare; any other plain text, a
title and a declared name stand between double quotes. Elsewhere it says which one is meant, as in `if you meant what
DEC-1.1 cited before` or `the file named above`, and the message or `found` holds the text. There, a control character
is written as its escape, such as `\x1b`. Where a command would need a name so written, the `next:` is `rename what is
written above with an escape, then run the command again`. `--json` holds each text unchanged, but for a byte that is no
UTF-8.

**A character that a line cannot show** is written as its escape in every value that `tessr` did not write itself: a
path, a title, a key, the name of a folder, a branch or a ref, git's words. It is so in each text of a command, a door
or a log. The digits are hexadecimal, in lower case:

| The character | Written |
|---|---|
| A line feed, a carriage return, a tab | `\n`, `\r`, `\t` |
| Another control character, U+0000 to U+001F and U+007F to U+009F; the soft hyphen, U+00AD | `\x` and two digits: `\x1b`, `\x9b` |
| A separator, U+2028 or U+2029; any other format character, such as a mark that turns the direction of the text | `\u` and four digits, `\U` and eight past U+FFFF: `\u2028`, `\u202e` |
| A byte that is no UTF-8 | `\udc` and its two digits: `\udcff` |

In a value of the configuration, a character below U+0020 is written as JSON writes it, `\u0007`. A backslash stays as it
is. In a value that a message writes between double quotes, a `"` and a backslash each follow a
backslash. Where git's words have several lines, they are joined by ` | `.

Three things keep such a character. The text of a document that you ask for is printed as it is written, but not a
passage that `tessr find` prints, whose lines are escaped. An answer or an error in JSON parses to the value itself,
and holds the character in JSON's own escapes. And a text of several lines, such as a diff, keeps the line breaks and
the tabs that `tessr` puts there.

**No warnings.** No verdict holds a warning. `tessr status`'s notices (UG-13.4, UGD-7.1, UGD-14, UG-10.2) carry no
code and are not diagnostics.

## 2. The general codes

The codes of the configuration, of convergence and allocation, of the command line, of git and of the engine:

| Code | When | Exit |
|---|---|---|
| `E-CONFIG-SYNTAX` | TOML does not parse, or nests arrays and inline tables more than 32 deep, writes a key of more than 32 dotted parts, or a number of more than 4,300 digits | 1 |
| `E-CONFIG-SCHEMA` | missing key, unknown key, wrong type, pattern mismatch, wrong `schema`, whose `next:` raises an older file's number and asks for a newer `tessr` when the file is the newer (during a schema bump in flight, a writer's refusal, UGD-7.1); `project.default_branch` missing in Local mode, a repository with no remote, whose ledgers, the records of the numbers each Registry granted, live in the clone (UG-1.4), or present with a remote; the formats `tessera-row-syntax`, keys and types of UGD-15 | 1 |
| `E-CONFIG-SEMANTIC` | a rule of S1–S22 broken (UGD-15) | 1 |
| `E-CONFIG-SOURCE` | Default branch or a configuration file absent at the coordinate, or another remote declared there (in Local mode, another remote or branch); in Remote mode, no HEAD recorded for the remote and the remote, asked, not answering or naming a branch the clone does not hold, or a recorded HEAD naming a branch the clone does not hold (UG-1.4), or the remote's HEAD naming another branch or none when convergence writes a Ledger ref (UGD-15), or at a purge, a clear or a reset (UG-18.1) | 1 |
| `E-CONFIG-ENV` | an engine setting in the environment (UG-19.1), `TESSR_ENGINE_IDLE_SECONDS`, `TESSR_MINT_RETRY_SECONDS` or `TESSR_RECORD_CACHE_BYTES`, holds no value of its kind, `bogus`, `inf` and `nan` included; located at the variable's name, `found` its value, `next` `set <variable> to <kind>, or unset it for the default (<default>)`; the client refuses it before it starts an engine, an engine started under it writes the refusal to `engine.log` as one line and exits, and a running engine refuses each command that writes a Ledger when it is sent with a wrong `TESSR_MINT_RETRY_SECONDS` | 1 |
| `E-CONFIG-LAYOUT` | a declaration a command must rewrite is in a layout its editor does not write: a storage table outside the inline table, the `[registries.<key>.storage]` table and dotted keys (UG-16.2), or a registries.toml flag outside the Registry's own `[registries.<key>]` table, or a Document form or shape `tessr setup detect` writes for a Registry declared as an inline table, or replaces where it is declared by dotted keys or inline (UGD-2); nothing is written; `next`: edit it by hand, or rewrite it in a written layout | 1 |
| `E-CONVERGE-REMOVED` | an undeclared Registry still holds an active row, or its Ledger owns a number and records no prefix (UGD-16.2), or its key is given to the other kind of Registry (UGD-16.2); `check`, a Judged tree removes a Registry whose Ledger, as last fetched, holds an active row (UGD-7.1) | 1 |
| `E-CONVERGE-PREFIX` | a declared Registry's prefix is recorded by another Ledger, an undeclared Registry's, one owning no number included, or another declared Registry's, and its own Ledger does not record it or another Ledger owns it; a copy of another key's Ledger records it and its own Ledger does not, refused by convergence alone (UGD-16.2); a declared prefix two ledgers own, refused at the Registry that declares it (UGD-16.2); a removed Registry's prefix declared under another key, a Registry's key being permanent (UGD-16.2); `check`, any of these in a Judged tree, as convergence would refuse it once landed (UGD-7.1); location = the dotted key, `registries.<key>.prefix` or `global.prefix` | 1 |
| `E-CONVERGE-START` | the Default branch's configuration declares an older Horizon than a Ledger records, or none beside one (UG-18.5) | 1 |
| `E-HISTORY-NUMBER` | the first adoption's history read finds a number stated by one document, deleted, then stated by another (UGD-9); one finding per number, ascending, then the `history:` line naming the Horizon that clears them all | 1 |
| `E-HISTORY-REUSED` | `registries.<key>.reused` names for a number a commit that deletes no file stating it, or no first-parent commit of the Default branch; or `tessr setup declare --reused` names a number the history read gives to one document; location = `.tessera/registries.toml#registries.<key>.reused.<n>`, or the id given | 1 |
| `E-CONVERGE-DUPLICATE` | two adopted files carry the same number (UGD-2) | 1 |
| `E-CONVERGE-PATH` | a storage path is taken, by a file, or by a folder where the Registry is one file; or its folder cannot be made; or it, or a folder that the template makes below it, is reached through a link to a folder of the clone, below which git lists no file, or it is itself a link to a file of the clone, or a File registry's file that git records as a link: a command that would write a document there is refused before it takes a number, or moves a file, its `next:` the folder or the file to declare as the Registry's `path`, or, for a link below the storage path and for a folder that no `path` can declare, to make the link a folder, or, for a file that git records as a link, to take it out of the index and put the rows in the file; or the folder that git runs this clone's hooks from cannot be made, read or written, or a hook in it cannot be read or is a folder, location = that folder | 1 |
| `E-FORM-NAME` | a file name matches its Registry's template but states a number the template cannot render (UGD-16.1), or states 0, which is no id's number; location = the path | 1 |
| `E-FORM-PORTABLE` | a candidate's or a bound Entry's Locator is not a portable name, or collides with another tracked path of its storage under case folding and NFC (UGD-16.1); location = the path | 1 |
| `E-DETECT-MIXED` | `tessr setup detect`, without `--plan`, would add its proposal to a configuration change in flight and make it a mixed change `tessr check` refuses; nothing is written, and `next` names the change to land first (UG-15.1) | 1 |
| `E-DECLARE-PATH` | `tessr setup declare` names a path that is neither a folder nor one markdown document, a path under `.git` or `.tessera`, or a path holding a tab, a line break or a byte that is no UTF-8; with `--global`, a folder, or a file whose first table holds no `Name` or `Term` cell, nor the `--column` cell in any table (UG-12.1) | 1 |
| `E-DECLARE-PREFIX` | `tessr setup declare` on a folder `tessr init` does not recognise, without `--prefix`, or on a folder whose name gives no key; `next` the whole command, the prefix suggested (UG-2.1) | 1 |
| `E-DECLARE-TAKEN` | `tessr setup declare` with a key or a prefix a Registry or the Global registry declares, or a Ledger records; location = `registries.<key>`, or `global` with `--global`; `next` the move of the Registry that holds them when it holds no Entry (UG-2.1); with `--global`, also a Global registry already declared, on the Default branch or in the working tree (UG-12.1) | 1 |
| `E-DECLARE-KNOWN` | `tessr setup declare` on a folder a Registry of the working tree is declared at; location = the path; `next` the landing and the adoption, or `tessr status <key>` once landed (UG-2.1); given `--debt`, `--history` or `--exclude`, the hand edit of those lists first | 1 |
| `E-DECLARE-MIXED` | `tessr setup declare` with the working tree's configuration differing from the Default branch's by more than the registries it adds and the items of the three outcome lists; location = `.tessera/registries.toml` (UG-2.1) | 1 |
| `E-HORIZON-MIXED` | `tessr setup horizon` with the working tree's configuration differing from the Default branch's by another change than the Horizon; a move lands alone (UG-18.5) | 1 |
| `E-DECLARE-ASK` | `tessr setup declare` whose Registry brings findings in folders no `--debt`, `--fix`, `--history` or `--exclude` answers, with no terminal to ask, or an input that ended before every folder was answered, the question it ended at named; location = the folder declared; nothing written | 1 |
| `E-DECLARE-RECORD` | `tessr setup declare --record` names a file that holds no number two files of the folder state, or two files of one number; location = the path given; nothing written (UGD-2.2) | 1 |
| `E-DEBT-STALE` | an item of `citations.debt` naming a file that holds no finding debt takes: no finding, no such file, a folder, or a file `citations.exclude` or `citations.history` matches; location = the item's string in `.tessera/registries.toml`; never ignorable | 1 |
| `E-INIT-EXISTS` | `tessr init --preset` in a repository whose working tree holds `.tessera/registries.toml` | 1 |
| `E-INIT-EMPTY` | `tessr init` without `--preset` in a repository holding folders of documents, none of which it recognises or you declare, `docs/adr` beside them declined; nothing written (UG-1.2) | 1 |
| `E-INIT-ASK` | `tessr init` with no `.tessera/registries.toml`, no terminal to ask and neither `--plan` nor `--defaults`, or an input that ended before the last answer, the question it ended at named; nothing written (UG-1.2) | 1 |
| `E-AGENTS-ASK` | `tessr setup agents` would add its block to a file the project holds, with no terminal to ask and no `--edit` or `--leave` for it, or an input that ended at its question; nothing written (UG-6) | 1 |
| `E-ALLOC-REGRESSION` | a declared Registry's Ledger is absent or is not a descendant of the last-seen head, refused to every command that reads it, its `next:` `tessr system fetch` where the command did not fetch, else, where the remote holds a Ledger, a choice for its owner: the head was lost, or was taken back on purpose, and then a fresh clone is the way out. The first names the plain `git push` that puts that head back when this clone holds it and the remote holds an ancestor of it, else `tessr ledger reset <key> --plan`; when the remote holds no Ledger, the route for a fork or a copy, then `tessr setup converge`, which asks a person before it puts that head back; where the command had landed something before it met the regression, its files are written and the message ends `; already landed: <key> (<id>, …)`, or `; already written: <path>` where it only wrote files, and `next:` never sends a mint again; or it holds a commit that is not a Tessera Ledger commit, its `next:` `tessr ledger reset <key> --plan`; or it holds a copy of another key's Ledger, or a copy elsewhere names the key of a missing Ledger to start, or `tessr ledger purge` names a copy, its `next:` the copy's deletion, or a choice between a reset that includes it and that deletion (UGD-16.2); or `refs/tessera/floor/<PREFIX>` holds no floor commit of that prefix, refused to every command that would write under the prefix and to a fetch that would refuse a mark, its `next:` the push that restores the prefix's last floor commit, while `check`, `status`, `setup horizon` and the writers of other prefixes print `notice[floor]` after their answer (UG-17.5); location = the ref | 1 |
| `E-ALLOC-MARK` | a command that writes meets this clone's High-water file that does not read, before any fetch (UG-17.6); `next:` `rebuild it from this clone's ledger view: tessr system fetch --rebuild-marks`; or that file could not be written after a grant: the message names each number given, which stays given, and `next:` is `fix the cause, then write the mark: tessr system fetch`, or, for a sync or a validation, to run it again | 1 |
| `E-ALLOC-CONTENTION` | lost races until the retry budget had passed and eight attempts had lost (UG-10.2) | 2 |
| `E-ALLOC-ABSENT` | a command would write in a Registry that has no Ledger, and nobody has said that its numbers may start; nothing written. Its `next:` brings the ledgers where the clone sees that another Ledger granted a number, and `tessr explain E-ALLOC-ABSENT` gives the ways out with no fork; else it names `tessr setup converge`, which asks whoever owns the numbers, at a terminal (UGD-17.7); location = the ref; or a command that would write a Ledger runs in a clone marked as left for its copy (UG-19.1): `found` names the copy, `next:` runs it there, or deletes the mark if the copy was abandoned | 1 |
| `E-ALLOC-LANDED` | an act other than that one's own adoption would give a number of a Registry at or below one that landed on the Default branch above the Ledger's counter: written by hand, or a grant the Ledger lost (UG-17.5); nothing given, or, where the number landed during the act, a grant that no file holds; location = the ref | 1 |
| `E-ALLOC-PUBLISH` | publishing a local Ledger meets a different history on the remote, or the remote's Ledger or reset refs moved while it was being published and nothing of the publish landed (UG-17.4, UGD-18) | 1 |
| `E-ALLOC-REMOTE` | remote unreachable, or the push refused for a reason other than non-fast-forward (permissions, a host refusing the ref namespace); a refused push's words are quoted as UGD-18 states, `no output from git` when git wrote none; a mint whose push could not be read back, which may have taken a number: nothing is written, the message names that number and its commit, and `next:` is the same mint, which takes a new number (UG-17.2); a publish's push that landed in part, its read-back stated and no words quoted (UGD-18) | 2 |
| `E-ALLOC-REMOTE-RULESET` | the host's push ruleset refused the counter update (GitHub: GH013); git's words of the refusal are quoted as UGD-18 states | 1 |
| `E-ALLOC-REMOTE-ARCHIVED` | the remote repository is archived (HTTP 403); git's words of the refusal are quoted as UGD-18 states | 2 |
| `E-MINT-REGISTRY` | unknown Registry key, given to `mint`, `ledger reset` or any command that names one; a binding while the Default branch declares no Global registry (UGD-12), or any unknown key in a project that declares none, its `next:` `declare one: tessr setup declare docs/lexicon.md --global`. A key your working tree declares and the Default branch does not is refused saying so, `<key> is declared in your working tree and not yet on <default branch>`, its `next:` the landing of the configuration, then the command again, for a mint after `tessr setup converge`, which starts the Ledger (UGD-17.7). Given to `mint` as a Registry's prefix or its key in another case, its `next:` is the whole command under the key (UG-1.2). Given to `tessr setup detect`, its `next:` is the `tessr setup declare` command of a folder no Registry's storage holds, when the key is one (UG-2.1) | 1 |
| `E-MINT-TITLE` | title empty, too long, or contains a newline; or a rendered path component exceeds 255 bytes, or the rendered Locator is not portable (UGD-16.1); or the row it would write in a File registry is read as no entry | 1 |
| `E-MINT-NUMBERING` | the first grant of a directory Registry whose Ledger holds no row, while the working tree, as its own configuration classifies it, holds another numbering of the prefix: two or more numbered files stating it outside the storage or under a name the template does not number, or padded ids of it the Citation scope reads; nothing is granted, and the `next:` numbers those records in the Registry (UG-1.2) | 1 |
| `E-MINT-EXISTS` | the target file already exists, or a tracked path equals it under case folding and NFC (UGD-16.1), or an Entry of the Ledger, on any branch, holds that path or that row's key; found before the grant, nothing granted; found at the number the mint won, the number is granted and that file is its document (UG-1.2) | 1 |
| `E-MINT-WRITE` | the number is granted, and the file at its path, or the row of its file, cannot be written: a full disk, or a folder that cannot be written; location = the path; `expected` the first line of the file, or the row, to write there by hand; `found` the OS error; `next` to write it once the cause is fixed (UGD-16) | 2 |
| `E-SYNC-CONFLICT` | a draft file's first line no longer carries the Provisional id its name states (nothing granted in any Registry); or a final path the Registry's grant would give is held by another file, or equals one under case folding and NFC, found before that grant is pushed (nothing granted in that Registry or after it); or, after the push, that path is taken meanwhile or a file cannot be written, on a full disk for instance (the numbers stay granted and recorded in the `map`, and each document stays whole in its draft file or its final file) (UGD-3) | 1 |
| `E-SYNC-MOVED` | `sync --digest <digest>` whose plan, read again from the remote before any fetch, has another digest: a Ledger, the Default branch or the working tree moved since `sync --plan` printed it; no ref and no file moves (UGD-3) | 1 |
| `E-CLI-USAGE` | the command line is malformed (UG-19.4); a request body the engine cannot read, or a field that classes a request with another value (UGD-21); an unknown endpoint | 1 |
| `E-ROOT-CLONES` | a command that needs a clone, run in a folder that is no Tessera clone, finds several 1 or 2 levels below it (UG-19.5); location = the folder; `found` their paths from the folder in byte order, at most 10, then `(+<k> more)`; `next` `run the command inside the clone it is about, one of: <the same names>` | 1 |
| `E-ROOT-WIDE` | a command that needs a clone, run in a folder that is no Tessera clone, reads more than 10 000 directory entries searching below it (UG-19.5); location = the folder; nothing is read; `next` `run the command inside the project's clone` | 1 |
| `E-ROOT-WRITE` | a command other than `brief`, `resolve`, `status`, `check`, `system hint` and `system mcp`, run in a folder that is no Tessera clone, above the one clone it reads (UG-19.5), or a request carrying `X-Tessera-Clone` to an endpoint that is no read (UGD-21); nothing is written; location = the command; `next` `cd <clone> && tessr <the same arguments>`, each quoted for a POSIX shell where it needs it | 1 |
| `E-GIT` | a git invocation failed for a reason no other code names; git's text is quoted (a refused local-mode Ledger update: as UGD-18 states for a refused push); or the clone lacks a git object, or cannot read a ref, that an answer needs: the object's id, or the ref, is named, and `next:` leads to section 5, or completes a partial clone (UGD-7.2.11.1); or a file of the git directory, such as `SQUASH_MSG`, is a link, a folder or a pipe, or cannot be read: its path is named; or the system denies your account a file or a folder that another account left in your git directory, or a folder of the working tree: `found` names it and its owner, and `next:` puts a copy of your own in its place or, where you may not read it, copies the whole clone, or says to commit nothing where a copy would hide a loss; or a line of `next:` was killed between its two moves: `next:` ends it (UG-19.1) | 2 |
| `E-ENGINE-UNREACHABLE` | at once, `sudo tessr`, in any clone or knowledge folder: `next` `run it from your own account's shell, without sudo; if this is a shell that sudo opened, leave it first`; or, at once, a command of root's in a clone of another account, or with a Scope's store of one, that root's git configuration does not trust: `found` names the folder and its owner, `next` runs it as that account, and UG-19.1 says what else root can do; or, at once, a command of root's that would contact a remote on this machine, a path or a `file://` address, that root's git configuration does not name: `found` is the path, `next` runs it as another account or, if root trusts each account that can write there, has root name the path (UG-19.1); or, at once, a command of root's in a clone whose path holds a `:`: `next` runs it as the clone's owner or, where root is the owner, asks for another path; or, at once, a command of root's whose `GIT_DIR` or `GIT_WORK_TREE` ties its working tree to another git directory than the one that git finds there: `next` `run it in the clone's working tree, with GIT_DIR and GIT_WORK_TREE unset`; or, at once, a command of root's that meets a link in the clone where it reads or writes, but at a file that Tessera names itself, which no account may link (below): `found` names the link, `next` asks for a folder or a file in its place; or, at once, a command of root's that needs a file which the owner of the clone may not read: `found` names the file and its owner, `next` runs it as the clone's owner; or a file that changed between the moment root's command read it and the one it writes it: nothing is written over it, and `next` runs the command again; or, at once, a command of root's that finds, in the place of the engine's log or of a lock, anything but a regular file with one name: `found` says what stands there, `next` waits until no engine runs in the clone, then moves it out of the way; or, at once, a command of root's that finds, from the current folder up, a `.tessera/kb/` of another account that root does not trust: `found` names the folder and its owner, `next` runs it as that account (UG-19.1); or, at once, a command of root's on a knowledge folder, where the cache folder belongs to another account: `found` names the account, `next` asks for a cache folder of root's; or, at once, a command of root's where Python cannot name a file from an open folder: `next` runs it as an account that is not root; or, at once, the clone's engine runs as another account, or a file under `.git/tessera/` belongs to another account and yours may not open or write it: `found` names the account, `next`, in your own clone, waits for that engine to end and puts a copy of `.git/tessera/` in its place (UG-19.1), else says as which account to run it, or to work in a clone of your own where root owns this one. Where root must have a file of another account's clone repaired, `next` starts with `have <owner> run this: `; or no engine answers within 15 s of the request's first engine start, the time spent waiting for an answer or a stop not counted; `found` names how many engines were started and, when answers came that did not prove the engine's key, how many and from which port; `next` the engine log (UG-19.1); or, at once, this process cannot create a socket: `found` the OS's refusal, `next` what to change; or, at once, a file of the clone's `.git/tessera/` cannot be written, the disk not being full: location = that file, `found` the OS error; or, at once, a file that Tessera names itself (its configuration, `.tessera/moves`, `.gitattributes`, a file `tessr setup agents` manages) is a link, wherever it leads; or a link in the place of a folder above it, or of a folder that the command writes in, ends outside the clone or in its git directory; or a link stands in a knowledge folder of a git working tree, on its path, or on that of a Knowledge base file or a trust file given by its path (KBG-2.1): location = that file or folder, `found` the link and its text, `next` to put the text at that name, or to make the folder one of the clone; nothing of the target is read or shown, nothing is written and no number is taken; or, at once, on Linux and macOS, the `.tessera/kb/` that the command finds from the current folder up, `.tessera/` or the folder that holds it belongs to an account that is neither yours nor root (KBG-3.1): location = the first of them that does, `found` its owner, `next` runs the command elsewhere, or leaves it to a person to name that folder in `TESSR_KB_DIR`; or, at once, the system does not let your account see whether a `.tessera/kb/` stands there: `found` the system's words; or, at once, on a knowledge folder, on Linux and macOS, the cache directory belongs to such an account, or a folder of `tessr`'s in it is not yours: `next` asks for one of yours in `XDG_CACHE_HOME`; or, at once, the system does not tell the path of the current folder, which is gone or, on macOS, lies below a folder closed to your account: `found` the system's words, `next` runs the command elsewhere; or, at once, on Windows, a `..` follows a link in the path of the hooks folder, which Windows and git then take for two: location = that path, `found` the link; or, at once, a directory stands in place of `engine.json`: `next` its removal and, while an engine runs, the step that finds the lock's holder (section 4) | 2 |
| `E-ENGINE-LOST` | the answer to a side effect was lost after its body was sent, so it may have been served, and the client did not send it again; or the answer to any request was not given within the answer bound; `found` says how the answer was lost, `next` the state to read before sending it again, with `tessr system engine stop` first at the bound (UG-19.1) | 2 |
| `E-ENGINE-VERSION` | the engine is of another API version or build and did not stop when asked; `next` the step that finds the lock's holder, naming the clone's lock path and no pid (section 4) | 2 |
| `E-ENGINE-STOP` | `tessr system engine stop` asked the engine to stop and it still holds its lock 15 s after the stop's answer, its loss, or the answer bound with no answer, or on Windows its process still runs then; `next` as for `E-ENGINE-VERSION`, or the step that finds the log's holder (section 4) | 2 |
| `E-CLIENT-STALE` | the client's package changed on disk after the client started, so no engine it can start is of its build; it stopped and started none (UG-19.1); `next`: start the command again | 2 |
| `E-INSTALL` | a copy of the tessr package with no version metadata: never installed, and not in a source tree whose `pyproject.toml` names tessr; every door refuses it, the command line, the language server and the MCP door alike, located at the package directory, `expected` `an installed package`, `found` `a copy of the package with no metadata`, `next` `install it: pip install <the project directory>; for a checkout you edit: pip install -e <the project directory>` | 2 |
| `E-ENGINE-EXHAUSTED` | the engine admitted the request, then could not get a descriptor, a thread, a process or the disk space to serve it; `found` the OS error, the phase and the limits, or the file the disk had no room for; `next` how to raise the limits or free them, then to send the request again, or, for a side effect whose operation had begun, to read the state first; never sent again by the client on its own (section 4) | 2 |
| `E-ENGINE-INTERNAL` | the engine, or the command itself, hit an unexpected internal failure, a defect; `found` names the phase, below. When it failed while it read one file of the Judged tree's Citation scope, `check` gives it at that file, `<path>:1:1`, with its other findings, and every other read leaves the file out and names it in `notice[unread]`, with the reason. A command that would rewrite files, or grant a number, after reading the scope is refused with it. An older version of a file that fails so refuses nothing: `notice[unread]` names it `<path> at <commit>`, and says that what it would have shown is not checked; no rewrite that it could change is offered | 2 |

`E-ENGINE-INTERNAL` is located at `engine`, its message `the engine failed unexpectedly`, `expected` `a completed
operation`. Its `found` names the phase that failed, then the trace:

| Phase | `found` | `next` |
|---|---|---|
| A read, or before a side effect began | `a failure in a read, which changed nothing: <trace>` | `report this defect with the engine log` |
| While a side effect ran | `a failure while <verb> ran (its effect may be partial): <trace>` | `report this defect with the engine log; <verb> is not idempotent, so read the state before retrying: tessr status && git status` |
| After a side effect completed | `a failure after <verb> completed (its effect happened; the response could not be built): <trace>` | the same |

Where a check of `tessr` on itself fails in the command and not in its engine, the code is located at `tessr`, its message
`the command failed unexpectedly`. Its `found` is `a contract broken in <module>, line <n>: <what it says>; `, then what
the engine had answered to the command you typed: `draft stop was done, for ADR-5`, or `the engine had answered no act`.
A commit's adoption is told as `adopt`. Where an act was answered, its `next` is `report this defect; do not run again an
act that was done: tessr status && git status`, else `report this defect`.

A read's Derived index records are a cache, not state, so a failed read changed nothing. Before it answers this code for
a read, or leaves a file out of one, the engine has deleted the Derived index and run the read a second time, once in
its life: a damaged record is not the cause.

## 3. The codes by area

### 3.1. Adoption, entries and relinking

| Code | When | Exit |
|---|---|---|
| `E-ADOPT-OUTSIDE` | path outside every Registry (a folder no Registry's storage holds: `next:` its `tessr setup declare` command, UG-2.1), excluded (`registries.<key>.storage.exclude`, `next:` remove its pattern and land that change), or not a candidate | 1 |
| `E-ADOPT-MISSING` | path does not exist in the working tree; no declaring row, or no Registry of the configuration read, holds the name (UG-12.1) | 1 |
| `E-ADOPT-SYMLINK` | path is a symbolic link | 1 |
| `E-ADOPT-KNOWN` | a row already resolves to this path, its `next:` by its owner: a retired Entry's file takes a new number by a move, an adoption and the move landed, any other Entry's file is already that Entry (UGD-17); every name of the named declaring row or Registry is bound (UG-12.1) | 1 |
| `E-ADOPT-NUMBER-TAKEN` | the filename's number already has a row, or a Ledger head that git still holds in your clone gave it to another document (UGD-17.11); for another document at that Entry's place, the `next:` is the place's (UGD-9.1) | 1 |
| `E-ADOPT-NAME-NUMBER` | a file the declared template does not number, whose name a template `setup detect` proposes numbers (UGD-17) | 1 |
| `E-ADOPT-DUPLICATE` | two files with one number, or two rows with one key | 1 |
| `E-ADOPT-CASE` | two candidates equal under case folding or NFC | 1 |
| `E-ADOPT-FLOOR` | adoption of a file or row stating a number at or below the counter of its prefix's floor ref (UG-18.3) | 1 |
| `E-ADOPT-CONFIG` | adoption of files of a Registry whose `storage` table the working tree's configuration changes; `next:` land that change, then adopt again (UGD-17) | 1 |
| `E-RELINK-STATE` | Entry neither unbound nor pending (retired, bound, released, unknown), save an Entry whose document changed names (UGD-9.3.7); `next:` `relink an entry whose file is gone, or that is pending; to see its state: tessr resolve <id>` | 1 |
| `E-RELINK-BOUND` | `relink --now` while the Default branch's commit binds the Entry at its recorded file, unless the command gives a number back to the document that landed with it, or for a line of two files that shift or exchange their names (UGD-9.3.7), or at the Entry's own recorded place, when another document stands there (UGD-9.1); `next:` the same relink without `--now`; nothing written (UG-9.2, UGD-3) | 1 |
| `E-RELINK-TARGET` | target held by another Entry (`found` names it and its state, `a file of DEC-3 (retired)`), or the moved document of another Entry (`DEC-3's document`, UGD-9.3.7), excluded, in another Registry, numbered by the template with another number or refused by it, or named with a byte that is no UTF-8 (UG-9.2), or a file that waits for `git merge` on a branch that is behind (UGD-9.3.7), or a path that the Ledger recorded for the Entry before, whose file nothing shows to be its document (`next:` `give the file a new name: git mv <path> <a new name>`, UGD-9.3.7), or another document at the Entry's own place, where the Default branch holds the Entry's document or the Entry is retired (UGD-9.1) | 1 |
| `E-RETIRE-STATE` | Entry unknown or already retired, except a `--by` naming the successor of a retired Entry and a `--release` of a retired Global entry's names; an Entry your working tree's Moves file relinks (UG-9.2); `retire <id> --release` of an Entry with no name left to release; for `retire --name`, a name no Ledger row binds, compared exactly, or a name already retired or released (UG-12.4) | 1 |
| `E-RETIRE-NAME` | `retire --name` would leave the Entry with no active name: its one active name, with no `--by` of the same Entry or a new name; `next:` retire the Entry, `tessr retire <id> --force` when the Default branch declares it (UG-12.4) | 1 |
| `E-RETIRE-RELEASE` | `retire --name --release`, or `retire <id> --release` of a Global entry: the working tree still declares the name, or one of the Entry's names, at the row it names; delete it, then release (UG-12.4) | 1 |
| `E-RETIRE-BY` | a successor not bound in the Default branch's tree, or that a `retire` line of that tree or of yours ends (`next:` the Entry that replaced it, or that line deleted where it stays), the Entry itself or an Address inside it (UG-9.3), with or without `--force`; a successor already recorded is no refusal: `unchanged`, exit 0, nothing written | 1 |
| `E-RETIRE-BOUND` | `retire <id>` with no `--by` and no `--force`, its `--plan` included, of an Entry the Default branch's commit binds, read after the fetch `retire` makes first (none in Local mode); the message names the ref and where it binds the Entry, `origin/main binds DEC-3 at docs/decisions/DEC-3.md` (`main` in Local mode, `at docs/tasks.md#TK-4` for a File registry's row), and the `next:` is `if DEC-3 is superseded: tessr retire DEC-3 --by <its successor>; if it is withdrawn for good: tessr retire DEC-3 --force`, each command as given, its options in the order `--by`, `--reason`, `--release`, `--force`, `--plan` (UG-9.3); nothing written | 1 |
| `E-ENTRY-UNBOUND` | Judged tree holds an unbound Entry; when the Default branch, as last fetched, binds a directory Registry's Entry at its recorded file, the `next:` is `origin/main binds <id> at <path>: git checkout origin/main -- <path>; to bind it to another file: tessr relink <id> <its file>; to end it, drafted, if it is superseded: tessr retire <id> --by <its successor>; if it is withdrawn for good: tessr retire <id> --force` (`main` in Local mode), or, where work of yours stands at that path, words in place of the `git checkout`, each retirement a line the branch carries for review (UG-9.3), the relink to its own document when names changed hands, or a choice (UGD-9.3.7), and a Global entry's is the restore of its declaration alone (`tessr explain <CODE>`) | 1 |
| `E-ENTRY-UNREGISTERED` | staged tree or commit holds an unregistered candidate; its `next:` names `relink` to an unbound Entry it may be, `adopt` when none can be (UGD-7.3), the adoption or the exclusion for a file `citations.debt` lists (UGD-17), and for an exact move of a retired Entry's file, the move back; another document at an Entry's place gets a number of its own for it and for the citations that mean it, or the choice between that and the relink (UGD-9.1); a file that holds the text of an Entry whose own file holds another gets the choice between the relink and the adoption, and a file your branch did not create, that the Default branch changed since, the merge of that branch (UGD-9.3.7); one stating a number above the counter of this clone's Ledger view, in a clone of a remote, gets `next:` the fetch, and `tessr adopt` only after it (UGD-7.1); a Temporary registry's row or file whose removal is on your Default branch, brought back, gets `next:` its deletion, or its reopening under a new number (UGD-9); a new document staged in the commit that changes its Registry's storage gets `next:` the change landed without it, then its adoption (UG-16.2); a file already there that such a change makes a candidate gets `next:` the pattern that excludes it, landed first (UGD-7.3.2) | 1 |
| `E-ENTRY-NAME` | a bound file's Locator is numbered by its template with a number other than its id | 1 |

### 3.2. Document forms and rows

| Code | When | Exit |
|---|---|---|
| `E-FORM-ANCHOR` | Default form only: Anchor malformed, duplicated, ambiguous, doubled on one node, or on the title (UGD-8.1) | 1 |
| `E-FORM-LABEL` | declared form: two rules on one node, two nodes with one Address, a required label missing, a label on the root title (UGD-8.1) | 1 |
| `E-FORM-ROWS` | a File registry breaks UGD-12: a lower-level heading after the first row, another Registry's id as a Row key, an empty key cell, two rows with one key, the message naming the row that is the Entry's where its title tells; or a mint of a heading row into a file that ends inside an open code fence, comment or HTML block, refused before any number is allocated | 1 |
| `E-MINT-NO-TABLE` | mint into a table-row Registry whose file holds no row table (UG-12.2), or a name's mint into a Declaring file holding no declaring table, or none with the aliases column `--alias` needs (UG-12.1); refused before any number is allocated | 1 |

### 3.3. Resolution

| Code | When | Exit |
|---|---|---|
| `E-RESOLVE-ADDRESS` | Address does not parse (UGD-8.1), or wrong case, or is written in a Former prefix, `next:` the command on its rewrite (UGD-4), or in a prefix no Registry declares, `next:` the declaration (UGD-4); its suggestions (UGD-4) name addresses to ask for, never an answer | 1 |
| `E-RESOLVE-UNKNOWN` | id never allocated; its suggestions (UGD-4) name addresses to ask for, never an answer; above the fetched counter of a clone of a remote, `resolve` and `brief` from the command line fetch the ledgers once and answer again, and `next:` is then `correct the address`; where they do not fetch, or the fetch fails, `next:` is the fetch and the read again, `tessr system fetch && tessr brief <address>` (`resolve` for `resolve`), never `tessr mint` (UGD-7.1); a number of a Registry whose Ledger is absent and not read as its projection is refused `E-CHECK-LEDGER` instead, never this code | 1 |
| `E-RESOLVE-SECTION` | Entry resolves, section or position does not; `expected` counts every addressable node of the Entry, the Entry's own Address included (`2 addressable nodes` for an Entry and one section); its suggestions (UGD-4) name addresses to ask for, never an answer, and its `next:` is `correct the address, reading the entry first: tessr brief <id>` | 1 |
| `E-RESOLVE-PENDING` | the Entry is pending in the Judged tree (UGD-9), or the id is a Provisional id that no draft of the Judged tree states (UGD-3), its `found` `no draft of this tree states it`; its message naming what is missing as the Registry stores it, `its file <path> is not in this tree` or `its row <file>#<key> is not in this tree`, its `found` `no file` or `no row`; when the Default branch as last fetched holds that file or row, the message adds `origin/main holds it, so this tree is behind the default branch` and the `next:` is `git merge origin/main` (`main` in Local mode); else the `next:` for a pending Entry is `fetch origin/main, on which it may have landed since this clone last fetched it: tessr system fetch; if it has not landed there, merge the branch that holds its document; if this tree holds the document under another name: tessr relink <id> <its file in this tree>` (`<its row in this tree>` for a File registry; in Local mode, `merge the branch that holds its document first; if this tree holds the document under another name: tessr relink <id> <its file in this tree>`), as `E-CITE-PENDING`'s (UGD-7.1), never naming `tessr retire`, since the document may only be elsewhere: a minted Entry whose document you discarded is retired by your own act (UGD-13); for such a Provisional id, check out the branch that holds the draft. A Provisional id a draft of the Judged tree states resolves to that draft, state `draft` | 1 |
| `E-RESOLVE-SHALLOW` | the judgement needs history the clone lacks: a Citation whose introducing commit lies beyond a shallow boundary (UGD-8.3, UGD-8.3 rule 3), located at the Citation, `next:` `git fetch --unshallow`; the state of an Entry whose move `tessr sync` has not recorded, in a shallow clone, located at the Entry's id, the same `next:` (UG-16.2); a number that a reset would release, in a clone too shallow to show where its document moved (UGD-18.2), located at the recorded file, the same `next:`; a missing Ledger, in a clone too shallow to show whether its numbers are taken (UGD-17.7), located at its ref, the same `next:`; or the repository holds `info/grafts` (UGD-8.3), `next:` `git replace --convert-graft-file`. In `check`, a shallow repository is refused `E-CHECK-SHALLOW` first; or a draft whose number a purge or a clear recorded, the deleted Ledger in neither this clone nor the remote, `next:` the validation in a clone that holds it | 2 |
| `E-RESOLVE-RELEASED` | `resolve` or `brief` of a released id (UGD-18) | 1 |
| `E-RESOLVE-REMOVED` | `resolve` of a removed Entry, a Temporary registry's or a Durable registry's (UGD-13, UGD-2); its `next:` is the `git show` that prints its last text; `brief` prints that text instead (UGD-4) | 1 |
| `E-GIT-VERSION` | the Citation judge needs git 2.34.1 or later; expected the floor, found the version `git --version` reports (UGD-8.3); `next:` install a newer git; or, at once, a command of root's with a git that does not check who owns a clone, or that `tessr` could not try: location = that git's path, `found` its version and what it did, `next:` update git, or run the command as the account that owns the clone (UG-19.1) | 2 |

A shallow boundary is fixed by fetching the full history, never by a partial deepening.

### 3.4. Migration and relocation

| Code | When | Exit |
|---|---|---|
| `E-MIGRATE-FORM` | unsupported form pair, a generated label over 32 characters, a heading at level 6 that the migration to a File registry would move down, or the Global registry's key, a Registry with no form migration (UGD-16.2) | 1 |
| `E-REWRITE-DIRTY` | `registry move`, `registry migrate` or the first run of `setup clear`, `--plan` included, would write, move or stage a file that has an uncommitted change, staged, unstaged or untracked, or that is marked `--assume-unchanged` or `--skip-worktree`, or would stage files while a git operation is under way; nothing is written (UG-16.3, UG-16.2); its `next:` says what to do first, for `registry migrate` a commit that leaves out `.tessera/registries.toml`, then names the command again | 1 |
| `E-MIGRATE-STATE` | Registry holds unbound entries or unregistered candidates (for `registry move`, a tracked unregistered candidate; an untracked one is listed, UG-16.2), or, for `registry migrate`, the working tree declares it under another prefix than the default branch | 1 |
| `E-MIGRATE-ORPHAN` | a Citation's node has no Address under the target form (UG-16.3) | 1 |
| `E-MIGRATE-TARGET` | `registry move` or migrate pair 3 would write to a path that already holds a file, tracked or untracked, or two entries render one path (UGD-7.1, UG-16.2) | 1 |
| `E-MOVE-TITLE` | `registry move --template` renders a `{title}` for an Entry whose old name holds none and whose document has no root title heading, or an empty name title once its id lead is removed; every such Entry is listed and nothing is written (UG-16.2) | 1 |
| `E-MOVE-KIND` | `registry move --template` names a File registry, which has no file-name template (UG-16.2) | 1 |
| `E-MOVE-IDENTITY` | a link rewrite `registry move` plans inside an Entry that moves would change it outside its link destinations, so the step would not keep it the same Entry; nothing is written (UGD-9, UG-16.2) | 1 |
| `E-MOVE-PATTERN` | after the move, a `citations.exclude` or `citations.history` pattern, rewritten or not, would match a tracked file its value before the move did not match at that file's old path, which would loosen the relocation's own judging; the pattern, its list and each such file are named, and nothing is written (UG-16.2, UGD-7.1) | 1 |

### 3.5. Identity of cited sections, renumbering and confirmation

| Code | When | Exit |
|---|---|---|
| `E-CITE-STALE` | a cited node's lineage is followed exactly, or through a section move of the tree's Moves file, to another Address, or the Citation is written in a Former prefix (UGD-8.2); the Citation still names the old one, or nothing tells which section its line means since `HEAD`, or since a commit (UGD-8.3); or the Citation names a Provisional id the `map` of its Registry's Ledger holds, no other draft of the tree stating it (UGD-7.1); location = the Citation | 1 |
| `E-CITE-IDENTITY` | a cited node's lineage breaks and no confirmation or section move covers it (UGD-8.3); location = the Citation | 1 |
| `E-CITE-HISTORY` | a Citation's line was introduced before its readable boundary, the oldest commit of its Entry's chain from which every commit declares a configuration this build reads, in a commit whose configuration this build does not read, and no confirmation covers it (UGD-8.3); location = the Citation | 1 |
| `E-CITE-DROPPED` | a cited node's lineage ends at a section move to `-`: the section was dropped on purpose (UGD-8.3); location = the Citation | 1 |
| `E-RENUMBER-TARGET` | `fix renumber <from>=<to>`: `<to>` does not parse or does not resolve in the working tree, for every pair, a released `<from>`'s included, before any other refusal (UG-8.4, UGD-18) | 1 |
| `E-RENUMBER-SOURCE` | `fix renumber <from>=<to>`: `<from>` has no Citation refused `E-CITE-IDENTITY` (UG-8.4); or `<from>` is a released id whose last document `<to>`, which resolves, is not bound to, or a released id's segments its released content holds no node at, or whose released content this clone cannot read (UGD-18) | 1 |
| `E-REWRITE-FILTER` | an in-place rewrite (`fix`, `fix renumber`, the LSP door's rename, `registry move`'s link rewrites) of a working-tree file whose git conversion changes more than its line endings; nothing is written (UG-8.4) | 1 |
| `E-READDRESS-SOURCE` | `fix name <old name> <new name>`: `<old name>` has no Citation a staged tree refuses `E-CITE-NAME-RETIRED`, outside a history file (UG-12.4) | 1 |
| `E-READDRESS-TARGET` | `fix name <old name> <new name>`: `<new name>` is not an active name (UG-12.4) | 1 |
| `E-CONFIRM-STATE` | `fix confirm <address>…`: an Address does not resolve in the working tree, or none of its citations is refused `E-CITE-IDENTITY` with its lineage broken at that Address, nor `E-CITE-HISTORY` with a section at the boundary; names the first such Address in the order given, before any write (UG-8.4) | 1 |
| `E-MOVES-LINE` | a line of the Judged tree's `.tessera/moves` of no known kind, with another count of tab-separated fields (a git conflict marker included), a `draft` or `adopt` line naming no draft or candidate of the tree, or a `relink` line that is not an old one (UGD-9.3.7), whose Entry is bound at its recorded Locator, unless names changed hands (UGD-9.3.7), or retired, whose id was never granted or names no declared Registry, or whose path the tree does not hold, save a line whose path is that recorded Locator (UGD-9.1), or a drafted act whose id names no declared Registry, or a number of more than 4,300 digits (UG-8.4, UG-9.2, UGD-3); location = `.tessera/moves:<line>:1` | 1 |
| `E-MOVES-CONFLICT` | two `section` or `confirm` lines of the Moves file with one Address, title and body (a five-field `section` line agreeing on any body) and different target Addresses, or one target Address in another Entry under two titles, or two `relink` lines with one `<id>` and different paths, neither an old one (UGD-9.3.7), neither followed, as a union merge of two branches can leave them; `relink` while the Moves file relinks the Entry elsewhere; or `fix renumber` with a pair, `fix confirm` or `sync`, whose line would make such a conflict, before any write (UG-8.4, UGD-3); location = `.tessera/moves:<line>:1`, one finding per line, each naming the numbers of the other lines, the first five then `and <k> more`; or two drafted acts of one Entry or name at one generation the Ledger has not reached that state two acts (UGD-3) | 1 |
| `E-DRAFT-SHARED` | in a tree whose `.tessera/moves` holds the line `drafting`, a command whose own act writes a Ledger or a ref of the remote: an act with `--now`, `tessr sync --digest`, an applied `tessr ledger reset`, `tessr ledger purge` or `tessr setup clear`, an applied `tessr setup converge`, or a `tessr init` that would write in a Ledger already started; refused before it writes anything; location = the option or the command; `next:` the same act drafted, or to stop and tell the human (UGD-3) | 1 |
| `E-DRAFT-FINDINGS` | `tessr draft stop`, with `--plan`, `--digest` or neither, and `tessr sync` or `tessr sync --plan` in a tree that drafts, where the working tree, judged as the commit hook judges a staged tree, holds a finding a commit refuses, the unfinished ones included, less the Citations of the drafts the validation grants and the line `drafting` it deletes; location = the command, `next:` `tessr check`; nothing is granted, bound, recorded or written (UGD-3) | 1 |
| `E-MOVES-DRAFTING` | the line `drafting` of `.tessera/moves` in a tree that lands: a commit tree, the Default branch's included, and a staged tree on the Default branch or with `HEAD` detached, location = `.tessera/moves:<line>:1`, an unfinished finding in the working tree there; or `tessr draft start` on the Default branch, location = `tessr draft start`, its `next:` `to draft on a branch of your own: git switch -c <branch> && tessr draft start` (UGD-3) | 1 |
| `E-DRAFT-CONFLICT` | a drafted act of the Moves file (`retire`, `retire-name`, `release-name`, `restore`, `restore-name`) the Ledger contradicts: another act recorded at its generation, an Entry or a name that cannot take the act at it, a generation above the one the Ledger reaches, or a successor retired; location = `.tessera/moves:<line>:1`; the line is not read; or a drafted adoption, or a drafted row keyed by its text, whose path or key an Entry of the Ledger holds; location = the file (UGD-3) | 1 |

### 3.6. Names

| Code | When | Exit |
|---|---|---|
| `E-NAME-SHAPE` | a name breaks the name grammar: in a declaring row (C2), or given to `mint` or `adopt`, refused before any number is allocated (UG-12.1) | 1 |
| `E-NAME-DUPLICATE` | two declaring rows hold colliding names, or names of one Entry; a row holds names of two entries, a Registry's names among the rows (UGD-12) (C2); or a name `mint` or `adopt` would bind collides so in the working tree, or is given twice (UG-12.1) | 1 |
| `E-NAME-TAKEN` | a name to bind collides with a name the Ledger binds to another Entry, in any state; refused at bind time, against the head the binding builds on, never retried (UG-12.1); where this clone bound the name and no row it reads declares it, as after a mint whose connection was cut, `next:` gives the row to write | 1 |
| `E-NAME-UNBOUND` | a name the Ledger binds active is declared by no row of the Judged tree, and a Declaring file on its history declared it (C2, UG-12.1) | 1 |
| `E-NAME-UNREGISTERED` | a staged tree or commit declares a name no Ledger row binds (C3, UG-12.1) | 1 |
| `E-NAME-RELEASED` | a declaring row holds a name the Ledger records as released, which binds no Entry, and the Default branch's tree no longer declares it; `next:` merge the Default branch (C2, UG-12.4) | 1 |

### 3.7. Citations and links

| Code | When | Exit |
|---|---|---|
| `E-CITE-UNKNOWN` | a Citation names an id never allocated in its Registry (UGD-7.1); above the fetched counter of a clone of a remote, `tessr check` from the command line fetches the ledgers once and judges again, for the staged tree only when nothing else refuses it, and the message then says the ledgers were just fetched, its `next:` `correct the id`; where it does not fetch, or the fetch fails, the message names the fetched head and `next:` is `tessr system fetch && tessr check --fetched`, the run's `--tree` repeated and `--debt` added for a finding in a debt file, never `tessr mint`; in every case, a `did you mean: tessr brief <id>` line names each id one edit away from the cited number, its title under it (UGD-7.1); `tessr explain E-CITE-UNKNOWN` says where an id written as an example goes, a code span, a line of fixtures, `tessr:ignore <reason>`, and a file of test data, `citations.exclude` | 1 |
| `E-CITE-SECTION` | a Citation's Entry resolves, its segments did not resolve when the line was written and do not now (UGD-7.1); a Citation that resolved where it was written and was moved by a form change is `E-CITE-STALE` instead (UGD-7.1); the `next:` names a code span only when the token is the name of a tracked file, and in a file read whole says that no markup exempts a token | 1 |
| `E-CITE-PADDED` | a declared prefix's token whose number carries leading zeros, as many digits as its Registry's template pads to, outside markdown code and the two file-name exemptions; it cites nothing (UGD-8.2) | 1 |
| `E-CITE-WIDTH` | the same token padded to another count of digits than its Registry's template pads to, or in a Registry whose template pads none; it may cite another numbering, and `tessr fix` never rewrites it (UGD-8.2) | 1 |
| `E-CITE-SCOPE` | a Citation of another repository, `<scope>::<Address>`, names a Scope no `[scopes]` table of the configuration declares, or the repository declares no `project.scope` (UGD-8.2) | 1 |
| `E-SCOPE-UNFETCHED` | a read of `<scope>::<Address>` or `<scope>::<name>` names a declared Scope whose store was never fetched, or whose configuration at its tip this build does not read (UGD-8.2) | 1 |
| `E-CITE-PENDING` | a Citation names an Entry whose recorded file the Judged tree never held: minted or relinked on a branch that has not landed, or landed on the Default branch after the Judged tree's branch forked from it (UGD-7.1) | 1 |
| `E-CITE-NAME-NUMBER` | a number of the Global registry written outside markdown code; `next:` the name to write in its place, or the address to cite where an entry of another Registry succeeded it (UG-12.1); never ignored | 1 |
| `E-CITE-NAME-RETIRED` | a staged or committed name Citation of a retired name the Judged tree no longer declares and its history declared; it names the successor the Ledger records, or for a name retired with its Entry the Entry's chain, its `next:` `tessr fix name --plan`; a name nothing replaces says `with no successor`, and its `next:` is `write it as a common word, in lower case or in other words`, or `write it in other words` (UGD-7.1, UG-12.4); never ignored | 1 |
| `E-CITE-PROVISIONAL` | a staged or committed Citation names a Provisional id the Ledger's `map` does not hold, or a working-tree one that no draft of the working tree states (UGD-7.1); a staged one on a branch other than the Default branch is counted in the `notice[draft]` instead, when a draft of that tree states it (UGD-3) | 1 |
| `E-CITE-RELEASED` | a Citation names a released id (UGD-7.1, UGD-18) | 1 |
| `E-CITE-REMOVED` | a Citation names a removed Entry, from a place its Registry's Cite-from policy does not admit: an Entry removed from a Temporary registry (UGD-13), or a number a Durable registry's folder held in its history and no longer held when its Ledger was created, which that first adoption records removed (UGD-2); the message names the removing commit by its first 12 hexadecimal characters; for a Durable registry the `next:` also offers to list the citing file in `citations.history` (UGD-8.2) | 1 |
| `E-CITE-FROM` | a staged or committed Citation from a place the cited Registry's `shape.cited_from` does not admit; under a Temporary registry's default it is the rooted Citation (UGD-9, UG-14.4) | 1 |
| `E-LINK-TARGET` | a relative markdown link whose path is not tracked in the Judged tree (UGD-7.1, C5) | 1 |
| `E-LINK-ANCHOR` | a link's `#anchor` that its target does not hold (UGD-7.1, C5) | 1 |

### 3.8. `check`, the commit hook and ignored findings

| Code | When | Exit |
|---|---|---|
| `E-CHECK-LEDGER` | a declared Registry's Ledger ref is absent in the clone and is not judged as its initialisation (no Ledger shows a fetch, or the tree holds something its initialisation does not decide), so `check` cannot judge (UGD-7.2); `tessr check` from the command line fetches the ledgers once before it refuses (UGD-7.1); `resolve` and `brief` of an Address of that Registry refuse with the same finding, after the same fetch from the command line, and where no fetch shows the ledgers were fetched (the MCP door, a failed fetch) its `next:` is `tessr system fetch && tessr resolve <address>` (`brief` for `brief`), the read as typed (UGD-7.1); `tessr find` refuses with it too where the clone lacks a Ledger that the query needs (UGD-4.8.1), and so does `tessr system graph` or `tessr kb export` where the clone lacks the Global registry's (UGD-12.5.2) | 2 |
| `E-CHECK-SHALLOW` | `check` in a shallow repository or a partial clone, and in a partial clone each command that gives a number or writes, refused before any work, with the command that completes it; a clone fetched down to the Horizon is judged (UGD-7.2, UG-11.1) | 2 |
| `E-CHECK-BUMP` | a Judged tree changes the configuration's schema and also the Registry set, `citations.exclude`, a Document form, the `[allocator]`, `[project]` or `[scopes]` table or the identity baseline; or it moves from a schema no release has carried, and no identity baseline of the Desired state, the configuration as committed on the Default branch (UG-1.4), reaches the bump's tree (UGD-7.1) | 1 |
| `E-CHECK-BASELINE` | a Judged tree declares an identity baseline that is no first-parent commit of the Default branch, does not descend from the current one, whose own tree this build cannot judge, as one of an older schema, or whose own check gives a Citation with segments outside the records a lineage verdict (UGD-7.1) | 1 |
| `E-CHECK-START` | a Judged tree moves the Horizon back or removes its key, names no first-parent commit of the Default branch, lies beyond the identity baseline, names a commit whose check gives a lineage verdict, lies beyond a move, relink or removal no Ledger records, or moves it with anything else; `tessr setup horizon` refuses the first two before writing; `check --tree default` refuses a Default branch whose key is older than a Ledger's record (UG-18.5) | 1; 2 when the configuration, the ledgers and the witness of the clears record starts that are not one chain |
| `E-CHECK-DECLARE` | a Judged tree adds or removes a Registry, changes a kept Registry's title, names, description or prefix, changes `global.prefix` or adds a `[global]` table the Desired state lacks, and changes anything else in the configuration in the same commit (UGD-7.1): a declaration lands alone | 1 |
| `E-CHECK-FORM` | a tree whose configuration changes the Document form or Row form of a Registry it keeps, and anything else of the configuration alongside (UGD-7.1); location = `.tessera/registries.toml` | 1 |
| `E-CHECK-CONFLICT` | a markdown file of the Citation scope holds an unresolved git conflict, which no one code block holds whole: a line opening with exactly seven `<`, a later line of exactly seven `=`, then a later line opening with exactly seven `>` (UGD-7.1); in every tree; location = the `<<<<<<<` line, column 1; never ignored (UGD-7.3) | 1 |
| `E-CHECK-DEPTH` | a markdown file of the Citation scope holds more than 32 block quotes and list items, images, or parentheses of a link destination, inside one another (UGD-8.2.8.3); in every tree; location = the first such line, column 1, once a file; `expected` `at most 32 block quotes and list items, images, or parentheses of a link destination, inside one another`; `next:` `nest it less, or, if nothing in the file should cite, list it in citations.exclude and land that change on main first`; never ignored (UGD-7.3) | 1 |
| `E-CHECK-BINARY` | a `.md` file of the Citation scope holds a NUL in its first 8,000 bytes, so its citations are not read (UGD-8.2.8.4); in every tree; location = the line of the first NUL, column 1, once a file; `next:` `save the file as UTF-8 text with no NUL byte, or, if nothing in it should cite, list it in citations.exclude and land that change on main first`; never ignored (UGD-7.3) | 1 |
| `E-CHECK-RELOCATE` | a Judged tree relocates a Registry's storage and changes anything else in the same commit, or widens what its patterns leave unjudged, such as a `links.untracked` pattern added beside it (UGD-7.1): a relocation lands alone | 1 |
| `E-IGNORE-STALE` | an item of the Judged tree's list, `.tessera/ignore.toml`, whose finding the tree holds fewer times than its `count` (UGD-7.3) | 1 |
| `E-IGNORE-CODE` | an item of `.tessera/ignore.toml` names a code that cannot be ignored (UGD-7.3) | 1 |
| `E-IGNORE-DUPLICATE` | two items name one (`code`, `path`, `address`) (UGD-7.3) | 1 |
| `E-IGNORE-UNUSED` | a directive, `tessr:ignore` or `tessr:ignore-next-line`, whose line holds no Citation, name or link it would take out, or a `tessr:ignore-next-line` on the last line of its file (UG-8.7); location = the directive; a token in its own reason is never taken out; `next:` `remove the directive and its reason`; never ignored | 1 |
| `E-IGNORE-REASON` | a directive that takes something out and states no reason: after its word, on its line, nothing holds a letter or a digit (UG-8.7); location = the directive; `next:` `write the reason after the directive, on its line`; never ignored | 1 |
| `E-HOOK-TESSR` | a commit hook Tessera wrote finds no `tessr` on the PATH git gave it; printed by the hook itself, the commit or the merge refused, or, from `post-merge` and `post-rewrite`, the merge or the rebase made and not checked (UGD-7.3) | 1 |

### 3.9. Entry shapes

| Code | When | Exit |
|---|---|---|
| `E-SHAPE-SECTION` | a staged or committed Entry missing a required section, holding one twice, out of the declared order, empty, or holding an undeclared heading under `headings = "closed"` (UGD-14) | 1 |
| `E-SHAPE-FIELD` | a staged or committed Entry missing a required field, holding one twice, or holding a value that does not fit its kind or its `cites` (UGD-14) | 1 |
| `E-SHAPE-LINES` | a staged or committed Entry or section longer than its `max_lines` (UGD-14, UG-14.4) | 1 |
| `E-SHAPE-BYTES` | a staged or committed Entry, declared section or table row holding more bytes than its `max_bytes`, or a heading's own text, up to the next heading of any level, holding more than `section_max_bytes`; a line break counts as one byte (UG-14.3, UG-14.4, UGD-14.1.1) | 1 |
| `E-SHAPE-SECTIONS` | a staged or committed Entry holding more direct child sections than its `max_sections` (UGD-14, UG-14.4) | 1 |
| `E-SHAPE-COUNT` | a staged or committed tree holding more entries than `shape.max_entries` (UG-14.4) | 1 |
| `E-MINT-COUNT` | a mint into a Registry whose working tree already holds `shape.max_entries` entries; nothing is allocated (UG-14.4) | 1 |

### 3.10. `brief`, `explain`, the doors and the Prompt hint

| Code | When | Exit |
|---|---|---|
| `E-BRIEF-TERM` | the brief's argument is not an Address, and no name of the Global registry is it or has its slug; or the project declares no Global registry (UGD-4); its suggestions name addresses to ask for, never an answer, and its `next:` is the brief the reader meant, `tessr brief <address>` for one suggestion and `run the did you mean line that names what you meant` for several, never a mint; with none it lists the declared names, `tessr status <key>`, and for an error code, or a word `tessr explain` defines, `tessr explain <term>` in its place | 1 |
| `E-EXPLAIN-UNKNOWN` | `tessr explain`'s argument is neither a code of the build's catalog nor a word it defines, nor `cases` or the Address of a case or of a question it holds; its `did you mean:` lines name at most five commands to run, one a line, never an answer (for an Address, `tessr explain UC-<n>` when that case exists, else `tessr explain cases`), and its `next:` is `list every word and code tessr explains: tessr explain` | 1 |
| `E-LSP-RENAME` | an LSP rename on an id or a slug segment, or to a name that breaks the label shape or collides (UGD-5); returned as the request's `ResponseError` | 1 |
| `E-MCP-CLIENT` | the MCP client's name is not in the Desired state's `mcp.clients`, or no `[mcp]` table is declared (UG-6.4); location = `.tessera/registries.toml#mcp.clients`; `next:` names that file and the Default branch, then `git fetch` in a clone of a remote | 1 |
| `E-MCP-CLOSED` | the MCP door is closed in this clone by the kill switch (UGD-6) | 1 |
| `E-MCP-READONLY` | a request from the MCP door names a method and path that none of the door's rows of the endpoint table holds (UG-3.2, UGD-21) | 1 |
| `E-MCP-BOUND` | a bounded response, less its stamp and measured as ADR-12.2 states, exceeds `max_bytes` with every bounded field emptied, or a table row's unbounded fields exceed it (UGD-6) | 1 |
| `E-MCP-LAUNCH` | `tessr system mcp` launched without `--client`, or with a value outside `[A-Za-z0-9._-]{1,64}`, or with a `TESSR_MCP_CALL_LOG` the door cannot open, located at that variable; on a terminal, printed on standard error before any input is read; on a pipe, also the handshake's error, `-32000` (UGD-6 S1, UGD-6) | 1 |
| `E-MCP-RATE` | a `tools/call` would exceed `mcp.max_calls_per_minute` in a 60 s window of the door process (UGD-6 S2) | 1 |
| `E-HINT-READONLY` | a request carrying `X-Tessera-Door: hint` to any method and path but `POST /v1/hint`, the door's one row of the endpoint table, refused before it is queued (UGD-21); the hook door prints no diagnostic, and `tessr system hint --json` shows it | 1 |

### 3.11. Reset and purge

| Code | When | Exit |
|---|---|---|
| `E-RESET-CONFIRM` | a reset apply without the typed Registry name, with another name, or with nothing to reset (UG-18.1, UGD-18) | 1 |
| `E-RESET-MOVED` | the plan recomputed at apply differs from the confirmed digest, or the Ledger or the Default branch moved before the push landed; or a ref the plan listed was forced to another history before its fetch (UG-18.1, UGD-18) | 1 |
| `E-RESET-INCLUDE` | an `--include` names an object that is absent or is not a Ledger commit of this Registry (UGD-18) | 1 |
| `E-RESET-HISTORY` | the clone saw, or git still holds in it, grants that no joined history records (UGD-18) | 1 |
| `E-RESTORE-CONFIRM` | a restore apply without the typed Registry key, with another key, or with no digest (UG-9.6) | 1 |
| `E-RESTORE-MOVED` | the restore plan recomputed at apply differs from the confirmed digest, or the Ledger moved before the push landed (UG-9.6) | 1 |
| `E-RESTORE-STATE` | `ledger restore` of an active Entry or name, of a number or a name the Ledger never recorded, of a Released or a removed number, or of a Global entry whose retirement retired no name; `ledger restore --now` while the working tree drafts an act on what it returns (UG-9.6) | 1 |
| `E-RESTORE-UNBOUND` | `ledger restore` of a numbered Entry whose document the Default branch, just fetched, holds neither at its recorded path nor at a path it followed; `next:` the commit that puts the file back, in words where work of yours stands at that path, its landing, then the plan again (UG-9.6) | 1 |
| `E-RESTORE-TREE` | `ledger restore` of a name, or of a Global entry, that the working tree declares no row of; `next:` put the row back, then the plan again (UG-9.6) | 1 |
| `E-PURGE-CONFIRM` | a purge apply without the typed Registry name, or with another name (UG-18.1, UG-18.3) | 1 |
| `E-PURGE-MOVED` | the purge plan recomputed at apply differs from the confirmed digest, or a ref or the Default branch moved before the push; or a ref the plan listed was forced to another history before its fetch (UG-18.1, UG-18.3) | 1 |
| `E-PURGE-DECLARED` | `ledger purge` names a Registry the Desired state declares, the Global registry included (UG-18.3); `next:` `remove [registries.<key>] from the configuration on the default branch first, or reset it and keep it declared`, and for the Global registry `remove [global] from the configuration on the default branch first`, naming no guide section | 1 |
| `E-PURGE-PREFIX` | `ledger purge` names a Ledger that granted numbers and whose head records no prefix, so neither a floor ref nor the freed ids can be named (UG-18.3) | 1 |
| `E-CLEAR-CONFIRM` | `tessr setup clear` applied without the project's name typed, with another name, or without `--digest` (UG-18.6) | 1 |
| `E-CLEAR-MOVED` | `tessr setup clear` applied with a digest other than the recomputed plan's, or a ref or the Default branch moved before the push (UG-18.1, UG-18.6) | 1 |

### 3.12. The knowledge base

The codes of `tessr kb`, which exports one view of the repository's knowledge base at a commit, verifies and prints a
knowledge base file, and of an engine that serves an imported knowledge base. Nothing is written when an export is
refused.

| Code | When | Exit |
|---|---|---|
| `E-KB-POLICY` | the view policy file cannot be read, is no TOML, declares a key other than `schema` and `views`, or a `schema` other than 1; the view named is not declared; a view key is unknown or of the wrong type; `dangling` is no policy; `foreign_broken` is no policy; `repository` is no `https://` URL with a host and a path and no user information, query or fragment; an `include` or `exclude` string is no declared Registry key, declared name or Address of a declared prefix, selects a Global entry by its number, writes an Address's number padded (`ADR-003`, its `next:` naming `ADR-3`), or includes a section; an `open` scope is not declared, or declared `judged = false`; location = the view and the string or key, or the policy file | 1 |
| `E-KB-TREE` | `tessr kb export` without `--plan` of a tree that names no commit, `worktree` or `staged`: a file's stamp names a commit; `next:` export `--tree default`, `HEAD` or a commit | 1 |
| `E-KB-CHECK` | `tessr check` refuses the commit exported, under the same Ledger view and fetched scopes, with a finding other than a foreign Citation it refuses when the view declares `foreign_broken = "mark"`; `found` the number of findings, `next:` `tessr check --tree <commit>` | 1 |
| `E-KB-IDENTITY` | the repository has no fingerprint, so its file could not name it; `next:` `tessr system identity` | 1 |
| `E-KB-SCOPE` | a scope the view's `open` names, which the exported tree cites, was never fetched, so its open citations could never bind; `next:` `tessr system fetch`, or take the scope out of `open` | 1 |
| `E-KB-DANGLING` | a view whose `dangling` is `block` has citations that leave it: each is listed after the refusal, grouped as `--plan` groups them, and under `--json` in `groups`; `next:` the plan, then an `include` of their targets or another policy | 1 |
| `E-KB-RESIDUE` | something the view withholds stands in the file's text or fields where no Citation is cut (KBG-1.6.7): the path of a withheld file, or under `redact` an Address, a name or a title too; or a title a cut stands in whose words its heading line does not hold; each place is listed after the refusal, its root, its file and line or its field, and what was found, in four groups by what to do about it, and under `--json` in `residue`; `next:` the way out of the first place listed | 1 |
| `E-KB-CONFIRM` | at a terminal, `tessr kb export` named withheld titles, addresses or files that the text may still show and asked `write the file? [y/N]`, and the answer was not `y` or `yes`, or the input ended (KBG-1.4); no file is written; `next:` the same command with `--plan` | 1 |
| `E-KB-MEMBER` | `tessr kb verify`, `tessr kb text` or `tessr kb merge` of a file that cannot be read, is no zip archive, or is not exactly its members in order (five, or a merged file's `merge.json`, `README.md`, `bindings.jsonl` and each part's under `parts/<scope>/`), contiguous from byte 0: bytes before the first member or between members, a member not named, two members of one name, an archive comment, a data descriptor; a member whose declared size passes the load bound, `--max-load-bytes` or the trust file's `max_load_bytes`, 256 MiB by default, checked before it is inflated, naming the member and the bound; a member whose size in the zip differs from the manifest's, inflating stopped at the declared size; a member whose SHA-256 differs from the manifest's, or from `merge.json`'s in a merged file, naming it | 1 |
| `E-KB-FORMAT` | `tessr kb verify`, `tessr kb text` or `tessr kb merge` of a file whose first member is neither `manifest.json` nor `merge.json`, naming the member found, or whose manifest states no format this build reads, naming the number read and the number this build reads | 1 |
| `E-KB-REQUIRES` | the file's manifest `requires` a feature this build does not implement, naming it, or lists no `requires`; a key no required feature covers is read past | 1 |
| `E-KB-EXPECT` | `tessr kb verify --expect` of a file whose SHA-256 is another, naming both; checked before any member is read | 1 |
| `E-KB-SIGNATURE` | under a trust file, a part no pinned key verifies, naming the file and why: no signature beside it (`<name>.manifest.json.sig` in place of `.zip`), a signature no pinned key verifies (other bytes, another namespace than `tessera-kb`, a key no team pins or that is not Ed25519), or a key whose `scopes` leave out the part's scope; a file of the knowledge folder that `[files."<name>"]` marks `trusted = true` is read unsigned, its publisher `trusted` | 1 |
| `E-KB-TRUST` | the knowledge folder holds no trust file, or the trust file cannot be read, is no TOML, states no `schema = 1`, holds a key its schema does not declare at any level, a `[files."…"]` key that does not end `.kb.zip` (its `next:` naming the folder's file the key begins), a team with no `key`, a key line that is not Ed25519, a value of the wrong type, a `not_before` that is no `YYYY-MM-DD` date, a `max_load_bytes` that is no positive integer, or an `[mcp]` key or value the configuration's `[mcp]` table does not accept; location = the trust file and the line; nothing is served | 1 |
| `E-KB-STALE` | the part's commit date, `committed`, is a day before the trust file's `not_before`, naming both dates; the date is compared with the file's, never with a clock | 1 |
| `E-KB-READONLY` | over an imported knowledge base, a row that writes or reads a working tree, `check` among them: "this engine serves an imported knowledge base, which is read-only, and no repository is here"; `expected` `a clone of the repository`, `found` the knowledge folder, `next:` naming the part's repository from `tessr status`; for `check`, each part was judged at its export | 1 |
| `E-KB-EMPTY` | `tessr kb merge` of a folder that holds no `*.kb.zip` file; over a knowledge folder that serves no part, a row that reads one, `status` and the door's `import` excepted: `this knowledge folder serves no knowledge base file`, its `found` each refused file with its code, or `no *.kb.zip file`; `next:` `tessr kb merge <folder> --out <its parent>/merged.kb.zip`, which refuses with why, or to place a file and its `.sig` in the folder | 1 |
| `E-KB-ABSENT` | over an imported knowledge base, an Address, a section or a name the file holds no node or name for: `<argument> is not in this knowledge base: its repository never allocated it, or this file's view does not show it`, then, for each part the argument may name whose Registry of its prefix the file shows an Entry of, `; the highest <prefix> it holds is <Address>`, none for a name; `next:` naming `hint`, `find` and `list`. A Registry the file shows nothing of, named to `find` or `list`: `<argument> is no registry of this knowledge base: its repository never declared it, or this file's view shows nothing of it`; `next:` naming the registries the file shows, by key and prefix | 1 |
| `E-KB-IN-CLONE` | the door's `import`, or `tessr kb import` with no `--kb`, sent to a clone's engine, or `tessr kb merge` run with no folder inside a clone; `next:` `tessr kb import <file> --kb <folder>`, a door started with `--kb <folder>`, or `tessr kb merge <folder>` | 1 |
| `E-KB-MERGE` | files of the knowledge folder that cannot be served together: two parts of one scope, two parts of one identity the trust file does not mark `same_repository = true`, a scope a foreign Citation writes naming another part than its target, a rename naming no part, a `home` naming no part's scope, or two files whose cited digests of one node differ at one commit; naming the files. `tessr kb merge` refuses as a whole and writes nothing; the engine's import leaves out only the files named and merges the rest again, until a merge holds; a `home` whose part was left out refuses the merge, and nothing is served | 1 |
| `E-KB-AMBIGUOUS` | over a merged knowledge base, a bare argument several parts declare, with no `home` part declaring it: an Address whose prefix, a registry key, or a name several parts declare; its candidates, `<scope>::<argument>` for each, in the order of the scopes' bytes, with no title and no state, the same bytes whatever each part shows; `next:` to ask again with one of them | 1 |
| `E-KB-NO-PART` | over an imported knowledge base, an argument `<scope>::<argument>` whose scope no part has: `no part of this knowledge base has the scope <scope>`, naming the parts' scopes; `next:` to name a part by its scope | 1 |

### 3.13. `find`

| Code | When | Exit |
|---|---|---|
| `E-FIND-REGISTRY` | a query names no Registry and is no plan, or names a second one, a key the configuration does not declare, or a path; its `next:` lists the declared registries, and for a path names `grep` (UG-4.5) | 1 |
| `E-FIND-FIELD` | a predicate reads a name the Registry's Entry shape does not declare; its `next:` lists the declared fields with their kinds (UGD-4.8.3) | 1 |
| `E-FIND-VALUE` | a predicate compares with a value its name cannot hold: one outside the declared set, no calendar date, an Address of a Registry the field does not cite or of another repository's Scope, or no state | 1 |
| `E-FIND-OP` | a predicate uses an operator the kind of its name does not take; its `next:` lists those it takes | 1 |
| `E-FIND-WHERE` | a predicate is none of its three forms | 1 |
| `E-FIND-SECTION` | a `--section` names a section a closed Entry shape does not declare, or a filter of the Document form is written for a Registry of table rows (UGD-4.8.2) | 1 |
| `E-FIND-PATTERN` | a pattern is outside the dialect, or its expanded size passes 4,096 (UGD-4.8.4) | 1 |
| `E-FIND-RANGE` | a range of numbers does not parse, or `--offset`, `--max-results` or `--max-bytes` is outside its bounds | 1 |
| `E-FIND-KIND` | a `--kind` is none of `entry`, `heading` and `item` | 1 |
| `E-FIND-ORDER` | an `--order` is neither `rank` nor `address`, or asks for `rank` with no word to rank by | 1 |
| `E-FIND-QUERY` | a query holds words with `--regex`, `--any` with no word, an empty word, or an input of the wrong type | 1 |
| `E-FIND-BUDGET` | the query's patterns would read more than the work budget allows; refused before any pattern is matched (UGD-4.8.4) | 1 |

## 4. The engine's refusals in detail

The Windows rows below are what a native Windows run prints. Inside WSL, `tessr` runs as on Linux, and prints the
Linux rows.

**A write through a link, on Windows.** A link that stands in the clone is refused there as elsewhere. A program that
already runs on the machine, with the right to change the clone, can still swap a folder for a link at the instant of a
write, and lead it out.

**The step that finds the lock's holder.** No refusal names a pid. `E-ENGINE-VERSION` and `E-ENGINE-STOP` name the
step that lists the process holding this clone's lock, the lock path written with `/`. So does `E-ENGINE-UNREACHABLE`
when a directory stands in place of `engine.json` while an engine runs:

| Platform | `next:` |
|---|---|
| Linux and macOS | `end the process that holds this clone's engine lock, which this command names: lsof <lock path>` |
| Windows | `Resource Monitor (resmon), CPU, Associated Handles, searching engine.lock, lists the processes that hold an engine lock; end the one whose handle name is <lock path>` |

Resource Monitor writes handle names with `\`, so read the row's path across that one difference of separator.

On Windows, an `E-ENGINE-STOP` whose engine released its lock and still runs names the step that finds the process
holding the engine log, its path written with `/`: `Resource Monitor (resmon), CPU, Associated Handles, searching
engine.log, lists the processes that hold an engine log; end the one whose handle name is <log path>`.

**`E-ENGINE-EXHAUSTED` in full.** The engine answers it when the OS refuses a descriptor (`EMFILE`, `ENFILE`; on
Windows `WSAEMFILE`, the C runtime's `EMFILE`, or `ERROR_TOO_MANY_OPEN_FILES`), a process (`EAGAIN` from the spawn;
on Windows `ERROR_NO_SYSTEM_RESOURCES` or `ERROR_NOT_ENOUGH_MEMORY` from `CreateProcess`), or a thread (Python's
`can't start new thread`). The message is `the engine has no free descriptor, thread or process to serve the
request`; `expected` is `a free descriptor, thread and process`; `found` names the OS error and its name, the phase,
and the limits as the log line gives them (UGD-21). Its `next:` is one of two forms on each platform. For a read,
or a request refused before its operation began, each route ends on sending the request again:

| Platform | `next:` of a request sent again |
|---|---|
| Linux and macOS | `if a process you started holds the engine's connections: end it, then send the request again; if none does: raise the shell's limits with ulimit -n and ulimit -u, stop the engine so its next start inherits them, then send the request again: tessr system engine stop` |
| Windows | `if a process you started holds the engine's connections: end it, then send the request again; if none does: stop the engine, then send the request again: tessr system engine stop` |

For a side effect whose operation had begun, the state is read before the request is sent again:

| Platform | `next:` of a side effect begun |
|---|---|
| Linux and macOS | `if a process you started holds the engine's connections: end it; if none does: raise the shell's limits with ulimit -n and ulimit -u, then stop the engine so its next start inherits them: tessr system engine stop; then read the state before sending it again: tessr status && git status` |
| Windows | `if a process you started holds the engine's connections: end it; if none does: tessr system engine stop; then read the state before sending it again: tessr status && git status` |

A git process that cannot start for want of a descriptor or a process is this refusal, not `E-GIT`. The client never
sends such a request again on its own.

The engine also answers it when the disk has no room for a file it writes (`ENOSPC`, `EDQUOT`; on Windows
`ERROR_DISK_FULL` or `ERROR_HANDLE_DISK_FULL`). The file named keeps the bytes it had, and each file written before it
is whole. The refusal is located at `engine`. Its message is `the disk has no room for a file the request writes`;
`expected` is `room for the whole file`; `found` is `<path>: <OS error> (<its name>), <phase>`, `<path>` the file's
from the repository's root, `.git/tessera/engine.json` included, or whole where it lies outside that root. A command
whose engine has no room to start is refused the same way, `before the request was sent, which changed nothing`. Its
`next:` is the same on each platform:

| The request | `next:` |
|---|---|
| a read, or a request refused before its operation began | `free space on the disk that holds <path>, then send the request again` |
| a side effect begun | `free space on the disk that holds <path>, then read the state before sending it again: tessr status && git status` |

A git process that finds the disk full is `E-GIT`, git's words quoted. A file that cannot be written for a number
already granted is `E-SYNC-CONFLICT` or `E-MINT-WRITE`.

## 5. Git's store is damaged: start again in a new clone

A crash or a failing disk can leave a file of `.git` damaged: an object, a pack of objects, or a ref, the file that says
where a branch stands. `tessr` then says `E-GIT`, names what git cannot read, and gives no other answer. It repairs
nothing there. `git fsck` lists all that is damaged, and changes nothing. If it lists nothing, no file is damaged: run
the command again, with your remote in reach. If it is still refused, your clone was a partial one, and no branch
of the remote leads to that object any more: do the steps below, from a repository that holds it, such as a colleague's.

**Keep the old folder aside, and delete nothing in it.** Below, `../old` is that folder. For a linked worktree, it is the
main working tree. Run no `git gc` there.

What only the old folder holds:

| What | Step |
|---|---|
| The newest Ledger head that `tessr` saw, so that no number is given twice | 2 |
| Branches, tags, notes and stashes that you never pushed, a detached `HEAD`, with your drafted numbers | 3 |
| Files that you had not committed, there and in each linked worktree, and what was staged | 5 |
| With no remote, the ledgers | 6 |
| Your settings in `.git/config`, your own hooks and `.git/info/exclude` | 7 |
| The reflogs, and the commits that no branch holds | none: they stay in the old folder |

1. **Clone again beside the old folder**, from your remote or from a colleague's clone:

   <!-- replay: not run: a step on a damaged clone, which the replay does not have -->

   ```sh
   git clone <url> new && cd new
   ```

   If no other repository holds your history, start an empty one: `git init new && cd new`.
2. **Bring what `tessr` keeps for a clone, before you run it there.** The last line lets git read in the new clone what is
   damaged in the old folder, so damage in what you had pushed does not matter:

   <!-- replay: not run: a step on a damaged clone, which the replay does not have -->

   ```sh
   mkdir -p .git/tessera && cp ../old/.git/tessera/high-water.json .git/tessera/
   echo "$PWD/.git/objects" >> ../old/.git/objects/info/alternates
   ```

3. **Bring every ref, then each stash and each `HEAD`:**

   <!-- replay: not run: a step on a damaged clone, which the replay does not have -->

   ```sh
   git -C ../old for-each-ref --format='%(refname)' | while read r; do
     git fetch -q ../old "$r:refs/old/${r#refs/}" || echo "not brought: $r"
   done
   (git -C ../old stash list --format=%H
    git -C ../old worktree list --porcelain | sed -n 's/^HEAD //p') | while read id; do
     git fetch -q ../old "$id:refs/old/by-id/$id" || echo "not brought: $id"
   done
   ```

   Each is now under `refs/old/`. Take back those you want: `git checkout -B <branch> refs/old/heads/<branch>`, `git tag
   <tag> refs/old/tags/<tag>`, `git stash apply refs/old/by-id/<id>`. `git -C ../old stash list --format='%H %s'` says
   which stash has which id.
4. **For each `not brought`, each `ignoring broken ref`, and where git stops**, look for what `git fsck` says in `../old`, do what the table
   says, and run step 3 again:

   | `git fsck` says | Do this |
   |---|---|
   | `refs/heads/<branch>: invalid sha1 pointer 0000…` | fetch the commit by its id, `git fetch ../old <id>:refs/old/heads/<branch>`. The last line of `../old/.git/logs/refs/heads/<branch>` gives it, the second id |
   | `multi-pack-index`, or `invalid sha1 pointer` with a true id for many branches at once | move the file `multi-pack-index`, if there is one, out of `../old/.git/objects/pack`: git does not need it. Then do the next row for a `.pack` that has no `.idx` |
   | `Packfile index for … hash mismatch`, or a `.pack` stands there with no `.idx` | move the `.idx` out of that folder, if there is one, then write it again: `git -C ../old index-pack <full path of the .pack>`. If git refuses, the pack is damaged too: put the `.idx` back, and go to the last row |
   | `not a git repository`, though `../old/.git` is there | write `ref: refs/heads/main` in `../old/.git/HEAD`. If no branch was checked out, the last line of `../old/.git/logs/HEAD` gives its commit, the second id: fetch it by that id |
   | anything else: a commit or a file that you never pushed is lost | fetch the last commit before it, by its id: `git -C ../old log <branch>` lists them. If that one stops too, take the one before |

5. **Copy your files** from the old folder and from each linked worktree: those that you had not committed, and those of a
   lost commit. This writes each file as it was staged, in a folder beside: `staged/1` for the old folder, then one for each
   linked worktree, in the order of `git -C ../old worktree list`:

   <!-- replay: not run: a step on a damaged clone, which the replay does not have -->

   ```sh
   git -C ../old worktree list --porcelain | sed -n 's/^worktree //p' | { n=0; while read -r at; do
     n=$((n+1)); git -C "$at" checkout-index -a --prefix="$PWD/../staged/$n/"
   done; }
   ```

   For a file as a lost commit or stash held it, try `git -C ../old show <id>:<path>`.
6. **With no remote**, bring the ledgers too, since they are nowhere else. The last line has the old clone give no more
   numbers:

   <!-- replay: not run: a step on a damaged clone, which the replay does not have -->

   ```sh
   git fetch ../old 'refs/tessera/*:refs/tessera/*'
   echo "$PWD" > ../old/.git/tessera/left
   ```

   If the first line stops at a damaged ledger, fetch it by its id as above, to `refs/tessera/alloc/<registry>`: `ledger`
   in `.git/tessera/high-water.json` is that id.
7. **Copy your settings and your own hooks, then run `tessr setup hooks` and `tessr check`.**

**One case can still give a number twice.** Someone set a Ledger back by hand on the remote, and in your old clone git
alone had fetched its last head: `tessr` never read it. Nothing in the new clone shows that head, so its numbers are
given again, unless they landed. To avoid it, start above every number that was given, 40 here: `tessr ledger reset
decisions --floor 40 --plan`, then the same command with `--confirm decisions --digest <that plan's digest>` in place of `--plan`
(UGD-18.9). The next mint gives 41.
