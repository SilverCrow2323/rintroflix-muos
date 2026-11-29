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

## Source-mirror release gate

- [x] Keep the source-import ledger synchronized with the checked-out runtime modules.
- [x] Add host regression tests for missing, stale, review-required and path-traversal ledger entries.
- [x] Make the .muxapp builder refuse release packaging while any source item remains pending or review-required.
- [ ] Import and license the remaining fonts and artwork, complete the full application test suite, and record RG35XX H device validation.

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

## Release readiness verification — 2026-11-28

### 2.6.x safety hardening (maintenance gate)

- [x] Reject symlinked add-on storage roots during manager initialization and re-check the root before discovery, activation, removal and archive installation.
- [x] Add host regressions for a symlinked root at construction and a root replaced by a symlink before installation.
- [x] Keep archive member-count, expanded-size, per-file-size, compression-ratio, path and entrypoint checks in the add-on install path.
- [x] Verify the source-sanity workflow on the code branch: [run #46182407093](https://github.com/SilverCrow2323/rintroflix-muos/actions/runs/46182407093) passed.
- [ ] Import and reconcile the complete 2.6.4 working tree, including UI/player modules, artwork and fonts with verified provenance/licensing.
- [ ] Validate installation, controller navigation, MPV playback, audio/subtitles, resume and repeated launch/exit on a physical RG35XX H / muOS device.

**Release decision:** no 2.6.x maintenance release is ready until the source mirror is complete and the physical muOS playback matrix is recorded. SHA-256 integrity does not authenticate add-on publishers; signed repository metadata remains a separate future security milestone.
