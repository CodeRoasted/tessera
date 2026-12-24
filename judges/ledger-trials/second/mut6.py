import re
s=open('/dev/shm/p5-judge2/mut3.py').read()
s=s.replace("'/dev/shm/p5-judge2/w',W","'/dev/shm/p5-judge2/w5',W")
s=s.replace("env=os.environ","""S='src/tessr/'
M.update({
'F1-nostart-check':(R+'converge.py','            except TesseraError as refused:\\n                raise Waiting(refused, missing) from refused\\n        if not state.local_mode:','            except TesseraError as refused:\\n                pass\\n        if not state.local_mode:','tests/doors/test_cli_declare_reused.py'),
'F2-initial-nonce':(R+'ledger.py','    return _build(git, files, (), f"Initialise ledger {registry}\\\\n" + ','    import os as _o\\n    return _build(git, files, (), f"Initialise ledger {registry} {_o.urandom(4).hex()}\\\\n" + ',T+'test_granted.py'),
'F3-gaps':(R+'converge.py','    return [(before + 1, after - 1) for before, after','    return [(before + 2, after - 1) for before, after',T+'test_entries.py tests/config/test_detect_renames.py'),
'F4-brief-taker':(S+'citations/brief.py','if removal is None and not self.taken(registry, entry):','if removal is None:','tests/citations/test_brief.py'),
'F5-adopted-list':(R+'converge.py','"blob": row.blob} for row in first.rows if row.state == ledger.ACTIVE]}','"blob": row.blob} for row in first.rows[1:] if row.state == ledger.ACTIVE]}','tests/config/test_detect_renames.py tests/config/test_detect_reads_a_template.py '+T+'test_adoption.py '+T+'test_converge.py'),
'F6-prefix-undeclared':(R+'converge.py','    if guard.undeclared:\\n','    if guard.undeclared:\\n        return None\\n    if guard.undeclared:\\n','tests/citations/test_check.py'),
'F7-verb-floor':(S+'doors/cli.py','             "publish-floors": ("published", "would publish"),','             "publish-floors": ("published", "publishing"),','tests/doors/test_cli_init.py'),
'F8-verb-back':(S+'doors/cli.py',"{'would put back' if plan else 'put back'}","{'put back'}",'tests/doors/test_cli_init.py'),
'F9-plan-remote':(S+'engine/service.py','if self._drafting() is not None or not state.local_mode else allocator','if self._drafting() is not None else allocator',T+'test_ledger_landed.py tests/engine/test_service_above_view.py'),
'F10-plan-local':(S+'engine/service.py','if self._drafting() is not None or not state.local_mode else allocator','if True else allocator',T+'test_ledger_landed.py'),
'F11-marks-kept':(S+'engine/service.py','        self._level_marks(state, _by_key(held["ledgers"], namespaces["ledgers"]))\\n','','tests/recovery/test_clear.py tests/recovery/test_purge.py '+T+'test_ledger_put_back.py'),
'F12-landed-off':(R+'allocator.py','        return None if stopped is None else LandedAbove','        return None if True else LandedAbove','tests/documents/test_rows.py'),
'F13-notyet':(S+'doors/cli.py','''computed against ledger {head or '(not created yet)'}''','''computed against ledger {head}''',T+'test_drafts.py '+T+'test_ledger_starting.py'),
})
K.update({'F1-nostart-check':'ac512_a_configuration or ac513_a_table or could_not_start','F2-initial-nonce':'two_clones_creating','F3-gaps':'ledger_creation_names or converge_lists','F4-brief-taker':'key_was_taken','F5-adopted-list':'converge_lists or no_plan_maps or unnumbered_file_unregistered or line_for_line','F6-prefix-undeclared':'ac135_the_hook','F7-verb-floor':'verb_in_the_past','F8-verb-back':'verb_in_the_past','F9-plan-remote':'adoption_below or no_number_keeps','F10-plan-local':'local_mode_reads','F11-marks-kept':'cannot_place or refused_fetch','F12-landed-off':'inserts_after','F13-notyet':'ac275 or validation'})
env=os.environ""",1)
open('/dev/shm/p5-judge2/mut6r.py','w').write(s)
