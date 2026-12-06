"""Closed public records, canonical writing and mechanical round rules."""
import copy
import datetime
import json
import math
from pathlib import Path
import re


class RecordError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def require(condition, code='invalid_record'):
    if not condition:
        raise RecordError(code)


def fields(value, names):
    require(type(value) is dict and set(value) == set(names.split()), 'fields')


def integer(value, minimum=0):
    require(type(value) is int and value >= minimum, 'integer')


def number(value, minimum=None):
    require(type(value) in (int, float) and math.isfinite(value)
            and (minimum is None or value >= minimum), 'number')


def text(value):
    require(type(value) is str and bool(value), 'text')


def pattern(value, expression):
    require(type(value) is str and re.fullmatch(expression, value) is not None, 'format')


def fingerprint(value):
    pattern(value, '[0-9a-f]{64}')


def commit(value):
    pattern(value, '[0-9a-f]{40}')


def image(value):
    pattern(value, 'sha256:[0-9a-f]{64}')


def slug(value):
    pattern(value, '[a-z0-9]+(?:-[a-z0-9]+)*')


def instant(value):
    pattern(value, r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z')
    try:
        return datetime.datetime.strptime(value, '%Y-%m-%dT%H:%M:%SZ').replace(
            tzinfo=datetime.timezone.utc)
    except ValueError:
        raise RecordError('instant') from None


LIMITS = 'cpus wall_seconds tasks memory scratch_bytes result_bytes log_bytes entry_bytes'
METRICS = 'wall_s_max cpu_s_max memory_peak_max tasks_peak_max result_bytes_max log_bytes_max'
COUNTS = 'units plants recovered candidates set_aside'
OFFICIAL = ('status reason kit kit_sha256 scorer_commit entry_sha256 review image set_sha256 '
            'limits units plants recovered candidates set_aside score bins bootstrap measured replay')
INVALID = set(('too_large not_utf8 not_json duplicate_key non_finite not_object missing_field '
               'unknown_field wrong_day wrong_type empty_frames frame_order frame_range xy_length '
               'xy_range exit_code no_result not_regular').split())
OPERATOR = set('changed_after_review not_approved not_frozen limit_unavailable private_mounted'.split())
REVIEW = set('embedded_data obfuscation network file_access processes resources interface'.split())
REASONS = {'invalid': INVALID, 'refused': OPERATOR, 'waiting': OPERATOR,
           'timeout': {'wall_time'}, 'limit': set(LIMITS.split()) - {'wall_seconds'}}
PHASES = set('announced open preparing scoring paused scored empty'.split())
OUTCOMES = set(('admitted withdrawn not_eligible refused changed_after_review not_reviewed '
                'no_signoff duplicate').split())


def state(value, practice=False):
    status, reason = value['status'], value['reason']
    allowed = {'scored', 'invalid', 'timeout', 'limit', 'refused'}
    if practice:
        allowed |= {'waiting', 'running'}
    require(type(status) is str and status in allowed, 'status')
    if status in ('scored', 'running'):
        require(reason is None, 'reason')
    else:
        require(type(reason) is str and reason in REASONS[status], 'reason')
    if practice:
        if status == 'scored':
            number(value['score'])
        else:
            require(value['score'] is None, 'score')


def check_review(value, official=False):
    fields(value, 'model model_version' if official else 'verdict reason model model_version')
    text(value['model'])
    text(value['model_version'])
    for name in ('model', 'model_version'):
        # The site's metadata check (src/contests/validate.ts), so a refusal happens before Git.
        require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9 ._+()-]{0,119}', value[name]) is not None
                and re.search(r'(?:^|[^a-z0-9])u[0-9]+(?:$|[^a-z0-9])', value[name], re.I) is None,
                'private_metadata')
    if not official:
        require(value['verdict'] in ('approved', 'refused'), 'verdict')
        require(value['reason'] == 'none' if value['verdict'] == 'approved' else
                type(value['reason']) is str and value['reason'] in REVIEW, 'reason')


def check_bins(value, labels=None):
    if type(value) is dict:
        if labels is not None:
            require(type(labels) is dict and set(value) == set(labels), 'bins')
        for name, item in value.items():
            text(name)
            check_bins(item, labels[name] if labels is not None else None)
    else:
        require(labels is None or type(labels) is str, 'bins')
        pattern(value, r'\d+/\d+')
        recovered, planted = map(int, value.split('/'))
        require(recovered <= planted, 'bins')


