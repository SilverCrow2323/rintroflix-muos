# Roadmap 🚀

The roadmap separates delivered foundations from work that still needs implementation and validation. It is not a promise that every item is already available.

## Release direction

| Milestone | Focus | State |
|---|---|---|
| 2.4.x | API v2 source providers and playback integration | Baseline implemented |
| 2.5.0 | Add-on dependency and compatibility checks | Baseline implemented |
| 2.6.0 | HTTPS repository index and SHA-256 package integrity | Foundation implemented |
| 2.7.x | Repository Manager UI and dynamic add-on settings | Planned |
| 2.8.x | Publisher signatures and trust-key management | Planned / security design required |
| Next | Device QA, release automation and polished onboarding | Ongoing |

## Priority map

```mermaid
quadrantChart
    title Product roadmap priorities
    x-axis Lower effort --> Higher effort
    y-axis Lower impact --> Higher impact
    quadrant-1 Plan carefully
    quadrant-2 Quick wins
    quadrant-3 Defer
    quadrant-4 Build next
    Device QA: [0.35, 0.95]
    Repository UI: [0.62, 0.83]
    Add-on settings UI: [0.48, 0.72]
    Signed metadata: [0.88, 0.90]
    Theme polish: [0.28, 0.54]
```

## Next engineering goals

### 1. Repository Manager
- Add, refresh and remove HTTPS repositories.
- Browse available add-ons and inspect metadata.
- Show digest verification and install outcomes clearly.
- Keep trust warnings visible.

### 2. Dynamic add-on settings
- Define a validated settings schema in each manifest.
- Render controls based on schema types.
- Validate and persist values through the namespaced add-on settings API.
- Never evaluate arbitrary UI code from an add-on manifest.

### 3. Signed repository metadata
- Define a canonical signed-index format.
- Pin publisher public keys locally and expose trust decisions.
- Fail closed when a signature is required but cannot be verified.
- Do not confuse a valid hash with a trusted publisher identity.

### 4. Device validation
- Verify framebuffer ownership and display restoration.
- Test all controller mappings on target hardware.
- Validate MPV IPC, OSD, audio tracks, subtitles and volume readback.
- Check cold boot, resume and repeated launch/exit cycles.

## Definition of done

A feature is not complete merely because its code compiles. It should have automated tests, clear documentation, failure-state handling and—where hardware is involved—a recorded device test.


## 2026-11-30 — add-on compatibility constraints

- [x] Implement PEP 440-compatible `~=` upper bounds: `~=1.2` accepts the 1.x line; `~=1.2.3` accepts only the 1.2.x line.
- [x] Reject the underspecified `~=1` form during manifest validation instead of silently treating it as a valid dependency constraint.
- [x] Add a standard-library unittest matrix and run it in source-sanity CI.
- [ ] Complete the 2.6.4 source mirror, select and document a project license, and validate add-on execution/playback on physical muOS hardware.


## 2026-11-30 — installed add-on path integrity

- [x] Reject symlinked add-on directories/manifests and symlink traversal in installed Python entrypoints.
- [x] Resolve entrypoints strictly and require the resolved file to remain inside its package directory.
- [x] Add positive nested-entrypoint coverage plus manifest, entrypoint and parent-component symlink regressions.
- [ ] Complete the 2.6.4 source mirror and test add-on activation on physical muOS; path checks do not sandbox trusted Python code.


## 2026-12-01 — bounded playlist parsing

- [x] Bound local and remote playlist reads to 4 MiB before parsing.
- [x] Limit line length, channel count, XMLTV source count and per-channel HTTP header count/value size.
- [x] Accept only supported stream schemes with a valid host; keep XMLTV and logo URLs on HTTP(S).
- [x] Add regression coverage for bounds, unsupported schemes, control characters and bounded remote fetches.
- [ ] Validate representative IPTV/EPG playlists and MPV playback on physical muOS hardware.

