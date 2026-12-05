"""Run reviewed, frozen entry bytes in one sealed container per unit."""
import argparse
import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import re
import selectors
import subprocess
import sys
import tempfile
import time

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scorer.prepare import KitError, PrepareError, _current_commit, kit_sha256
from scorer.validate import validate

LIMITS = ('cpus', 'wall_seconds', 'tasks', 'memory', 'scratch_bytes',
          'result_bytes', 'log_bytes', 'entry_bytes')
COUNTS = ('units', 'plants', 'recovered', 'candidates', 'set_aside', 'score',
          'bins', 'candidates_sha256', 'bootstrap')
METRICS = ('wall_s_max', 'cpu_s_max', 'memory_peak_max', 'tasks_peak_max',
           'result_bytes_max', 'log_bytes_max')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def command(*args):
    return subprocess.run(args, capture_output=True, text=True, check=True, timeout=30)


def read_json(path):
    return json.loads(Path(path).read_bytes())


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def new_record(args):
    record = {'schema': 'result.v1', 'status': 'refused', 'reason': None,
              'kit': None, 'kit_sha256': None, 'scorer_commit': None,
              'entry_sha256': None, 'review': None,
              'image': {'trusted': args.trusted_image, 'entry': None},
              'set_sha256': None, 'limits': None}
    record.update(dict.fromkeys(COUNTS))
    record['measured'] = dict.fromkeys(METRICS)
    record['run_at'] = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    return record


def failure(record, status, code, unit=None, path=None):
    record.update(status=status, reason={'code': code, 'unit': unit, 'path': path})
    for field in COUNTS:
        record[field] = None
    if status == 'refused':
        record['image']['entry'] = None


def review_gate(args, record, kit):
    try:
        entry = args.entry.read_bytes()
        record['entry_sha256'] = sha(entry)
    except OSError:
        entry = None
    try:
        review_bytes = args.review.read_bytes()
        review = json.loads(review_bytes)
        if isinstance(review, dict):
            record['review'] = {'record_sha256': sha(review_bytes),
                                'model': review.get('model') if isinstance(review.get('model'), str) else None,
                                'model_version': review.get('model_version')
                                if isinstance(review.get('model_version'), str) else None}
        fields = {'entry_sha256', 'verdict', 'reason_code', 'model', 'model_version', 'checklist'}
        if (not isinstance(review, dict) or set(review) != fields
                or review.get('verdict') != 'approved'
                or not all(isinstance(review.get(k), str) and review[k]
                           for k in ('model', 'model_version'))
                or review.get('reason_code') != 'none'):
            return None, 'not_approved'
    except (OSError, ValueError):
        return None, 'not_approved'
    if entry is None:
        return None, 'changed_after_review'
    if review.get('entry_sha256') != record['entry_sha256']:
        return None, 'changed_after_review'
    limits = kit.get('limits')
    limit = limits.get('entry_bytes') if isinstance(limits, dict) else None
    if type(limit) is int and limit > 0 and len(entry) > limit:
        return None, 'entry_too_large'
    return entry, None


def packed_files(runner, manifest):
    """Check safe unit names and every packed byte; never open the private key."""
    listed = {}
    for item in manifest['files']:
        name, digest = item['path'], item['sha256']
        if name in listed or not re.fullmatch('[0-9a-f]{64}', digest):
            raise ValueError
        if name != 'key.json' and not re.fullmatch(
                r'units/u[0-9]{2,}/(?:frame_[0-9]{3,}\.jpg|times\.json)', name):
            raise ValueError
        listed[name] = digest
    if 'key.json' not in listed or (runner / 'units').is_symlink():
        raise ValueError
    actual = {}
    for path in (runner / 'units').rglob('*'):
        if path.is_symlink():
            raise ValueError
        if path.is_file():
            actual[path.relative_to(runner).as_posix()] = sha(path.read_bytes())
        elif not path.is_dir():
            raise ValueError
    if actual != {k: v for k, v in listed.items() if k != 'key.json'} or not actual:
        raise ValueError
    units = sorted((runner / 'units').iterdir())
    for unit in units:
        if (not unit.is_dir() or not re.fullmatch(r'u[0-9]{2,}', unit.name)
                or not (unit / 'times.json').is_file()
                or not any(unit.glob('frame_*.jpg'))):
            raise ValueError
    return units


