"""Prepare contest records on the Mac; pack and project runs offline."""
import argparse
import base64
import copy
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
from types import SimpleNamespace
from urllib.parse import quote

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import public

CONTESTS = 'stillaloneorg/contests'
REGISTRY = 'stillaloneorg/index'
UTC = datetime.timezone.utc
WEEK = datetime.timedelta(days=7)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def gh(endpoint, payload=None):
    command = ['gh', 'api', endpoint]
    if payload is not None:
        command += ['--method', 'POST', '--input', '-']
    result = subprocess.run(command, input=public.dumps(payload) if payload is not None else None,
                            capture_output=True, check=True, timeout=60)
    return json.loads(result.stdout)


def remote_file(repository, name, ref):
    result = gh(f'repos/{repository}/contents/{quote(name, safe="/")}?ref={quote(ref, safe="")}')
    public.require(result['encoding'] == 'base64', 'github_file')
    return base64.b64decode(result['content'])


def head(repository=CONTESTS):
    value = gh(f'repos/{repository}/commits/main')['sha']
    public.commit(value)
    return value


def propose(args, path, operator):
    """Create a signed-off proposal with gh; Fred alone merges it."""
    name = operator.get('name') or operator['login']
    email = operator.get('email') or f"{operator['id']}+{operator['login']}@users.noreply.github.com"
    public.require(all(type(v) is str and '\n' not in v and '\r' not in v for v in (name, email)),
                   'operator')
    base = head()
    tree = gh(f'repos/{CONTESTS}/git/commits/{base}')['tree']['sha']
    blob = gh(f'repos/{CONTESTS}/git/blobs', {
        'content': base64.b64encode(path.read_bytes()).decode('ascii'), 'encoding': 'base64'})['sha']
    tree = gh(f'repos/{CONTESTS}/git/trees', {
        'base_tree': tree, 'tree': [{'path': path.relative_to(Path.cwd()).as_posix(),
                                   'mode': '100644', 'type': 'blob', 'sha': blob}]})['sha']
    reasons = {'announce': 'Allow practice before choosing the first weekly close.',
               'open': 'Pin the approved kit and incumbent for the next weekly window.',
               'review': 'Bind the review to the fetched entry bytes before practice or admission.',
               'freeze': 'Keep the observed receipts and admission outcomes fixed for scoring.',
               'phase': 'Record the operator phase without changing frozen evidence.',
               'publish': 'Publish agreed replays and the mechanically computed standings.',
               'correct': 'Correct published results while retaining the frozen inputs and history.',
               'batch': 'Publish counts while candidates wait for the checking intake.'}
    title = f'{args.project}: {args.command} contest record'
    body = reasons[args.command]
    message = f'{title}\n\n{body}\n\nSigned-off-by: {name} <{email}>\n'
    committed = gh(f'repos/{CONTESTS}/git/commits', {
        'message': message, 'tree': tree, 'parents': [base]})['sha']
    branch = f'feat/rounds-{args.project}-{args.command}-{secrets.token_hex(4)}'
    gh(f'repos/{CONTESTS}/git/refs', {'ref': 'refs/heads/' + branch, 'sha': committed})
    result = subprocess.run(['gh', 'pr', 'create', '--repo', CONTESTS, '--base', 'main',
                             '--head', branch, '--title', title, '--body', body],
                            capture_output=True, text=True, check=True, timeout=60)
    print(result.stdout.strip())


def folder(project):
    public.slug(project)
    return Path.cwd() / 'rounds' / project


def round_path(project, number):
    return folder(project) / f'round-{number:03}.json'


def rounds(project):
    return [read(p) for p in sorted(folder(project).glob('round-*.json'))]


def kit_settings(record):
    return read(Path.cwd() / 'kits' / record['kit'] / 'kit.json')


