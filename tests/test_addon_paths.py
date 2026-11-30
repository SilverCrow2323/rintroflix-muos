import json
import tempfile
import unittest
from pathlib import Path

from rintroflix.addons import AddonError, AddonManager


def _write_manifest(folder, entrypoint="addon.py"):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "addon.json").write_text(json.dumps({
        "id": "sample-addon", "api_version": 1, "version": "1.0.0",
        "entrypoint": entrypoint,
    }), encoding="utf-8")


class AddonPathIntegrityTests(unittest.TestCase):
    def test_accepts_regular_nested_entrypoint(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory) / "sample-addon"
            _write_manifest(folder, "nested/addon.py")
            (folder / "nested").mkdir()
            (folder / "nested" / "addon.py").write_text("def register(api): pass\n", encoding="utf-8")
            self.assertEqual(AddonManager._read_manifest(folder)["id"], "sample-addon")

    def test_rejects_symlinked_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root / "sample-addon"
            folder.mkdir()
            outside = root / "outside.json"
            outside.write_text(json.dumps({"id": "sample-addon", "api_version": 1}), encoding="utf-8")
            (folder / "addon.json").symlink_to(outside)
            with self.assertRaisesRegex(AddonError, "manifest.*symlink"):
                AddonManager._read_manifest(folder)

    def test_rejects_symlinked_entrypoint(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root / "sample-addon"
            _write_manifest(folder)
            outside = root / "outside.py"
            outside.write_text("def register(api): pass\n", encoding="utf-8")
            (folder / "addon.py").symlink_to(outside)
            with self.assertRaisesRegex(AddonError, "entry point.*symlink"):
                AddonManager._read_manifest(folder)

    def test_rejects_symlinked_parent_component(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root / "sample-addon"
            _write_manifest(folder, "nested/addon.py")
            outside = root / "outside"
            outside.mkdir()
            (outside / "addon.py").write_text("def register(api): pass\n", encoding="utf-8")
            (folder / "nested").symlink_to(outside, target_is_directory=True)
            with self.assertRaisesRegex(AddonError, "entry point.*symlink"):
                AddonManager._read_manifest(folder)


if __name__ == "__main__":
    unittest.main()
