import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import runtime


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name) / 'R1'
        self.plan = {'tasks': [['T1', [], 'work', 'check'], ['T2', ['T1'], 'work', 'check']]}
        self.sequence = 0

    def event(self, task, kind, round_number=1, **fields):
        self.sequence += 1
        event = dict(run='R1', event_id=f'event-{self.sequence}', seq=self.sequence,
                     task=task, round=round_number, event=kind)
        if kind in {'WORKER_DONE', 'REVIEW_DONE'}:
            event['report'] = 'report.json'
        if kind == 'WORKER_DONE':
            event['ready_for_review'] = True
            event['report_sha256'] = 'a' * 64
        if kind == 'WAITING_USER':
            event.update(report='waiting.json', reason_key='scope', reason='Need approval',
                         restore_condition='User selects a scope')
        event.update(fields)
        return event

    def complete(self, task, verdict='PASS', round_number=1, **fields):
        for kind in ('START', 'WORKER_DONE', 'REVIEW_DONE'):
            event = self.event(task, kind, round_number)
            if kind == 'REVIEW_DONE':
                event.update(verdict=verdict, **fields)
            runtime.record(self.directory, event)

    def record_reflection(self, reflection, verdict='FINE', **fields):
        event = self.event(
            reflection['task'], 'REFLECTION_DONE', reflection['round'],
            scope=reflection['scope'], review_seq=reflection['review_seq'], verdict=verdict, **fields,
        )
        runtime.record(self.directory, event)

    def test_leader_record_never_reads_files_and_duplicate_is_rejected(self):
        event = self.event('T1', 'START')
        with patch.object(Path, 'read_text', side_effect=AssertionError('Leader read')):
            runtime.record(self.directory, event)
            with self.assertRaises(FileExistsError):
                runtime.record(self.directory, event)

    def test_completion_requires_independent_review(self):
        runtime.record(self.directory, self.event('T1', 'START'))
        runtime.record(self.directory, self.event('T1', 'WORKER_DONE'))
        result = runtime.next_action(self.plan, self.directory)
        self.assertEqual(result['action'], 'RECOVER')
        self.assertEqual(result['state']['status'], 'REVIEW_PENDING')
        proposal = self.event('T1', 'REVIEW_DONE', verdict='PASS')
        self.assertEqual(runtime.next_action(self.plan, self.directory, proposal)['task'], 'T2')
        self.assertEqual(runtime.next_action(self.plan, self.directory)['action'], 'RECOVER')

    def test_waiting_user_is_a_durable_state_until_user_decision(self):
        runtime.record(self.directory, self.event('T1', 'START'))
        waiting = self.event(
            'T1', 'WAITING_USER', report='waiting.json', reason='Need approval',
            restore_condition='User selects a scope',
        )
        runtime.record(self.directory, waiting)
        result = runtime.next_action(self.plan, self.directory)
        self.assertEqual((result['action'], result['task']), ('WAITING_USER', 'T1'))
        with self.assertRaisesRegex(ValueError, 'resume update'):
            runtime.replay(runtime.load_tasks(self.plan), [
                self.event('T1', 'START'), waiting,
                self.event('T1', 'START', 2),
            ])
        resume = self.event('T1', 'USER_WAIT_UPDATE', action='RESUME',
                            wait_event_id=waiting['event_id'], user_decision='Approved scope')
        runtime.record(self.directory, resume)
        self.assertEqual(runtime.next_action(self.plan, self.directory)['action'], 'NEXT')
        resumed = self.event('T1', 'START', 2, user_decision='Approved scope')
        runtime.record(self.directory, resumed)
        self.assertEqual(runtime.next_action(self.plan, self.directory)['action'], 'RECOVER')

    def test_worker_done_requires_reviewable_completion(self):
        incomplete = self.event('T1', 'WORKER_DONE')
        incomplete.pop('ready_for_review')
        with self.assertRaisesRegex(ValueError, 'ready_for_review'):
            runtime.validate_event(incomplete)
        event = self.event('T1', 'WORKER_DONE', ready_for_review=True)
        self.assertIs(runtime.validate_event(event), event)

    def test_waiting_user_keeps_independent_work_schedulable(self):
        plan = {'tasks': [['T1', [], 'work', 'check'], ['T2', [], 'work', 'check']]}
        runtime.record(self.directory, self.event('T1', 'START'))
        runtime.record(
            self.directory,
            self.event(
                'T1', 'WAITING_USER', report='waiting.json', reason='Need approval',
                restore_condition='User selects a scope',
            ),
        )
        result = runtime.next_action(plan, self.directory)
        self.assertEqual((result['action'], result['task']), ('NEXT', 'T2'))
        self.assertEqual(result['waiting_users'][0]['task'], 'T1')

    def test_manifest_returns_compact_task_context(self):
        plan_path = self.directory / 'plan.json'
        runtime.persist(plan_path, self.plan)
        result = runtime.manifest(plan_path, self.directory, 'T1')
        saved = runtime.read_json(result['manifest_path'])
        self.assertEqual((saved['task']['id'], saved['task']['op'], saved['task']['check']),
                         ('T1', 'work', 'check'))
        self.assertEqual(saved['state'], {'status': 'PENDING', 'round': 0})
        self.assertNotIn('task', result)
        self.assertEqual(len(result['plan_sha256']), 64)
        with patch.object(runtime, 'persist', side_effect=AssertionError('Unchanged manifest rewritten')):
            self.assertEqual(runtime.manifest(plan_path, self.directory, 'T1'), result)

    def test_wait_timeout_and_cancellation_never_pass(self):
        runtime.record(self.directory, self.event('T1', 'START'))
        waiting = self.event('T1', 'WAITING_USER')
        runtime.record(self.directory, waiting)
        update = dict(wait_event_id=waiting['event_id'])
        runtime.record(self.directory, self.event('T1', 'USER_WAIT_UPDATE', action='ASK', asked_at=1000, **update))
        with patch.object(runtime.time, 'time', return_value=1899):
            result = runtime.next_action(self.plan, self.directory)
            self.assertNotIn('waiting_users', result)
            self.assertEqual(result['suspend_at'], 1900)
        with patch.object(runtime.time, 'time', return_value=1900):
            result = runtime.next_action(self.plan, self.directory)
            self.assertEqual(result['waiting_users'][0]['action'], 'SUSPEND')
        runtime.record(self.directory, self.event('T1', 'USER_WAIT_UPDATE', action='SUSPEND', **update))
        self.assertEqual(runtime.next_action(self.plan, self.directory)['action'], 'SUSPENDED')
        runtime.record(self.directory, self.event('T1', 'USER_WAIT_UPDATE', action='CANCEL', **update))
        self.assertEqual(runtime.next_action(self.plan, self.directory)['action'], 'BLOCKED')

    def test_same_unresolved_reason_is_not_asked_again_after_resume(self):
        runtime.record(self.directory, self.event('T1', 'START'))
        waiting = self.event('T1', 'WAITING_USER')
        runtime.record(self.directory, waiting)
        update = dict(wait_event_id=waiting['event_id'])
        runtime.record(self.directory, self.event('T1', 'USER_WAIT_UPDATE', action='ASK', asked_at=1000, **update))
        runtime.record(self.directory, self.event('T1', 'USER_WAIT_UPDATE', action='RESUME',
                                                  user_decision='Scope confirmed', **update))
        runtime.record(self.directory, self.event('T1', 'START', 2, user_decision='Scope confirmed'))
        runtime.record(self.directory, self.event('T1', 'WAITING_USER', 2))
        with patch.object(runtime.time, 'time', return_value=1100):
            result = runtime.next_action(self.plan, self.directory)
        self.assertEqual(result['action'], 'WAITING_USER')
        self.assertNotIn('waiting_users', result)

    def test_worker_blocked_does_not_trigger_review_or_user_question(self):
        runtime.record(self.directory, self.event('T1', 'START'))
        runtime.record(self.directory, self.event('T1', 'WORKER_BLOCKED', report='blocked.json'))
        result = runtime.next_action(self.plan, self.directory)
        self.assertEqual(result['action'], 'BLOCKED')
        self.assertNotIn('waiting_users', result)

    def test_reassignment_of_orphaned_starts_still_requires_review(self):
        start = self.event('T1', 'START')
        runtime.record(self.directory, start)
        for round_number in (2, 3):
            start = self.event(
                'T1', 'START', round_number,
                superseded_start_event_seq=start['seq'],
                superseded_status='ORPHAN',
                superseded_reason='The previous worker exited before reporting.',
            )
            runtime.record(self.directory, start)
        runtime.record(self.directory, self.event('T1', 'WORKER_DONE', 3))
        result = runtime.next_action(self.plan, self.directory)
        self.assertEqual((result['action'], result['task']), ('RECOVER', 'T1'))
        self.assertEqual(result['state']['round'], 3)
        self.assertEqual(result['state']['status'], 'REVIEW_PENDING')

    def test_orphan_reassignment_requires_matching_active_start(self):
        tasks = runtime.load_tasks(self.plan)
        start = self.event('T1', 'START')
        reassignment = self.event(
            'T1', 'START', 2,
            superseded_start_event_seq=start['seq'],
            superseded_status='ORPHAN',
            superseded_reason='The previous worker exited before reporting.',
        )
        for field, value in (
            ('task', 'T2'),
            ('superseded_start_event_seq', 99),
            ('superseded_start_event_seq', True),
            ('superseded_status', 'PASS'),
            ('superseded_reason', ' '),
        ):
            with self.subTest(field=field, value=value):
                with self.assertRaisesRegex(ValueError, 'Overlapping active tasks'):
                    runtime.replay(tasks, [start, dict(reassignment, **{field: value})])

    def test_orphan_reassignment_cannot_supersede_pending_review(self):
        tasks = runtime.load_tasks(self.plan)
        start = self.event('T1', 'START')
        completed = self.event('T1', 'WORKER_DONE')
        reassignment = self.event(
            'T1', 'START', 2,
            superseded_start_event_seq=start['seq'],
            superseded_status='ORPHAN',
            superseded_reason='The previous worker stopped.',
        )
        with self.assertRaisesRegex(ValueError, 'Overlapping active tasks'):
            runtime.replay(tasks, [start, completed, reassignment])

    def test_fail_uses_new_round(self):
        self.complete('T1', 'FAIL')
        result = runtime.next_action(self.plan, self.directory)
        self.assertEqual((result['task'], result['round']), ('T1', 2))
        self.complete('T1', round_number=2)
        self.assertEqual(runtime.next_action(self.plan, self.directory)['task'], 'T2')

    def test_global_reflection_waits_for_a_second_task(self):
        for number in range(1, 5):
            self.complete('T1', 'FAIL', number)
            result = runtime.next_action(self.plan, self.directory)
            self.assertEqual((result['action'], result['round']), ('NEXT', number + 1))
        self.complete('T1', round_number=5)
        result = runtime.next_action(self.plan, self.directory)
        self.assertEqual(result['action'], 'REFLECT')
        self.assertEqual(result['reflection'], dict(scope='task', task='T1', round=5, from_seq=3, review_seq=15))
        self.record_reflection(result['reflection'])
        self.assertEqual(runtime.next_action(self.plan, self.directory)['task'], 'T2')
        self.complete('T2')
        result = runtime.next_action(self.plan, self.directory)
        self.assertEqual(result['action'], 'REFLECT')
        self.assertEqual(result['reflection'], dict(scope='global', task='T2', round=1, number=1, from_seq=3, review_seq=19))
        self.record_reflection(result['reflection'])
        self.assertEqual(runtime.next_action(self.plan, self.directory)['action'], 'FINAL_AUDIT')

    def test_task_reflection_precedes_global_and_carries_its_own_rounds(self):
        self.plan['tasks'][1][1] = []
        for number in range(1, 5):
            self.complete('T1', 'FAIL', number)
        self.complete('T2', 'FAIL')
        result = runtime.next_action(self.plan, self.directory)
        self.assertEqual(result['reflection']['scope'], 'global')
        self.record_reflection(result['reflection'])
        self.complete('T1', round_number=5)
        result = runtime.next_action(self.plan, self.directory)
        self.assertEqual(result['reflection']['scope'], 'task')
        self.record_reflection(result['reflection'])

        for number in range(2, 6):
            self.complete('T2', 'FAIL', number)
        result = runtime.next_action(self.plan, self.directory, deferred=True)
        self.assertEqual((result['action'], result['reflection']['scope']), ('REFLECT', 'task'))
        self.assertEqual((result['reflection']['task'], result['reflection']['from_seq']), ('T2', 15))
        self.record_reflection(result['reflection'])
        result = runtime.next_action(self.plan, self.directory)
        self.assertEqual((result['reflection']['scope'], result['reflection']['number']), ('global', 2))
        self.assertEqual(result['reflection']['from_seq'], 19)

    def test_reflection_stop_only_allows_the_reported_fix(self):
        for number in range(1, 5):
            self.complete('T1', 'FAIL', number)
        self.complete('T1', round_number=5)
        reflection = runtime.next_action(self.plan, self.directory)['reflection']
        self.record_reflection(reflection, 'STOP', reason='Wrong precondition', affected_tasks=['T1'])
        runtime.record(self.directory, self.event('T1', 'INVALIDATE', 5))
        for target in (None, 'T2'):
            result = runtime.next_action(self.plan, self.directory, reflection_fix=target)
            self.assertEqual(result['action'], 'REFLECTION_BLOCKED')
            self.assertEqual(result['reflection']['stop']['reason'], 'Wrong precondition')
        result = runtime.next_action(self.plan, self.directory, reflection_fix='T1')
        self.assertEqual((result['action'], result['task'], result['round']), ('NEXT', 'T1', 6))
        runtime.record(self.directory, self.event('T1', 'START', 6))
        waiting = self.event('T1', 'WAITING_USER', 6)
        runtime.record(self.directory, waiting)
        result = runtime.next_action(self.plan, self.directory, reflection_fix='T1')
        self.assertEqual(result['action'], 'REFLECTION_BLOCKED')
        self.assertEqual(result['waiting_users'][0]['action'], 'ASK')
        decision = 'Required condition verified'
        runtime.record(self.directory, self.event('T1', 'USER_WAIT_UPDATE', 6, action='RESUME',
                                                  wait_event_id=waiting['event_id'], user_decision=decision))
        result = runtime.next_action(self.plan, self.directory, reflection_fix='T1')
        self.assertEqual((result['action'], result['task'], result['round']), ('NEXT', 'T1', 7))
        runtime.record(self.directory, self.event('T1', 'START', 7, user_decision=decision))
        runtime.record(self.directory, self.event('T1', 'WORKER_DONE', 7))
        runtime.record(self.directory, self.event('T1', 'REVIEW_DONE', 7, verdict='PASS'))
        self.assertEqual(runtime.next_action(self.plan, self.directory)['action'], 'REFLECTION_BLOCKED')
        self.record_reflection(reflection)
        self.assertEqual(runtime.next_action(self.plan, self.directory)['task'], 'T2')

    def test_reflection_rejects_a_result_for_a_different_checkpoint(self):
        for number in range(1, 6):
            self.complete('T1', 'FAIL', number)
        reflection = runtime.next_action(self.plan, self.directory)['reflection']
        self.record_reflection(dict(reflection, review_seq=12))
        with self.assertRaisesRegex(ValueError, 'Unexpected reflection result'):
            runtime.next_action(self.plan, self.directory)

    def test_fifth_review_decision_does_not_count_until_recorded(self):
        for number in range(1, 5):
            self.complete('T1', 'FAIL', number)
        runtime.record(self.directory, self.event('T1', 'START', 5))
        runtime.record(self.directory, self.event('T1', 'WORKER_DONE', 5))
        decision = self.event('T1', 'REVIEW_DONE', 5, verdict='PASS')
        predicted = runtime.next_action(self.plan, self.directory, decision)
        self.assertEqual(predicted['action'], 'REFLECT')
        self.assertEqual(runtime.next_action(self.plan, self.directory)['action'], 'RECOVER')
        runtime.record(self.directory, decision)
        with self.assertRaises(FileExistsError):
            runtime.record(self.directory, decision)
        self.assertEqual(runtime.next_action(self.plan, self.directory), predicted)

    def test_temporary_only_allows_scoped_dispatch_and_requires_resolution(self):
        self.complete('T1', 'TEMPORARY', authorization='User approval', allowed_dependents=['T2'])
        self.assertEqual(runtime.next_action(self.plan, self.directory)['task'], 'T2')
        self.complete('T2')
        self.assertEqual(runtime.next_action(self.plan, self.directory)['action'], 'DEFERRED')
        result = runtime.next_action(self.plan, self.directory, deferred=True)
        self.assertEqual((result['task'], result['round']), ('T1', 2))
        runtime.record(self.directory, self.event('T1', 'INVALIDATE'))
        self.assertEqual(runtime.next_action(self.plan, self.directory)['task'], 'T1')
        self.complete('T1', round_number=2)
        self.assertEqual(runtime.next_action(self.plan, self.directory)['task'], 'T2')

    def test_temporary_does_not_authorize_other_dependents(self):
        self.complete('T1', 'TEMPORARY', authorization='User approval', allowed_dependents=['T3'])
        self.assertEqual(runtime.next_action(self.plan, self.directory)['action'], 'BLOCKED')

    def test_resolving_temporary_invalidates_inherited_pass(self):
        self.complete('T1', 'TEMPORARY', authorization='User approval', allowed_dependents=['T2'])
        self.complete('T2')
        self.complete('T1', round_number=2)
        self.assertEqual(runtime.next_action(self.plan, self.directory)['task'], 'T2')

    def test_json_rejects_nonstandard_numeric_constants(self):
        path = self.directory / 'bad.json'
        path.parent.mkdir(parents=True)
        path.write_text('{"value": NaN}', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'Invalid JSON constant'):
            runtime.read_json(path)

    def test_conflicting_sequence_is_rejected(self):
        runtime.record(self.directory, self.event('T1', 'START'))
        event = self.event('T1', 'WORKER_DONE')
        event['seq'] = 1
        runtime.record(self.directory, event)
        with self.assertRaisesRegex(ValueError, 'Conflicting event seq'):
            runtime.next_action(self.plan, self.directory)

    def test_cycles_block_but_do_not_fail_json_syntax(self):
        plan = {'tasks': [{'id': 'T1', 'deps': ['T2']}, {'id': 'T2', 'deps': ['T1']}]}
        path = self.directory / 'plan.json'
        runtime.persist(path, plan)
        self.assertEqual(runtime.read_json(path), plan)
        self.assertEqual(runtime.next_action(plan, self.directory)['action'], 'BLOCKED')

    def test_final_audit_is_separate_from_pass(self):
        self.complete('T1')
        self.complete('T2')
        self.assertEqual(runtime.next_action(self.plan, self.directory)['action'], 'FINAL_AUDIT')

    def test_stale_completion_and_conflicting_sequence_are_rejected(self):
        self.complete('T1', 'FAIL')
        runtime.record(self.directory, self.event('T1', 'START', 2))
        runtime.record(self.directory, self.event('T1', 'WORKER_DONE', 1))
        with self.assertRaisesRegex(ValueError, 'Stale completion'):
            runtime.next_action(self.plan, self.directory)

    def test_atomic_persistence_preserves_existing_file(self):
        path = self.directory / 'result.json'
        runtime.persist(path, {'value': '中文'})
        with self.assertRaises(FileExistsError):
            runtime.persist(path, {'value': 'replacement'})
        self.assertEqual(runtime.read_json(path), {'value': '中文'})
        runtime.persist(path, {'value': 'approved'}, replace=True)
        self.assertEqual(runtime.read_json(path), {'value': 'approved'})


if __name__ == '__main__':
    unittest.main()