def check_official(value, kit=None):
    fields(value, OFFICIAL)
    state(value)
    scored = value['status'] == 'scored'
    for name, checker in (('kit', slug), ('kit_sha256', fingerprint),
                          ('scorer_commit', commit), ('entry_sha256', fingerprint),
                          ('set_sha256', fingerprint)):
        if value[name] is not None:
            checker(value[name])
        else:
            require(not scored, 'metadata')
    if value['review'] is not None:
        check_review(value['review'], official=True)
    else:
        require(not scored, 'metadata')
    fields(value['image'], 'trusted entry')
    image(value['image']['trusted'])
    if value['status'] == 'refused':
        require(value['image']['entry'] is None, 'refused_image')
    if value['image']['entry'] is not None:
        image(value['image']['entry'])
    else:
        require(not scored, 'metadata')
    if value['limits'] is not None:
        fields(value['limits'], LIMITS)
        for name, item in value['limits'].items():
            if name in ('cpus', 'wall_seconds'):
                number(item, 0)
                require(item > 0, 'limits')
            else:
                integer(item, 1)
    else:
        require(not scored, 'metadata')
    fields(value['measured'], METRICS)
    for name, item in value['measured'].items():
        if item is not None:
            (number if name in ('wall_s_max', 'cpu_s_max') else integer)(item, 0)
    require(value['replay'] in ('agreed', 'pending', 'did_not_agree'), 'replay')
    if not scored:
        require(all(value[name] is None for name in (COUNTS + ' score bins bootstrap').split()),
                'failure_counts')
        return
    for name in COUNTS.split():
        integer(value[name], 1 if name == 'units' else 0)
    require(value['recovered'] <= value['plants'], 'counts')
    number(value['score'])
    require(type(value['bins']) is dict, 'bins')
    check_bins(value['bins'], kit.get('bin_labels') if kit else None)
    fields(value['bootstrap'], 'conclusion interval')
    conclusion, interval = value['bootstrap']['conclusion'], value['bootstrap']['interval']
    require(conclusion in ('replaces', 'retains', 'no_champion'), 'conclusion')
    if conclusion == 'no_champion':
        require(interval is None, 'interval')
    else:
        require(type(interval) is list and len(interval) == 2, 'interval')
        for bound in interval:
            number(bound)
        require(interval[0] <= interval[1], 'interval')


def check_entry(value):
    fields(value, 'schema pr project_entry revisions')
    require(value['schema'] == 'entry.v1', 'schema')
    integer(value['pr'], 1)
    require(type(value['project_entry']) is bool, 'project_entry')
    require(type(value['revisions']) is list, 'revisions')
    seen = set()
    for row in value['revisions']:
        fields(row, 'revision entry_sha256 review practice')
        commit(row['revision'])
        require(row['revision'] not in seen, 'duplicate_revision')
        seen.add(row['revision'])
        fingerprint(row['entry_sha256'])
        check_review(row['review'])
        if row['practice'] is not None:
            fields(row['practice'], 'status score reason')
            state(row['practice'], practice=True)


def check_program(value):
    fields(value, 'pr revision entry_sha256')
    integer(value['pr'], 1)
    commit(value['revision'])
    fingerprint(value['entry_sha256'])


def check_source(value):
    fields(value, 'licence name release url_pattern')
    for item in value.values():
        text(item)


def check_batch(value):
    fields(value, 'schema program source destination candidates sent acknowledged run')
    require(value['schema'] == 'batch.v1', 'schema')
    check_program(value['program'])
    check_source(value['source'])
    if value['destination'] is not None:
        slug(value['destination'])
    for name in ('candidates', 'sent', 'acknowledged'):
        integer(value[name])
    require(value['acknowledged'] <= value['sent'] <= value['candidates'], 'counts')
    fields(value['run'], 'scorer_commit image')
    commit(value['run']['scorer_commit'])
    image(value['run']['image'])


def check_identity(value):
    require(type(value) is dict, 'identity')
    if value.get('kind') == 'kit':
        fields(value, 'kind')
    else:
        fields(value, 'kind pr revision entry_sha256 round')
        require(value['kind'] == 'champion', 'identity')
        check_program({k: value[k] for k in ('pr', 'revision', 'entry_sha256')})
        integer(value['round'], 1)


