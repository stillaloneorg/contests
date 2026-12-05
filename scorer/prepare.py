"""Fingerprint a kit, freeze approved entries, then draw and pack private units."""
import argparse
import datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import secrets
import sys
import time
import urllib.error
import urllib.request


class KitError(Exception):
    def __init__(self, code, path):
        self.code, self.path = code, path
        super().__init__(code, path)


class PrepareError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _files(kitdir):
    root = Path(kitdir)
    return sorted((p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()
                   and p.name != 'MANIFEST' and p.suffix != '.pyc'
                   and '__pycache__' not in p.relative_to(root).parts), key=lambda s: s.encode('utf-8'))


def manifest_text(kitdir):
    root = Path(kitdir)
    return ''.join(f'{_sha((root / path).read_bytes())}  {path}\n' for path in _files(root))


def write_manifest(kitdir):
    data = manifest_text(kitdir).encode('utf-8')
    (Path(kitdir) / 'MANIFEST').write_bytes(data)
    return _sha(data)


def kit_sha256(kitdir):
    root = Path(kitdir)
    try:
        data = (root / 'MANIFEST').read_bytes()
    except FileNotFoundError:
        raise KitError('missing', 'MANIFEST') from None
    listed = {}
    try:
        for line in data.decode('utf-8').splitlines():
            digest, name = line.split('  ', 1)
            if (not re.fullmatch('[0-9a-f]{64}', digest) or name in listed
                    or Path(name).is_absolute() or '..' in Path(name).parts):
                raise ValueError
            listed[name] = digest
    except (ValueError, UnicodeDecodeError):
        raise KitError('changed', 'MANIFEST') from None
    for name, digest in listed.items():
        path = root / name
        if not path.is_file():
            raise KitError('missing', name)
        if _sha(path.read_bytes()) != digest:
            raise KitError('changed', name)
    for name in _files(root):
        if name not in listed:
            raise KitError('unlisted', name)
    return _sha(data)


def _json_bytes(value):
    return (json.dumps(value, indent=2) + '\n').encode('utf-8')


def _current_commit():
    # Resolve the local ref directly: this build must not execute git.
    root = Path(__file__).resolve().parents[1]
    dotgit = root / '.git'
    if dotgit.is_file():
        dotgit = (root / dotgit.read_text().strip().removeprefix('gitdir: ')).resolve()
        if not dotgit.is_relative_to(root):
            raise PrepareError('scorer_commit_unavailable')
    head = (dotgit / 'HEAD').read_text().strip()
    if head.startswith('ref: '):
        ref = head[5:]
        if Path(ref).is_absolute() or '..' in Path(ref).parts:
            raise PrepareError('scorer_commit_unavailable')
        path = dotgit / ref
        if path.is_file():
            head = path.read_text().strip()
        else:
            packed = dotgit / 'packed-refs'
            head = next((line.split()[0] for line in packed.read_text().splitlines()
                         if line.endswith(' ' + ref)), '') if packed.exists() else ''
    if not re.fullmatch('[0-9a-f]{40}', head):
        raise PrepareError('scorer_commit_unavailable')
    return head


