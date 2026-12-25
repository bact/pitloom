# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Make the input of one scenario in a folder.

Every byte is fixed (archive dates included), so a run can be compared with
another. Nothing here is read back from Pitloom, but for
:func:`needs_root`: a fragment about the project's own package needs the id
Pitloom gives it, which ``_mr_run.py`` asks for first.

See also: ``_mr_load.py`` (the format), ``_mr_files.py`` (the file makers).
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from _mr_files import fragment, gguf, pointer, safetensors, sbom, sdist, wheel

__all__ = ["FIXTURES", "make", "needs_root", "write_root_fragment"]

FIXTURES = Path(__file__).resolve().parents[2] / "tests" / "fixtures"
_DEMO = """[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "demo"
version = "{version}"
{project}

{tool}
"""


def _put(folder: Path, name: str, raw: bytes) -> Path:
    path = folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return path


def _demo(folder: Path, spec: dict[str, str]) -> None:
    text = _DEMO.format(
        version=spec.get("version", "0.1"),
        project=spec.get("project", "").strip(),
        tool=spec.get("tool", "").strip(),
    )
    _put(folder, "demo/pyproject.toml", (text.rstrip() + "\n").encode())
    _put(folder, "demo/demo/__init__.py", b"X = 1\n")


def _copied(folder: Path, given: dict[str, Any]) -> None:
    for name, source in given.get("copies", {}).items():
        _put(folder, name, b"")
        shutil.copyfile(FIXTURES / source, folder / name)
    for name, sources in given.get("joined", {}).items():
        texts = [(FIXTURES / one).read_bytes() for one in sources]
        _put(folder, name, b"\n\n".join(texts))
    for name, count in given.get("cut", {}).items():
        path = folder / name
        path.write_bytes(path.read_bytes()[:-count])


def _archives(folder: Path, given: dict[str, Any]) -> None:
    for spec in given.get("wheels", []):
        copies = {
            name: (FIXTURES / source).read_bytes()
            for name, source in spec.get("copies", {}).items()
        }
        _put(folder, spec["file"], wheel(spec, copies))
    if "sdist" in given:
        _put(folder, given["sdist"]["file"], sdist(given["sdist"]))
    for name, spec in given.get("sboms", {}).items():
        _put(folder, name, sbom(spec))


def make(folder: Path, given: dict[str, Any]) -> None:
    """Make the input *given* in *folder*, an empty directory."""
    if "demo" in given:
        _demo(folder, given["demo"])
    for name, text in given.get("files", {}).items():
        _put(folder, name, text.encode())
    for name, text in given.get("files_hex", {}).items():
        _put(folder, name, bytes.fromhex(text))
    _copied(folder, given)
    for name, word in given.get("lfs", {}).items():
        _put(folder, name, pointer(word))
    for name, spec in given.get("safetensors", {}).items():
        _put(folder, name, safetensors(spec))
    for name, entries in given.get("gguf", {}).items():
        _put(folder, name, gguf(entries))
    for name, elements in given.get("fragments", {}).items():
        _put(folder, name, fragment(Path(name).stem, elements))
    for name, target in given.get("links", {}).items():
        (folder / name).symlink_to(target)
    _archives(folder, given)


def needs_root(given: dict[str, Any]) -> bool:
    """Whether the input *given* holds a fragment about the project's own
    package."""
    return "root_fragment" in given or "root_licence" in given


def write_root_fragment(folder: Path, given: dict[str, Any], root: str) -> None:
    """Write each ``root_fragment`` of *given* (its fields, on the package
    whose id is *root*) and each ``root_licence`` (a licence it concludes)."""
    package = {"type": "software_Package", "spdxId": root, "name": "demo"}
    for name, fields in given.get("root_fragment", {}).items():
        _put(folder, name, fragment(Path(name).stem, [{**package, **fields}]))
    for name, licence in given.get("root_licence", {}).items():
        element = {
            "type": "simplelicensing_LicenseExpression",
            "spdxId": "#License-1",
            "simplelicensing_licenseExpression": licence,
        }
        concluded = {
            "type": "Relationship",
            "spdxId": "#Relationship-1",
            "relationshipType": "hasConcludedLicense",
            "from": root,
            "to": ["#License-1"],
        }
        _put(folder, name, fragment(Path(name).stem, [package, element, concluded]))
