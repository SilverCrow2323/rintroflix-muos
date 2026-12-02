from types import SimpleNamespace

from rintroflix.addons import AddonManager


class FakeConfig:
    def __init__(self, enabled):
        self.enabled = list(enabled)

    def get(self, key, default=None):
        if key == "enabled_addons":
            return list(self.enabled)
        return default


def _manager(manifests, enabled):
    manager = AddonManager.__new__(AddonManager)
    manager.app = SimpleNamespace(cfg=FakeConfig(enabled))
    manager.items = [{"manifest": manifest} for manifest in manifests]
    return manager


def _manifest(addon_id, version="1.0", dependencies=None):
    return {
        "id": addon_id,
        "version": version,
        "requires": {"rintroflix": "", "addons": dependencies or {}},
    }


def test_accepts_a_satisfied_transitive_dependency_chain():
    root = _manifest("root", dependencies={"middle": ">=1.0"})
    middle = _manifest("middle", dependencies={"leaf": ">=1.0"})
    leaf = _manifest("leaf")
    manager = _manager([root, middle, leaf], ["root", "middle", "leaf"])

    assert manager.compatibility_errors(root, ["root", "middle", "leaf"]) == []


def test_reports_a_disabled_transitive_dependency():
    root = _manifest("root", dependencies={"middle": ">=1.0"})
    middle = _manifest("middle", dependencies={"leaf": ">=1.0"})
    leaf = _manifest("leaf")
    manager = _manager([root, middle, leaf], ["root", "middle"])

    errors = manager.compatibility_errors(root, ["root", "middle"])
    assert "Dependency leaf is not enabled" in errors


def test_reports_an_incompatible_transitive_dependency_version():
    root = _manifest("root", dependencies={"middle": ">=1.0"})
    middle = _manifest("middle", dependencies={"leaf": ">=2.0"})
    leaf = _manifest("leaf", version="1.5")
    manager = _manager([root, middle, leaf], ["root", "middle", "leaf"])

    errors = manager.compatibility_errors(root, ["root", "middle", "leaf"])
    assert "Dependency leaf requires version >=2.0" in errors


def test_rejects_dependency_cycles_with_the_cycle_path():
    root = _manifest("root", dependencies={"middle": ">=1.0"})
    middle = _manifest("middle", dependencies={"root": ">=1.0"})
    manager = _manager([root, middle], ["root", "middle"])

    errors = manager.compatibility_errors(root, ["root", "middle"])
    assert "Dependency cycle: root -> middle -> root" in errors
