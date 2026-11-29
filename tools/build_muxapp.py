#!/usr/bin/env python3
"""Build a deterministic, path-safe muOS .muxapp source package."""
from __future__ import annotations

import argparse
import hashlib
import os
import stat
from pathlib import Path, PurePosixPath
import zipfile

ROOT = Path(__file__).resolve().parents[1]
APP_DIR = "RintrofliX"
INCLUDE_FILES = (
    "mux_launch.sh", "mux_lang.ini", "VERSION", "README.md",
    "ARCHITECTURE.md", "CHANGELOG.md", "ADDON_SDK.md",
)
INCLUDE_DIRS = ("rintroflix", "lib", "tools", "presets", "resources", "glyph", "data")
REQUIRED_FILES = (
    "mux_launch.sh", "rintroflix/main.py", "rintroflix/ui.py",
    "rintroflix/player.py", "tools/bootstrap_runtime.py",
)
MAX_PACKAGE_FILES = 10000
MAX_PACKAGE_BYTES = 512 * 1024 * 1024
FIXED_ZIP_TIME = (1980, 1, 1, 0, 0, 0)


class PackageBuildError(ValueError):
    """The source tree cannot be packaged safely."""


def _reject_symlink_components(path: str | Path) -> Path:
    absolute = Path(os.path.abspath(os.fspath(path)))
    current = Path(absolute.anchor)
    for component in absolute.parts[1:]:
        current = current / component
        if current.is_symlink():
            raise PackageBuildError(f"path contains a symbolic link: {current}")
    return absolute


def _is_relative_to(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


def _collect_files(root: Path) -> list[Path]:
    root = root.resolve(strict=True)
    files: list[Path] = []

    for name in INCLUDE_FILES:
        path = root / name
        if path.is_symlink():
            raise PackageBuildError(f"source file is a symbolic link: {name}")
        if path.exists():
            if not path.is_file():
                raise PackageBuildError(f"expected a regular source file: {name}")
            files.append(path)

    for dirname in INCLUDE_DIRS:
        base = root / dirname
        if base.is_symlink():
            raise PackageBuildError(f"source directory is a symbolic link: {dirname}")
        if not base.exists():
            continue
        if not base.is_dir():
            raise PackageBuildError(f"expected a source directory: {dirname}")
        for path in sorted(base.rglob("*")):
            if path.is_symlink():
                raise PackageBuildError(
                    f"source tree contains a symbolic link: {path.relative_to(root).as_posix()}"
                )
            mode = path.lstat().st_mode
            if stat.S_ISDIR(mode):
                continue
            if not stat.S_ISREG(mode):
                raise PackageBuildError(
                    f"source tree contains a non-regular file: {path.relative_to(root).as_posix()}"
                )
            if "__pycache__" in path.parts or path.suffix in (".pyc", ".pyo"):
                continue
            resolved = path.resolve(strict=True)
            if not _is_relative_to(resolved, root):
                raise PackageBuildError(
                    f"source path escapes repository root: {path.relative_to(root).as_posix()}"
                )
            files.append(path)

    by_name: dict[str, Path] = {}
    total_bytes = 0
    for path in files:
        relative = path.relative_to(root).as_posix()
        if relative in by_name:
            raise PackageBuildError(f"duplicate package path: {relative}")
        by_name[relative] = path
        total_bytes += path.stat(follow_symlinks=False).st_size
    if len(files) > MAX_PACKAGE_FILES:
        raise PackageBuildError("package contains too many files")
    if total_bytes > MAX_PACKAGE_BYTES:
        raise PackageBuildError("package exceeds the uncompressed size limit")
    missing = [name for name in REQUIRED_FILES if name not in by_name]
    if missing:
        raise PackageBuildError("incomplete package; missing: " + ", ".join(missing))
    return [by_name[name] for name in sorted(by_name)]


def validate_archive(path: str | Path) -> list[str]:
    errors: list[str] = []
    try:
        with zipfile.ZipFile(path) as archive:
            infos = archive.infolist()
            names = [info.filename for info in infos]
            if len(names) != len(set(names)):
                errors.append("archive contains duplicate paths")
            if archive.testzip() is not None:
                errors.append("archive CRC validation failed")
            for info in infos:
                name = info.filename
                pure = PurePosixPath(name)
                if (
                    not name.startswith(APP_DIR + "/")
                    or pure.is_absolute()
                    or ".." in pure.parts
                    or "." in pure.parts
                ):
                    errors.append("unsafe archive path: " + name)
                    continue
                mode = (info.external_attr >> 16) & 0xFFFF
                file_type = stat.S_IFMT(mode)
                if file_type not in (0, stat.S_IFREG):
                    errors.append("archive contains a non-regular entry: " + name)
                if name == APP_DIR + "/mux_launch.sh" and not (mode & 0o111):
                    errors.append("launcher is not executable")
            for required in REQUIRED_FILES:
                if APP_DIR + "/" + required not in names:
                    errors.append("archive is missing " + APP_DIR + "/" + required)
    except (OSError, zipfile.BadZipFile) as exc:
        errors.append("cannot read package archive: " + str(exc))
    return errors


def build_package(output: str | Path, root: str | Path = ROOT) -> dict[str, object]:
    requested_root = _reject_symlink_components(root, "source root")
    source_root = requested_root.resolve(strict=True)
    if not source_root.is_dir():
        raise PackageBuildError("source root must be a directory")
    output_path = Path(output)
    if not output_path.is_absolute():
        output_path = source_root / output_path
    output_path = _reject_symlink_components(output_path)

    for dirname in INCLUDE_DIRS:
        if _is_relative_to(output_path, source_root / dirname):
            raise PackageBuildError("output must not be inside a packaged source directory")
    if any(output_path == source_root / name for name in INCLUDE_FILES):
        raise PackageBuildError("output must not replace a packaged source file")

    files = _collect_files(source_root)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(
        output_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9
    ) as archive:
        for path in files:
            relative = path.relative_to(source_root).as_posix()
            archive_name = APP_DIR + "/" + relative
            mode = stat.S_IMODE(path.stat(follow_symlinks=False).st_mode)
            if relative == "mux_launch.sh":
                mode |= 0o111
            info = zipfile.ZipInfo(archive_name, date_time=FIXED_ZIP_TIME)
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | mode) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(
                info,
                path.read_bytes(),
                compress_type=zipfile.ZIP_DEFLATED,
                compresslevel=9,
            )

    errors = validate_archive(output_path)
    if errors:
        output_path.unlink(missing_ok=True)
        raise PackageBuildError("; ".join(errors))

    digest = hashlib.sha256(output_path.read_bytes()).hexdigest()
    return {
        "output": str(output_path),
        "bytes": output_path.stat().st_size,
        "files": len(files),
        "sha256": digest,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="dist/RintrofliX-2.6.3.muxapp")
    args = parser.parse_args()
    try:
        result = build_package(args.output)
    except (OSError, PackageBuildError) as exc:
        parser.exit(1, "[rintroflix-package] ERROR: " + str(exc) + "\n")
    print(
        "Built {output} ({bytes} bytes, {files} files) SHA-256 {sha256}".format(**result)
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
