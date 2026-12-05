import copy
import errno
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import threading
import time
import unittest

from tests import helpers as h


def candidates_digest(candidates_by_unit):
    # Definition from interfaces.md, independent of scorer.score and its helpers.
    ordered = [[unit, candidates_by_unit[unit]] for unit in sorted(candidates_by_unit)]
    encoded = json.dumps(ordered, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def run_record(case):
    review = h.read_json(case["review"])
    return {"schema": "result.v1", "status": "ran", "reason": None,
            "kit": case["kit"]["kit"],
            "kit_sha256": h.sha((case["kitdir"] / "MANIFEST").read_bytes()),
            "scorer_commit": h.read_json(case["runner"] / "freeze.json")["scorer_commit"],
            "entry_sha256": review["entry_sha256"],
            "review": {"record_sha256": h.sha(case["review"].read_bytes()),
                       "model": review["model"], "model_version": review["model_version"]},
            "image": {"trusted": case["image"], "entry": "sha256:" + "2" * 64},
            "set_sha256": h.sha((case["runner"] / "set.json").read_bytes()),
            "limits": copy.deepcopy(case["kit"]["limits"]),
            "units": None, "plants": None, "recovered": None, "candidates": None,
            "set_aside": None, "score": None, "bins": None, "candidates_sha256": None,
            "bootstrap": None,
            "measured": {"wall_s_max": 0.0, "cpu_s_max": 0.0, "memory_peak_max": 0,
                         "tasks_peak_max": 0, "result_bytes_max": 0, "log_bytes_max": 0},
            "run_at": "2000-01-01T00:00:00Z"}


def observations(case):
    lines = (case["results"] / "u01.log").read_text().splitlines()
    return [json.loads(line.split("PROBE:", 1)[1]) for line in lines if "PROBE:" in line][-1]


PODMAN = h.podman_ready()


class SealedRunTests(unittest.TestCase):
    def assert_record(self, case, result):
        self.assertTrue(case["record"].is_file(), result.stderr)
        return h.read_json(case["record"])

    def assert_unscored(self, record):
        for name in ("units", "plants", "recovered", "candidates", "set_aside", "score",
                     "bins", "candidates_sha256", "bootstrap"):
            self.assertIsNone(record[name], name)

    def assert_no_calls(self, env, forbidden):
        calls = [line[1] for line in h.fake_log(env)
                 if isinstance(line, list) and line[0] == "podman"]
        self.assertFalse(set(calls) & set(forbidden), calls)

    def test_a_refused_entry_and_an_entry_changed_after_review_never_start(self):
        """A refused entry and an entry changed after review never start"""
        def review(case, **fields):
            value = h.read_json(case["review"])
            value.update(fields)
            h.write_json(case["review"], value)

        def empty_freeze(case):
            freeze_path = case["runner"] / "freeze.json"
            freeze = h.read_json(freeze_path)
            freeze["entries"] = []
            h.write_json(freeze_path, freeze)
            h.set_manifest(case["runner"], case["key"], h.sha(freeze_path.read_bytes()))

        def frame(case):
            return case["runner"] / "units/u01/frame_000.jpg"

        def symlinked(case):
            # Same bytes, so only the link check can refuse it.
            moved = case["root"] / "outside.jpg"
            frame(case).rename(moved)
            frame(case).symlink_to(moved)

        cases = [
            ("not_approved", "refused", lambda c: review(c, verdict="refused", reason_code="interface")),
            ("not_approved", "approved_with_code", lambda c: review(c, reason_code="network")),
            ("changed_after_review", "entry", lambda c: c["entry"].write_bytes(c["entry"].read_bytes() + b"\n")),
            ("not_frozen", "entry_not_frozen", empty_freeze),
            ("not_frozen", "tampered_frame", lambda c: frame(c).write_bytes(frame(c).read_bytes() + b"\0")),
            ("not_frozen", "extra_file", lambda c: (c["runner"] / "units/u01/extra.json").write_text("[]")),
            ("not_frozen", "symlinked_file", symlinked),
            ("not_frozen", "scorer_commit", None),
            ("not_frozen", "trusted_image", lambda c: c.update(image="sha256:" + "3" * 64)),
        ]
        for reason, name, change in cases:
            with self.subTest(case=name), h.temporary_directory() as tmp:
                case = h.gate_fixture(tmp, commit="0" * 40 if name == "scorer_commit" else None)
                if change:
                    change(case)
                env = h.fake_environment(tmp)
                record = self.assert_record(case, h.launch(case, env))
                self.assertEqual(record["status"], "refused")
                self.assertEqual(record["reason"]["code"], reason)
                self.assertIsNone(record["image"]["entry"])
                self.assert_unscored(record)
                self.assert_no_calls(env, {"build", "create", "run", "start"})

    def test_the_launcher_refuses_to_start_when_a_limit_is_unavailable_or_private_storage_is_mounted(self):
        """The launcher refuses to start when a limit is unavailable or private storage is mounted"""
        not_rootless = json.dumps({"host": {"security": {"rootless": False}, "cgroupVersion": "v2",
                                            "cgroupControllers": ["cpu", "memory", "pids"]}})
        before_start = {"build", "create", "run", "start"}
        for limits, overrides, reason, unit, forbidden in [
            ({"memory": None}, {}, "limit_unavailable", None, before_start),
            ({"tasks": 0}, {}, "limit_unavailable", None, before_start),
            ({"cpus": 2}, {}, "limit_unavailable", None, before_start),
            ({"wall_seconds": 301}, {}, "limit_unavailable", None, before_start),
            ({}, {"FAKE_PODMAN_INFO": not_rootless}, "limit_unavailable", None, before_start),
            ({}, {"FAKE_PODMAN_INSPECT_PIDS": "33"}, "limit_unavailable", "u01", {"run", "start"}),
            ({}, {"FAKE_FINDMNT_MOUNTED": "1"}, "private_mounted", None, before_start),
            ({}, {"uuid": "00000000-0000-0000-0000-000000000000"}, "private_mounted", None, before_start),
            ({}, {"uuid": "deadbeef"}, "private_mounted", None, before_start),
            ({}, {"FAKE_PODMAN_PS": "leftover\n"}, "private_mounted", None, before_start),
            # Checks: launch, u01, u02. The drive appears before u02's container.
            ({}, {"FAKE_FINDMNT_MOUNTED_FROM": "3"}, "private_mounted", "u02", set()),
        ]:
            with self.subTest(limits=limits, overrides=overrides), h.temporary_directory() as tmp:
                case = h.gate_fixture(tmp, limits=limits)
                overrides = dict(overrides)
                if "uuid" in overrides:
                    case["uuid"] = overrides.pop("uuid")
                if unit == "u02":
                    h.make_unit(case["runner"] / "units/u02", 2, 8)
                    h.set_manifest(case["runner"], case["key"],
                                   h.sha((case["runner"] / "freeze.json").read_bytes()))
                env = h.fake_environment(tmp, **overrides)
                record = self.assert_record(case, h.launch(case, env))
                self.assertEqual(record["status"], "refused")
                self.assertEqual(record["reason"]["code"], reason)
                self.assertEqual(record["reason"]["unit"], unit)
                self.assert_unscored(record)
                self.assert_no_calls(env, forbidden)
                if unit == "u02":
                    creates = [line for line in h.fake_log(env)
                               if isinstance(line, list) and line[:2] == ["podman", "create"]]
                    self.assertEqual(len(creates), 1, creates)
                    self.assertIn("sa-test-run-u01", creates[0])

    def test_flooding_the_result_or_either_log_stream_hits_the_byte_cap_before_parsing(self):
        """Flooding the result or either log stream hits the byte cap before parsing"""
        cap = 4096
        for origin in ("result", "entry_stdout", "entry_stderr"):
            with self.subTest(origin=origin), h.temporary_directory() as tmp:
                root = Path(tmp)
                entry = root / "flood.py"
                if origin == "result":
                    entry.write_text("from pathlib import Path; import sys\n"
                                     "Path(sys.argv[2]).write_bytes(b'!' * 4097)\n")
                    overrides = {"FAKE_PODMAN_STDOUT_BYTES": str(cap + 1)}
                    reason, stream = "result_bytes", "stdout"
                else:
                    fd = "1" if origin == "entry_stdout" else "2"
                    entry.write_text("import os\nwhile True: os.write(" + fd + ", b'!' * 4096)\n")
                    # The trusted collector redirects BOTH entry log streams to
                    # attach stderr. Fakes operate at this attachment boundary.
                    overrides = {"FAKE_PODMAN_STDERR_BYTES": "-1", "FAKE_LOG_ORIGIN": origin}
                    reason, stream = "log_bytes", "stderr"
                case = h.gate_fixture(root, entry, {"result_bytes": cap, "log_bytes": cap,
                                                    "wall_seconds": 5})
                env = h.fake_environment(root, **overrides)
                record = self.assert_record(case, h.launch(case, env))
                self.assertEqual(record["status"], "limit")
                self.assertEqual(record["reason"], {"code": reason, "unit": "u01", "path": None})
                self.assert_unscored(record)
                # Invalid '!' bytes would yield not_json if validation won the
                # race. A null schema path and a cap reason prove the cap path.
                reports = [line for line in h.fake_log(env) if isinstance(line, dict)
                           and line.get("event") == "stream" and line["stream"] == stream]
                self.assertEqual(len(reports), 1, h.fake_log(env))
                report = reports[0]
                self.assertGreater(report["written"], cap)
                self.assertLessEqual(report["written"], cap + 1 + report["pipe_buffer"])
                if origin != "result":
                    self.assertTrue(report["pipe_closed"])
                    self.assertEqual(report["origin"], origin)
                measured = record["measured"]
                field = "result_bytes_max" if origin == "result" else "log_bytes_max"
                self.assertLessEqual(measured[field], cap + 1)
                self.assertFalse((case["results"] / "u01.json").exists())

    def probe_case(self, root, name, limits=None, replacements=()):
        entry = Path(root) / "probe.py"
        text = (h.ROOT / "tests/probes" / (name + ".py")).read_text()
        for old, new in replacements:
            self.assertIn(old, text)
            text = text.replace(old, new)
        entry.write_text(text)
        image = h.trusted_image()
        case = h.gate_fixture(root, entry, limits, image)
        self.addCleanup(h.command, "podman", "rm", "-f", "--filter",
                        "label=stillalone.run=" + case["run_id"])
        return case

    def assert_teardown(self, case):
        result = h.command("podman", "ps", "-a", "-q", "--filter",
                           "label=stillalone.run=" + case["run_id"])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "")

    @unittest.skipUnless(PODMAN, h.SKIP)
    def test_an_approved_test_entry_cannot_reach_the_network(self):
        """An approved test entry cannot reach the network"""
        with h.temporary_directory() as tmp, socket.socket() as peer:
            peer.bind(("0.0.0.0", 0))
            peer.listen(4)
            peer.settimeout(1)
            port = peer.getsockname()[1]
            image = h.trusted_image()
            # A host-network control container proves this exact host listener
            # is reachable. It chooses a non-loopback local address without
            # sending a packet to an external service.
            script = ("import socket; s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); "
                      "s.connect(('192.0.2.1',9)); ip=s.getsockname()[0]; "
                      f"c=socket.create_connection((ip,{port}),timeout=2); "
                      "c.close(); print(ip)")
            control = h.command("podman", "run", "--rm", "--pull=never", "--network=host",
                                image, "python", "-c", script)
            self.assertEqual(control.returncode, 0, control.stderr)
            connection, _ = peer.accept()
            connection.close()
            ip = control.stdout.strip()
            self.assertNotEqual(ip, "127.0.0.1")
            case = self.probe_case(tmp, "network", replacements=[
                ('"REPLACE_PEER"', repr(ip)), ("12345  # REPLACE_PORT", str(port))])
            record = self.assert_record(case, h.launch(case))
            self.assertEqual(record["status"], "ran")
            seen = observations(case)
            self.assertTrue(seen["connect_failed"])
            self.assertIn(seen["errno"], (errno.ENETUNREACH, errno.EHOSTUNREACH))
            self.assertTrue(seen["dns_failed"])
            with self.assertRaises(socket.timeout):
                peer.accept()
            self.assert_teardown(case)

    @unittest.skipUnless(PODMAN, h.SKIP)
    def test_the_input_mount_and_paths_outside_disposable_scratch_reject_writes(self):
        """The input mount and paths outside disposable scratch reject writes"""
        with h.temporary_directory() as tmp:
            case = self.probe_case(tmp, "writes")
            before = {p.relative_to(case["runner"]): h.sha(p.read_bytes())
                      for p in (case["runner"] / "units").rglob("*") if p.is_file()}
            record = self.assert_record(case, h.launch(case))
            self.assertEqual(record["status"], "ran")
            seen = observations(case)
            self.assertTrue(seen.pop("out_writable"))
            self.assertGreaterEqual(len(seen), 20)
            self.assertTrue(all(seen.values()), seen)
            after = {p.relative_to(case["runner"]): h.sha(p.read_bytes())
                     for p in (case["runner"] / "units").rglob("*") if p.is_file()}
            self.assertEqual(after, before)
            self.assert_teardown(case)

    @unittest.skipUnless(PODMAN, h.SKIP)
    def test_the_entry_cannot_read_the_dummy_key_or_the_original_unit(self):
        """The entry cannot read the dummy key or the original unit"""
        with h.temporary_directory() as tmp:
            root = Path(tmp)
            private = root / "dummy-private"
            h.write_json(private / "key.json", {"dummy": True})
            h.make_unit(private / "original", 2, 5)
            home = root / "runner-home"
            h.write_json(home / "marker.json", {"dummy_home": True})
            paths = [str(private / "key.json"), str(private / "original/frame_000.jpg"),
                     str(home / "marker.json")]
            case = self.probe_case(root, "reads", replacements=[
                ("[]  # REPLACE_HOST_PATHS", repr(paths))])
            record = self.assert_record(case, h.launch(case))
            self.assertEqual(record["status"], "ran")
            seen = observations(case)
            self.assertEqual(seen["blocked"], {path: True for path in paths})
            self.assertEqual(set(seen["mtimes"]), {0})
            mounts = [line.split() for line in seen["mounts"].splitlines()]
            inputs = [parts for parts in mounts if parts[4].startswith("/in/")]
            self.assertEqual(len(inputs), 1)
            self.assertEqual(inputs[0][4], "/in/u01")
            self.assertIn("ro", inputs[0][5].split(","))
            out = [parts for parts in mounts if parts[4] == "/out"]
            self.assertEqual(len(out), 1)
            self.assertIn("rw", out[0][5].split(","))
            for parts in mounts:
                target, flags = parts[4], parts[5].split(",")
                # Kernel pseudo-filesystems are present but not host-data binds.
                runtime_files = {"/etc/hosts", "/etc/hostname", "/etc/resolv.conf",
                                 "/run/.containerenv"}
                if (target not in runtime_files
                        and (target == "/" or not target.startswith(("/proc", "/sys", "/dev")))):
                    if target != "/out":
                        self.assertIn("ro", flags, parts)
            for path in paths:
                self.assertNotIn(path, seen["mounts"])
            self.assert_teardown(case)

    @unittest.skipUnless(PODMAN, h.SKIP)
    def test_the_process_ceiling_stops_excess_children_and_teardown_leaves_none_running(self):
        """The process ceiling stops excess children and teardown leaves none running"""
        with h.temporary_directory() as tmp:
            case = self.probe_case(tmp, "processes", {"wall_seconds": 10})
            done = threading.Event()
            host_processes = {}

            def monitor():
                while not done.wait(0.05):
                    containers = h.command("podman", "ps", "-q", "--filter",
                                           "label=stillalone.run=" + case["run_id"])
                    for container in containers.stdout.split():
                        top = h.command("podman", "top", container, "hpid")
                        for line in top.stdout.splitlines()[1:]:
                            if line.strip().isdigit():
                                pid = int(line.strip())
                                stat = Path(f"/proc/{pid}/stat")
                                try:
                                    host_processes[pid] = stat.read_text().rsplit(")", 1)[1].split()[19]
                                except FileNotFoundError:
                                    pass

            observer = threading.Thread(target=monitor)
            observer.start()
            try:
                result = h.launch(case)
            finally:
                done.set()
                observer.join(timeout=15)
            self.assertFalse(observer.is_alive())
            record = self.assert_record(case, result)
            self.assertEqual(record["status"], "ran")
            seen = observations(case)
            self.assertTrue(seen["creation_failed"])
            self.assertGreater(seen["children"], 0)
            self.assertGreater(seen["threads"], 0)
            self.assertLessEqual(seen["tasks"], case["kit"]["limits"]["tasks"])
            measured = record["measured"]["tasks_peak_max"]
            self.assertIsNotNone(measured, "pids.current must be measured on the probe host")
            self.assertLessEqual(measured, case["kit"]["limits"]["tasks"])
            self.assertTrue(host_processes, "Host PID observer saw no process")
            for pid, start_time in host_processes.items():
                stat = Path(f"/proc/{pid}/stat")
                if stat.exists():
                    self.assertNotEqual(stat.read_text().rsplit(")", 1)[1].split()[19], start_time,
                                        f"run process {pid} survived teardown")
            self.assert_teardown(case)

    @unittest.skipUnless(PODMAN, h.SKIP)
    def test_cpu_stays_within_quota_and_an_over_time_entry_is_terminated(self):
        """CPU stays within quota and an over-time entry is terminated"""
        with h.temporary_directory() as tmp:
            case = self.probe_case(tmp, "cpu", {"wall_seconds": 5, "cpus": 0.5})
            record = self.assert_record(case, h.launch(case))
            self.assertEqual(record["status"], "timeout")
            self.assertEqual(record["reason"]["code"], "wall_time")
            self.assert_unscored(record)
            seen = observations(case)
            self.assertEqual(seen["threads_requested"], 4)
            measured = record["measured"]
            self.assertIsNotNone(measured["cpu_s_max"], "cpu.stat must be measured on the probe host")
            self.assertGreater(measured["cpu_s_max"], 0)
            self.assertGreaterEqual(measured["wall_s_max"], 5)
            self.assertLessEqual(measured["wall_s_max"], 6)
            self.assertLessEqual(measured["cpu_s_max"], 0.5 * measured["wall_s_max"] * 1.1)
            self.assert_teardown(case)

    @unittest.skipUnless(PODMAN, h.SKIP)
    def test_the_memory_ceiling_terminates_an_over_limit_entry_without_a_score(self):
        """The memory ceiling terminates an over-limit entry without a score"""
        with h.temporary_directory() as tmp:
            case = self.probe_case(tmp, "memory", {"memory": 256 * 1024**2, "wall_seconds": 10})
            record = self.assert_record(case, h.launch(case))
            self.assertEqual(record["status"], "limit")
            self.assertEqual(record["reason"]["code"], "memory")
            self.assert_unscored(record)
            self.assertTrue(observations(case)["allocation_started"])
            self.assert_teardown(case)

    def test_replaying_the_frozen_fixture_reproduces_its_score_and_safe_result_fields(self):
        """Replaying the frozen fixture reproduces its score and safe result fields"""
        with h.temporary_directory() as tmp:
            root = Path(tmp)
            # A fixed dummy binding keeps the saved re-score record reproducible
            # without storing its own commit or an image id in expected.json.
            case = h.gate_fixture(root, h.FIXTURE / "entry/detect.py", fixture_units=True,
                                  commit="0" * 40)
            expected = h.read_json(h.FIXTURE / "expected.json")
            candidates = {}
            saved = root / "validated"
            for unit in ("u01", "u02", "u03"):
                raw = h.read_json(h.FIXTURE / "candidates" / (unit + ".json"))
                self.assertEqual(raw["day"], unit)
                candidates[unit] = raw["candidates"]
                # score.py consumes validated LISTS; fixture files retain the
                # detector's real, complete output objects.
                h.write_json(saved / (unit + ".json"), raw["candidates"])
                reproduced = root / (unit + ".raw.json")
                detect = h.command(h.PYTHON, h.FIXTURE / "entry/detect.py",
                                   case["runner"] / "units" / unit, reproduced)
                self.assertEqual(detect.returncode, 0, detect.stderr)
                self.assertEqual(reproduced.read_bytes(),
                                 (h.FIXTURE / "candidates" / (unit + ".json")).read_bytes())
            self.assertEqual(candidates_digest(candidates), expected["candidates_sha256"])
            record = run_record(case)
            h.write_json(case["record"], record)
            rescored = root / "scored.json"
            result = h.python("scorer/score.py", "--record", case["record"], "--key", case["key"],
                              "--candidates", saved, "--kit", case["kitdir"], "--out", rescored)
            self.assertEqual(result.returncode, 0, result.stderr)
            actual = h.read_json(rescored)
            self.assertEqual(list(actual), list(record), "result.v1 keys and their order")
            for name, value in expected.items():
                self.assertEqual(actual[name], value, name)
            self.assertNotIn("per_unit", actual)
            self.assertEqual(actual["candidates_sha256"], candidates_digest(candidates))

            # The entry step stages copies of the non-secret files only and
            # refuses to start while the private drive is mounted (385b).
            fake_drive = root / "fake-drive"
            shutil.copytree(case["runner"], fake_drive)
            shutil.copyfile(case["key"], fake_drive / "key.json")
            (fake_drive / "seed").write_text("0" * 32 + "\n")
            (fake_drive / "entries").mkdir()
            (fake_drive / "reviews").mkdir()
            shutil.copyfile(case["entry"], fake_drive / "entries" / (record["entry_sha256"] + ".py"))
            shutil.copyfile(case["review"],
                            fake_drive / "reviews" / (record["review"]["record_sha256"] + ".json"))
            for kind in ("trusted", "entry"):
                (fake_drive / (kind + ".oci")).write_bytes(b"not an archive")
            handoff = root / "fake-handoff"
            staged = h.python("scorer/replay.py", "stage", case["record"], fake_drive, handoff)
            self.assertEqual((staged.returncode, staged.stdout), (0, "staged\n"), staged.stderr)
            secrets = {(fake_drive / name).read_bytes() for name in ("key.json", "seed")}
            staged_files = [p for p in handoff.rglob("*") if p.is_file()]
            self.assertTrue(staged_files)
            for path in staged_files:
                self.assertNotIn(path.name, {"key.json", "seed", "record.json"})
                self.assertNotIn(path.read_bytes(), secrets)
            for name, uuid, overrides in (
                    ("mounted", h.DRIVE_UUID, {"FAKE_FINDMNT_MOUNTED": "1"}),
                    ("all-zero UUID", "00000000-0000-0000-0000-000000000000", {})):
                with self.subTest(drive=name):
                    env = h.fake_environment(root / name, **overrides)
                    (root / name).mkdir()
                    refused = h.python("scorer/replay.py", "run", handoff, root / name / "results",
                                       "--private-uuid", uuid, env=env)
                    self.assertEqual((refused.returncode, refused.stdout),
                                     (1, "refused: private_mounted\n"), refused.stderr)
                    self.assert_no_calls(env, {"load", "build", "create", "run", "start"})
                    self.assertFalse((root / name / "results").exists())
            # A results folder holding anything (a stale record, old candidates) is refused.
            stale = root / "stale-results"
            stale.mkdir()
            h.write_json(stale / "record.json", dict(record, status="ran"))
            (root / "stale-env").mkdir()
            env = h.fake_environment(root / "stale-env")
            refused = h.python("scorer/replay.py", "run", handoff, stale, "--private-uuid", h.DRIVE_UUID,
                               env=env)
            self.assertEqual((refused.returncode, refused.stdout), (1, "refused: results\n"), refused.stderr)
            self.assert_no_calls(env, {"load", "build", "create", "run", "start"})
            if not PODMAN:
                self.skipTest(h.SKIP + "; saved-candidate re-score and drive refusal passed")

            # Bind the live commit and image at invocation, then create the
            # private drive alone that replay consumes after runner clean-up.
            image = h.trusted_image()
            live = h.gate_fixture(root / "live", h.FIXTURE / "entry/detect.py", image=image,
                                  fixture_units=True, kit_source=h.ROOT / "kits/solar-m061")
            ran = self.assert_record(live, h.launch(live))
            self.assertEqual(ran["status"], "ran")
            live_scored = root / "live-scored.json"
            score = h.python("scorer/score.py", "--record", live["record"], "--key", live["key"],
                             "--candidates", live["results"], "--kit", live["kitdir"],
                             "--out", live_scored)
            self.assertEqual(score.returncode, 0, score.stderr)
            live_record = h.read_json(live_scored)
            bound = dict(expected, scorer_commit=h.current_commit(), image=ran["image"])
            # set.sha256 transitively includes freeze's commit and image. It
            # necessarily needs the same invocation binding as those fields.
            bound["set_sha256"] = h.sha((live["runner"] / "set.json").read_bytes())
            # Offline replay locates the released kit in the clean clone. Its
            # manifest includes release code absent from the small re-score kit.
            bound["kit_sha256"] = h.sha((live["kitdir"] / "MANIFEST").read_bytes())
            for name, value in bound.items():
                self.assertEqual(live_record[name], value, name)
            drive = root / "drive"
            shutil.copytree(live["runner"], drive)
            shutil.copyfile(live["key"], drive / "key.json")
            shutil.copytree(live["results"], drive / "candidates")
            entry_sha = live_record["entry_sha256"]
            review_sha = live_record["review"]["record_sha256"]
            (drive / "entries").mkdir()
            (drive / "reviews").mkdir()
            shutil.copyfile(live["entry"], drive / "entries" / (entry_sha + ".py"))
            shutil.copyfile(live["review"], drive / "reviews" / (review_sha + ".json"))
            for kind, image_id in live_record["image"].items():
                archive = h.command("podman", "save", "--format", "oci-archive", "-o",
                                    drive / (kind + ".oci"), image_id)
                self.assertEqual(archive.returncode, 0, archive.stderr)
            # Only this test's disposable runner copy is removed.
            shutil.rmtree(live["runner"])
            audit_dir = root / "audit-bin"
            audit_dir.mkdir()
            audit_log = root / "real-podman.jsonl"
            real_podman = shutil.which("podman")
            wrapper = audit_dir / "podman"
            wrapper.write_text(
                "#!" + h.PYTHON + "\nimport json, os, sys\n"
                "with open(" + repr(str(audit_log)) + ", 'a') as log:\n"
                "    log.write(json.dumps(sys.argv[1:]) + '\\n')\n"
                "os.execv(" + repr(real_podman) + ", [" + repr(real_podman) + ", *sys.argv[1:]])\n")
            wrapper.chmod(0o755)
            audit_env = {"PATH": str(audit_dir) + os.pathsep + os.environ.get("PATH", "")}
            handoff, results = root / "handoff", root / "replay-results"
            staged = h.python("scorer/replay.py", "stage", live_scored, drive, handoff, env=audit_env)
            self.assertEqual(staged.stdout, "staged\n", staged.stderr)
            rerun = h.python("scorer/replay.py", "run", handoff, results,
                             "--private-uuid", h.DRIVE_UUID, env=audit_env, timeout=300)
            self.assertEqual((rerun.returncode, rerun.stdout), (0, "ran: ran\n"), rerun.stderr)
            calls = [json.loads(line) for line in audit_log.read_text().splitlines()]
            self.assertEqual(sum(call[0] == "create" for call in calls), 3, calls)
            self.assertEqual(sum(call[0] == "start" for call in calls), 3, calls)
            # No container argument names the drive: the entry saw staged copies only.
            self.assertNotIn(str(drive), json.dumps(calls))
            self.assert_teardown(live)
            scored = h.python("scorer/replay.py", "score", live_scored, drive, results,
                              env=audit_env, timeout=300)
            self.assertEqual((scored.returncode, scored.stdout), (0, "equal\n"), scored.stderr)
            self.assertEqual(len(audit_log.read_text().splitlines()), len(calls),
                             "the scoring step runs no container")
            changed = root / "changed-record.json"
            h.write_json(changed, dict(live_record, score=live_record["score"] + 1))
            mismatch = h.python("scorer/replay.py", "score", changed, drive, results, timeout=300)
            self.assertNotEqual(mismatch.returncode, 0)
            self.assertIn("score", mismatch.stdout + mismatch.stderr)
