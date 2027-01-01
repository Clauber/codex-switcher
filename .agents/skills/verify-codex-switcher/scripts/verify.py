#!/usr/bin/env python3
"""Drive the production provider command in disposable processes and homes."""

import argparse
import base64
import hashlib
import http.server
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import time


TOKEN = "synthetic-provider-token"
BIGMODEL_TOKEN = "synthetic-bigmodel-token"
CASES = ("fresh", "old", "foreign", "corrupt", "reset", "token", "missing", "poll")


def fingerprint(token):
    return base64.urlsafe_b64encode(hashlib.sha256(token.encode()).digest()).decode().rstrip("=")


def provider(now, provider_id="claude", token=TOKEN, age=30, reset=7200):
    return {
        "fingerprint": fingerprint(token),
        "usage": {
            "id": provider_id, "name": "Synthetic provider", "status": "ready",
            "plan": "test", "note": None, "error": None, "updated_at": now - age,
            "windows": [{
                "id": "five_hour", "label": "5-hour limit", "used_percent": 8.0,
                "resets_at": now + reset, "used": None, "limit": None,
                "unit": None, "details": [],
            }],
        },
    }


class RejectProxy(http.server.BaseHTTPRequestHandler):
    def do_CONNECT(self):
        self.server.requests.append(self.path)
        self.send_error(502, "Synthetic provider failure")

    def log_message(self, *args):
        pass


def drive(binary, scratch, evidence, case):
    home = scratch / case
    for directory in (".claude", ".codex-switcher", ".zcode/v2"):
        (home / directory).mkdir(parents=True, exist_ok=True)
    credentials = home / ".claude/.credentials.json"
    credentials.write_text(json.dumps({"claudeAiOauth": {"accessToken": TOKEN}}))
    zcode = home / ".zcode/v2/credentials.json"
    zcode.write_text(json.dumps({
        "account-provider:coding-plan:account:bigmodel-individual-coding-plan:account:synthetic:api-key": BIGMODEL_TOKEN,
    } if case == "missing" else {}))
    now = int(time.time())
    entry = provider(now)
    if case == "old":
        entry = provider(now, age=3601)
    elif case == "foreign":
        entry = provider(now, token="synthetic-other-token")
    elif case == "reset":
        entry = provider(now, reset=-1)
    entries = [entry]
    if case == "missing":
        entries.append(provider(now, "zcode-bigmodel", BIGMODEL_TOKEN))
    cache = home / ".codex-switcher/provider-usage.json"
    initial = '[{"fingerprint":' if case == "corrupt" else json.dumps(entries)
    cache.write_text(initial)
    proxy = http.server.ThreadingHTTPServer(("127.0.0.1", 0), RejectProxy)
    proxy.requests = []
    thread = threading.Thread(target=proxy.serve_forever, daemon=True)
    thread.start()
    proxy_url = f"http://127.0.0.1:{proxy.server_port}"
    env = {
        "HOME": str(home), "USERPROFILE": str(home), "USER": "synthetic",
        "PATH": os.defpath, "HTTPS_PROXY": proxy_url, "HTTP_PROXY": proxy_url,
        "ALL_PROXY": proxy_url, "NO_PROXY": "",
        "CLAUDE_CONFIG_DIR": str(home / ".claude"),
        "AI_USAGE_ZCODE_CREDENTIALS_FILE": str(zcode),
        "ZCODE_CREDENTIAL_SECRET": "synthetic-secret",
    }
    try:
        result = subprocess.run(
            [str(binary), "missing" if case == "missing" else ""],
            env=env, text=True, capture_output=True, timeout=50,
        )
    finally:
        proxy.shutdown()
        proxy.server_close()
        thread.join()
    rows = [json.loads(line) for line in result.stdout.splitlines()]
    saved = cache.read_text()
    receipt = {
        "case": case, "initial_cache": initial, "stdout": rows,
        "stderr": result.stderr, "exit_code": result.returncode,
        "requests": proxy.requests, "saved_cache": saved,
        "mode": oct(cache.stat().st_mode & 0o777),
    }
    (evidence / f"{case}.json").write_text(json.dumps(receipt, indent=2) + "\n")
    assert result.returncode == 0, f"probe exit={result.returncode} {result.stderr}"
    assert len(rows) == 2, f"expected two cycles, got {len(rows)}"
    claude = [next(p for p in row["usages"] if p["id"] == "claude") for row in rows]
    assert proxy.requests.count("api.anthropic.com:443") == 1, proxy.requests
    assert all(p["status"] == "error" and p["error"] for p in claude), claude
    expected = None if case in ("old", "foreign", "corrupt", "reset") else 92.0
    assert all(p["remaining"] == expected for p in claude), claude
    if expected is not None:
        assert all(p["stale"] and p["updated_at"] == now - 30 for p in claude), claude
    disk = json.loads(saved)
    if case in ("fresh", "token", "missing", "poll"):
        saved_claude = next(p for p in disk if p["usage"]["id"] == "claude")
        assert saved_claude["usage"]["status"] == "error", disk
        assert saved_claude["fingerprint"] == fingerprint(TOKEN), disk
    if case == "token":
        for path in cache.parent.iterdir():
            if path.is_file():
                assert TOKEN.encode() not in path.read_bytes(), f"token in {path.name}"
                assert BIGMODEL_TOKEN.encode() not in path.read_bytes(), f"token in {path.name}"
    if case == "missing":
        assert any(p["id"] == "zcode-bigmodel" for p in rows[0]["usages"]), rows
        assert all(p["id"] != "zcode-bigmodel" for p in rows[1]["usages"]), rows
        assert {p["usage"]["id"] for p in disk} == {"claude", "zcode-bigmodel"}, disk
        assert proxy.requests.count("open.bigmodel.cn:443") == 1, proxy.requests
    detail = f"remaining={expected} status=error requests=1 cycles=2"
    if case == "token":
        detail += " saved-status=error fingerprint=match plaintext-token=absent"
    elif case == "missing":
        detail += " second-cycle-bigmodel=absent disk-providers=2"
    return detail


