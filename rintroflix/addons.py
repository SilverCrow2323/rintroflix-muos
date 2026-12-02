# -*- coding: utf-8 -*-
"""Local RintrofliX add-on manager (manifest validation + explicit activation)."""
from __future__ import annotations

import importlib.util
import json
import re
import shutil
import stat
import tempfile
import unicodedata
import zipfile
from pathlib import Path, PurePosixPath

from . import config as C

API_VERSION = 2
SUPPORTED_API_VERSIONS = (1, 2)
SUPPORTED_CAPABILITIES = frozenset({"actions", "notifications", "logging", "settings", "source", "playback"})
MAX_ARCHIVE_BYTES = 12 * 1024 * 1024
MAX_EXPANDED_BYTES = 24 * 1024 * 1024
MAX_ARCHIVE_ENTRIES = 256
MAX_ARCHIVE_PATH_BYTES = 240
MAX_ADDON_MANIFEST_BYTES = 64 * 1024
MAX_DEPENDENCY_DEPTH = 64
MAX_DEPENDENCY_NODES = 256
ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,47}$")
VERSION_RE = re.compile(r"^\d{1,10}(?:\.\d{1,10}){0,2}(?:[-+][0-9A-Za-z.-]{1,64})?$")
CONSTRAINT_RE = re.compile(r"^(>=|<=|==|>|<|~=)?\s*(\d{1,10}(?:\.\d{1,10}){0,2})$")


def _version_tuple(value):
    if not isinstance(value, str):
        return None
    match = re.fullmatch(r"\d+(?:\.\d+){0,2}", value)
    if not match:
        return None
    components = value.split(".")
    if any(len(component) > 10 for component in components):
        return None
    try:
        return tuple((list(map(int, components)) + [0, 0])[:3])
    except ValueError:
        return None


def _constraint_parts(constraint):
    if not isinstance(constraint, str):
        return None
    match = CONSTRAINT_RE.fullmatch(constraint)
    if not match:
        return None
    operator, wanted = match.groups()
    operator = operator or "=="
    # PEP 440's compatible-release operator needs at least major.minor.
    if operator == "~=" and len(wanted.split(".")) < 2:
        return None
    return operator, wanted


def _satisfies(version, constraint):
    parsed = _constraint_parts(constraint)
    if parsed is None:
        return False
    operator, wanted = parsed
    actual, expected = _version_tuple(version), _version_tuple(wanted)
    if actual is None or expected is None:
        return False
    if operator == ">=": return actual >= expected
    if operator == "<=": return actual <= expected
    if operator == ">": return actual > expected
    if operator == "<": return actual < expected
    if operator == "~=":
        components = len(wanted.split("."))
        upper = (expected[0] + 1, 0, 0) if components == 2 else (expected[0], expected[1] + 1, 0)
        return actual >= expected and actual < upper
    return actual == expected


class AddonError(ValueError):
    pass


class AddonAPI:
    """Versioned extension API. API v1 is actions-only; v2 adds sources/playback."""
    def __init__(self, app, addon_id, api_version=1):
        self.app = app
        self.addon_id = addon_id
        self.api_version = int(api_version)

    def toast(self, message, ok=True):
        self.app.toast("[%s] %s" % (self.addon_id, str(message)[:100]), ok=ok)

    def log(self, message):
        self.app.log_addon(self.addon_id, message)

    def get_setting(self, key, default=None):
        return self.app.cfg.get("addon:%s:%s" % (self.addon_id, key), default)

    def set_setting(self, key, value):
        self.app.cfg.set("addon:%s:%s" % (self.addon_id, key), value)

    def channels(self):
        """Read-only snapshot of channels from the core playlist."""
        return tuple(self.app.playlist.channels if self.app.playlist else ())

    def register_source(self, source_id, label, loader, play=None):
        """Register a source provider. Available only to API v2 add-ons.

        loader() must return an iterable of rintroflix.m3u.Channel instances.
        Optional play(channel) may handle playback itself and return True; False
        or None delegates to the core playback adapter.
        """
        if self.api_version < 2:
            raise AddonError("register_source requires add-on API v2")
        if not callable(loader):
            raise AddonError("Source loader must be callable")
        if play is not None and not callable(play):
            raise AddonError("Source play hook must be callable")
        self.app.addons.register_source(self.addon_id, source_id, label, loader, play)


