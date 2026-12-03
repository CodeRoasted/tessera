---
name: tessera-map
license: MIT-0
description: Map an existing documentation set onto Tessera registries without changing a document. Use when a repository has numbered or unnumbered documents (decision records, design notes, specifications, roadmap) that Tessera should make addressable.
---

# Tessera: map an existing documentation set

You choose with the human what a detector cannot invent, and show the human what Tessera would do. Every declaration comes from `tessr setup declare`, and every form from its detection: you never write the configuration by hand, never adopt, never commit, and never edit a document.

1. Survey the repository's documentation folders, including folders `tessr init` does not recognise. For each set of documents that belong together, in one folder, agree with the human on a registry key and an address prefix: the key is permanent and the prefix is taken for good once the registry's ledger exists. These are the parts a detector cannot invent.
2. Run `tessr setup declare <folder> --key <key> --prefix <PREFIX> --plan` for each folder (`--title` names the registry, which is otherwise named after its key). It prints the declaration it would append to `.tessera/registries.toml`, with the file-name template, the `exclude` patterns and the document form it proposes from the files themselves. Show the human the diff and the coverage lines.
3. Once the human accepts the proposal, run the same commands without `--plan`: the human runs them, or you do on their word. Declare every folder before anything is committed: the declarations land in one commit.
4. When the output holds `rename:` lines, show them: the `next:` line asks the human to run each one first. When a refusal prints a `next:` line, show it as printed.
5. Show the human the `next:` line the last declaration printed. It commits the configuration, lands it on the default branch, where `tessr adopt` reads it, then adopts the documents of every folder declared. Adoption changes no document: it records each file's path in its registry's ledger. The commit hook passes that commit: a document stays unregistered until it is adopted. The human runs that line.
6. To revise the proposal for a registry already declared, run `tessr setup detect <registry> --plan` and show it. When it prints `next: tessr registry migrate <registry> --plan`, run that plan and show it: the human applies it before the configuration lands.
