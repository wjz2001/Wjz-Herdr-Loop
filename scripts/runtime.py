import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile


EVENTS = {'START', 'WORKER_DONE', 'REVIEW_DONE', 'INVALIDATE'}
VERDICTS = {'PASS', 'FAIL', 'BLOCKED', 'TEMPORARY'}


def reject_constant(value):
    raise ValueError(f'Invalid JSON constant: {value}')


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'), parse_constant=reject_constant)


def stdin_json():
    return json.loads(sys.stdin.buffer.read().decode('utf-8-sig'), parse_constant=reject_constant)


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode('utf-8')


def write_result(value):
    line = json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    sys.stdout.buffer.write((line + '\n').encode('utf-8'))


def persist(path, value, replace=False):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(prefix='.pending-', dir=target.parent)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, 'wb') as stream:
            stream.write(encode(value))
            stream.flush()
            os.fsync(stream.fileno())
        if replace:
            os.replace(temporary, target)
        else:
            os.link(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)


def validate_event(event):
    if not isinstance(event, dict):
        raise ValueError('Event must be an object')
    for field in ('run', 'event_id', 'task'):
        if not isinstance(event.get(field), str) or not event[field].strip():
            raise ValueError(f'Missing event field: {field}')
    for field in ('seq', 'round'):
        if type(event.get(field)) is not int or event[field] < 1:
            raise ValueError(f'Invalid event field: {field}')
    if event.get('event') not in EVENTS:
        raise ValueError('Unknown event type')
    if event['event'] in {'WORKER_DONE', 'REVIEW_DONE'}:
        if not isinstance(event.get('report'), str) or not event['report'].strip():
            raise ValueError('Completion requires report path')
    if event['event'] == 'REVIEW_DONE':
        if event.get('verdict') not in VERDICTS:
            raise ValueError('Unknown verdict')
        if event['verdict'] == 'TEMPORARY':
            if not isinstance(event.get('authorization'), str) or not event['authorization'].strip():
                raise ValueError('Temporary dispatch requires authorization')
            dependents = event.get('allowed_dependents')
            if not isinstance(dependents, list) or not dependents:
                raise ValueError('Temporary dispatch requires allowed_dependents')
            if any(not isinstance(task_id, str) or not task_id for task_id in dependents):
                raise ValueError('Invalid allowed_dependents')
    return event


def record(directory, event):
    validate_event(event)
    if event['run'] != Path(directory).name:
        raise ValueError('Run ID must match run directory name')
    identity = hashlib.sha256(event['event_id'].encode('utf-8')).hexdigest()
    path = Path(directory) / 'events' / f'{identity}.json'
    persist(path, event)
    return {'event_path': str(path), 'seq': event['seq']}


def load_tasks(plan):
    if not isinstance(plan, dict) or not isinstance(plan.get('tasks'), list):
        raise ValueError('Unsupported task representation; agent adaptation required')
    tasks = []
    for entry in plan['tasks']:
        if isinstance(entry, list) and len(entry) == 4:
            task = {'id': entry[0], 'deps': entry[1], 'kind': 'implementation'}
        elif isinstance(entry, dict):
            task = dict(entry)
            task.setdefault('deps', [])
        else:
            raise ValueError('Unsupported task entry; agent adaptation required')
        if not isinstance(task.get('id'), str) or not task['id'].strip():
            raise ValueError('Task lacks a usable ID')
        if not isinstance(task['deps'], list) or any(not isinstance(dep, str) for dep in task['deps']):
            raise ValueError(f'Unsupported dependency representation: {task["id"]}')
        tasks.append(task)
    task_ids = [task['id'] for task in tasks]
    if len(set(task_ids)) != len(task_ids):
        raise ValueError('Duplicate task IDs cannot be scheduled')
    known = set(task_ids)
    missing = {dep for task in tasks for dep in task['deps'] if dep not in known}
    if missing:
        raise ValueError(f'Missing dependencies: {sorted(missing)}')
    return tasks


def load_events(directory, decision=None):
    events = [validate_event(read_json(path)) for path in (Path(directory) / 'events').glob('*.json')]
    if decision is not None:
        validate_event(decision)
        if decision['event'] not in {'REVIEW_DONE', 'INVALIDATE'}:
            raise ValueError('Decision must be REVIEW_DONE or INVALIDATE')
        events.append(decision)
    if any(event['run'] != Path(directory).name for event in events):
        raise ValueError('Foreign run event')
    for field in ('seq', 'event_id'):
        values = [event[field] for event in events]
        if len(set(values)) != len(values):
            raise ValueError(f'Conflicting event {field}')
    return sorted(events, key=lambda event: event['seq'])


def invalidate_dependents(tasks, states, task_id):
    affected = {task_id}
    changed = True
    while changed:
        changed = False
        for task in tasks:
            if task['id'] not in affected and any(dep in affected for dep in task['deps']):
                affected.add(task['id'])
                changed = True
    for affected_id in affected - {task_id}:
        if states[affected_id]['status'] == 'PASS':
            states[affected_id]['status'] = 'PENDING'