def freeze_gate(args, record):
    try:
        frozen_bytes = (args.set / 'freeze.json').read_bytes()
        set_bytes = (args.set / 'set.json').read_bytes()
        frozen, manifest = json.loads(frozen_bytes), json.loads(set_bytes)
        record['kit_sha256'] = kit_sha256(args.kit)
        record['scorer_commit'] = _current_commit()
        record['set_sha256'] = sha(set_bytes)
        pair = {'entry_sha256': record['entry_sha256'],
                'review_sha256': record['review']['record_sha256']}
        if (pair not in frozen['entries'] or frozen['kit'] != record['kit']
                or frozen['kit_sha256'] != record['kit_sha256']
                or frozen['trusted_image'] != args.trusted_image
                or not re.fullmatch('sha256:[0-9a-f]{64}', args.trusted_image)
                or frozen['scorer_commit'] != record['scorer_commit']
                or manifest['freeze_sha256'] != sha(frozen_bytes)):
            return None
        return packed_files(args.set, manifest)
    except (OSError, ValueError, KeyError, TypeError, KitError, PrepareError):
        return None


def limit_values_available(limits):
    if not isinstance(limits, dict) or set(limits) != set(LIMITS):
        return False
    for name in LIMITS:
        value = limits.get(name)
        if type(value) not in (int, float) or value <= 0:
            return False
        if type(value) is float and not math.isfinite(value):
            return False
        if name not in ('cpus', 'wall_seconds') and type(value) is not int:
            return False
    if limits['cpus'] > 1 or limits['wall_seconds'] > 300:
        return False
    return True


def limits_gate(limits):
    if not limit_values_available(limits):
        return False
    try:
        host = json.loads(command('podman', 'info', '--format', 'json').stdout)['host']
        if not isinstance(host, dict) or not isinstance(host.get('security'), dict):
            return False
        return (host['security'].get('rootless') is True
                and host.get('cgroupVersion') == 'v2'
                and {'cpu', 'memory', 'pids'} <= set(host.get('cgroupControllers', [])))
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        return False


def private_gate(uuid):
    # Only an ext4 UUID; an empty, garbled or all-zero one matches no drive and would switch the gate off.
    if not re.fullmatch('[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}', uuid) or not uuid.strip('0-'):
        return False
    try:
        mount = subprocess.run(['findmnt', '-rn', '-S', 'UUID=' + uuid],
                               capture_output=True, timeout=30)
        # findmnt's exit 1 means no matching filesystem; other errors fail closed.
        return mount.returncode == 1 and not command('podman', 'ps', '-a', '-q').stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return False


def build_entry(trusted, entry, parent):
    with tempfile.TemporaryDirectory(prefix='.sa-build-', dir=parent) as tmp:
        root = Path(tmp)
        source = root / 'detect.py'
        source.write_bytes(entry)
        source.chmod(0o644)
        os.utime(source, (0, 0))
        (root / 'Containerfile').write_text(
            f'FROM {trusted}\nCOPY detect.py /entry/detect.py\n', encoding='utf-8')
        # COPY metadata and image creation time must survive an offline rebuild.
        result = command('podman', 'build', '--network=none', '--pull=never',
                         '--timestamp=0', '-q', '-f', str(root / 'Containerfile'), str(root))
        image = result.stdout.strip().splitlines()[-1]
        if re.fullmatch('[0-9a-f]{64}', image):
            image = 'sha256:' + image
        if not re.fullmatch('sha256:[0-9a-f]{64}', image):
            raise ValueError
        return image


def create_args(name, run_id, unit, image, limits):
    return ['podman', 'create', '--name', name, '--label', 'stillalone.run=' + run_id,
            '--network=none', '--no-hosts', '--read-only', '--user=65534:65534',
            '--read-only-tmpfs=false', '--ipc=none', '--cap-drop=all',
            '--security-opt=no-new-privileges', f"--cpus={limits['cpus']}",
            f"--memory={limits['memory']}", f"--memory-swap={limits['memory']}",
            f"--pids-limit={limits['tasks']}",
            f"--tmpfs=/out:rw,size={limits['scratch_bytes']},mode=1777,nosuid,nodev,noexec",
            f'--mount=type=bind,src={unit.resolve()},dst=/in/{unit.name},ro=true',
            '--env=OMP_NUM_THREADS=1', '--env=OPENBLAS_NUM_THREADS=1',
            '--env=PYTHONDONTWRITEBYTECODE=1', '--env=TMPDIR=/out', '--env=HOME=/out',
            f"--env=SA_RESULT_BYTES={limits['result_bytes']}", '--log-driver=passthrough',
            image, 'python', '/sealed/entry.py', '/in/' + unit.name]


