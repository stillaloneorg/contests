"""Reproduce a private result offline from its frozen drive layout."""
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


def replay(record, drive):
    if command('git', '-C', ROOT, 'status', '--porcelain').stdout.strip():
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
    for kind in ('trusted', 'entry'):
        try:
            matches = load_image(drive / (kind + '.oci'), record['image'][kind])
        except (OSError, ValueError, KeyError, TypeError, AttributeError,
                tarfile.TarError, subprocess.SubprocessError):
            matches = False
        if not matches:
            return 'image.' + kind
    entry = drive / 'entries' / (record['entry_sha256'] + '.py')
    review = drive / 'reviews' / (record['review']['record_sha256'] + '.json')
    # This disposable folder contains only the runner inputs. The replay store
    # stays mounted for scoring; its UUID is deliberately not the run gate's UUID.
    with tempfile.TemporaryDirectory(prefix='.sa-replay-', dir=ROOT) as tmp:
        folder = Path(tmp)
        runner, results = folder / 'runner', folder / 'results'
        shutil.copytree(drive / 'units', runner / 'units')
        for name in ('freeze.json', 'set.json'):
            shutil.copy2(drive / name, runner / name)
        ran, scored = folder / 'ran.json', folder / 'scored.json'
        result = subprocess.run([
            sys.executable, str(ROOT / 'sealed/run.py'), '--entry', str(entry),
            '--review', str(review), '--set', str(runner), '--kit', str(kit),
            '--private-uuid', '00000000-0000-0000-0000-000000000000',
            '--run-id', 'replay-' + uuid.uuid4().hex,
            '--trusted-image', record['image']['trusted'], '--results', str(results),
            '--out', str(ran)], capture_output=True, text=True)
        if not ran.is_file():
            return 'status'
        if result.returncode and json.loads(ran.read_bytes()).get('status') == 'ran':
            return 'status'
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
    parser.add_argument('record', type=Path)
    parser.add_argument('drive', type=Path)
    args = parser.parse_args()
    try:
        different = replay(json.loads(args.record.read_bytes()), args.drive.resolve())
    except PrepareError:
        different = 'scorer_commit'
    except (OSError, ValueError, KeyError, TypeError, AttributeError, tarfile.TarError,
            subprocess.SubprocessError):
        different = 'inputs'
    print('differs: ' + different if different else 'equal')
    return 1 if different else 0


if __name__ == '__main__':
    sys.exit(main())
