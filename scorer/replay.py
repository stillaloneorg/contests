"""Reproduce a private result offline in two steps; the entry never runs beside the drive."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import uuid

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ''):
    sys.path.insert(0, str(ROOT))
from scorer.prepare import KitError, PrepareError, _current_commit, kit_sha256
from sealed.run import private_gate


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def command(*args):
    return subprocess.run([str(arg) for arg in args], capture_output=True, text=True, check=True)


def image_id(value):
    value = value.strip()
    if re.fullmatch('[0-9a-f]{64}', value):
        value = 'sha256:' + value
    if not re.fullmatch('sha256:[0-9a-f]{64}', value):
        raise ValueError
    return value


def archive_ids(path):
    """Read OCI descriptors without extracting any archive path to the host."""
    with tarfile.open(path, 'r:*') as archive:
        def blob(digest):
            digest = image_id(digest)
            name = 'blobs/sha256/' + digest[7:]
            data = archive.extractfile(name).read()
            if 'sha256:' + hashlib.sha256(data).hexdigest() != digest:
                raise ValueError
            return json.loads(data)

        def configs(index):
            if 'config' in index:
                digest = image_id(index['config']['digest'])
                blob(digest)
                return {digest}
            ids = set()
            for descriptor in index['manifests']:
                ids.update(configs(blob(descriptor['digest'])))
            return ids

        return configs(json.loads(archive.extractfile('index.json').read()))


def load_image(path, expected):
    # Checking the archive itself prevents an already-present image masking a
    # wrong archive whose load happens to succeed.
    if archive_ids(path) != {image_id(expected)}:
        return False
    command('podman', 'load', '-i', path)
    actual = command('podman', 'image', 'inspect', '--format', '{{.Id}}', expected).stdout
    return image_id(actual) == expected


def first_difference(expected, actual, prefix=''):
    if isinstance(expected, dict) and isinstance(actual, dict):
        for key in expected:
            path = prefix + '.' + key if prefix else key
            if key not in actual:
                return path
            different = first_difference(expected[key], actual[key], path)
            if different:
                return different
        if set(actual) != set(expected):
            return prefix or 'schema'
        return None
    return None if expected == actual else prefix


def stage(record, drive, handoff):
    """As operator, drive mounted: copy the runner's inputs, never the key or originals."""
    entry, review = record.get('entry_sha256'), (record.get('review') or {}).get('record_sha256')
    if not all(isinstance(d, str) and re.fullmatch('[0-9a-f]{64}', d) for d in (entry, review)):
        return 'entry_sha256'
    if handoff.exists() and (not handoff.is_dir() or any(handoff.iterdir())):
        return 'handoff'
    handoff.mkdir(parents=True, exist_ok=True)
    # copytree keeps the packed files' constant times, as the run saw them.
    shutil.copytree(drive / 'units', handoff / 'units')
    for source, target in (('freeze.json', 'freeze.json'), ('set.json', 'set.json'),
                           ('entries/' + entry + '.py', 'entry.py'),
                           ('reviews/' + review + '.json', 'review.json'),
                           ('trusted.oci', 'trusted.oci'), ('entry.oci', 'entry.oci')):
        shutil.copy2(drive / source, handoff / target)
    return None


def clean_clone():
    return not command('git', '-C', ROOT, 'status', '--porcelain').stdout.strip()


def run(handoff, results, private_uuid):
    """As runner, drive unplugged: re-run the frozen entry on the staged copies."""
    # Before any image load: the drive must be unplugged and no container left.
    if not private_gate(private_uuid):
        return 'private_mounted'
    if not clean_clone():
        return 'worktree'
    # A stale record or candidates would be scored as if this run wrote them.
    if results.exists() and any(results.iterdir()):
        return 'results'
    frozen = json.loads((handoff / 'freeze.json').read_bytes())
    kit_name = frozen.get('kit')
    if not isinstance(kit_name, str) or not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_.-]*', kit_name):
        return 'kit'
    try:
        archived = archive_ids(handoff / 'entry.oci')
        loaded = (load_image(handoff / 'trusted.oci', frozen['trusted_image'])
                  and len(archived) == 1 and load_image(handoff / 'entry.oci', archived.pop()))
    except (OSError, ValueError, KeyError, TypeError, AttributeError,
            tarfile.TarError, subprocess.SubprocessError):
        loaded = False
    if not loaded:
        return 'image'
    subprocess.run([
        sys.executable, str(ROOT / 'sealed/run.py'), '--entry', str(handoff / 'entry.py'),
        '--review', str(handoff / 'review.json'), '--set', str(handoff),
        '--kit', str(ROOT / 'kits' / kit_name), '--private-uuid', private_uuid,
        '--run-id', 'replay-' + uuid.uuid4().hex, '--trusted-image', frozen['trusted_image'],
        '--results', str(results), '--out', str(results / 'record.json')],
        capture_output=True, text=True)
    if not (results / 'record.json').is_file():
        return 'status'
    ran = json.loads((results / 'record.json').read_bytes())
    # An original refused record has no entry image, so a refusal never reproduces one.
    if ran.get('status') == 'refused':
        return (ran.get('reason') or {}).get('code') or 'status'
    return None


