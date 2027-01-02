# UG-16 — Changing a Registry: file names, forms and moves

This chapter is for the day a Registry changes: its files must be named differently, moved to another folder,
addressed by your own labels, or dropped. Every number is kept through each of these.

In depth: UGD-16 (templates, slugs, portable names; removing a Registry, the three migrations).

## 1. How files are named

A Registry's file-name template says where a document's number sits in its file's name. Tessera reads it both ways:
it finds the number in each file already there, and it names each file `tessr mint` creates.

<!-- replay: not run: a key the reader writes -->

```toml
file_name = "{PREFIX}-{n:03}-{title}.md"
```

The fields are `{n}` or `{n:0W}` for the number, padded to W digits, `{title}` for the slug of the title, and
`{PREFIX}`. A template has exactly one number field, keeps a literal between the number and the title, and ends with
`.md`. A template that breaks a rule is refused, and the message names the rule.

A slug longer than 60 characters is cut to its leading words that fit in 60, so `tessr mint` never writes a longer
title field; the document's heading keeps the whole title.

The padding is in the file name only: `DEC-001-use-postgres.md` is `DEC-1`. A file whose name states its number
another way than the template writes it is refused `E-FORM-NAME`: rename it, or declare a template that fits. A name that
holds a number where the template looks for none, as `adr002-x.md` does, is left aside until you say whose the number is
(UG-15.4).

Retitling a document leaves its file name alone. To rename the file after the new title, `git mv` it in a commit of
its own.

## 2. Renaming or moving every file

<!-- replay: not run: a synopsis -->

```
tessr registry move <registry> [--path <path>] [--template <template>] [--plan]
```

It moves a Registry's files to another folder, under another template, or both, and keeps every number. It rewrites
the configuration and the relative links to the moved files. No Citation is rewritten, since an Address names a
number and never a path. Commit what it writes together with the configuration, in one commit. It ends with `next:
tessr setup agents` when the files written for your agents name the old place.

## 3. Addressing your own labels

With nothing declared, a section is addressed by the slug of its heading (UG-8). When your documents carry labels of
their own, such as `## 1 Frames`, `### 1.1 Header` and `- D1. The header is 8 bytes.`, declare a Document form and the
labels become the addresses:

<!-- replay: not run: a configuration the reader writes -->

```toml
[registries.spec.document]
kind = "markdown"

[[registries.spec.document.labels]]
on = "heading"
shape = "number"
syntax = "{label} "
required = true

[[registries.spec.document.labels]]
on = "item"
shape = "code"
syntax = "{label}. "
scope = "parent"
```

A paragraph can carry a label too: a rule `on = "paragraph"`, shape `code` and syntax `"{label}. "` makes each
paragraph opening on `D3. ` a node of the section it stands in, addressed `<id>.D3`. A paragraph in a list or a quote
is none. The rule adds nodes and moves no other Address, and it is never `required`.

Under a declared form the labels are the only addresses of a document. Changing form changes addresses, so:

1. add the label rules, and run `tessr setup validate --worktree`;
2. run `tessr registry migrate <registry> --plan`. When it covers your change, it shows the documents and every
   Citation it would rewrite: apply it without `--plan`. Otherwise it refuses `E-MIGRATE-FORM`;
3. in that case run `tessr check`, then `tessr fix`, which rewrites each Citation whose Address moved;
4. commit the declaration and the rewritten files together, and nothing else of the configuration.

`tessr registry migrate` writes three changes for you: a label on every heading of a Registry that had none, a change
of label syntax, and the move of a directory Registry into one file of heading rows. The last has no inverse but a
revert.

## 4. Changing a prefix

You may change `prefix` freely until the Registry has given a number. After that it never changes:
`tessr check` refuses the edit, `E-CONVERGE-PREFIX`. Write the old prefix back, and nothing is lost.

If you do want ids under another prefix, they belong to another Registry. Your documents move there and keep their
numbers. To go from `DEC` to `LAW`, make one commit that does all of this:

1. Declare `[registries.law]`, with the prefix `LAW` and a folder of its own. Keep `[registries.decisions]`.
2. Move each document: `git mv docs/decisions/DEC-1.md docs/laws/LAW-1.md`.
3. Write `LAW-1` in place of `DEC-1` in your text, with your editor. No command does this for you. Leave out the files
   that are history, and your code where `DEC-1` is no id.
4. End each old id: `tessr retire DEC-1 --force --reason "now LAW-1"`.

Run `tessr check`, and land the commit. Then the owner of these numbers runs `tessr setup converge --new-ledger law`. It
gives each document the number that its file name states, so the next one is the number after your last. Run `tessr
sync`, and commit what it writes.

An id that you forgot still answers, as `retired`, with your reason. When none is left, drop `[registries.decisions]`
(section 5).

## 5. Dropping a Registry

Removing a Registry's tables from the configuration deletes nothing: its Ledger stays on your remote. While it still
holds a document that is not retired, every command that converges refuses `E-CONVERGE-REMOVED`.

So retire each of its documents first, land that and run `tessr sync`, then remove its tables. Its numbers and its
prefix stay taken: declared again under its key, the Registry goes on counting.

Tables removed by mistake are put back with git: the Ledger was not touched.

More: `tessr help registry move`, `tessr help registry migrate`, `tessr explain UC-2.10`, `tessr explain UC-7.7`.
