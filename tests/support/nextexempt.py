"""The values of the source that a `next:` writes and no helper of `foundation/errors.py` wrote, each with its reason: the
exact value, in the function and the file that write it, never a name alone (`support.nextsources` reads the source)."""

from __future__ import annotations


def listed(text: str) -> dict[str, dict[str, tuple[str, ...]]]:
    """`<file>: <function> = <value> | <value>; <function> = …`, each file under `src/tessr`, or `ci/`, on lines of its own."""
    out: dict[str, dict[str, tuple[str, ...]]] = {}
    for line in " ".join(text.split()).split("@ ")[1:]:
        path, _, functions = line.strip().partition(": ")
        held = out.setdefault(path if path.startswith("ci/") else f"src/tessr/{path}", {})
        for function in functions.split("; "):
            name, _, values = function.partition(" = ")
            held[name] = tuple(value.strip() for value in values.split(" | "))
    return out


CLOSED = listed("""
 @ foundation/wire.py: init_ask_next = preset
 @ engine/service.py: _declare_registry = candidates
""")
"""A word that is typed, found in its closed list before it comes there: what it was given is not followed."""
EXEMPTIONS = {
    "the key, the prefix or the name of a declared Registry or of a Scope: the schema, a Citation or a Ledger commit was read by its grammar":
        listed("""
 @ citations/check.py: renamed_key = key; _reused_next = key; declaration_parts = keys; behind_relocation = keys; offered = registry.key; committed_route = key; in_flight_route = key; _revived = registry.key;
   count_error = registry.key; padded_error = prefix; width_error = prefix; from_error = registry.key; former_error =
   key; scope_error = citation.scope
 @ citations/resolution.py: former_refusal = key | prefix; vacant_next = registry.key | registry.prefix;
   undeclared_error = prefix
 @ citations/scopes.py: next = scope; name_verdict = scope; _newer = citation.scope; verdict = citation.scope;
   section_move = citation.scope; name_number = citation.scope; read_view = scope; addressed = view.scope
 @ config/config.py: entry_id = self.prefix
 @ documents/forms.py: _identity = prefix; claimed_entry = found.prefix
 @ documents/shapes.py: prefix_of = prefix; _sections = facts.registry
 @ doors/cli.py: _links_notice_lines = notice['registry']; _shape_notice_lines = notice['registry']
 @ engine/service.py: command = key; _misnamed = state.names.key | state.registries | key; _global_only =
   state.names.key; refusal = key; _renumber_target = registry.key; _check_count = reg.key; _move = key; _draft =
   item['prefix'] | item['registry']; _form_next = proposed.key; _unmixed = change.relocates | change.reforms;
   _restore = key
 @ foundation/wire.py: level_next = behind['registry']
 @ kb/policy.py: read = match['prefix']
 @ recovery/purge.py: _remote = request.registry; plan = key; route = key | prefix; apply = name
 @ recovery/reset.py: _remote = key; _missing = key; apply = key
 @ recovery/restore.py: of_entry = registry.key; of_name = registry.key
 @ registries/adoption.py: refused_name_error = registry.key; plan_adoption = registry.key; _name_number_error =
   registry.key; foreign_next = registry.key; off_template_error = registry.key; _renaming = registry.prefix
 @ registries/allocator.py: floor_refusal = name | prefix; _partial_next = registry
 @ registries/converge.py: _scan_files = registry.key; reused_error = registry.key; prefix_error = key | prefix;
   require_word = key; _ledger_actions = key
 @ registries/drafted.py: errors = line.key
 @ registries/ledger.py: ledger_ref = registry; foreign_head = registry; undo_first = key; floor_ref = prefix
"""),
    "an id, an Address or a part of one, or a day: its grammar holds letters, digits, `-` and `.`":
        listed("""
 @ citations/check.py: error = segment; remedy = entry.entry_id; padded_error = segments | lookalike.address;
   width_error = segments; next = address | self.entry_id; _section_error = citation.address;
   from_error = entry_id; former_error = address | new; draft_error = citation.address[len(head):] | final; named_by_number =
   successor
 @ citations/identity.py: _broken = address; _before_boundary = address
 @ citations/released.py: choice_next = address; _adoption = entry.entry_id
 @ citations/resolution.py: _resolve_global = parsed.entry_id; _addressed = node[0] | entry_id
 @ citations/rewritten.py: next = self.address; _then = self.address; _now = self.address
 @ citations/scopes.py: _newer = citation.written; section_move = end.address; foreign_named_by_number = successor
 @ config/detect.py: _form_errors = document.entry_id; propose_form = document.entry_id
 @ documents/forms.py: contradicts = entry_id; _keep_default = label.address
 @ documents/shapes.py: write_one = facts.granted; _sections = facts.entry_id; judge_entry = facts.entry_id;
   _judge_own_texts = entry_id
 @ engine/service.py: _draft_source = draft.written; _write_entry = minted.entry_id; _retire = entry_id; retired =
   named.entry_id; _unbound_refusal = found.entry_id; _restored_names = found.entry_id
 @ kb/policy.py: read = match['number']
 @ registries/converge.py: history_number_error = ended
 @ registries/entries.py: pending_next = entry_id; removed_error = entry.entry_id; unbound_error = entry.entry_id
 @ registries/ledger.py: successor = address
 @ registries/moves.py: taken_draft = owner_id
"""),
    "an object id or a digest, or a ref of Tessera's own that names a declared Registry":
        listed("""
 @ citations/check.py: bump_baseline_refusal = commit; _reused_next = item['commits'][0]
 @ citations/horizon.py: declared = table.get('start'); stale_error = state.coordinate; _bumped_at = bumped
 @ citations/rewritten.py: short = commit[:12]
 @ citations/scopes.py: _newer = view.tip[:TIP_HEX]; addressed = view.tip[:TIP_HEX]
 @ config/config.py: clear_taken = cleared[:12]
 @ doors/cli.py: unread_notice = unread['was'][:12]; alike_notices = commit[:12]; rewrite_notices = item['was'][:12];
   passed_lines = head
 @ engine/service.py: refusal = found.removed[number]; _identity_unreadable = self.git.refs(ref)[ref]; _as_granting =
   draft.lacking[0][:12]; _restore = plan['digest']; _validation_plan = planned['digest']; _unbound_refusal = last.text.strip()[:12]
 @ foundation/gitio.py: resolve = remembered((self.reader_key, question), read_commit); _youngest =
   among._searched(written); _searched = found[1].decode('ascii'); _last_known = mark['ledger']; _last_logged =
   entries[-1][0]
 @ foundation/repair.py: object_line = lacked[0]
 @ foundation/wire.py: level_next = behind['mark'] | behind['view']
 @ kb/export.py: export = commit
 @ recovery/purge.py: route = self.state.coordinate; last_declaration = found | git.resolve(f'{withdrawn}^1')
 @ recovery/reset.py: plan = mark['ledger']
 @ registries/allocator.py: restoring_command = old | seen; _partial_next = items[name][1] | commit
 @ registries/converge.py: reused_error = found[1]; _floor_way_out = held.purged[-1][3]; _ledger_actions = local_head
 @ registries/held_head.py: next = commit
 @ registries/ledger.py: unread_record = ref
"""),
    "a number, or an id made of one":
        listed("""
 @ citations/check.py: entry_errors = number
 @ citations/find.py: unmatched = count
 @ config/config.py: validate = node['minimum'] | node['maximum']; _semantic = index; _shape_rules = index
 @ doors/cli.py: passed_lines = run['first'] | run['last']
 @ engine/bounds.py: _limits = high | low
 @ engine/kbservice.py: _find_every = count
 @ foundation/gitio.py: _rewritten = unset.first | unset.last
 @ foundation/repair.py: store_line = unset.first | unset.last; index_line = line | unset.first | unset.last;
   pack_line = line | unset.first | unset.last; object_line = unset.first | unset.last | first_unset.first
 @ registries/held_head.py: next = floor
"""),
    "a word of Tessera's own source, one of a closed list":
        listed("""
 @ __init__.py: stated_version = project['version']; installed_version = version.decode('utf-8')
 @ citations/check.py: out_of_operation = operation; changed_nodes = mine | theirs
 @ config/config.py: dotted = part; describe = type(value).__name__; _validate_string = node['description'] |
   node['pattern']; _validate_table = key; _section = self._file; _paragraph_rule = PARAGRAPH_SHAPE |
   PARAGRAPH_SYNTAX
 @ documents/forms.py: missing_label_next = rule.shape; contradicts = node | place
 @ doors/cli.py: location = self.path; _refuse_missing = operands[len(operands) - left] | word; _brief_list =
   args.listed; _request = args.action; _shape_notice_lines = many
 @ doors/mcp.py: usage = properties[prop]['description']; _schema_failure = prop; _call = params.get('name')
 @ engine/bounds.py: _limits = key
 @ engine/engine.py: _booleans = name; _side_effect = progress.verb; _internal_payload = progress.verb
 @ engine/service.py: _restore_confirmed = key; _read_remote = again; _numbering_next = again; declare_global = part;
   _untaken = part
 @ foundation/gitio.py: object_format = self.store().object_format
 @ foundation/landing.py: finish = operation; unmarked = option
 @ foundation/settings.py: _shown = default; engine_settings = kind | variable
 @ foundation/wire.py: hook_command = hook
 @ registries/converge.py: _unworded = asks
"""),
    "a command or words of ours, whose own values are read where they are written":
        listed("""
 @ citations/check.py: out_of_operation = split; remedy = held[0]; finding = route; shape_notices =
   outside[citation][1:]; citation_verdicts = outside[citation][1:]
 @ citations/find.py: unmatched = query.command(any=True)
 @ citations/scopes.py: _newer = otherwise
 @ engine/kbservice.py: _find_every = query.command(any=True)
 @ engine/service.py: _misnamed = given | request.command(key); _also_global = replace(request, also=()).command(key);
   _init_empty_next = proposal['command']; choose = value; _keyed_prefixes = declared[key]; _given_back =
   brought(f'tessr resolve {entry}') | brought(relink); _refuse_dirty = then.partition(AGAIN)[2]; _draft =
   root['command']; _declare_debt = given; _landing_then = lead | then
 @ foundation/landing.py: land = then; after_fetch = then; after_operation = line
 @ registries/allocator.py: owned = command
 @ registries/ledger.py: undo_first = otherwise | undo
"""),
    "a value that a helper writes before or after this place, or one of the templates of a closed list":
        listed("""
 @ documents/shapes.py: write_one = first; judge_entry = expected
 @ citations/check.py: draft_error = document
 @ citations/find.py: _predicate = typed; _cited = name(row['prefix']) | name(row['registry']) | name(other['prefix'])
   | name(listed); _value = rule['values']
 @ citations/rewritten.py: next = self.plain; ask = self.told(); settled = self.told()
 @ citations/scopes.py: foreign_named_by_number = row.names[0].name
 @ config/detect.py: toml_string = json.dumps(value, ensure_ascii=False)
 @ doors/client.py: named_clones = clones[:NAMED_CLONES]
 @ foundation/repair.py: bringing = git.promisors() | remotes; _allocator_remote = allocator.get('remote')
 @ registries/adoption.py: plan_adoption = _plans(state, tree, judgements, chosen, errors); plan_unregistered =
   _plans(state, tree, judgements, chosen, []); _name_number_error = stated.template | renamed(registry, judgement,
   path, stated)
 @ registries/converge.py: prefix_error = guard.table
"""),
    "a key that is not bare: the schema stops at one it refuses, and tests/config/test_config_strange_values.py holds it":
        listed("""
 @ config/config.py: dotted = json.dumps(part)
"""),
    "a constant of the schema of ours: tests/config/test_config_strange_values.py holds that no other value comes there":
        listed("""
 @ config/config.py: describe = json.dumps(value, ensure_ascii=False) | value
"""),
    "the name of a pushed ref, an operand whose characters that no line shows are escaped, as ADR-29.2.4 says":
        listed("""
 @ engine/service.py: status = visible(operand(key))
"""),
    "the words of the message, which the next line takes only where there is no title":
        listed("""
 @ documents/shapes.py: _judge_own_texts = literal(title)
"""),
    "the words `number <n>`, which stand there where a Ledger records no prefix; a helper writes the id of any other":
        listed("""
 @ citations/check.py: removal_errors = head.prefixes[-1]
 @ registries/converge.py: check_unaccepted = head.prefixes[-1]
"""),
    "the name of a pack that git made in this clone":
        listed("""
 @ foundation/repair.py: pack_line = name
"""),
    "the finding's message, which the door writes after its next line, on the one line that it has":
        listed("""
 @ doors/mcp.py: refused_start = first['message']
"""),
    "the painter of a line of the client, and the escape of a character, which the reader takes for a `next` by their names":
        listed("""
 @ doors/cli.py: span = PLAIN | code | text; next = indent
"""),
    "the workflow, the ref and the branch of a release of this repository, which its own configuration names":
        listed("""
 @ ci/nightly.py: release = ref | workflow | repository.branch
"""),
}
