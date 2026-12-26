# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The files the scenarios are made of: SPDX documents, wheels, sdists, model
files and Git LFS pointers, as bytes that never change.

See also: ``_mr_build.py`` (which file goes where).
"""

from __future__ import annotations

import gzip
import hashlib
import io
import json
import struct
import tarfile
import zipfile
from typing import Any

__all__ = ["fragment", "gguf", "pointer", "safetensors", "sbom", "sdist", "wheel"]

#: 2026-01-01T00:00:00Z.
EPOCH = 1767225600
CREATED = "2026-01-01T00:00:00Z"
_CONTEXT = "https://spdx.org/rdf/3.0.1/spdx-context.jsonld"
_BASE = "https://example.org/base"
_GGUF_STRING, _GGUF_UINT32 = 8, 4


def _whole_id(value: Any) -> Any:
    """*value* with each ``#Name-1`` made a whole id."""
    if isinstance(value, str) and value.startswith("#"):
        return _BASE + value
    if isinstance(value, list):
        return [_whole_id(item) for item in value]
    return value


def _document(agent: str, elements: list[dict[str, Any]]) -> bytes:
    info = {
        "type": "CreationInfo",
        "@id": "_:c",
        "specVersion": "3.0.1",
        "created": CREATED,
        "createdBy": [agent],
    }
    held = [{"type": "SoftwareAgent", "spdxId": agent, "name": "maker"}, *elements]
    graph = [info, *({**one, "creationInfo": "_:c"} for one in held)]
    return json.dumps({"@context": _CONTEXT, "@graph": graph}, indent=1).encode()


def fragment(stem: str, elements: list[dict[str, Any]]) -> bytes:
    """An SPDX 3 fragment of *elements*, its agent named after *stem*. A key
    ``statement_json`` is written as the text of ``statement``."""
    made = []
    for element in elements:
        one = {key: _whole_id(value) for key, value in element.items()}
        if "statement_json" in one:
            one["statement"] = json.dumps(one.pop("statement_json"), sort_keys=True)
        made.append(one)
    return _document(f"https://example.org/{stem}#Agent", made)


def sbom(spec: dict[str, Any]) -> bytes:
    """A whole SPDX 3 SBOM of the package *spec* names (``name``,
    ``version``); with ``file``, it states a wrong hash of that file; with
    ``text``, that text instead."""
    if "text" in spec:
        return str(spec["text"]).encode()
    package, own = f"{_BASE}#Package-1", f"{_BASE}#Sbom-1"
    elements: list[dict[str, Any]] = [
        {"type": "SpdxDocument", "spdxId": f"{_BASE}#Document", "rootElement": [own]},
        {
            "type": "software_Sbom",
            "spdxId": own,
            "software_sbomType": ["build"],
            "rootElement": [package],
        },
        {
            "type": "software_Package",
            "spdxId": package,
            "name": spec["name"],
            "software_packageVersion": spec["version"],
        },
    ]
    if "file" in spec:
        digest = {"type": "Hash", "algorithm": "sha256", "hashValue": "c" * 64}
        elements.append(
            {
                "type": "software_File",
                "spdxId": f"{_BASE}#File-1",
                "name": spec["file"],
                "verifiedUsing": [digest],
            }
        )
    return _document(f"{_BASE}#Agent", elements)


def pointer(word: str) -> bytes:
    """A Git LFS pointer to a content that is the bytes of *word*."""
    raw = word.encode()
    digest = hashlib.sha256(raw).hexdigest()
    return (
        "version https://git-lfs.github.com/spec/v1\n"
        f"oid sha256:{digest}\nsize {len(raw)}\n"
    ).encode()


def _dist_info(spec: dict[str, Any]) -> dict[str, bytes]:
    meta = f"Metadata-Version: 2.4\nName: demo\nVersion: 1.0\n{spec.get('meta', '')}"
    raw = bytes.fromhex(spec["metadata_hex"]) if "metadata_hex" in spec else b""
    held = {
        "METADATA": raw or meta.encode(),
        "WHEEL": b"Wheel-Version: 1.0\nGenerator: review\nRoot-Is-Purelib: true\n"
        b"Tag: py3-none-any\n",
    }
    for name, given in spec.get("sboms", {}).items():
        held[f"sboms/{name}"] = sbom(given)
    return {f"demo-1.0.dist-info/{name}": data for name, data in held.items()}


def wheel(spec: dict[str, Any], copies: dict[str, bytes]) -> bytes:
    """The wheel *spec* describes, with the files *copies*; with ``bare``, no
    ``.dist-info``, and with ``record: false`` no ``RECORD`` in it."""
    held = {"demo/__init__.py": b"X = 1\n", **copies}
    held |= {name: pointer(word) for name, word in spec.get("lfs", {}).items()}
    held |= {name: text.encode() for name, text in spec.get("files", {}).items()}
    if not spec.get("bare"):
        held |= _dist_info(spec)
    if not spec.get("bare") and spec.get("record", True):
        names = [*held, "demo-1.0.dist-info/RECORD"]
        held["demo-1.0.dist-info/RECORD"] = "".join(f"{n},,\n" for n in names).encode()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in held.items():
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.external_attr = 0o644 << 16
            archive.writestr(info, data)
    return buffer.getvalue()


def sdist(spec: dict[str, Any]) -> bytes:
    """The ``.tar.gz`` sdist *spec* describes (``file``, ``files``)."""
    top = str(spec["file"]).removesuffix(".tar.gz")
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as archive:
        for name, text in spec["files"].items():
            raw = text.encode()
            info = tarfile.TarInfo(f"{top}/{name}")
            info.size, info.mtime = len(raw), EPOCH
            archive.addfile(info, io.BytesIO(raw))
    return gzip.compress(buffer.getvalue(), mtime=EPOCH)


def safetensors(spec: dict[str, Any]) -> bytes:
    """A Safetensors file of one small tensor: its ``metadata``, further
    ``extra_keys``, or a header padded to ``header_bytes``."""
    metadata = dict(spec.get("metadata", {}))
    metadata |= {f"key{i:05d}": "v" for i in range(spec.get("extra_keys", 0))}
    header: dict[str, Any] = {"__metadata__": metadata} if metadata else {}
    header["w"] = {"dtype": "F32", "shape": [2], "data_offsets": [0, 8]}
    raw = json.dumps(header).encode()
    raw = raw.ljust(spec.get("header_bytes", -(-len(raw) // 8) * 8))
    return struct.pack("<Q", len(raw)) + raw + bytes(8)


def _gguf_text(text: str) -> bytes:
    raw = text.encode()
    return struct.pack("<Q", len(raw)) + raw


def gguf(entries: dict[str, str | int]) -> bytes:
    """A GGUF 3 file with the metadata *entries* and one small tensor."""
    out = [b"GGUF", struct.pack("<IQQ", 3, 1, len(entries))]
    for key, value in entries.items():
        out.append(_gguf_text(key))
        if isinstance(value, int):
            out.append(struct.pack("<II", _GGUF_UINT32, value))
        else:
            out.append(struct.pack("<I", _GGUF_STRING) + _gguf_text(value))
    out.append(_gguf_text("w") + struct.pack("<IQIQ", 1, 2, 0, 0))
    raw = b"".join(out)
    return raw.ljust(-(-len(raw) // 32) * 32, b"\0") + bytes(32)
