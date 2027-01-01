# Provider cache after a restart

After a restart, the tracker shows recent usage during a failed refresh. It hides
unusable values, keeps each account separate, and never saves its access token.

## Sub-features

| Criterion | Case | Required observation |
| --- | --- | --- |
| Fresh matching cache seeds usage after failure | `fresh` | Both cycles return 92% remaining, an error, the saved timestamp, and the stale flag. |
| More than one hour old is unusable | `old` | A 3601-second-old value returns no remaining percentage. |
| Another token is unusable | `foreign` | A different token fingerprint returns no remaining percentage. |
| Corrupt file is ignored | `corrupt` | Truncated JSON returns no remaining percentage and does not crash. |
| Passed reset window is unusable | `reset` | An elapsed reset returns no remaining percentage. |
| The access token is never written | `token` | A rewritten error snapshot has the matching fingerprint and no plaintext token in any cache file. |
| Provider missing from a cycle stays on disk | `missing` | BigModel disappears from the second command response but remains beside Claude in the saved file. |
| The first poll tries a live check | `poll` | The proxy receives one Claude CONNECT; the immediate second cycle sends none. |

## How to get to it (user POV)

Open the main dashboard or tray popup, or use the browser dashboard with `pnpm lan`.
Restart the app during a provider outage. The same backend command supplies those
views. The driver verifies that command and its file effects. Native tray text
requires the separate Mac journey.

## Driving it with the command driver

Preconditions: use the launch command in `../SKILL.md` from a clean shell at the
repository root. The driver supplies all credentials and state.

- Run every case. Compare each unusable-cache result with `fresh`, which differs
  only in the rejected precondition and must show 92%.
- Inspect `missing.json` for both cycle responses and the saved provider set.
- Inspect `token.json` for the rewritten error snapshot and fingerprint.
- Inspect `poll.json` for the CONNECT destination and two response cycles.
- Run the driver against `5e2087f` and confirm `fresh` fails with no value.
- In disposable copies, break each criterion and rerun its case. A passing result
  for a broken criterion means the verification needs correction.

## Gotchas

- Each process starts with an empty in-memory cache. Two cycles share only that
  case's process and home. Cases cannot seed one another.
- An error is expected because the proxy rejects the real request. A ready value
  with no recorded request does not prove restart behavior.
- Reset-expired data can remain in the response's windows. The tray must receive
  no displayable remaining percentage.
- Never count negative cases alone. The old implementation always returns no
  value after failure, so it passes some negative assertions without persistence.
- The driver does not prove the native tray, a successful provider request, or
  the frontend build. Record those checks separately.
