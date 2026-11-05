#!/usr/bin/env python3
"""Validate a private trial env file without executing or displaying its values."""
import os
from pathlib import Path
import stat
import sys
from urllib.parse import urlsplit


def check(path, kind, expected_host):
    info = path.stat()
    if info.st_uid != 0 or stat.S_IMODE(info.st_mode) != 0o600:
        raise ValueError("Secret files must be root-owned with mode 0600.")
    values = {}
    for line in path.read_text().splitlines():
        if not line or line.startswith("#"):
            continue
        key, separator, value = line.partition("=")
        if not separator or key in values:
            raise ValueError("Secret file contains malformed or duplicate entries.")
        values[key] = value
    allowed = {"DB_URL"} if kind == "migration" else {"DB_URL", "IMPORT_PASSWORD", "AIRTABLE_ACCESS_TOKEN", "AIRTABLE_BASE_IDS", "LOG_LEVEL"}
    if not set(values) <= allowed:
        raise ValueError("Secret file contains an unsupported setting.")
    parsed = urlsplit(values.get("DB_URL", ""))
    username = "cybersim_owner" if kind == "migration" else "cybersim_app"
    if (parsed.scheme not in ("postgres", "postgresql") or parsed.hostname != expected_host
            or parsed.path != "/cybersim_lightsail_test" or parsed.username != username
            or not parsed.password or parsed.query or parsed.fragment or parsed.port not in (None, 5432)):
        raise ValueError("Database URL does not identify the expected isolated trial database and role.")
    if kind == "runtime" and not values.get("IMPORT_PASSWORD"):
        raise ValueError("An explicit trial admin password is required.")


if __name__ == "__main__":
    try:
        if os.geteuid() != 0 or sys.argv[1] not in ("runtime", "migration"):
            raise ValueError("Root and an explicit secret-file kind are required.")
        check(Path(sys.argv[2]), sys.argv[1], Path("/opt/cybersim/expected-db-host").read_text().strip())
        print("Trial secret-file target and permissions verified; values withheld.")
    except Exception:
        print("Secret-file validation failed; values withheld. Check target, role, format, and permissions.", file=sys.stderr)
        sys.exit(1)
