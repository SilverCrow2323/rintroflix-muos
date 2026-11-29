#!/usr/bin/env python3
"""Check that the source-import ledger matches the repository contents."""
from __future__ import annotations

import argparse
import re
from pathlib import Path, PurePosixPath


def _is_path_reference(value: str) -> bool:
    value = value.strip().strip("`")
    return bool(value) and not any(ch.isspace() for ch in value) and "(" not in value and ("/" in value or "." in PurePosixPath(value).name)


def _safe_file(root: Path, relative: str) -> tuple[Path | None, str | None]:
    candidate = PurePosixPath(relative)
    if candidate.is_absolute() or ".." in candidate.parts:
        return None, f"unsafe source-import path: {relative}"
    path = root
    for part in candidate.parts:
        path = path / part
        if path.is_symlink():
            return None, f"source-import path contains a symlink: {relative}"
    return path, None


def check_source_import(root: Path, require_complete: bool = False) -> tuple[list[str], list[str]]:
    root = root.resolve()
    ledger = root / "docs" / "source-import.md"
    errors: list[str] = []
    pending: list[str] = []
    if not ledger.is_file():
        return [f"source-import ledger is missing: {ledger.relative_to(root)}"], []

    for line_number, line in enumerate(ledger.read_text(encoding="utf-8").splitlines(), 1):
        if not line.startswith("|"):
            continue
        columns = [part.strip() for part in line.strip().strip("|").split("|")]
        if len(columns) < 2 or columns[0].lower() in {"path", "item"}:
            continue
        if all(set(part) <= {"-", ":", " "} for part in columns[:2]):
            continue
        reference, status = columns[0].strip("`"), columns[1].lower()
        if not reference or not status:
            continue

        is_path = _is_path_reference(reference)
        if "imported" in status:
            if "review required" in status:
                pending.append(f"{reference} (review required)")
            if is_path:
                path, error = _safe_file(root, reference)
                if error:
                    errors.append(f"line {line_number}: {error}")
                elif path is not None and not path.is_file():
                    errors.append(f"line {line_number}: marked imported but missing: {reference}")
        elif "pending" in status or "not run" in status or "not-run" in status:
            pending.append(reference)
            if is_path:
                path, error = _safe_file(root, reference)
                if error:
                    errors.append(f"line {line_number}: {error}")
                elif path is not None and (path.exists() or path.is_symlink()):
                    errors.append(f"line {line_number}: marked pending but present: {reference}")

    if require_complete and pending:
        errors.append("release source is incomplete: " + "; ".join(pending))
    return errors, pending


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--require-complete", action="store_true",
                        help="fail while any pending or review-required source item remains")
    args = parser.parse_args()
    errors, pending = check_source_import(args.root, require_complete=args.require_complete)
    for item in pending:
        print(f"PENDING: {item}")
    for error in errors:
        print(f"ERROR: {error}")
    if errors:
        return 1
    print("Source-import ledger matches the repository.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
