# Release gates

| Phase | Available | Next acceptance test |
|---|---|---|
| Discovery | Interview guide and permission checklist | Record a baseline review with a consenting coach |
| Private library | Local browser sessions, PostgreSQL, limited MP4 upload and playback | Introduce persistent accounts, organization roles, migrations, deletion and retention tests before athlete footage |
| Review | Manual labels, player and team search, revision history, undo and rally playback | Test full-match navigation, frame-accurate stepping and interleaved reviewers |
| Processing | Synchronous FFmpeg motion scan | Move jobs to a bounded queue and verify retry, cancellation and recovery from worker failure |
| Models | Consent-gated label export, offline CPU spotting baseline and synthetic TPU script | Verify device metrics, clear dataset rights, double-label samples and freeze match and venue splits before training |
| Reporting | Confirmed counts, sample sizes, media links and browser PDF | Store immutable report versions and test links with authenticated recipients |
| Pilot | Synthetic workflow tested | Measure review time, false positives and corrections with an authorized match before offering a paid pilot |
| Expansion | Manual player labels | Validate tracking and court calibration before adding location maps, player profiles, opposition analytics and evidence-based assistant queries |

## Motion v1

FFmpeg samples at 4 Hz and reduces frames to 96 × 54 for luminance differences. The original file stays intact. A difference of at least 2 counts as activity. Six active samples qualify a candidate and four consecutive inactive samples split windows. Each candidate includes a 250 ms lead and up to 500 ms after the last active sample. These are provisional thresholds. Camera movement and cuts may cause spurious detections. Low movement can hide rallies.

The scan runs inside a request with a 90-second subprocess timeout. Match ID, algorithm version and interval determine a stable event ID. A repeated scan preserves corrections. Manual rally overlaps still require review.

## Synthetic verification

Run the README tests. Chrome uses an FFmpeg testsrc2 recording, 320 × 180, three seconds, H.264. Two scans yielded one pending suggestion. After changing a confirmed serve to attack and undoing, the reloaded report contained one home serve and zero attacks. The pending suggestion did not affect the verified sample. Chrome generated a PDF and checked the report width at 375 px. The API tests also cover a static recording, unauthorized access, conflicting revisions, invalid timing and byte range playback. No sports accuracy was measured.
