"""Validate capped entry bytes without retaining entrant text on failure."""
from collections import namedtuple
import json
import math

Result = namedtuple('Result', 'ok candidates reason path')
REASONS = ('too_large', 'not_utf8', 'not_json', 'duplicate_key', 'non_finite',
           'not_object', 'missing_field', 'unknown_field', 'wrong_day', 'wrong_type',
           'empty_frames', 'frame_order', 'frame_range', 'xy_length', 'xy_range')


def validate(data, unit, n_frames, result_bytes):
    def fail(reason, path='$'):
        return Result(False, [], reason, path)

    if len(data) > result_bytes:
        return fail('too_large')
    try:
        text = data.decode('utf-8')
    except UnicodeDecodeError:
        return fail('not_utf8')

    def pairs(items):
        obj = {}
        for key, value in items:
            if key in obj:
                raise ValueError('duplicate_key')
            obj[key] = value
        return obj

    def constant(_):
        raise ValueError('non_finite')

    def finite_float(text):
        value = float(text)
        if not math.isfinite(value):
            raise ValueError('non_finite')
        return value

    try:
        obj = json.loads(text, object_pairs_hook=pairs, parse_constant=constant,
                         parse_float=finite_float)
    except json.JSONDecodeError:
        return fail('not_json')
    except ValueError as error:
        return fail(str(error) if str(error) in ('duplicate_key', 'non_finite') else 'not_json')
    except RecursionError:
        return fail('not_json')
    if not isinstance(obj, dict):
        return fail('not_object')
    for field in ('day', 'candidates'):
        if field not in obj:
            return fail('missing_field', '$.' + field)
    if set(obj) != {'day', 'candidates'}:
        return fail('unknown_field')
    if obj['day'] != unit:
        return fail('wrong_day', '$.day')
    if not isinstance(obj['candidates'], list):
        return fail('wrong_type', '$.candidates')
    for i, candidate in enumerate(obj['candidates']):
        path = f'$.candidates[{i}]'
        if not isinstance(candidate, dict):
            return fail('not_object', path)
        for field in ('frames', 'xy', 'score'):
            if field not in candidate:
                return fail('missing_field', path + '.' + field)
        if set(candidate) != {'frames', 'xy', 'score'}:
            return fail('unknown_field', path)
        frames, xy = candidate['frames'], candidate['xy']
        if not isinstance(frames, list):
            return fail('wrong_type', path + '.frames')
        if not frames:
            return fail('empty_frames', path + '.frames')
        for j, frame in enumerate(frames):
            fp = path + f'.frames[{j}]'
            if type(frame) is not int:
                return fail('wrong_type', fp)
            if j and frame <= frames[j - 1]:
                return fail('frame_order', fp)
            if not 0 <= frame < n_frames:
                return fail('frame_range', fp)
        if not isinstance(xy, list):
            return fail('wrong_type', path + '.xy')
        if len(xy) != len(frames):
            return fail('xy_length', path + '.xy')
        for j, point in enumerate(xy):
            xp = path + f'.xy[{j}]'
            if not isinstance(point, list):
                return fail('wrong_type', xp)
            if len(point) != 2:
                return fail('xy_length', xp)
            for k, number in enumerate(point):
                if type(number) not in (int, float):
                    return fail('wrong_type', xp + f'[{k}]')
                if not 0 <= number < 512:
                    return fail('xy_range', xp + f'[{k}]')
        if type(candidate['score']) not in (int, float):
            return fail('wrong_type', path + '.score')
    return Result(True, obj['candidates'], None, None)
