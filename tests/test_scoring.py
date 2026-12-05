import copy
import json
import os
from pathlib import Path
import random
import subprocess
import unittest

from tests import helpers as h


class ScoringTests(unittest.TestCase):
    def test_a_linked_file_invalid_schema_or_truncated_result_yields_no_score(self):
        """A linked file, invalid schema or truncated result yields no score"""
        from scorer import validate

        # Run collect in a subprocess: a broken FIFO implementation must fail
        # promptly instead of hanging the test runner at an unbounded open().
        with h.temporary_directory() as tmp:
            root = Path(tmp)
            valid = root / "valid.json"
            valid.write_bytes(b'{"day":"u01","candidates":[]}')
            target = root / "target.json"
            target.write_bytes(valid.read_bytes())
            (root / "symbolic.json").symlink_to(target)
            os.link(valid, root / "hard.json")
            os.mkfifo(root / "pipe.json")
            for name in ("symbolic.json", "hard.json", "pipe.json"):
                with self.subTest(file=name):
                    try:
                        result = h.command(h.PYTHON, "-c",
                            "from sealed.entry import collect; import sys; "
                            "code, data = collect(sys.argv[1], 4096); "
                            "assert code == 12, (code, data); assert not data",
                            root / name, timeout=3)
                    except subprocess.TimeoutExpired:
                        self.fail("Collector blocked on " + name)
                    self.assertEqual(result.returncode, 0, result.stderr)

        candidate = h.candidate(h.track())
        base = {"day": "u01", "candidates": [candidate]}
        unknown = dict(base, zz_secret_field="entrant text")
        short = copy.deepcopy(base)
        short["candidates"][0]["xy"].pop()
        nan = copy.deepcopy(base)
        nan["candidates"][0]["score"] = float("nan")
        cases = [(json.dumps(unknown).encode(), "unknown_field", "$"),
                 (json.dumps(short).encode(), "xy_length", "$.candidates[0].xy"),
                 (json.dumps(nan).encode(), "non_finite", None),
                 (b'{"day":"u01","candidates":[', "not_json", None)]
        for data, reason, path in cases:
            with self.subTest(reason=reason):
                result = validate.validate(data, "u01", 12, 4096)
                self.assertFalse(result.ok)
                self.assertFalse(result.candidates)
                self.assertEqual(result.reason, reason)
                self.assertIn(result.reason, validate.REASONS)
                if path is not None:
                    self.assertEqual(result.path, path)
                # Inspect all returned fields, not just the reason string.
                safe = {"ok": result.ok, "candidates": result.candidates,
                        "reason": result.reason, "path": result.path}
                self.assertNotIn("zz_secret_field", json.dumps(safe))
                self.assertNotIn("zz_secret_field", repr(result))
                if hasattr(result, "__dict__"):
                    self.assertNotIn("zz_secret_field", repr(vars(result)))

    def test_empty_output_candidates_score_correctly_on_a_plant_free_unit(self):
        """Empty output candidates score correctly on a plant-free unit"""
        from scorer import score, validate

        plants = [h.plant(50 + 70 * i) for i in range(4)]
        key = {"u01": {"planted": True, "frames": 12, "plants": plants, "overlay": []},
               "u02": {"planted": False, "frames": 12, "plants": [], "overlay": []}}
        empty = validate.validate(b'{"day":"u02","candidates":[]}', "u02", 12, 4096)
        self.assertTrue(empty.ok)
        self.assertEqual(empty.candidates, [])
        candidates = [h.candidate(p["track"]) for p in plants[:2]]
        candidates.append(h.candidate(h.track(400, 400)))
        result = score.score_set(key, {"u01": candidates, "u02": empty.candidates}, h.KIT)
        self.assertEqual((result["units"], result["plants"], result["recovered"],
                          result["candidates"], result["set_aside"]), (2, 4, 2, 3, 0))
        self.assertEqual(result["per_unit"]["u02"], {"r": 0, "c": 0})
        self.assertEqual(result["score"], 1.25)

    def test_duplicate_plant_matches_earn_one_recovery_and_each_incurs_the_candidate_cost(self):
        """Duplicate plant matches earn one recovery and each incurs the candidate cost"""
        from scorer import score

        plant = h.plant(length=5)
        key = {"u01": {"planted": True, "frames": 12, "plants": [plant], "overlay": []}}
        # Four positions exactly 2 px away exercise the inclusive Euclidean
        # threshold and min(5, length - 1), without needing a full-length match.
        match = h.candidate({str(i): [100.0 + i, 102.0] for i in range(4)})
        result = score.score_set(key, {"u01": [copy.deepcopy(match) for _ in range(3)]}, h.KIT)
        self.assertEqual(result["recovered"], 1)
        self.assertEqual(result["candidates"], 3)
        self.assertEqual(result["set_aside"], 0)
        self.assertEqual(result["score"], -0.5)
        self.assertEqual(result["bins"]["brightness"]["2-3"], "1/1")
        self.assertEqual(result["bins"]["length"]["5-7"], "1/1")
        self.assertEqual(result["bins"]["speed"]["<5"], "1/1")
        self.assertEqual(result["bins"]["straight"], "1/1")

    def test_a_candidate_on_a_known_object_is_neither_a_recovery_nor_a_charge(self):
        """A candidate on a known object is neither a recovery nor a charge"""
        from scorer import score

        plant = h.plant()
        overlay = {"object": "dummy", "track": h.track(200, 200)}
        key = {"u01": {"planted": True, "frames": 12, "plants": [plant],
                        "overlay": [overlay]}}
        # Exactly three positions, at the inclusive 8 px boundary.
        known = h.candidate({str(i): [200.0 + i, 208.0] for i in range(3)})
        found = h.candidate(plant["track"])
        result = score.score_set(key, {"u01": [known, found]}, h.KIT)
        self.assertEqual((result["recovered"], result["candidates"], result["set_aside"]), (1, 1, 1))
        self.assertEqual(result["score"], 0.5)
        aside_only = score.score_set(key, {"u01": [known]}, h.KIT)
        self.assertEqual((aside_only["recovered"], aside_only["candidates"], aside_only["score"]),
                         (0, 0, 0.0))
        # A plant on a known object's path: the candidate is set aside before matching.
        on_both = {"u01": dict(key["u01"], overlay=[{"object": "dummy", "track": plant["track"]}])}
        shadowed = score.score_set(on_both, {"u01": [found]}, h.KIT)
        self.assertEqual((shadowed["recovered"], shadowed["candidates"], shadowed["set_aside"]),
                         (0, 0, 1))

    def test_an_inconclusive_bootstrap_retains_the_champion(self):
        """An inconclusive bootstrap retains the champion"""
        from scorer import score

        chal = [(0 if i < 5 else 2000, 2**i) for i in range(12)]
        champ = [(1000, 0) for _ in chal]
        self.assertGreater(sum(r for r, c in chal) - 0.5 * sum(c for r, c in chal) / 12,
                           sum(r for r, c in champ))
        # Independent, explicit paired resampling; do not call scorer helpers.
        rng = random.Random(31)
        differences = []
        for _ in range(10000):
            cr = cc = rr = rc = 0
            for _ in range(len(chal)):
                index = rng.randrange(len(chal))
                cr += chal[index][0]
                cc += chal[index][1]
                rr += champ[index][0]
                rc += champ[index][1]
            differences.append((cr - 0.5 * cc / len(chal)) - (rr - 0.5 * rc / len(chal)))
        differences.sort()
        self.assertNotEqual(differences[249], differences[250], "Fixture must catch rank + 1")
        result = score.bootstrap(chal, champ, 0.5, 10000, 31, [0.025, 0.975])
        self.assertEqual(result["interval"][0], differences[249])
        self.assertEqual(result["interval"][1], differences[9749])
        self.assertLessEqual(result["interval"][0], 0)
        self.assertEqual(result["conclusion"], "retains")
        self.assertEqual((result["resamples"], result["seed"]), (10000, 31))
        self.assertEqual(result, score.bootstrap(chal, champ, 0.5, 10000, 31, [0.025, 0.975]))
        win = score.bootstrap([(2, 1)] * 4, [(1, 1)] * 4, 0.5, 10000, 31, [0.025, 0.975])
        self.assertEqual(win["interval"], [4.0, 4.0])
        self.assertEqual(win["conclusion"], "replaces")
