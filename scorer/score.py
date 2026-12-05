"""Score validated candidates against private truth, outside the container."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import random


def _hits(candidate, track, tolerance):
    return sum(str(frame) in track and math.hypot(xy[0] - track[str(frame)][0],
                                                xy[1] - track[str(frame)][1]) <= tolerance
               for frame, xy in zip(candidate['frames'], candidate['xy']))


def score_set(key, candidates_by_unit, kit):
    per_unit, outcomes = {}, []
    count = aside = recovered = 0
    for unit in sorted(key):
        truth = key[unit]
        remaining = [c for c in candidates_by_unit[unit]
                     if not any(_hits(c, overlay['track'], kit['overlay']['tolerance_px'])
                                >= kit['overlay']['positions'] for overlay in truth['overlay'])]
        aside += len(candidates_by_unit[unit]) - len(remaining)
        found = 0
        for plant in truth['plants']:
            ok = any(_hits(c, plant['track'], kit['match']['tolerance_px'])
                     >= min(5, plant['length'] - 1) for c in remaining)
            outcomes.append((plant, ok))
            found += ok
        per_unit[unit] = {'r': found, 'c': len(remaining)}
        recovered += found
        count += len(remaining)

    def fraction(selected):
        return f'{sum(ok for plant, ok in selected)}/{len(selected)}'

    bins = {}
    for kind, field in (('brightness', 'amp_sigma'), ('length', 'length'), ('speed', 'speed_px_h')):
        bins[kind] = {}
        edges = kit['bins'][kind]
        for index, (lo, hi, label) in enumerate(edges):
            inclusive = kind == 'length' or (kind == 'brightness' and index == len(edges) - 1)
            selected = [(plant, ok) for plant, ok in outcomes if plant[field] >= lo and
                        (hi is None or (plant[field] <= hi if inclusive else plant[field] < hi))]
            bins[kind][label] = fraction(selected)
    for label, curved in (('curved', True), ('straight', False)):
        bins[label] = fraction([(plant, ok) for plant, ok in outcomes if plant['curved'] == curved])
    return {'units': len(key), 'plants': len(outcomes), 'recovered': recovered,
            'candidates': count, 'set_aside': aside,
            'score': round(recovered - kit['lambda'] * count / len(key), 4),
            'bins': bins, 'per_unit': per_unit}


def bootstrap(chal, champ, lam, resamples, seed, interval):
    result = {'champion': None, 'resamples': resamples, 'seed': seed,
              'interval': None, 'conclusion': 'no_champion'}
    if champ is None:
        return result
    if not chal or len(chal) != len(champ):
        raise ValueError('bootstrap requires paired non-empty units')
    rng = random.Random(seed)
    differences = []
    units = len(chal)
    for _ in range(resamples):
        cr = cc = rr = rc = 0
        for _ in range(units):
            index = rng.randrange(units)
            cr += chal[index][0]
            cc += chal[index][1]
            rr += champ[index][0]
            rc += champ[index][1]
        differences.append((cr - lam * cc / units) - (rr - lam * rc / units))
    differences.sort()
    bounds = [differences[math.ceil(round(p * resamples, 9)) - 1] for p in interval]
    result.update(interval=bounds, conclusion='replaces' if bounds[0] > 0 else 'retains')
    return result


def candidates_sha256(candidates_by_unit):
    data = json.dumps([[unit, candidates_by_unit[unit]] for unit in sorted(candidates_by_unit)],
                      sort_keys=True, separators=(',', ':')).encode('utf-8')
    return hashlib.sha256(data).hexdigest()


def _load_candidates(directory, key):
    return {unit: json.loads((directory / (unit + '.json')).read_bytes()) for unit in sorted(key)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--record', required=True, type=Path)
    parser.add_argument('--key', required=True, type=Path)
    parser.add_argument('--candidates', required=True, type=Path)
    parser.add_argument('--kit', required=True, type=Path)
    parser.add_argument('--champion', type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    original = args.record.read_bytes()
    record = json.loads(original)
    if record['status'] != 'ran':
        args.out.write_bytes(original)
        return
    key = json.loads(args.key.read_bytes())
    kit = json.loads((args.kit / 'kit.json').read_bytes())
    candidates = _load_candidates(args.candidates, key)
    scored = score_set(key, candidates, kit)
    per_unit = scored.pop('per_unit')
    champion = None
    if args.champion:
        champion = score_set(key, _load_candidates(args.champion, key), kit)['per_unit']
    chal = [(per_unit[u]['r'], per_unit[u]['c']) for u in sorted(key)]
    champ = [(champion[u]['r'], champion[u]['c']) for u in sorted(key)] if champion is not None else None
    settings = kit['bootstrap']
    boot = bootstrap(chal, champ, kit['lambda'], settings['resamples'], settings['seed'], settings['interval'])
    if champ is not None:
        # A saved-candidates directory has a reproducible identity without a run record.
        boot['champion'] = candidates_sha256(_load_candidates(args.champion, key))
        boot['interval'] = [round(value, 4) for value in boot['interval']]
    record.update(status='scored', reason=None, **scored,
                  candidates_sha256=candidates_sha256(candidates), bootstrap=boot)
    args.out.write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