def inspect(name, timeout=30):
    result = subprocess.run(['podman', 'inspect', name], capture_output=True,
                            text=True, check=True, timeout=timeout)
    return json.loads(result.stdout)[0]


def effective_limits(info, limits):
    expected = {'NanoCpus': limits['cpus'] * 1e9, 'Memory': limits['memory'],
                'MemorySwap': limits['memory'], 'PidsLimit': limits['tasks']}
    return all(info.get('HostConfig', {}).get(k) == v for k, v in expected.items())


def cgroup_path(info):
    state = info.get('State', {})
    path = state.get('CgroupPath')
    if not path:
        # Podman versions without State.CgroupPath expose the host init PID.
        pid = state.get('Pid')
        if type(pid) is int and pid > 0:
            try:
                path = next(line[3:] for line in Path(f'/proc/{pid}/cgroup').read_text().splitlines()
                            if line.startswith('0::'))
            except (OSError, StopIteration):
                pass
    if path and '..' not in Path(path).parts:
        return Path('/sys/fs/cgroup') / path.lstrip('/')
    return None


def sample(path, measured):
    if path is None:
        return
    for file, field in (('pids.current', 'tasks_peak_max'), ('memory.peak', 'memory_peak_max'),
                        ('cpu.stat', 'cpu_s_max')):
        try:
            data = (path / file).read_text()
            value = (int(dict(line.split() for line in data.splitlines())['usage_usec']) / 1e6
                     if file == 'cpu.stat' else int(data))
            old = measured[field]
            measured[field] = value if old is None else max(old, value)
        except (OSError, ValueError, KeyError):
            pass


