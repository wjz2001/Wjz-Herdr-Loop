import concurrent.futures, contextlib, io, json, os, pathlib, subprocess, sys, tempfile, unittest
from datetime import datetime, timezone
from unittest.mock import patch
from pathlib import Path
import review_dispatch as rd
import runtime


class DispatchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        cwd = os.getcwd()
        os.chdir(self.root)
        self.addCleanup(os.chdir, cwd)
        self.run_dir = self.root / 'R1'
        self.args = self.run_dir, 'T1', 1
        self.rollout = self.root / 'leader.jsonl'
        self.rollout.write_text(json.dumps({'type': 'session_meta', 'payload': {'id': 'leader', 'cwd': str(self.root)}}) + '\n', encoding='utf-8')
        start = dict(run='R1', task='T1', round=1, event_id='s', event='START', seq=1, pane='p2', session_id='worker')
        runtime.record(self.run_dir, start)
        self.report = self.run_dir / 'worker.json'
        self.report.write_bytes(b'test')
        self.done = dict(start, event_id='w', event='WORKER_DONE', seq=2, report='R1/worker.json', ready_for_review=True,
                         report_sha256=rd.hashlib.sha256(b'test').hexdigest())
        env = patch.dict(os.environ, {'HERDR_ENV':'1', 'HERDR_PANE_ID':'p1', 'CODEX_THREAD_ID':'leader'})
        env.start(); self.addCleanup(env.stop)
        rd.arm(*self.args, self.rollout, 'p3', 'reviewer')

    def role(self, pane, session):
        return patch.dict(os.environ, {'HERDR_PANE_ID': pane, 'CODEX_THREAD_ID': session})

    def publish(self):
        with self.role('p2','worker'):
            rd.publish(*self.args,self.done)
            rd.publish(*self.args,self.done)

    def latest(self, kind='task_complete', message='codex-proxy: upstream timed out during send_body', year=None):
        now = datetime.now(timezone.utc)
        if year: now = now.replace(year=year)
        data = {'type':'event_msg','timestamp':now.isoformat(),'payload':{'type':kind,'error':{'message':message,'codex_error_info':{'http_connection_failed':{'http_status_code':504}}}}}
        with self.rollout.open('a',encoding='utf-8') as f:
            f.write(json.dumps(data)+'\n')

    def wait(self):
        return rd.receive(*self.args,0)['status']

    def release(self):
        return rd.release(*self.args, self.done['event_id'], self.done['report_sha256'])

    def test_idle_wait_reads_unchanged_ledger_once(self):
        with self.role('p3', 'reviewer'), patch.object(rd.time, 'sleep') as pause, \
                patch.object(rd.time, 'monotonic', side_effect=[0, 0, 2, 4]), \
                patch.object(runtime, 'load_events', wraps=runtime.load_events) as load:
            self.assertEqual(rd.receive(*self.args, 4), {'status': 'waiting'})
            self.assertEqual(pause.call_count, 2)
            load.assert_called_once_with(self.run_dir)

    def test_wait_detects_publication_and_release(self):
        def finish_work(delay):
            self.publish()
            with self.role('p1', 'leader'):
                self.release()

        with self.role('p3', 'reviewer'), patch.object(rd.time, 'sleep', side_effect=finish_work) as pause:
            result = rd.receive(*self.args, 4)
            self.assertEqual(result['status'], 'accepted')
            self.assertEqual(result['event_id'], self.done['event_id'])
            pause.assert_called_once()

    def test_checkpoint_is_reloaded_after_digest_check(self):
        self.publish()
        self.release()
        verify = rd.verify_report

        def move_checkpoint(directory, binding, event):
            digest = verify(directory, binding, event)
            runtime.record(directory, dict(event, event='REVIEW_DONE', seq=3, event_id='r', verdict='PASS'))
            return digest

        with self.role('p3', 'reviewer'), patch.object(rd, 'verify_report', side_effect=move_checkpoint):
            with self.assertRaisesRegex(ValueError, 'moved'):
                self.wait()
        self.assertFalse((rd.location(*self.args) / 'inbox.json').exists())

    def test_normal_release_ack_loss_and_competing_delivery(self):
        self.publish()
        with self.role('p3','reviewer'): self.assertEqual(self.wait(),'waiting')
        with self.assertRaisesRegex(ValueError, 'DONE does not match'):
            rd.release(*self.args, 'late-event', self.done['report_sha256'])
        self.release()
        self.release()
        with self.role('p3','reviewer'):
            with concurrent.futures.ThreadPoolExecutor(2) as pool:
                self.assertCountEqual([x.result() for x in [pool.submit(self.wait),pool.submit(self.wait)]],['accepted','already_accepted'])

    def test_confirmed_failure_and_late_release(self):
        self.latest()
        self.publish()
        with self.role('p3','reviewer'): self.assertEqual(self.wait(),'accepted')
        self.release()
        with self.role('p3','reviewer'): self.assertEqual(self.wait(),'already_accepted')
        with self.role('p4','other'), self.assertRaises(ValueError): self.wait()

    def test_wrong_digest_and_moved_checkpoint(self):
        self.publish()
        self.latest()
        self.report.write_bytes(b'wrong')
        with self.role('p3','reviewer'), self.assertRaisesRegex(ValueError,'digest'): self.wait()
        runtime.record(self.run_dir, dict(self.done,event='REVIEW_DONE',seq=3,event_id='r',verdict='PASS'))
        with self.role('p3','reviewer'), self.assertRaisesRegex(ValueError,'moved'): self.wait()

    def test_abort_stale_failure_unrelated_failure_and_restart(self):
        self.publish()
        with self.role('p3','reviewer'):
            self.latest(year=2000); self.assertEqual(self.wait(),'waiting')
            self.latest(message='timeout during response_headers'); self.assertEqual(self.wait(),'waiting')
            self.latest(); self.latest('turn_aborted'); self.assertEqual(self.wait(),'waiting')
            self.latest(); self.latest('task_started'); self.assertEqual(self.wait(),'waiting')
            with self.rollout.open('ab') as f: f.write(b'x'*200000)
            self.assertEqual(self.wait(),'waiting')

    def test_conflicting_registration_and_publisher(self):
        with self.assertRaisesRegex(ValueError,'Conflicting'): rd.arm(*self.args,self.rollout,'p4','different')
        with self.assertRaisesRegex(ValueError,'identity'): rd.publish(*self.args,self.done)

    def test_waiting_user_stops_reviewer_and_leader_can_cancel(self):
        waiting = dict(self.done, event_id='u', event='WAITING_USER', seq=2,
                       reason_key='scope', reason='Missing user approval', restore_condition='User chooses a scope')
        with self.role('p2', 'worker'):
            rd.publish(*self.args, waiting)
            with self.assertRaisesRegex(ValueError, 'Conflicting completion'):
                rd.publish(*self.args, self.done)
        runtime.record(self.run_dir, dict(run='R1', task='T2', round=1, event_id='other', event='START', seq=3))
        with self.role('p3', 'reviewer'):
            result = rd.receive(*self.args, 0)
        self.assertEqual(result['status'], 'waiting_user')
        with self.role('p1', 'leader'):
            self.assertEqual(rd.cancel(*self.args), {'status': 'cancelled'})
        with self.role('p3', 'reviewer'):
            self.assertEqual(rd.receive(*self.args, 0)['status'], 'cancelled')

    def test_reviewer_exits_after_waiting_round_has_already_resumed(self):
        waiting = dict(self.done, event_id='u', event='WAITING_USER',
                       reason_key='scope', reason='Need confirmation', restore_condition='User confirms')
        with self.role('p2', 'worker'):
            rd.publish(*self.args, waiting)
        runtime.record(self.run_dir, dict(waiting, event_id='resume', seq=3, event='USER_WAIT_UPDATE',
                                         wait_event_id='u', action='RESUME', user_decision='Scope confirmed'))
        runtime.record(self.run_dir, dict(waiting, event_id='restart', seq=4, event='START', round=2,
                                         user_decision='Scope confirmed'))
        with self.role('p3', 'reviewer'):
            self.assertEqual(self.wait(), 'waiting_user')

    def test_recovers_interrupted_publication_without_exposing_report(self):
        with self.role('p2', 'worker'), patch.object(runtime, 'record', side_effect=OSError('interrupted')):
            with self.assertRaisesRegex(OSError, 'interrupted'):
                rd.publish(*self.args, self.done)
        result = rd.recover(*self.args)
        self.assertEqual((result['event'], result['event_id']), ('WORKER_DONE', self.done['event_id']))
        self.assertNotIn('report', result)
        self.release()
        with self.role('p3', 'reviewer'):
            self.assertEqual(self.wait(), 'accepted')


if __name__ == '__main__':
    unittest.main()
