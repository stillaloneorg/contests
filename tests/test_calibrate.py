"""Calibration on the scoring machine (task 8.2, design D-14). Synthetic units only."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import unittest
from unittest import mock

from tests import helpers as h

GIB = 1 << 30
DAYS = ["p01", "p02", "p03", "p04", "p05"]
PROVISIONAL = dict(h.KIT["limits"])


def day(name, wall=60.0, frames=50, memory=GIB // 2, tasks=2, result=2000, log=300,
        status="ran", reason=None):
    return {"unit": name, "frames": frames, "status": status, "reason": reason,
            "measured": {"wall_s_max": wall, "cpu_s_max": wall * 0.9, "memory_peak_max": memory,
                         "tasks_peak_max": tasks, "result_bytes_max": result, "log_bytes_max": log}}


def five(**overrides):
    return [day(name, **overrides.get(name, {})) for name in DAYS]


class CalibrationRuleTests(unittest.TestCase):
    def decide(self, days, available=5 * GIB):
        from scorer import calibrate
        return calibrate.decide(days, DAYS, available, PROVISIONAL)

    def test_the_rules_of_d14_give_the_limits_to_freeze(self):
        """Mutations: headroom 1x instead of 2x; max instead of min; the 1.5 GiB reserve dropped;
        the smallest day used instead of the largest."""
        verdict, limits, reason = self.decide(five(p03={"memory": 600 << 20, "tasks": 3,
                                                        "result": 2500, "log": 400}))
        self.assertEqual((verdict, reason), ("PASS", None))
        self.assertEqual(limits, dict(PROVISIONAL, memory=1200 << 20, tasks=6,
                                      result_bytes=5000, log_bytes=800))
        # The provisional value caps the doubled figure.
        _, limits, _ = self.decide(five(p02={"memory": 1800 << 20, "tasks": 20,
                                             "result": 700000, "log": 600000}), available=7 * GIB)
        self.assertEqual(limits, dict(PROVISIONAL))
        # The idle available memory less 1.5 GiB caps it when it is the smallest.
        _, limits, _ = self.decide(five(p04={"memory": GIB}), available=3 * GIB)
        self.assertEqual(limits["memory"], 3 * GIB - 3 * GIB // 2)

    def test_the_memory_rule_stops_when_peak_and_reserve_exceed_available_memory(self):
        """Mutations: the reserve dropped; the comparison reversed; the first day's peak used."""
        self.assertEqual(self.decide(five(p01={"memory": GIB}), available=GIB * 5 // 2)[0], "PASS")
        verdict, limits, reason = self.decide(five(p05={"memory": GIB + 1}), available=GIB * 5 // 2)
        self.assertEqual((verdict, limits), ("STOP", None))
        self.assertIn("memory", reason)

    def test_the_wall_rule_scales_seconds_per_frame_to_110_frames(self):
        """Mutations: no scaling to 110 frames; the mean day used instead of the slowest;
        the 300 s wall limit moved."""
        verdict, limits, _ = self.decide(five(p02={"wall": 90.9}))
        self.assertEqual((verdict, limits["wall_seconds"]), ("PASS", 300))
        verdict, limits, reason = self.decide(five(p04={"wall": 91.0}))
        self.assertEqual((verdict, limits), ("STOP", None))
        self.assertIn("wall", reason)
        # A 100-frame day at 182 s is 200.2 s at 110 frames.
        self.assertEqual(self.decide(five(p01={"wall": 182.0, "frames": 100}))[0], "STOP")

    def test_a_day_skipped_or_not_ran_stops(self):
        """Mutations: fewer days accepted; a day out of order accepted; a failed day's figures used."""
        for days in (five()[:4], five()[1:], [five()[1], five()[0], *five()[2:]], five() + [day("p05")]):
            with self.subTest(days=[d["unit"] for d in days]):
                verdict, limits, reason = self.decide(days)
                self.assertEqual((verdict, limits), ("STOP", None))
                self.assertIn("days", reason)
        verdict, _, reason = self.decide(five(p03={"status": "timeout",
                                                   "reason": {"code": "wall_time"}}))
        self.assertEqual(verdict, "STOP")
        self.assertIn("p03", reason)
        self.assertIn("wall_time", reason)

    def test_a_figure_missing_stops(self):
        """Mutations: a missing figure ignored, or read as zero and doubled into a zero limit."""
        for field in day("p01")["measured"]:
            for value in (None, 0):
                with self.subTest(field=field, value=value):
                    days = five()
                    days[2]["measured"][field] = value
                    verdict, limits, reason = self.decide(days)
                    self.assertEqual((verdict, limits), ("STOP", None))
                    self.assertIn("p03", reason)
                    self.assertIn(field, reason)


class CalibrationCommandTests(unittest.TestCase):
    def fake_practice(self, work, cache):
        for index, name in enumerate(DAYS):
            h.make_unit(Path(work) / name, 3, 40 + index)

    def calibrate(self, root, env=None):
        from scorer import calibrate
        out = root / "calibration"
        uuid = root / "drive-uuid"
        uuid.write_text(h.DRIVE_UUID + "\n")
        stdout = io.StringIO()
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(calibrate, "fetch_practice", self.fake_practice))
            stack.enter_context(mock.patch.object(calibrate, "meminfo", lambda: {
                "MemTotal": 8 * GIB, "MemAvailable": 5 * GIB, "SwapTotal": 0, "SwapFree": 0}))
            stack.enter_context(mock.patch.object(calibrate, "numpy_runtime", lambda image: "runtime"))
            stack.enter_context(mock.patch.dict(os.environ, env or {}))
            stack.enter_context(contextlib.redirect_stdout(stdout))
            code = calibrate.main(["--trusted-image", h.IMAGE, "--out", str(out),
                                   "--drive-uuid", str(uuid), "--cache", str(root / "cache")])
        records = sorted(out.glob("*.json"))
        self.assertEqual(len(records), 1)
        self.assertEqual(sorted(p.name for p in out.iterdir()), [records[0].name])
        return code, stdout.getvalue(), h.read_json(records[0])

    def test_every_practice_day_runs_through_the_launcher_and_a_missing_figure_stops(self):
        """Mutations: a day skipped by the loop; a set the launcher refuses; a figure the
        launcher could not read (no cgroup under the fake Podman) passed as measured; the
        candidates' digest dropped, or taken of the log or record instead (task 8.2.1)."""
        with h.temporary_directory() as tmp:
            root = Path(tmp)
            code, out, record = self.calibrate(root, h.fake_environment(root))
            self.assertEqual(code, 1)
            self.assertEqual([d["unit"] for d in record["days"]], DAYS)
            self.assertEqual({d["status"] for d in record["days"]}, {"ran"}, record["days"])
            # The fake entry returns no candidates; run.py writes them as "[]\n".
            self.assertEqual({d["candidates_sha256"] for d in record["days"]},
                             {hashlib.sha256(b"[]\n").hexdigest()})
            self.assertEqual(record["days"][0]["day"], "20110701")
            self.assertEqual(record["verdict"], "STOP")
            self.assertIn("p01: cpu_s_max missing", record["reason"])
            self.assertTrue(out.startswith("STOP"), out)
            starts = [c for c in h.fake_log(h.fake_environment(root)) if c[:2] == ["podman", "start"]]
            self.assertEqual(len(starts), 5)

    def test_a_pass_prints_the_limits_to_freeze_and_records_every_figure(self):
        """Mutations: PASS printed without the limits; the record missing the host memory or
        numpy runtime; a day's figures left out of the record."""
        from scorer import calibrate
        seen = []

        def run_day(args, work, freeze_bytes, name, run_id):
            seen.append(name)
            return day(name)

        with h.temporary_directory() as tmp, mock.patch.object(calibrate, "run_day", run_day):
            root = Path(tmp)
            code, out, record = self.calibrate(root)
        self.assertEqual((code, seen), (0, DAYS))
        self.assertTrue(out.startswith("PASS"), out)
        self.assertEqual(json.loads(out.split("\n", 1)[1].rsplit("record:", 1)[0]), record["freeze"])
        self.assertEqual(record["freeze"]["memory"], GIB)
        self.assertEqual(record["host"]["MemAvailable"], 5 * GIB)
        self.assertEqual(record["numpy_runtime"], "runtime")
        self.assertEqual(record["provisional"], h.read_json(calibrate.KIT / "kit.json")["limits"])
        self.assertEqual([d["measured"] for d in record["days"]], [day(n)["measured"] for n in DAYS])


if __name__ == "__main__":
    unittest.main()