def replay_evidence(fingerprint, scorer=None):
    """Read only the Records table, never prose mentioning an old replay. Return the scorer
    commit of the last row for this kit with both replays agreed (or require the given one)."""
    content = (Path.cwd() / 'docs/scorer-runbook.md').read_text(encoding='utf-8')
    in_records, columns, found = False, None, None
    for line in content.splitlines():
        if line.startswith('## '):
            in_records = line == '## Records'
            columns = None
        if not in_records or not line.startswith('|'):
            continue
        cells = [cell.strip() for cell in line.strip().strip('|').split('|')]
        if columns is None:
            columns = cells
            continue
        if len(cells) != len(columns):
            continue
        row = dict(zip(columns, cells))
        if (row.get('Kit SHA-256') == fingerprint and scorer in (None, row.get('Scorer commit'))
                and row.get('Replay') == 'agreed' and row.get('Independent replay') == 'agreed'):
            found = row.get('Scorer commit')
    public.require(found is not None, 'independent_replay')
    public.commit(found)
    return found


def on_main(commit, limit=1000):
    """The row's commit must be one of main's own first-parent commits, never a side branch's."""
    current = head()
    for _ in range(limit):
        if current == commit:
            return
        parents = gh(f'repos/{CONTESTS}/commits/{current}')['parents']
        if not parents:
            break
        current = parents[0]['sha']
    raise public.RecordError('scorer_commit')


def yaml_scalar(text):
    text = text.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in '"\'':
        public.require(text[0] not in text[1:-1] and '\\' not in text, 'registry_format')
        return text[1:-1]
    if text in ('', 'null', '~'):
        return None
    if text in ('true', 'false'):
        return text == 'true'
    if re.fullmatch(r'-?[0-9]+', text):
        return int(text)
    if re.fullmatch(r'-?[0-9]+\.[0-9]+', text):
        return float(text)
    public.require(text[0] not in '{}[],:#&*!|>%@`"\'-?' and ': ' not in text, 'registry_format')
    return text


def yaml_flow(text, i):
    while text[i] == ' ':
        i += 1
    if text[i] not in '{[':
        match = re.compile(r'"[^"]*"|\'[^\']*\'|[^{}\[\],:]+').match(text, i)
        public.require(match is not None, 'registry_format')
        return yaml_scalar(match.group()), match.end()
    close, result = ('}', {}) if text[i] == '{' else (']', [])
    i += 1
    while True:
        while text[i] == ' ':
            i += 1
        if text[i] == close:
            return result, i + 1
        if close == '}':
            key, i = yaml_flow(text, i)
            public.require(type(key) is str and key not in result and text[i] == ':', 'registry_format')
            result[key], i = yaml_flow(text, i + 1)
        else:
            item, i = yaml_flow(text, i)
            result.append(item)
        while text[i] == ' ':
            i += 1
        public.require(text[i] in (',', close), 'registry_format')
        i += text[i] == ','


def yaml_value(text):
    text = text.strip()
    if text[:1] not in ('{', '['):
        return yaml_scalar(text)
    value, end = yaml_flow(text, 0)
    public.require(not text[end:].strip(), 'registry_format')
    return value


def yaml_block(lines, i, indent):
    if lines[i][1].startswith('- '):
        items = []
        while i < len(lines) and lines[i][0] == indent and lines[i][1].startswith('- '):
            items.append(yaml_value(lines[i][1][2:]))
            i += 1
        return items, i
    mapping = {}
    while i < len(lines) and lines[i][0] == indent:
        key, colon, rest = lines[i][1].partition(':')
        public.require(colon and re.fullmatch(r'[A-Za-z0-9_]+', key) and key not in mapping
                       and rest[:1] in ('', ' '), 'registry_format')
        i += 1
        if rest.strip():
            mapping[key] = yaml_value(rest)
        elif i < len(lines) and (lines[i][0] > indent or
                                 lines[i][0] == indent and lines[i][1].startswith('- ')):
            mapping[key], i = yaml_block(lines, i, lines[i][0])
        else:
            mapping[key] = None
    return mapping, i