## 2026-12-01 — add-on metadata type and version-order safety

- [x] Require `api_version` to be a JSON integer; reject booleans, numeric strings and floating-point values instead of coercing them.
- [x] Make dependency comparison fail closed for non-string versions and suffix forms whose ordering is not implemented by the lightweight numeric comparator.
- [x] Add host regressions for boolean/string/float API versions, prerelease/build suffixes and non-string values.
- [ ] Implement a fully specified version-ordering library only after its compatibility and licensing impact is reviewed; validate the full 2.6.4 source mirror and physical muOS playback separately.


## 2026-12-01 — add-on capability manifest contract

- [x] Validate capability declarations as a list of unique supported names.
- [x] Restrict source and playback declarations to API v2 while preserving API v1 actions/settings/notification/logging capabilities.
- [x] Add positive and negative host regressions for API version compatibility, unknown capabilities, duplicates and invalid field types.
- [x] Keep the API-version regression inside the discovered unittest class so CI actually executes it.
- [ ] Validate third-party add-on compatibility and activation on physical muOS; metadata checks do not sandbox Python code.


## 2026-12-01 — malformed playlist port rejection

- [x] Force URL parser port validation before accepting stream, logo or XMLTV URLs; malformed and out-of-range ports fail closed.
- [x] Add a regression covering the same invalid port across stream, logo and EPG metadata.
- [ ] Validate representative IPTV/EPG playlists and MPV playback on physical muOS hardware; parser CI is not playback validation.

## 2026-12-01 — URL control-character rejection

- [x] Reject embedded whitespace and Unicode control/format/surrogate characters before Python URL parsing can silently normalize them.
- [x] Apply the same rule to stream, XMLTV and logo URLs.
- [x] Add a host regression covering a bidi override, tab and NUL across all three URL fields.
- [ ] Keep live provider, TLS behavior and physical muOS playback validation separate from parser tests.

## 2026-12-01 — pull-request test path coverage

- [x] Include tests/** in the pull-request workflow path filter so regression-only commits run the source-sanity suite.
- [x] Keep the source/parser path covered independently of test-only changes.
- [ ] Require a completed workflow on the final PR head before considering the parser hardening validated.


## 2026-12-02 — Transitive add-on dependency evaluation

- [x] Evaluate enabled add-on requirements recursively rather than validating only the root add-on's direct dependencies.
- [x] Detect dependency cycles and report the full cycle path before an add-on is loaded.
- [x] Preserve explicit enabled/installed/version diagnostics and de-duplicate repeated errors in dependency diamonds.
- [x] Add host regression cases for a valid dependency chain, a disabled transitive dependency, an incompatible transitive version and a dependency cycle.
- Add-ons still execute as Python code in the application process; dependency validation is not a sandbox or publisher-authentication mechanism.


## 2026-12-02 — add-on archive namespace integrity

- [x] Bound archive member count and path length before extraction.
- [x] Reject absolute, traversal, backslash, drive-style, control-bearing and non-NFC member paths.
- [x] Reject duplicate/case-colliding members, file/directory prefix conflicts, encrypted entries and special-file types.
- [x] Require exactly one regular, exactly-spelled addon.json and keep every member within its package root.
- [x] Add host regressions for valid install, duplicate entries, path ambiguity, case collisions, prefix collisions and special files.
- [ ] Verify third-party package compatibility and installation on physical muOS; host ZIP tests do not sandbox trusted add-on Python code.


## 2026-12-02 — bounded add-on dependency graph

- [x] Limit recursive dependency depth to 64 add-ons and report the full over-limit chain.
- [x] Limit each compatibility evaluation to 256 unique dependency nodes to bound wide graphs.
- [x] Add host regressions for both deep chains and wide dependency fan-out.
- [ ] Keep dependency validation distinct from code sandboxing and publisher trust; physical muOS activation remains a separate release gate.