def replay(tasks, events):
    states = {task['id']: {'status': 'PENDING', 'round': 0} for task in tasks}
    active_start_seq = None
    for event in events:
        task_id = event['task']
        if task_id not in states:
            raise ValueError(f'Event references unknown task: {task_id}')
        state = states[task_id]
        kind = event['event']
        if kind == 'INVALIDATE':
            if event['round'] != state['round'] or state['status'] not in VERDICTS:
                raise ValueError(f'Invalid invalidation: {task_id}')
            invalidate_dependents(tasks, states, task_id)
            state['status'] = 'PENDING'
            continue
        if kind == 'START':
            superseded_seq = event.get('superseded_start_event_seq')
            superseded_reason = event.get('superseded_reason')
            replaces_active_start = (
                state['status'] == 'WORKING'
                and type(superseded_seq) is int
                and superseded_seq == active_start_seq
                and event.get('superseded_status') == 'ORPHAN'
                and isinstance(superseded_reason, str)
                and bool(superseded_reason.strip())
            )
            if any(
                item['status'] in {'WORKING', 'REVIEW_PENDING'}
                and not (item is state and replaces_active_start)
                for item in states.values()
            ):
                raise ValueError('Overlapping active tasks')
            if event['round'] != state['round'] + 1 or state['status'] == 'PASS':
                raise ValueError(f'Invalid start round: {task_id}')
            if state['status'] == 'TEMPORARY':
                invalidate_dependents(tasks, states, task_id)
            state.update(status='WORKING', round=event['round'])
            active_start_seq = event['seq']
        elif event['round'] != state['round']:
            raise ValueError(f'Stale completion: {task_id}')
        elif kind == 'WORKER_DONE':
            if state['status'] != 'WORKING':
                raise ValueError(f'Unexpected worker completion: {task_id}')
            state.update(status='REVIEW_PENDING', worker_report=event['report'])
        else:
            if state['status'] != 'REVIEW_PENDING':
                raise ValueError(f'Review without worker completion: {task_id}')
            state.update(status=event['verdict'], review_report=event['report'])
            if event['verdict'] == 'TEMPORARY':
                state['allowed_dependents'] = event['allowed_dependents']
    return states


def next_action(plan, directory, decision=None, deferred=False):
    tasks = load_tasks(plan)
    events = load_events(directory, decision)
    states = replay(tasks, events)
    result = {'max_seq': max((event['seq'] for event in events), default=0)}
    for task_id, state in states.items():
        if state['status'] in {'WORKING', 'REVIEW_PENDING'}:
            return dict(result, action='RECOVER', task=task_id, state=state)
    temporary = [task['id'] for task in tasks if states[task['id']]['status'] == 'TEMPORARY']
    unresolved = [task for task in tasks if states[task['id']]['status'] not in {'PASS', 'TEMPORARY'}]
    if deferred:
        candidates = [task for task in tasks if task['id'] in temporary] + unresolved
    else:
        candidates = unresolved
    for task in candidates:
        if task.get('enabled', True) is False or states[task['id']]['status'] == 'BLOCKED':
            continue
        satisfied = all(
            states[dep]['status'] == 'PASS' or (
                not deferred and states[dep]['status'] == 'TEMPORARY'
                and task['id'] in states[dep].get('allowed_dependents', [])
            )
            for dep in task['deps']
        )
        if satisfied:
            return dict(result, action='NEXT', task=task['id'], round=states[task['id']]['round'] + 1)
    if unresolved:
        return dict(result, action='BLOCKED', tasks=[task['id'] for task in unresolved], temporary=temporary)
    if temporary:
        return dict(result, action='BLOCKED' if deferred else 'DEFERRED', tasks=temporary)
    return dict(result, action='FINAL_AUDIT')


def main():
    parser = argparse.ArgumentParser(description='Herdr loop durable JSON and scheduling helpers')
    commands = parser.add_subparsers(dest='command', required=True)
    validate_parser = commands.add_parser('validate-json')
    validate_parser.add_argument('path')
    persist_parser = commands.add_parser('persist')
    persist_parser.add_argument('path')
    persist_parser.add_argument('--replace', action='store_true')
    record_parser = commands.add_parser('record')
    record_parser.add_argument('directory')
    next_parser = commands.add_parser('next')
    next_parser.add_argument('plan')
    next_parser.add_argument('directory')
    next_parser.add_argument('--decision', action='store_true')
    next_parser.add_argument('--deferred', action='store_true')
    args = parser.parse_args()
    try:
        if args.command == 'validate-json':
            read_json(args.path)
            result = {'json_valid': True}
        elif args.command == 'persist':
            persist(args.path, stdin_json(), args.replace)
            result = {'persisted': args.path}
        elif args.command == 'record':
            result = record(args.directory, stdin_json())
        else:
            result = next_action(read_json(args.plan), args.directory, stdin_json() if args.decision else None, args.deferred)
    except (OSError, ValueError, TypeError, KeyError) as error:
        write_result({'action': 'BLOCKED', 'error': str(error)})
        return 1
    write_result(result)
    return 0


if __name__ == '__main__':
    sys.exit(main())
