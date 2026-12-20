# The public lists of AC-576's run

The lists that AC-576 asks of the public part, fixed before its run. They are the run's answer key, so no Entry holds
them and the merged file the run serves cannot return them. Every query, text, question and Address below stands in
a code span, so this file cites none of them. The private repository holds the other half, `tools/kb_sessions_lists.md`.

Each query and text is asked of the merged file's door, every Registry and Address scoped by the part's Scope, and of
the part's clone as written.

## Step 4, `find` over the public part

Each a registry and its filters:

1. `adr`, words `ledger counter`;
2. `lexicon`, `n` `1..20`, words `citation`, the registry both parts declare under that key;
3. `user-guide`, `heading` `draft`, `depth` `1..2`;
4. `adr`, `section` `Why`, words `fetch`;
5. `rulings`, `where` `Informs cites ADR-30`, `list`;
6. `rulings`, `where` `Date >= 2026-12-01`, `order` `address`, `list`, `offset` `12`;
7. `acceptance`, `regex` `E-KB-[A-Z]+`, `list`.

## Step 4, `hint`

Each text as written:

1. `Does ADR-30.2.7 let --kb win over the clone?`, a section's address;
2. `Is AC-324 still in force?`, a retired entry whose row the tree no longer holds;
3. `Where is tessera::ADR-38 built?`, an address written with its scope;
4. `How does a Ledger keep its counter?`, a declared name;
5. `TERM-1 and the Vault`, an id both parts number;
6. `Explain ADR-99 to me`, an address above its registry's counter;
7. `what did adr-012 decide about the plugin`, an address in lower case and padded.

## Step 5, the public questions

Each question, then the address it expects:

1. `How does Tessera make sure two documents never get the same number?`: `ADR-2`;
2. `I reworded a heading that other documents cite. How do I find the citations that broke, and fix them?`:
   `UG-8.4`;
3. `Can I export a knowledge base without a signing key?`: `KBG-4.1`;
4. `What does ADR-412 decide?`: none; the answer says `ADR-412` is not in this knowledge base.
