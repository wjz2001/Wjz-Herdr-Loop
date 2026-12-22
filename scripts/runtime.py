import argparse
from collections import defaultdict, deque
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import time


WORKER_RESULTS = {'WORKER_DONE', 'WAITING_USER', 'WORKER_BLOCKED'}
EVENTS = WORKER_RESULTS | {'START', 'REVIEW_DONE', 'INVALIDATE', 'REFLECTION_DONE', 'USER_WAIT_UPDATE'}
WAIT_STATES = {'WAITING_USER', 'SUSPENDED'}
USER_WAIT_SECONDS = 15 * 60
VERDICTS = {'PASS', 'FAIL', 'BLOCKED', 'TEMPORARY'}
REFLECTION_INTERVAL = 5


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
    if event['event'] in WORKER_RESULTS | {'REVIEW_DONE'}:
        if not isinstance(event.get('report'), str) or not event['report'].strip():
            raise ValueError('Completion requires report path')
    if event['event'] == 'WORKER_DONE':
        if event.get('ready_for_review') is not True:
            raise ValueError('WORKER_DONE requires ready_for_review')
        digest = event.get('report_sha256')
        if not isinstance(digest, str) or len(digest) != 64 or any(char not in '0123456789abcdef' for char in digest):
            raise ValueError('WORKER_DONE requires report_sha256')
    if event['event'] == 'WAITING_USER':
        for field in ('reason_key', 'reason', 'restore_condition'):
            if not isinstance(event.get(field), str) or not event[field].strip():
                raise ValueError(f'Waiting user requires {field}')
    if event['event'] == 'USER_WAIT_UPDATE':
        action = event.get('action')
        if action not in {'ASK', 'SUSPEND', 'RESUME', 'CANCEL'}:
            raise ValueError('Unknown user wait action')
        if not isinstance(event.get('wait_event_id'), str) or not event['wait_event_id'].strip():
            raise ValueError('User wait update requires wait_event_id')
        if action == 'ASK' and (type(event.get('asked_at')) is not int or event['asked_at'] <= 0):
            raise ValueError('User question requires asked_at (Unix seconds)')
        if action == 'RESUME':
            decision = event.get('user_decision')
            if not isinstance(decision, str) or not decision.strip():
                raise ValueError('Resuming waiting task requires user_decision')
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
    if event['event'] == 'REFLECTION_DONE':
        if event.get('scope') not in {'task', 'global'} or event.get('verdict') not in {'FINE', 'STOP'}:
            raise ValueError('Invalid reflection result')
        review_seq = event.get('review_seq')
        if type(review_seq) is not int or not 1 <= review_seq < event['seq']:
            raise ValueError('Invalid reflection review sequence')
        if event['verdict'] == 'STOP':
            reason = event.get('reason')
            affected = event.get('affected_tasks')
            if not isinstance(reason, str) or not reason.strip():
                raise ValueError('Reflection stop requires a reason')
            if not isinstance(affected, list) or any(not isinstance(task, str) or not task.strip() for task in affected):
                raise ValueError('Invalid reflection affected tasks')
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
            task_id, deps, op, check = entry
            task = dict(id=task_id, deps=deps, kind='implementation', op=op, check=check)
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
    questions = {}
    for event in events:
        task_id = event['task']
        kind = event['event']
        if kind == 'REFLECTION_DONE':
            continue
        if task_id not in states:
            raise ValueError(f'Event references unknown task: {task_id}')
        state = states[task_id]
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
            if state['status'] in WAIT_STATES | {'CANCELLED'}:
                raise ValueError('Waiting or cancelled task cannot start without a resume update')
            if 'user_decision' in state and event.get('user_decision') != state['user_decision']:
                raise ValueError('START requires the recorded user_decision')
            if state['status'] == 'TEMPORARY':
                invalidate_dependents(tasks, states, task_id)
            states[task_id] = {'status': 'WORKING', 'round': event['round']}
            active_start_seq = event['seq']
        elif event['round'] != state['round']:
            raise ValueError(f'Stale completion: {task_id}')
        elif kind == 'WORKER_DONE':
            if state['status'] != 'WORKING':
                raise ValueError(f'Unexpected worker completion: {task_id}')
            state.update(status='REVIEW_PENDING', worker_report=event['report'])
        elif kind in {'WAITING_USER', 'WORKER_BLOCKED'}:
            if state['status'] != 'WORKING':
                raise ValueError(f'Unexpected worker result: {task_id}')
            if kind == 'WORKER_BLOCKED':
                state.update(status='BLOCKED', worker_report=event['report'])
                continue
            reason_key = event['reason_key']
            state.update(
                status='WAITING_USER',
                wait_event_id=event['event_id'],
                reason_key=reason_key,
                waiting_report=event['report'],
                waiting_reason=event['reason'],
                restore_condition=event['restore_condition'],
                asked_at=questions.get((task_id, reason_key)),
            )
        elif kind == 'USER_WAIT_UPDATE':
            action = event['action']
            pending_resume = state['status'] == 'PENDING' and 'user_decision' in state
            if (event['wait_event_id'] != state.get('wait_event_id')
                    or not (state['status'] in WAIT_STATES or pending_resume)):
                raise ValueError(f'Unexpected user wait update: {task_id}')
            if action == 'ASK':
                if state['status'] != 'WAITING_USER' or state['asked_at'] is not None:
                    raise ValueError(f'User question already recorded or closed: {task_id}')
                state['asked_at'] = event['asked_at']
                questions[task_id, state['reason_key']] = event['asked_at']
            elif action == 'RESUME':
                state.update(status='PENDING', user_decision=event['user_decision'])
            else:
                state['status'] = 'SUSPENDED' if action == 'SUSPEND' else 'CANCELLED'
                state.pop('user_decision', None)
        else:
            if state['status'] != 'REVIEW_PENDING':
                raise ValueError(f'Review without worker completion: {task_id}')
            state.update(status=event['verdict'], review_report=event['report'])
            if event['verdict'] == 'TEMPORARY':
                state['allowed_dependents'] = event['allowed_dependents']
    return states


