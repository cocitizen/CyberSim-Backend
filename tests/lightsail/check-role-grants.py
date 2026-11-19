#!/usr/bin/env python3
"""Check grants-only SQL in a private disposable PostgreSQL cluster; never AWS."""
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
OWNER = "cybersim_check_owner"
DATABASE = "cybersim_lightsail_test"


def main():
    binaries = {name: shutil.which(name) for name in ("initdb", "pg_ctl", "psql")}
    if not all(binaries.values()):
        raise SystemExit("Existing local initdb, pg_ctl and psql are required; no dependencies installed.")
    if not (Path(binaries["initdb"]).resolve().parent / "postgres").is_file():
        raise SystemExit("A full local PostgreSQL server installation is required; client-only libpq tools cannot create a cluster. Nothing installed.")
    # Explicit socket/database/user and a private cluster ensure no existing
    # environment, service configuration, passfile or database can be selected.
    env = {key: value for key, value in os.environ.items() if not key.startswith("PG")}
    env.update(PGSERVICEFILE="/dev/null", PGPASSFILE="/dev/null", PSQL_HISTORY="/dev/null")
    with tempfile.TemporaryDirectory(prefix="cybersim-role-check-") as directory:
        base = Path(directory)
        base.chmod(0o700)
        data, socket = base / "data", base / "socket"
        socket.mkdir(mode=0o700)

        def run(command, **kwargs):
            return subprocess.run(command, env=env, capture_output=True, text=True,
                                  timeout=30, **kwargs)

        def require(result, stage):
            if result.returncode:
                raise RuntimeError(stage + " failed; raw local output withheld")
            return result.stdout.strip()

        def sql(text, database=DATABASE):
            return run([binaries["psql"], "-X", "-w", "-h", str(socket), "-U", OWNER,
                        "-p", "5432", "-d", database, "-v", "ON_ERROR_STOP=1", "-At"], input=text)

        def grants(database=DATABASE):
            return run([binaries["psql"], "-X", "-w", "-h", str(socket), "-U", OWNER,
                        "-p", "5432", "-d", database, "-1", "-v", "ON_ERROR_STOP=1",
                        "-v", "set_app_password=false", "-f",
                        str(ROOT / "infra/aws-lightsail/runtime/test-role.sql")], input="")

        require(run([binaries["initdb"], "-D", str(data), "--auth=trust", "--username=" + OWNER]), "initdb")
        options = "-c listen_addresses='' -c unix_socket_directories=" + shlex.quote(str(socket))
        started = False
        try:
            require(run([binaries["pg_ctl"], "-D", str(data), "-l", str(base / "postgres.log"),
                         "-o", options, "-w", "start"]), "private Unix-socket PostgreSQL start")
            started = True
            require(sql("CREATE DATABASE " + DATABASE + ";", "postgres"), "test database creation")
            require(sql("CREATE ROLE cybersim_app LOGIN PASSWORD 'SYNTHETIC-ONLY-local-test'; "
                        "CREATE TABLE synthetic_data (id serial PRIMARY KEY, value text); "
                        "CREATE TABLE knex_migrations (id serial PRIMARY KEY);"), "synthetic setup")
            password = require(sql("SELECT rolpassword FROM pg_authid WHERE rolname='cybersim_app';"), "password baseline")
            for _ in range(2):
                require(grants(), "repeat grants-only execution")
                current = require(sql("SELECT rolpassword FROM pg_authid WHERE rolname='cybersim_app';"), "password comparison")
                if password != current:
                    raise RuntimeError("Grants-only mode changed the synthetic password")
            result = require(sql("SELECT has_table_privilege('cybersim_app','synthetic_data','INSERT'), "
                                 "has_schema_privilege('cybersim_app','public','CREATE'), "
                                 "has_table_privilege('cybersim_app','knex_migrations','UPDATE');"), "privilege checks")
            if result != "t|f|f":
                raise RuntimeError("Serving privilege boundaries differ")
            require(sql("SET ROLE cybersim_app; INSERT INTO synthetic_data(value) VALUES ('synthetic'); "
                        "UPDATE synthetic_data SET value='updated'; SELECT * FROM synthetic_data; "
                        "DELETE FROM synthetic_data;"), "serving CRUD and sequence checks")
            if grants("postgres").returncode == 0:
                raise RuntimeError("Wrong database was accepted")
            require(sql("DROP OWNED BY cybersim_app; DROP ROLE cybersim_app;"), "synthetic role removal")
            if grants().returncode == 0:
                raise RuntimeError("Missing role was accepted in grants-only mode")
            if require(sql("SELECT count(*) FROM pg_roles WHERE rolname='cybersim_app';"), "missing-role check") != "0":
                raise RuntimeError("Grants-only mode created a missing role")
            print("Local grants-only SQL passed: password unchanged, repeatable grants, serving CRUD/sequence access,")
            print("schema/migration writes denied, wrong DB and missing role rejected. No AWS/existing DB used.")
        finally:
            if started:
                require(run([binaries["pg_ctl"], "-D", str(data), "-m", "fast", "-w", "stop"]), "private cluster shutdown")


if __name__ == "__main__":
    main()