def freeze(kitdir, entries, reviews, trusted_image, private):
    kitdir, private = Path(kitdir), Path(private)
    fingerprint = kit_sha256(kitdir)
    if not re.fullmatch('sha256:[0-9a-f]{64}', trusted_image):
        raise PrepareError('bad_trusted_image')
    entry_bytes = {_sha(Path(p).read_bytes()): Path(p).read_bytes() for p in entries}
    review_bytes, pairs = {}, []
    for path in reviews:
        data = Path(path).read_bytes()
        review = json.loads(data)
        if (review.get('verdict') != 'approved' or not review.get('model')
                or not review.get('model_version') or review.get('entry_sha256') not in entry_bytes):
            raise PrepareError('not_approved')
        digest = _sha(data)
        review_bytes[digest] = data
        pairs.append({'entry_sha256': review['entry_sha256'], 'review_sha256': digest})
    if not entry_bytes or set(entry_bytes) != {pair['entry_sha256'] for pair in pairs}:
        raise PrepareError('not_approved')
    record = {'kit': json.loads((kitdir / 'kit.json').read_bytes())['kit'],
              'kit_sha256': fingerprint, 'entries': pairs, 'trusted_image': trusted_image,
              'scorer_commit': _current_commit(),
              'time': datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')}
    if (private / 'freeze.json').exists():
        raise PrepareError('already_frozen')
    private.mkdir(parents=True, exist_ok=True)
    for dirname, suffix, contents in (('entries', '.py', entry_bytes), ('reviews', '.json', review_bytes)):
        folder = private / dirname
        folder.mkdir(exist_ok=True)
        for digest, data in contents.items():
            (folder / (digest + suffix)).write_bytes(data)
    (private / 'freeze.json').write_bytes(_json_bytes(record))
    return record


def _module(kitdir, name):
    spec = importlib.util.spec_from_file_location('_kit_' + name, Path(kitdir) / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _get(url):
    for attempt in range(3):
        try:
            request = urllib.request.Request(url, headers={'User-Agent': 'Still Alone solar research/1.0'})
            with urllib.request.urlopen(request, timeout=120) as response:
                return response.read()
        except OSError:
            if attempt == 2:
                raise
        finally:
            time.sleep(0.5)


def _network_days(rng, excluded, min_frames, units, overlay):
    """List unseen days in 2009–2025 and fetch qualifying C3 512 px originals."""
    first, last = datetime.date(2009, 1, 1), datetime.date(2025, 12, 31)
    dates = [(first + datetime.timedelta(days=i)).strftime('%Y%m%d')
             for i in range((last - first).days + 1)]
    dates = [day for day in dates if day not in excluded]
    selected = []
    for index in rng.permutation(len(dates)):
        day = dates[index]
        base = f'https://soho.nascom.nasa.gov/data/REPROCESSING/Completed/{day[:4]}/c3/{day}/'
        try:
            listing = _get(base).decode('utf-8')
        except urllib.error.HTTPError as error:
            if error.code == 404:
                continue
            raise
        files = sorted(set(re.findall(r'(?<![0-9])' + day + r'_\d{4}_c3_512\.jpg', listing)))
        if len(files) < min_frames:
            continue
        originals, metadata = {}, []
        for name in files:
            data = _get(base + name)
            originals[name] = data
            metadata.append({'day': day, 'file': name, 'url': base + name,
                             'bytes': len(data), 'sha256': _sha(data)})
        jds = _jds(files)
        tables = {'Sun': overlay.horizons('10', jds)}
        for name, code in overlay.CODES.items():
            tables[name] = overlay.horizons(code, jds)
        originals['manifest.jsonl'] = ''.join(json.dumps(row) + '\n' for row in metadata).encode('utf-8')
        selected.append((day, files, originals, tables))
        if len(selected) == units:
            return selected
    raise PrepareError('not_enough_days')


def _jds(names):
    epoch = datetime.datetime(1970, 1, 1)
    return [2440587.5 + (datetime.datetime.strptime(name[:13], '%Y%m%d_%H%M') - epoch).total_seconds()
            / 86400 for name in names]


def draw(kitdir, private, runner, units, planted, plant_range, originals=None):
    import io
    import numpy as np

    kitdir, private, runner = Path(kitdir), Path(private), Path(runner)
    if not (private / 'freeze.json').is_file():
        raise PrepareError('no_freeze')
    frozen_bytes = (private / 'freeze.json').read_bytes()
    frozen = json.loads(frozen_bytes)
    try:
        fingerprint = kit_sha256(kitdir)
    except KitError:
        raise PrepareError('kit_changed') from None
    if frozen.get('kit_sha256') != fingerprint:
        raise PrepareError('kit_changed')
    if not frozen.get('entries') or not frozen.get('trusted_image') or not frozen.get('scorer_commit'):
        raise PrepareError('no_freeze')
    for pair in frozen['entries']:
        for field, directory, suffix, code in (
                ('entry_sha256', 'entries', '.py', 'entry_changed'),
                ('review_sha256', 'reviews', '.json', 'review_changed')):
            digest = pair[field]
            if not re.fullmatch('[0-9a-f]{64}', digest):
                raise PrepareError(code)
            path = private / directory / (digest + suffix)
            if not path.is_file() or _sha(path.read_bytes()) != digest:
                raise PrepareError(code)
    minimum, maximum = plant_range
    if units < 1 or planted < 0 or 2 * planted > units or minimum < 1 or minimum > maximum:
        raise PrepareError('bad_make_up')
    if ((private / 'seed').exists() or (private / 'units').exists()
            or (runner.exists() and (not runner.is_dir() or any(runner.iterdir())))):
        raise PrepareError('destination_exists')
    kit = json.loads((kitdir / 'kit.json').read_bytes())
    pack, plants, overlay = (_module(kitdir, name) for name in ('pack', 'plants', 'overlay'))
    excluded = set(kit['excluded_days'])
    excluded.update(json.loads(line)['day'] for line in (kitdir / 'practice.jsonl').read_text().splitlines())
    seed = secrets.randbits(128)
    rng = np.random.default_rng(seed)
    if originals is None:
        selected = _network_days(rng, excluded, kit['unit']['min_frames'], units, overlay)
    else:
        choices = []
        for folder in sorted(Path(originals).iterdir()):
            if not folder.is_dir() or not re.fullmatch(r'\d{8}', folder.name) or folder.name in excluded:
                continue
            files = sorted(p.name for p in folder.glob('*.jpg')
                           if re.fullmatch(folder.name + r'_\d{4}_c3_512\.jpg', p.name))
            if len(files) >= kit['unit']['min_frames']:
                choices.append((folder, files))
        if len(choices) < units:
            raise PrepareError('not_enough_days')
        selected = []
        for index in rng.permutation(len(choices))[:units]:
            folder, files = choices[index]
            table_path = folder / 'horizons.json'
            tables = json.loads(table_path.read_bytes()) if table_path.is_file() else {}
            selected.append((folder.name, files, {name: (folder / name).read_bytes() for name in files}, tables))
    # Unit assignment is independent of archive order and of the planted subset.
    selected = [selected[i] for i in rng.permutation(len(selected))]
    planted_indices = set(int(i) for i in rng.choice(units, size=planted, replace=False))
    key, date_map, packed, private_files = {}, {}, {}, {}
    fields = ('track', 'amp_sigma', 'length', 'speed_px_h', 'curved')
    for index, (day, files, raw, tables) in enumerate(selected):
        unit = f'u{index + 1:02d}'
        date_map[unit] = day
        cube = np.stack([pack.load_original(io.BytesIO(raw[name])) for name in files])
        tracks = overlay.overlay_tracks(cube, _jds(files), tables)
        t = np.array(pack.hours(files))
        dots = []
        base = cube.copy()
        if index in planted_indices:
            sigma = plants.noise_sigma(base)
            count = int(rng.integers(minimum, maximum + 1))
            for _ in range(count):
                dot = plants.draw(rng, base, t, sigma,
                                  [list(dot['track'].values()) for dot in dots],
                                  avoid=[track['track'] for track in tracks])
                dots.append(dot)
                plants.add(cube, dot)
        key[unit] = {'planted': index in planted_indices, 'frames': len(files),
                     'plants': [{field: dot[field] for field in fields} for dot in dots], 'overlay': tracks}
        names = pack.frame_names(len(files))
        for name, frame in zip(names, cube):
            packed[f'units/{unit}/{name}'] = pack.encode(frame)
        packed[f'units/{unit}/times.json'] = pack.times_json(names, t)
        private_files.update({f'originals/{day}/{name}': data for name, data in raw.items()})
        private_files[f'horizons/{day}.json'] = _json_bytes(tables)
        if tables:
            private_files[f'originals/{day}/horizons.json'] = _json_bytes(tables)
    key_bytes = _json_bytes(key)
    set_record = {'files': sorted([{'path': path, 'sha256': _sha(data)} for path, data in packed.items()]
                                  + [{'path': 'key.json', 'sha256': _sha(key_bytes)}], key=lambda x: x['path']),
                  'freeze_sha256': _sha(frozen_bytes)}
    set_bytes = _json_bytes(set_record)
    private_files.update({'key.json': key_bytes, 'date-map.json': _json_bytes(date_map),
                          'seed': f'{seed:032x}\n'.encode('ascii'), 'set.json': set_bytes})
    # Every unit is already encoded. Write both copies in one seeded shuffled pass.
    writes = [(root / path, data) for root in (private, runner) for path, data in packed.items()]
    for i in rng.permutation(len(writes)):
        path, data = writes[i]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    for name, data in private_files.items():
        path = private / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    (runner / 'freeze.json').write_bytes(frozen_bytes)
    (runner / 'set.json').write_bytes(set_bytes)
    paths = [path for root in (private / 'units', runner / 'units')
             for path in [root, *root.rglob('*')]]
    for i in rng.permutation(len(paths)):
        os.utime(paths[i], ns=(0, 0))
    return _sha(set_bytes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    for name in ('manifest', 'kit'):
        commands.add_parser(name).add_argument('kitdir', type=Path)
    frozen = commands.add_parser('freeze')
    frozen.add_argument('--kit', required=True, type=Path)
    frozen.add_argument('--entry', required=True, action='append', type=Path)
    frozen.add_argument('--review', required=True, action='append', type=Path)
    frozen.add_argument('--trusted-image', required=True)
    frozen.add_argument('--private', required=True, type=Path)
    drawn = commands.add_parser('draw')
    drawn.add_argument('--kit', required=True, type=Path)
    drawn.add_argument('--private', required=True, type=Path)
    drawn.add_argument('--runner', required=True, type=Path)
    drawn.add_argument('--units', required=True, type=int)
    drawn.add_argument('--planted', required=True, type=int)
    drawn.add_argument('--plants', required=True, nargs=2, type=int)
    drawn.add_argument('--originals', type=Path)
    args = parser.parse_args()
    try:
        if args.command == 'manifest':
            print(write_manifest(args.kitdir))
        elif args.command == 'kit':
            print(kit_sha256(args.kitdir))
        elif args.command == 'freeze':
            freeze(args.kit, args.entry, args.review, args.trusted_image, args.private)
        else:
            print(draw(args.kit, args.private, args.runner, args.units, args.planted,
                       args.plants, args.originals))
    except KitError as error:
        print(f'refused: {error.code} {error.path}', file=sys.stderr)
        return 1
    except PrepareError as error:
        print(f'refused: {error.code}', file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError):
        print('refused: bad_input', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