def main():
    if not __debug__:
        raise SystemExit("Run without -O or PYTHONOPTIMIZE; verification requires assertions.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[4])
    parser.add_argument("--case", choices=CASES)
    args = parser.parse_args()
    source, evidence = args.source.resolve(), args.evidence.resolve()
    evidence.mkdir(parents=True, exist_ok=True)
    outcomes = []
    with tempfile.TemporaryDirectory(prefix="verify-", dir=evidence) as temporary:
        scratch = Path(temporary)
        project = scratch / "src-tauri"
        shutil.copytree(source / "src-tauri", project, ignore=shutil.ignore_patterns("target"))
        examples = project / "examples"
        examples.mkdir(exist_ok=True)
        shutil.copyfile(Path(__file__).with_name("probe.rs"), examples / "verify_provider_usage.rs")
        command = ["cargo", "build", "--manifest-path", str(project / "Cargo.toml"),
                   "--example", "verify_provider_usage", "--no-default-features",
                   "--locked", "-j", "4", "--message-format=json"]
        with (evidence / "build.jsonl").open("w") as stdout, (evidence / "build.log").open("w") as stderr:
            subprocess.run(command, stdout=stdout, stderr=stderr, check=True)
        artifacts = [json.loads(line) for line in (evidence / "build.jsonl").read_text().splitlines()]
        binary = Path(next(row["executable"] for row in reversed(artifacts)
                           if row.get("executable") and row.get("target", {}).get("name") == "verify_provider_usage"))
        for case in [args.case] if args.case else CASES:
            try:
                detail = drive(binary, scratch, evidence, case)
                verdict = "PASS"
            except (AssertionError, subprocess.TimeoutExpired, ValueError, StopIteration) as error:
                verdict, detail = "FAIL", str(error)
            line = f"{verdict} {case} {detail}"
            print(line, flush=True)
            outcomes.append(line)
    (evidence / "results.txt").write_text("\n".join(outcomes) + "\n")
    return int(any(line.startswith("FAIL") for line in outcomes))


if __name__ == "__main__":
    raise SystemExit(main())
