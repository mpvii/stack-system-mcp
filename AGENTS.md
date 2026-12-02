# Working on stack-system-mcp

This repository is an MCP server for a person's own TheStack System account. It
is public, so **nothing personal belongs in it** — no real name, email, club,
course, account id, session cookie, token or captured HTML. Fixtures in
`tests/fixtures.py` are invented and must stay that way. `samples/` is
git-ignored and holds raw account data on a developer machine only.

## The one hard rule

**Do not add a write.** The server may read the account; it may not start,
finish, edit, delete or migrate anything.

In particular, `ts2_nextActiveProgramSession` is **not** a read. The app calls it
when the user taps *Start Session*, and the returned object carries
`started`/`finished` timestamps set to the call time and empty `swings`. It can
materialise a session. It is deliberately not in `client.py`'s allow-list of
tools or in `discover`. Do not expose it, even as a "preview".

Also never call:

- `ts2_ensureLegacyDataMigrated` — the web app calls it on load; it writes.
- `ts2_startProgram`, `ts2_cancelActiveProgram`, `ts2_archiveActiveProgram`,
  `ts2_deleteProgram`, `ts2_undeleteProgram`, `ts2_archiveStatsRound`,
  `ts2_postWhsScore`, `ts2_requestGolferProductAccess` and the other
  `ts2_*` verbs that are not reads.

The allowed callables are exactly those used in `service.py`, and the boundary
is enforced by `client.ALLOWED_CALLS`: `ts2_verifyAccess`, `ts2_getHomeMetrics`,
`ts2_getStatsHomeStats`, `ts2_calcProgramStats`, `ts2_calcLifetimeShareStats`,
`ts2_calcBaselineShareStats`, `ts2_getCheckpoint`, `ts2_getTemplates`. Adding a
new read means adding it in both places, with a test.

Firestore access is `GET` only, for `users/{uid}` and `profiles/{activeProfileId}`.

## Verified backend facts (Dec 2026)

- Web app: `https://app.thestacksystem.com`, a Next.js SPA. Firebase project
  `the-stack-482f9`; callables run in `us-central1`.
- Auth is Firebase Auth. The app persists the user in IndexedDB
  (`firebaseLocalStorageDb` / `firebaseLocalStorage`, key
  `firebase:authUser:<public web API key>:[DEFAULT]`). Login reads that record;
  it never sees the password.
- ID tokens last an hour. Refresh with
  `POST https://securetoken.googleapis.com/v1/token?key=<apiKey>` and
  `grant_type=refresh_token`; the response rotates the refresh token.
- One account can hold several golfers. `users/{uid}.activeProfileId` is the
  active golfer; their doc is `profiles/{activeProfileId}`. The primary golfer's
  id is the uid.
- **The active programme's id is the active profile id**, so
  `ts2_calcProgramStats({profileId, programId: profileId})` returns the active
  programme's aggregate stats. `programId` can also be a completed programme or
  checkpoint id (the baseline id is on `profiles/{id}.recentProgramId`).
- `profiles/{id}.recentSpeeds` holds the latest session's set peaks:
  `{name: "<club>.<arms>.<intent>", grams, speed}`. `latestSessionFinished` dates
  it. It is not a full session history.
- Realtime Database is present (`the-stack-482f9.firebaseio.com`) but a bare ID
  token is rejected; the web app does not use it for these reads. Do not add an
  RTDB path without proving the rules allow it.
- `ts2_getHomeMetrics` returns `cards` (`speed`, `stats`, `wedging`, `putting`,
  `practice`, `learning`) and `header.programLabel`.
- `ts2_getStatsHomeStats` is **golf** stats (rounds, strokes gained), not speed
  training. It is exposed as `stack_rounds`.
- `ts2_getCheckpoint` wants
  `{locale, profileId, prevId, prevFinished, prevGritWindow, recent}`; the
  `recent: true` form returns the latest checkpoint.
- `ts2_getTemplates` returns the catalogue, including a `Checkpoint` entry that
  `parse.templates` filters out.
- The app itself makes one Firestore write on load (device metadata on
  `users/{uid}`) and calls `ts2_ensureLegacyDataMigrated`. Neither is this
  server's behaviour.

## Shapes

`parse.py` is pure and tested against invented fixtures. When a backend shape
changes, update the fixture **and** the parser, then run `discover` against the
real account to confirm. Keep the tool output small: numbers and short labels,
not raw documents. Never add a field that only a human's account could supply.

## Commands

```bash
uv sync --extra login
uv run playwright install chromium
uv run stack-system-mcp login
uv run stack-system-mcp status
uv run stack-system-mcp discover
uv run pytest -q
uv run ruff check .
python scripts/privacy_scan.py
```

A running MCP server does not reload on source change: restart the client (or
the server) after editing.

## Release

The shared release action derives the version from commit subjects and tags.
`initial_version` is `v0.1.0`; do not tag by hand. CI (`.github/workflows/ci.yml`)
runs ruff, pytest and the privacy scan on every push and pull request. The
release workflow publishes on `main` only.

Commit subjects should read as release notes, e.g.:

- `Add stack_lifetime for all-time speed gains`
- `Fix checkpoint window parsing`
- `Document the read-only boundary`
