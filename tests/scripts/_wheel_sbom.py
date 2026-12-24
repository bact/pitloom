# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The wheels and SBOMs the tests of ``scripts/extract_wheel_sbom.py`` build.

See also: test_extract_wheel_sbom.py, test_extract_wheel_sbom_magika.py.
"""

from __future__ import annotations

import base64
import hashlib
import json
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

SBOM_NAME = "pkg-1.0.spdx3.json"
EMPTY_SHA256 = hashlib.sha256(b"").hexdigest()
MAGIKA = {"method": "magika_content_detection", "tool": "magika==1.0.3"}


def record_line(arcname: str, data: bytes) -> str:
    digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest())
    return f"{arcname},sha256={digest.decode().rstrip('=')},{len(data)}"


def write_wheel(
    dist: Path,
    sboms: dict[str, bytes] | None = None,
    *,
    record: Callable[[str, bytes], str | None] = record_line,
    has_record: bool = True,
    name: str = "pkg-1.0-py3-none-any.whl",
) -> Path:
    """A wheel shaped like Hatchling's: payload, ``.dist-info``, ``RECORD``."""
    members = {
        "pkg/__init__.py": b"",
        "pkg-1.0.dist-info/METADATA": b"Metadata-Version: 2.4\nName: pkg\n"
        b"Version: 1.0\n",
        "pkg-1.0.dist-info/WHEEL": b"Wheel-Version: 1.0\nTag: py3-none-any\n",
    }
    members.update(
        {f"pkg-1.0.dist-info/sboms/{k}": v for k, v in (sboms or {}).items()}
    )
    lines = [record(arc, data) for arc, data in members.items()]
    if has_record:
        text = "\n".join(line for line in lines if line is not None)
        members["pkg-1.0.dist-info/RECORD"] = (text + "\n").encode()
    dist.mkdir(exist_ok=True)
    path = dist / name
    with zipfile.ZipFile(path, "w") as wheel:
        for arc, data in members.items():
            wheel.writestr(arc, data)
    return path


def file_element(
    name: str, *, content_type: bool = True, empty: bool = False
) -> dict[str, Any]:
    element: dict[str, Any] = {
        "type": "software_File",
        "spdxId": f"urn:x#{name}",
        "name": name,
    }
    if content_type:
        element["contentType"] = "text/x-python"
    if empty:
        element["verifiedUsing"] = [
            {"type": "Hash", "algorithm": "sha256", "hashValue": EMPTY_SHA256}
        ]
    return element


def annotation_element(name: str, method: dict[str, str] | None) -> dict[str, Any]:
    fields = {"copyright_text": {"source": "x"}}
    if method is not None:
        fields["content_type"] = method
    # A claim is under "field" (fields/2), an earlier entry under "fields".
    form = "field" if method is not None and "asserter" in method else "fields"
    return {
        "type": "Annotation",
        "subject": f"urn:x#{name}",
        "statement": json.dumps({form: fields, "kind": "fields"}),
    }


def sbom_bytes(*elements: dict[str, Any]) -> bytes:
    return json.dumps({"@graph": list(elements)}).encode()


def magika_sbom() -> bytes:
    return sbom_bytes(
        file_element("dir", content_type=False),
        file_element("a.py"),
        annotation_element("a.py", MAGIKA),
        file_element("b.py"),
        annotation_element("b.py", MAGIKA),
    )
