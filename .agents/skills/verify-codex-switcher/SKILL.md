---
name: verify-codex-switcher
description: Verify Codex Switcher provider-cache persistence through its production Rust command with isolated credentials. Use for cache changes and restart regressions, and to identify the separate macOS tray check.
---

# Verify Codex Switcher

## Launch

Run from the checkout root. Read [the feature map](features/README.md) first.
The primary app is a Tauri desktop dashboard, started with `pnpm tauri dev`.
This skill drives its `get_provider_usage` command without a desktop session.

Use Python 3 and the repository's Rust toolchain. Linux needs OpenSSL development
headers for the driver. The default desktop checks also need the Tauri GTK and
WebKit development dependencies. Use an already provisioned environment.

```sh
python3 .agents/skills/verify-codex-switcher/scripts/verify.py --evidence ../codex-switcher-evidence/current
```

The driver copies `src-tauri` into temporary storage, adds [probe.rs](scripts/probe.rs)
as an example, and builds with `--no-default-features --locked -j 4`.
It calls the production command twice in each fresh process. It changes no product
source. It gives each process a temporary home, synthetic credential files, and a
new environment. A local HTTP proxy rejects HTTPS CONNECT requests without
forwarding them. No real provider or account is needed.

Ready means the build succeeds and each result line starts with `PASS`.
There is no persistent server. A failure returns a nonzero exit code.

## Doctor

Confirm the source revision and tools before investigating a failure:

```sh
git rev-parse HEAD
cargo --version
python3 --version
```

Check `build.log` first for build failures. Each case receipt records the request
destinations, process exit, command results, input cache, and saved cache.
Require one rejected Claude request across two cycles. A missing request means
the run did not prove the first-poll behavior.

## Drive

Run the full driver for acceptance. Use `--case fresh`, `old`, `foreign`, `corrupt`,
`reset`, `token`, `missing`, or `poll` only to diagnose a failure.
All rejected-cache cases require the fresh case to pass in the same source run.
The fresh case is their positive control. An always-empty implementation fails it.

Compare the pre-persistence commit without editing the checkout. Require a new,
empty destination for the archive:

```sh
mkdir ../codex-switcher-base
git archive 5e2087f | tar -x -C ../codex-switcher-base
python3 .agents/skills/verify-codex-switcher/scripts/verify.py --source ../codex-switcher-base --evidence ../codex-switcher-evidence/base
```

The base must fail the fresh case.
Passing a negative case on that commit proves nothing by itself.
For each criterion, deliberately break its behavior in a disposable source copy
and rerun its case. Record the actual failure alongside the passing result.
Never mutate the checkout under review.

Run the base build and checks from `src-tauri`, at both the candidate and its base:

```sh
cargo build --lib --locked -j 4
cargo test --lib --locked -j 4
cargo clippy --lib --tests --locked -j 4 -- -D warnings
cargo fmt --check
```

Keep base failures separate from new failures. Do not format unrelated files to
make a repository-wide check green. For frontend changes, also run `pnpm build`
after the repository's documented `pnpm install --frozen-lockfile` setup.

## Evidence

Keep the evidence directory outside Git. Preserve `results.txt`, `build.log`,
`build.jsonl`, and the per-case JSON receipts. Record the source SHA and dirty diff
with the run. Record base and deliberately broken runs in separate directories.
The driver tests observable command output and the actual cache file. It never
calls a cache setter or a private persistence helper.

The proxy is the only substituted boundary. It cannot establish successful live
provider parsing or authentication. See [the acceptance criteria](features/provider-cache.md)
for the case-to-result mapping.

## macOS tray

Only a Mac can prove the native menu-bar text and tooltip. In a disposable macOS
user profile, launch `pnpm tauri dev` with synthetic credentials and a fresh cache
matching the driver's fixture. Reject provider requests through a local proxy.
Capture the failed refresh and the tray text `Cl ~92%`, then verify `Cl --` with
an expired cache or reset window. Capture the tooltip's `~ = last known value` text.
Keep screenshots and a recording outside Git. The command driver proves the
remaining value and stale flag, but does not prove native tray rendering.
Report this journey as unverified until those Mac artifacts exist.

## Cleanup

The driver stops and closes its own proxy after each case, then removes its
temporary build copy and homes on success or failure. It preserves the named
evidence directory. Confirm `results.txt` and the case receipts still exist.
An interrupted run can leave a `verify-*` directory inside its evidence directory.
Remove only that run's temporary directory after its process exits.

## Helpers

[verify.py](scripts/verify.py) is executable and uses only the Python standard
library. [probe.rs](scripts/probe.rs) links the project's existing dependencies.
Maintain the criteria and journeys through `/maintain-verification-skill` when
provider behavior changes.
