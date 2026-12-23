"""The longest tests first, one to each pytest-xdist worker, so no worker runs them back to back."""

from __future__ import annotations

from collections.abc import Sequence
from itertools import islice
from typing import Protocol

LONGEST = (
    "tests/registries/test_allocator_concurrency.py::test_ac8_two_clones_two_branches",
    "tests/engine/test_engine_limits.py::test_ac244_a_churning_flood_at_the_limit_writes_one_line_about_its_shortage_a_minute",
    "tests/system/test_dogfood.py::test_ac88_check_default_passes",
    "tests/system/test_dogfood.py::test_ac88_check_default_reports_a_finding_as_itself",
    "tests/system/test_install.py::test_ac232_the_preview_html_less_the_plugin_s_elements_is_vs_code_s_own_on_every_tracked_markdown_file",
    "tests/engine/test_service_warm_graph.py::test_ac225_ac231_a_session_of_200_steps_answers_as_fresh_builds",
    "tests/registries/test_entries.py::test_ac31_derived_index",
    "tests/registries/test_index_cache.py::test_ac197_the_cache_holds_its_budget_over_a_session",
    "tests/registries/test_index_cache.py::test_ac197_answers_identical_without_and_with_the_cache",
    "tests/engine/test_engine_availability.py::test_ac245_a_flood_of_2000_trickling_connections_leaves_status_answered_within_2_s",
    "tests/registries/test_allocator_concurrency.py::test_ac9_one_engine_many_clients",
    "tests/config/test_template.py::test_ac43_round_trip_over_fixture_titles",
    "tests/engine/test_engine_reader.py::test_ac307_a_mint_whose_reader_fails_names_its_phase",
    "tests/recovery/test_reset.py::test_ac106_never_twice_across_clones_after_a_lost_history",
    "tests/doors/test_cli_next_paste.py::test_the_scan_reads_the_templates_it_was_written_against",
    "tests/citations/test_check.py::test_ac74_changed_is_the_full_verdict_less_what_was_there_before",
    "tests/engine/test_engine.py::test_ac14a_build_handshake",
    "tests/system/test_dogfood.py::test_ac88_brief_registry_resolves_through_the_lexicon",
    "tests/system/test_dogfood.py::test_ac88_every_migrated_document_resolves_by_path",
    "tests/system/test_locality.py::test_ac15_only_loopback_engine_connections",
    "tests/engine/test_engine.py::test_ac183_an_engine_that_dies_at_every_start_ends_the_wait",
    "tests/engine/test_bounds.py::test_ac96_size_bound_every_endpoint",
    "tests/citations/test_check_reads.py::test_ac195_entry_reads_do_not_grow_the_cat_file_count",
)
"""The longest tests of the fast half (`-m "not slow"`), longest first: a fixed list, read from the times of one run of
the fast half under 8 workers on 8 cores (2026-11-20, `--durations=0`, a parametrised test ranked by its longest
part), so that the order never depends on the machine or on the previous run; AC-232's preview, skipped on that desk
for want of the editor extension's dependencies, keeps the rank a run of 2026-11-14 gave it. The slow half runs
serially and deals nothing. A parametrised test is named once. A name that goes stale only loses its place in the
order: which tests run does not depend on this list."""


class Item(Protocol):
    nodeid: str


def dealt(items: Sequence[Item], workers: int) -> list[Item]:
    """`items` in the order that puts a share of `LONGEST` at the head of each of `workers`' queues: the same items, the
    others in their collection order. `LONGEST` at the head of the whole list would be worse than leaving it alone:
    `--dist worksteal` first cuts the list into one contiguous slice per worker, sized as here, and steals only from a
    slice's tail, so the first worker would run them all, one after the other."""
    ranks = {name: position for position, name in enumerate(LONGEST)}

    def rank(item: Item) -> int | None:
        return ranks.get(item.nodeid.partition("[")[0])

    longest = sorted((item for item in items if rank(item) is not None), key=rank)
    others = iter([item for item in items if rank(item) is None])
    ordered: list[Item] = []
    remaining = len(items)
    for worker in range(workers):
        size = remaining // (workers - worker)
        remaining -= size
        head = longest[worker::workers]
        ordered += [*head, *islice(others, max(size - len(head), 0))]
    return [*ordered, *others]
