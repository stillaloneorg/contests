"""Contract tests for row 32, tasks 7.1 and 7.2; invented data only.

Run with python3 -m unittest tests.test_rounds. Missing tools are errors, not
skips: this suite is intended to be red before the implementation exists.
The fixture directory is a byte copy of the site's public fixtures. Deliberately
private values are constructed only in the tests that prove their rejection.

CLI assumptions, pending a more detailed transport contract: receipts contain
project, round, window, observations and authors;
observation columns follow design D-3. Projections use <pr>.json,
incumbent.json and kit.json. An independent replay is recorded in the runbook's
Records table with the kit and scorer commit, and the word agreed. These choices
are confined to RoundCommands helpers. The counts-only realrun summary uses
batch, program, source, candidates and run. No extra production API is assumed.
Review consumes Fred's row 31 review record and checks the fetched head bytes.
Practice and realrun use prepared units; their manifests are checked by the
launcher's own gates with container execution mocked. No sandbox is verified.
"""

import base64
import copy
import datetime
import hashlib
import importlib
import io
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / 'tests/fixture/rounds'
UTC = datetime.timezone.utc
REAL_DATETIME = datetime.datetime
WEEK = 7 * 24 * 60 * 60


def load(relative):
    return json.loads((FIXTURE / relative).read_bytes())


def canonical(record):
    return (json.dumps(record, sort_keys=True, indent=2, ensure_ascii=False,
                       allow_nan=False) + '\n').encode('utf-8')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def revision(number):
    return f'{number:040x}'


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(canonical(value))


def assign(record, path, value):
    for part in path[:-1]:
        record = record[part]
    record[path[-1]] = value


def official():
    return load('rounds/scored.json')['results'][0]['official']


def failed(status='timeout', reason='wall_time'):
    record = official()
    record.update(status=status, reason=reason)
    for name in ('units', 'plants', 'recovered', 'candidates', 'set_aside',
                 'score', 'bins', 'bootstrap'):
        record[name] = None
    if status == 'refused':
        record['image']['entry'] = None
    return record


def private_failure(status, reason):
    """Build the full row 31 failure envelope, including unavailable private fields."""
    record = failed(status, reason)
    record.pop('replay')
    record.update(schema='result.v1', candidates_sha256=None,
                  run_at='2026-12-01T00:00:00Z')
    record['review']['record_sha256'] = 'b' * 64
    return record


def board(rows, incumbent=None):
    """Rows are (pull request, score, conclusion, receipt, project entry)."""
    record = load('rounds/scored.json')
    record.update(results=[], received=[], standings=None)
    if incumbent is not None:
        record['incumbent'] = copy.deepcopy(incumbent)
    for pr, score, conclusion, received_at, project_entry in rows:
        result = official()
        result['score'] = score
        result['entry_sha256'] = digest(f'invented entry {pr}'.encode())
        result['bootstrap'] = {'conclusion': conclusion,
                               'interval': None if conclusion == 'no_champion' else
                               ([1, 3] if conclusion == 'replaces' else [-1, 1])}
        record['results'].append({'pr': pr, 'revision': revision(pr), 'official': result})
        record['received'].append({'pr': pr, 'revision': revision(pr),
                                   'received_at': received_at, 'author_id': 80000 + pr,
                                   'project_entry': project_entry, 'outcome': 'admitted'})
    record['admitted_count'] = len(rows)
    return record


def registry_yaml(registry):
    """Render a project file as the index writes it: block mappings with one flow line."""
    lines = [f'id: {registry["id"]}', f'kind: {registry["kind"]}', 'title: "Invented radio contest: #1"',
             'holder: Invented source', 'language: en', 'translation: false', 'unit: program',
             f'state: {registry["state"]}  # the opening gate', 'gate: { criteria: [], thresholds: {} }',
             'test_set:', f'  sha256: {registry["test_set"]["sha256"] or "null"}',
             f'  size: {registry["test_set"]["size"]}', 'kit:', f'  sha256: {registry["kit"]["sha256"]}']
    return ('\n'.join(lines) + '\n').encode()


def identity(record, pr):
    result = next(row for row in record['results'] if row['pr'] == pr)
    return {'kind': 'champion', 'pr': pr, 'revision': result['revision'],
            'entry_sha256': result['official']['entry_sha256'], 'round': record['round']}


