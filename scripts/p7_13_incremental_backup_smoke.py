#!/usr/bin/env python3
"""Isolated incremental backup drill with PostgreSQL 18.6, restic 0.19.1 and in-memory S3.

Run from the repository root with the backend Python environment:
    backend/.venv/bin/python -B scripts/p7_13_incremental_backup_smoke.py

Requires a local Unix Docker context with the pinned restic/restic:0.19.1 and
postgres:18.6-alpine images cached. No network, ports, production env or legacy
snapshots are used. Only temporary synthetic data is mounted into containers.
The small test uses a simulated scratch-space threshold and actual pg_dump,
pg_restore, encrypted repository, forget --prune, and restore --verify.
"""

# ruff: noqa: S101, S603, S607 - fail-fast checks and fixed local Docker commands

from __future__ import annotations

import contextlib
import datetime as dt
import hashlib
import io
import json
import os
import runpy
import secrets
import shlex
import shutil
import subprocess as sub
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

TOOL = Path.cwd() / "infra/backup/backup_tool.py"
RESTIC_IMAGE = (
    "restic/restic@sha256:136600b6ff6843d61d355f7f71f460a166429f35de6fd11b568fece3c9a4d510"
)
POSTGRES_IMAGE = "postgres@sha256:9ba53c7d41ea093baf5c1ba635ba5434c4f979880527d49bb7d9237d3193085b"
DOCKER = shutil.which("docker")
if not DOCKER:
    raise RuntimeError("Docker CLI not found")
if not __debug__:
    raise RuntimeError("This smoke test requires assertions to be enabled")
if not TOOL.is_file():
    raise RuntimeError("Run from the repository root")
OWNER = f"{os.getuid()}:{os.getgid()}"
SAFE_ENV = {k: os.environ[k] for k in ("PATH", "HOME", "TMPDIR", "USER") if k in os.environ}
SAFE_ENV["AWS_EC2_METADATA_DISABLED"] = "true"
DEFAULTS = {
    "SMC_RESTORE_DB_NAME": "restored",
    "SMC_RESTORE_S3_BUCKET": "fake-restore",
    "SMC_RESTORE_CONFIRM": "RESTORE:restored:fake-restore",
    "SMC_RESTORE_DB_HOST": "/var/run/postgresql",
    "SMC_RESTORE_DB_USER": "postgres",
    "SMC_DB_NAME": "original",
    "SMC_DB_HOST": "/var/run/postgresql",
    "SMC_DB_USER": "postgres",
    "SMC_S3_BUCKET": "fake-source",
    "SMC_EXPECTED_ALEMBIC_REVISION": "schema_test",
    "SMC_APPLICATION_COMMIT": "a" * 40,
    "SMC_BACKUP_SURFACE_TOOL_ERRORS": "1",
    "SMC_BACKUP_OBJECT_SCOPE": "full_bucket",
    "SMC_BACKUP_INCREMENTAL": "1",
    "SMC_BACKUP_DEFER_RETENTION": "1",
    "SMC_BACKUP_COMMAND_TIMEOUT_SECONDS": "120",
    "SMC_BACKUP_S3_REGION": "test",
}


def run(*args, **kw):
    return sub.check_output(args, text=True, **kw).strip()


@contextlib.contextmanager
def container(root, *args):
    cid = run(
        DOCKER,
        "run",
        "--detach",
        "--rm",
        "--pull=never",
        "--network=none",
        "--read-only",
        "--tmpfs",
        "/tmp:rw,size=64m",  # noqa: S108 - container-private tmpfs
        "--volume",
        f"{root}:/sandbox" if RESTIC_IMAGE in args else f"{root}:{root}",
        *args,
    )
    assert len(cid) == 64 and cid.isalnum()
    try:
        assert run(DOCKER, "inspect", "--format", "{{.HostConfig.NetworkMode}}", cid) == "none"
        yield cid
    finally:
        sub.run([DOCKER, "rm", "-f", cid], stdout=sub.DEVNULL, check=False)