def score(record, drive, results):
    """As operator, drive mounted: check the drive, score the stored run and compare."""
    if not clean_clone():
        return 'worktree'
    if _current_commit() != record.get('scorer_commit'):
        return 'scorer_commit'
    kit_name = record.get('kit')
    if not isinstance(kit_name, str) or not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_.-]*', kit_name):
        return 'kit'
    kit = ROOT / 'kits' / kit_name
    try:
        if kit_sha256(kit) != record['kit_sha256']:
            return 'kit_sha256'
    except (OSError, KitError):
        return 'kit_sha256'
    for field, directory, suffix, digest in (
            ('entry_sha256', 'entries', '.py', record.get('entry_sha256')),
            ('review', 'reviews', '.json', (record.get('review') or {}).get('record_sha256'))):
        if not isinstance(digest, str) or not re.fullmatch('[0-9a-f]{64}', digest):
            return field
        path = drive / directory / (digest + suffix)
        if not path.is_file() or sha(path) != digest:
            return field
    try:
        if sha(drive / 'set.json') != record['set_sha256']:
            return 'set_sha256'
        manifest = json.loads((drive / 'set.json').read_bytes())
        keys = [row['sha256'] for row in manifest['files'] if row['path'] == 'key.json']
        if keys != [sha(drive / 'key.json')]:
            return 'set_sha256'
        if manifest.get('freeze_sha256') != sha(drive / 'freeze.json'):
            return 'set_sha256'
    except (OSError, ValueError, KeyError, TypeError):
        return 'set_sha256'
    settings = json.loads((kit / 'kit.json').read_bytes())
    if record['limits'] != settings['limits']:
        return 'limits'
    # The drive's archives are read as files; this account runs no container.
    for kind in ('trusted', 'entry'):
        try:
            matches = archive_ids(drive / (kind + '.oci')) == {image_id(record['image'][kind])}
        except (OSError, ValueError, KeyError, TypeError, AttributeError, tarfile.TarError):
            matches = False
        if not matches:
            return 'image.' + kind
    ran = results / 'record.json'
    if not ran.is_file():
        return 'status'
    with tempfile.TemporaryDirectory(prefix='sa-replay-') as tmp:
        scored = Path(tmp) / 'scored.json'
        # A failed run is passed through unchanged by score.py.
        command(sys.executable, ROOT / 'scorer/score.py', '--record', ran,
                '--key', drive / 'key.json', '--candidates', results,
                '--kit', kit, '--out', scored)
        actual = json.loads(scored.read_bytes())
    ignored = {'measured', 'run_at'}
    return first_difference({k: v for k, v in record.items() if k not in ignored},
                            {k: v for k, v in actual.items() if k not in ignored})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    steps = parser.add_subparsers(dest='step', required=True)
    staged = steps.add_parser('stage', help='operator, drive mounted')
    for name in ('record', 'drive', 'handoff'):
        staged.add_argument(name, type=Path)
    rerun = steps.add_parser('run', help='runner, drive unplugged')
    rerun.add_argument('handoff', type=Path)
    rerun.add_argument('results', type=Path)
    rerun.add_argument('--private-uuid', required=True)
    scored = steps.add_parser('score', help='operator, drive mounted')
    for name in ('record', 'drive', 'results'):
        scored.add_argument(name, type=Path)
    scored.add_argument('--out', type=Path, help='on "equal", write the agreed outcome bound to the record')
    args = parser.parse_args()
    try:
        if args.step == 'stage':
            different = stage(json.loads(args.record.read_bytes()), args.drive.resolve(),
                              args.handoff.resolve())
        elif args.step == 'run':
            different = run(args.handoff.resolve(), args.results.resolve(), args.private_uuid)
        else:
            if args.out is not None:
                # --out naming the record would delete the record it is asked to replay.
                if args.out.resolve() == args.record.resolve():
                    raise ValueError('out is the record')
                # An earlier attempt's agreement never outlives a later attempt on the same path.
                args.out.unlink(missing_ok=True)
            different = score(json.loads(args.record.read_bytes()), args.drive.resolve(),
                              args.results.resolve())
    except PrepareError:
        different = 'scorer_commit'
    except (OSError, ValueError, KeyError, TypeError, AttributeError, tarfile.TarError,
            subprocess.SubprocessError):
        different = 'inputs'
    if args.step == 'score':
        print('differs: ' + different if different else 'equal')
        if not different and args.out is not None:
            # rounds.py project --replay reads this; the digest binds it to this one record.
            args.out.write_text(json.dumps({'record_sha256': sha(args.record), 'replay': 'agreed'},
                                           sort_keys=True, indent=2) + '\n', encoding='utf-8')
    elif different:
        print('refused: ' + different)
    else:
        print('staged' if args.step == 'stage' else
              'ran: ' + json.loads((args.results / 'record.json').read_bytes())['status'])
    return 1 if different else 0


if __name__ == '__main__':
    sys.exit(main())
