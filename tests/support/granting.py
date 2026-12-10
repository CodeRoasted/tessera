"""The allocator's mint driven in-process on one Registry (`mint_in`), as a test of its write protocol drives it."""

from __future__ import annotations

from tessr.config.config import Registry
from tessr.registries.allocator import Allocator, Minted, Wanting


def mint_in(allocator: Allocator, registry: Registry, titles: list[str]) -> list[Minted]:
    """`allocator.mint` of `titles` in `registry` alone, its first refused title raising `TitleRefused`: the numbers
    granted, in order."""
    return allocator.mint({registry.key: Wanting(registry, titles)})[registry.key].minted
