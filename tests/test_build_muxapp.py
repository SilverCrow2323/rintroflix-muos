import os
import stat
import zipfile
from pathlib import Path

import pytest

from tools.build_muxapp import (
    APP_DIR,
    INCLUDE_DIRS,
    INCLUDE_FILES,
    PackageBuildError,
    REQUIRED_FILES,
    build_package,
    validate_archive,
)


def make_source_tree(root: Path) -> Path:
    for name in INCLUDE_FILES:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# source " + name + "\n", encoding="utf-8")
    for dirname in INCLUDE_DIRS:
        (root / dirname).mkdir(parents=True, exist_ok=True)
    for name in REQUIRED_FILES:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("#!/bin/sh\n" if name == "mux_launch.sh" else "# module\n", encoding="utf-8")
    (root / "mux_launch.sh").chmod(0o644)
    (root / "rintroflix" / "module.py").write_text("VALUE = 1\n", encoding="utf-8")
    (root / "resources" / "asset.dat").write_bytes(b"asset")
    return root


def test_package_is_reproducible_and_contains_only_app_root(tmp_path):
    root = make_source_tree(tmp_path / "source")
    first = build_package(root / "dist" / "one.muxapp", root)
    os.utime(root / "rintroflix" / "module.py", (1_700_000_000, 1_700_000_000))
    second = build_package(root / "dist" / "two.muxapp", root)

    assert first["sha256"] == second["sha256"]
    assert first["files"] == second["files"]
    assert validate_archive(root / "dist" / "one.muxapp") == []
    with zipfile.ZipFile(root / "dist" / "one.muxapp") as archive:
        names = archive.namelist()
        assert names
        assert all(name.startswith(APP_DIR + "/") for name in names)
        launcher = archive.getinfo(APP_DIR + "/mux_launch.sh")
        assert ((launcher.external_attr >> 16) & 0o111) != 0


def test_builder_rejects_symlinked_source_file(tmp_path):
    root = make_source_tree(tmp_path / "source")
    outside = tmp_path / "outside.py"
    outside.write_text("SECRET = True\n", encoding="utf-8")
    link = root / "rintroflix" / "linked.py"
    try:
        link.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks are unavailable")
    with pytest.raises(PackageBuildError, match="symbolic link"):
        build_package(root / "dist" / "unsafe.muxapp", root)


def test_builder_rejects_symlinked_source_directory(tmp_path):
    root = make_source_tree(tmp_path / "source")
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "payload.bin").write_bytes(b"outside")
    resources = root / "resources"
    (resources / "asset.dat").unlink()
    resources.rmdir()
    try:
        resources.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks are unavailable")
    with pytest.raises(PackageBuildError, match="symbolic link"):
        build_package(root / "dist" / "unsafe.muxapp", root)


def test_builder_refuses_output_inside_a_packaged_source_directory(tmp_path):
    root = make_source_tree(tmp_path / "source")
    with pytest.raises(PackageBuildError, match="inside a packaged source directory"):
        build_package(root / "rintroflix" / "nested.muxapp", root)


def test_builder_refuses_incomplete_runtime_source(tmp_path):
    root = make_source_tree(tmp_path / "source")
    (root / "rintroflix" / "player.py").unlink()
    with pytest.raises(PackageBuildError, match="incomplete package"):
        build_package(root / "dist" / "incomplete.muxapp", root)


def test_archive_validator_rejects_symlinks_and_traversal(tmp_path):
    archive_path = tmp_path / "unsafe.muxapp"
    with zipfile.ZipFile(archive_path, "w") as archive:
        info = zipfile.ZipInfo(APP_DIR + "/link")
        info.create_system = 3
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        archive.writestr(info, "outside")
        archive.writestr(APP_DIR + "/../../escape", b"bad")
    errors = validate_archive(archive_path)
    assert any("non-regular entry" in error for error in errors)
    assert any("unsafe archive path" in error for error in errors)


def test_builder_rejects_symlinked_source_root(tmp_path):
    root = make_source_tree(tmp_path / "source")
    alias = tmp_path / "source-alias"
    try:
        alias.symlink_to(root, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks are unavailable")
    with pytest.raises(PackageBuildError, match="symbolic link"):
        build_package(tmp_path / "dist" / "unsafe.muxapp", alias)


def test_builder_rejects_symlinked_output_parent(tmp_path):
    root = make_source_tree(tmp_path / "source")
    real = tmp_path / "real-output"
    real.mkdir()
    alias = tmp_path / "output-alias"
    try:
        alias.symlink_to(real, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks are unavailable")
    with pytest.raises(PackageBuildError, match="symbolic link"):
        build_package(alias / "unsafe.muxapp", root)