class PublicRecords(unittest.TestCase):
    """Task 7.1: schemas, projection, transitions, standings and display."""

    def setUp(self):
        self.public = importlib.import_module('tools.public')
        self.kit = load('kits/radio-m072/kit.json')

    def refuses(self, checker, *args):
        with self.assertRaises(self.public.RecordError) as caught:
            checker(*args)
        self.assertRegex(caught.exception.code, r'^[a-z][a-z0-9_]*$')
        self.assertNotIn(':', caught.exception.code)
        return caught.exception.code

    # mutation: reject the kit baseline unless a separate kit_result is present.
    def test_site_fixtures_are_accepted(self):
        """All public site fixtures pass the matching Python schema."""
        for path in sorted((FIXTURE / 'rounds').glob('*.json')):
            with self.subTest(phase=path.stem):
                self.public.check_round(json.loads(path.read_bytes()), self.kit)
        for pr in (1, 2, 3):
            self.public.check_entry(load(f'entries/{pr}.json'))
        self.public.check_batch(load('checking/batch-001.json'))

    # mutation: keep wall_seconds as a limit reason or drop one of the scorer's invalid codes.
    def test_shared_reason_fixture_matches_the_site(self):
        """The site's import and these tools accept and refuse the same status and reason pairs."""
        pairs = load('reasons.json')

        def value(status, reason):
            return {'status': status, 'reason': reason, 'score': 1.0 if status == 'scored' else None}
        for status, reason in pairs['accepted']:
            with self.subTest(status=status, reason=reason):
                self.public.state(value(status, reason))
                self.public.state(value(status, reason), practice=True)
        for status, reason in pairs['practice_only']:
            with self.subTest(status=status, reason=reason):
                self.public.state(value(status, reason), practice=True)
                self.refuses(self.public.state, value(status, reason))
        for status, reason in pairs['refused']:
            with self.subTest(status=status, reason=reason):
                self.refuses(self.public.state, value(status, reason))
                self.refuses(self.public.state, value(status, reason), True)

    # mutation: serialise insertion order or escape non-ASCII characters.
    def test_dumps_has_exact_canonical_bytes(self):
        """Records use UTF-8, sorted keys, two spaces and one final newline."""
        value = {'z': [{'y': '£', 'a': 0}], 'a': None}
        expected = b'{\n  "a": null,\n  "z": [\n    {\n      "a": 0,\n      "y": "\xc2\xa3"\n    }\n  ]\n}\n'
        self.assertEqual(self.public.dumps(value), expected)
        for path in (FIXTURE / 'rounds').glob('*.json'):
            self.assertEqual(self.public.dumps(json.loads(path.read_bytes())), path.read_bytes())

    # mutation: permit an extra field inside one nested record object.
    def test_unknown_fields_are_refused_at_every_object_depth(self):
        """Closed schemas reject extra fields throughout all three record kinds."""
        cases = [
            (load('rounds/scored.json'), self.public.check_round, (self.kit,),
             [(), ('incumbent',), ('received', 0), ('results', 0),
              ('results', 0, 'official'), ('results', 0, 'official', 'review'),
              ('results', 0, 'official', 'image'), ('results', 0, 'official', 'limits'),
              ('results', 0, 'official', 'measured'), ('results', 0, 'official', 'bootstrap'),
              ('results', 0, 'official', 'bins'), ('results', 0, 'official', 'bins', 'snr'),
              ('incumbent_result',), ('standings',), ('standings', 'ranked', 0),
              ('standings', 'champion')]),
            (load('entries/1.json'), self.public.check_entry, (),
             [(), ('revisions', 0), ('revisions', 0, 'review'), ('revisions', 0, 'practice')]),
            (load('checking/batch-001.json'), self.public.check_batch, (),
             [(), ('program',), ('source',), ('run',)]),
        ]
        for original, checker, extra, paths in cases:
            for path in paths:
                with self.subTest(schema=original['schema'], path=path):
                    record = copy.deepcopy(original)
                    assign(record, (*path, 'unexpected'), 'invented')
                    self.refuses(checker, record, *extra)

    # mutation: treat an omitted required field as an explicit null.
    def test_required_fields_cannot_be_omitted(self):
        """Each public schema requires all its named fields, including nulls."""
        for original, checker, args in (
                (load('rounds/announced.json'), self.public.check_round, (self.kit,)),
                (load('entries/1.json'), self.public.check_entry, ()),
                (load('checking/batch-001.json'), self.public.check_batch, ()),
                (official(), self.public.check_official, (self.kit,))):
            for field in original:
                with self.subTest(schema=original.get('schema', 'official'), field=field):
                    record = copy.deepcopy(original)
                    del record[field]
                    self.refuses(checker, record, *args)

    # mutation: allow close to be null for any phase.
    def test_close_is_null_only_while_announced(self):
        """Only an announced first round has no closing instant."""
        for phase in ('open', 'preparing', 'scoring', 'paused', 'scored', 'empty'):
            with self.subTest(phase=phase):
                record = load(f'rounds/{phase}.json')
                record['close'] = None
                self.refuses(self.public.check_round, record, self.kit)
        record = load('rounds/announced.json')
        self.public.check_round(record, self.kit)
        record['close'] = '2026-12-06T23:59:00Z'
        self.refuses(self.public.check_round, record, self.kit)
        record.update(close=None, round=2)
        self.refuses(self.public.check_round, record, self.kit)

    # mutation: accept a date string without validating its UTC instant format.
    def test_close_requires_an_iso_utc_instant(self):
        """A dated round has a real UTC instant with seconds and a Z suffix."""
        for close in ('2026-12-06', '2026-12-06T23:59:00+00:00',
                      '2026-02-30T23:59:00Z', '2026-12-06T24:59:00Z', 1796601540):
            with self.subTest(close=close):
                record = load('rounds/open.json')
                record['close'] = close
                self.refuses(self.public.check_round, record, self.kit)

    # mutation: use isinstance(value, int) and accept booleans as counts.
    def test_types_hashes_and_finite_numbers_are_checked(self):
        """Counts, identities, fingerprints and scores keep their exact types."""
        mutations = [
            (('units',), True), (('plants',), -1), (('candidates',), 2.5),
            (('score',), True), (('score',), float('nan')), (('score',), float('inf')),
            (('entry_sha256',), 'A' * 64), (('set_sha256',), 'a' * 63),
            (('scorer_commit',), 'a' * 64), (('image', 'entry'), '2' * 64),
            (('measured', 'tasks_peak_max'), -1), (('limits', 'memory'), True),
        ]
        for path, value in mutations:
            with self.subTest(path=path, value=value):
                record = official()
                assign(record, path, value)
                self.refuses(self.public.check_official, record, self.kit)
        record = load('entries/1.json')
        for field, value in (('pr', True), ('project_entry', 1)):
            changed = copy.deepcopy(record)
            changed[field] = value
            self.refuses(self.public.check_entry, changed)

    # mutation: coerce nested identity or receipt fields to their expected type.
    def test_nested_record_types_are_not_coerced(self):
        """Nested identities, receipt times and review values keep their JSON types."""
        for path, value in ((('round',), True), (('admitted_count',), 3.0),
                            (('received', 0, 'received_at'), '1796601001'),
                            (('received', 0, 'author_id'), True),
                            (('received', 0, 'project_entry'), 0),
                            (('standings', 'ranked', 0, 'place'), '1'),
                            (('standings', 'champion', 'round'), False)):
            record = load('rounds/scored.json')
            assign(record, path, value)
            self.refuses(self.public.check_round, record, self.kit)
        for path, value in ((('revisions', 0, 'revision'), 'a' * 64),
                            (('revisions', 0, 'review', 'model'), None),
                            (('revisions', 0, 'practice', 'score'), float('nan'))):
            record = load('entries/1.json')
            assign(record, path, value)
            self.refuses(self.public.check_entry, record)

    # mutation: accept a status or conclusion outside the fixed lists.
    def test_bad_statuses_and_conclusions_are_refused(self):
        """Unknown phases, outcomes, verdicts and result states are refused."""
        cases = [
            (load('rounds/scored.json'), self.public.check_round, (self.kit,),
             [('phase',), ('received', 0, 'outcome')]),
            (load('entries/1.json'), self.public.check_entry, (),
             [('revisions', 0, 'review', 'verdict'), ('revisions', 0, 'practice', 'status')]),
            (official(), self.public.check_official, (self.kit,),
             [('status',), ('replay',), ('bootstrap', 'conclusion')]),
        ]
        for original, checker, args, paths in cases:
            for path in paths:
                with self.subTest(path=path):
                    changed = copy.deepcopy(original)
                    assign(changed, path, 'invented_status')
                    self.refuses(checker, changed, *args)
        for status in ('ran', 'waiting', 'running'):
            changed = official()
            changed['status'] = status
            self.refuses(self.public.check_official, changed, self.kit)

    # mutation: require every reviewed revision to contain a practice object.
    def test_practice_can_be_null_after_either_review_verdict(self):
        """Queued or refused reviews have no practice record until a run starts."""
        for verdict, reason in (('approved', 'none'), ('refused', 'network')):
            record = load('entries/1.json')
            record['revisions'][0]['review'].update(verdict=verdict, reason=reason)
            record['revisions'][0]['practice'] = None
            self.public.check_entry(record)

    # mutation: accept a non-null score on a failed or running practice run.
    def test_practice_status_controls_score_and_reason(self):
        """Practice preserves signed scores and uses null scores for unfinished runs."""
        cases = [('running', None, None), ('scored', -1, None), ('scored', 0, None),
                 ('refused', None, 'not_frozen'), ('invalid', None, 'missing_field'),
                 ('timeout', None, 'wall_time'), ('limit', None, 'entry_bytes'),
                 ('waiting', None, 'private_mounted')]
        for status, score, reason in cases:
            with self.subTest(status=status, score=score):
                record = load('entries/1.json')
                practice = {'status': status, 'score': score, 'reason': reason}
                record['revisions'][0]['practice'] = practice
                self.public.check_entry(record)
                practice['score' if status != 'scored' else 'reason'] = (
                    0 if status != 'scored' else 'wall_time')
                self.refuses(self.public.check_entry, record)

    # mutation: copy any reason string into an approved review.
    def test_review_reasons_are_fixed_and_approved_means_none(self):
        """Approved reviews use none; refused reviews use a checklist code."""
        for verdict, reason in (('approved', 'network'), ('refused', 'none'),
                                ('refused', 'invented reason')):
            record = load('entries/1.json')
            record['revisions'][0]['review'].update(verdict=verdict, reason=reason)
            self.refuses(self.public.check_entry, record)
        for reason in ('embedded_data', 'obfuscation', 'network', 'file_access',
                       'processes', 'resources', 'interface'):
            record = load('entries/1.json')
            record['revisions'][0].update(practice=None)
            record['revisions'][0]['review'].update(verdict='refused', reason=reason)
            self.public.check_entry(record)

    # mutation: leave scored counts populated on a failed official result.
    def test_official_failure_fields_are_null(self):
        """Failed official results carry no aggregate score or bootstrap."""
        for status, reason in (('invalid', 'missing_field'), ('timeout', 'wall_time'),
                                ('limit', 'memory'), ('refused', 'not_frozen')):
            record = failed(status, reason)
            self.public.check_official(record, self.kit)
            for field in ('units', 'plants', 'recovered', 'candidates', 'set_aside',
                          'score', 'bins', 'bootstrap'):
                with self.subTest(status=status, field=field):
                    changed = copy.deepcopy(record)
                    changed[field] = official()[field]
                    self.refuses(self.public.check_official, changed, self.kit)

    # mutation: accept any reason regardless of the result status.
    def test_official_reasons_match_status(self):
        """Only fixed codes belonging to the official status are accepted."""
        for status, reason in (('scored', 'wall_time'), ('timeout', 'memory'),
                                ('invalid', 'invented'), ('limit', 'not_frozen'),
                                ('refused', 'missing_field')):
            record = official() if status == 'scored' else failed(status, reason)
            record['reason'] = reason
            self.refuses(self.public.check_official, record, self.kit)
        for replay in ('agreed', 'pending', 'did_not_agree'):
            record = official()
            record['replay'] = replay
            self.public.check_official(record, self.kit)

    # mutation: validate bin values but ignore the kit's exact bin keys.
    def test_bins_match_the_kit_at_both_depths(self):
        """Bin families and nested labels agree exactly with the pinned kit."""
        for path in (('bins', 'regular'), ('bins', 'snr', 'low')):
            record = official()
            parent = record
            for part in path[:-1]:
                parent = parent[part]
            del parent[path[-1]]
            self.refuses(self.public.check_official, record, self.kit)
        for path, value in ((('bins', 'regular'), '5/4'),
                            (('bins', 'snr', 'low'), 1),
                            (('bins', 'snr'), '2/4')):
            record = official()
            assign(record, path, value)
            self.refuses(self.public.check_official, record, self.kit)

    # mutation: allow a bootstrap interval for no_champion or omit it for replaces.
    def test_bootstrap_conclusion_controls_interval(self):
        """A comparison has two finite ordered bounds; no comparison has null."""
        for conclusion, interval in (('no_champion', [0, 1]), ('replaces', None),
                                     ('retains', [1]), ('retains', [2, 1]),
                                     ('retains', [0, float('inf')])):
            record = official()
            record['bootstrap'] = {'conclusion': conclusion, 'interval': interval}
            self.refuses(self.public.check_official, record, self.kit)

    # mutation: accept row 31's private result fields in official records.
    def test_every_private_result_field_is_refused(self):
        """Private provenance, timing, seeds and per-unit data cannot be public."""
        forbidden = [(('schema',), 'result.v1'), (('candidates_sha256',), 'a' * 64),
                     (('review', 'record_sha256'), 'b' * 64),
                     (('bootstrap', 'champion'), 'c' * 64),
                     (('bootstrap', 'resamples'), 10000), (('bootstrap', 'seed'), 731),
                     (('run_at',), '2026-12-01T00:00:00Z'), (('seed',), 911),
                     (('key',), {}), (('plant_list',), ['u99']),
                     (('unit',), 'u99'), (('per_unit',), {'u99': []}),
                     (('date_map',), {'u99': 'invented'}), (('raw_output',), '{}'),
                     (('review', 'notes'), 'invented note'), (('review', 'model'), 'u01')]
        for path, value in forbidden:
            with self.subTest(path=path):
                record = official()
                assign(record, path, value)
                self.refuses(self.public.check_official, record, self.kit)
                round_record = load('rounds/scored.json')
                round_record['results'][0]['official'] = record
                self.refuses(self.public.check_round, round_record, self.kit)

    # mutation: refuse only a whole u-number again, or drop the site's character set.
    def test_review_metadata_follows_the_sites_check(self):
        """Model names pass here exactly when the site's metadata check passes them."""
        accepted = ('invented-reviewer', 'gpt-6.2-astra', 'Model (beta)+1', 'menu2', 'x' * 120)
        refused = ('u01', 'U7', 'model u1', 'gpt-u12', 'u3.1', 'a/b', ' leading', '-dash', 'x' * 121, '')
        for value in accepted + refused:
            with self.subTest(value=value):
                record = official()
                record['review']['model'] = value
                if value in accepted:
                    self.public.check_official(record, self.kit)
                else:
                    self.refuses(self.public.check_official, record, self.kit)

    # mutation: project by copying result.v1 rather than selecting public fields.
    def test_project_drops_all_row31_private_fields_without_mutating_input(self):
        """Projection keeps exactly the public subset and leaves its input intact."""
        result = official()
        del result['replay']
        result.update(schema='result.v1', candidates_sha256='a' * 64,
                      run_at='2026-12-01T00:00:00Z')
        result['review']['record_sha256'] = 'b' * 64
        result['bootstrap'].update(champion='c' * 64, resamples=10000, seed=731)
        self.refuses(self.public.check_official, result, self.kit)
        before = copy.deepcopy(result)
        for replay in ('agreed', 'pending', 'did_not_agree'):
            with self.subTest(replay=replay):
                projected = self.public.project(result, replay)
                expected = official()
                expected['replay'] = replay
                self.assertEqual(projected, expected)
                self.public.check_official(projected, self.kit)
        self.assertEqual(result, before)

    # mutation: include the unit or schema path in the public failure reason.
    def test_project_cuts_failure_reasons_to_their_code(self):
        """Neither unit names nor schema paths escape a private failure reason."""
        for reason in ({'code': 'missing_field', 'unit': 'u99', 'path': 'candidates[3].xy'},
                       {'code': 'missing_field:candidates[3].xy', 'unit': 'u99', 'path': None},
                       'missing_field:candidates[3].xy'):
            result = private_failure('invalid', reason)
            self.refuses(self.public.check_official, result, self.kit)
            projected = self.public.project(result, 'agreed')
            self.assertEqual(projected, failed('invalid', 'missing_field'))
            self.public.check_official(projected, self.kit)
            self.assertNotIn(b'u99', self.public.dumps(projected))
            self.assertNotIn(b'candidates[3]', self.public.dumps(projected))

    # mutation: publish entry_too_large unchanged as a refused reason.
    def test_entry_too_large_maps_to_the_public_entry_limit(self):
        """An oversized entry projects to limit with the entry_bytes reason."""
        result = private_failure('refused', {'code': 'entry_too_large', 'unit': None, 'path': None})
        projected = self.public.project(result, 'agreed')
        self.assertEqual(projected['status'], 'limit')
        self.assertEqual(projected['reason'], 'entry_bytes')
        self.public.check_official(projected, self.kit)
        for status in ('refused', 'limit'):
            self.refuses(self.public.check_official, failed(status, 'entry_too_large'), self.kit)
        record = load('entries/1.json')
        record['revisions'][0]['practice'] = {'status': 'limit', 'score': None,
                                             'reason': 'entry_too_large'}
        self.refuses(self.public.check_entry, record)

    # mutation: include private values from an early refusal as invented metadata.
    def test_project_preserves_null_metadata_on_early_refusal(self):
        """Projection does not invent unavailable fingerprints or review metadata."""
        result = private_failure('refused', {'code': 'not_approved', 'unit': None, 'path': None})
        for field in ('kit_sha256', 'scorer_commit', 'set_sha256', 'review', 'limits'):
            result[field] = None
        result['measured'] = dict.fromkeys(result['measured'])
        projected = self.public.project(result, 'pending')
        for field in ('kit_sha256', 'scorer_commit', 'set_sha256', 'review', 'limits'):
            self.assertIsNone(projected[field])
        self.assertEqual(projected['reason'], 'not_approved')
        self.public.check_official(projected, self.kit)

    # mutation: bypass validation or use a different JSON writer in write.
    def test_write_checks_then_emits_exact_canonical_bytes(self):
        """The sole record writer validates before changing an existing file."""
        with tempfile.TemporaryDirectory(dir=ROOT / 'tests', prefix='.rounds-') as tmp:
            path = Path(tmp) / 'record.json'
            for kind, record, kit in (
                    ('round', load('rounds/scored.json'), self.kit),
                    ('entry', load('entries/1.json'), None),
                    ('batch', load('checking/batch-001.json'), None),
                    ('official', official(), self.kit)):
                with self.subTest(kind=kind):
                    self.public.write(path, record, kind, kit=kit)
                    self.assertEqual(path.read_bytes(), canonical(record))
                    original = path.read_bytes()
                    record['unexpected'] = True
                    self.refuses(self.public.write, path, record, kind, kit)
                    self.assertEqual(path.read_bytes(), original)

    # mutation: allow open to become scored without freezing and scoring.
    def test_phase_transition_matrix(self):
        """Only the directed weekly lifecycle transitions are accepted."""
        phases = ('announced', 'open', 'preparing', 'scoring', 'paused', 'scored', 'empty')
        allowed = {('announced', 'open'), ('open', 'preparing'), ('open', 'empty'),
                   ('preparing', 'scoring'), ('preparing', 'paused'),
                   ('scoring', 'scored'), ('scoring', 'paused'),
                   ('paused', 'preparing'), ('paused', 'scoring')}
        for old in phases:
            for new in phases:
                with self.subTest(old=old, new=new):
                    before, after = load(f'rounds/{old}.json'), load(f'rounds/{new}.json')
                    if (old, new) in allowed:
                        self.public.check_transition(before, after)
                    else:
                        self.refuses(self.public.check_transition, before, after)

    # mutation: assign dense ranks after ties rather than skipping occupied places.
    def test_top_and_middle_ties_use_shared_competition_places(self):
        """Equal scores share places and display ties in pull request order."""
        record = board([(9, 3, 'retains', 10, False), (2, 3, 'retains', 20, False),
                        (8, 0, 'retains', 30, False), (5, 0, 'retains', 40, False),
                        (7, -1, 'retains', 50, False)])
        result = self.public.standings(record)
        self.assertEqual(result, {'ranked': [
            {'pr': pr, 'revision': revision(pr), 'score': score, 'place': place}
            for pr, score, place in ((2, 3, 1), (9, 3, 1), (5, 0, 3), (8, 0, 3), (7, -1, 5))
        ], 'champion': {'kind': 'kit'}})

    # mutation: break a winning tie by pull request number before receipt time.
    def test_top_winning_tie_uses_earliest_receipt(self):
        """The first received tied winner succeeds while both keep place one."""
        record = board([(9, 3, 'replaces', 20, False), (12, 3, 'replaces', 10, False),
                        (1, 0, 'retains', 5, False)])
        result = self.public.standings(record)
        self.assertEqual(result['champion'], identity(record, 12))
        self.assertEqual([(r['pr'], r['place']) for r in result['ranked']],
                         [(9, 1), (12, 1), (1, 3)])

    # mutation: break equal receipt times by input order.
    def test_top_winning_tie_with_equal_receipts_uses_lower_pr(self):
        """Equal winning scores and receipts are resolved by pull request number."""
        record = board([(12, 3, 'replaces', 10, False), (9, 3, 'replaces', 10, False)])
        self.assertEqual(self.public.standings(record)['champion'], identity(record, 9))

    # mutation: round scores to one decimal before assigning places.
    def test_places_follow_published_scores_before_display_rounding(self):
        """Distinct close published scores have distinct places."""
        record = board([(1, 1.01, 'retains', 10, False), (2, 1.04, 'retains', 20, False)])
        self.assertEqual([(r['pr'], r['place']) for r in self.public.standings(record)['ranked']],
                         [(2, 1), (1, 2)])

    # mutation: always print four decimals or expand genuine ties.
    def test_display_scores_adds_only_the_needed_decimals(self):
        """Scores are signed with one decimal except where distinct values collide."""
        cases = [([0, -1, 3], ['+0.0', '-1.0', '+3.0']),
                 ([1, 1, 2], ['+1.0', '+1.0', '+2.0']),
                 ([41.01, 41.04, -2], ['+41.01', '+41.04', '-2.0']),
                 ([1.001, 1.004, 9], ['+1.001', '+1.004', '+9.0']),
                 ([1.0001, 1.0004], ['+1.0001', '+1.0004']),
                 ([-1.001, -1.004], ['-1.001', '-1.004']), ([], [])]
        for scores, expected in cases:
            with self.subTest(scores=scores):
                self.assertEqual(self.public.display_scores(scores), expected)

    # mutation: allow a project entry to rank or become champion.
    def test_project_entries_never_rank_or_replace(self):
        """A higher scoring project entry is excluded from ranking and succession."""
        record = board([(1, 3, 'replaces', 1, True), (2, 2, 'replaces', 2, False)])
        result = self.public.standings(record)
        self.assertEqual([row['pr'] for row in result['ranked']], [2])
        self.assertEqual(result['champion'], identity(record, 2))
        record['received'][1]['project_entry'] = True
        self.assertEqual(self.public.standings(record), {'ranked': [], 'champion': {'kind': 'kit'}})

    # mutation: rank any result regardless of admission or result status.
    def test_only_admitted_scored_revisions_rank(self):
        """A refused admission, wrong revision or failed run cannot rank."""
        record = board([(1, 3, 'replaces', 1, False), (2, 2, 'replaces', 2, False),
                        (3, 1, 'retains', 3, False), (4, 0, 'retains', 4, False)])
        record['received'][0]['outcome'] = 'refused'
        record['results'][1]['revision'] = revision(200)
        record['results'][2]['official'] = failed()
        self.assertEqual([r['pr'] for r in self.public.standings(record)['ranked']], [4])

    # mutation: choose the highest score overall instead of the highest bootstrap winner.
    def test_highest_replacing_challenger_succeeds(self):
        """Succession chooses the highest score among replacing challengers only."""
        record = board([(1, 4, 'retains', 1, False), (2, 2, 'replaces', 2, False),
                        (3, 1, 'replaces', 0, False)])
        self.assertEqual(self.public.standings(record)['champion'], identity(record, 2))

    # mutation: require a volunteer incumbent before accepting a replacing challenger.
    def test_kit_incumbent_can_be_replaced(self):
        """The first volunteer can replace the kit baseline supplied as incumbent."""
        record = board([(1, 3, 'replaces', 1, False)])
        self.assertIsNone(record['kit_result'])
        self.assertEqual(record['incumbent_result']['status'], 'scored')
        self.assertEqual(self.public.standings(record)['champion'], identity(record, 1))

    # mutation: overwrite a volunteer incumbent when no conclusion says replaces.
    def test_incumbent_is_retained_for_each_nonwinning_outcome(self):
        """Retained, missing, failed and absent challengers leave the incumbent intact."""
        incumbent = {'kind': 'champion', 'pr': 90, 'revision': revision(90),
                     'entry_sha256': 'a' * 64, 'round': 1}
        for conclusion in ('retains', 'no_champion', None):
            with self.subTest(conclusion=conclusion):
                record = board([(1, 3, 'retains', 1, False)], incumbent)
                if conclusion is None:
                    record['results'][0]['official']['bootstrap'] = None
                else:
                    record['results'][0]['official']['bootstrap']['conclusion'] = conclusion
                self.assertEqual(self.public.standings(record)['champion'], incumbent)
        for rows in ([], [(1, 3, 'replaces', 1, True)]):
            record = board(rows, incumbent)
            self.assertEqual(self.public.standings(record)['champion'], incumbent)
        record = board([(1, 3, 'replaces', 1, False)], incumbent)
        record['results'][0]['official'] = failed()
        self.assertEqual(self.public.standings(record)['champion'], incumbent)

    # mutation: discard a replacing conclusion when the volunteer incumbent fails.
    def test_failed_champion_uses_the_scored_kit_fallback(self):
        """A challenger can replace a failed champion by comparison with the kit."""
        record = board([(1, 3, 'replaces', 1, False)])
        record['incumbent'] = {'kind': 'champion', 'pr': 90, 'revision': revision(90),
                               'entry_sha256': 'a' * 64, 'round': 1}
        record['kit_result'] = record['incumbent_result']
        record['incumbent_result'] = failed()
        self.assertEqual(self.public.standings(record)['champion'], identity(record, 1))

    # mutation: promote a challenger even when neither comparison program scored.
    def test_no_scored_comparator_promotes_nobody(self):
        """Without a scored incumbent or kit baseline the incumbent is retained."""
        record = board([(1, 3, 'replaces', 1, False)])
        record['incumbent'] = {'kind': 'champion', 'pr': 90, 'revision': revision(90),
                               'entry_sha256': 'a' * 64, 'round': 1}
        record['incumbent_result'] = failed()
        record['kit_result'] = failed('limit', 'memory')
        self.assertEqual(self.public.standings(record)['champion'], record['incumbent'])

    # mutation: accept negative delivery counts or acknowledgements above sent.
    def test_batch_counts_and_identity_are_typed(self):
        """Delivery records contain consistent non-negative integer counts."""
        for path, value in ((('candidates',), -1), (('sent',), True),
                            (('sent',), 13), (('acknowledged',), 1),
                            (('program', 'revision'), 'a' * 64)):
            record = load('checking/batch-001.json')
            assign(record, path, value)
            self.refuses(self.public.check_batch, record)


