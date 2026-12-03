# Token fixture

DEC-1 beside DEC-11 in one line.
XDEC-1 is not a citation, nor DEC-1x, nor dec-1, nor DEC-1_.
A sentence ends with DEC-1.
Parenthesised (see DEC-11).
A section at the end of a sentence: DEC-1.context.
Nested: DEC-1.options.option-a, then DEC-1.options.option-b; and DEC-1.d4!
A file name in prose: DEC-11.md is a section citation.
A file name in code: `DEC-11.md` is an example.
Inline code `DEC-1.context` is an example, but DEC-1.context after it is not.
Double ticks ``DEC-1 and DEC-11`` stay examples.

```text
DEC-1.context in a fenced block
```

    DEC-1.context in an indented block

<div>
DEC-1.context in a raw HTML block
</div>

| Address | Use |
|---|---|
| DEC-1.context | a citation in a cell |
| `DEC-1.context` | an example in a cell |
| `a\|b` DEC-11 | an escaped pipe in a code span |

- DEC-1.options.option-a in a list item.
- A trailing hyphen DEC-1- still cites DEC-1.
> Quoted DEC-11.

Lowercase prefix dec-11 and digit-led 1DEC-1 are not citations.
Leading zero DEC-01 is read as its number.
Provisional DEC-draft-abc123-2 is a token.
Unicode boundary éDEC-1 is a citation (é is not an ASCII letter).
Underscore before _DEC-1 is not a citation.
Dotted end DEC-1.options. ends the sentence.
Two segments DEC-1.options.option-b.
Last line DEC-1.context