def setup(root, pg, re):
    passwd = root / "dummy"
    with os.fdopen(os.open(passwd, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as stream:
        stream.write(secrets.token_hex(18) + "\n")
    repo = str(root / "repo")
    os.environ.update(
        **DEFAULTS,
        PATH=f"{root}:{SAFE_ENV['PATH']}",
        SMC_BACKUP_REPOSITORY=repo,
        SMC_BACKUP_WORK_ROOT=str(root / "scratch"),
        SMC_BACKUP_STATUS_FILE=str(root / "state/status.json"),
        SMC_BACKUP_LOCK_FILE=str(root / "state/backup.lock"),
        SMC_RESTORE_DB_PASSWORD_FILE=str(passwd),
        SMC_DB_MIGRATION_PASSWORD_FILE=str(passwd),
        SMC_BACKUP_PASSWORD_FILE=str(passwd),
        SMC_BACKUP_S3_ACCESS_KEY_FILE=str(passwd),
        SMC_BACKUP_S3_SECRET_KEY_FILE=str(passwd),
    )
    # On Docker Desktop, direct reads of bind-mounted input by restic can fail.
    # Mirror input into Linux tmpfs, preserving its absolute path and mtime.
    for app, cid in [("pg_dump", pg), ("pg_restore", pg), ("restic", re)]:
        path = root / app
        command = [DOCKER, "exec", "--user", OWNER, cid, app]
        if app == "restic":
            wrapper = root / "restic-linux"
            wrapper.write_text("""#!/bin/sh
set -eu
if [ "$1" = backup ]; then
    rm -rf "$ROOT/scratch"
    cp -a /sandbox/scratch "$ROOT/"
fi
if [ "$1" = restore ]; then
    previous=""
    for item in "$@"; do
        if [ "$previous" = --include-file ]; then
            case "$item" in
                "$ROOT"/scratch/*) cp "/sandbox/${item#"$ROOT/"}" "$item" ;;
                *) exit 20 ;;
            esac
        fi
        previous="$item"
    done
    restic "$@"
    while [ "$1" != "--target" ]; do shift; done
    target="$2"
    case "$target" in "$ROOT"/*) ;; *) exit 21 ;; esac
    dest="/sandbox/${target#"$ROOT/"}"
    mkdir -p "$dest"
    cp -a "$target/." "$dest/"
    rm -rf "$target"
    exit 0
fi
exec restic "$@"
""")
            command = [DOCKER, "exec", "--user", OWNER, cid, "sh", "/sandbox/restic-linux"]
        path.write_text("#!/bin/sh\nexec " + shlex.join(command) + ' "$@"\n')
        path.chmod(0o700)
    version = run("restic", "version")
    assert version.startswith("restic 0.19.1 ")
    print(version, run("pg_dump", "--version"), flush=True)


class Cursor(list):
    def fetchone(self):
        return self.pop(0) if self else None


class Pg:
    """Plain psql protocol for a disposable database reached only via docker exec."""

    def __init__(self, cid, name):
        self.command = [
            DOCKER,
            "exec",
            "-i",
            cid,
            "psql",
            "-X",
            "-qAt",
            "-v",
            "ON_ERROR_STOP=1",
            "-U",
            "postgres",
            "-d",
            name,
        ]

    def __enter__(self):
        self.proc = sub.Popen(self.command, stdin=sub.PIPE, stdout=sub.PIPE, text=True)
        return self

    def execute(self, query):
        self.proc.stdin.write(query.strip().rstrip(";") + ";\n\\echo __finished__\n")
        self.proc.stdin.flush()
        out = Cursor()
        for line in self.proc.stdout:
            if line == "__finished__\n":
                return out
            out.append(
                tuple(
                    json.loads(i) if i.startswith("{") or i.isdigit() else i
                    for i in line.rstrip("\n").split("|")
                )
            )
        raise RuntimeError(f"psql error: {query}")

    def commit(self):
        self.execute("COMMIT")

    def __exit__(self, *_):
        self.proc.stdin.close()
        self.proc.stdout.close()
        assert self.proc.wait(timeout=10) == 0


def init_db(pg):
    for _ in range(60):
        if (
            sub.call(
                [
                    DOCKER,
                    "exec",
                    pg,
                    "sh",
                    "-c",
                    '[ "$(cat /proc/1/comm)" = postgres ] && pg_isready -U postgres',
                ],
                stdout=sub.DEVNULL,
            )
            == 0
        ):
            break
        time.sleep(0.25)
    else:
        raise RuntimeError("postgres startup timeout")
    with Pg(pg, "postgres") as ctl:
        ctl.execute("CREATE DATABASE original")
        ctl.execute("CREATE DATABASE restored")
        ctl.execute("CREATE DATABASE restored_batches")
    with Pg(pg, "original") as db:
        db.execute("""
        CREATE TABLE alembic_version(version_num text);
        INSERT INTO alembic_version VALUES ('schema_test');
        CREATE TABLE users(id int primary key, tag text);
        INSERT INTO users VALUES (1,'first');
        CREATE TABLE collections(id int primary key);
        CREATE TABLE collection_items(id int primary key);
        CREATE TABLE catalogue_items(id int primary key);
        CREATE TABLE background_jobs(id int primary key);
        CREATE TABLE media(id int primary key, original_storage_key text, objects_deleted_at timestamp);
        INSERT INTO media VALUES (1,'private/keep.jpg',NULL),(2,'private/change.webp',NULL),(3,'private/to-delete.png',NULL);
        CREATE TABLE media_derivatives(media_id int, storage_key text);
        CREATE TABLE catalogue_media(id int primary key, original_storage_key text, objects_deleted_at timestamp);
        INSERT INTO catalogue_media VALUES (1,'catalogue/Нива.jpg',NULL);
        CREATE TABLE catalogue_media_derivatives(catalogue_media_id int, storage_key text)
        """)
        assert db.execute("SELECT pg_export_snapshot()").fetchone()


class Bucket:
    def __init__(self, name):
        self.name = name
        self.payload = {}
        self.reads = []
        self.pages = 0

    def stats(self, key):
        data, mime = self.payload[key]
        return dict(
            Key=key,
            Size=len(data),
            LastModified=dt.datetime(2025, 5, 10, tzinfo=dt.UTC),
            ETag='"' + hashlib.sha256(data).hexdigest()[:32] + '"',
            StorageClass="STANDARD",
        )

    def get_paginator(self, kind):
        assert kind == "list_objects_v2"
        return self

    def paginate(self, *, Bucket, **kwargs):
        assert Bucket == self.name
        keys = sorted(self.payload)
        for i in range(0, len(keys), 2):
            self.pages += 1
            yield {
                "IsTruncated": i + 2 < len(keys),
                "Contents": [self.stats(k) for k in keys[i : i + 2]],
            }

    def list_objects_v2(self, *, Bucket, MaxKeys):
        assert Bucket == self.name
        return dict(KeyCount=min(MaxKeys, len(self.payload)))

    def get_object(self, *, Bucket, Key, IfMatch=None, **kwargs):
        assert Bucket == self.name
        self.reads.append(Key)
        data, mime = self.payload[Key]
        stats = self.stats(Key)
        if self.name == "fake-source":
            assert IfMatch is not None
            assert IfMatch.strip('"') == stats["ETag"].strip('"')
        return dict(Body=io.BytesIO(data), ContentLength=len(data), ContentType=mime, **stats)

    def upload_fileobj(self, source, bucket, key, *, ExtraArgs):
        assert bucket == self.name == "fake-restore"
        self.payload[key] = (source.read(), ExtraArgs["ContentType"])


def exercise(root, pg):
    os.environ["SMC_S3_ENDPOINT_URL"] = "https://fake.invalid"
    src = Bucket("fake-source")
    dst = Bucket("fake-restore")
    src.payload = {
        "private/keep.jpg": (b"\xff\xd8" + secrets.token_bytes(80_000), "image/jpeg"),
        "catalogue/Нива.jpg": (secrets.token_bytes(90_009), "image/jpeg"),
        "private/change.webp": (secrets.token_bytes(50_000), "image/webp"),
        "private/to-delete.png": (secrets.token_bytes(30_000), "image/png"),
        "orphan unreferenced": (b"goes-into-full-bucket", "application/octet-stream"),
    }
    tool = runpy.run_path(str(TOOL))["create_backup"].__globals__
    orig_run = tool["_run"]
    dump = []
    batches = []

    def traced(cmd, **kwargs):
        assert cmd[0] in ("restic", "pg_dump", "pg_restore")

        result = orig_run(cmd, **kwargs)
        if cmd[:2] == ["restic", "restore"] and os.environ.get("SMC_RESTORE_BATCH_BYTES"):
            restored_files = list(Path(cmd[cmd.index("--target") + 1]).rglob("*.blob"))
            if "--exclude" in cmd:
                assert not restored_files
            elif "--include" in cmd:
                sizes = [path.stat().st_size for path in restored_files]
                assert sizes and (sum(sizes) <= 50_000 or len(sizes) == 1)
                batches.append(sizes)
        if cmd[0] == "pg_dump":
            dump.append(Path(cmd[cmd.index("--file") + 1]).read_bytes())

        return result

    tool.update(
        _db_connection=lambda restore=False: Pg(
            pg, os.environ["SMC_RESTORE_DB_NAME"] if restore else "original"
        ),
        _s3=lambda restore=False: (dst, dst.name) if restore else (src, src.name),
        _pg_environment=lambda *_, **kwargs: (os.environ.copy(), root / "pgpass-dummy"),
        _run=traced,
    )
    usage = shutil.disk_usage(root)

    with tool["_exclusive_lock"]():
        first = tool["create_backup"]()
    print("Initial backup verified:", first["object_count"], "objects")
    assert sorted(src.reads) == sorted(src.payload)
    assert first["status"] == "verified" and first["object_count"] == len(src.payload)
    assert first["incremental"]["reused"] == 0
    assert src.pages == 6
    src.reads.clear()
    removed = src.payload.pop("private/to-delete.png")
    src.payload["private/change.webp"] = (secrets.token_bytes(50_000), "image/webp")
    src.payload["private/new.jpg"] = (secrets.token_bytes(40_001), "image/jpeg")
    with Pg(pg, "original") as db:
        db.execute("""DELETE FROM media WHERE id=3;
        INSERT INTO media VALUES (4,'private/new.jpg',NULL);
        UPDATE users SET tag='final' WHERE id=1""")
    with tool["_exclusive_lock"]():
        second = tool["create_backup"]()
    print("Incremental backup verified:", second["incremental"]["downloaded_bytes"], "bytes read")
    assert sorted(src.reads) == ["private/change.webp", "private/new.jpg"], src.reads
    assert second["status"] == "verified" and second["object_count"] == len(src.payload)
    assert (
        second["incremental"]["reused"] == 3 and second["incremental"]["downloaded_bytes"] == 90001
    )

    def ids():
        return {r["id"] for r in tool["repository_snapshots"]()}

    assert ids() == {first["snapshot_id"], second["snapshot_id"]}
    assert dump[0] != dump[1]
    print("FORGET+PRUNE first only, isolated local repo")
    run("restic", "forget", first["snapshot_id"], "--prune")
    assert ids() == {second["snapshot_id"]}

    def check_restored_files(snapshot, destination):
        run(
            "restic",
            "restore",
            snapshot["snapshot_id"],
            "--target",
            str(root / destination),
            "--verify",
        )
        (marker,) = (root / destination).rglob("COMPLETE")
        assert marker.read_bytes() == (snapshot["backup_id"] + "\n").encode()
        assert (marker.parent / "database.dump").read_bytes() == dump[-1]
        assert tool["verify_set"](marker.parent)["backup_id"] == snapshot["backup_id"]
        manifest = json.loads((marker.parent / "manifest.json").read_bytes())
        assert len(list((marker.parent / "objects").iterdir())) == len(src.payload)
        assert {
            obj["object_key"]: ((marker.parent / obj["path"]).read_bytes(), obj["content_type"])
            for obj in manifest["objects"]
        } == src.payload

    check_restored_files(second, "manual")
    with tool["_exclusive_lock"]():
        restored = tool["restore_backup"](second["snapshot_id"])
    assert restored["status"] == "restored" and restored["backup_id"] == second["backup_id"]
    assert dst.payload == src.payload and sorted(dst.reads) == sorted(src.payload)
    with Pg(pg, "restored") as db:
        assert db.execute("SELECT tag FROM users WHERE id=1") == [("final",)]
        assert db.execute("SELECT id FROM media ORDER BY id") == [(1,), (2,), (4,)]
    assert not list((root / "scratch").iterdir())
    print("PASS: independent restore after forget+prune, COMPLETE, dump, DB rows, objects, MIME")

    print("Checking concurrent updates and a zero-delta snapshot")
    status_file = root / "state/status.json"
    original_status = status_file.read_bytes()
    source_original = dict(src.payload)
    original_pager = src.paginate

    def race(action):
        calls = []

        def pages(**kwargs):
            calls.append(None)
            if len(calls) == 2:
                action()
            yield from original_pager(**kwargs)

        return pages

    def must_abort(reason):
        try:
            with tool["_exclusive_lock"]():
                tool["create_backup"]()
        except tool["BackupError"] as error:
            assert reason in str(error), str(error)
            print("PASS: expected rejection", str(error))
        else:
            raise AssertionError("Backup should not be published")
        assert status_file.read_bytes() == original_status
        assert ids() == {second["snapshot_id"]}
        assert not list((root / "scratch").iterdir())
        src.payload = dict(source_original)
        src.paginate = original_pager

    src.paginate = race(
        lambda: src.payload.update(
            {"private/change.webp": (secrets.token_bytes(50_000), "image/webp")}
        )
    )
    must_abort("source changed")
    src.paginate = race(lambda: src.payload.pop("private/keep.jpg"))
    must_abort("source changed")
    src.payload.pop("private/new.jpg")
    must_abort("missing database references")
    with patch.object(shutil, "disk_usage", lambda _: usage._replace(free=1000)):
        must_abort("insufficient free scratch")
    # A new key if created only after the exported snapshot and initial enumeration is picked up on the next run.
    src.reads.clear()
    src.paginate = race(
        lambda: src.payload.update({"private/late.jpeg": (b"next snapshot", "image/jpeg")})
    )
    with tool["_exclusive_lock"]():
        third = tool["create_backup"]()
    assert not src.reads and third["incremental"]["reused"] == 5 and third["object_count"] == 5
    assert third["incremental"]["downloaded_bytes"] == 0
    print(
        "PASS: zero downloads with concurrent addition deferred; reused",
        third["incremental"]["reused"],
    )
    src.paginate = original_pager
    src.payload["private/to-delete.png"] = removed
    with tool["_exclusive_lock"]():
        fourth = tool["create_backup"]()
    assert (
        sorted(src.reads) == ["private/late.jpeg", "private/to-delete.png"]
        and fourth["incremental"]["reused"] == 5
        and fourth["object_count"] == 7
    )
    assert fourth["incremental"]["downloaded_bytes"] == len(
        src.payload["private/late.jpeg"][0]
    ) + len(removed[0])
    assert ids() == {second["snapshot_id"], third["snapshot_id"], fourth["snapshot_id"]}
    check_restored_files(fourth, "another")
    print("PASS: new item arrives on next backup, recreated old object, all seven verified")

    # Exercise latest selection across multiple snapshots and low-space restores,
    # including single objects larger than the requested threshold.
    dst = Bucket("fake-restore")
    os.environ.update(
        SMC_RESTORE_BATCH_BYTES="50000",
        SMC_RESTORE_DB_NAME="restored_batches",
        SMC_RESTORE_CONFIRM="RESTORE:restored_batches:fake-restore",
    )
    with tool["_exclusive_lock"]():
        restored = tool["restore_backup"]("latest")
    assert restored["status"] == "restored" and restored["backup_id"] == fourth["backup_id"]
    assert dst.payload == src.payload and sorted(dst.reads) == sorted(src.payload)
    assert len(batches) > 1 and sum(map(len, batches)) == len(src.payload)
    with Pg(pg, "restored_batches") as db:
        assert db.execute("SELECT tag FROM users WHERE id=1") == [("final",)]
        assert db.execute("SELECT id FROM media ORDER BY id") == [(1,), (2,), (4,)]
    assert not list((root / "scratch").iterdir())
    print("PASS: verified latest restore in", len(batches), "batches", batches)


def main():
    with (
        patch.dict(os.environ, SAFE_ENV, clear=True),
        tempfile.TemporaryDirectory(prefix="p713-") as name,
    ):
        endpoint = run(
            DOCKER, "context", "inspect", "--format", '{{(index .Endpoints "docker").Host}}'
        )
        if not endpoint.startswith("unix://"):
            raise RuntimeError("An isolated local Docker engine is required")
        root = Path(name).resolve()
        with (
            container(
                root,
                "--tmpfs",
                "/var/run/postgresql:rw,size=4m",
                "--tmpfs",
                "/var/lib/postgresql:rw,size=180m",
                "-e",
                "POSTGRES_HOST_AUTH_METHOD=trust",
                "-e",
                "PGDATA=/var/lib/postgresql/18/docker",
                POSTGRES_IMAGE,
                "postgres",
                "-c",
                "listen_addresses=",
            ) as pg,
            container(
                root,
                "--tmpfs",
                f"{root}:rw,size=32m,uid={os.getuid()},gid={os.getgid()}",
                "-e",
                f"ROOT={root}",
                "-e",
                f"RESTIC_REPOSITORY={root}/repo",
                "-e",
                "RESTIC_PASSWORD_FILE=/sandbox/dummy",
                "-e",
                "RESTIC_CACHE_DIR=/tmp/cache",
                "--entrypoint",
                "/bin/sh",
                RESTIC_IMAGE,
                "-c",
                "sleep 300",
            ) as re,
        ):
            setup(root, pg, re)
            init_db(pg)
            # Keep the real test payload tiny and exercise the low-disk guard separately.
            usage = shutil.disk_usage(root)
            if usage.free < 16 * 1024**2:
                raise RuntimeError("Test requires at least 16 MiB free in the temp directory")
            with patch.object(shutil, "disk_usage", return_value=usage._replace(free=2 * 1024**3)):
                exercise(root, pg)


if __name__ == "__main__":
    main()
