import json
import tempfile
import unittest
from pathlib import Path

from rintroflix.addons import AddonError, AddonManager


def _write_manifest(folder, entrypoint="addon.py", api_version=1, capabilities=None):
    folder.mkdir(parents=True, exist_ok=True)
    manifest = {
        "id": "sample-addon", "api_version": api_version, "version": "1.0.0",
        "entrypoint": entrypoint,
    }
    if capabilities is not None:
        manifest["capabilities"] = capabilities
    (folder / "addon.json").write_text(json.dumps(manifest), encoding="utf-8")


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



    def test_accepts_supported_api_v1_capabilities(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory) / "sample-addon"
            _write_manifest(folder, capabilities=["actions", "settings"])
            (folder / "addon.py").write_text("def register(api): return []\\n", encoding="utf-8")
            self.assertEqual(
                AddonManager._read_manifest(folder)["capabilities"],
                ["actions", "settings"],
            )

    def test_accepts_source_capabilities_only_for_api_v2(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory) / "sample-addon"
            _write_manifest(folder, api_version=2, capabilities=["source", "playback"])
            (folder / "addon.py").write_text("def register(api): return []\\n", encoding="utf-8")
            self.assertEqual(
                AddonManager._read_manifest(folder)["capabilities"],
                ["source", "playback"],
            )

    def test_rejects_unknown_duplicate_and_non_list_capabilities(self):
        for capabilities in ({"source": True}, ["unknown"], ["source", "source"]):
            with self.subTest(capabilities=capabilities), tempfile.TemporaryDirectory() as directory:
                folder = Path(directory) / "sample-addon"
                _write_manifest(folder, api_version=2, capabilities=capabilities)
                (folder / "addon.py").write_text("def register(api): return []\\n", encoding="utf-8")
                with self.assertRaises(AddonError):
                    AddonManager._read_manifest(folder)

    def test_api_v1_cannot_declare_source_or_playback_capabilities(self):
        for capability in ("source", "playback"):
            with self.subTest(capability=capability), tempfile.TemporaryDirectory() as directory:
                folder = Path(directory) / "sample-addon"
                _write_manifest(folder, api_version=1, capabilities=[capability])
                (folder / "addon.py").write_text("def register(api): return []\\n", encoding="utf-8")
                with self.assertRaisesRegex(AddonError, "require add-on API v2"):
                    AddonManager._read_manifest(folder)

    def test_rejects_non_string_manifest_identity_fields(self):
        for field, value in (("id", 123), ("entrypoint", 7), ("version", 1)):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as directory:
                folder = Path(directory) / "sample-addon"
                folder.mkdir()
                manifest = {
                    "id": "sample-addon", "api_version": 1,
                    "version": "1.0.0", "entrypoint": "addon.py",
                }
                manifest[field] = value
                (folder / "addon.json").write_text(json.dumps(manifest), encoding="utf-8")
                (folder / "addon.py").write_text("def register(api): pass\\n", encoding="utf-8")
                with self.assertRaises(AddonError):
                    AddonManager._read_manifest(folder)

    def test_rejects_non_integer_addon_api_versions(self):
        for api_version in (True, "1", 1.0):
            with self.subTest(api_version=api_version), tempfile.TemporaryDirectory() as directory:
                folder = Path(directory) / "sample-addon"
                _write_manifest(folder, api_version=api_version)
                (folder / "addon.py").write_text("def register(api): pass\\n", encoding="utf-8")
                with self.assertRaisesRegex(AddonError, "must be an integer"):
                    AddonManager._read_manifest(folder)


if __name__ == "__main__":
    unittest.main()
