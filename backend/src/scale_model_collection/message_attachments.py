"""Validate one bounded private message attachment. Never unpack archives to disk."""

import base64
import re
import unicodedata
from dataclasses import dataclass
from io import BytesIO
from pathlib import PurePath
from zipfile import ZipFile

import olefile  # type: ignore[import-untyped]
from defusedxml.ElementTree import fromstring  # type: ignore[import-untyped]

from scale_model_collection.config import Settings
from scale_model_collection.media_processing import process_image

MAX_FILE = 8 * 1024 * 1024
MAX_UPLOAD = 4 * ((MAX_FILE + 2) // 3) + 65536
PHOTO_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".heic": "image/heic",
    ".heif": "image/heif",
}


@dataclass(frozen=True)
class PrivateFile:
    name: str
    data: bytes
    preview: bytes | None


def _check_office(data: bytes, suffix: str) -> None:
    if suffix in (".doc", ".xls"):
        with olefile.OleFileIO(BytesIO(data)) as container:
            allowed = ["WordDocument"] if suffix == ".doc" else ["Workbook", "Book"]
            if not any(container.exists(n) and container.get_size(n) > 0 for n in allowed):
                raise ValueError
            if any(
                part.lower() in {"vba", "_vba_project", "macros", "objectpool"}
                for path in container.listdir()
                for part in path
            ):
                raise ValueError
        return
    with ZipFile(BytesIO(data)) as archive:
        entries = archive.infolist()
        if len(entries) > 1000 or sum(e.file_size for e in entries) > 32 * 1024 * 1024:
            raise ValueError
        main = "word/document.xml" if suffix == ".docx" else "xl/workbook.xml"
        expected = "wordprocessingml.document" if suffix == ".docx" else "spreadsheetml.sheet"
        if len(set(archive.namelist())) != len(entries) or main not in archive.namelist():
            raise ValueError
        for entry in entries:
            path = entry.filename.lower()
            if (
                entry.flag_bits & 1
                or path.startswith("/")
                or ".." in path
                or "\\" in path
                or "vbaproject" in path
                or "/embeddings/" in path
                or "/activex/" in path
            ):
                raise ValueError
        if archive.getinfo("[Content_Types].xml").file_size > 512 * 1024:
            raise ValueError
        manifest = fromstring(archive.read("[Content_Types].xml"))
        mime = "application/vnd.openxmlformats-officedocument." + expected + ".main+xml"
        if not any(
            node.get("PartName") == "/" + main and node.get("ContentType") == mime
            for node in manifest
        ):
            raise ValueError
        if archive.testzip() is not None:
            raise ValueError


def decode_file(name: str, encoded: str, photo: bool, settings: Settings) -> PrivateFile:
    if (
        not name.strip()
        or len(name) > 160
        or name.startswith(".")
        or name != name.strip()
        or any(c in '/\\:*?"<>|' or unicodedata.category(c).startswith("C") for c in name)
    ):
        raise ValueError
    data = base64.b64decode(encoded, validate=True)
    if not 0 < len(data) <= MAX_FILE:
        raise ValueError
    suffix = PurePath(name).suffix.lower()
    if suffix in PHOTO_TYPES:
        image = process_image(data, PHOTO_TYPES[suffix], settings)
        if photo:
            # Only the file action preserves the original and its metadata.
            return PrivateFile(
                PurePath(name).stem[:154] + ".webp",
                image.derivatives[-1].body,
                image.derivatives[1].body,
            )
    elif photo:
        raise ValueError
    elif suffix in {".txt", ".md"}:
        text = data.decode("utf-8-sig")
        if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", text):
            raise ValueError
    elif suffix == ".pdf":
        if (
            not re.match(rb"%PDF-[12]\.\d", data)
            or not data.rstrip().endswith(b"%%EOF")
            or b"startxref" not in data
        ):
            raise ValueError
    elif suffix in {".docx", ".xlsx", ".doc", ".xls"}:
        _check_office(data, suffix)
    else:
        raise ValueError
    return PrivateFile(name, data, None)
