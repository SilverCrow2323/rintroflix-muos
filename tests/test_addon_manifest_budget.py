import json
import os
import tempfile
import unittest
from pathlib import Path

from rintroflix.addons import AddonError, AddonManager


class AddonManifestBudgetTests(unittest.TestCase):
    def test_rejects_oversized_manifest_before_json_parsing(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory) / "sample-addon"
            folder.mkdir()
            (folder / "addon.json").write_bytes(b'{"id":"' + b"x" * (70 * 1024) + b'"}')
            with self.assertRaisesRegex(AddonError, "64 KiB size limit"):
                AddonManager._read_manifest(folder)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "FIFO test requires POSIX")
    def test_rejects_non_regular_manifest_without_reading_it(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory) / "sample-addon"
            folder.mkdir()
            os.mkfifo(folder / "addon.json")
            with self.assertRaisesRegex(AddonError, "regular file"):
                AddonManager._read_manifest(folder)


class AddonRequirementManifestTests(unittest.TestCase):
    def test_manifest_rejects_non_string_app_constraint_and_unknown_requirement_key(self):
        valid = {"id": "sample-addon", "api_version": 1, "entrypoint": "addon.py", "version": "1.0",
                 "requires": {"rintroflix": "", "addons": {}}}
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory) / "sample-addon"
            folder.mkdir()
            (folder / "addon.py").write_text("# fixture\\n", encoding="utf-8")
            manifest_path = folder / "addon.json"
            for requirements in (
                {"rintroflix": 0, "addons": {}},
                {"rintroflix": "", "addons": {}, "rintroflx": ">=1.0"},
            ):
                manifest_path.write_text(json.dumps({**valid, "requires": requirements}), encoding="utf-8")
                with self.subTest(requirements=requirements), self.assertRaises(AddonError):
                    AddonManager._read_manifest(folder)


if __name__ == "__main__":
    unittest.main()
