# Add-on Version Constraint Contract

RintrofliX add-on compatibility checks intentionally support a small numeric constraint grammar. This is not a full PEP 440 implementation.

## Accepted syntax

A constraint is an optional operator followed by one to three dot-separated non-negative integer components:

- `1`, `1.2`, `1.2.3` (implicit equality)
- `==`, `>=`, `<=`, `>`, `<`
- `~=` only with at least two components

Prerelease and build suffixes are not accepted. Inputs must be strings; values are not coerced from booleans, numbers, arrays, or objects.

## Compatible-release boundaries

The supported compatible-release operator follows the upper-bound rule:

| Constraint | Accepted interval |
|---|---|
| `~=1.2` | `1.2.0 <= version < 2.0.0` |
| `~=1.2.3` | `1.2.3 <= version < 1.3.0` |

This distinction is important: a two-component constraint permits later minor versions, while a three-component constraint stays within the specified minor line.

## Failure policy

Malformed constraints, non-string versions, prerelease/build suffixes, and values outside the supported grammar fail closed (not compatible). Dependency resolution must not execute add-on code.

## Regression tests

Run:

```sh
python -m unittest tests.test_addon_versions
```

The test module is part of the repository's normal unittest discovery. Keep the `unittest.main()` guard after all test methods so direct execution and discovery exercise the same cases.

## Qualification boundary

These tests validate the host-side version comparison only. They do not prove compatibility with a physical muOS device, playback backend, or third-party add-on.


## Numeric input bound

Each numeric version component is limited to 1–10 decimal digits. The limit applies to both installed add-on versions and dependency constraints before integer conversion. This keeps comparison cost bounded and malformed extreme integers fail closed rather than raising a runtime conversion error.
