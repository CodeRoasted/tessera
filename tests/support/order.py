"""The longest tests first, one to each pytest-xdist worker, so no worker runs them back to back."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from itertools import islice
from typing import Protocol

LONGEST = {
    "tests/registries/test_allocator_concurrency.py::test_ac8_two_clones_two_branches": 274,
    "tests/registries/test_allocator_concurrency.py::test_ac473_two_clones_each_pushing_on_the_head_it_wrote_never_grant_a_number_twice": 262,
    "tests/system/test_validator.py::test_a_run_stopped_at_any_write_is_run_again_and_no_number_is_granted_twice": 213,
    "tests/system/test_validator.py::test_a_layer_refused_as_its_numbers_are_granted_leaves_the_layers_below_unwritten": 200,
    "tests/system/test_validator.py::test_no_text_of_a_stranger_leaves_the_code_it_is_quoted_in": 126,
    "tests/system/test_validator.py::test_every_layer_of_a_stack_says_which_one_was_refused": 124,
    "tests/engine/test_engine_limits.py::test_ac244_a_churning_flood_at_the_limit_writes_one_line_about_its_shortage_a_minute": 121,
    "tests/system/test_validator.py::test_three_layers_approved_in_any_order_turn_green_and_the_owners_one_merge_of_the_top_lands_them": 112,
    "tests/system/test_validator.py::test_a_github_draft_holds_back_itself_and_the_layers_above_and_none_below": 110,
    "tests/registries/test_allocator_several.py::test_ac536_never_twice_under_load": 100,
    "tests/engine/test_engine_reader.py::test_ac307_a_mint_whose_reader_fails_names_its_phase": 97,
    "tests/engine/test_service_environment.py::test_a_locale_that_is_not_utf_8_changes_no_answer": 88,
    "tests/system/test_validator.py::test_an_error_of_github_that_passes_stops_no_run_and_doubles_no_comment": 87,
    "tests/system/test_validator.py::test_a_layer_that_adds_no_draft_to_the_ones_below_is_validated_with_them": 86,
    "tests/engine/test_engine_marks.py::test_what_a_read_told_is_never_given_again": 82,
    "tests/system/test_validator_attack.py::test_a_refusal_of_every_layer_in_letters_of_four_bytes_still_fits_what_a_job_hands_on": 79,
    "tests/system/test_validator.py::test_when_the_lower_layer_of_a_validated_stack_changes_it_alone_is_approved_again": 78,
    "tests/system/test_guide_replay.py::test_each_chapter_of_the_guide_in_depth_replays_in_order[depth/007-check-and-the-commit-hook.md]": 77,
    "tests/system/test_dogfood.py::test_the_committed_agent_files_are_what_setup_agents_generates": 75,
    "tests/system/test_validator_attack.py::test_a_host_that_answers_badly_at_any_request_grants_once_and_the_comment_is_true": 75,
    "tests/system/test_validator_attack.py::test_two_runs_at_once_grant_once_and_the_comment_is_true": 74,
    "tests/system/test_validator.py::test_a_branch_github_refuses_to_move_is_not_blamed_on_a_push": 72,
    "tests/system/test_validator.py::test_a_layer_that_lacks_what_main_brought_to_the_layer_below_waits_and_undoes_nothing": 72,
    "tests/system/test_validator.py::test_an_approval_given_over_a_change_hidden_below_counts_no_more_once_that_change_is_forced_away[drafting]": 72,
    "tests/engine/test_engine_accounts_contacts.py::test_no_command_of_root_s_runs_a_program_of_a_submodule_of_hers": 72,
    "tests/registries/test_index_cache.py::test_ac197_answers_identical_without_and_with_the_cache": 69,
    "tests/system/test_validator.py::test_a_lane_that_merges_the_lower_layer_up_after_the_last_approval_starts_the_validator": 69,
    "tests/system/test_validator.py::test_a_pull_request_github_fails_to_serve_keeps_no_word_from_the_stack_it_stands_on": 69,
    "tests/system/test_validator.py::test_the_number_of_the_branch_another_was_cut_from_is_not_told_as_its_own": 69,
    "tests/registries/test_entries.py::test_ac31_derived_index": 68,
    "tests/system/test_validator.py::test_a_reopened_layer_is_validated_only_once_it_is_approved_again": 68,
    "tests/system/test_validator_attack.py::test_a_draft_above_a_layer_that_changes_a_workflow_is_refused_before_any_number": 68,
    "tests/system/test_validator.py::test_a_branch_pushed_while_the_app_validates_it_keeps_the_push": 67,
    "tests/system/test_validator_attack.py::test_the_number_of_a_layer_that_landed_is_not_told_as_the_next_ones": 65,
    "tests/registries/test_drafted_agent.py::test_ac476_over_fifty_seeded_trees_a_plan_that_prints_is_followed_by_a_commit_that_passes": 64,
    "tests/system/test_validator.py::test_a_refused_pull_request_that_drops_its_draft_is_told_that_nothing_is_left_to_validate": 64,
    "tests/system/test_validator.py::test_a_run_that_died_is_told_with_the_numbers_given_and_a_new_run_finishes": 64,
    "tests/engine/test_engine_accounts_promisor.py::test_no_command_of_root_s_opens_it": 64,
    "tests/engine/test_service_warm_graph.py::test_ac225_ac231_a_session_of_200_steps_answers_as_fresh_builds": 63,
    "tests/recovery/test_reset_drawn.py::test_no_number_is_given_twice_and_no_reset_releases_the_number_of_a_live_document": 63,
    "tests/system/test_validator.py::test_a_refusal_is_told_in_the_one_comment_which_the_validation_then_replaces": 63,
    "tests/system/test_validator.py::test_no_branch_moves_until_every_layer_is_approved_then_one_run_validates_them_from_the_bottom": 63,
    "tests/system/test_validator_attack.py::test_a_number_given_by_a_run_that_died_is_told_whatever_it_numbers": 63,
    "tests/engine/test_engine_marks.py::test_no_mark_is_lost_or_moved_back_at_any_step_on_the_file": 63,
    "tests/system/test_validator_attack.py::test_a_machine_lost_at_a_push_to_the_ledger_leaves_a_true_comment_on_every_layer": 62,
    "tests/registries/test_allocator_concurrency.py::test_ac9_one_engine_many_clients": 61,
    "tests/system/test_validator.py::test_the_apps_commits_are_signed_attested_before_their_branch_moves_and_pass_identity": 61,
}
"""The tests of the fast half (`-m "not slow"`) that take 60 s or more, longest first, with their seconds: a fixed list, so
that the order never depends on the machine or on the previous run. The seconds are the means of eight green Linux runs of
2026-12-25 (51832074448 to 51852947413), from what each part records of every test (`ran-part-*`), since one runner takes
up to 1.8 times another's. Those of root's commands and of the callers' environments are from run 52098019115,
2026-12-27. A parametrised test is named once, with the mean seconds of a case, or by its long cases, whose
other cases are then not named. A test of a file in `WHOLE_FILES` is not named here: it goes with its file. The slow half
has `SLOWEST`. A name that goes stale only loses its place in the order: which tests run does not depend on this list."""


WHOLE_FILES = {
    "tests/engine/test_kbservice_merged.py": 102,
    "tests/doors/test_cli_next_paste.py": 93,
    "tests/engine/test_kbservice_find.py": 89,
    "tests/system/test_kb_templates.py": 67,
    "tests/kb/test_export_amended.py": 61,
    "tests/kb/test_merge.py": 60,
    "tests/measure/test_kb_pair.py": 50,
    "tests/measure/test_kb_sessions.py": 47,
    "tests/engine/test_kbservice_equality.py": 44,
    "tests/kb/test_export_canned_graphs.py": 35,
    "tests/measure/test_kb_equality.py": 31,
    "tests/system/test_adoption_docs_repo_shape.py": 19,
}
"""The files whose tests share one costly build, a module's fixture or a value cached in the process, with
the seconds of the whole file, its build once and its tests: `--shard` keeps each file in one slice, since every slice
that holds a test of the file builds it again (15 s to 70 s a build on the hosted Linux runners, 2026-12-23). The
seconds are the sums of the means of its tests over the runs of `LONGEST`, the builds that several workers made
included."""


SLOWEST = {
    "tests/registries/test_kept_places_every_history.py::test_no_number_passes_to_a_second_document_in_any_history[file]": 760,
    "tests/citations/test_check_was_property.py::test_the_repair_run_again_changes_nothing_and_moves_no_right_row": 700,
    "tests/registries/test_names_every_tree.py::test_every_printed_line_leads_each_number_to_its_own_document_in_any_tree_of_four_names[two-equal-texts-all-second-committed]": 595,
    "tests/registries/test_names_every_tree.py::test_every_printed_line_leads_each_number_to_its_own_document_in_any_tree_of_four_names[two-equal-texts-all-first-staged]": 550,
    "tests/registries/test_kept_places_every_history.py::test_no_number_passes_to_a_second_document_in_any_history[heading]": 460,
    "tests/registries/test_kept_places_every_history.py::test_no_number_passes_to_a_second_document_in_any_history[table]": 414,
    "tests/citations/test_check_was_property.py::test_the_rewritten_work_told_its_old_tip_gets_the_verdict_of_the_merge": 325,
    "tests/recovery/test_restore_record.py::test_ac447_over_a_seeded_sequence_of_two_clones_each_number_keeps_one_locator_and_each_name_one_number": 308,
    "tests/doors/test_cli_reset_lived.py::test_no_line_left_wrong_is_silent_but_by_a_stated_limit[many-resets]": 302,
    "tests/citations/test_scopes.py::test_ac428_a_slow_transfer_completes_in_system_fetch_and_a_lazy_check_stops_at_sixty_seconds": 207,
    "tests/doors/test_cli_reset_lived.py::test_no_line_left_wrong_is_silent_but_by_a_stated_limit[many-every-operation]": 191,
    "tests/registries/test_names_landings.py::test_over_three_landings_each_number_keeps_its_document_and_every_line_ends": 189,
    "tests/registries/test_allocator_concurrency.py::test_single_client_latency": 179,
    "tests/citations/test_check_was_meant.py::test_no_line_is_left_wrong_in_silence_and_none_that_is_right_is_refused[many-two-squashes]": 174,
    "tests/engine/test_engine_reader.py::test_ac307_a_reader_late_on_every_request_adds_at_most_one_line_a_minute": 135,
    "tests/citations/test_check_was_meant.py::test_no_line_is_left_wrong_in_silence_and_none_that_is_right_is_refused[many-fixup]": 128,
    "tests/citations/test_check_was_meant.py::test_no_line_is_left_wrong_in_silence_and_none_that_is_right_is_refused[many-merged-main-then-repaired]": 126,
    "tests/engine/test_engine_interim_records.py::test_ac587_a_cold_draft_stop_whose_new_records_are_held_tells_its_client_and_the_mint_behind_it": 126,
    "tests/citations/test_scopes.py::test_ac428_an_engine_paused_mid_fetch_fails_engine_lost_ninety_seconds_after_its_last_interim_answer": 123,
    "tests/citations/test_check_was_meant.py::test_no_line_is_left_wrong_in_silence_and_none_that_is_right_is_refused[many-pull]": 122,
    "tests/citations/test_check_was_meant.py::test_no_line_is_left_wrong_in_silence_and_none_that_is_right_is_refused[many-colleague-cites]": 117,
    "tests/citations/test_check_was_meant.py::test_no_line_is_left_wrong_in_silence_and_none_that_is_right_is_refused[many-twice]": 115,
    "tests/citations/test_check_was_meant.py::test_no_line_is_left_wrong_in_silence_and_none_that_is_right_is_refused[many-squash]": 112,
    "tests/citations/test_check_was_meant.py::test_no_line_is_left_wrong_in_silence_and_none_that_is_right_is_refused[many-merged-main]": 110,
    "tests/citations/test_check_was_meant.py::test_no_line_is_left_wrong_in_silence_and_none_that_is_right_is_refused[many-colleague]": 109,
    "tests/citations/test_check_was_meant.py::test_no_line_is_left_wrong_in_silence_and_none_that_is_right_is_refused[many-amend]": 106,
    "tests/citations/test_check_was_meant.py::test_no_line_is_left_wrong_in_silence_and_none_that_is_right_is_refused[many-squashed-by-i]": 102,
    "tests/engine/test_engine_interim_records.py::test_ac587_a_cold_check_whose_new_records_are_held_tells_its_client_and_answers_as_with_no_hold": 101,
    "tests/citations/test_check_was_meant.py::test_no_line_is_left_wrong_in_silence_and_none_that_is_right_is_refused[many-onto]": 99,
    "tests/citations/test_check_was_meant.py::test_no_line_is_left_wrong_in_silence_and_none_that_is_right_is_refused[many-rebase]": 86,
    "tests/citations/test_scopes.py::test_ac426_a_scope_fetch_runs_beside_the_queue_and_a_check_does_not_wait_on_its_lock": 75,
    "tests/citations/test_check_was_meant.py::test_no_line_is_left_wrong_in_silence_and_none_that_is_right_is_refused[many-dropped]": 74,
    "tests/citations/test_check_was_meant.py::test_no_line_is_left_wrong_in_silence_and_none_that_is_right_is_refused[many-reordered]": 70,
    "tests/citations/test_identity_pending_merges.py::test_no_list_of_one_side_taken_whole_is_wrong_in_silence": 70,
    "tests/engine/test_engine_interim.py::test_ac520_a_mint_that_retries_past_the_bound_is_answered_and_tells_the_mint_queued_behind_it": 57,
    "tests/registries/test_drafts_validation_time.py::test_the_validation_of_three_drafts_answers_within_the_engines_answer_bound": 57,
    "tests/citations/test_scopes.py::test_ac428_a_transfer_that_pauses_thirty_seconds_fails_as_a_failed_fetch": 54,
    "tests/doors/test_cli_system_graph.py::test_ac323_a_warm_graph_takes_at_most_3_times_a_warm_check": 51,
    "tests/engine/test_engine_interim_records.py::test_ac587_a_judgement_stalled_after_rewriting_a_record_it_held_sends_nothing_and_is_lost_at_the_bound": 51,
    "tests/engine/test_engine_interim_records.py::test_ac587_a_judgement_stalled_before_its_first_record_sends_nothing_and_is_lost_at_the_bound": 50,
    "tests/citations/test_scopes.py::test_adr3_4_an_interim_answer_comes_only_while_bytes_arrive": 39,
    "tests/engine/test_engine_interim.py::test_ac520_a_mint_whose_push_never_ends_receives_no_interim_answer_and_is_lost": 38,
    "tests/registries/test_allocator_concurrency.py::test_fairness_two_clones_sustained": 27,
    "tests/engine/test_engine_pool_line.py::test_ac250_the_hook_s_check_sent_during_a_cold_full_build_blames_before_32_of_the_build_s_blames": 25,
    "tests/engine/test_engine_interim.py::test_ac520_a_mint_that_wins_its_first_attempt_receives_no_interim_answer": 21,
    "tests/citations/test_check_was.py::test_a_row_of_a_file_registry_of_headings_is_judged_too": 9,
    "tests/citations/test_check_was.py::test_the_file_renamed_on_main_is_followed": 8,
    "tests/registries/test_drafted_pool.py::test_ac589_a_cold_validation_grants_and_writes_the_same_bytes_at_one_worker_and_at_one_per_cpu": 8,
    "tests/citations/test_check_was.py::test_in_local_mode_the_finding_is_given_before_the_branch_lands_and_after": 7,
    "tests/doors/test_cli_squash_hook.py::test_rows_alike_of_two_branches_in_one_file_are_told_by_neither": 5,
    "tests/doors/test_cli_squash_hook.py::test_the_new_section_meant_the_commit_after_the_line_pasted_passes_in_one_attempt": 5,
    "tests/doors/test_cli_squash_hook.py::test_a_squash_that_was_left_is_read_by_no_verdict": 4,
    "tests/citations/test_check_was.py::test_a_linked_worktree_gives_the_same_finding": 3,
    "tests/citations/test_check_was.py::test_a_rebase_onto_another_base_is_judged": 3,
    "tests/citations/test_check_was.py::test_a_tree_that_drafts_gives_the_same_finding": 3,
    "tests/citations/test_check_was_repair.py::test_the_command_names_a_file_that_main_renamed_by_both_its_names": 3,
    "tests/citations/test_find_order.py::test_ac580_a_query_over_its_budget_is_refused_in_under_50_ms": 1,
}
"""The tests marked `slow`, with their seconds, a parametrised one by the mean of its cases, or by each case where they
are over 30 s apart: the mean of Windows' and macOS's, from two whole runs of each of 2026-12-27 (52064317326,
52079780398; 52068500628, 52039923425), where a slow part comes nearest its limit; of a test skipped on both, Linux's (run
52075045468). `--shard` deals them by these seconds. A slow test that is not here is dealt as the mean of those that are, so a new one joins with no
edit; its seconds here only make the parts more even."""


class Item(Protocol):
    nodeid: str


def listed(nodeid: str, among: Mapping[str, int] = LONGEST) -> str | None:
    """The name `among` holds for a test, its case's or its function's, or None."""
    return next((name for name in (nodeid, nodeid.partition("[")[0]) if name in among), None)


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
