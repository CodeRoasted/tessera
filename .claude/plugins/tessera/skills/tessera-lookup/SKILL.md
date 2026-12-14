---
name: tessera-lookup
license: MIT-0
description: Look up what this repository declares about an address (`PREFIX-n`, or `PREFIX-n.section` for a section) or a declared name before citing it or acting on it. Use when a document cites an entry you have not read, or when you need a term's definition.
---

# Tessera: look up an address or a name

With the `tessera` tools present, call `hint` first, with the user's message as `text`: it returns the declared addresses and names the message mentions, each with its title, never a document's text. Then call `brief` on the addresses it returns. In a shell, `tessr brief` and `tessr resolve` below do the same. Never invent an id: cite only an address that `hint`, `find`, `list` or `brief` returned, or that `resolve` accepted.

- Ask for the short brief first: the MCP door's `brief` tool with `short` true, or `tessr brief <name or address> --short` in a shell. It gives a map: a document's outline, each addressed heading with its lines and size, or the addresses a row cites, each with its path and lines; and what cites it as counts, with the commands that list them. An argument that is not an address is looked up only among what the project declares: its global registry's names and aliases; one that matches none is refused, never guessed.
- The short brief is where to read, not what to answer: read the lines that hold what you were asked, by path and line range, before you answer. Read more through the MCP door, which bounds every answer: its `brief` tool without `short` gives the node's full text and its neighbours, and with `list` one list of them, page by page from a truncation record's `next_offset`. `tessr brief` in a shell prints the long brief whole, which no bound cuts; there, read one list with `--list` and `--offset`.
- `tessr resolve <address>` prints the file, line range and byte range of one address, or refuses it with its error code and a `next:` line.
- This plugin's language server reports the errors `tessr check --tree worktree` finds in every file open to it and every changed file (a citation of an id never allocated, of a section that does not exist, of an entry not landed). Fix each with its `next:` line; there are no warnings.
- Never invent an id: `tessr mint <registry> "<title>"` allocates one, and `tessr mint <global key> "<name>"` declares a name.
- Before you mint or end anything in a shell, draft, unless the human told you not to: run `tessr status`, and if it prints `drafting: off`, run `tessr draft start` and do what its `next:` line says. Only the human validates a draft.