def registry_yaml(data):
    """Read an index project file: block mappings and lists, one-line flow collections and
    plain or simply quoted scalars. Anything else (anchors, block scalars, tabs) is refused."""
    lines = []
    for raw in data.decode('utf-8').splitlines():
        public.require('\t' not in raw, 'registry_format')
        quote, cut = None, len(raw)
        for index, char in enumerate(raw):
            if quote:
                quote = None if char == quote else quote
            elif char in '"\'' and (index == 0 or raw[index - 1] in ' :[{,'):
                quote = char
            elif char == '#' and (index == 0 or raw[index - 1] == ' '):
                cut = index
                break
        line = raw[:cut].rstrip()
        if line.strip() and line.strip() != '---':
            lines.append((len(line) - len(line.lstrip(' ')), line.strip()))
    try:
        value, end = yaml_block(lines, 0, 0) if lines else ({}, 0)
    except IndexError:
        raise public.RecordError('registry_format') from None
    public.require(end == len(lines) and type(value) is dict, 'registry_format')
    return value


def opening(project, pinned=None):
    registry_commit = head(REGISTRY)
    # The index publishes projects/<id>.yaml; read it at the commit the round records.
    registry = registry_yaml(remote_file(REGISTRY, f'projects/{project}.yaml', registry_commit))
    public.require(registry['id'] == project and registry['kind'] == 'contest'
                   and registry['state'] == 'open', 'registry_state')
    public.require(registry['test_set'] == {'size': 0, 'sha256': None}, 'registry_set')
    fingerprint = registry['kit']['sha256']
    # A Records row reaches main only after the commit it names, so pin that commit, not main's head.
    scorer = replay_evidence(fingerprint, pinned['scorer_commit'] if pinned else None)
    on_main(scorer)
    kit_commit = pinned['kit_commit'] if pinned else scorer
    candidates = [Path.cwd() / 'kits' / pinned['kit']] if pinned else sorted((Path.cwd() / 'kits').iterdir())
    for path in candidates:
        if not path.is_dir() or not (path / 'MANIFEST').is_file():
            continue
        if sha((path / 'MANIFEST').read_bytes()) != fingerprint:
            continue
        manifest = remote_file(CONTESTS, f'kits/{path.name}/MANIFEST', kit_commit)
        public.require(sha(manifest) == fingerprint, 'kit_manifest')
        settings_bytes = remote_file(CONTESTS, f'kits/{path.name}/kit.json', kit_commit)
        listed = dict(line.split('  ', 1)[::-1] for line in manifest.decode('utf-8').splitlines())
        public.require(listed.get('kit.json') == sha(settings_bytes), 'kit_manifest')
        settings = json.loads(settings_bytes)
        public.require(settings['kit'] == path.name, 'kit_identity')
        return registry_commit, kit_commit, scorer, fingerprint, settings
    raise public.RecordError('kit_manifest')


def open_round(args):
    previous = rounds(args.project)
    announced = previous[-1] if previous and previous[-1]['phase'] == 'announced' else None
    public.require(args.command != 'announce' or not previous, 'round_exists')
    if previous and not announced:
        public.require(previous[-1]['phase'] in ('scored', 'empty'), 'previous_round')
    registry, pinned, scorer, fingerprint, kit = opening(args.project, announced)
    if announced:
        record = copy.deepcopy(announced)
    else:
        incumbent = {'kind': 'kit'}
        if previous and previous[-1]['kit_sha256'] == fingerprint:
            for old in reversed(previous):
                if old['kit_sha256'] != fingerprint:
                    break
                if old['standings'] is not None:
                    incumbent = copy.deepcopy(old['standings']['champion'])
                    break
        record = {'schema': 'round.v1', 'project': args.project, 'round': len(previous) + 1,
                  'registry_commit': registry, 'kit': kit['kit'], 'kit_sha256': fingerprint,
                  'kit_commit': pinned, 'scorer_commit': scorer, 'close': None,
                  'practice_seed': 0, 'incumbent': incumbent, 'phase': 'announced',
                  'received': [], 'admitted_count': 0, 'results': [], 'incumbent_result': None,
                  'kit_result': None, 'standings': None, 'earlier': []}
    if args.command == 'open':
        if record['round'] == 1:
            earliest = datetime.datetime.now(UTC) + WEEK
            close = earliest.replace(hour=23, minute=59, second=0, microsecond=0)
            close += datetime.timedelta(days=(6 - close.weekday()) % 7)
            if close < earliest:
                close += WEEK
        else:
            close = public.instant(previous[-1]['close']) + WEEK
        record.update(phase='open', close=close.strftime('%Y-%m-%dT%H:%M:%SZ'))
        if announced:
            public.check_transition(announced, record)
    return public.write(round_path(args.project, record['round']), record, 'round', kit)


