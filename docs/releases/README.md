# Releases

Builds of this fork's `custom/looma-build` branch. Each build is produced by the
`Build Custom NRO` GitHub Actions workflow (`.github/workflows/build-nro.yml`) in the
`devkitpro/devkita64` container against the latest `switchbrew/libnx`.

The `.nro` files themselves are **not committed** here (`*.nro` is git-ignored); download
them from the workflow run's artifact instead. The hashes below identify the exact binaries.

## v2 — `4023bca` (current)

| | |
|---|---|
| Commit | `4023bca83544842152aeb91ab1b66e9b076779db` |
| Contents | v1 export fix + **unassigned sessions** (`Fixes #27`) |
| Workflow run | [50593651650](https://github.com/kirigayakazima/NX-Activity-Log/actions/runs/50593651650) — success |
| Artifact | `NX-Activity-Log-nro` (4,831,110 B zip) |
| NRO size | 10,939,577 B |
| SHA-256 | `3DEDEF290CEEEB7A84D9C9622587E7FB649D7C53C25AC48581A71FBCB0B91489` |
| Deployed | yes — `/switch/NX-Activity-Log/NX-Activity-Log.nro` on the test console |

## v1 — `4701a9f`

| | |
|---|---|
| Commit | `4701a9ff08f0ae091113d326c05700d0f6304ceb` |
| Contents | streaming UTF-8-safe JSON export, stats safety (`Fixes #29`), CI workflow |
| Workflow run | [46150740018](https://github.com/kirigayakazima/NX-Activity-Log/actions/runs/46150740018) — success |
| Artifact | `NX-Activity-Log-nro` (4,829,712 B zip) |
| NRO size | 10,935,481 B |
| SHA-256 | `43633776FC3117FC01CF439E7D47696534D2BAD95D10A35E4D32F7BA2D2D8225` |
| Deployed | replaced by v2; previous file kept as `NX-Activity-Log.nro.installed-before-v2` |

## Installing

Copy the `.nro` to `/switch/NX-Activity-Log/NX-Activity-Log.nro` on the SD card.

Note for MTP transfers (DBI responder): it refuses to overwrite an existing file with the same
name. Upload under a temporary name and rename afterwards — see `docs/tools/wpd/README.md`.

## Builds are not bit-reproducible

The workflow clones the latest `switchbrew/libnx` on every run (`make install`) instead of pinning a
revision, and the toolchain image is `devkitpro/devkita64:latest`. Rebuilding the same commit therefore
produces a different binary: rebuilding `4023bca` on 2026-12-20 (run 50602498261) yielded the same
10,939,577 B size but SHA-256 `CC13D2B9713F6633…` instead of `3DEDEF29…`, differing from byte 64 onward
(libnx/build-id changes, not source changes). Use the SHA-256 of the run you actually downloaded, and pin
`libnx` to a commit if reproducible output matters.
