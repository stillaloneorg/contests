import unittest
from pathlib import Path

from tests import helpers as h


class KitTests(unittest.TestCase):
    def test_the_kit_fingerprint_changes_when_a_release_file_changes(self):
        """The kit fingerprint changes when a release file changes"""
        with h.temporary_directory() as tmp:
            kit = Path(tmp) / "kit"
            (kit / "nested").mkdir(parents=True)
            (kit / "kit.json").write_text('{"kit":"synthetic"}\n')
            (kit / "RULES.md").write_bytes(b"Rule A\n")
            (kit / "nested/release.txt").write_bytes(b"Nested release\n")
            first = h.python("scorer/prepare.py", "manifest", kit)
            self.assertEqual(first.returncode, 0, first.stderr)
            old = first.stdout.strip()
            self.assertRegex(old, r"^[0-9a-f]{64}$")
            checked = h.python("scorer/prepare.py", "kit", kit)
            self.assertEqual(checked.returncode, 0, checked.stderr)
            self.assertEqual(checked.stdout.strip(), old)
            (kit / "nested/release.txt").write_bytes(b"nested release\n")
            changed = h.python("scorer/prepare.py", "kit", kit)
            self.assertEqual(changed.returncode, 1, changed.stderr)
            self.assertIn("refused: changed nested/release.txt", changed.stderr)
            regenerated = h.python("scorer/prepare.py", "manifest", kit)
            self.assertEqual(regenerated.returncode, 0, regenerated.stderr)
            new = regenerated.stdout.strip()
            self.assertRegex(new, r"^[0-9a-f]{64}$")
            self.assertNotEqual(new, old)
            checked = h.python("scorer/prepare.py", "kit", kit)
            self.assertEqual(checked.returncode, 0, checked.stderr)
            self.assertEqual(checked.stdout.strip(), new)
            (kit / "extra.txt").write_text("Unlisted\n")
            extra = h.python("scorer/prepare.py", "kit", kit)
            self.assertEqual(extra.returncode, 1, extra.stderr)
            self.assertIn("refused: unlisted extra.txt", extra.stderr)
