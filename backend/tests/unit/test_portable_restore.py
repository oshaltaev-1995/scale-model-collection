import hashlib
import json
import zipfile
from io import BytesIO
from pathlib import Path
from uuid import uuid4

import pytest

from scale_model_collection.config import Settings
from scale_model_collection.portable_restore import RestoreRejected, _portable_file, inspect_archive


def _portable_zip(*, extra: dict[str, bytes] | None = None) -> bytes:
    collection_id = str(uuid4())
    item_id = str(uuid4())
    tables: dict[str, list[dict[str, object]]] = {
        "Collections": [{"id": collection_id, "name": "Fixture"}],
        "CollectionItems": [
            {"id": item_id, "collection_id": collection_id, "name": "Fixture item"}
        ],
        "CatalogueReferences": [],
        "Tags": [],
        "ItemTags": [],
        "Categories": [],
        "CharacteristicDefinitions": [],
        "CharacteristicValues": [],
        "Acquisitions": [],
        "Packaging": [],
        "Valuations": [],
        "Dispositions": [],
        "CustomEvents": [],
        "CollectionItemExchangeOffers": [],
        "Media": [],
    }
    data = (
        json.dumps(
            {
                "format": "scale-model-collection-portable-data",
                "version": "1.3",
                "scope": "collection",
                "collection_id": collection_id,
                "generated_at": "2026-10-23T00:00:00+00:00",
                "tables": tables,
            },
            sort_keys=True,
            separators=(",", ":"),
        )
        + "\n"
    ).encode()
    files = {"data.json": data, "collection.xlsx": b"fixture workbook", **(extra or {})}
    manifest = {
        "format": "scale-model-collection-portable-export",
        "version": "1.3",
        "scope": "collection",
        "collection_id": collection_id,
        "canonical_data": "data.json",
        "convenience_workbook": "collection.xlsx",
        "files": ["manifest.json", *files],
        "file_integrity": {
            name: {"byte_size": len(body), "sha256": hashlib.sha256(body).hexdigest()}
            for name, body in files.items()
        },
        "tables": {name: len(rows) for name, rows in tables.items()},
        "photos": [],
    }
    output = BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, body in files.items():
            archive.writestr(name, body)
        archive.writestr("manifest.json", json.dumps(manifest))
    return output.getvalue()


def _inspect(tmp_path: Path, body: bytes, settings: Settings | None = None):
    path = tmp_path / "fixture.zip"
    path.write_bytes(body)
    return inspect_archive(path, settings or Settings())


def _tampered_data() -> bytes:
    source = BytesIO(_portable_zip())
    output = BytesIO()
    with (
        zipfile.ZipFile(source) as existing,
        zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as new,
    ):
        for info in existing.infolist():
            body = existing.read(info)
            if info.filename == "data.json":
                body += b" "
            new.writestr(info.filename, body)
    return output.getvalue()


def test_inspects_canonical_portable_v13(tmp_path: Path) -> None:
    result = _inspect(tmp_path, _portable_zip())
    assert result.manifest["version"] == "1.3"
    assert result.tables["CollectionItems"][0]["name"] == "Fixture item"


@pytest.mark.parametrize(
    ("mutate", "code"),
    [
        (lambda _body: _tampered_data(), "RESTORE_CHECKSUM_MISMATCH"),
        (
            lambda _body: _portable_zip(extra={"unexpected.txt": b"unexpected"}),
            "RESTORE_UNKNOWN_OR_MISSING_FILE",
        ),
    ],
)
def test_rejects_tampered_or_unknown_archives(tmp_path: Path, mutate, code: str) -> None:
    body = mutate(_portable_zip())
    with pytest.raises(RestoreRejected, match=code):
        _inspect(tmp_path, body)


def test_rejects_zip_slip_and_bomb_ratio(tmp_path: Path) -> None:
    output = BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("../manifest.json", b"{}")
    with pytest.raises(RestoreRejected, match="RESTORE_ARCHIVE_PATH_INVALID"):
        _inspect(tmp_path, output.getvalue())

    with pytest.raises(RestoreRejected, match="RESTORE_ARCHIVE_COMPRESSION_LIMIT"):
        _inspect(
            tmp_path,
            _portable_zip(extra={"large.txt": b"0" * 100_000}),
            Settings(restore_max_compression_ratio=2),
        )


def test_rejects_account_data_and_incomplete_photo_archive(tmp_path: Path) -> None:
    output = BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr("account-data.json", b"{}")
    with pytest.raises(RestoreRejected, match="RESTORE_ACCOUNT_DATA_UNSUPPORTED"):
        _inspect(tmp_path, output.getvalue())

    incomplete = tmp_path / "photos.zip"
    with zipfile.ZipFile(incomplete, "w") as archive:
        archive.writestr("photo/1.jpg", b"picture")
    with pytest.raises(RestoreRejected, match="RESTORE_MANIFEST_MISSING"):
        inspect_archive(incomplete, Settings())


def test_web_download_and_standalone_backup_restore_identically(tmp_path: Path) -> None:
    raw = _portable_zip()
    settings = Settings()
    path = tmp_path / "web.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("report.pdf", b"report")
        archive.writestr("collection.pdf", b"collection")
        archive.writestr("backup.zip", raw)
    inner = _portable_file(path, settings)
    assert inner.read_bytes() == raw
    assert _portable_file(inner, settings) == inner
    assert inspect_archive(inner, settings).sha256 == hashlib.sha256(raw).digest()


@pytest.mark.parametrize("bad_member", ["other.zip", "../collection.pdf", "folder/file.pdf"])
def test_web_download_rejects_unexpected_members(tmp_path: Path, bad_member: str) -> None:
    path = tmp_path / "web.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("report.pdf", b"report")
        archive.writestr(bad_member, b"unexpected")
        archive.writestr("backup.zip", _portable_zip())
    with pytest.raises(RestoreRejected, match="RESTORE_ARCHIVE_INVALID"):
        _portable_file(path, Settings())