class AddonManager:
    def __init__(self, app):
        self.app = app
        self.root = C.ADDON_DIR
        self.root.mkdir(parents=True, exist_ok=True)
        self.items = []
        self.actions = []
        self.sources = []
        self.errors = []
        self.discover(load_enabled=False)

    @staticmethod
    def _read_manifest(folder):
        if folder.is_symlink():
            raise AddonError("Add-on package directory must not be a symlink")
        path = folder / "addon.json"
        if path.is_symlink():
            raise AddonError("Add-on manifest must not be a symlink")
        try:
            manifest_stat = path.lstat()
        except OSError as exc:
            raise AddonError("Invalid addon.json: %s" % exc)
        if not stat.S_ISREG(manifest_stat.st_mode):
            raise AddonError("Add-on manifest must be a regular file")
        if manifest_stat.st_size > MAX_ADDON_MANIFEST_BYTES:
            raise AddonError("Add-on manifest exceeds the 64 KiB size limit")
        try:
            payload = path.read_bytes()
            if len(payload) > MAX_ADDON_MANIFEST_BYTES:
                raise AddonError("Add-on manifest exceeds the 64 KiB size limit")
            data = json.loads(payload.decode("utf-8"))
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            raise AddonError("Invalid addon.json: %s" % exc)
        if not isinstance(data, dict):
            raise AddonError("addon.json must contain an object")
        addon_id = data.get("id")
        if not isinstance(addon_id, str) or not ID_RE.fullmatch(addon_id):
            raise AddonError("Add-on ID must be a valid string identifier")
        raw_api_version = data.get("api_version", 0)
        if isinstance(raw_api_version, bool) or not isinstance(raw_api_version, int):
            raise AddonError("Add-on API version must be an integer")
        api_version = raw_api_version
        if api_version not in SUPPORTED_API_VERSIONS:
            raise AddonError("Unsupported add-on API version (supported: 1, 2)")
        entry = data.get("entrypoint", "addon.py")
        if not isinstance(entry, str) or not entry:
            raise AddonError("Add-on entry point must be a non-empty string")
        p = PurePosixPath(entry)
        if p.is_absolute() or ".." in p.parts or not entry.endswith(".py"):
            raise AddonError("Invalid add-on entry point")
        entry_path = folder.joinpath(*p.parts)
        current = folder
        for part in p.parts:
            current = current / part
            if current.is_symlink():
                raise AddonError("Add-on entry point must not traverse symlinks")
        try:
            resolved_folder = folder.resolve(strict=True)
            resolved_entry = entry_path.resolve(strict=True)
            resolved_entry.relative_to(resolved_folder)
        except (OSError, ValueError):
            raise AddonError("Add-on entry point is missing or escapes its package")
        if not resolved_entry.is_file():
            raise AddonError("Add-on entry point is missing")
        data.setdefault("name", addon_id)
        data.setdefault("version", "0.0.0")
        data.setdefault("description", "No description provided")
        data.setdefault("capabilities", [])
        capabilities = data["capabilities"]
        if not isinstance(capabilities, list) or any(
            not isinstance(item, str) or item not in SUPPORTED_CAPABILITIES
            for item in capabilities
        ):
            raise AddonError("capabilities must be a list of supported capability names")
        if len(set(capabilities)) != len(capabilities):
            raise AddonError("Add-on capabilities must not contain duplicates")
        if api_version == 1 and {"source", "playback"}.intersection(capabilities):
            raise AddonError("source and playback capabilities require add-on API v2")
        data["capabilities"] = list(capabilities)
        version = data.get("version", "0.0.0")
        if not isinstance(version, str) or not VERSION_RE.fullmatch(version):
            raise AddonError("Add-on version must be a valid string")
        data["version"] = version
        requires = data.get("requires", {})
        if not isinstance(requires, dict):
            raise AddonError("requires must be an object")
        unknown_requirement_fields = set(requires) - {"rintroflix", "addons"}
        if unknown_requirement_fields:
            raise AddonError("Unknown requires fields: %s" % ", ".join(sorted(unknown_requirement_fields)))
        app_constraint = requires.get("rintroflix", "")
        if not isinstance(app_constraint, str) or (app_constraint and _constraint_parts(app_constraint) is None):
            raise AddonError("Invalid RintrofliX version constraint")
        addon_requirements = requires.get("addons", {})
        if not isinstance(addon_requirements, dict):
            raise AddonError("requires.addons must be an object")
        for dependency_id, constraint in addon_requirements.items():
            if not ID_RE.fullmatch(str(dependency_id)) or _constraint_parts(constraint) is None:
                raise AddonError("Invalid add-on dependency declaration")
        data["requires"] = {"rintroflix": app_constraint, "addons": addon_requirements}
        return data

    def discover(self, load_enabled=False):
        enabled = set(self.app.cfg.get("enabled_addons", []))
        self.items = []
        self.errors = []
        for folder in sorted(self.root.iterdir()) if self.root.exists() else []:
            if not folder.is_dir() or folder.name.startswith("."):
                continue
            try:
                manifest = self._read_manifest(folder)
                self.items.append({"folder": folder, "manifest": manifest,
                                   "enabled": manifest["id"] in enabled})
            except AddonError as exc:
                self.errors.append((folder.name, str(exc)))
        if load_enabled:
            self.load_enabled()
        return self.items

    def register_source(self, addon_id, source_id, label, loader, play=None):
        source_id = str(source_id or "").strip().lower()
        if not ID_RE.fullmatch(source_id):
            raise AddonError("Invalid source ID")
        if any(item["id"] == source_id for item in self.sources):
            raise AddonError("Duplicate source ID: " + source_id)
        self.sources.append({"id": source_id, "addon_id": addon_id,
                             "label": str(label or source_id)[:64],
                             "loader": loader, "play": play})

    def channels(self):
        """Load registered source channels; isolate provider failures."""
        from .m3u import Channel
        result = []
        for source in self.sources:
            try:
                provided = source["loader"]()
                if provided is None:
                    continue
                for channel in provided:
                    if not isinstance(channel, Channel):
                        raise AddonError("Source %s returned a non-Channel item" % source["id"])
                    channel._rfx_source_id = source["id"]
                    channel._rfx_source_label = source["label"]
                    result.append(channel)
            except Exception as exc:
                self.errors.append((source["addon_id"], "Source %s failed: %s" % (source["id"], str(exc)[:100])))
                self.app.log_addon(source["addon_id"], "Source %s failed: %s" % (source["id"], exc))
        return result

    def play_channel(self, channel):
        source_id = getattr(channel, "_rfx_source_id", None)
        if not source_id:
            return False
        source = next((item for item in self.sources if item["id"] == source_id), None)
        if not source or not source.get("play"):
            return False
        try:
            return source["play"](channel) is True
        except Exception as exc:
            self.app.log_addon(source["addon_id"], "Playback hook failed: %s" % exc)
            self.app.toast("Source playback failed", ok=False)
            return True

    def load_enabled(self):
        self.actions = []
        self.sources = []
        enabled = set(self.app.cfg.get("enabled_addons", []))
        for item in self.items:
            manifest = item["manifest"]
            addon_id = manifest["id"]
            if addon_id not in enabled:
                continue
            try:
                problems = self.compatibility_errors(manifest, enabled)
                if problems:
                    raise AddonError("; ".join(problems))
                entry = item["folder"] / manifest.get("entrypoint", "addon.py")
                spec = importlib.util.spec_from_file_location("rintroflix_addon_" + addon_id, str(entry))
                if spec is None or spec.loader is None:
                    raise AddonError("Cannot load entry point")
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                register = getattr(module, "register", None)
                if not callable(register):
                    raise AddonError("Add-on must export register(api)")
                api_version = int(manifest.get("api_version", 1))
                registered = register(AddonAPI(self.app, addon_id, api_version)) or []
                if not isinstance(registered, (tuple, list)):
                    raise AddonError("register(api) must return a list")
                for action in registered:
                    if not isinstance(action, dict) or not callable(action.get("action")):
                        continue
                    label = str(action.get("label", "Add-on action"))[:64]
                    self.actions.append({"addon_id": addon_id, "label": label,
                                         "description": str(action.get("description", ""))[:100],
                                         "action": action["action"]})
            except Exception as exc:
                self.errors.append((addon_id, "Load failed: %s" % str(exc)[:120]))

    def compatibility_errors(self, manifest, enabled_ids=None):
        """Return unmet runtime/add-on requirements, including transitive dependencies."""
        from .config import APP_VERSION
        errors = []
        requires = manifest.get("requires", {})
        app_constraint = requires.get("rintroflix", "")
        if app_constraint and not _satisfies(APP_VERSION, app_constraint):
            errors.append("Requires RintrofliX %s (current %s)" % (app_constraint, APP_VERSION))
        enabled = set(self.app.cfg.get("enabled_addons", []) if enabled_ids is None else enabled_ids)
        installed = {item["manifest"]["id"]: item["manifest"] for item in self.items}
        root_id = manifest.get("id", "<root>")
        visited = set()
        emitted = set()

        def add_error(message):
            if message not in emitted:
                emitted.add(message)
                errors.append(message)

        def visit(owner_id, owner_manifest, stack):
            dependencies = owner_manifest.get("requires", {}).get("addons", {})
            for dependency_id, constraint in sorted(dependencies.items()):
                if dependency_id in stack:
                    add_error("Dependency cycle: " + " -> ".join(stack + (dependency_id,)))
                    continue
                if dependency_id not in enabled:
                    add_error("Dependency %s is not enabled" % dependency_id)
                dependency = installed.get(dependency_id)
                if dependency is None:
                    add_error("Dependency %s is not installed" % dependency_id)
                    continue
                if not _satisfies(dependency.get("version", "0.0.0"), constraint):
                    add_error("Dependency %s requires version %s" % (dependency_id, constraint))
                    continue
                if dependency_id not in enabled or dependency_id in visited:
                    continue
                if len(stack) >= MAX_DEPENDENCY_DEPTH:
                    add_error(
                        "Dependency chain exceeds %s add-ons: %s"
                        % (MAX_DEPENDENCY_DEPTH, " -> ".join(stack + (dependency_id,)))
                    )
                    continue
                if len(visited) >= MAX_DEPENDENCY_NODES:
                    add_error(
                        "Dependency graph exceeds %s unique add-ons"
                        % MAX_DEPENDENCY_NODES
                    )
                    continue
                visited.add(dependency_id)
                visit(dependency_id, dependency, stack + (dependency_id,))

        visit(root_id, manifest, (root_id,))
        return errors

    def set_enabled(self, addon_id, enabled):
        ids = list(self.app.cfg.get("enabled_addons", []))
        ids = [item for item in ids if item != addon_id]
        if enabled:
            item = next((x for x in self.items if x["manifest"]["id"] == addon_id), None)
            if not item:
                raise AddonError("Add-on is not installed")
            errors = self.compatibility_errors(item["manifest"], ids)
            if errors:
                raise AddonError("; ".join(errors))
            ids.append(addon_id)
        else:
            dependents = []
            for item in self.items:
                other_id = item["manifest"]["id"]
                if other_id in ids and addon_id in item["manifest"].get("requires", {}).get("addons", {}):
                    dependents.append(other_id)
            if dependents:
                raise AddonError("Disable dependent add-ons first: " + ", ".join(dependents))
        self.app.cfg.set("enabled_addons", ids)
        self.discover(load_enabled=False)

    def remove(self, addon_id):
        item = next((x for x in self.items if x["manifest"]["id"] == addon_id), None)
        if not item:
            return False
        shutil.rmtree(item["folder"])
        self.set_enabled(addon_id, False)
        self.discover(load_enabled=False)
        return True

    def install_archive(self, archive_path):
        source = Path(archive_path)
        if not source.is_file() or source.stat().st_size > MAX_ARCHIVE_BYTES:
            raise AddonError("Archive missing or larger than 12 MB")
        if source.suffix.lower() not in (".zip", ".rfxaddon"):
            raise AddonError("Choose a .rfxaddon or .zip package")
        if self.root.is_symlink():
            raise AddonError("Add-on storage directory must not be a symlink")
        staging = Path(tempfile.mkdtemp(prefix=".addon-install-", dir=str(self.root)))
        try:
            with zipfile.ZipFile(source, "r") as archive:
                members = archive.infolist()
                if not members:
                    raise AddonError("Add-on archive is empty")
                if len(members) > MAX_ARCHIVE_ENTRIES:
                    raise AddonError("Add-on archive exceeds 256 entries")
                expanded = sum(max(0, info.file_size) for info in members)
                if expanded > MAX_EXPANDED_BYTES:
                    raise AddonError("Expanded package exceeds 24 MB")
                manifest_members = [
                    info for info in members
                    if PurePosixPath(info.filename.rstrip("/")).name.casefold() == "addon.json"
                ]
                if len(manifest_members) != 1 or manifest_members[0].is_dir():
                    raise AddonError("Package must contain exactly one regular addon.json")
                manifest_member = manifest_members[0]
                manifest_path = PurePosixPath(manifest_member.filename)
                if manifest_path.name != "addon.json":
                    raise AddonError("Add-on manifest filename must be exactly addon.json")
                prefix_parts = manifest_path.parent.parts if str(manifest_path.parent) != "." else ()
                seen = set()
                entry_types = {}
                for info in members:
                    name = info.filename
                    is_dir = info.is_dir()
                    raw_name = name[:-1] if is_dir and name.endswith("/") else name
                    if (
                        not raw_name
                        or name.startswith("/")
                        or "\\" in name
                        or ":" in name
                        or len(raw_name.encode("utf-8", errors="surrogatepass")) > MAX_ARCHIVE_PATH_BYTES
                        or any(part in {"", ".", ".."} for part in raw_name.split("/"))
                        or any(unicodedata.category(character) in {"Cc", "Cf", "Cs"} for character in name)
                        or raw_name != unicodedata.normalize("NFC", raw_name)
                    ):
                        raise AddonError("Unsafe or ambiguous path in add-on archive")
                    if info.flag_bits & 0x1:
                        raise AddonError("Encrypted add-on archive entries are not allowed")
                    mode = (info.external_attr >> 16) & 0o170000
                    if mode not in (0, stat.S_IFREG, stat.S_IFDIR):
                        raise AddonError("Special files are not allowed")
                    if (is_dir and mode == stat.S_IFREG) or (not is_dir and mode == stat.S_IFDIR):
                        raise AddonError("Archive entry type does not match its path")
                    raw_parts = tuple(raw_name.split("/"))
                    if prefix_parts:
                        if raw_parts[:len(prefix_parts)] != prefix_parts:
                            raise AddonError("All package members must be inside the manifest directory")
                        relative_parts = raw_parts[len(prefix_parts):]
                    else:
                        relative_parts = raw_parts
                    if not relative_parts:
                        if not is_dir:
                            raise AddonError("Package root entry must be a directory")
                        continue
                    relative = PurePosixPath(*relative_parts)
                    folded = relative.as_posix().casefold()
                    if folded in seen:
                        raise AddonError("Duplicate or case-colliding path in add-on archive")
                    ancestors = [
                        "/".join(relative_parts[:index]).casefold()
                        for index in range(1, len(relative_parts))
                    ]
                    if any(entry_types.get(parent) is False for parent in ancestors):
                        raise AddonError("Add-on archive file is used as a parent directory")
                    if not is_dir and any(existing.startswith(folded + "/") for existing in entry_types):
                        raise AddonError("Add-on archive file collides with an existing directory")
                    seen.add(folded)
                    entry_types[folded] = is_dir
                    target = staging.joinpath(*relative_parts)
                    if is_dir:
                        target.mkdir(parents=True, exist_ok=True)
                        continue
                    # Keep package surface deliberately small and auditable.
                    if target.suffix.lower() not in (".py", ".json", ".md", ".txt", ".png", ".jpg", ".jpeg", ".svg"):
                        raise AddonError("Unsupported file type in add-on: " + target.suffix)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with archive.open(info) as src, target.open("wb") as dst:
                        shutil.copyfileobj(src, dst)
            manifest = self._read_manifest(staging)
            destination = self.root / manifest["id"]
            if destination.exists():
                raise AddonError("An add-on with this ID is already installed")
            staging.rename(destination)
            self.discover(load_enabled=False)
            return manifest
        except Exception:
            shutil.rmtree(staging, ignore_errors=True)
            raise
        finally:
            if staging.exists():
                shutil.rmtree(staging, ignore_errors=True)
