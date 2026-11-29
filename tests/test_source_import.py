from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.check_source_import import check_source_import
from tools import build_muxapp


class SourceImportChecks(unittest.TestCase):
    def make_root(self, ledger: str) -> Path:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        (root / "docs").mkdir()
        (root / "docs" / "source-import.md").write_text(ledger, encoding="utf-8")
        return root

    def test_imported_and_pending_paths_must_match_disk(self):
        root = self.make_root(
            "| Path | Status | Responsibility |\n"
            "|---|---|---|\n"
            "| app/main.py | Imported | Main entry point |\n"
            "| tests/test_core.py | Pending | Full regression suite |\n"
            "| Font licence | Pending | Rights review |\n"
        )
        (root / "app").mkdir()
        (root / "app" / "main.py").write_text("pass\n", encoding="utf-8")
        errors, pending = check_source_import(root)
        self.assertEqual(errors, [])
        self.assertEqual(
            pending,
            ["tests/test_core.py", "Font licence"],
        )

    def test_pending_path_that_exists_is_reported_as_stale(self):
        root = self.make_root(
            "| Path | Status | Responsibility |\n"
            "|---|---|---|\n"
            "| app.py | Pending | Entry point |\n"
        )
        (root / "app.py").write_text("pass\n", encoding="utf-8")
        errors, _ = check_source_import(root)
        self.assertTrue(any("marked pending but present" in error for error in errors))

    def test_require_complete_fails_while_review_items_remain(self):
        root = self.make_root(
            "| Item | Status |\n"
            "|---|---|\n"
            "| Publisher artwork | Pending |\n"
            "| mux_launch.sh | Imported; review required |\n"
        )
        (root / "mux_launch.sh").write_text("#!/bin/sh\n", encoding="utf-8")
        errors, pending = check_source_import(root, require_complete=True)
        self.assertTrue(any("release source is incomplete" in error for error in errors))
        self.assertIn("Publisher artwork", pending)
        self.assertIn("mux_launch.sh (review required)", pending)

    def test_rejects_parent_traversal_in_ledger(self):
        root = self.make_root(
            "| Path | Status | Responsibility |\n"
            "|---|---|---|\n"
            "| ../outside.py | Imported | Invalid |\n"
        )
        errors, _ = check_source_import(root)
        self.assertTrue(any("unsafe source-import path" in error for error in errors))

    def test_muxapp_builder_refuses_incomplete_source(self):
        with patch.object(
            build_muxapp,
            "check_source_import",
            return_value=(["release source is incomplete"], ["pending assets"]),
        ), patch.object(sys, "argv", ["build_muxapp.py"]):
            with self.assertRaises(SystemExit) as raised:
                build_muxapp.main()
        self.assertIn("release source is incomplete", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
