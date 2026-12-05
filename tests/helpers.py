"""Test data and command fixtures, independent of scorer implementation."""

import copy
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PYTHON = sys.executable
FIXTURE = ROOT / "tests/fixture"
IMAGE = "sha256:" + "1" * 64
SKIP = "not run: no rootless Podman with cgroup v2"
KIT = {
    "kit": "solar-m061",
    "unit": {"frame_px": 512, "frame_name": "frame_NNN.jpg", "times": "times.json",
             "min_frames": 50, "jpeg_quality": 95, "blank": {"rows_from": 480, "cols_to": 190}},
    "match": {"positions": "min(5, length - 1)", "tolerance_px": 2.0},
    "lambda": 0.5,
    "overlay": {"positions": 3, "tolerance_px": 8.0, "plant_clearance_px": 15.0},
    "bins": {"brightness": [[2, 3, "2-3"], [3, 4, "3-4"], [4, 6, "4-6"]],
             "length": [[5, 7, "5-7"], [8, 10, "8-10"], [11, 15, "11-15"]],
             "speed": [[0, 5, "<5"], [5, 20, "5-20"], [20, None, ">=20"]]},
    "make_up": "at least as many units plant-free as planted", "excluded_days": [],
    "bootstrap": {"resamples": 10000, "seed": 31, "interval": [0.025, 0.975]},
    "limits": {"cpus": 1.0, "wall_seconds": 300, "tasks": 32, "memory": 3221225472,
               "scratch_bytes": 67108864, "result_bytes": 1048576, "log_bytes": 1048576,
               "entry_bytes": 262144},
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def read_json(path):
    return json.loads(Path(path).read_bytes())


def temporary_directory():
    # Keep even temporary test artefacts within the authorised repository.
    return tempfile.TemporaryDirectory(prefix=".tmp-", dir=ROOT / "tests")


def command(*args, env=None, timeout=60):
    child_env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", TMPDIR=str(ROOT / "tests"))
    if env:
        child_env.update(env)
    return subprocess.run([str(a) for a in args], cwd=ROOT, env=child_env,
                          capture_output=True, text=True, timeout=timeout)


def python(script, *args, **kwargs):
    return command(PYTHON, ROOT / script, *args, **kwargs)


def make_unit(directory, n_frames, seed, dots=()):
    """dots: tracks mapping integer/string frame to (x, y); no external images."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[:512, :512]
    for frame in range(n_frames):
        pixels = rng.normal(35, 2, (512, 512))
        for track in dots:
            xy = track.get(str(frame), track.get(frame))
            if xy is not None:
                x, y = xy
                pixels += 210 * np.exp(-((xx - x)**2 + (yy - y)**2) / (2 * 0.9**2))
        pixels[480:, :190] = 0
        Image.fromarray(np.clip(pixels, 0, 255).astype(np.uint8)).save(
            directory / f"frame_{frame:03d}.jpg", quality=95)
    write_json(directory / "times.json", [round(i / 12, 8) for i in range(n_frames)])
    zero_times(directory)


def zero_times(directory):
    directory = Path(directory)
    for path in sorted(directory.rglob("*"), reverse=True):
        os.utime(path, (0, 0))
    os.utime(directory, (0, 0))


def approved_review(entry_path):
    return {"entry_sha256": sha(Path(entry_path).read_bytes()), "verdict": "approved",
            "reason_code": "none", "model": "synthetic-reviewer", "model_version": "1",
            "checklist": "0" * 64}


def current_commit():
    """Read the local ref without invoking git or looking outside this repo."""
    head = (ROOT / ".git/HEAD").read_text().strip()
    if not head.startswith("ref: "):
        return head
    ref = head[5:]
    path = ROOT / ".git" / ref
    if path.exists():
        return path.read_text().strip()
    for line in (ROOT / ".git/packed-refs").read_text().splitlines():
        if line.endswith(" " + ref):
            return line.split()[0]
    raise RuntimeError("Current local ref is unavailable")


def manifest(directory):
    """The published manifest definition, used to assemble gate fixtures only."""
    directory = Path(directory)
    paths = [p for p in directory.rglob("*") if p.is_file() and p.name != "MANIFEST"
             and p.suffix != ".pyc" and "__pycache__" not in p.parts]
    paths.sort(key=lambda p: p.relative_to(directory).as_posix().encode("utf-8"))
    data = "".join(f"{sha(p.read_bytes())}  {p.relative_to(directory).as_posix()}\n"
                   for p in paths).encode("utf-8")
    (directory / "MANIFEST").write_bytes(data)
    return sha(data)


def make_kit(directory, limits=None):
    kit = copy.deepcopy(KIT)
    if limits:
        kit["limits"].update(limits)
    write_json(Path(directory) / "kit.json", kit)
    (Path(directory) / "RULES.md").write_text("Synthetic scoring fixture.\n")
    manifest(directory)
    return kit


def set_manifest(runner, key_path, freeze_sha256):
    runner = Path(runner)
    files = [{"path": p.relative_to(runner).as_posix(), "sha256": sha(p.read_bytes())}
             for p in sorted((runner / "units").rglob("*")) if p.is_file()]
    files.append({"path": "key.json", "sha256": sha(Path(key_path).read_bytes())})
    value = {"files": sorted(files, key=lambda item: item["path"]),
             "freeze_sha256": freeze_sha256}
    write_json(runner / "set.json", value)
    return value


def gate_fixture(root, entry=None, limits=None, image=IMAGE, fixture_units=False,
                 commit=None, kit_source=None):
    root = Path(root)
    kitdir, runner = root / "kit", root / "runner"
    if kit_source is None:
        kit = make_kit(kitdir, limits)
    else:
        shutil.copytree(kit_source, kitdir,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        kit = read_json(kitdir / "kit.json")
    entry_path = root / "detect.py"
    if entry is None:
        entry_path.write_text("import json, pathlib, sys\n"
                              "json.dump({'day': pathlib.Path(sys.argv[1]).name, "
                              "'candidates': []}, open(sys.argv[2], 'w'))\n")
    else:
        shutil.copyfile(entry, entry_path)
    review = approved_review(entry_path)
    review_path = root / "review.json"
    write_json(review_path, review)
    if fixture_units:
        from tests.fixture.make_units import make_units
        make_units(runner / "units")
    else:
        make_unit(runner / "units/u01", 2, 7)
    key = root / "key.json"
    if fixture_units:
        shutil.copyfile(FIXTURE / "key.json", key)
    else:
        write_json(key, {"u01": {"frames": 2, "planted": False, "plants": [], "overlay": []}})
    freeze = {"kit": kit["kit"], "kit_sha256": sha((kitdir / "MANIFEST").read_bytes()),
              "entries": [{"entry_sha256": review["entry_sha256"],
                           "review_sha256": sha(review_path.read_bytes())}],
              "trusted_image": image, "scorer_commit": commit or current_commit(),
              "time": "2000-01-01T00:00:00Z"}
    write_json(runner / "freeze.json", freeze)
    set_manifest(runner, key, sha((runner / "freeze.json").read_bytes()))
    return {"root": root, "kit": kit, "kitdir": kitdir, "runner": runner,
            "entry": entry_path, "review": review_path, "key": key, "image": image,
            "record": root / "record.json", "results": root / "results", "run_id": "test-run"}


def launch(case, env=None):
    return python("sealed/run.py", "--entry", case["entry"], "--review", case["review"],
                  "--set", case["runner"], "--kit", case["kitdir"], "--private-uuid",
                  "00000000-0000-0000-0000-000000000000", "--run-id", case["run_id"],
                  "--trusted-image", case["image"], "--out", case["record"],
                  "--results", case["results"], env=env,
                  timeout=case["kit"]["limits"]["wall_seconds"] + 60)


def fake_environment(root, **overrides):
    root = Path(root)
    result = dict(PATH=os.pathsep.join((str(ROOT / "tests/fakes"), str(Path(PYTHON).parent),
                                       os.environ.get("PATH", ""))),
                  FAKE_LOG=str(root / "fake.jsonl"), FAKE_STATE=str(root / "fake-state.json"))
    result.update({k: str(v) for k, v in overrides.items()})
    return result


def fake_log(env):
    path = Path(env["FAKE_LOG"])
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def podman_ready():
    executable = shutil.which("podman")
    if executable is None or Path(executable).resolve().parent == ROOT / "tests/fakes":
        return False
    try:
        result = command(executable, "info", "--format", "json", timeout=10)
        host = json.loads(result.stdout)["host"]
        return (result.returncode == 0 and host.get("security", {}).get("rootless") is True
                and host.get("cgroupVersion") == "v2"
                and {"cpu", "memory", "pids"} <= set(host.get("cgroupControllers", [])))
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired):
        return False


@lru_cache(maxsize=1)
def trusted_image():
    """Use a locally supplied image or build offline; never pull or install on host."""
    supplied = os.environ.get("SA_TEST_TRUSTED_IMAGE")
    if supplied:
        result = command("podman", "image", "inspect", "--format", "{{.Id}}", supplied)
    else:
        result = command("podman", "build", "--network=none", "--pull=never", "-q",
                         "-f", ROOT / "sealed/Containerfile", ROOT, timeout=60)
    if result.returncode:
        raise AssertionError("Offline trusted test image unavailable: " + result.stderr)
    image = result.stdout.strip().splitlines()[-1]
    # Podman prints a bare id; the freeze gate requires the "sha256:" form.
    return image if image.startswith("sha256:") else "sha256:" + image


def track(x=100, y=100, length=6):
    return {str(i): [float(x + i), float(y)] for i in range(length)}


def plant(x=100, y=100, length=6, amp_sigma=2.5, speed=4, curved=False):
    return {"track": track(x, y, length), "amp_sigma": amp_sigma, "length": length,
            "speed_px_h": speed, "curved": curved}


def candidate(positions):
    frames = sorted(map(int, positions))
    return {"frames": frames, "xy": [positions[str(i)] for i in frames], "score": 1.0}
