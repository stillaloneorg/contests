"""Calibrate the limits on the scoring machine (task 8.2, design D-14).

Run as `runner` with the private drive unplugged. Fetches the five practice days, runs the
reviewed incumbent on each through sealed/run.py, applies the memory and wall-time rules of
D-14 and prints PASS with the limits to freeze, or STOP with the reason. Standard library only.
"""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ''):
    sys.path.insert(0, str(ROOT))
from scorer.prepare import KitError, PrepareError, _current_commit, freeze, kit_sha256

KIT = ROOT / 'kits/solar-m061'
ENTRY = KIT / 'incumbent/detect.py'
REVIEW = KIT / 'incumbent/review.json'
FIGURES = ('wall_s_max', 'cpu_s_max', 'memory_peak_max', 'tasks_peak_max',
           'result_bytes_max', 'log_bytes_max')
GIB = 1 << 30
HOST_RESERVE = 3 * GIB // 2   # host, Podman and page cache (D-14)
LARGEST_DAY_FRAMES = 110      # the largest whole day of pilot 2 (D-14)
WALL_BUDGET = 200             # two thirds of the published 300 s (D-14)
# Doubled from the incumbent's maximum, never above the provisional value (Answer 3).
DOUBLED = (('memory', 'memory_peak_max'), ('tasks', 'tasks_peak_max'),
           ('result_bytes', 'result_bytes_max'), ('log_bytes', 'log_bytes_max'))


def decide(days, expected, available, provisional):
    """Return ('PASS', limits, None) or ('STOP', None, reason)."""
    names = [d['unit'] for d in days]
    if names != expected:
        return 'STOP', None, f'days: ran {names}, expected {expected}'
    for d in days:
        if d['status'] != 'ran':
            return 'STOP', None, f"{d['unit']}: {d['status']} {(d['reason'] or {}).get('code')}"
        for field in FIGURES:
            value = d['measured'].get(field)
            if type(value) not in (int, float) or value <= 0:
                return 'STOP', None, f"{d['unit']}: {field} missing"
    peak = {field: max(d['measured'][field] for d in days) for field in FIGURES}
    if peak['memory_peak_max'] + HOST_RESERVE > available:
        return 'STOP', None, (f"memory: peak {peak['memory_peak_max']} + 1.5 GiB exceeds "
                              f'MemAvailable {available}')
    scaled = max(d['measured']['wall_s_max'] / d['frames'] for d in days) * LARGEST_DAY_FRAMES
    if scaled > WALL_BUDGET:
        return 'STOP', None, f'wall: {scaled:.1f} s at {LARGEST_DAY_FRAMES} frames exceeds {WALL_BUDGET} s'
    limits = dict(provisional)
    for name, field in DOUBLED:
        limits[name] = min(2 * peak[field], provisional[name])
    limits['memory'] = min(limits['memory'], available - HOST_RESERVE)
    return 'PASS', limits, None


def meminfo():
    fields = dict(line.split(':', 1) for line in Path('/proc/meminfo').read_text().splitlines())
    return {name: int(fields[name].split()[0]) * 1024
            for name in ('MemTotal', 'MemAvailable', 'SwapTotal', 'SwapFree')}


def fetch_practice(work, cache):
    subprocess.run([sys.executable, str(KIT / 'practice.py'), str(work), '--cache', str(cache)],
                   stdout=subprocess.DEVNULL, check=True)


def numpy_runtime(image):
    result = subprocess.run(['podman', 'run', '--rm', '--network=none', '--pull=never', image,
                             'python', '-c', 'import numpy; numpy.show_runtime()'],
                            capture_output=True, text=True, check=True, timeout=120)
    return result.stdout + result.stderr


