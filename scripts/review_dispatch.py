import argparse
import hashlib
import json
import os
import time
from pathlib import Path

import runtime


def immutable(path, data):
    try:
        runtime.persist(path, data)
    except FileExistsError:
        if runtime.read_json(path) != data:
            raise ValueError(f'Conflicting registration: {path.name}')
        return False
    return True


def location(directory, task, number):
    if not task or number < 1:
        raise ValueError('Invalid task or round')
    key = hashlib.sha256(task.encode('utf-8')).hexdigest()
    return directory / 'review-dispatch' / key / str(number)


def session_info(path):
    with path.open('rb') as stream:
        header = json.loads(stream.readline())
    if header.get('type') != 'session_meta':
        raise ValueError('Invalid leader rollout')
    return header['payload']


def upload_failure(path):
    # Read complete lines backwards. Ignore a partial final append.
    with path.open('rb') as stream:
        stream.seek(0, 2)
        at = stream.tell()
        remainder = b''
        tail = True
        while at:
            count = min(65536, at)
            at -= count
            stream.seek(at)
            parts = (stream.read(count) + remainder).split(b'\n')
            if tail and len(parts) == 1:
                continue
            if tail:
                parts.pop()
                tail = False
            remainder = parts.pop(0) if parts else b''
            for line in reversed(parts):
                if b'"event_msg"' not in line:
                    continue
                item = json.loads(line)
                if item.get('type') != 'event_msg':
                    continue
                event = item['payload']
                kind = event.get('type')
                if kind in ('task_started', 'turn_aborted'):
                    return None
                if kind == 'task_complete':
                    error = event.get('error') or {}
                    message = error.get('message', '')
                    if ('codex-proxy:' in message and 'during send_body' in message
                            and error.get('codex_error_info', {}).get('http_connection_failed', {}).get('http_status_code') in (502, 504)):
                        return item['timestamp']
                    return None
    return None


def current(directory, task, number):
    return active_checkpoint(runtime.load_events(directory), task, number)


def latest(directory, task, number):
    events = [
        event for event in runtime.load_events(directory)
        if event['task'] == task
        and event['event'] not in {'USER_WAIT_UPDATE', 'REFLECTION_DONE'}
    ]
    if not events:
        raise ValueError('Run has no checkpoint')
    event = events[-1]
    if event['round'] == number:
        return event
    for previous in reversed(events):
        if previous['round'] == number and previous['event'] in {'WAITING_USER', 'WORKER_BLOCKED'}:
            return previous
    raise ValueError('Checkpoint moved')


def active_checkpoint(events, task, number):
    task_events = [
        event for event in events
        if event['task'] == task and event['event'] not in {'USER_WAIT_UPDATE', 'REFLECTION_DONE'}
    ]
    if not task_events:
        raise ValueError('Run has no checkpoint')
    event = task_events[-1]
    if (event['round'], event['event']) not in (
            (number, 'START'), (number, 'WORKER_DONE')):
        raise ValueError('Checkpoint moved or review already finished')
    return event


def identity():
    session = os.environ.get('CODEX_THREAD_ID')
    pane = os.environ.get('HERDR_PANE_ID')
    if os.environ.get('HERDR_ENV') != '1' or not session or not pane:
        raise ValueError('A registered Codex session inside Herdr is required')
    return [pane, session]


def arm(directory, task, number, leader_path, receiver_pane, receiver_session):
    slot = location(directory, task, number)
    leader = identity()
    metadata = session_info(leader_path)
    cwd = Path(metadata['cwd']).resolve()
    if (metadata['id'] != leader[1] or cwd != Path.cwd().resolve()
            or not directory.resolve().is_relative_to(cwd)
            or leader[0] == receiver_pane or leader[1] == receiver_session
            or not receiver_pane or not receiver_session):
        raise ValueError('Leader or reviewer identity mismatch')
    events = runtime.load_events(directory)
    if active_checkpoint(events, task, number)['event'] != 'START':
        raise ValueError('Bind the reviewer before worker publication')
    starts = [e for e in events if e['event'] == 'START'
              and (e['task'], e['round']) == (task, number)]
    if len(starts) != 1:
        raise ValueError('Missing unique start event')
    start_name = hashlib.sha256(starts[0]['event_id'].encode('utf-8')).hexdigest() + '.json'
    since = (directory / 'events' / start_name).stat().st_mtime
    binding = {'leader': leader, 'receiver': [receiver_pane, receiver_session],
               'rollout': str(leader_path.resolve()), 'cwd': str(cwd), 'since': since}
    immutable(slot / 'binding.json', binding)
    return {'status': 'armed'}


def publish(directory, task, number, payload):
    slot = location(directory, task, number)
    binding = runtime.read_json(slot / 'binding.json')
    if identity() != [payload.get('pane'), payload.get('session_id')]:
        raise ValueError('Worker identity mismatch')
    return publish_result(directory, task, number, slot, binding, payload)


def recover(directory, task, number):
    slot = location(directory, task, number)
    binding = runtime.read_json(slot / 'binding.json')
    if binding['leader'] != identity():
        raise ValueError('Leader identity mismatch')
    payload = runtime.read_json(slot / 'completion.json')
    result = publish_result(directory, task, number, slot, binding, payload)
    return dict(result, event=payload['event'], event_id=payload['event_id'],
                report_sha256=payload['report_sha256'])


