"""Fetch and verify the published practice originals, then pack each unit."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import sys
import time
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pack

USER_AGENT = 'Still Alone solar research/1.0'


def fetch(url):
    for attempt in range(3):
        try:
            request = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
            with urllib.request.urlopen(request, timeout=120) as response:
                return response.read()
        except OSError:
            if attempt == 2:
                raise
        finally:
            time.sleep(0.5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('outdir', type=Path)
    parser.add_argument('--cache', type=Path)
    args = parser.parse_args()
    rows = [json.loads(line) for line in Path(__file__).with_name('practice.jsonl').read_text().splitlines()]
    # The packed bytes every rebuild must give, on any machine (RULES.md).
    expected = dict(line.split('  ')[::-1] for line in
                    Path(__file__).with_name('practice.sha256').read_text().splitlines())
    packed_names = []
    for unit in dict.fromkeys(row['unit'] for row in rows):
        selected = [row for row in rows if row['unit'] == unit]
        packed = {}
        total = 0
        for name, row in zip(pack.frame_names(len(selected)), selected):
            cached = args.cache / row['day'] / row['file'] if args.cache else None
            data = cached.read_bytes() if cached and cached.is_file() else None
            if data is None or hashlib.sha256(data).hexdigest() != row['sha256']:
                data = fetch(row['url'])
            if len(data) != row['bytes'] or hashlib.sha256(data).hexdigest() != row['sha256']:
                raise ValueError('refused: original digest or byte count mismatch')
            if cached:
                cached.parent.mkdir(parents=True, exist_ok=True)
                cached.write_bytes(data)
            total += len(data)
            packed[name] = pack.encode(pack.load_original(io.BytesIO(data)))
        packed['times.json'] = pack.times_json(pack.frame_names(len(selected)),
                                               pack.hours([r['file'] for r in selected]))
        for name, data in packed.items():
            packed_names.append(f'{unit}/{name}')
            if expected.get(f'{unit}/{name}') != hashlib.sha256(data).hexdigest():
                raise ValueError(f'refused: packed digest differs from practice.sha256: {unit}/{name}')
        out = args.outdir / unit
        out.mkdir(parents=True, exist_ok=True)
        for name, data in packed.items():
            (out / name).write_bytes(data)
        print(unit, 'original_bytes', total, 'packed_bytes', sum(map(len, packed.values())),
              ' '.join(f'{name}={hashlib.sha256(data).hexdigest()}' for name, data in packed.items()))
    if sorted(packed_names) != sorted(expected):
        raise ValueError('refused: practice.sha256 lists other files')


if __name__ == '__main__':
    main()
