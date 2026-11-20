"""End-to-end smoke check against a running API (mock provider, seeded data).

Usage (API must be running on the given port):
    python backend/smoke_check.py --base http://127.0.0.1:8011

Asserts the important Phase 1 + Phase 2 surfaces answer correctly. This is a
manual confidence check, not part of pytest (pytest covers the same routes with
the TestClient).

Phase 2 routes sit behind feature flags that are **off by default**. A flag that
is off answers 404 by design (``require_flag`` never reveals that a feature
exists), so flagged endpoints are skipped with a note unless the flags were
turned on in the API's environment before it started:

    $env:TRACKS_ENABLED="true"; ...   # see REAL_USER_SETUP.md section 3
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request

# (path, flag(s) that must be on). ``None`` means always available.
ENDPOINTS = [
    ("/healthz", None),
    ("/api/v1/config", None),
    ("/api/v1/languages", None),
    ("/api/v1/legal", None),
    ("/api/v1/rubrics/active", None),
    ("/api/v1/tracks", "TRACKS_ENABLED"),
    ("/api/v1/roadmap/roles", "ROADMAP_ENABLED"),
    # Served when either assessment kind is on (routes/assessments.py).
    ("/api/v1/assessments/available", ("APTITUDE_ENABLED", "CODING_TESTS_ENABLED")),
    ("/api/v1/gd/topics", "GD_ENABLED"),
    ("/api/v1/integrity/accommodations", "INTEGRITY_ENABLED"),
    ("/api/v1/reviews/queue", "HUMAN_MOCK_ENABLED"),
    ("/api/v1/consent", None),
    ("/api/v1/dashboard/student", None),
    ("/api/v1/officer/overview", None),
]


def call(
    base: str, path: str, token: str | None = None, body: dict | None = None
) -> tuple[int, object]:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(
        base + path, data=data, method="POST" if body is not None else "GET"
    )
    request.add_header("Content-Type", "application/json")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode()[:200]


def login(base: str, email: str, password: str) -> str | None:
    status, payload = call(base, "/api/v1/auth/login", body={"email": email, "password": password})
    if status != 200 or not isinstance(payload, dict):
        print(f"login failed for {email}: {status} {payload}")
        return None
    user = payload["user"]
    print(f"login: {status} {email} role={user['role']} locale={user['locale']}")
    return str(payload["access_token"])


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8011")
    parser.add_argument("--email", default="student@placemate.dev")
    parser.add_argument("--password", default="Demo@1234")
    parser.add_argument(
        "--officer-email",
        default=None,
        help="Officer account for /officer/overview (default: user with @officer).",
    )
    args = parser.parse_args()

    failures = 0
    status, config = call(args.base, "/api/v1/config")
    if status != 200 or not isinstance(config, dict):
        print(f"config failed: {status} {config}")
        return 1
    flags: dict[str, bool] = config.get("flags", {})
    enabled = [name for name, on in flags.items() if on]
    print(f"config: {status} flags={len(flags)} on={','.join(enabled) or 'none'}")

    student = login(args.base, args.email, args.password)
    if student is None:
        return 1
    # The officer routes need an officer; derive one from the student address
    # when no explicit account is given (the demo seed has officer@placemate.dev).
    officer_email = args.officer_email or args.email.replace("student", "officer")
    officer = login(args.base, officer_email, args.password)

    for path, flag in ENDPOINTS:
        needed = () if flag is None else (flag,) if isinstance(flag, str) else flag
        if needed and not any(flags.get(name, False) for name in needed):
            print(f"  SKIP GET {path} (feature flag {'/'.join(needed)} is off)")
            continue
        token = officer if path.startswith("/api/v1/officer") else student
        if token is None:
            print(f"  SKIP GET {path} (no token for this role)")
            continue
        status, payload = call(args.base, path, token=token)
        ok = status == 200
        detail = ""
        if ok and isinstance(payload, dict):
            for key in ("readiness", "version", "score_disclaimer", "purposes", "queued"):
                if key in payload:
                    value = payload[key]
                    detail = f"{key}={len(value) if isinstance(value, dict) else value}"
                    break
        elif ok and isinstance(payload, list):
            detail = f"{len(payload)} item(s)"
        print(f"  {'OK  ' if ok else 'FAIL'} GET {path} -> {status} {detail}")
        failures += 0 if ok else 1

    print(f"\n{'PASS' if failures == 0 else f'{failures} FAILURE(S)'}")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
