#!/usr/bin/env python3
"""Synthetic TLS integration and Backend tests; never reads an existing env file."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import urllib.request
import urllib.error

ROOT = Path(__file__).resolve().parents[2]
COMPOSE = ROOT / "tests/lightsail/compose.tls.yaml"


def run(args, env=None, capture=False):
    return subprocess.run(args, cwd=ROOT, env=env, check=True,
                          text=True, capture_output=capture)


def certificates(directory):
    def openssl(*args):
        run(["openssl", *map(str, args)], capture=True)
    for name in ("ca", "other-ca"):
        openssl("req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2",
                "-subj", f"/CN=CyberSim synthetic {name}",
                "-keyout", directory / f"{name}.key", "-out", directory / f"{name}.crt")
    (directory / "index").touch()
    (directory / "serial").write_text("1000\n")
    config = directory / "ca.conf"
    config.write_text(f"""[ca]
default_ca = local
[local]
database = {directory}/index
serial = {directory}/serial
new_certs_dir = {directory}
certificate = {directory}/ca.crt
private_key = {directory}/ca.key
default_md = sha256
default_days = 2
policy = policy
unique_subject = no
[policy]
commonName = supplied
""")
    for name in ("valid", "wrong-name", "expired"):
        hostname = "incorrect.example.invalid" if name == "wrong-name" else "localhost"
        openssl("req", "-newkey", "rsa:2048", "-nodes", "-subj", f"/CN={hostname}",
                "-keyout", directory / f"{name}.key", "-out", directory / f"{name}.csr")
        extensions = directory / f"{name}.extensions"
        extensions.write_text(f"subjectAltName=DNS:{hostname},DNS:db_valid\nextendedKeyUsage=serverAuth\n")
        args = ["ca", "-batch", "-config", config, "-in", directory / f"{name}.csr",
                "-out", directory / f"{name}.crt", "-extfile", extensions]
        if name == "expired":
            args += ["-startdate", "20200101000000Z", "-enddate", "20200102000000Z"]
        openssl(*args)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true", help="Also run the existing destructive test suite against the owned disposable DB")
    parser.add_argument("--reconnect", action="store_true", help="Exercise the actual UI GameStore, Backend and twelve real Socket.IO clients")
    parser.add_argument("--prepare-trial-scenario", action="store_true", help="Regenerate the checked-in synthetic lightsail scenario revision")
    parser.add_argument("--image", type=Path, help="Also boot the locally verified image artifact through the real Compose/Caddy configuration")
    parser.add_argument("--knex-baseline", type=Path, help="Verified old-image artifact: rehearse the Knex upgrade on its existing synthetic schema before other checks")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="cybersim-lightsail-tls-") as tmp:
        directory = Path(tmp)
        certificates(directory)
        env = {**os.environ, "CERT_DIR": tmp}
        compose = ["docker", "compose", "-p", f"cybersim-lightsail-test-{os.getpid()}", "-f", str(COMPOSE)]
        try:
            run([*compose, "up", "-d", "--wait", "--wait-timeout", "90"], env)
            urls = {}
            for service in ("db_valid", "db_wrong_name", "db_expired"):
                port = run([*compose, "port", service, "5432"], env, capture=True).stdout.strip().rsplit(":", 1)[1]
                urls[service] = f"postgres://postgres:synthetic-local-test-only@localhost:{port}/cybersim_test_lightsail"
            test_env = {**env, "NODE_ENV": "test", "DOTENV_CONFIG_PATH": "/dev/null",
                        "CYBERSIM_OWNED_LOCAL_TEST": "1",
                        "DB_URL": urls["db_valid"], "DB_TLS_MODE": "verify-full",
                        "DB_SSL_CA_FILE": str(directory / "ca.crt"),
                        "LIGHTSAIL_TLS_VALID_URL": urls["db_valid"],
                        "LIGHTSAIL_TLS_WRONG_NAME_URL": urls["db_wrong_name"],
                        "LIGHTSAIL_TLS_EXPIRED_URL": urls["db_expired"],
                        "LIGHTSAIL_TLS_CA_FILE": str(directory / "ca.crt"),
                        "LIGHTSAIL_TLS_OTHER_CA_FILE": str(directory / "other-ca.crt")}
            if args.knex_baseline:
                baseline = json.loads((args.knex_baseline / "manifest.json").read_text())
                if (baseline.get("dirty") is not False or baseline.get("context_and_layers_checked") is not True
                        or baseline.get("platform") != "linux/amd64"
                        or not re.fullmatch(r"sha256:[a-f0-9]{64}", baseline.get("image_id", ""))):
                    raise SystemExit("A clean, verified amd64 baseline image is required.")
                run(["docker", "run", "--rm", "--pull=never", "--read-only", "--cap-drop=ALL",
                     "--security-opt=no-new-privileges:true", "--platform", "linux/amd64",
                     "--network", f"cybersim-lightsail-test-{os.getpid()}_default",
                     "-v", f"{directory}/ca.crt:/run/certs/ca.crt:ro",
                     "-v", f"{ROOT}/tests/lightsail/verifyKnexUpgrade.js:/app/tests/lightsail/verifyKnexUpgrade.js:ro",
                     "-e", "NODE_ENV=production", "-e", "DOTENV_CONFIG_PATH=/dev/null",
                     "-e", "CYBERSIM_OWNED_LOCAL_TEST=1", "-e", "DB_TLS_MODE=verify-full",
                     "-e", "DB_SSL_CA_FILE=/run/certs/ca.crt",
                     "-e", "DB_URL=postgres://postgres:synthetic-local-test-only@db_valid:5432/cybersim_test_lightsail",
                     baseline["image_id"], "node", "tests/lightsail/verifyKnexUpgrade.js", "baseline"], env)
                run(["node", "tests/lightsail/verifyKnexUpgrade.js", "upgraded"], test_env)
            run(["node", "node_modules/jest/bin/jest.js", "--config", "jest.lightsail.config.js", "--runInBand"], test_env)
            if args.full:
                run(["npm", "test", "--", "--silent"], test_env)
            if args.reconnect:
                run(["node", str(ROOT.parent / "CyberSim-UI/scripts/verify-reconnect.cjs")], test_env)
            if args.prepare_trial_scenario:
                run(["node", "tests/lightsail/prepare-test-scenario.js"], test_env)
            if args.image:
                manifest = json.loads((args.image / "manifest.json").read_text())
                run(["node", "tests/lightsail/prepareRuntimeRole.js"], test_env)
                secret = directory / "runtime.env"
                secret.write_text("DB_URL=postgres://cybersim_app:synthetic-runtime-only@db_valid:5432/cybersim_test_lightsail\nIMPORT_PASSWORD=synthetic-admin-local-only\n")
                os.chmod(secret, 0o600)
                override = directory / "runtime.yaml"
                override.write_text(f"""services:
  backend:
    platform: linux/amd64
    env_file: !override
      - path: {secret}
        format: raw
    volumes: !override
      - {directory}/ca.crt:/run/certs/rds-ca.pem:ro
  caddy:
    ports: !override [\"127.0.0.1::80\"]
    volumes: !override
      - {ROOT}/infra/aws-lightsail/runtime/Caddyfile:/etc/caddy/Caddyfile:ro
      - caddy_data:/data
      - caddy_config:/config
""")
                runtime_env = {**env, "APP_IMAGE": manifest["image_id"], "GIT_COMMIT": manifest["commit"],
                               "API_HOSTNAME": "http://localhost", "UI_ORIGINS": "https://lightsail.example.invalid"}
                runtime = [*compose, "-f", str(ROOT / "infra/aws-lightsail/runtime/compose.yaml"), "-f", str(override)]
                # Include runtime resources in the finally cleanup even if startup fails.
                cleanup_compose, cleanup_env = runtime, runtime_env
                run([*runtime, "up", "-d", "--wait", "--wait-timeout", "90", "backend", "caddy"], runtime_env)
                port = run([*runtime, "port", "caddy", "80"], runtime_env, capture=True).stdout.strip().rsplit(":", 1)[1]
                origin = f"http://localhost:{port}"
                with urllib.request.urlopen(origin + "/health", timeout=5) as response:
                    assert response.status == 200
                with urllib.request.urlopen(origin + "/scenario?scenarioSlug=cso", timeout=5) as response:
                    assert json.load(response)["slug"] == "cso"
                run(["node", str(ROOT.parent / "CyberSim-UI/scripts/verify-lightsail-proxy.cjs")],
                    {**test_env, "CYBERSIM_PROXY_URL": origin})
                marker = "synthetic-proxy-credential-canary"
                for path, headers, status in (("/admin/scenarios", {"X-Forwarded-Proto": "https"}, 403),
                                               ("/scenario?scenarioSlug=cso&password=" + marker,
                                                {"Origin": "https://forbidden.example.invalid", "X-Admin-Password": marker}, 500)):
                    try:
                        urllib.request.urlopen(urllib.request.Request(origin + path, headers=headers), timeout=5)
                        raise AssertionError("Forbidden request unexpectedly succeeded")
                    except urllib.error.HTTPError as error:
                        assert error.code == status
                run([*runtime, "stop", "backend"], runtime_env)
                try:
                    urllib.request.urlopen(urllib.request.Request(origin + "/health?password=" + marker,
                                           headers={"X-Admin-Password": marker}), timeout=5)
                    raise AssertionError("Stopped backend unexpectedly remained available")
                except urllib.error.HTTPError as error:
                    assert error.code == 502
                logs = run([*runtime, "logs", "--no-color", "backend", "caddy"], runtime_env, capture=True)
                assert marker not in logs.stdout + logs.stderr
                run([*runtime, "up", "-d", "--wait", "--wait-timeout", "90", "backend", "caddy"], runtime_env)
                print("Pinned non-root image, verified DB TLS, disabled startup migrations, Caddy proxy/header boundary, CORS, and restart readiness: passed.")
        finally:
            run([*locals().get("cleanup_compose", compose), "down", "--volumes", "--remove-orphans"], locals().get("cleanup_env", env))


if __name__ == "__main__":
    main()