def review(args):
    current = rounds(args.project)
    public.require(bool(current), 'no_round')
    record = current[-1]
    pull = gh(f'repos/{CONTESTS}/pulls/{args.pr}')
    revision = pull['head']['sha']
    public.commit(revision)
    data = remote_file(CONTESTS, f'entries/{record["kit"]}/detect.py', revision)
    reviewed = read(args.review)
    public.fields(reviewed, 'entry_sha256 verdict reason_code model model_version checklist')
    public.fingerprint(reviewed['checklist'])
    public.require(sha(data) == reviewed['entry_sha256'], 'changed_after_review')
    metadata = {k: reviewed[k] for k in ('verdict', 'model', 'model_version')}
    metadata['reason'] = reviewed['reason_code']
    public.check_review(metadata)
    public.require(not args.start_practice or metadata['verdict'] == 'approved', 'not_approved')
    if args.practice_result is not None:
        entry, row = revision_record(args.project, args.pr, revision)
        public.require(row is not None and row['review']['verdict'] == 'approved'
                       and metadata['verdict'] == 'approved', 'not_approved')
        result = read(args.practice_result)
        public.check_official(result, kit_settings(record))
        public.require(result['kit'] == record['kit']
                       and result['kit_sha256'] == record['kit_sha256'], 'kit_identity')
        public.require(result['entry_sha256'] == row['entry_sha256'] == reviewed['entry_sha256'],
                       'entry_identity')
        row['practice'] = {key: result[key] for key in ('status', 'score', 'reason')}
        return public.write(folder(args.project) / f'entries/{args.pr}.json', entry, 'entry')
    accounts = read(Path.cwd() / 'rounds/project-accounts.json')
    public.require(type(accounts) is list, 'project_accounts')
    for account in accounts:
        public.integer(account, 1)
    path = folder(args.project) / f'entries/{args.pr}.json'
    entry = read(path) if path.exists() else {'schema': 'entry.v1', 'pr': args.pr,
                                             'project_entry': False, 'revisions': []}
    entry['project_entry'] = pull['user']['id'] in accounts
    row = {'revision': revision, 'entry_sha256': reviewed['entry_sha256'], 'review': metadata,
           'practice': {'status': 'running', 'score': None, 'reason': None} if args.start_practice else None}
    entry['revisions'] = [r for r in entry['revisions'] if r['revision'] != revision] + [row]
    return public.write(path, entry, 'entry')


def revision_record(project, pr, revision):
    path = folder(project) / f'entries/{pr}.json'
    if path.exists():
        entry = read(path)
        public.check_entry(entry)
        return entry, next((r for r in entry['revisions'] if r['revision'] == revision), None)
    return None, None