def attached(name, limits, measured):
    """Read neither pipe beyond its cap plus one, even when both are flooding."""
    buffers = {'result_bytes': bytearray(), 'log_bytes': bytearray()}
    started = time.monotonic()
    # Passthrough hands our fds to the entry: never pass the operator's stdin.
    process = subprocess.Popen(['podman', 'start', '--attach', name], stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    breach, path = None, None
    next_inspect = started
    try:
        with selectors.DefaultSelector() as selector:
            for stream, field in ((process.stdout, 'result_bytes'), (process.stderr, 'log_bytes')):
                os.set_blocking(stream.fileno(), False)
                selector.register(stream, selectors.EVENT_READ, field)
            while selector.get_map() or process.poll() is None:
                now = time.monotonic()
                if now - started >= limits['wall_seconds']:
                    breach = 'wall_time'
                    break
                if path is None and now >= next_inspect:
                    try:
                        path = cgroup_path(inspect(name, min(0.2, limits['wall_seconds']
                                                           - (now - started))))
                    except subprocess.TimeoutExpired:
                        pass
                    next_inspect = time.monotonic() + 0.1
                sample(path, measured)
                remaining = max(0, limits['wall_seconds'] - (time.monotonic() - started))
                for key, _ in selector.select(min(0.02, remaining)):
                    field = key.data
                    chunk = os.read(key.fd, min(65536, limits[field] + 1 - len(buffers[field])))
                    if not chunk:
                        selector.unregister(key.fileobj)
                        key.fileobj.close()
                        continue
                    buffers[field].extend(chunk)
                    if len(buffers[field]) > limits[field]:
                        breach = field
                        break
                if breach:
                    break
        measured['wall_s_max'] = time.monotonic() - started
    finally:
        sample(path, measured)
        # Close first: a stuck attach client cannot feed or block our cleanup.
        process.stdout.close()
        process.stderr.close()
        if breach or process.poll() is None:
            try:
                command('podman', 'kill', name)
            finally:
                try:
                    process.wait(timeout=0.5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
        else:
            process.wait()
        sample(path, measured)
        measured['result_bytes_max'] = len(buffers['result_bytes'])
        measured['log_bytes_max'] = len(buffers['log_bytes'])
    return bytes(buffers['result_bytes']), bytes(buffers['log_bytes']), breach, process.returncode


def remove_container(name, run_id):
    removed = empty = False
    try:
        command('podman', 'rm', '-f', name)
        removed = True
    except (OSError, subprocess.SubprocessError):
        pass
    finally:
        try:
            remaining = command('podman', 'ps', '-a', '-q', '--filter',
                                'label=stillalone.run=' + run_id)
            empty = not remaining.stdout.strip()
        except (OSError, subprocess.SubprocessError):
            pass
    return removed and empty


def run_unit(args, unit, image, limits, measured, results):
    name = 'sa-' + args.run_id + '-' + unit.name
    data, log, breach, state, attached_exit = b'', b'', None, {}, 0
    result = ('refused', 'limit_unavailable', None)
    try:
        command(*create_args(name, args.run_id, unit, image, limits))
        if effective_limits(inspect(name), limits):
            data, log, breach, attached_exit = attached(name, limits, measured)
            state = inspect(name).get('State', {})
            result = None
    except (OSError, ValueError, KeyError, TypeError, IndexError, subprocess.SubprocessError):
        result = ('refused', 'limit_unavailable', None)
    finally:
        # Includes create/inspect/start failures, and never relies on --rm.
        clean = remove_container(name, args.run_id)
        (results / (unit.name + '.log')).write_bytes(log[:limits['log_bytes']])
    if not clean:
        return 'refused', 'private_mounted', None
    if result:
        return result
    if breach == 'wall_time':
        return 'timeout', 'wall_time', None
    if state.get('OOMKilled'):
        return 'limit', 'memory', None
    if breach:
        return 'limit', breach, None
    exit_code = state.get('ExitCode')
    codes = {10: ('invalid', 'exit_code'), 11: ('invalid', 'no_result'),
             12: ('invalid', 'not_regular'), 13: ('limit', 'result_bytes')}
    if exit_code in codes:
        return *codes[exit_code], None
    if exit_code != 0 or attached_exit != 0:
        return 'invalid', 'exit_code', None
    valid = validate(data, unit.name, len(list(unit.glob('frame_*.jpg'))), limits['result_bytes'])
    if not valid.ok:
        return 'invalid', valid.reason, valid.path
    write_json(results / (unit.name + '.json'), valid.candidates)
    return None


def merge_measured(record, measured):
    for field, value in measured.items():
        old = record['measured'][field]
        if value is not None:
            maximum = value if old is None else max(old, value)
            record['measured'][field] = round(maximum, 4) if type(maximum) is float else maximum


def execute(args, record):
    try:
        kit = read_json(args.kit / 'kit.json')
        if not isinstance(kit, dict):
            kit = {}
    except (OSError, ValueError):
        kit = {}
    record['kit'] = kit.get('kit') if isinstance(kit.get('kit'), str) else None
    # Do not serialise malformed/non-finite limits into a refused record.
    record['limits'] = kit.get('limits') if limit_values_available(kit.get('limits')) else None
    entry, code = review_gate(args, record, kit)
    if code:
        failure(record, 'refused', code)
        return
    units = freeze_gate(args, record)
    if units is None:
        failure(record, 'refused', 'not_frozen')
        return
    if not limits_gate(record['limits']):
        failure(record, 'refused', 'limit_unavailable')
        return
    if not private_gate(args.private_uuid):
        failure(record, 'refused', 'private_mounted')
        return
    if not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_.-]*', args.run_id):
        failure(record, 'refused', 'not_frozen')
        return
    results = args.results or args.out.parent
    results.mkdir(mode=0o700, parents=True, exist_ok=True)
    image = build_entry(args.trusted_image, entry, args.set.parent)
    record['image']['entry'] = image
    for unit in units:
        if not private_gate(args.private_uuid):
            failure(record, 'refused', 'private_mounted', unit.name)
            return
        measured = dict.fromkeys(METRICS)
        try:
            result = run_unit(args, unit, image, record['limits'], measured, results)
        finally:
            merge_measured(record, measured)
        if result:
            status, code, path = result
            failure(record, status, code, unit.name, path)
            return
    record.update(status='ran', reason=None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('entry', 'review', 'set', 'kit', 'out'):
        parser.add_argument('--' + name, required=True, type=Path)
    for name in ('private-uuid', 'run-id', 'trusted-image'):
        parser.add_argument('--' + name, required=True)
    parser.add_argument('--results', type=Path)
    args = parser.parse_args()
    record = new_record(args)
    try:
        execute(args, record)
    except (OSError, ValueError, KeyError, TypeError, IndexError, subprocess.SubprocessError):
        failure(record, 'refused', 'limit_unavailable')
    write_json(args.out, record)
    return 0 if record['status'] == 'ran' else 1


if __name__ == '__main__':
    sys.exit(main())