def publish_result(directory, task, number, slot, binding, payload):
    runtime.validate_event(payload)
    if payload['event'] not in runtime.WORKER_RESULTS or (payload['task'], payload['round']) != (task, number):
        raise ValueError('Worker result identity mismatch')
    if payload['run'] != directory.name:
        raise ValueError('Run identity mismatch')
    event = latest(directory, task, number)
    if event != payload:
        if event['event'] != 'START':
            raise ValueError('Conflicting completion')
        if (event.get('pane'), event.get('session_id')) != (payload.get('pane'), payload.get('session_id')):
            raise ValueError('Worker does not own the active round')
        if payload['seq'] != event['seq'] + 1:
            raise ValueError('Worker result does not use the reserved sequence')
        verify_report(directory, binding, payload)
        immutable(slot / 'completion.json', payload)
        try:
            runtime.record(directory, payload)
        except FileExistsError:
            if latest(directory, task, number) != payload:
                raise
    return {'status': 'published', 'seq': payload['seq']}


def verify_report(directory, binding, event):
    root = Path(binding['cwd'])
    path = (root / event['report']).resolve()
    if not path.is_relative_to(directory.resolve()):
        raise ValueError('Report outside run')
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != event.get('report_sha256'):
        raise ValueError('Report digest mismatch')
    return digest


def release(directory, task, number, event_id, report_sha256):
    slot = location(directory, task, number)
    binding = runtime.read_json(slot / 'binding.json')
    if binding['leader'] != identity():
        raise ValueError('Leader identity mismatch')
    e = current(directory, task, number)
    if e['event'] != 'WORKER_DONE':
        raise ValueError('Worker completion pending')
    if (event_id, report_sha256) != (e['event_id'], e['report_sha256']):
        raise ValueError('DONE does not match the published event and digest')
    immutable(slot / 'release.json', {'event_id': event_id, 'seq': e['seq']})
    return {'status': 'released'}


def cancel(directory, task, number):
    slot = location(directory, task, number)
    binding = runtime.read_json(slot / 'binding.json')
    if binding['leader'] != identity():
        raise ValueError('Leader identity mismatch')
    event = latest(directory, task, number)
    if event['event'] not in {'WAITING_USER', 'WORKER_BLOCKED'}:
        raise ValueError('Round has no incomplete worker result')
    ticket = {'event_id': event['event_id'], 'seq': event['seq']}
    immutable(slot / 'cancel.json', ticket)
    return {'status': 'cancelled'}


def event_versions(directory):
    with os.scandir(directory / 'events') as entries:
        return {entry.name: (entry.stat().st_mtime_ns, entry.stat().st_size)
                for entry in entries if entry.name.lower().endswith('.json')}


def receive(directory, task, number, seconds):
    from datetime import datetime
    slot = location(directory, task, number)
    binding = runtime.read_json(slot / 'binding.json')
    if binding['receiver'] != identity():
        raise ValueError('Only the registered reviewer can receive this dispatch')
    rollout = Path(binding['rollout'])
    if session_info(rollout)['id'] != binding['leader'][1]:
        raise ValueError('Leader rollout changed')
    end = time.monotonic() + min(55, max(0, seconds))
    release_path = slot / 'release.json'
    cancel_path = slot / 'cancel.json'
    inbox_path = slot / 'inbox.json'
    previous_versions = None
    while True:
        versions = event_versions(directory)
        if versions != previous_versions:
            event = latest(directory, task, number)
            previous_versions = versions
        if cancel_path.exists():
            return {'status': 'cancelled', 'event_id': event['event_id']}
        if event['event'] in {'WAITING_USER', 'WORKER_BLOCKED'}:
            return {'status': event['event'].lower(), 'event_id': event['event_id']}
        if event['event'] not in {'START', 'WORKER_DONE'}:
            raise ValueError('Checkpoint moved or review already finished')
        if event['event'] == 'WORKER_DONE':
            checkpoint = {'event_id': event['event_id'], 'seq': event['seq']}
            released = release_path.exists() and runtime.read_json(release_path) == checkpoint
            failure = None if released or inbox_path.exists() else upload_failure(rollout)
            since = binding['since']
            if inbox_path.exists() or released or (failure and datetime.fromisoformat(failure).timestamp() >= since):
                digest = verify_report(directory, binding, event)
                if current(directory, task, number) != event:
                    raise ValueError('Checkpoint changed during verification')
                ticket = dict(checkpoint, run=directory.name, task=task, round=number,
                              report=event['report'], report_sha256=digest, receiver=binding['receiver'])
                fresh = immutable(inbox_path, ticket)
                return dict(ticket, status='accepted' if fresh else 'already_accepted')
        remaining = end - time.monotonic()
        if remaining <= 0:
            return {'status': 'waiting'}
        time.sleep(min(2, remaining))


def main():
    parser = argparse.ArgumentParser()
    subs = parser.add_subparsers(dest='operation', required=True)
    for name in ('arm', 'publish', 'recover', 'release', 'cancel', 'wait'):
        sub = subs.add_parser(name)
        sub.add_argument('directory', type=Path)
        sub.add_argument('task')
        sub.add_argument('round', type=int)
        if name == 'arm':
            sub.add_argument('rollout', type=Path)
            sub.add_argument('reviewer_pane')
            sub.add_argument('reviewer_session')
        if name == 'release':
            sub.add_argument('event_id')
            sub.add_argument('report_sha256')
        if name == 'wait':
            sub.add_argument('--seconds', type=int, default=55)
    args = parser.parse_args()
    scope = args.directory, args.task, args.round
    try:
        if args.operation == 'arm':
            result = arm(*scope, args.rollout, args.reviewer_pane, args.reviewer_session)
        elif args.operation == 'publish':
            result = publish(*scope, runtime.stdin_json())
        elif args.operation == 'recover':
            result = recover(*scope)
        elif args.operation == 'release':
            result = release(*scope, args.event_id, args.report_sha256)
        elif args.operation == 'cancel':
            result = cancel(*scope)
        else:
            result = receive(*scope, args.seconds)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        runtime.write_result({'status': 'blocked', 'error': str(exc)})
        return 1
    runtime.write_result(result)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
