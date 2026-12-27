# VolleyAI

VolleyAI aims to help volleyball coaches find rallies, verify serves and attacks, and share match reports backed by video.

**Stage** — Product definition. The first release targets university teams, academies and competitive clubs in India.

## First pilot

A coach independently uploads one authorized fixed-camera match, corrects suggested events, checks the clips behind the totals and exports a PDF. Measure review time against the coach's current process and ask whether they would use it for another match.

## Build order

| Milestone | Acceptance check |
|---|---|
| Discovery and rights | Document the manual workflow and secure permission for a sample match |
| Private match library | A team can upload, reopen and seek a recording. Another team cannot access it |
| Review editor | Save, edit, filter and undo timestamped actions across reloads |
| Processing | A separate worker proposes editable rally boundaries and actions with model provenance |
| Report | Confirmed counts reconcile with linked clips and PDF totals |
| Pilot | Observe independent use and record corrections, elapsed time and repeat interest |

The proposed local stack uses Next.js and TypeScript, FastAPI, PostgreSQL, Redis and an FFmpeg/PyTorch worker. Start with synthetic fixtures. Keep recordings, credentials, trained weights, private notes and raw outputs out of this public repository.