# The fake is launched on PATH, as tests/fakes/podman is. It reads invented
# GitHub responses and logs calls; an unsupported request fails closed.
GH_FAKE = r'''
import base64
import json
import os
from pathlib import Path
import sys
from urllib.parse import parse_qs, unquote, urlsplit

args = sys.argv[1:]
with open(os.environ['ROUND_GH_LOG'], 'a', encoding='utf-8') as stream:
    stream.write(json.dumps(args) + '\n')
data = json.loads(Path(os.environ['ROUND_GH_DATA']).read_bytes())

def emit(value):
    if isinstance(value, bytes):
        sys.stdout.buffer.write(value)
    else:
        print(json.dumps(value))

def stop():
    print('unsupported_fake_request', file=sys.stderr)
    raise SystemExit(97)

if args[:2] == ['auth', 'status']:
    raise SystemExit(0)
if args[:2] == ['pr', 'create']:
    print('https://example.invalid/contests/pull/900')
    raise SystemExit(0)
if args[:2] == ['pr', 'view']:
    number = next((a for a in args[2:] if a.isdigit()), None)
    if number not in data['pulls']:
        stop()
    emit(data['pulls'][number])
    raise SystemExit(0)
if args[:2] == ['api', 'user']:
    emit({'id': 70001, 'login': 'fredestante', 'name': 'Invented Operator', 'email': None})
    raise SystemExit(0)
if not args or args[0] != 'api':
    stop()
if '--input' in args:
    with open(os.environ['ROUND_GH_LOG'], 'a', encoding='utf-8') as stream:
        stream.write(json.dumps(['input', json.load(sys.stdin)]) + '\n')
endpoint = next((a for a in args[1:] if a.startswith(('repos/', '/repos/'))), None)
if endpoint is None:
    stop()
endpoint = endpoint.lstrip('/')
parsed = urlsplit(endpoint)
parts = parsed.path.split('/')
query = parse_qs(parsed.query)
fields = {}
for i, arg in enumerate(args[:-1]):
    if arg in ('-f', '-F', '--field', '--raw-field') and '=' in args[i + 1]:
        key, value = args[i + 1].split('=', 1)
        fields[key] = value
ref = query.get('ref', [fields.get('ref', 'main')])[0]
if len(parts) >= 5 and parts[3] == 'contents':
    name = unquote('/'.join(parts[4:]))
    key = ref + ':' + name
    if key not in data['files']:
        key = 'main:' + name if ref == 'main' else key
    if key not in data['files']:
        raise SystemExit(1)
    raw = base64.b64decode(data['files'][key])
    if any('application/vnd.github.raw' in arg for arg in args):
        emit(raw)
    else:
        emit({'type': 'file', 'path': name, 'encoding': 'base64',
              'content': base64.b64encode(raw).decode(), 'sha': 'e' * 40})
elif len(parts) >= 4 and parts[3] in ('commits', 'branches'):
    sha = data['head'] if len(parts) == 4 or parts[4] == 'main' else parts[4]
    known = data.get('commits', {}).get(sha, {})
    emit({'sha': sha, 'commit': {'message': 'Invented commit\n'},
          'parents': [{'sha': parent} for parent in known.get('parents', [])],
          'files': [{'filename': name} for name in known.get('files', [])]})
elif len(parts) >= 5 and parts[3] == 'git' and parts[4] in ('blobs', 'trees', 'commits', 'refs'):
    emit({'sha': data['head'], 'tree': {'sha': data['head']}})
elif len(parts) >= 5 and parts[3:5] == ['git', 'ref']:
    emit({'object': {'sha': data['head']}})
elif len(parts) == 4 and parts[3] == 'pulls':
    emit(list(data['pulls'].values()))
elif len(parts) == 5 and parts[3] == 'pulls':
    emit(data['pulls'].get(parts[4], {}))
elif len(parts) >= 4 and parts[3] == 'compare':
    known = data.get('commits', {}).get(parts[4].split('...')[-1] if len(parts) > 4 else None, {})
    names = known.get('files', ['entries/radio-m072/detect.py'])
    emit({'files': [{'filename': name, 'status': 'modified'} for name in names]})
else:
    stop()
'''


