# Add-on Manifest Input Limits

Add-on discovery treats local package metadata as untrusted input. Before JSON parsing, the manager now:

- rejects symlink manifests;
- uses `lstat` and accepts only regular files (so a FIFO or device cannot block discovery);
- enforces a 64 KiB manifest ceiling both from file metadata and on the bytes actually read;
- decodes strict UTF-8 before parsing JSON.

This limit applies to `addon.json`, not to add-on archive payloads; archive compressed and expanded byte budgets remain separate. It also does not sandbox Python add-on code. Enabling an add-on still executes trusted local code and must remain an explicit user action.

Host tests cover oversized metadata and non-regular FIFO input. Physical muOS playback and add-on UX remain separate qualification gates.
