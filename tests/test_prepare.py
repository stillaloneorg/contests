from pathlib import Path
import shutil
import unittest
from unittest import mock

from PIL import Image

from tests import helpers as h


def snapshot(directory):
    directory = Path(directory)
    if not directory.exists():
        return None
    return {p.relative_to(directory).as_posix(): p.read_bytes() if p.is_file() else None
            for p in directory.rglob("*")}


class PrepareTests(unittest.TestCase):
    def test_hidden_set_preparation_requires_frozen_entry_and_kit_digests(self):
        """Hidden-set preparation requires frozen entry and kit digests"""
        from scorer import prepare

        with h.temporary_directory() as tmp:
            root = Path(tmp)
            # Exercise the released packing and planting code, not a test double.
            kit = root / "kit"
            shutil.copytree(h.ROOT / "kits/solar-m061", kit,
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            manifest = h.python("scorer/prepare.py", "manifest", kit)
            self.assertEqual(manifest.returncode, 0, manifest.stderr)
            originals = root / "source"
            for day_index in range(4):
                day = f"2015010{day_index + 1}"
                folder = originals / day
                h.make_unit(folder, 50, 100 + day_index)
                for frame, path in enumerate(sorted(folder.glob("frame_*.jpg"))):
                    hour, minute = divmod(frame * 12 + 6, 60)
                    path.rename(folder / f"{day}_{hour:02d}{minute:02d}_c3_512.jpg")
                (folder / "times.json").unlink()
                self.assertFalse((folder / "horizons.json").exists())
            private, runner = root / "private", root / "runner"

            def refused(code):
                before = snapshot(private), snapshot(runner)
                with self.assertRaises(prepare.PrepareError) as error:
                    prepare.draw(kit, private, runner, 4, 2, (1, 2), originals)
                self.assertEqual(error.exception.code, code)
                self.assertEqual((snapshot(private), snapshot(runner)), before)

            refused("no_freeze")
            entry = root / "detect.py"
            shutil.copyfile(h.FIXTURE / "entry/detect.py", entry)
            review = root / "review.json"
            h.write_json(review, h.approved_review(entry))
            frozen = h.python("scorer/prepare.py", "freeze", "--kit", kit,
                              "--entry", entry, "--review", review,
                              "--trusted-image", h.IMAGE, "--private", private)
            self.assertEqual(frozen.returncode, 0, frozen.stderr)
            # Freeze refuses an "approved" review that carries a refusal code.
            coded = root / "coded-review.json"
            h.write_json(coded, dict(h.approved_review(entry), reason_code="network"))
            refused_freeze = h.python("scorer/prepare.py", "freeze", "--kit", kit, "--entry", entry,
                                      "--review", coded, "--trusted-image", h.IMAGE,
                                      "--private", root / "coded-private")
            self.assertEqual(refused_freeze.stderr, "refused: not_approved\n")
            # A clone with a modified tracked file cannot claim its HEAD commit.
            clone = root / "clone"
            cloned = h.command("git", "clone", "-q", "--no-hardlinks", h.ROOT, clone)
            self.assertEqual(cloned.returncode, 0, cloned.stderr)
            with (clone / "README.md").open("a") as readme:
                readme.write("modified\n")
            dirty = h.command(h.PYTHON, clone / "scorer/prepare.py", "freeze", "--kit", kit,
                              "--entry", entry, "--review", review, "--trusted-image", h.IMAGE,
                              "--private", root / "dirty-private")
            self.assertEqual(dirty.stderr, "refused: scorer_modified\n")
            self.assertFalse((root / "dirty-private").exists())
            freeze = h.read_json(private / "freeze.json")
            frozen_entry = private / "entries" / (freeze["entries"][0]["entry_sha256"] + ".py")
            original_bytes = frozen_entry.read_bytes()
            frozen_entry.write_bytes(original_bytes + b"\n")
            refused("entry_changed")
            frozen_entry.write_bytes(original_bytes)
            # A kit changed after the freeze, with a consistent new MANIFEST.
            rules = kit / "RULES.md"
            rules_bytes = rules.read_bytes()
            rules.write_bytes(rules_bytes + b"\nChanged after the freeze.\n")
            h.python("scorer/prepare.py", "manifest", kit)
            refused("kit_changed")
            rules.write_bytes(rules_bytes)
            h.python("scorer/prepare.py", "manifest", kit)
            # Interrupted while setting constant times: no runner set to accept.
            cut_private, cut_runner = root / "cut-private", root / "cut-runner"
            shutil.copytree(private, cut_private)
            with mock.patch.object(prepare.os, "utime", side_effect=OSError("interrupted")):
                with self.assertRaises(OSError):
                    prepare.draw(kit, cut_private, cut_runner, 4, 2, (1, 2), originals)
            self.assertTrue((cut_runner / "units").is_dir())
            self.assertFalse((cut_runner / "set.json").exists())
            self.assertFalse((cut_runner / "freeze.json").exists())
            prepare.draw(kit, private, runner, 4, 2, (1, 2), originals)
            key = h.read_json(private / "key.json")
            self.assertEqual(len(key), 4)
            planted = [unit for unit in key.values() if unit["planted"]]
            plant_free = [unit for unit in key.values() if not unit["planted"]]
            self.assertEqual(len(planted), 2)
            self.assertGreaterEqual(len(plant_free), len(planted))
            for unit in planted:
                self.assertIn(len(unit["plants"]), (1, 2))
            for unit in plant_free:
                self.assertEqual(unit["plants"], [])
            self.assertTrue((private / "seed").is_file())
            self.assertRegex((private / "seed").read_text().strip(), r"^(?:0x)?[0-9a-fA-F]+$")
            self.assertTrue(all(not unit["overlay"] for unit in key.values()))
            runner_files = {p.relative_to(runner).as_posix() for p in runner.rglob("*") if p.is_file()}
            expected_files = {"freeze.json", "set.json"} | {
                p.relative_to(runner).as_posix() for p in (runner / "units").rglob("*") if p.is_file()}
            self.assertEqual(runner_files, expected_files)
            # Walk and inspect bytes too: renaming a private file must not hide it.
            seed_bytes = (private / "seed").read_bytes().strip()
            key_bytes = (private / "key.json").read_bytes()
            for path in runner.rglob("*"):
                if path.is_file():
                    self.assertNotIn(path.name, {"seed", "key.json", "date-map.json", "horizons.json"})
                    self.assertNotEqual(path.read_bytes(), key_bytes)
                    self.assertNotIn(seed_bytes, path.read_bytes())
            quantization = None
            for copy_root in (private / "units", runner / "units"):
                self.assertEqual(copy_root.stat().st_mtime_ns, 0)
                for path in copy_root.rglob("*"):
                    self.assertEqual(path.stat().st_mtime_ns, 0, str(path))
                    if path.suffix == ".jpg":
                        with Image.open(path) as image:
                            self.assertEqual(image.size, (512, 512))
                            if quantization is None:
                                quantization = image.quantization
                            self.assertEqual(image.quantization, quantization, str(path))
            set_record = h.read_json(private / "set.json")
            self.assertEqual(set_record, h.read_json(runner / "set.json"))
            listed = set_record["files"]
            names = [item["path"] for item in listed]
            packed = {p.relative_to(private).as_posix() for p in (private / "units").rglob("*")
                      if p.is_file()}
            self.assertEqual(names, sorted(packed | {"key.json"}))
            self.assertEqual(len(names), len(set(names)))
            for item in listed:
                self.assertEqual(item["sha256"], h.sha((private / item["path"]).read_bytes()))
                if item["path"].startswith("units/"):
                    self.assertEqual((private / item["path"]).read_bytes(),
                                     (runner / item["path"]).read_bytes())
            self.assertEqual(set_record["freeze_sha256"], h.sha((private / "freeze.json").read_bytes()))