def freeze(args):
    path = round_path(args.project, args.round)
    before = read(path)
    public.require(before['phase'] == 'open', 'phase')
    close = int(public.instant(before['close']).timestamp())
    public.require(datetime.datetime.now(UTC).timestamp() >= close, 'before_close')
    start = (int(public.instant(read(round_path(args.project, args.round - 1))['close']).timestamp())
             if args.round > 1 else None)
    receipts = read(args.receipts)
    public.fields(receipts, 'project round window observations authors')
    public.fields(receipts['window'], 'start close')
    public.require(receipts['project'] == args.project and type(receipts['round']) is int
                   and receipts['round'] == args.round
                   and receipts['window'] == {'start': start, 'close': close}, 'receipt_window')
    public.integer(receipts['window']['close'])
    if start is not None:
        public.integer(receipts['window']['start'])
    public.require(type(receipts['authors']) is list and type(receipts['observations']) is list,
                   'receipts')
    for author in receipts['authors']:
        public.fields(author, 'author_id login')
        public.integer(author['author_id'], 1)
        if author['login'] is not None:
            public.text(author['login'])
    observations = receipts['observations']
    for row in observations:
        public.fields(row, 'id pr head base state closed_at project kit author_id observed_at')
        public.integer(row['id'], 1)
        public.integer(row['pr'], 1)
        public.integer(row['author_id'], 1)
        public.integer(row['observed_at'])
        public.commit(row['head'])
        public.commit(row['base'])
        public.require(row['state'] in ('open', 'closed', 'merged'), 'state')
        if row['closed_at'] is not None:
            public.integer(row['closed_at'])
        for name in ('project', 'kit'):
            if row[name] is not None:
                public.slug(row[name])
    public.require(len({r['id'] for r in observations}) == len(observations), 'receipts')
    observations = sorted(observations, key=lambda r: (r['observed_at'], r['pr'], r['id']))
    owners, admitted_before = {}, set()
    for old in rounds(args.project):
        if old['round'] >= args.round:
            continue
        for row in sorted(old['received'], key=lambda r: (r['received_at'], r['pr'])):
            if row['outcome'] != 'admitted':
                continue
            admitted_before.add((row['pr'], row['revision']))
            _, reviewed = revision_record(args.project, row['pr'], row['revision'])
            result = next((r['official'] for r in old['results']
                           if r['pr'] == row['pr'] and r['revision'] == row['revision']), None)
            digest = result['entry_sha256'] if result else reviewed['entry_sha256'] if reviewed else None
            public.require(digest is not None, 'missing_entry')
            owners.setdefault(digest, row['author_id'])
    received = []
    for pr in sorted({r['pr'] for r in observations}):
        # The site's order: observation time, then id.
        # These rules are the site's freeze check (validateRelations); freeze-histories.json binds both.
        history = [r for r in observations if r['pr'] == pr]
        preclose = [r for r in history if r['observed_at'] < close]
        if not any(r['project'] == args.project and r['kit'] == before['kit'] for r in preclose):
            continue
        final = preclose[-1]
        revision = final['head']
        receipt = next(r['observed_at'] for r in history if r['head'] == revision)
        if (start is not None and receipt < start) or (pr, revision) in admitted_before:
            continue
        entry, reviewed = revision_record(args.project, pr, revision)
        row = {'pr': pr, 'revision': revision, 'received_at': receipt,
               'author_id': final['author_id'],
               'project_entry': entry['project_entry'] if entry else False, 'outcome': 'admitted'}
        # A late observation of an earlier close counts; only an open observation saved after it
        # (a larger id, the site's rule) and seen before the close undoes it.
        withdrawn = any(closed['state'] == 'closed' and closed['closed_at'] is not None
                        and closed['closed_at'] < close
                        and not any(later['id'] > closed['id'] and later['state'] == 'open'
                                    and later['observed_at'] < close for later in history)
                        for closed in history)
        if withdrawn:
            row['outcome'] = 'withdrawn'
        elif final['project'] != args.project or final['kit'] != before['kit']:
            row['outcome'] = 'not_eligible'
        elif reviewed is None:
            row['outcome'] = 'not_reviewed'
        elif reviewed['review']['verdict'] != 'approved':
            row['outcome'] = 'refused'
        else:
            data = remote_file(CONTESTS, f'entries/{before["kit"]}/detect.py', revision)
            if sha(data) != reviewed['entry_sha256']:
                row['outcome'] = 'changed_after_review'
        received.append(row)
    received.sort(key=lambda r: (r['received_at'], r['pr']))
    for row in received:
        if row['outcome'] != 'admitted':
            continue
        _, reviewed = revision_record(args.project, row['pr'], row['revision'])
        digest = reviewed['entry_sha256']
        owner = owners.setdefault(digest, row['author_id'])
        if owner != row['author_id']:
            row['outcome'] = 'duplicate'
    record = copy.deepcopy(before)
    record['received'] = received
    record['admitted_count'] = sum(r['outcome'] == 'admitted' for r in received)
    record['phase'] = 'preparing' if record['admitted_count'] else 'empty'
    public.check_transition(before, record)
    return public.write(path, record, 'round', kit_settings(record))


