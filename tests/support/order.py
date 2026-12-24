"""The longest tests first, one to each pytest-xdist worker, so no worker runs them back to back."""

from __future__ import annotations

from collections.abc import Sequence
from itertools import islice
from typing import Protocol

LONGEST = {
    "tests/registries/test_allocator_concurrency.py::test_ac8_two_clones_two_branches": 277,
    "tests/registries/test_allocator_concurrency.py::test_ac473_two_clones_each_pushing_on_the_head_it_wrote_never_grant_a_number_twice": 222,
    "tests/registries/test_index_history.py::test_every_versions_row_facts_read_through_their_record_equal_their_direct_reading": 187,
    "tests/registries/test_index_history.py::test_every_versions_rows_read_through_the_memos_equal_their_direct_reading": 133,
    "tests/engine/test_engine_limits.py::test_ac244_a_churning_flood_at_the_limit_writes_one_line_about_its_shortage_a_minute": 121,
    "tests/registries/test_allocator_several.py::test_ac536_never_twice_under_load": 103,
    "tests/registries/test_index_cache.py::test_ac197_answers_identical_without_and_with_the_cache": 81,
    "tests/registries/test_index_history.py::test_the_keys_folded_over_every_first_parent_version_equal_their_union_read_directly": 78,
    "tests/system/test_install.py::test_ac232_the_preview_html_less_the_plugin_s_elements_is_vs_code_s_own_on_every_tracked_markdown_file": 76,
    "tests/system/test_guide_replay.py::test_ac586_a_bump_changes_no_chapter[depth/007-check-and-the-commit-hook.md]": 73,
    "tests/system/test_guide_replay.py::test_each_chapter_of_the_guide_in_depth_replays_in_order[depth/007-check-and-the-commit-hook.md]": 71,
    "tests/registries/test_drafted_agent.py::test_ac476_over_fifty_seeded_trees_a_plan_that_prints_is_followed_by_a_commit_that_passes": 66,
    "tests/engine/test_service_warm_graph.py::test_ac225_ac231_a_session_of_200_steps_answers_as_fresh_builds": 66,
    "tests/registries/test_entries.py::test_ac31_derived_index": 61,
    "tests/config/test_template.py::test_ac43_round_trip_over_fixture_titles": 57,
    "tests/registries/test_drafted_agent.py::test_ac479_the_engine_s_writers_and_every_command_move_no_shared_ref": 48,
    "tests/registries/test_allocator_concurrency.py::test_ac9_one_engine_many_clients": 44,
    "tests/system/test_dogfood.py::test_ac88_check_default_reports_a_finding_as_itself": 43,
    "tests/registries/test_entries_history_keys.py::test_ac589_the_walks_records_are_byte_identical_to_those_full_tables_give_and_no_rows_record_is_written": 41,
    "tests/engine/test_bounds.py::test_ac96_size_bound_every_endpoint": 39,
    "tests/citations/test_check.py::test_ac74_changed_is_the_full_verdict_less_what_was_there_before": 39,
    "tests/citations/test_check_reads.py::test_ac195_entry_reads_do_not_grow_the_cat_file_count": 38,
    "tests/doors/test_cli_help_examples.py::test_ac409_the_manuals_files_cite_only_the_global_and_the_registries_that_ship": 38,
    "tests/citations/test_hints_any_prompt.py::test_ac599_every_generated_span_leaves_the_messages_own_item_as_it_was": 38,
    "tests/recovery/test_reset.py::test_ac106_never_twice_across_clones_after_a_lost_history": 37,
    "tests/engine/test_engine_availability.py::test_ac245_a_flood_of_2000_trickling_connections_leaves_status_answered_within_2_s": 37,
    "tests/registries/test_index_cache.py::test_ac197_the_cache_holds_its_budget_over_a_session": 33,
    "tests/citations/test_identity_history_pass.py::test_ac196_one_history_pass_per_storage_path_and_tip": 31,
    "tests/citations/test_find.py::test_ac497_a_refusal_is_printed_with_no_document_read": 31,
    "tests/system/test_dogfood.py::test_ac88_check_default_passes": 31,
    "tests/engine/test_engine_reader.py::test_ac307_a_mint_whose_reader_fails_names_its_phase": 30,
    "tests/engine/test_engine_reader.py::test_ac312_a_cold_request_whose_reader_failed_writes_no_record_though_its_reads_carry_on": 25,
}
"""The longest tests of the fast half (`-m "not slow"`), longest first, with their seconds: a fixed list, read from the
`--durations=25` of the six Linux parts of three hosted runs (51357412712, 51351911948 and 51309000232, 2026-12-23,
the mean of the three), so that the order never depends on the machine or on the previous run. A parametrised test is
named once, with the mean seconds of a case, or by its one long case, whose other cases are then not named. A test of a
file in `WHOLE_FILES` is not named here: it goes with its file. The slow half runs serially and deals nothing. A name
that goes stale only loses its place in the order: which tests run does not depend on this list."""


WHOLE_FILES = {
    "tests/measure/test_kb_sessions.py": 243,
    "tests/doors/test_cli_next_paste.py": 232,
    "tests/kb/test_export_amended.py": 212,
    "tests/engine/test_kbservice_merged.py": 135,
    "tests/kb/test_merge.py": 133,
    "tests/engine/test_kbservice_find.py": 104,
    "tests/system/test_kb_templates.py": 65,
    "tests/kb/test_export_canned_graphs.py": 64,
    "tests/measure/test_kb_pair.py": 58,
    "tests/measure/test_kb_equality.py": 53,
    "tests/engine/test_kbservice_equality.py": 50,
    "tests/system/test_adoption_docs_repo_shape.py": 48,
}
"""The files whose tests share one costly build, a module's fixture or a value cached in the process, with
the seconds of the whole file, its build once and its tests: `--shard` keeps each file in one slice, since every slice
that holds a test of the file builds it again (15 s to 70 s a build on the hosted Linux runners, 2026-12-23). The
seconds come from the logs of 42 Linux parts of seven hosted runs of 2026-12-23: the mean of the file's build and of
each of its tests that `--durations=25` names, and for every test of the file 1.9 s, the mean of a test it does not
name."""


class Item(Protocol):
    nodeid: str


def listed(nodeid: str) -> str | None:
    """The name `LONGEST` holds for a test, its case's or its function's, or None."""
    return next((name for name in (nodeid, nodeid.partition("[")[0]) if name in LONGEST), None)


def dealt(items: Sequence[Item], workers: int) -> list[Item]:
    """`items` in the order that puts a share of `LONGEST` at the head of each of `workers`' queues: the same items, the
    others in their collection order. `LONGEST` at the head of the whole list would be worse than leaving it alone:
    `--dist worksteal` first cuts the list into one contiguous slice per worker, sized as here, and steals only from a
    slice's tail, so the first worker would run them all, one after the other."""
    ranks = {name: position for position, name in enumerate(LONGEST)}

    def rank(item: Item) -> int | None:
        return ranks.get(listed(item.nodeid))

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
