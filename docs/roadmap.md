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


## Add-on dependency-safe removal — 2026-11-29

- [x] Check dependency state before destructive removal by disabling the add-on first.
- [x] Preserve installed directories and enabled configuration when an active dependent blocks removal.
- [x] Add regression tests for blocked dependency removal and successful standalone removal.
- Evidence: [Source sanity run #46271904431](https://github.com/SilverCrow2323/rintroflix-muos/actions/runs/46271904431) passed, including the add-on archive/dependency regression suite.
- Remaining gates: complete 2.6.4 source mirror, license review, artwork/font provenance and physical muOS playback tests.

## Add-on archive source path hardening — 2026-11-29

- [x] Reject an add-on archive path when the file itself or any parent component is a symbolic link.
- [x] Add regression tests for direct archive symlinks and archives reached through a symlinked parent; both assert that the add-on store remains untouched.
- Evidence: [Source sanity checks #46276740533](https://github.com/SilverCrow2323/rintroflix-muos/actions/runs/46276740533) passed the complete source compile and add-on archive/dependency regression job.
- The repository remains a partial source mirror. This does not certify playback, the full 2.6.4 application tree, add-on publisher identity or physical muOS behavior.

## Add-on archive safety and runtime verification — 2026-11-29

- [x] Verify all runtime entry points and compile the complete Python application source.
- [x] Run shell syntax checks, add-on archive security regressions and imported core-module validation.
- Evidence: [application CI run #46277082302](https://github.com/SilverCrow2323/rintroflix-muos/actions/runs/46277082302) passed.
- Next gate: reconcile the GitHub mirror with the full 2.6.4 working tree, audit artwork/font licensing and test IPTV, local media, network loss and add-on install/rollback on physical muOS hardware.


## Add-on storage-root parent hardening — 2026-11-29

- [x] Reject a symlink in any existing parent component of the configured add-on storage root before directory creation or archive staging.
- [x] Re-check the lexical path after root creation so the returned storage path is still free of symlink components.
- [x] Add host regressions for constructor-time refusal and install-time revalidation; both assert that the symlink target is not modified.
- [ ] Verify the updated archive/dependency regression suite and source compile on this PR head.
- The add-on store remains local and unsigned: this does not authenticate publishers, sandbox Python add-ons or certify physical muOS behavior.
