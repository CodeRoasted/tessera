"""The long messages of the prompt hint's cases, written from a recipe: `{"kind", "characters", "seed", "corpus"}`.

A recipe stands in a case file in place of its text, which reaches 300 000 characters; one recipe gives one text, on
every machine. The kinds:

- `typed`: what a person types, sentences of everyday English in paragraphs and lists, a word misspelt here and there,
  and every few sentences an Address, a declared name, a title or a quoted word of the repository;
- `none`: the same with nothing of the repository in it;
- `end`: `none`, whose last words are the only Address;
- `pasted`: the repository's own sentences, no two alike until all are used, an Address every third;
- `log`: a program's output, with paths, hexadecimal, and spans shaped like an Address that are none."""

from __future__ import annotations

import random
import re
import threading
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from make_cases import Corpus

LENGTHS = (100, 2_000, 10_000, 32_000, 100_000, 300_000)
"""The characters of the messages the contract names."""
KINDS = ("typed", "none", "end", "pasted", "log")
HYPHEN = "§"
WHO = """my sister|the woman next door|our old teacher|the driver|a friend of mine|the cook|her uncle|the whole family|
nobody at home|the gardener|a small boy|the shopkeeper|my colleague in Lyon|the plumber|their dog|the band|everyone I
asked|the nurse|a tall man|our landlord|the baker downstairs|the twins|his grandmother|the postman""".replace("\n", " ").split("|")
DID = """wants to paint|forgot to water|keeps talking about|would like to sell|is still looking for|cannot find|
borrowed|never liked|spent the summer with|has already washed|laughed at|bought|dropped|is going to cook with|
photographed|dreams of|gave away|hid|found|will be proud of|is tired of|asked me about|sings to""".replace("\n", " ").split("|")
WHAT = """the blue bicycle|two loaves of bread|a very old piano|the tomatoes|my winter coat|the garden fence|that silly
hat|the kitchen chairs|a jar of honey|the train to Marseille|her birthday cake|the broken umbrella|a bag of oranges|
the neighbour's cat|three pairs of socks|the swimming pool|a wooden spoon|the last strawberry|his guitar|the beach
towels|a letter from Rome|the sunflowers|some warm soup|the rain""".replace("\n", " ").split("|")
WHEN = """before breakfast|on Sunday|although it was snowing|while I slept|every single evening|without telling me|
because of the heat|and I have no idea why|as far as I remember|in the back yard|at least twice a week|during the
holidays|for no money at all|with a big smile|if the weather stays nice|after a long walk|and that made me happy|
until midnight|near the river|just like last year""".replace("\n", " ").split("|")
LEVELS = ("INFO", "WARN", "DEBUG", "ERROR")


def _sentence(draw: random.Random) -> str:
    text = " ".join(draw.choice(words).strip() for words in (WHO, DID, WHAT, WHEN))
    if draw.random() < 0.15:
        at = draw.randrange(1, len(text) - 1)
        text = text[:at] + text[at + 1] + text[at] + text[at + 2:]
    end = draw.choice((".", ".", ".", "?", "!", ",", "..."))
    return (text if draw.random() < 0.3 else text[0].upper() + text[1:]) + end


def mention(draw: random.Random, held: Corpus, names: list[str]) -> str:
    """A sentence that names something of the repository, as a person writes it: whole, cut, recased or misspelt."""
    ids = sorted({entry for each in held.ids.values() for entry in each})
    one = draw.choice(ids)
    name = draw.choice(names) if names else one
    title = draw.choice(held.titles) if held.titles else name
    at = draw.randrange(1, max(2, len(name) - 1))
    return draw.choice((
        f"what does {one} say about it?", f"I think {one} and {draw.choice(ids)} disagree.",
        f"see {draw.choice(held.sections)[1]}, please.", f"compare {one.lower()} with {one}99.",
        f"is the {name} right?", f"look at `{name[:at] + name[at + 1:]}` first.", f'they call it "{name}" there.',
        f"we said \"{title}\" last week.", f"the part on {title} is wrong.",
        f"and {' '.join(title.split()[:3])} too.", f"I read {re.sub('-', '-0', one)} again."))


def _logged(draw: random.Random, held: Corpus) -> str:
    ids = sorted({entry for each in held.ids.values() for entry in each})
    path = draw.choice(sorted(held.texts))
    return draw.choice((
        f"2026-12-{draw.randint(1, 28):02}T{draw.randint(0, 23):02}:{draw.randint(0, 59):02}:07Z "
        f"{draw.choice(LEVELS)} worker-{draw.randint(1, 64)} took {draw.randint(1, 9000)} ms",
        f'  File "/srv/app/{path}", line {draw.randint(1, 900)}, in run_{draw.randint(1, 99)}',
        f"commit {draw.getrandbits(160):040x} ({path})", f"    raise HTTP-{draw.randint(400, 599)}(\"{draw.choice(held.common)}\")",
        f"ERR-{draw.randint(1, 99999)}: `{draw.choice(held.common)}` is not \"{draw.choice(held.common)}\" [UTF-8]",
        f"| {draw.choice(held.common)} | {draw.random():.6f} | {draw.choice(ids)} |"))


def message(kind: str, characters: int, seed: str, held: Corpus, names: list[str]) -> str:
    """A message of `kind`, `characters` characters long."""
    draw = random.Random(f"{seed} {kind} {characters}")
    parts: list[str] = []
    size = 0
    pasted: list[str] = []
    end = ""
    if kind == "end":
        ids = sorted({entry for each in held.ids.values() for entry in each})
        end = f" So start with {draw.choice(ids)}"
    count = 0
    while size < characters:
        if kind == "pasted":
            if not pasted:
                pasted = draw.sample(sorted(set(held.sentences)), len(set(held.sentences)))
            piece = pasted.pop() if count % 3 else mention(draw, held, names)
        elif kind == "log":
            piece = _logged(draw, held)
        elif kind == "typed" and count % 6 == 1:
            piece = mention(draw, held, names)
        else:
            piece = _sentence(draw)
        if kind == "log":
            join = "\n"
        elif count % 9 == 8:
            join = draw.choice(("\n\n", "\n\n", "\n- ", "\n1. "))
        else:
            join = " "
        parts.append(piece + join)
        size += len(piece) + len(join)
        count += 1
    return "".join(parts)[:characters - len(end)] + end


class Prose:
    """The text of each recipe, over the repositories of one `fixtures.json`; what a corpus holds is read once."""

    def __init__(self, fixtures: Path, corpora: dict[str, Any] | None = None):
        self.fixtures = fixtures
        self.corpora = corpora if corpora is not None else {}
        self.lock = threading.Lock()

    def text(self, given: Any) -> str:
        """`given` itself; `{"text", "times", "then"?}`, a text repeated and what follows it; or a recipe's message."""
        if isinstance(given, str):
            return given
        if "times" in given:
            return given["text"] * given["times"] + given.get("then", "")
        with self.lock:
            if given["corpus"] not in self.corpora:
                from make_cases import corpus
                self.corpora[given["corpus"]] = corpus(given["corpus"], self.fixtures)
        lead, last = given.get("lead", ""), given.get("last", "")
        body = message(given["kind"], given["characters"] - len(lead) - len(last), given["seed"],
                       self.corpora[given["corpus"]], given.get("names", []))
        return lead + body + last
