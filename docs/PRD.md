# Match intelligence v0.1

## User and problem

A coach who reviews recordings weekly needs to locate individual actions without replaying an entire match. Test whether first-pass suggestions reduce the total work, including corrections.

## Coach journey and acceptance tests

1. Sign in to a team workspace. Scope matches, media, jobs, revisions and reports to the organization. Test cross-team access using direct URLs and IDs.
2. Enter match name, teams, date, angle and optional notes. Confirm footage permission before upload. Require a fixed full-court view, preferably elevated, with 1080p preferred. Inspect container and codec for MP4/H.264, enforce a configured byte limit and reject corrupt input. Show progress and retry.
3. Reopen the original recording from Matches. Show processing stage and failure reason. Repeating a request with the same idempotency key returns the same job. Preserve source timestamps and support cancellation.
4. Adjust rally start and end. Seek from timeline markers or the event list. Support keyboard playback, frame stepping, speed control and team/action/review filters.
5. Confirm, reject or correct a suggestion. Add missed actions and notes. Persist the original proposal, model version, confidence, reviewer and revision history. Undo creates another revision.
6. Export a dated report with team totals, review coverage, notes, sample sizes and authenticated evidence links. Confirmed serves and attacks count once each. Show unknown actions and missing outcomes separately. Suppress efficiency until outcomes are verified. A zero denominator displays unavailable.

## Regression scenario

Add two confirmed serves for A, one proposed attack for B and one rejected attack for A. Expect A to have two serves and neither team to have a confirmed attack. Confirm B's attack and check that the count becomes one and its link seeks to contact. Undo and reload. B returns to zero. A previously exported snapshot stays unchanged.

## Interface

Use a desktop-first responsive player beside a chronological event list with a timeline below. Show only functional navigation. Use navy #0B1220, surface #151F30, lime #C5F467, blue #5B9CFF and text #F3F5F7. Pair status colors with text. Provide visible focus and a light theme.

## Evaluation gates

Split by match and hold out venues. Match predictions one-to-one to labeled contacts by type at ±500 ms and ±1000 ms. Report both tolerances, sample sizes, precision, recall and F1. Initial targets are serve F1 ≥0.85 and attack F1 ≥0.80. Agree on primary tolerance and rally criteria with coaches before scoring.

Pilot targets are 50% less active review time, ≥95% successful jobs and exact reconciliation of every report count. Record failures and human assistance. These are goals awaiting evaluation.

Defer identity, court maps, tactical advice, live analysis and mobile apps until the review workflow is validated.