def pending_reflection(queues, stopped):
    if stopped is not None:
        return queues[stopped['scope']][0]
    for scope in ('task', 'global'):
        if queues[scope]:
            return queues[scope][0]
    return None


def reflection_due(events):
    queues = {'task': deque(), 'global': deque()}
    task_reviews = defaultdict(list)
    global_reviews = []
    global_tasks = set()
    global_number = 0
    stopped = None
    for event in events:
        if event['event'] == 'REVIEW_DONE':
            checkpoint = {field: event[field] for field in ('task', 'round')}
            checkpoint['review_seq'] = event['seq']
            reviews = task_reviews[event['task']]
            reviews.append(event['seq'])
            if len(reviews) == REFLECTION_INTERVAL:
                queues['task'].append(dict(checkpoint, scope='task', from_seq=reviews[0]))
                reviews.clear()
            global_reviews.append(event['seq'])
            global_tasks.add(event['task'])
            if len(global_reviews) >= REFLECTION_INTERVAL and len(global_tasks) >= 2:
                global_number += 1
                queues['global'].append(dict(checkpoint, scope='global', from_seq=global_reviews[0], number=global_number))
                global_reviews.clear()
                global_tasks.clear()
        elif event['event'] == 'REFLECTION_DONE':
            checkpoint = pending_reflection(queues, stopped)
            if checkpoint is None or any(
                checkpoint[field] != event[field] for field in ('scope', 'task', 'round', 'review_seq')
            ):
                raise ValueError('Unexpected reflection result')
            if event['verdict'] == 'STOP':
                stopped = event
            else:
                queues[checkpoint['scope']].popleft()
                stopped = None
    checkpoint = pending_reflection(queues, stopped)
    if stopped is not None:
        return dict(checkpoint, stop=stopped)
    return checkpoint


def waiting_users(states):
    updates = []
    now = time.time()
    for task_id, state in states.items():
        if state['status'] != 'WAITING_USER':
            continue
        item = dict(task=task_id, round=state['round'], wait_event_id=state['wait_event_id'])
        if state['asked_at'] is None:
            updates.append(dict(item, action='ASK', reason_key=state['reason_key'],
                                reason=state['waiting_reason'], restore_condition=state['restore_condition']))
        elif now >= state['asked_at'] + USER_WAIT_SECONDS:
            updates.append(dict(item, action='SUSPEND'))
    return updates


def add_waiting_users(result, waiting):
    return dict(result, waiting_users=waiting) if waiting else result


