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


if __name__ == "__main__":
    unittest.main()
