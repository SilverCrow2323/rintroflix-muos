import json
import stat
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path
from unittest.mock import patch

from rintroflix import addons
from rintroflix.addons import AddonError, AddonManager


class FakeConfig:
    def get(self, _key, default=None):
        return default

    def set(self, _key, _value):
        pass


class FakeApp:
    cfg = FakeConfig()


def _archive(path, members):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        with zipfile.ZipFile(path, "w") as archive:
            for name, payload, mode in members:
                info = zipfile.ZipInfo(name)
                if mode is not None:
                    info.external_attr = mode << 16
                archive.writestr(info, payload)


def _valid_members():
    manifest = json.dumps({
        "id": "sample-addon", "api_version": 1, "version": "1.0.0",
        "entrypoint": "addon.py",
    }).encode("utf-8")
    return [
        ("sample-addon/", b"", stat.S_IFDIR | 0o755),
        ("sample-addon/addon.json", manifest, stat.S_IFREG | 0o644),
        ("sample-addon/addon.py", b"def register(api): return []\n", stat.S_IFREG | 0o644),
    ]


class AddonArchiveSafetyTests(unittest.TestCase):
    def _install(self, members, root):
        root.mkdir(parents=True, exist_ok=True)
        archive_path = root / "sample.rfxaddon"
        _archive(archive_path, members)
        with patch.object(addons.C, "ADDON_DIR", root / "addons"):
            manager = AddonManager(FakeApp())
            return manager.install_archive(archive_path)

    def test_installs_a_well_formed_single_root_package(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = self._install(_valid_members(), root)
            self.assertEqual(manifest["id"], "sample-addon")
            self.assertTrue((root / "addons" / "sample-addon" / "addon.py").is_file())

    def test_rejects_duplicate_archive_members(self):
        with tempfile.TemporaryDirectory() as directory:
            members = _valid_members()
            members.append(("sample-addon/addon.py", b"def register(api): pass\n", stat.S_IFREG | 0o644))
            with self.assertRaisesRegex(AddonError, "exactly one regular addon.json|Duplicate or case-colliding"):
                self._install(members, Path(directory))

    def test_rejects_backslash_and_drive_style_paths(self):
        for name in ("sample-addon/..\\outside.py", "sample-addon/C:/outside.py"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as directory:
                members = _valid_members() + [(name, b"bad", stat.S_IFREG | 0o644)]
                with self.assertRaisesRegex(AddonError, "Unsafe or ambiguous"):
                    self._install(members, Path(directory))

    def test_rejects_case_colliding_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            members = _valid_members() + [
                ("sample-addon/ADDON.PY", b"shadow", stat.S_IFREG | 0o644)
            ]
            with self.assertRaisesRegex(AddonError, "Duplicate or case-colliding"):
                self._install(members, Path(directory))

    def test_rejects_file_directory_prefix_collisions(self):
        with tempfile.TemporaryDirectory() as directory:
            members = _valid_members() + [
                ("sample-addon/data.txt", b"file", stat.S_IFREG | 0o644),
                ("sample-addon/data.txt/icon.png", b"child", stat.S_IFREG | 0o644),
            ]
            with self.assertRaisesRegex(AddonError, "used as a parent directory"):
                self._install(members, Path(directory))

    def test_rejects_special_file_entries(self):
        with tempfile.TemporaryDirectory() as directory:
            members = _valid_members() + [
                ("sample-addon/pipe.txt", b"pipe", stat.S_IFIFO | 0o644)
            ]
            with self.assertRaisesRegex(AddonError, "Special files"):
                self._install(members, Path(directory))



    def test_rejects_non_directory_package_root_entry(self):
        with tempfile.TemporaryDirectory() as directory:
            members = _valid_members() + [
                ("sample-addon", b"not a directory", stat.S_IFREG | 0o644)
            ]
            with self.assertRaisesRegex(AddonError, "Package root entry must be a directory"):
                self._install(members, Path(directory))

if __name__ == "__main__":
    unittest.main()
