"""Private attachment, receipt and first-contact boundaries."""

import base64
from io import BytesIO
from uuid import uuid4
from zipfile import ZipFile

import pytest
from httpx import AsyncClient
from PIL import Image
from tests.integration.test_direct_messaging_api import (
    _follow_sender,
    _login,
    _logout,
    _register_profile,
    _start,
    _two_users,
)
from tests.integration.test_public_collection_views import MemoryStorage
from tests.unit.test_media_processing import _encoded, _settings

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.message_attachments import decode_file

pytest_plugins = "tests.integration.test_public_collection_views"


@pytest.mark.integration
async def test_files_and_receipts(
    public_views_context: tuple[AsyncClient, Database, Settings, MemoryStorage],
) -> None:
    client, database, settings, _storage = public_views_context
    first, second, headers = await _two_users(client, database, settings, prefix="filechat")
    await _follow_sender(database, first, second)
    created = (
        await _start(client, headers, target_handle="filechat-first", body="Hello 😀")
    ).json()
    path = "/api/v1/direct-conversations/" + created["conversation"]["id"]
    payload = {
        "name": "List.txt",
        "body": "",
        "data": base64.b64encode(b"Hello!").decode(),
        "photo": False,
        "client_message_id": str(uuid4()),
    }
    for invalid in [
        {"name": "bad.exe"},
        {"name": "../foo.txt"},
        {"name": "bad.png"},
        {"name": "test.pdf"},
        {"photo": True},
        {"data": "bad!"},
    ]:
        bad = await client.post(path + "/attachments", json={**payload, **invalid}, headers=headers)
        assert bad.status_code == 422 and payload["data"] not in bad.text
    sent = await client.post(path + "/attachments", json=payload, headers=headers)
    assert sent.status_code == 200, sent.text
    message = sent.json()
    assert message["sequence"] == 2
    assert message["attachment"] == {"name": "List.txt", "size": 6, "photo": False}
    retry = await client.post(path + "/attachments", json=payload, headers=headers)
    assert retry.json() == message
    url = path + "/attachments/" + message["id"]
    assert (await client.get(url + "?preview=true")).status_code == 404
    assert (await client.get(path)).json()["receipts"] == {"delivered": 0, "read": 0}
    await _logout(client, headers)
    a = await _login(client, email="filechat-first@example.com")
    download = await client.get(url)
    assert download.content == b"Hello!" and "no-store" in download.headers["cache-control"]
    assert download.headers["content-disposition"].startswith("attachment;")
    assert (
        await client.put(path + "/delivered", json={"through_sequence": 3}, headers=a)
    ).status_code == 422
    for sequence in [2, 1]:
        assert (
            await client.put(path + "/delivered", json={"through_sequence": sequence}, headers=a)
        ).status_code == 204
    assert (await client.get(path)).json()["unread"]
    assert (
        await client.put(path + "/read", json={"through_sequence": 1}, headers=a)
    ).status_code == 200
    buf = BytesIO()
    Image.new("RGB", (25, 20)).save(buf, format="PNG")
    photo = await client.post(
        path + "/attachments",
        headers=a,
        json={
            **payload,
            "name": "pic.png",
            "photo": True,
            "data": base64.b64encode(buf.getvalue()).decode(),
        },
    )
    assert photo.json()["attachment"]["photo"]
    preview = path + "/attachments/" + photo.json()["id"] + "?preview=true"
    assert (await client.get(preview)).headers["content-type"] == "image/webp"
    await _logout(client, a)
    b = await _login(client, email="filechat-second@example.com")
    assert (await client.get(path)).json()["receipts"] == {"delivered": 2, "read": 1}
    await _logout(client, b)
    stranger, _ = await _register_profile(
        client, database, settings, email="filechat-third@example.com", handle="filechat-third"
    )
    assert (await client.get(url)).status_code == 404
    assert (await client.get(preview)).status_code == 404
    assert (
        await client.put(path + "/delivered", json={"through_sequence": 1}, headers=stranger)
    ).status_code == 404
    assert (
        await client.post(path + "/attachments", json=payload, headers=stranger)
    ).status_code == 404
    start = await _start(client, stranger, target_handle="filechat-first", body="Hi")
    assert "receipts" not in start.json()["conversation"]
    pending = "/api/v1/direct-conversations/" + start.json()["conversation"]["id"]
    assert (
        await client.post(pending + "/attachments", json=payload, headers=stranger)
    ).status_code == 409


@pytest.mark.parametrize(
    ("suffix", "codec"), [("jpg", "JPEG"), ("png", "PNG"), ("heic", "HEIF"), ("heif", "HEIF")]
)
def test_photo_vs_original(suffix: str, codec: str) -> None:
    data = _encoded(Image.new("RGB", (32, 21), "blue"), codec)
    encoded = base64.b64encode(data).decode()
    original = decode_file("модель." + suffix, encoded, False, _settings())
    assert original.data == data and original.preview is None
    photo = decode_file("модель." + suffix, encoded, True, _settings())
    assert photo.name == "модель.webp" and photo.preview and photo.data.startswith(b"RIFF")


@pytest.mark.parametrize(
    ("name", "part", "kind"),
    [
        ("cars.docx", "word/document.xml", "wordprocessingml.document"),
        ("cars.xlsx", "xl/workbook.xml", "spreadsheetml.sheet"),
    ],
)
def test_office_documents(name: str, part: str, kind: str) -> None:
    data = BytesIO()
    with ZipFile(data, "w") as archive:
        archive.writestr(part, "<root/>")
        archive.writestr(
            "[Content_Types].xml",
            f'<Types><Override PartName="/{part}" ContentType="application/vnd.openxmlformats-officedocument.{kind}.main+xml"/></Types>',
        )
    encoded = base64.b64encode(data.getvalue()).decode()
    assert decode_file(name, encoded, False, _settings()).data == data.getvalue()
    with ZipFile(data, "a") as archive:
        archive.writestr("word/vbaProject.bin", b"fake")
    with pytest.raises(ValueError):
        decode_file(name, base64.b64encode(data.getvalue()).decode(), False, _settings())


def test_plain_documents_and_limits() -> None:
    for name, data in [
        ("cars.md", "# Модели".encode()),
        ("cars.pdf", b"%PDF-1.6\nstartxref\n0\n%%EOF"),
    ]:
        assert decode_file(name, base64.b64encode(data).decode(), False, _settings()).data == data
    for name, data in [
        ("cars.zip", b"test"),
        ("cars.md", b"\0"),
        ("cars.txt", b"x" * (8 * 1024 * 1024 + 1)),
    ]:
        with pytest.raises(ValueError):
            decode_file(name, base64.b64encode(data).decode(), False, _settings())
