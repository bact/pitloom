# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The name of a file's element: NFC for a file of the user's disk, the
directories above it too; an archive member's name as the archive states
it. Two files of one directory whose names differ only in their Unicode
form both keep their element, under one name.

See also: tests/extract/test_model_listed.py,
tests/extract/project/test_version_listed.py (``Source`` and ``Listed``).
"""

from __future__ import annotations

import json
import os
import unicodedata
from pathlib import Path

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom import generate
from pitloom.assemble.spdx3.document import build
from pitloom.core.document import DocumentModel
from pitloom.core.path_below import nfc
from pitloom.core.project import ProjectFile, ProjectMetadata
from tests.registry_helpers import make_registry

pytestmark = pytest.mark.platform

_NFC = "caf\u00e9"
_NFD = unicodedata.normalize("NFD", _NFC)


def _project(root: Path, names: list[str]) -> Path:
    (root / "src" / "pk").mkdir(parents=True)
    (root / "pyproject.toml").write_bytes(
        b'[build-system]\nrequires = ["hatchling"]\n'
        b'build-backend = "hatchling.build"\n'
        b'[project]\nname = "pk"\nversion = "1.0"\n'
    )
    (root / "src" / "pk" / "__init__.py").write_bytes(b"")
    for index, name in enumerate(names):
        (root / "src" / "pk" / f"d{name}").mkdir(exist_ok=True)
        (root / "src" / "pk" / f"d{name}" / "x.txt").write_bytes(b"x%d" % index)
        (root / "src" / "pk" / f"{name}.txt").write_bytes(b"f%d" % index)
    return root


def _file_names(root: Path) -> list[str]:
    graph = json.loads(generate(root, offline=True))["@graph"]
    return sorted(e["name"] for e in graph if e["type"] == "software_File")


def test_the_shared_step_and_an_archive_member() -> None:
    assert _NFD != _NFC and nfc(_NFD) == _NFC == nfc(_NFC)
    assert nfc("a\udcff") == "a\udcff"  # a lone surrogate stays
    disk = ProjectFile(physical_path=_NFD, distribution_path=_NFD, on_disk=True)
    member = ProjectFile(physical_path=_NFD, distribution_path=_NFD)
    assert (disk.element_name, member.element_name) == (_NFC, _NFD)


@pytest.mark.parametrize("stored", [_NFD, _NFC, "plain"])
def test_a_file_on_disk_and_its_directory_are_named_in_nfc(
    tmp_path: Path, stored: str
) -> None:
    root = _project(tmp_path / "proj", [stored])
    if f"{stored}.txt" not in os.listdir(root / "src" / "pk"):
        pytest.skip("the file system does not keep this form of the name")
    name = nfc(stored)
    assert _file_names(root) == sorted(
        ["pk", "pk/__init__.py", f"pk/d{name}", f"pk/d{name}/x.txt", f"pk/{name}.txt"]
    )


def test_two_files_that_differ_only_in_form_both_keep_an_element(
    tmp_path: Path,
) -> None:
    """Where one directory can hold both (not macOS): nothing is dropped
    and nothing fails; the two elements share a name (an open item)."""
    root = _project(tmp_path / "proj", [_NFD, _NFC])
    if len([n for n in os.listdir(root / "src" / "pk") if n.endswith(".txt")]) != 2:
        pytest.skip("the file system holds one file for both forms")
    names = _file_names(root)
    assert names.count(f"pk/{_NFC}.txt") == 2
    assert names.count(f"pk/d{_NFC}/x.txt") == 2


@pytest.mark.parametrize("with_registry", [False, True], ids=["plain", "registry"])
def test_the_document_keeps_both_files_of_one_name(with_registry: bool) -> None:
    """The same, on any file system: the scan's two files reach the
    document builder; each gets its own element and directory chain, none
    is dropped, with an ID registry or without."""
    files = [
        ProjectFile(
            f"pk/d{form}/{form}.txt",
            f"pk/d{form}/{form}.txt",
            digest_sha256=digit * 64,
            digest_sha512=digit * 128,
            on_disk=True,
        )
        for form, digit in ((_NFD, "1"), (_NFC, "2"))
    ]
    member = f"pk/{_NFD}.whl"
    files.append(ProjectFile(member, member, "3" * 64, "3" * 128))
    doc = DocumentModel(project=ProjectMetadata(name="pk", version="1", files=files))
    exporter = build(doc, registry=make_registry() if with_registry else None)
    found = [
        o for o in exporter.object_set.objects if isinstance(o, spdx3.software_File)
    ]
    names = sorted(str(o.name) for o in found)
    assert names == sorted(
        [
            "pk",
            f"pk/d{_NFC}",
            f"pk/d{_NFC}",
            f"pk/d{_NFC}/{_NFC}.txt",
            f"pk/d{_NFC}/{_NFC}.txt",
            f"pk/{_NFD}.whl",  # not of the disk: as its archive states it
        ]
    )
    assert len({o.spdxId for o in found}) == len(found)