def run_day(args, work, freeze_bytes, name, run_id):
    """Run the incumbent on one practice day as a one-unit set; never open a key."""
    source, target = work / 'practice' / name, work / name
    unit = target / 'units/u01'
    shutil.copytree(source, unit)
    # The container's user reads the bind mount as "other".
    for path in [unit, *unit.iterdir()]:
        path.chmod(0o755 if path.is_dir() else 0o644)
    (target / 'freeze.json').write_bytes(freeze_bytes)
    files = [{'path': p.relative_to(target).as_posix(), 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
             for p in sorted(unit.iterdir())]
    # Practice days carry no dots: there is no key file, only the slot run.py requires.
    files.append({'path': 'key.json', 'sha256': hashlib.sha256(b'{}\n').hexdigest()})
    (target / 'set.json').write_text(json.dumps(
        {'files': sorted(files, key=lambda f: f['path']),
         'freeze_sha256': hashlib.sha256(freeze_bytes).hexdigest()}, indent=2) + '\n')
    results = work / (name + '-results')
    subprocess.run([sys.executable, str(ROOT / 'sealed/run.py'), '--entry', str(args.entry),
                    '--review', str(args.review), '--set', str(target), '--kit', str(KIT),
                    '--private-uuid', args.drive_uuid.read_text().strip(),
                    '--run-id', f'{run_id}-{name}', '--trusted-image', args.trusted_image,
                    '--results', str(results), '--out', str(results / 'record.json')])
    record = json.loads((results / 'record.json').read_bytes())
    # Task 8.2.1 compares a second machine's candidates with these; practice data is public.
    candidates = results / 'u01.json'
    digest = hashlib.sha256(candidates.read_bytes()).hexdigest() if record['status'] == 'ran' else None
    return {'unit': name, 'frames': len(list(source.glob('frame_*.jpg'))),
            'status': record['status'], 'reason': record['reason'], 'measured': record['measured'],
            'candidates_sha256': digest}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--trusted-image', required=True)
    parser.add_argument('--out', type=Path, default=Path('/srv/sa/calibration'))
    parser.add_argument('--drive-uuid', type=Path, default=Path('/srv/sa/drive-uuid'))
    parser.add_argument('--cache', type=Path, default=Path.home() / '.cache/sa-practice')
    args = parser.parse_args(argv)
    args.entry, args.review = ENTRY, REVIEW
    started = time.monotonic()
    now = datetime.datetime.now(datetime.timezone.utc)
    run_id = 'cal' + now.strftime('%Y%m%dT%H%M%SZ')
    kit = json.loads((KIT / 'kit.json').read_bytes())
    rows = [json.loads(line) for line in (KIT / 'practice.jsonl').read_text().splitlines()]
    dates = {row['unit']: row['day'] for row in rows}
    record = {'schema': 'calibration.v1', 'run_at': now.isoformat().replace('+00:00', 'Z'),
              'kit': kit['kit'], 'kit_sha256': None, 'scorer_commit': None,
              'entry_sha256': hashlib.sha256(ENTRY.read_bytes()).hexdigest(),
              'trusted_image': args.trusted_image, 'host': None, 'days': [],
              'numpy_runtime': None, 'provisional': kit['limits'], 'verdict': 'STOP',
              'reason': None, 'freeze': None, 'seconds': None}
    args.out.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(prefix='.work-', dir=args.out) as tmp:
            work = Path(tmp)
            record['kit_sha256'] = kit_sha256(KIT)
            record['scorer_commit'] = _current_commit()
            freeze(KIT, [ENTRY], [REVIEW], args.trusted_image, work / 'freeze')
            freeze_bytes = (work / 'freeze/freeze.json').read_bytes()
            fetch_practice(work / 'practice', args.cache)
            # MemAvailable in the state the run uses: nothing else open (D-14).
            record['host'] = meminfo()
            for name in dates:
                record['days'].append(dict(run_day(args, work, freeze_bytes, name, run_id),
                                           day=dates[name]))
            record['numpy_runtime'] = numpy_runtime(args.trusted_image)
        record['verdict'], record['freeze'], record['reason'] = decide(
            record['days'], list(dates), record['host']['MemAvailable'], kit['limits'])
    except (KitError, PrepareError) as error:
        record['reason'] = 'refused: ' + ' '.join(map(str, error.args))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        record['reason'] = f'error: {type(error).__name__}'
    record['seconds'] = round(time.monotonic() - started, 1)
    path = args.out / (run_id + '.json')
    path.write_text(json.dumps(record, indent=2) + '\n')
    if record['verdict'] == 'PASS':
        print('PASS: freeze these limits in kits/solar-m061/kit.json')
        print(json.dumps(record['freeze'], indent=2))
    else:
        print('STOP:', record['reason'])
    print('record:', path)
    return 0 if record['verdict'] == 'PASS' else 1


if __name__ == '__main__':
    sys.exit(main())