class RoundCommands(unittest.TestCase):
    """Task 7.2: CLI boundaries with a fake gh and no real Git process."""

    def setUp(self):
        self.assertTrue((ROOT / 'tools/rounds.py').is_file(),
                        'tools/rounds.py is not implemented yet')
        self.assertTrue((ROOT / 'tools/public.py').is_file(),
                        'tools/public.py is not implemented yet')
        self.temporary = tempfile.TemporaryDirectory(dir=ROOT / 'tests', prefix='.rounds-')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.repo = self.root / 'checkout'
        self.repo.mkdir()
        shutil.copytree(ROOT / 'tools', self.repo / 'tools',
                        ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
        shutil.copytree(FIXTURE / 'kits', self.repo / 'kits')
        self.project = 'radio-fixture'
        self.kit = load('kits/radio-m072/kit.json')
        self.kit_commit = 'b' * 40
        self.head = 'c' * 40
        self.now = REAL_DATETIME(2026, 12, 7, 12, tzinfo=UTC)
        self.close = int(REAL_DATETIME(2026, 12, 6, 23, 59, tzinfo=UTC).timestamp())
        self.files = {}
        self.pulls = {}
        self.commits = {}
        self.git_calls = []
        self.command_calls = []
        self.writes = []
        self.written_paths = set()
        self.registry = {'id': self.project, 'kind': 'contest', 'state': 'open',
                         'kit': {'sha256': digest((self.repo / 'kits/radio-m072/MANIFEST').read_bytes())},
                         'test_set': {'size': 0, 'sha256': None}}
        self.records = self.repo / 'rounds' / self.project
        self.records.mkdir(parents=True)
        # Staged rounds are published at main's head, so that commit last changed them.
        self.commits[self.head] = {'parents': ['0' * 40],
                                   'files': [f'rounds/{self.project}/round-{n:03}.json' for n in (1, 2)]}
        put(self.repo / 'rounds/project-accounts.json', [80003])
        self.runbook = self.repo / 'docs/scorer-runbook.md'
        self.runbook.parent.mkdir()
        self.replay_evidence()
        self.bin = self.root / 'bin'
        self.bin.mkdir()
        gh = self.bin / 'gh'
        gh.write_text('#!' + sys.executable + '\n' + GH_FAKE, encoding='utf-8')
        gh.chmod(0o755)
        self.gh_log = self.root / 'gh.jsonl'
        self.gh_data = self.root / 'gh-data.json'
        self.env = {'PATH': str(self.bin), 'ROUND_GH_DATA': str(self.gh_data),
                    'ROUND_GH_LOG': str(self.gh_log), 'TMPDIR': str(self.root),
                    'PYTHONDONTWRITEBYTECODE': '1', 'GH_PROMPT_DISABLED': '1'}
        self.publish_file('projects/' + self.project + '.yaml', registry_yaml(self.registry), self.head)
        for path in (self.repo / 'kits/radio-m072').rglob('*'):
            if path.is_file():
                self.publish_file(path.relative_to(self.repo).as_posix(), path.read_bytes(),
                                  self.kit_commit)
                self.publish_file(path.relative_to(self.repo).as_posix(), path.read_bytes(),
                                  self.head)

    def replay_evidence(self, *, kit=None, commit=None, independent='agreed', replay='agreed'):
        fingerprint = kit or self.registry['kit']['sha256']
        scorer = commit or self.head
        self.runbook.write_text(
            '# Scorer runbook\n\n## 9. Independent replay\n\n'
            'A second operator reproduced the invented record offline.\n\n'
            '## Records\n\n'
            '| Run | Date | Kit SHA-256 | Scorer commit | Set SHA-256 | Steps passed | Replay | Independent replay |\n'
            '| --- | --- | --- | --- | --- | --- | --- | --- |\n'
            f'| fixture | 2026-12-01 | {fingerprint} | {scorer} | {"3" * 64} | 1–9 | {replay} | {independent} |\n',
            encoding='utf-8')

    def publish_file(self, path, data, ref='main'):
        self.files[ref + ':' + path] = base64.b64encode(data).decode('ascii')

    def round_path(self, number=1):
        return self.records / f'round-{number:03}.json'

    def save_round(self, record):
        path = self.round_path(record['round'])
        put(path, record)
        self.publish_file(path.relative_to(self.repo).as_posix(), canonical(record), self.head)

    def stage_round(self, phase='open', number=1, **changes):
        record = load(f'rounds/{phase}.json')
        original_close = record['close']
        record.update(round=number, **changes)
        if original_close and record['close'] and original_close != record['close']:
            delta = (REAL_DATETIME.fromisoformat(record['close'].replace('Z', '+00:00')) -
                     REAL_DATETIME.fromisoformat(original_close.replace('Z', '+00:00'))).total_seconds()
            for row in record['received']:
                row['received_at'] += int(delta)
        if record['standings'] and record['standings']['champion']['kind'] == 'champion':
            record['standings']['champion']['round'] = number
        self.save_round(record)
        for row in record['received']:
            if row['outcome'] == 'admitted' and row['pr'] in (1, 2, 3):
                path = self.records / f'entries/{row["pr"]}.json'
                if not path.exists():
                    put(path, load(f'entries/{row["pr"]}.json'))
        return record

    def read_round(self, number=1):
        return json.loads(self.round_path(number).read_bytes())

    def stage_entry(self, pr, rev=None, data=None, author=None, *, approved=True,
                    reviewed=True, project_entry=False):
        rev = rev or revision(pr)
        data = data if data is not None else f'# Invented program {pr}\n'.encode()
        author = author if author is not None else 80000 + pr
        path = self.records / f'entries/{pr}.json'
        record = json.loads(path.read_bytes()) if path.exists() else {
            'schema': 'entry.v1', 'pr': pr, 'project_entry': project_entry, 'revisions': []}
        if reviewed:
            record['revisions'] = [row for row in record['revisions'] if row['revision'] != rev]
            record['revisions'].append({
                'revision': rev, 'entry_sha256': digest(data),
                'review': {'verdict': 'approved' if approved else 'refused',
                           'reason': 'none' if approved else 'network',
                           'model': 'invented-reviewer', 'model_version': 'fixture-1'},
                'practice': None})
            put(path, record)
        self.publish_file('entries/radio-m072/detect.py', data, rev)
        self.pulls[str(pr)] = {
            'number': pr, 'state': 'open', 'merged': False, 'draft': False,
            'user': {'id': author, 'login': f'invented-{author}'},
            'head': {'sha': rev, 'ref': f'entry-{pr}', 'repo': {'full_name': 'invented/fork'}},
            'base': {'sha': self.head, 'ref': 'main', 'repo': {'full_name': 'stillaloneorg/contests'}},
            'headRefOid': rev, 'author': {'id': author, 'login': f'invented-{author}'},
            'files': [{'path': 'entries/radio-m072/detect.py'}], 'closed_at': None}
        return rev

    def observation(self, pr, at, rev=None, *, state='open', closed_at=None, eligible=True):
        rev = rev or self.pulls[str(pr)]['head']['sha']
        return {'pr': pr, 'head': rev, 'base': self.head, 'state': state,
                'closed_at': closed_at, 'project': self.project if eligible else None,
                'kit': 'radio-m072' if eligible else None,
                'author_id': self.pulls[str(pr)]['user']['id'], 'observed_at': at}

    def receipts(self, observations, *, number=1):
        """Use the exact envelope printed by the site's receipt exporter."""
        path = self.root / 'receipts.json'
        previous = self.read_round(number - 1) if number > 1 else None
        start = (int(REAL_DATETIME.fromisoformat(previous['close'].replace('Z', '+00:00'))
                     .timestamp()) if previous else None)
        value = {'project': self.project, 'round': number,
                 'window': {'start': start, 'close': self.close},
                 # The exporter's id is the site's insertion order; a test lists rows in that order.
                 'observations': sorted(({'id': i + 1, **row} for i, row in enumerate(observations)),
                                        key=lambda row: (row['observed_at'], row['pr'], row['id'])),
                 'authors': list({pull['user']['id']: {
                     'author_id': pull['user']['id'], 'login': pull['user']['login']}
                     for pull in self.pulls.values()}.values())}
        put(path, value)
        return path

    def snapshots(self):
        return {p.relative_to(self.repo).as_posix(): p.read_bytes()
                for p in (self.repo / 'rounds').rglob('*.json')}

    def fake_git(self, args, kwargs):
        """Emulate Git responses in memory; never start a Git executable."""
        self.git_calls.append(args)
        args = list(args[1:])
        if args[:1] == ['-C']:
            args = args[2:]
        code, out = 0, b''
        if args and args[0] == 'rev-parse':
            out = (str(self.repo) if '--show-toplevel' in args else self.head).encode() + b'\n'
        elif args and args[0] == 'show':
            target = next((a for a in args[1:] if ':' in a and not a.startswith('-')), None)
            if target:
                ref, name = target.split(':', 1)
                key = ref + ':' + name
                if key in self.files:
                    out = base64.b64decode(self.files[key])
                elif (self.repo / name).is_file():
                    out = (self.repo / name).read_bytes()
                else:
                    code = 1
            elif any('%B' in a for a in args):
                out = b'Invented entry without a sign-off\n'
            else:
                out = self.head.encode() + b'\n'
        elif args and args[0] in ('log', 'rev-list'):
            out = self.head.encode() + b'\n'
        elif args and args[0] not in ('status', 'diff', 'switch', 'checkout', 'add', 'commit',
                                     'push', 'branch', 'config'):
            raise AssertionError('Unsupported emulated Git command: ' + repr(args))
        if kwargs.get('text') or kwargs.get('universal_newlines') or kwargs.get('encoding'):
            out = out.decode('utf-8')
            err = ''
        else:
            err = b''
        result = subprocess.CompletedProcess(['git', *args], code, out, err)
        if kwargs.get('check') and code:
            raise subprocess.CalledProcessError(code, result.args, out, err)
        return result

    def invoke(self, *args, success=True, network=False):
        """Run the actual CLI in an isolated checkout under the authorised root."""
        self.publish_file('projects/' + self.project + '.yaml', registry_yaml(self.registry), self.head)
        put(self.gh_data, {'files': self.files, 'pulls': self.pulls, 'head': self.head,
                           'commits': self.commits})
        now = self.now

        class Clock(REAL_DATETIME):
            @classmethod
            def now(cls, tz=None):
                return now.astimezone(tz) if tz is not None else now.replace(tzinfo=None)

            @classmethod
            def utcnow(cls):
                return now.astimezone(UTC).replace(tzinfo=None)

        real_run, real_popen = subprocess.run, subprocess.Popen

        def run(command, *positional, **kwargs):
            if isinstance(command, (list, tuple)) and Path(str(command[0])).name == 'git':
                return self.fake_git(command, kwargs)
            return real_run(command, *positional, **kwargs)

        def popen(command, *positional, **kwargs):
            self.assertIsInstance(command, (list, tuple), 'Shell commands are not allowed')
            self.command_calls.append([str(a) for a in command])
            self.assertEqual(Path(str(command[0])).name, 'gh',
                             'Only the PATH gh fake may start a child process')
            self.assertIn(str(command[0]), ('gh', str(self.bin / 'gh')),
                          'An absolute command must still name the fake gh')
            self.assertTrue(network, 'Scoring-machine commands must not invoke gh')
            return real_popen(command, *positional, **kwargs)

        previous_cwd = Path.cwd()
        saved_modules = {name: module for name, module in sys.modules.items()
                         if name in ('tools', 'public') or name.startswith('tools.')}
        for name in saved_modules:
            del sys.modules[name]
        out, err = io.StringIO(), io.StringIO()
        before = self.snapshots()
        try:
            os.chdir(self.repo)
            with mock.patch.dict(os.environ, self.env), \
                    mock.patch.object(sys, 'path', [str(self.repo / 'tools'), str(self.repo), *sys.path]), \
                    mock.patch.object(sys, 'dont_write_bytecode', True), \
                    mock.patch.object(tempfile, 'tempdir', str(self.root)), \
                    mock.patch.object(sys, 'argv', ['tools/rounds.py', *map(str, args)]), \
                    mock.patch('datetime.datetime', Clock), \
                    mock.patch('time.time', return_value=now.timestamp()), \
                    mock.patch('socket.create_connection', side_effect=AssertionError('No network')), \
                    mock.patch('socket.socket', side_effect=AssertionError('No network')), \
                    mock.patch('subprocess.run', side_effect=run), \
                    mock.patch('subprocess.Popen', side_effect=popen), \
                    mock.patch('sys.stdout', out), mock.patch('sys.stderr', err):
                public = importlib.import_module('tools.public')
                # A direct script may use either import public or tools.public.
                # Both names must identify the writer being observed here.
                sys.modules['public'] = public
                with mock.patch.object(public, 'write', wraps=public.write) as writer:
                    try:
                        runpy.run_path(str(self.repo / 'tools/rounds.py'), run_name='__main__')
                    except SystemExit as exited:
                        code = exited.code or 0
                    else:
                        code = 0
                    written = {Path(call.args[0]).resolve() for call in writer.call_args_list}
                    self.writes.extend(writer.call_args_list)
                    self.written_paths.update(written)
                after = self.snapshots()
                for name, data in after.items():
                    if before.get(name) != data:
                        self.assertIn((self.repo / name).resolve(), written,
                                      'Every changed public record must pass through public.write')
                        self.assertEqual(data, public.dumps(json.loads(data)))
        finally:
            os.chdir(previous_cwd)
            for name in list(sys.modules):
                if name in ('tools', 'public') or name.startswith('tools.'):
                    del sys.modules[name]
            sys.modules.update(saved_modules)
        output = out.getvalue() + err.getvalue()
        if success:
            self.assertEqual(code, 0, output)
        else:
            self.assertNotEqual(code, 0, output)
            self.assertEqual(self.snapshots(), before, 'Refusal must not alter public records')
        if success:
            # The next command sees these invented changes as if Fred had merged
            # their proposal. No real branch, commit or pull request is created.
            for name, data in self.snapshots().items():
                self.publish_file(name, data, self.head)
        return output

    def freeze(self, observations, *, number=1, **receipt_args):
        path = self.receipts(observations, number=number, **receipt_args)
        self.invoke('freeze', self.project, number, path, network=True)
        return self.read_round(number)

    def outcomes(self, record):
        return {row['pr']: row['outcome'] for row in record['received']}

    def projections(self, record, *, replay='agreed'):
        """Single adapter for projection filenames in the CLI contract."""
        directory = self.root / 'projections'
        directory.mkdir(exist_ok=True)
        for row in record['results']:
            result = copy.deepcopy(row['official'])
            result['replay'] = replay
            put(directory / f'{row["pr"]}.json', result)
        for field, name in (('incumbent_result', 'incumbent'), ('kit_result', 'kit')):
            if record[field] is not None:
                result = copy.deepcopy(record[field])
                result['replay'] = replay
                put(directory / f'{name}.json', result)
        return directory

    def counts_summary(self):
        """Single adapter for the counts-only summary named by design D-10."""
        batch = load('checking/batch-001.json')
        return {'batch': 1, **{field: batch[field]
                              for field in ('program', 'source', 'candidates', 'run')}}

    def practice_files(self, pr=7):
        """Prepare a row 31 review and public projection for the default program."""
        review = {'entry_sha256': digest(f'# Invented program {pr}\n'.encode()),
                  'verdict': 'approved', 'reason_code': 'none',
                  'model': 'invented-reviewer', 'model_version': 'fixture-1',
                  'checklist': '0' * 64}
        result = official()
        result.update(entry_sha256=review['entry_sha256'], kit='radio-m072',
                      kit_sha256=self.read_round()['kit_sha256'])
        review_path, result_path = self.root / 'review.json', self.root / 'projection.json'
        put(review_path, review)
        put(result_path, result)
        return review_path, result_path

    # mutation: set a close when announcing round one.
    def test_announce_writes_no_close(self):
        """Announcement creates round one without a date or a timed opening."""
        self.invoke('announce', self.project, network=True)
        record = self.read_round()
        self.assertEqual(record['phase'], 'announced')
        self.assertEqual(record['round'], 1)
        self.assertIsNone(record['close'])
        self.assertEqual(record['incumbent'], {'kind': 'kit'})
        self.assertEqual(record['kit_sha256'], self.registry['kit']['sha256'])

    # mutation: write only local records or create an unsigned commit on main.
    def test_mac_commands_propose_signed_records_without_merging(self):
        """A Mac command proposes only its canonical record on a feature branch."""
        self.invoke('announce', self.project, network=True)
        calls = [json.loads(line) for line in self.gh_log.read_text().splitlines()]
        payloads = [call[1] for call in calls if call[0] == 'input']
        committed = next(p for p in payloads if 'message' in p)
        self.assertIn('Signed-off-by: Invented Operator <70001+fredestante@users.noreply.github.com>',
                      committed['message'])
        self.assertEqual(committed['parents'], [self.head])
        reference = next(p for p in payloads if 'ref' in p)
        self.assertTrue(reference['ref'].startswith('refs/heads/feat/rounds-'))
        tree = next(p for p in payloads if 'base_tree' in p)
        self.assertEqual([item['path'] for item in tree['tree']],
                         ['rounds/radio-fixture/round-001.json'])
        created = next(call for call in calls if call[:2] == ['pr', 'create'])
        self.assertEqual(created[created.index('--base') + 1], 'main')
        self.assertFalse(any(call[:2] == ['pr', 'merge'] for call in calls))
        self.assertEqual(self.git_calls, [])

    # mutation: omit the registry-state gate from either announce or open.
    def test_announce_and_open_require_an_open_registry_project(self):
        """Both commands refuse a registry project that is not open."""
        for command in ('announce', 'open'):
            for state in ('draft', 'approved', 'paused'):
                with self.subTest(command=command, state=state):
                    self.registry['state'] = state
                    self.invoke(command, self.project, success=False, network=True)

    # mutation: read projects/<id>.json, or the registry's main instead of the pinned commit.
    def test_registry_yaml_is_read_at_the_pinned_registry_commit(self):
        """The project file is the index's YAML, read at the commit the round records."""
        draft = dict(self.registry, state='draft')
        self.publish_file('projects/' + self.project + '.yaml', registry_yaml(draft), 'main')
        self.invoke('announce', self.project, network=True)
        self.assertEqual(self.read_round()['registry_commit'], self.head)
        calls = [json.loads(line) for line in self.gh_log.read_text().splitlines()]
        reads = [call[1] for call in calls if call[0] == 'api' and '/contents/projects/' in call[1]]
        self.assertEqual(reads, [f'repos/stillaloneorg/index/contents/projects/{self.project}.yaml?ref={self.head}'])

    # mutation: accept YAML the reader does not understand instead of refusing it.
    def test_registry_reader_refuses_yaml_outside_its_subset(self):
        """Anchors, block scalars and tabs are refused rather than guessed."""
        rounds = importlib.import_module('tools.rounds')
        self.assertEqual(rounds.registry_yaml(registry_yaml(self.registry)), {
            'id': self.project, 'kind': 'contest', 'title': 'Invented radio contest: #1',
            'holder': 'Invented source', 'language': 'en', 'translation': False, 'unit': 'program',
            'state': 'open', 'gate': {'criteria': [], 'thresholds': {}},
            'test_set': {'sha256': None, 'size': 0}, 'kit': {'sha256': self.registry['kit']['sha256']}})
        for text in (b'id: &a x\n', b'title: |\n  x\n', b'id: x\n\tkind: y\n', b'id: x\nid: y\n',
                     b'gate: { criteria: [a, }\n', b'- x\n'):
            with self.subTest(text=text), self.assertRaises(importlib.import_module('tools.public').RecordError):
                rounds.registry_yaml(text)

    # mutation: compare the registry digest to a local unpinned MANIFEST only.
    def test_announce_and_open_check_the_manifest_at_the_pinned_commit(self):
        """The pinned MANIFEST must match the registry even when local bytes match."""
        name = 'kits/radio-m072/MANIFEST'
        self.publish_file(name, b'changed invented manifest\n', self.kit_commit)
        self.publish_file(name, b'changed invented manifest\n', self.head)
        for command in ('announce', 'open'):
            with self.subTest(command=command):
                self.invoke(command, self.project, success=False, network=True)

    # mutation: accept a recorded digest without comparing it with the registry.
    def test_registry_manifest_digest_must_match(self):
        """A changed registry kit fingerprint blocks announcement and opening."""
        self.registry['kit']['sha256'] = 'f' * 64
        for command in ('announce', 'open'):
            self.invoke(command, self.project, success=False, network=True)

    # mutation: accept Fred's own replay as independent replay evidence.
    def test_opening_requires_agreed_independent_replay_for_the_exact_pair(self):
        """Replay evidence must name this kit and scorer and an independent agreement."""
        cases = [dict(independent='pending'), dict(independent='did_not_agree'),
                 dict(kit='f' * 64), dict(commit='f' * 40)]
        for changes in cases:
            self.replay_evidence(**changes)
            for command in ('announce', 'open'):
                with self.subTest(command=command, changes=changes):
                    self.invoke(command, self.project, success=False, network=True)
        self.runbook.write_text('# Scorer runbook\n', encoding='utf-8')
        for command in ('announce', 'open'):
            self.invoke(command, self.project, success=False, network=True)

    # mutation: pin main's head as the scorer instead of the commit the Records row names, or drop on_main().
    def test_opening_pins_the_replayed_scorer_commit_on_mains_first_parent_line(self):
        """The row's scorer commit is pinned only when it is one of main's own first-parent commits."""
        replayed, side = 'd' * 40, 'e' * 40
        for path in (self.repo / 'kits/radio-m072').rglob('*'):
            if path.is_file():
                # The same kit at both commits, so only the first-parent check can refuse the side one.
                for commit in (replayed, side):
                    self.publish_file(path.relative_to(self.repo).as_posix(), path.read_bytes(), commit)
        self.replay_evidence(commit=replayed)
        self.commits[self.head] = {'parents': [replayed, side]}
        self.invoke('announce', self.project, network=True)
        record = self.read_round()
        self.assertEqual((record['scorer_commit'], record['kit_commit']), (replayed, replayed))
        self.round_path().unlink()
        self.replay_evidence(commit=side)
        output = self.invoke('announce', self.project, success=False, network=True)
        self.assertIn('refused: scorer_commit', output)

    # mutation: use the next Sunday even when it is fewer than seven days away.
    def test_first_open_close_is_the_first_sunday_at_least_seven_days_ahead(self):
        """Opening announced round one computes its close from the UTC command time."""
        cases = [('2026-12-07T12:00:00Z', '2026-12-20T23:59:00Z'),
                 ('2026-12-09T00:00:00Z', '2026-12-20T23:59:00Z'),
                 ('2026-12-12T22:00:00Z', '2026-12-20T23:59:00Z'),
                 ('2026-12-13T23:58:59Z', '2026-12-20T23:59:00Z'),
                 ('2026-12-13T23:59:00Z', '2026-12-20T23:59:00Z'),
                 ('2026-12-13T23:59:01Z', '2026-12-27T23:59:00Z')]
        for now, close in cases:
            with self.subTest(now=now):
                announced = self.stage_round('announced')
                self.now = REAL_DATETIME.fromisoformat(now.replace('Z', '+00:00'))
                self.invoke('open', self.project, network=True)
                opened = self.read_round()
                self.assertEqual(opened['close'], close)
                self.assertEqual(opened['phase'], 'open')
                for field in ('kit', 'kit_sha256', 'kit_commit', 'incumbent', 'practice_seed'):
                    self.assertEqual(opened[field], announced[field])

    # mutation: expose a --close option which overrides the weekly rule.
    def test_no_option_can_set_a_different_close(self):
        """The operator cannot override the computed close with a command option."""
        for command in ('announce', 'open'):
            for option in ('--close', '--close=2026-12-31T12:00:00Z'):
                if command == 'open':
                    self.stage_round('announced')
                else:
                    self.round_path().unlink(missing_ok=True)
                args = [command, self.project, option]
                if option == '--close':
                    args.append('2026-12-31T12:00:00Z')
                self.invoke(*args, success=False, network=True)

    # mutation: carry a volunteer champion into a different kit.
    def test_new_kit_starts_with_its_own_incumbent(self):
        """Opening under a new kit discards the previous kit's champion identity."""
        self.stage_round('scored')
        new_name = 'invented-next-kit'
        folder = self.repo / 'kits' / new_name
        shutil.copytree(self.repo / 'kits/radio-m072', folder)
        new_kit = copy.deepcopy(self.kit)
        new_kit['kit'] = new_name
        put(folder / 'kit.json', new_kit)
        files = sorted((p for p in folder.rglob('*') if p.is_file() and p.name != 'MANIFEST'),
                       key=lambda p: p.relative_to(folder).as_posix().encode('utf-8'))
        manifest = ''.join(f'{digest(p.read_bytes())}  {p.relative_to(folder).as_posix()}\n'
                           for p in files).encode('utf-8')
        (folder / 'MANIFEST').write_bytes(manifest)
        self.registry['kit']['sha256'] = digest(manifest)
        self.replay_evidence()
        for path in folder.rglob('*'):
            if path.is_file():
                self.publish_file(path.relative_to(self.repo).as_posix(), path.read_bytes(), self.head)
        self.invoke('open', self.project, network=True)
        opened = self.read_round(2)
        self.assertEqual(opened['incumbent'], {'kind': 'kit'})
        self.assertEqual(opened['kit'], new_name)

    # mutation: use the command date instead of the previous close for later rounds.
    def test_later_round_closes_the_sunday_after_the_previous_close(self):
        """Later rounds inherit the preceding champion and add one weekly period."""
        old = self.stage_round('scored')
        self.now = REAL_DATETIME(2026, 12, 18, 12, tzinfo=UTC)
        self.invoke('open', self.project, network=True)
        opened = self.read_round(2)
        self.assertEqual(opened['close'], '2026-12-13T23:59:00Z')
        self.assertEqual(opened['incumbent'], old['standings']['champion'])

    # mutation: include a receipt exactly at close or exclude one at the previous close.
    def test_freeze_window_is_half_open(self):
        """A later round includes its start and excludes its closing instant."""
        self.stage_round('empty', close='2026-11-29T23:59:00Z')
        self.stage_round(number=2)
        start = self.close - WEEK
        observations = []
        for pr, receipt in ((1, start - 1), (2, start), (3, self.close - 1),
                            (4, self.close), (5, self.close + 1)):
            self.stage_entry(pr)
            observations.append(self.observation(pr, receipt))
        record = self.freeze(observations, number=2)
        self.assertEqual(self.outcomes(record), {2: 'admitted', 3: 'admitted'})
        self.assertEqual(record['admitted_count'], 2)
        self.assertEqual(record['phase'], 'preparing')

    # mutation: impose the opening time as the start of round one's window.
    def test_round_one_has_no_start_and_keeps_announced_receipts(self):
        """A reviewed revision received long before opening still enters round one."""
        self.stage_round()
        self.stage_entry(7)
        record = self.freeze([self.observation(7, self.close - 90 * 86400)])
        self.assertEqual(self.outcomes(record), {7: 'admitted'})
        self.assertEqual(record['received'][0]['received_at'], self.close - 90 * 86400)

    # mutation: freeze an announced round using a guessed close.
    def test_freeze_refuses_announced_round(self):
        """An announcement cannot be frozen before an operator opens it."""
        self.stage_round('announced')
        path = self.receipts([])
        self.invoke('freeze', self.project, 1, path, success=False, network=True)

    # mutation: admit an unchanged head in every round in which it is observed open.
    def test_each_revision_is_judged_only_in_its_receipt_window(self):
        """A head first received earlier does not enter again after close and reopen."""
        self.stage_round('empty', close='2026-11-29T23:59:00Z')
        self.stage_round(number=2)
        rev = self.stage_entry(1)
        start = self.close - WEEK
        observations = [self.observation(1, start - 30, rev),
                        self.observation(1, start + 10, rev, state='closed', closed_at=start + 5),
                        self.observation(1, start + 20, rev)]
        record = self.freeze(observations, number=2)
        self.assertEqual(record['received'], [])
        self.assertEqual(record['phase'], 'empty')

    # mutation: use the latest observation even when it is after the close.
    def test_freeze_uses_the_last_head_strictly_before_close(self):
        """A later head at or after close cannot replace the frozen revision."""
        for at in (self.close, self.close + 20):
            with self.subTest(at=at):
                self.stage_round()
                first = self.stage_entry(1, revision(101), b'# Invented A\n')
                second = self.stage_entry(1, revision(102), b'# Invented B\n')
                record = self.freeze([self.observation(1, self.close - 20, first),
                                      self.observation(1, at, second)])
                self.assertEqual(record['received'][0]['revision'], first)
                self.assertEqual(record['received'][0]['outcome'], 'admitted')

    # mutation: choose the earliest eligible head instead of the final pre-close head.
    def test_last_preclose_revision_and_eligibility_win(self):
        """The final observation decides the revision and eligibility at the freeze."""
        self.stage_round()
        a = self.stage_entry(1, revision(101), b'# Invented A\n')
        b = self.stage_entry(1, revision(102), b'# Invented B\n')
        self.stage_entry(2)
        observations = [self.observation(1, self.close - 30, a),
                        self.observation(1, self.close - 10, b),
                        self.observation(2, self.close - 30),
                        self.observation(2, self.close - 10, eligible=False)]
        record = self.freeze(list(reversed(observations)))
        self.assertEqual(self.outcomes(record), {1: 'admitted', 2: 'not_eligible'})
        row = next(row for row in record['received'] if row['pr'] == 1)
        self.assertEqual(row['revision'], b)
        self.assertEqual(row['received_at'], self.close - 10)

    # mutation: treat every pull request observed as a received entry.
    def test_never_eligible_pull_request_is_not_received(self):
        """A pull request with no eligible observation is omitted from received."""
        self.stage_round()
        self.stage_entry(1)
        record = self.freeze([self.observation(1, self.close - 10, eligible=False)])
        self.assertEqual(record['received'], [])
        self.assertEqual(record['phase'], 'empty')

    # mutation: use observed_at instead of GitHub closed_at for withdrawal.
    def test_withdrawal_uses_closed_at_even_if_observed_after_close(self):
        """A pre-close withdrawal first seen after close still withdraws the head."""
        self.stage_round()
        self.stage_entry(20)
        record = self.freeze([self.observation(20, self.close - 40),
                              self.observation(20, self.close + 20, state='closed',
                                               closed_at=self.close - 20)])
        self.assertEqual(self.outcomes(record), {20: 'withdrawn'})
        self.assertEqual(record['phase'], 'empty')

    # mutation: take the first eligible sighting as the receipt, or order a reopen by time, not by id.
    def test_freeze_matches_the_sites_check_on_shared_histories(self):
        """The site's import accepts exactly the received rows this command writes."""
        shared = load('freeze-histories.json')
        self.assertEqual(shared['close'], self.close)
        for case in shared['cases']:
            with self.subTest(case=case['name']):
                self.stage_round('open')
                self.assertEqual(self.freeze(case['observations'])['received'], case['received'])

    # mutation: treat a closure at the closing instant as a withdrawal.
    def test_withdrawal_at_or_after_close_does_not_remove_the_entry(self):
        """A head remains entered when its author closes it at or after the close."""
        for closed_at in (self.close, self.close + 1):
            with self.subTest(closed_at=closed_at):
                self.stage_round()
                self.stage_entry(20)
                record = self.freeze([self.observation(20, self.close - 40),
                                      self.observation(20, self.close + 20, state='closed',
                                                       closed_at=closed_at)])
                self.assertEqual(self.outcomes(record), {20: 'admitted'})

    # mutation: keep a withdrawal after the pull request reopens before close.
    def test_reopen_before_close_undoes_a_withdrawal(self):
        """A later pre-close open observation restores an in-window revision."""
        self.stage_round()
        self.stage_entry(21)
        record = self.freeze([self.observation(21, self.close - 60),
                              self.observation(21, self.close - 40, state='closed',
                                               closed_at=self.close - 45),
                              self.observation(21, self.close - 10)])
        self.assertEqual(self.outcomes(record), {21: 'admitted'})
        self.assertEqual(record['received'][0]['received_at'], self.close - 60)

    # mutation: let a reopen after the close undo a pre-close withdrawal.
    def test_reopen_after_close_does_not_undo_a_withdrawal(self):
        """Reopening after close leaves a pre-close withdrawal frozen."""
        self.stage_round()
        self.stage_entry(21)
        record = self.freeze([self.observation(21, self.close - 60),
                              self.observation(21, self.close - 40, state='closed',
                                               closed_at=self.close - 45),
                              self.observation(21, self.close + 10)])
        self.assertEqual(self.outcomes(record), {21: 'withdrawn'})

    # mutation: treat a merged pull request as a voluntary withdrawal.
    def test_a_merge_is_not_a_withdrawal(self):
        """Only closing unmerged withdraws an otherwise eligible revision."""
        self.stage_round()
        self.stage_entry(21)
        record = self.freeze([self.observation(21, self.close - 60),
                              self.observation(21, self.close - 10, state='merged',
                                               closed_at=self.close - 20)])
        self.assertEqual(self.outcomes(record), {21: 'admitted'})

    # mutation: trust review approval without hashing the fetched program bytes.
    def test_freeze_compares_review_digest_with_fetched_bytes(self):
        """A digest mismatch is recorded as changed_after_review and never admitted."""
        self.stage_round()
        rev = self.stage_entry(1)
        self.publish_file('entries/radio-m072/detect.py', b'# Different invented bytes\n', rev)
        record = self.freeze([self.observation(1, self.close - 10)])
        self.assertEqual(self.outcomes(record), {1: 'changed_after_review'})
        self.assertEqual(record['admitted_count'], 0)

    # mutation: admit revisions with no review or a refused review.
    def test_freeze_records_refused_and_unreviewed_outcomes(self):
        """Only an approved review can admit a revision and all candidates get outcomes."""
        self.stage_round()
        self.stage_entry(1, approved=False)
        self.stage_entry(2, reviewed=False)
        self.stage_entry(3, project_entry=True)
        record = self.freeze([self.observation(pr, self.close - pr) for pr in (1, 2, 3)])
        self.assertEqual(self.outcomes(record), {1: 'refused', 2: 'not_reviewed', 3: 'admitted'})
        self.assertTrue(next(row for row in record['received'] if row['pr'] == 3)['project_entry'])
        self.assertEqual(record['admitted_count'], 1)

    # mutation: admit a previously admitted commit when it is observed again.
    def test_commit_admitted_in_an_earlier_round_is_not_admitted_again(self):
        """A revision admitted earlier needs a new commit to enter another round."""
        old = self.stage_round('scored', close='2026-11-29T23:59:00Z')
        self.stage_round(number=2)
        rev = self.stage_entry(1, old['received'][0]['revision'])
        record = self.freeze([self.observation(1, self.close - WEEK - 1, rev),
                              self.observation(1, self.close - 10, rev)], number=2)
        self.assertEqual(record['received'], [])

    # mutation: stamp a restored head with the time of its latest observation.
    def test_restored_head_needs_a_new_commit(self):
        """Restoring an old commit does not give it a new receipt in a later round."""
        self.stage_round('empty', close='2026-11-29T23:59:00Z')
        self.stage_round(number=2)
        a = self.stage_entry(1, revision(101), b'# Invented A\n')
        b = self.stage_entry(1, revision(102), b'# Invented B\n')
        record = self.freeze([self.observation(1, self.close - WEEK - 10, a),
                              self.observation(1, self.close - 20, b),
                              self.observation(1, self.close - 10, a)], number=2)
        self.assertEqual(record['received'], [])

    # mutation: deduplicate by commit rather than program bytes.
    def test_another_authors_byte_copy_is_duplicate(self):
        """A later author's different commit containing identical bytes is refused."""
        self.stage_round()
        program = b'# Invented shared program\n'
        self.stage_entry(30, data=program)
        self.stage_entry(41, data=program)
        record = self.freeze([self.observation(41, self.close - 10),
                              self.observation(30, self.close - 20)])
        self.assertEqual(self.outcomes(record), {30: 'admitted', 41: 'duplicate'})

    # mutation: select byte ownership by input order when receipts tie.
    def test_duplicate_ownership_with_equal_receipts_uses_lower_pr(self):
        """Equal receipt times give ownership to the lower pull request number."""
        self.stage_round()
        for pr in (41, 30):
            self.stage_entry(pr, data=b'# Invented shared program\n')
        record = self.freeze([self.observation(41, self.close - 10),
                              self.observation(30, self.close - 10)])
        self.assertEqual(self.outcomes(record), {30: 'admitted', 41: 'duplicate'})

    # mutation: assign byte ownership to the latest author observed with the bytes.
    def test_first_admitted_author_can_reenter_after_another_authors_copy(self):
        """The first admitted author keeps byte ownership after a later copy."""
        program = b'# Invented owner program\n'
        old = self.stage_round('scored', close='2026-11-29T23:59:00Z')
        old['results'][0]['official']['entry_sha256'] = digest(program)
        old['received'][0]['author_id'] = 80030
        old['standings']['champion']['entry_sha256'] = digest(program)
        self.save_round(old)
        entry = load('entries/1.json')
        entry['revisions'][0]['entry_sha256'] = digest(program)
        put(self.records / 'entries/1.json', entry)
        self.stage_round(number=2)
        self.stage_entry(41, data=program, author=80041)
        self.stage_entry(30, data=program, author=80030)
        record = self.freeze([self.observation(41, self.close - 20),
                              self.observation(30, self.close - 10)], number=2)
        self.assertEqual(self.outcomes(record), {41: 'duplicate', 30: 'admitted'})

    # mutation: reject any repeated digest even when its author owns the bytes.
    def test_same_author_can_reenter_unchanged_bytes_with_a_new_commit(self):
        """An author's new commit of their own program is not a duplicate."""
        program = b'# Invented owner program\n'
        old = self.stage_round('scored', close='2026-11-29T23:59:00Z')
        old['results'][0]['official']['entry_sha256'] = digest(program)
        old['standings']['champion']['entry_sha256'] = digest(program)
        self.save_round(old)
        entry = load('entries/1.json')
        entry['revisions'][0]['entry_sha256'] = digest(program)
        put(self.records / 'entries/1.json', entry)
        self.stage_round(number=2)
        self.stage_entry(1, revision(101), data=program, author=80001)
        record = self.freeze([self.observation(1, self.close - 10)], number=2)
        self.assertEqual(self.outcomes(record), {1: 'admitted'})

    # mutation: introduce a sign-off check despite mismatch item seven.
    def test_unsigned_commit_is_admitted_without_a_signoff_gate(self):
        """The scoped build admits approved bytes without producing no_signoff."""
        self.stage_round()
        self.stage_entry(1)
        record = self.freeze([self.observation(1, self.close - 10)])
        self.assertEqual(self.outcomes(record), {1: 'admitted'})
        self.assertNotIn('no_signoff', self.outcomes(record).values())

    # mutation: leave a round preparing when no entries were received.
    def test_no_received_entries_produces_an_empty_round(self):
        """A round with no received entries is empty and draws no set."""
        self.stage_round()
        record = self.freeze([])
        self.assertEqual(record['phase'], 'empty')
        self.assertEqual(record['received'], [])
        self.assertEqual(record['admitted_count'], 0)
        self.assertEqual(record['results'], [])
        self.assertIsNone(record['incumbent_result'])
        self.assertIsNone(record['kit_result'])
        self.assertFalse(list(self.repo.rglob('set.json')))

    # mutation: count refused or withdrawn revisions as admitted.
    def test_no_qualified_entries_produces_an_empty_round(self):
        """An empty round preserves the outcomes of received but unqualified entries."""
        self.stage_round()
        self.stage_entry(1, approved=False)
        self.stage_entry(2)
        record = self.freeze([self.observation(1, self.close - 40),
                              self.observation(2, self.close - 40),
                              self.observation(2, self.close - 10, state='closed',
                                               closed_at=self.close - 20)])
        self.assertEqual(record['phase'], 'empty')
        self.assertEqual(self.outcomes(record), {1: 'refused', 2: 'withdrawn'})
        self.assertEqual(record['admitted_count'], 0)
        self.assertFalse(list(self.repo.rglob('set.json')))

    # mutation: freeze receipts exported for another project, round or window.
    def test_freeze_binds_exported_project_round_and_window(self):
        """The export must name this project, round and its exact half-open window."""
        self.stage_round('empty', close='2026-11-29T23:59:00Z')
        self.stage_round(number=2)
        for path, value in ((('project',), 'another-project'), (('round',), 1),
                            (('window', 'close'), self.close + 1),
                            (('window', 'start'), None),
                            (('window', 'start'), self.close - WEEK + 1)):
            receipt = self.receipts([], number=2)
            record = json.loads(receipt.read_bytes())
            assign(record, path, value)
            put(receipt, record)
            self.invoke('freeze', self.project, 2, receipt, success=False, network=True)

    # mutation: use the live PR author rather than the exported observation author.
    def test_freeze_uses_exported_author_identity(self):
        """Frozen authors come from the observation at receipt, without a live PR read."""
        self.stage_round()
        self.stage_entry(1)
        observation = self.observation(1, self.close - 10)
        self.pulls['1']['user']['id'] = 89999
        record = self.freeze([observation])
        self.assertEqual(record['received'][0]['author_id'], 80001)

    # mutation: copy a review without checking its digest against the PR head bytes.
    def test_review_checks_head_digest_and_keeps_practice_null(self):
        """Review copies row 31 metadata only after verifying the fetched head."""
        self.stage_round()
        rev = self.stage_entry(7, reviewed=False)
        review = {'entry_sha256': digest(b'# Invented program 7\n'),
                  'verdict': 'approved', 'reason_code': 'none',
                  'model': 'invented-reviewer', 'model_version': 'fixture-1',
                  'checklist': '0' * 64}
        path = self.root / 'review.json'
        put(path, dict(review, entry_sha256='f' * 64))
        self.invoke('review', self.project, 7, path, success=False, network=True)
        put(path, review)
        self.invoke('review', self.project, 7, path, network=True)
        entry = json.loads((self.records / 'entries/7.json').read_bytes())
        self.assertFalse(entry['project_entry'])
        self.assertEqual(entry['revisions'], [{
            'revision': rev, 'entry_sha256': review['entry_sha256'],
            'review': {'verdict': 'approved', 'reason': 'none',
                       'model': review['model'], 'model_version': review['model_version']},
            'practice': None}])

    # mutation: ignore project accounts, refused reason_code or --start-practice.
    def test_review_marks_project_accounts_and_starts_only_approved_practice(self):
        """Explicit practice starts as running; refused review keeps null practice."""
        self.stage_round()
        self.stage_entry(3, reviewed=False)
        path = self.root / 'review.json'
        review = {'entry_sha256': digest(b'# Invented program 3\n'),
                  'verdict': 'approved', 'reason_code': 'none',
                  'model': 'invented-reviewer', 'model_version': 'fixture-1',
                  'checklist': '0' * 64}
        put(path, review)
        self.invoke('review', self.project, 3, path, '--start-practice', network=True)
        entry_path = self.records / 'entries/3.json'
        record = json.loads(entry_path.read_bytes())
        self.assertTrue(record['project_entry'])
        self.assertEqual(record['revisions'][0]['practice'],
                         {'status': 'running', 'score': None, 'reason': None})
        review.update(verdict='refused', reason_code='network')
        put(path, review)
        self.invoke('review', self.project, 3, path, '--start-practice',
                    success=False, network=True)
        self.invoke('review', self.project, 3, path, network=True)
        row = json.loads(entry_path.read_bytes())['revisions'][0]
        self.assertEqual(row['review']['reason'], 'network')
        self.assertEqual(row['review']['verdict'], 'refused')
        self.assertIsNone(row['practice'])

    # mutation: replace all revisions, or bypass public.write and the signed proposal.
    def test_review_records_practice_for_one_revision_only(self):
        """A practice projection updates only the approved head's practice fields."""
        self.stage_round()
        self.stage_entry(7, rev=revision(70), data=b'# Earlier program\n')
        self.stage_entry(7)
        path = self.records / 'entries/7.json'
        expected = json.loads(path.read_bytes())
        review, result = self.practice_files()
        projection = json.loads(result.read_bytes())
        expected['revisions'][1]['practice'] = {
            key: projection[key] for key in ('status', 'score', 'reason')}
        self.invoke('review', self.project, 7, review, '--practice-result', result, network=True)
        self.assertEqual(json.loads(path.read_bytes()), expected)
        self.assertIn(path.resolve(), self.written_paths)
        calls = [json.loads(line) for line in self.gh_log.read_text().splitlines()]
        payloads = [call[1] for call in calls if call[0] == 'input']
        committed = next(p for p in payloads if 'message' in p)
        self.assertIn('Signed-off-by: Invented Operator <70001+fredestante@users.noreply.github.com>',
                      committed['message'])
        self.assertEqual(committed['parents'], [self.head])
        tree = next(p for p in payloads if 'base_tree' in p)
        self.assertEqual([item['path'] for item in tree['tree']],
                         ['rounds/radio-fixture/entries/7.json'])
        self.assertTrue(next(p for p in payloads if 'ref' in p)['ref'].startswith('refs/heads/feat/'))
        self.assertTrue(any(call[:2] == ['pr', 'create'] for call in calls))
        self.assertFalse(any(call[:2] == ['pr', 'merge'] for call in calls))
        self.assertEqual(self.git_calls, [])

    # mutation: trust a projection for another revision of the same pull request.
    def test_review_refuses_practice_for_another_revision(self):
        """The projection's byte hash must match the reviewed head and stored row."""
        self.stage_round()
        self.stage_entry(7, rev=revision(70), data=b'# Earlier program\n')
        self.stage_entry(7)
        review, result = self.practice_files()
        projection = json.loads(result.read_bytes())
        projection['entry_sha256'] = digest(b'# Earlier program\n')
        put(result, projection)
        output = self.invoke('review', self.project, 7, review, '--practice-result', result,
                             success=False, network=True)
        self.assertEqual(output, 'refused: entry_identity\n')
        self.assertEqual(self.writes, [])

    # mutation: let a supplied approval create or override the stored review.
    def test_review_practice_requires_a_recorded_approved_revision(self):
        """Missing entries, missing revisions and refused reviews cannot gain practice."""
        self.stage_round()
        for pr, options in ((7, {'reviewed': False}), (8, {'rev': revision(80)}),
                            (9, {'approved': False})):
            with self.subTest(pr=pr):
                self.stage_entry(pr, **options)
                if pr == 8:
                    self.stage_entry(pr, reviewed=False)
                review, result = self.practice_files(pr)
                output = self.invoke('review', self.project, pr, review, '--practice-result', result,
                                     success=False, network=True)
                self.assertEqual(output, 'refused: not_approved\n')
        self.assertEqual(self.writes, [])

    # mutation: copy status/score/reason without validating the closed projection and kit.
    def test_review_practice_validates_projection_and_kit(self):
        """Private fields, invalid states, wrong kits and absent bindings are refused."""
        self.stage_round()
        self.stage_entry(7)
        review, result = self.practice_files()
        valid = json.loads(result.read_bytes())
        for field, value, code in (('run_at', '2026-12-01T00:00:00Z', 'fields'),
                                   ('status', 'invented', 'status'),
                                   ('bins', {'invented': '1/1'}, 'bins'),
                                   ('kit', 'another-kit', 'kit_identity'),
                                   ('kit_sha256', 'f' * 64, 'kit_identity')):
            with self.subTest(field=field):
                put(result, dict(valid, **{field: value}))
                output = self.invoke('review', self.project, 7, review, '--practice-result', result,
                                     success=False, network=True)
                self.assertEqual(output, f'refused: {code}\n')
        projection = failed()
        projection['entry_sha256'] = None
        put(result, projection)
        output = self.invoke('review', self.project, 7, review, '--practice-result', result,
                             success=False, network=True)
        self.assertEqual(output, 'refused: entry_identity\n')
        self.assertEqual(self.writes, [])

    # mutation: discard or reinterpret entry_bytes when recording a projected failure.
    def test_review_records_projected_entry_too_large_as_limit(self):
        """The offline entry_too_large projection reaches the entry as limit/entry_bytes."""
        self.stage_round()
        self.stage_entry(7)
        review, result = self.practice_files()
        private = private_failure('refused', {'code': 'entry_too_large', 'unit': None, 'path': None})
        private['entry_sha256'] = json.loads(review.read_bytes())['entry_sha256']
        source = self.root / 'result.v1.json'
        put(source, private)
        self.invoke('project', source, result)
        self.invoke('review', self.project, 7, review, '--practice-result', result, network=True)
        entry = json.loads((self.records / 'entries/7.json').read_bytes())
        self.assertEqual(entry['revisions'][0]['practice'],
                         {'status': 'limit', 'score': None, 'reason': 'entry_bytes'})

    # mutation: accept a result and a practice start in the same invocation.
    def test_review_practice_result_and_start_are_mutually_exclusive(self):
        """Conflicting practice options fail before any public write or GitHub request."""
        output = self.invoke('review', self.project, 7, self.root / 'review.json',
                             '--start-practice', '--practice-result', self.root / 'projection.json',
                             success=False)
        self.assertIn('not allowed with argument', output)
        self.assertEqual(self.writes, [])
        self.assertEqual(self.command_calls, [])

    # mutation: resume every paused round into scoring.
    def test_pause_resumes_the_phase_it_left_and_preserves_the_freeze(self):
        """Pause and resume return to the same preparation or scoring state."""
        for phase in ('preparing', 'scoring'):
            with self.subTest(phase=phase):
                before = self.stage_round(phase)
                self.invoke('phase', self.project, 1, 'paused', network=True)
                paused = self.read_round()
                self.assertEqual(paused['phase'], 'paused')
                self.invoke('phase', self.project, 1, 'resume', network=True)
                self.assertEqual(self.read_round(), before)
                for field in before.keys() - {'phase'}:
                    self.assertEqual(paused[field], before[field])

    # mutation: permit phase scoring directly from open.
    def test_phase_scoring_requires_preparing(self):
        """The scoring phase starts only from a frozen preparing round."""
        self.stage_round()
        self.invoke('phase', self.project, 1, 'scoring', success=False, network=True)
        before = self.stage_round('preparing')
        self.invoke('phase', self.project, 1, 'scoring', network=True)
        after = self.read_round()
        before['phase'] = 'scoring'
        self.assertEqual(after, before)

    # mutation: use phase scoring as an alternative resume command from paused.
    def test_paused_preparing_cannot_skip_to_scoring(self):
        """A paused preparation must resume before it can enter scoring."""
        self.stage_round('preparing')
        self.invoke('phase', self.project, 1, 'paused', network=True)
        self.invoke('phase', self.project, 1, 'scoring', success=False, network=True)
        self.invoke('phase', self.project, 1, 'resume', network=True)
        self.assertEqual(self.read_round()['phase'], 'preparing')

    # mutation: publish pending or disagreeing replays as new standings.
    def test_publish_requires_agreed_replays(self):
        """Every published result must have an agreed replay."""
        scored = load('rounds/scored.json')
        for replay in ('pending', 'did_not_agree'):
            with self.subTest(replay=replay):
                self.stage_round('scoring')
                projections = self.projections(scored, replay=replay)
                self.invoke('publish', self.project, 1, projections, success=False, network=True)

    # mutation: let project write "agreed" without a replay outcome bound to this exact record.
    def test_project_records_the_bound_replay_and_publish_accepts_it(self):
        """The scoring machine's projections carry the replay outcome, and publish takes them."""
        scored = load('rounds/scored.json')
        self.stage_round('scoring')
        directory = self.root / 'from-project'
        directory.mkdir()
        sources = {str(row['pr']): row['official'] for row in scored['results']}
        sources['incumbent'] = scored['incumbent_result']
        for name, result in sources.items():
            private = copy.deepcopy(result)
            private.pop('replay')
            private.update(schema='result.v1', candidates_sha256='f' * 64, run_at='2026-12-01T00:00:00Z')
            private['review']['record_sha256'] = 'e' * 64
            private['bootstrap'].update(champion='d' * 64, resamples=10000, seed=731)
            source, outcome = self.root / f'private-{name}.json', self.root / f'replay-{name}.json'
            put(source, private)
            put(outcome, {'record_sha256': digest(source.read_bytes()), 'replay': 'agreed'})
            self.invoke('project', source, directory / f'{name}.json', '--replay', outcome)
        self.invoke('publish', self.project, 1, directory, network=True)
        self.assertEqual(self.round_path().read_bytes(), canonical(scored))
        unbound = self.root / 'unbound.json'
        put(unbound, {'record_sha256': 'f' * 64, 'replay': 'agreed'})
        self.invoke('project', source, self.root / 'refused.json', '--replay', unbound, success=False)
        self.invoke('project', source, self.root / 'pending.json')
        self.assertEqual(json.loads((self.root / 'pending.json').read_bytes())['replay'], 'pending')

    # mutation: write projections without the common standings computation.
    def test_publish_writes_the_exact_site_record(self):
        """Agreed projections publish the site's canonical scored round shape."""
        scored = load('rounds/scored.json')
        self.stage_round('scoring')
        self.invoke('publish', self.project, 1, self.projections(scored), network=True)
        self.assertEqual(self.round_path().read_bytes(), canonical(scored))

    # mutation: accept raw result.v1 records as publication inputs.
    def test_publish_refuses_private_result_input(self):
        """A private result cannot be passed to publish as if it were a projection."""
        self.stage_round('scoring')
        directory = self.projections(load('rounds/scored.json'))
        path = directory / '1.json'
        record = json.loads(path.read_bytes())
        record['candidates_sha256'] = 'f' * 64
        record['bootstrap']['seed'] = 731
        put(path, record)
        self.invoke('publish', self.project, 1, directory, success=False, network=True)

    # mutation: permit a different set fingerprint or program digest at publication.
    def test_publish_binds_admissions_digests_kit_scorer_and_set(self):
        """Publication refuses projections which disagree with their frozen identity."""
        for field, value in (('entry_sha256', 'f' * 64), ('kit_sha256', 'f' * 64),
                             ('scorer_commit', 'f' * 40), ('set_sha256', 'f' * 64)):
            with self.subTest(field=field):
                self.stage_round('scoring')
                for pr in (1, 2, 3):
                    put(self.records / f'entries/{pr}.json', load(f'entries/{pr}.json'))
                directory = self.projections(load('rounds/scored.json'))
                path = directory / '1.json'
                result = json.loads(path.read_bytes())
                result[field] = value
                put(path, result)
                self.invoke('publish', self.project, 1, directory, success=False, network=True)

    # mutation: rewrite frozen fields while applying a correction.
    def test_correction_changes_only_results_and_adds_the_replaced_commit(self):
        """A correction changes public results and history while keeping frozen evidence."""
        old = self.stage_round('scored')
        corrected = copy.deepcopy(old)
        corrected['results'][0]['official']['measured']['wall_s_max'] = 0.6
        self.invoke('correct', self.project, 1, self.projections(corrected), '--accepted', self.head, network=True)
        actual = self.read_round()
        corrected['earlier'] = [*old['earlier'], self.head]
        self.assertEqual(actual, corrected)
        allowed = {'results', 'incumbent_result', 'kit_result', 'standings', 'earlier'}
        for field in old.keys() - allowed:
            self.assertEqual(actual[field], old[field])
        self.assertEqual(actual['earlier'][-1], self.head)

    # mutation: build the correction from the local round file (a refused B) instead of the accepted commit's.
    def test_correction_after_a_refused_one_builds_on_the_accepted_round(self):
        """Accepted A, refused B, then C: C corrects A's record and earlier ends with A's commit."""
        accepted, accepted_commit = self.stage_round('scored'), self.head
        refused = copy.deepcopy(accepted)
        refused['results'][0]['official']['measured']['wall_s_max'] = 0.9
        refused['earlier'] = [*accepted['earlier'], accepted_commit]
        self.head = '7' * 40
        self.commits[self.head] = {'parents': [accepted_commit, 'e' * 40]}
        self.save_round(refused)
        corrected = copy.deepcopy(accepted)
        corrected['results'][0]['official']['measured']['wall_s_max'] = 0.6
        self.invoke('correct', self.project, 1, self.projections(corrected),
                    '--accepted', accepted_commit, network=True)
        corrected['earlier'] = [*accepted['earlier'], accepted_commit]
        self.assertEqual(self.read_round(), corrected)
        # A commit off main's first-parent line is never taken as the accepted publication.
        self.save_round(accepted)
        self.publish_file(self.round_path().relative_to(self.repo).as_posix(), canonical(accepted), 'e' * 40)
        self.invoke('correct', self.project, 1, self.projections(corrected),
                    '--accepted', 'e' * 40, success=False, network=True)

    # mutation: let a correction replace all results with a different common set.
    def test_correction_cannot_replace_the_set_kit_or_scorer(self):
        """Even consistent replacement projections cannot change frozen identities."""
        for field, value in (('set_sha256', 'f' * 64), ('kit_sha256', 'f' * 64),
                             ('kit', 'invented-other-kit'), ('scorer_commit', 'f' * 40)):
            with self.subTest(field=field):
                old = self.stage_round('scored')
                changed = copy.deepcopy(old)
                for row in changed['results']:
                    row['official'][field] = value
                changed['incumbent_result'][field] = value
                self.invoke('correct', self.project, 1, self.projections(changed), '--accepted', self.head,
                            success=False, network=True)

    # mutation: erase earlier publication commits on each correction.
    def test_correction_preserves_existing_publication_history(self):
        """A later correction appends the replaced commit to existing history."""
        old = self.stage_round('corrected')
        changed = copy.deepcopy(old)
        changed['results'][0]['official']['measured']['wall_s_max'] = 0.7
        self.invoke('correct', self.project, 1, self.projections(changed), '--accepted', self.head, network=True)
        self.assertEqual(self.read_round()['earlier'], [*old['earlier'], self.head])

    # mutation: reject corrections to incumbent_result or the separate kit_result.
    def test_correction_can_update_both_comparison_results(self):
        """Corrections can update each comparator without changing its pinned identity."""
        previous = self.stage_round('scored', close='2026-11-29T23:59:00Z')
        old = self.stage_round('scored', number=2)
        old['kit_result'] = copy.deepcopy(old['incumbent_result'])
        old['incumbent'] = copy.deepcopy(previous['standings']['champion'])
        old['incumbent_result']['entry_sha256'] = old['incumbent']['entry_sha256']
        self.save_round(old)
        changed = copy.deepcopy(old)
        changed['incumbent_result']['measured']['wall_s_max'] = 0.7
        changed['kit_result']['measured']['wall_s_max'] = 0.8
        self.invoke('correct', self.project, 2, self.projections(changed), '--accepted', self.head, network=True)
        actual = self.read_round(2)
        self.assertEqual(actual['incumbent_result'], changed['incumbent_result'])
        self.assertEqual(actual['kit_result'], changed['kit_result'])
        self.assertEqual(actual['incumbent'], old['incumbent'])

    # mutation: update an already open round's incumbent after a correction.
    def test_corrected_champion_affects_only_the_next_round_opened(self):
        """A corrected champion leaves existing pins intact and governs the next opening."""
        old = self.stage_round('scored')
        opened = self.stage_round(number=2, close='2026-12-13T23:59:00Z',
                                  incumbent=old['standings']['champion'])
        pinned_bytes = self.round_path(2).read_bytes()
        changed = copy.deepcopy(old)
        changed['results'][0]['official']['bootstrap'] = {'conclusion': 'retains', 'interval': [-1, 1]}
        changed['results'][1]['official']['bootstrap'] = {'conclusion': 'replaces', 'interval': [1, 3]}
        changed['results'][1]['official']['score'] = 4
        changed['results'][1]['official'].update(recovered=4, candidates=0,
                                               bins=copy.deepcopy(official()['bins']))
        self.invoke('correct', self.project, 1, self.projections(changed), '--accepted', self.head, network=True)
        champion = self.read_round()['standings']['champion']
        self.assertEqual(champion['pr'], 2)
        self.assertEqual(self.round_path(2).read_bytes(), pinned_bytes)
        opened.update(phase='empty')
        self.save_round(opened)
        self.invoke('open', self.project, network=True)
        self.assertEqual(self.read_round(3)['incumbent'], champion)

    # mutation: correct a round whose official scoring has not been published.
    def test_correction_requires_a_published_round_and_agreed_replay(self):
        """Corrections apply only to scored rounds with agreed replacement projections."""
        projections = self.projections(load('rounds/scored.json'))
        self.stage_round('scoring')
        self.invoke('correct', self.project, 1, projections, '--accepted', self.head, success=False, network=True)
        self.stage_round('scored')
        projections = self.projections(load('rounds/scored.json'), replay='did_not_agree')
        self.invoke('correct', self.project, 1, projections, '--accepted', self.head, success=False, network=True)

    # mutation: let project contact GitHub or serialise a private provenance field.
    def test_project_cli_runs_offline_and_writes_only_the_public_subset(self):
        """The scoring-machine projection command makes a canonical offline export."""
        result = official()
        result.pop('replay')
        result.update(schema='result.v1', candidates_sha256='f' * 64,
                      run_at='2026-12-01T00:00:00Z')
        result['review']['record_sha256'] = 'e' * 64
        result['bootstrap'].update(champion='d' * 64, resamples=10000, seed=731)
        public = importlib.import_module('tools.public')
        with self.assertRaises(public.RecordError):
            public.check_official(result, self.kit)
        source, destination = self.root / 'result.v1.json', self.root / 'official.json'
        put(source, result)
        # Replay transport is not specified by the two positional CLI arguments;
        # a freshly projected result must at least carry a valid replay state.
        self.invoke('project', source, destination)
        exported = json.loads(destination.read_bytes())
        expected = official()
        expected['replay'] = exported['replay']
        self.assertIn(exported['replay'], ('agreed', 'pending', 'did_not_agree'))
        self.assertEqual(exported, expected)
        self.assertEqual(destination.read_bytes(), canonical(exported))
        self.assertIn(destination.resolve(), self.written_paths)
        self.assertFalse(self.gh_log.exists())

    # mutation: write the projection unchecked when the local kit is missing or differs.
    def test_project_cli_requires_the_pinned_kit_locally(self):
        """The projection checks its bins against the kit the result names, never skips it."""
        result = official()
        result.pop('replay')
        result.update(schema='result.v1', candidates_sha256='f' * 64,
                      run_at='2026-12-01T00:00:00Z')
        result['review']['record_sha256'] = 'e' * 64
        result['bootstrap'].update(champion='d' * 64, resamples=10000, seed=731)
        for name, changes in (('missing kit', {'kit': 'radio-absent'}),
                              ('other manifest', {'kit_sha256': 'a' * 64})):
            with self.subTest(name):
                source, destination = self.root / 'result.v1.json', self.root / 'official.json'
                put(source, {**result, **changes})
                output = self.invoke('project', source, destination, success=False)
                self.assertIn('kit_identity', output)
                self.assertFalse(destination.exists())

    # mutation: parse the local kit.json without checking it against the MANIFEST's entry.
    def test_project_cli_refuses_settings_that_differ_from_the_manifest(self):
        """An unchanged MANIFEST does not vouch for an altered local kit.json."""
        result = official()
        result.pop('replay')
        result.update(schema='result.v1', candidates_sha256='f' * 64,
                      run_at='2026-12-01T00:00:00Z')
        result['review']['record_sha256'] = 'e' * 64
        result['bootstrap'].update(champion='d' * 64, resamples=10000, seed=731)
        settings = self.repo / 'kits/radio-m072/kit.json'
        settings.write_bytes(settings.read_bytes() + b' ')
        source, destination = self.root / 'result.v1.json', self.root / 'official.json'
        put(source, result)
        output = self.invoke('project', source, destination, success=False)
        self.assertIn('kit_identity', output)
        self.assertFalse(destination.exists())

    # mutation: read MANIFEST a second time to find its kit.json line.
    def test_project_cli_takes_the_settings_line_from_the_checked_manifest_bytes(self):
        """A MANIFEST swapped after its fingerprint check does not vouch for altered settings."""
        result = official()
        result.pop('replay')
        result.update(schema='result.v1', candidates_sha256='f' * 64,
                      run_at='2026-12-01T00:00:00Z')
        result['review']['record_sha256'] = 'e' * 64
        result['bootstrap'].update(champion='d' * 64, resamples=10000, seed=731)
        settings = self.repo / 'kits/radio-m072/kit.json'
        listed = digest(settings.read_bytes())
        settings.write_bytes(settings.read_bytes() + b' ')
        altered = digest(settings.read_bytes())
        real_read_text = Path.read_text

        def swapped(path, *args, **kwargs):
            text = real_read_text(path, *args, **kwargs)
            return text.replace(listed, altered) if path.name == 'MANIFEST' else text

        source, destination = self.root / 'result.v1.json', self.root / 'official.json'
        put(source, result)
        with mock.patch.object(Path, 'read_text', swapped):
            output = self.invoke('project', source, destination, success=False)
        self.assertIn('kit_identity', output)
        self.assertFalse(destination.exists())

    # mutation: pass entry_too_large straight through the projection command.
    def test_project_cli_maps_oversized_entries_offline(self):
        """The CLI exports an oversized entry as the public entry byte limit."""
        result = private_failure('refused', {'code': 'entry_too_large', 'unit': None, 'path': None})
        source, destination = self.root / 'result.v1.json', self.root / 'official.json'
        put(source, result)
        self.invoke('project', source, destination)
        exported = json.loads(destination.read_bytes())
        self.assertEqual((exported['status'], exported['reason']), ('limit', 'entry_bytes'))
        self.assertIn(destination.resolve(), self.written_paths)
        self.assertFalse(self.gh_log.exists())

    # mutation: initialise the GitHub client before handling scoring command help.
    def test_scoring_machine_command_help_is_offline(self):
        """Practice, project and realrun expose help without contacting GitHub."""
        for command in ('practice', 'project', 'realrun'):
            with self.subTest(command=command):
                self.invoke(command, '--help')
        self.assertFalse(self.gh_log.exists())

    # mutation: add a counts field by copying a private realrun input unchecked.
    def test_batch_refuses_any_input_with_private_candidates(self):
        """Batch accepts no per-unit candidates disguised as a counts summary."""
        summary = self.counts_summary()
        summary['per_unit'] = {'u99': [{'t_ms': [1, 2, 3, 4], 'score': 1}]}
        path = self.root / 'summary.json'
        put(path, summary)
        self.invoke('batch', self.project, path, success=False, network=True)

    # mutation: publish sent candidates before a checking intake exists.
    def test_batch_writes_counts_only_with_no_candidates_sent(self):
        """An authorised counts summary becomes a canonical waiting delivery record."""
        path = self.root / 'summary.json'
        put(path, self.counts_summary())
        self.invoke('batch', self.project, path, network=True)
        public_path = self.records / 'checking/batch-001.json'
        self.assertEqual(public_path.read_bytes(), (FIXTURE / 'checking/batch-001.json').read_bytes())


class ScoringCommands(unittest.TestCase):
    """Offline packaging uses the launcher's actual importable gates."""

    # mutation: write an agreed outcome for a differing replay, bind it to nothing,
    # or leave an earlier agreement in place when a later attempt differs.
    def test_replay_score_writes_an_outcome_bound_to_the_record_only_when_equal(self):
        """replay.py score --out records "agreed" with the record's digest, and nothing otherwise."""
        replay = importlib.import_module('scorer.replay')
        with tempfile.TemporaryDirectory() as tmp:
            record, out = Path(tmp) / 'record.json', Path(tmp) / 'replay.json'
            record.write_bytes(b'{"invented": 1}\n')
            for different, written in (('score', False), (None, True), ('score', False)):
                argv = ['replay.py', 'score', str(record), tmp, tmp, '--out', str(out)]
                with mock.patch.object(replay, 'score', return_value=different), \
                        mock.patch.object(sys, 'argv', argv), mock.patch('sys.stdout', io.StringIO()):
                    replay.main()
                self.assertEqual(out.exists(), written)
                if written:
                    self.assertEqual(json.loads(out.read_bytes()),
                                     {'record_sha256': digest(record.read_bytes()), 'replay': 'agreed'})


    # mutation: remove --out before checking that it is not the record itself.
    def test_replay_score_refuses_an_out_that_is_the_record(self):
        """replay.py score never deletes or overwrites the record it is asked to replay."""
        replay = importlib.import_module('scorer.replay')
        with tempfile.TemporaryDirectory() as tmp:
            record = Path(tmp) / 'record.json'
            record.write_bytes(b'{"invented": 1}\n')
            alias = Path(tmp) / '.' / 'record.json'
            argv = ['replay.py', 'score', str(record), tmp, tmp, '--out', str(alias)]
            with mock.patch.object(replay, 'score', return_value=None), \
                    mock.patch.object(sys, 'argv', argv), mock.patch('sys.stdout', io.StringIO()):
                self.assertEqual(replay.main(), 1)
            self.assertEqual(record.read_bytes(), b'{"invented": 1}\n')

    # mutation: write invented freeze/set fields that sealed/run.py cannot read.
    def test_practice_and_realrun_write_accepted_gate_files(self):
        """Both commands bind every packed byte, review, kit, image and scorer."""
        from sealed import run
        from tools import public, rounds
        with tempfile.TemporaryDirectory(dir=ROOT / 'tests', prefix='.rounds-') as tmp:
            root = Path(tmp)
            kitdir = root / 'kit'
            shutil.copytree(ROOT / 'kits/solar-m061', kitdir,
                            ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
            from scorer import prepare
            settings = json.loads((kitdir / 'kit.json').read_bytes())
            settings['source'] = load('kits/radio-m072/kit.json')['source']
            put(kitdir / 'kit.json', settings)
            prepare.write_manifest(kitdir)
            units = root / 'units/u01'
            units.mkdir(parents=True)
            (units / 'frame_000.jpg').write_bytes(b'invented frame bytes')
            put(units / 'times.json', [0])
            entry, review = root / 'detect.py', root / 'review.json'
            entry.write_bytes(b'# Invented program\n')
            put(review, {'entry_sha256': digest(entry.read_bytes()), 'verdict': 'approved',
                         'reason_code': 'none', 'model': 'invented-reviewer',
                         'model_version': 'fixture-1', 'checklist': '0' * 64})
            key = root / 'key.json'
            put(key, {'u01': {'frames': 1, 'planted': False, 'plants': [], 'overlay': []}})
            program = root / 'program.json'
            put(program, {'pr': 1, 'revision': revision(1),
                          'entry_sha256': digest(entry.read_bytes())})
            calls = []

            def execute(args, record):
                settings = json.loads((args.kit / 'kit.json').read_bytes())
                record['kit'] = settings['kit']
                record['limits'] = settings['limits']
                data, reason = run.review_gate(args, record, settings)
                self.assertIsNone(reason)
                self.assertEqual(data, entry.read_bytes())
                self.assertEqual(run.freeze_gate(args, record), [args.set / 'units/u01'])
                frozen = json.loads((args.set / 'freeze.json').read_bytes())
                manifest = json.loads((args.set / 'set.json').read_bytes())
                self.assertEqual(set(frozen), {'kit', 'kit_sha256', 'entries', 'trusted_image',
                                               'scorer_commit', 'time'})
                self.assertEqual(set(manifest), {'files', 'freeze_sha256'})
                before = (args.set / 'units/u01/frame_000.jpg').read_bytes()
                (args.set / 'units/u01/frame_000.jpg').write_bytes(b'changed')
                self.assertIsNone(run.freeze_gate(args, record))
                (args.set / 'units/u01/frame_000.jpg').write_bytes(before)
                args.results.mkdir()
                public.write(args.results / 'u01.json', [], 'candidates')
                record['image']['entry'] = 'sha256:' + '2' * 64
                record.update(status='ran', reason=None)
                calls.append(args)

            for command in ('practice', 'realrun'):
                runner, out = root / command, root / (command + '.json')
                arguments = [command, '--kit', str(kitdir), '--entry', str(entry),
                             '--review', str(review), '--units', str(root / 'units'),
                             '--set', str(runner), '--trusted-image', 'sha256:' + '1' * 64,
                             '--private-uuid', '0f5e8c2a-9d41-4b7e-a3c6-2d8f1e7b9a40',
                             '--run-id', command, '--out', str(out)]
                if command == 'practice':
                    arguments += ['--key', str(key)]
                else:
                    arguments += ['--batch', '1', '--program', str(program)]
                with mock.patch('scorer.prepare._current_commit', return_value='c' * 40), \
                        mock.patch.object(run, '_current_commit', return_value='c' * 40), \
                        mock.patch.object(run, 'execute', side_effect=execute), \
                        mock.patch('subprocess.Popen', side_effect=AssertionError('Offline only')), \
                        mock.patch.object(public, 'write', wraps=public.write) as writer:
                    self.assertEqual(rounds.main(arguments), 0)
                    paths = {Path(call.args[0]) for call in writer.call_args_list}
                    self.assertIn(runner / 'freeze.json', paths)
                    self.assertIn(runner / 'set.json', paths)
                self.assertFalse((runner / 'key.json').exists())
                self.assertEqual((runner / 'freeze.json').read_bytes(),
                                 canonical(json.loads((runner / 'freeze.json').read_bytes())))
                if command == 'realrun':
                    summary = json.loads(out.read_bytes())
                    self.assertEqual(set(summary), {'batch', 'program', 'source', 'candidates', 'run'})
                    self.assertEqual(summary['candidates'], 0)
            self.assertEqual(len(calls), 2)


if __name__ == '__main__':
    unittest.main()