def check_round(value, kit=None):
    fields(value, 'schema project round registry_commit kit kit_sha256 kit_commit scorer_commit '
           'close practice_seed incumbent phase received admitted_count results incumbent_result '
           'kit_result standings earlier')
    require(value['schema'] == 'round.v1', 'schema')
    slug(value['project'])
    slug(value['kit'])
    integer(value['round'], 1)
    integer(value['practice_seed'])
    for name in ('registry_commit', 'kit_commit', 'scorer_commit'):
        commit(value[name])
    fingerprint(value['kit_sha256'])
    require(type(value['phase']) is str and value['phase'] in PHASES, 'phase')
    if value['phase'] == 'announced':
        require(value['round'] == 1 and value['close'] is None, 'close')
    else:
        instant(value['close'])
    check_identity(value['incumbent'])
    require(type(value['received']) is list and type(value['results']) is list, 'rows')
    admitted, seen = {}, set()
    for row in value['received']:
        fields(row, 'pr revision received_at author_id project_entry outcome')
        integer(row['pr'], 1)
        commit(row['revision'])
        integer(row['received_at'])
        integer(row['author_id'], 1)
        require(type(row['project_entry']) is bool, 'project_entry')
        require(type(row['outcome']) is str and row['outcome'] in OUTCOMES, 'outcome')
        require(row['pr'] not in seen, 'duplicate_pr')
        seen.add(row['pr'])
        if row['outcome'] == 'admitted':
            admitted[(row['pr'], row['revision'])] = row
    integer(value['admitted_count'])
    require(value['admitted_count'] == len(admitted), 'admitted_count')
    results = set()
    officials = []
    for row in value['results']:
        fields(row, 'pr revision official')
        integer(row['pr'], 1)
        commit(row['revision'])
        pair = (row['pr'], row['revision'])
        require(pair in admitted and pair not in results, 'admission')
        results.add(pair)
        officials.append(row['official'])
    for name in ('incumbent_result', 'kit_result'):
        if value[name] is not None:
            officials.append(value[name])
    for result in officials:
        check_official(result, kit)
        for name in ('kit', 'kit_sha256', 'scorer_commit'):
            require(result[name] == value[name], 'result_identity')
    sets = {result['set_sha256'] for result in officials if result['set_sha256'] is not None}
    require(len(sets) <= 1, 'set_identity')
    if value['incumbent']['kind'] == 'champion' and value['incumbent_result'] is not None:
        require(value['incumbent_result']['entry_sha256'] == value['incumbent']['entry_sha256'],
                'incumbent_identity')
    if value['phase'] in ('announced', 'open', 'empty'):
        require(not value['results'] and value['incumbent_result'] is None
                and value['kit_result'] is None and value['admitted_count'] == 0, 'phase_fields')
    if value['phase'] == 'scored':
        require(results == set(admitted) and value['incumbent_result'] is not None, 'results')
        require(all(r['replay'] == 'agreed' for r in officials), 'replay')
        require(value['standings'] is not None, 'standings')
    else:
        require(value['standings'] is None, 'standings')
    if value['standings'] is not None:
        fields(value['standings'], 'ranked champion')
        check_identity(value['standings']['champion'])
        require(type(value['standings']['ranked']) is list, 'standings')
        for row in value['standings']['ranked']:
            fields(row, 'pr revision score place')
            integer(row['pr'], 1)
            commit(row['revision'])
            number(row['score'])
            integer(row['place'], 1)
        require(value['standings'] == standings(value), 'standings')
    require(type(value['earlier']) is list, 'earlier')
    for item in value['earlier']:
        commit(item)


def project(result, replay='pending'):
    projected = {name: copy.deepcopy(result[name]) for name in OFFICIAL.split() if name != 'replay'}
    projected['replay'] = replay
    if projected['review'] is not None:
        projected['review'] = {name: projected['review'][name] for name in ('model', 'model_version')}
    if projected['bootstrap'] is not None:
        projected['bootstrap'] = {name: projected['bootstrap'][name] for name in ('conclusion', 'interval')}
    reason = projected['reason']
    if type(reason) is dict:
        reason = reason['code']
    if type(reason) is str:
        reason = reason.split(':', 1)[0]
    if reason == 'entry_too_large':
        projected['status'], reason = 'limit', 'entry_bytes'
    projected['reason'] = reason
    check_official(projected)
    return projected


def check_transition(before, after):
    allowed = {('announced', 'open'), ('open', 'preparing'), ('open', 'empty'),
               ('preparing', 'scoring'), ('preparing', 'paused'), ('scoring', 'scored'),
               ('scoring', 'paused'), ('paused', 'preparing'), ('paused', 'scoring')}
    require((before['phase'], after['phase']) in allowed, 'transition')


