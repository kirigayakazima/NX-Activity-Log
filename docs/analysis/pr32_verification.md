### On-hardware verification (second export, after installing this build)

Installed the NRO built from `c9eefac` on a real console (HOS 23.0.1 / Atmosphère 1.12.1) and exported
the play log again. Comparing the export taken before the change (`2026-11-28`, 70 titles / 1,119 events)
with the one after (`2026-12-20`, 81 titles / 2,468 events):

| | before | after |
|---|---|---|
| titles | 70 | 81 |
| events | 1,119 | 2,468 |
| launches (sum of summaries) | 169 | 358 |
| playtime (sum of summaries) | 47h48m17s | 78h02m46s |

**Titles that appear for the first time** (116 launches, 15h52m01s in total) — all of them have zero
account events in their event stream, exactly the case this PR is about:

- `tico` 37m51s, `RetroArch` 9m58s, `WoPlay` 1 launch/23m26s
- `GBAStation` under **two different title IDs** (`01001F5010DFA001` 51 launches/6h27m35s and
  `0545E6F32C72A000` 17 launches/2h14m52s) — the console switched IDs mid-history, both were invisible before
- `地下城与勇士` 18 launches/4h21m49s and `地下城与勇士 联机版` 13 launches/1h32m31s (DNF ports)
- `新剑侠情缘` 2m21s, plus installed homebrew that has global events (`sphaira`, `Homebrew menu`, the app itself)

**Sessions recovered on titles that already existed** (73 launches, 14h22m28s): for example
*Kirby's Return to Dream Land Deluxe* 2 → 13 launches (669 s → 6,574 s), *終将凋零的镜花* 1 → 7 launches
(8 s → 9,213 s), *Lost Ruins* 11 → 22 launches (24,123 s → 30,584 s). These sessions were already in the
global PDM log; the old code dropped them because no account event was recorded.

**Regression checks**

- For the 70 titles present in both exports, the sessions that *do* contain an account event still add up to
  the previous summaries; the only differences are the pre-existing 1–17 s rounding gaps from the
  `max(events, PDM statistics)` logic in #31, and *Labyrinth of Refrain*'s launch count (summary 4 vs 2
  `Launched` events, a PDM anomaly that #31's `max()` surfaces).
- Every newly listed title's `summary.playtime` equals the recomputed `Gained Focus → Lost Focus` sum
  (e.g. DNF 15,709 s, DNF co-op 5,551 s, GBAStation 23,255 s / 8,092 s), and `summary.launches` equals the
  number of rebuilt sessions.
- 13 sessions in the whole export have no `Closed` event (crash / truncated log); their time is still
  counted correctly up to the last `Lost Focus`.

The audit script used for these numbers is in the fork under `docs/analysis/playtime_audit.py`
(path-independent; it reads the newest `snapshots/export-*.json`).