def phase(args):
    path = round_path(args.project, args.round)
    before = read(path)
    record = copy.deepcopy(before)
    saved = Path.cwd() / '.rounds-state' / args.project / f'round-{args.round:03}.json'
    if args.phase == 'resume':
        public.require(before['phase'] == 'paused' and saved.is_file(), 'resume')
        target = read(saved)
        public.require(target in ('preparing', 'scoring'), 'resume')
    else:
        public.require(before['phase'] != 'paused', 'resume_required')
        target = args.phase
    record['phase'] = target
    public.check_transition(before, record)
    public.check_round(record, kit_settings(record))
    if target == 'paused':
        public.write(saved, before['phase'], 'pause')
    return public.write(path, record, 'round', kit_settings(record))


def publish(args):
    path = round_path(args.project, args.round)
    correction = args.command == 'correct'
    if correction:
        # Build on the version the site accepted (the page's result link), never on a refused one left on main.
        public.commit(args.accepted)
        on_main(args.accepted)
        before = json.loads(remote_file(CONTESTS, path.relative_to(Path.cwd()).as_posix(), args.accepted))
    else:
        before = read(path)
    public.require(before['phase'] == ('scored' if correction else 'scoring'), 'phase')
    record = copy.deepcopy(before)
    kit = kit_settings(record)
    results = []
    for admission in before['received']:
        if admission['outcome'] != 'admitted':
            continue
        result = read(args.projections / f'{admission["pr"]}.json')
        _, reviewed = revision_record(args.project, admission['pr'], admission['revision'])
        public.require(reviewed is not None and result['entry_sha256'] == reviewed['entry_sha256'],
                       'entry_identity')
        results.append({'pr': admission['pr'], 'revision': admission['revision'], 'official': result})
    record['results'] = results
    record['incumbent_result'] = read(args.projections / 'incumbent.json')
    kit_file = args.projections / 'kit.json'
    record['kit_result'] = read(kit_file) if record['incumbent']['kind'] != 'kit' else None
    if record['incumbent']['kind'] == 'kit':
        # The kit program itself is pinned, just like a volunteer incumbent.
        program = remote_file(CONTESTS, f'kits/{record["kit"]}/incumbent/detect.py', record['kit_commit'])
        public.require(record['incumbent_result']['entry_sha256'] == sha(program), 'incumbent_identity')
    if record['kit_result'] is not None:
        program = remote_file(CONTESTS, f'kits/{record["kit"]}/incumbent/detect.py', record['kit_commit'])
        public.require(record['kit_result']['entry_sha256'] == sha(program), 'kit_identity')
    if correction:
        old_by_pr = {r['pr']: r for r in before['results']}
        for row in results:
            public.require(row['official']['entry_sha256'] ==
                           old_by_pr[row['pr']]['official']['entry_sha256'], 'entry_identity')
        for name in ('incumbent_result', 'kit_result'):
            public.require((before[name] is None) == (record[name] is None), 'comparison_identity')
            if before[name] is not None:
                public.require(before[name]['entry_sha256'] == record[name]['entry_sha256'],
                               'comparison_identity')
        old_results = [r['official'] for r in before['results']]
        old_results += [before[k] for k in ('incumbent_result', 'kit_result') if before[k] is not None]
        frozen_set = {r['set_sha256'] for r in old_results}
        new_results = [r['official'] for r in results]
        new_results += [record[k] for k in ('incumbent_result', 'kit_result') if record[k] is not None]
        public.require({r['set_sha256'] for r in new_results} == frozen_set, 'set_identity')
        record['earlier'] = [*before['earlier'], args.accepted]
    record['phase'] = 'scored'
    record['standings'] = public.standings(record)
    if not correction:
        public.check_transition(before, record)
    return public.write(path, record, 'round', kit)


def batch(args):
    summary = read(args.summary)
    public.check_private(summary, 'counts')
    record = {k: v for k, v in summary.items() if k != 'batch'}
    record.update(schema='batch.v1', destination=None, sent=0, acknowledged=0)
    return public.write(folder(args.project) / f'checking/batch-{summary["batch"]:03}.json', record, 'batch')