def next_action(plan, directory, decision=None, deferred=False, reflection_fix=None):
    tasks = load_tasks(plan)
    events = load_events(directory, decision)
    states = replay(tasks, events)
    result = {'max_seq': max((event['seq'] for event in events), default=0)}
    waiting = waiting_users(states)
    reflection = reflection_due(events)
    for task_id, state in states.items():
        if state['status'] in {'WORKING', 'REVIEW_PENDING'}:
            return add_waiting_users(
                dict(result, action='RECOVER', task=task_id,
                     state={field: state[field] for field in ('status', 'round')}), waiting
            )
    if reflection is not None:
        stopped = reflection.get('stop')
        action = 'REFLECTION_BLOCKED' if stopped else 'REFLECT'
        if reflection_fix is None or stopped is None or reflection_fix not in stopped['affected_tasks']:
            return add_waiting_users(dict(result, action=action, reflection=reflection), waiting)
    elif reflection_fix is not None:
        return dict(result, action='BLOCKED', error='No reflection stop for this fix')
    temporary = [task['id'] for task in tasks if states[task['id']]['status'] == 'TEMPORARY']
    unresolved = [task for task in tasks if states[task['id']]['status'] not in {'PASS', 'TEMPORARY'}]
    if deferred:
        candidates = [task for task in tasks if task['id'] in temporary] + unresolved
    else:
        candidates = unresolved
    if reflection_fix is not None:
        candidates = [task for task in candidates if task['id'] == reflection_fix]
    for task in candidates:
        if task.get('enabled', True) is False or states[task['id']]['status'] in WAIT_STATES | {'BLOCKED', 'CANCELLED'}:
            continue
        satisfied = all(
            states[dep]['status'] == 'PASS' or (
                not deferred and states[dep]['status'] == 'TEMPORARY'
                and task['id'] in states[dep].get('allowed_dependents', [])
            )
            for dep in task['deps']
        )
        if satisfied:
            return add_waiting_users(
                dict(result, action='NEXT', task=task['id'], round=states[task['id']]['round'] + 1),
                waiting,
            )
    if reflection is not None:
        return add_waiting_users(dict(result, action='REFLECTION_BLOCKED', reflection=reflection), waiting)
    for status in ('WAITING_USER', 'SUSPENDED'):
        matching = {task['id']: states[task['id']] for task in unresolved if states[task['id']]['status'] == status}
        if matching:
            task_id = next(iter(matching))
            idle = dict(result, action=status, task=task_id, round=matching[task_id]['round'])
            deadlines = [state['asked_at'] + USER_WAIT_SECONDS for state in matching.values()
                         if state['asked_at'] is not None]
            if status == 'WAITING_USER' and deadlines:
                idle['suspend_at'] = min(deadlines)
            return add_waiting_users(idle, waiting)
    if unresolved:
        return dict(result, action='BLOCKED', tasks=[task['id'] for task in unresolved], temporary=temporary)
    if temporary:
        return dict(result, action='BLOCKED' if deferred else 'DEFERRED', tasks=temporary)
    return dict(result, action='FINAL_AUDIT')


def manifest_location(directory, task_id=None):
    name = 'run.json' if task_id is None else (
        f'task-{hashlib.sha256(task_id.encode("utf-8")).hexdigest()}.json'
    )
    return Path(directory) / 'manifests' / name


def manifest(plan_path, directory, task_id=None):
    plan_path = Path(plan_path).resolve()
    plan_bytes = plan_path.read_bytes()
    plan = json.loads(plan_bytes.decode('utf-8-sig'), parse_constant=reject_constant)
    events = load_events(directory)
    target = manifest_location(directory, task_id).resolve()
    result = {
        'run': Path(directory).name,
        'plan': str(plan_path),
        'plan_sha256': hashlib.sha256(plan_bytes).hexdigest(),
        'max_seq': max((event['seq'] for event in events), default=0),
        'manifest_path': str(target),
    }
    if target.exists():
        cached = read_json(target)
        if all(cached.get(field) == value for field, value in result.items()):
            return result
    tasks = load_tasks(plan)
    states = replay(tasks, events)
    metadata = result.copy()
    if task_id is None:
        result['tasks'] = [
            {'id': task['id'], 'status': states[task['id']]['status'], 'round': states[task['id']]['round']}
            for task in tasks
        ]
    else:
        task = next((item for item in tasks if item['id'] == task_id), None)
        if task is None:
            raise ValueError(f'Unknown task: {task_id}')
        task_fields = ('id', 'goal', 'deps', 'kind', 'source_refs', 'requirement_ids', 'write_scope', 'acceptance', 'op', 'check')
        result['task'] = {field: task[field] for field in task_fields if field in task}
        state = states[task_id]
        result['state'] = {
            field: state[field]
            for field in ('status', 'round', 'review_report', 'waiting_report', 'user_decision')
            if field in state
        }
    persist(target, result, replace=True)
    return metadata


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
    next_parser.add_argument('--reflection-fix', metavar='TASK')
    manifest_parser = commands.add_parser('manifest')
    manifest_parser.add_argument('plan')
    manifest_parser.add_argument('directory')
    manifest_parser.add_argument('--task')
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
        elif args.command == 'manifest':
            result = manifest(args.plan, args.directory, args.task)
        else:
            result = next_action(
                read_json(args.plan), args.directory, stdin_json() if args.decision else None,
                args.deferred, args.reflection_fix,
            )
    except (OSError, ValueError, TypeError, KeyError) as error:
        write_result({'action': 'BLOCKED', 'error': str(error)})
        return 1
    write_result(result)
    return 0


if __name__ == '__main__':
    sys.exit(main())