def standings(record):
    admissions = {(r['pr'], r['revision']): r for r in record['received']
                  if r['outcome'] == 'admitted' and not r['project_entry']}
    rows = [r for r in record['results'] if (r['pr'], r['revision']) in admissions
            and r['official']['status'] == 'scored']
    rows.sort(key=lambda r: (-r['official']['score'], r['pr']))
    ranked, last, place = [], None, 0
    for index, row in enumerate(rows, 1):
        score = row['official']['score']
        if score != last:
            place = index
        ranked.append({'pr': row['pr'], 'revision': row['revision'], 'score': score, 'place': place})
        last = score
    champion = copy.deepcopy(record['incumbent'])
    comparator = any(record.get(name) and record[name]['status'] == 'scored'
                     for name in ('incumbent_result', 'kit_result'))
    winners = [r for r in rows if r['official'].get('bootstrap')
               and r['official']['bootstrap']['conclusion'] == 'replaces'] if comparator else []
    if winners:
        winner = min(winners, key=lambda r: (-r['official']['score'],
                     admissions[(r['pr'], r['revision'])]['received_at'], r['pr']))
        champion = {'kind': 'champion', 'pr': winner['pr'], 'revision': winner['revision'],
                    'entry_sha256': winner['official']['entry_sha256'], 'round': record['round']}
    return {'ranked': ranked, 'champion': champion}


def display_scores(scores):
    for score in scores:
        number(score)
    decimals = [1] * len(scores)
    while True:
        labels = [f'{score:+.{places}f}' for score, places in zip(scores, decimals)]
        collisions = {label for label in labels
                      if len({scores[i] for i, s in enumerate(labels) if s == label}) > 1}
        if not collisions:
            return labels
        for index, label in enumerate(labels):
            if label in collisions:
                decimals[index] += 1


def dumps(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False,
                       allow_nan=False) + '\n').encode('utf-8')


def write(path, value, kind, kit=None):
    """Validate first; a refused record never changes the destination."""
    checkers = {'round': check_round, 'entry': check_entry, 'batch': check_batch,
                'official': check_official}
    if kind in ('round', 'official'):
        checkers[kind](value, kit)
    elif kind in checkers:
        checkers[kind](value)
    else:
        check_private(value, kind)
    data = dumps(value)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def check_private(value, kind):
    """The two runner manifests and local run artefacts never become public records."""
    if kind == 'accounts':
        require(type(value) is list, 'accounts')
        for account in value:
            integer(account, 1)
        require(len(value) == len(set(value)), 'accounts')
    elif kind == 'pause':
        require(value in ('preparing', 'scoring'), 'pause')
    elif kind == 'freeze':
        fields(value, 'kit kit_sha256 entries trusted_image scorer_commit time')
        slug(value['kit'])
        fingerprint(value['kit_sha256'])
        commit(value['scorer_commit'])
        image(value['trusted_image'])
        instant(value['time'])
        require(type(value['entries']) is list and bool(value['entries']), 'entries')
        for row in value['entries']:
            fields(row, 'entry_sha256 review_sha256')
            fingerprint(row['entry_sha256'])
            fingerprint(row['review_sha256'])
    elif kind == 'set':
        fields(value, 'files freeze_sha256')
        fingerprint(value['freeze_sha256'])
        require(type(value['files']) is list, 'files')
        names = []
        for row in value['files']:
            fields(row, 'path sha256')
            pattern(row['path'], r'(?:key\.json|units/u[0-9]{2,}/(?:frame_[0-9]{3,}\.jpg|times\.json))')
            fingerprint(row['sha256'])
            names.append(row['path'])
        require(names == sorted(set(names)) and 'key.json' in names, 'files')
    elif kind == 'candidates':
        require(type(value) is list, 'candidates')
    elif kind == 'counts':
        fields(value, 'batch program source candidates run')
        integer(value['batch'], 1)
        check_batch({k: v for k, v in value.items() if k != 'batch'} |
                    {'schema': 'batch.v1', 'destination': None, 'sent': 0, 'acknowledged': 0})
    elif kind == 'result':
        require(value.get('schema') == 'result.v1', 'schema')
        if value.get('status') != 'ran':
            project(value)
    elif kind == 'candidate':
        fields(value, 'id batch unit index candidate program source run')
        fingerprint(value['id'])
        integer(value['batch'], 1)
        integer(value['index'])
        pattern(value['unit'], r'u[0-9]{2,}')
        check_program(value['program'])
        check_source(value['source'])
    else:
        raise RecordError('kind')
