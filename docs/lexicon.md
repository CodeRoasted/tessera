# Lexicon

The names of other products and techniques that Tessera's specifications use. This file is one of the two declaring
files of the project's Global registry, `lexicon` (`[global]` in `.tessera/registries.toml`, prefix `TERM`, title
"Names"); the other, `src/tessr/manual/words.md`, ships with `tessr` and declares the names the command line uses.
Each row declares one Global entry: its primary name in the Name column, its aliases in the Aliases column, every name
bound in the Registry's Ledger to the Entry's number `TERM-<n>`. Writing a declared name in prose, in its case and as a
whole word, cites that Entry. `tessr brief <name>` prints what the repository declares about it, and `tessr mint
lexicon "<name>" [--alias <name>]…` declares a new one.

| Name | Aliases | Meaning |
|---|---|---|
| RAG |  Retrieval-Augmented Generation | Retrieval-augmented generation: text chunks retrieved by similarity, often embeddings, and injected into a model's context; GraphRAG and LightRAG build their graph with a model. Tessera's anti-model: it answers by declared Address and Citation, the same bytes for the same tree, refuses what does not resolve, and holds nothing a model wrote. |