def pack_run(args):
    """Pack locally prepared units; the runner never receives a key or a seed."""
    from scorer import prepare, score
    from sealed import run
    kit = read(args.kit / 'kit.json')
    try:
        fingerprint = prepare.kit_sha256(args.kit)
        scorer_commit = prepare._current_commit()
    except prepare.KitError:
        raise public.RecordError('kit_changed') from None
    except prepare.PrepareError as error:
        raise public.RecordError(error.code) from None
    review_bytes = args.review.read_bytes()
    reviewed = json.loads(review_bytes)
    public.fields(reviewed, 'entry_sha256 verdict reason_code model model_version checklist')
    public.fingerprint(reviewed['checklist'])
    public.require(reviewed['entry_sha256'] == sha(args.entry.read_bytes()), 'changed_after_review')
    public.check_review({'verdict': reviewed['verdict'], 'reason': reviewed['reason_code'],
                         'model': reviewed['model'], 'model_version': reviewed['model_version']})
    public.require(reviewed['verdict'] == 'approved', 'not_approved')
    public.require(not args.set.exists() and not args.out.exists(), 'destination_exists')
    public.require(not args.units.is_symlink(), 'units')
    files = []
    for path in sorted(args.units.rglob('*')):
        public.require(not path.is_symlink(), 'units')
        if path.is_file():
            files.append({'path': 'units/' + path.relative_to(args.units).as_posix(),
                          'sha256': sha(path.read_bytes())})
    # Row 31 requires a key digest even for an unplanted run. Hash an empty
    # object for real data; no key file is created or read by the runner.
    key_bytes = args.key.read_bytes() if args.command == 'practice' else public.dumps({})
    frozen = {'kit': kit['kit'], 'kit_sha256': fingerprint,
              'entries': [{'entry_sha256': reviewed['entry_sha256'], 'review_sha256': sha(review_bytes)}],
              'trusted_image': args.trusted_image, 'scorer_commit': scorer_commit,
              'time': datetime.datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')}
    manifest = {'files': sorted([*files, {'path': 'key.json', 'sha256': sha(key_bytes)}],
                                key=lambda r: r['path']),
                'freeze_sha256': sha(public.dumps(frozen))}
    public.check_private(frozen, 'freeze')
    public.check_private(manifest, 'set')
    program = None
    if args.command == 'realrun':
        program = read(args.program)
        public.check_program(program)
        public.require(program['entry_sha256'] == reviewed['entry_sha256'], 'program_identity')
        public.integer(args.batch, 1)
        public.check_source(kit['source'])
    shutil.copytree(args.units, args.set / 'units')
    for path in [args.set / 'units', *(args.set / 'units').rglob('*')]:
        os.utime(path, ns=(0, 0))
    public.write(args.set / 'freeze.json', frozen, 'freeze')
    public.write(args.set / 'set.json', manifest, 'set')
    execution = SimpleNamespace(entry=args.entry, review=args.review, set=args.set, kit=args.kit,
                                trusted_image=args.trusted_image, private_uuid=args.private_uuid,
                                run_id=args.run_id, out=args.out, results=args.set / 'results')
    record = run.new_record(execution)
    run.execute(execution, record)
    if args.command == 'practice':
        if record['status'] == 'ran':
            key = json.loads(key_bytes)
            candidates = score._load_candidates(execution.results, key)
            aggregate = score.score_set(key, candidates, kit)
            aggregate.pop('per_unit')
            settings = kit['bootstrap']
            boot = score.bootstrap([], None, kit['lambda'], settings['resamples'],
                                   settings['seed'], settings['interval'])
            record.update(status='scored', **aggregate, candidates_sha256=score.candidates_sha256(candidates),
                          bootstrap=boot)
        public.write(args.out, record, 'result')
        return
    public.write(args.set / 'record.json', record, 'result')
    public.require(record['status'] == 'ran', 'realrun_failed')
    count = 0
    provenance = {'scorer_commit': record['scorer_commit'], 'image': record['image']['entry']}
    for path in sorted(execution.results.glob('u*.json')):
        for index, candidate in enumerate(read(path)):
            identifier = sha(public.dumps([args.batch, path.stem, index]))
            row = {'id': identifier, 'batch': args.batch, 'unit': path.stem, 'index': index,
                   'candidate': candidate, 'program': program, 'source': kit['source'], 'run': provenance}
            public.write(args.set / 'candidates' / f'{identifier}.json', row, 'candidate')
            count += 1
    summary = {'batch': args.batch, 'program': program, 'source': kit['source'],
               'candidates': count, 'run': provenance}
    public.write(args.out, summary, 'counts')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    for name in ('announce', 'open'):
        commands.add_parser(name).add_argument('project')
    reviewed = commands.add_parser('review')
    reviewed.add_argument('project')
    reviewed.add_argument('pr', type=int)
    reviewed.add_argument('review', type=Path)
    practice = reviewed.add_mutually_exclusive_group()
    practice.add_argument('--start-practice', action='store_true')
    practice.add_argument('--practice-result', type=Path)
    frozen = commands.add_parser('freeze')
    frozen.add_argument('project')
    frozen.add_argument('round', type=int)
    frozen.add_argument('receipts', type=Path)
    phased = commands.add_parser('phase')
    phased.add_argument('project')
    phased.add_argument('round', type=int)
    phased.add_argument('phase', choices=('scoring', 'paused', 'resume'))
    for name in ('publish', 'correct'):
        published = commands.add_parser(name)
        published.add_argument('project')
        published.add_argument('round', type=int)
        published.add_argument('projections', type=Path)
        if name == 'correct':
            published.add_argument('--accepted', required=True,
                                   help="the commit of the site's last accepted version (its result link)")
    delivered = commands.add_parser('batch')
    delivered.add_argument('project')
    delivered.add_argument('summary', type=Path)
    projected = commands.add_parser('project')
    projected.add_argument('result', type=Path)
    projected.add_argument('out', type=Path)
    projected.add_argument('--replay', type=Path, help="replay.py score --out's outcome for this record")
    for name in ('practice', 'realrun'):
        packed = commands.add_parser(name, help='run locally prepared packed units offline')
        for option in ('kit', 'entry', 'review', 'units', 'set', 'out'):
            packed.add_argument('--' + option, required=True, type=Path)
        for option in ('trusted-image', 'private-uuid', 'run-id'):
            packed.add_argument('--' + option, required=True)
        if name == 'practice':
            packed.add_argument('--key', required=True, type=Path)
        else:
            packed.add_argument('--batch', required=True, type=int)
            packed.add_argument('--program', required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        changed = None
        operator = None
        if args.command not in ('practice', 'project', 'realrun'):
            public.slug(args.project)
            operator = gh('user')
            public.require(operator['login'] == 'fredestante', 'operator')
        if args.command in ('announce', 'open'):
            changed = open_round(args)
        elif args.command in ('practice', 'realrun'):
            pack_run(args)
        elif args.command == 'project':
            replay = 'pending'
            if args.replay is not None:
                outcome = read(args.replay)
                public.fields(outcome, 'record_sha256 replay')
                public.require(outcome['record_sha256'] == sha(args.result.read_bytes())
                               and outcome['replay'] == 'agreed', 'replay')
                replay = 'agreed'
            result = public.project(read(args.result), replay)
            kit = None
            if result['kit'] is not None:
                # The bins are checked against the pinned kit the result names, never skipped.
                manifest = Path.cwd() / 'kits' / result['kit'] / 'MANIFEST'
                public.require(manifest.is_file(), 'kit_identity')
                # One read: the kit.json line comes from the same bytes that passed the fingerprint.
                listing = manifest.read_bytes()
                public.require(sha(listing) == result['kit_sha256'], 'kit_identity')
                # The settings must be the bytes the MANIFEST lists, as the site reads them.
                listed = [line.split('  ', 1)[0] for line in listing.decode('utf-8').splitlines()
                          if line.endswith('  kit.json')]
                settings = (manifest.parent / 'kit.json').read_bytes()
                public.require(listed == [sha(settings)], 'kit_identity')
                kit = json.loads(settings)
            public.write(args.out, result, 'official', kit)
        else:
            changed = {'review': review, 'freeze': freeze, 'phase': phase, 'publish': publish,
                       'correct': publish, 'batch': batch}[args.command](args)
        if changed is not None:
            propose(args, changed, operator)
    except public.RecordError as error:
        print('refused: ' + error.code, file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError):
        print('refused: inputs', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
