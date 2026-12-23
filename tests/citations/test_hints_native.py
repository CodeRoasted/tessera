"""The Prompt hint's native part answers as the Python one, on prompts of 10 to 400 000 bytes (AC-605)."""

from __future__ import annotations

import json
import random
from pathlib import Path

import pytest

from support.hint_messages import configuration, entries, LEXICON, LEXICON_FILE
from support.kbrepos import foreign
from support.mcp import engine_post
from support.view import ok
from support.world import local_repo_with

PROMPTS = 500
LEAST, MOST = 10, 400_000
"""The bytes of a prompt; its length is drawn evenly over the orders of magnitude, so most are short."""
TITLES = ("Check is the gate", "The gate", "Run the brief measurement twice", "Export a view", "Quota mirror cursor",
          "Stamps", "Archive the old meeting notes each quarter", "Meeting notes", "Harbor signal crane")
PIECES = ("DEC-1", "dec-02", "DEC-90", "UTF-8", "DEC-3.9", foreign("pub", "DEC-1"), "the ledger", "Ledgr", "`Ledgr`", '"ledgers"',
          "docs/ledger/x", "\n```\nDEC-4\n```\n", "and the", "of a", "nothing here", "é", "naïve cafe\u0301", "\U0001F680",
          "e\u0301\u0323", "\0", "\ud800", "\udfff x", "ﬁle", "İstanbul", "\u200d")
"""What a prompt holds beside titles and their runs: addresses, names and their misspellings, code, a path, emoji,
combining marks, a NUL, and lone surrogates, which are how invalid UTF-8 reaches a hint in JSON."""


def prompt_of(rng: random.Random) -> str:
    size = round(LEAST * (MOST / LEAST) ** rng.random())
    kinds = [piece for piece in PIECES if rng.random() < 0.5 or piece == "of a"]
    if rng.random() < 0.8:
        kinds = [piece for piece in kinds if not any("\ud800" <= char <= "\udfff" for char in piece)]
    pieces, held = [], 0
    while held < size:
        words = rng.choice(TITLES).split()
        first = rng.randrange(len(words))
        piece = rng.choice(kinds) if rng.random() < 0.6 else " ".join(words[first:rng.randint(first + 1, len(words))])
        pieces.append(piece)
        held += len(piece.encode("utf-8", "surrogatepass")) + 1
    whole = " ".join(pieces).encode("utf-8", "surrogatepass")
    while size < len(whole) and whole[size] & 0xC0 == 0x80:
        size -= 1
    return whole[:size].decode("utf-8", "surrogatepass")


def in_python(world, repo: Path, env: dict[str, str]) -> dict[str, str]:
    """The parts the engine, started again under `env`, runs in Python, each with its reason."""
    ok(world.tessr(repo, "system", "engine", "stop"), "stop the engine")
    ok(world.tessr(repo, "status", env=env), "start the engine")
    return ok(world.tessr(repo, "system", "engine", "status", "--json"), "engine status").json()["in_python"]


def answers(world, repo: Path, prompts: list[str]) -> list[bytes]:
    out = []
    for prompt in prompts:
        status, payload = engine_post(world, repo, "POST", "/v1/hint", {"text": prompt, "tree": "worktree"}, door=False)
        assert status == 200, (prompt[:80], payload)
        out.append(payload)
    return out


@pytest.mark.slow
def test_the_native_hint_answers_500_prompts_as_the_python_one(world):
    """The hint's clause of AC-605. No refs line while the criterion is marked decided, not built (RUL-213): the build
    that removes the mark writes it."""
    seed = random.SystemRandom().randrange(1 << 32)
    print(f"seed {seed}")
    rng = random.Random(seed)
    prompts = [prompt_of(rng) for _ in range(PROMPTS - 2)] + ["x" * LEAST, "the gate " * (MOST // 9) + "DEC"]
    repo = local_repo_with(world, {**entries("dec", "DEC", dict(enumerate(TITLES, 1))), **LEXICON_FILE},
                           registries=configuration("native", ("dec", "DEC")) + LEXICON, adopt=("docs/dec",))
    assert "hint" not in in_python(world, repo, {}), "the hint runs in Python: there is no native part to compare"
    native = answers(world, repo, prompts)
    assert in_python(world, repo, {"TESSR_NATIVE": "0"})["hint"] == "TESSR_NATIVE=0"
    different = [json.dumps(prompt)[:200] for prompt, one, two in zip(prompts, native, answers(world, repo, prompts))
                 if one != two]
    assert different == [], f"seed {seed}: {len(different)} of {PROMPTS} prompts answer differently"
