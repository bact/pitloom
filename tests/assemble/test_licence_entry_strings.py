# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence provenance entries, as literal strings, written by the
real writers: what each wrote before its claim was typed, key for key.

Only calls whose shape did not change with the claims are used, so this
module runs unchanged on the tree before them: a string that differs
there, or here, is a writer that drifted.

See also: ``test_licence_writer_claims.py`` and
``tests/extract/test_license_entries.py`` (the claims behind the strings).
"""

from __future__ import annotations

import json
from importlib.metadata import version
from pathlib import Path
from typing import Any

import pytest
from pyproject_metadata import License
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3 import _deps_license_files as files_mod
from pitloom.assemble.spdx3 import deps_installed
from pitloom.assemble.spdx3._license_elements import get_or_create_license_element
from pitloom.assemble.spdx3.deps import _enrich_from_installed
from pitloom.assemble.spdx3.deps_license import WeakLicense, emit_weak_license
from pitloom.assemble.spdx3.provenance import (
    DEPLOYED_PACKAGE_SOURCE,
    INSTALLED_DEPENDENCY_SOURCE,
)
from pitloom.core.models import _clear_doc_counters, compute_doc_uuid, generate_spdx_id
from pitloom.core.project import ProjectMetadata
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.extract._license import (
    apply_in_package_license_files,
    detect_license_for_project,
)
from pitloom.extract._license_root import read_root_licences
from pitloom.extract.project._pyproject_license import stated_pyproject_license

from .conftest import _FakeDistribution, _FakeMetadata, _FakePackagePath, _make_ci

# Licence texts are read from files, and licence files from a directory.
pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_TEXTS = Path(__file__).resolve().parent.parent / "fixtures" / "license-texts"
_MIT = (_TEXTS / "attrs-26.1.0-LICENSE").read_text(encoding="utf-8")
_TOOL = f"Tool: licenseid=={version('licenseid')}"
# No rule: that is the conclusion's.
_OWN = f"Method: licenseid_detection | {_TOOL}"
_KEY = "Source: pyproject.toml | Field: project.license"
_ENTRY = "dep-1.0.dist-info/licenses/LICENSE"


@pytest.mark.parametrize(
    ("members", "archive", "stated", "expected"),
    [
        (
            {"CITATION.cff": b"cff-version: 1.2.0\nlicense: Apache-2.0\n"},
            None,
            None,
            "Source: CITATION.cff | Field: license",
        ),
        (
            {"codemeta.json": b'{"license": "https://spdx.org/licenses/MIT"}'},
            "p-1.0.tar.gz",
            None,
            "Source: codemeta.json | File: p-1.0.tar.gz | Field: license",
        ),
        (
            {"LICENSE": _MIT.encode()},
            None,
            None,
            f"Source: LICENSE | {_OWN}",
        ),
        # Beside a stated licence the file declares its own.
        (
            {"LICENCE.txt": _MIT.encode()},
            "p-1.0.tar.gz",
            "Apache-2.0",
            f"Source: LICENCE.txt | File: p-1.0.tar.gz | {_OWN}",
        ),
    ],
    ids=["citation", "codemeta-in-archive", "text", "text-in-archive"],
)
def test_a_project_file(
    members: dict[str, bytes],
    archive: str | None,
    stated: str | None,
    expected: str,
) -> None:
    metadata = ProjectMetadata(name="p", license_name=stated)
    apply_in_package_license_files(metadata, members, archive, project="p")
    declared = read_root_licences(metadata).declared
    assert [licence.entry for licence in declared][-1] == expected
    assert len(declared) == (2 if stated else 1)
    assert metadata.license_concluded is None


def test_copyright_notices() -> None:
    members = {
        "LICENSE": b"Copyright 2026 A Person\n",
        "COPYING": b"Copyright 2025 B\n",
    }
    metadata = ProjectMetadata(name="p")
    apply_in_package_license_files(metadata, members, "p.whl", project="p.whl")
    assert metadata.provenance["copyright_text"] == (
        "Source: LICENSE, COPYING | File: p.whl | Method: copyright_notice_lines"
    )
    alone = ProjectMetadata(name="p")
    apply_in_package_license_files(alone, {"LICENSE": members["LICENSE"]}, project="p")
    assert alone.provenance["copyright_text"] == (
        "Source: LICENSE | Method: copyright_notice_lines"
    )


@pytest.mark.parametrize(
    ("case", "classifiers", "expected"),
    [
        ("MIT", [], ("MIT", None)),
        (" MIT ", [], ("MIT", _KEY)),
        (
            License(text="My own terms", file=None),
            [],
            ("My own terms", f"{_KEY}.text"),
        ),
        (
            License(text=_MIT, file=None),
            [],
            ("MIT", f"{_KEY}.text | Method: licenseid_detection | {_TOOL}"),
        ),
        (
            License(text=_MIT, file=Path("LICENCE.md")),
            [],
            ("MIT", f"{_KEY} | Method: licenseid_detection | {_TOOL}"),
        ),
        (
            License(text="My own terms", file=Path("LICENCE.md")),
            [],
            ("My own terms", _KEY),
        ),
        (
            "file:mit",
            [],
            ("MIT", f"Source: LICENCE.md | Method: licenseid_detection | {_TOOL}"),
        ),
        ("file:BSD-3-Clause\n", [], ("BSD-3-Clause", "Source: LICENCE.md")),
        (
            None,
            ["License :: OSI Approved :: MIT License"],
            ("MIT License", "Source: pyproject.toml | Field: project.classifiers"),
        ),
    ],
    ids=[
        "id",
        "id-stripped",
        "text",
        "text-matched",
        "file-as-text-matched",
        "file-as-text",
        "file-read-matched",
        "file-read-id",
        "classifier",
    ],
)
def test_a_manifest_licence(
    tmp_path: Path, case: Any, classifiers: list[str], expected: tuple[Any, ...]
) -> None:
    obj, where = case, None
    if isinstance(case, str) and case.startswith("file:"):
        text = _MIT if case == "file:mit" else case[5:]
        (tmp_path / "LICENCE.md").write_text(text, encoding="utf-8")
        obj, where = License(text="", file=tmp_path / "LICENCE.md"), tmp_path
    assert stated_pyproject_license(obj, classifiers, where) == expected


def test_the_hook_front(tmp_path: Path) -> None:
    """The Hatchling hook gives its source as a string."""
    found = detect_license_for_project(tmp_path, _MIT, f"{_KEY}.text")
    assert found == ("MIT", f"{_KEY}.text | Method: licenseid_detection | {_TOOL}")
    assert detect_license_for_project(tmp_path, _MIT) == (
        "MIT",
        f"Method: licenseid_detection | {_TOOL}",
    )
    assert detect_license_for_project(tmp_path, " MIT ", _KEY) == ("MIT", None)


@pytest.mark.parametrize(
    ("written", "value", "notes"),
    [
        ("MIT", "MIT", ""),
        ("mit", "MIT", f" | Normalized-From: mit | {_TOOL}"),
        (
            "Apache2 OR GPL-3.0+",
            "Apache-2.0 OR GPL-3.0-or-later",
            " | Normalized-From: Apache2 OR GPL-3.0+ | Method: licenseid_resolution"
            " | Resolution-1: Apache2 OR GPL-3.0+ -> Apache-2.0 OR GPL-3.0-or-later"
            f" (separator, version_spelling) | Expansion-1: plus_to_or_later | {_TOOL}",
        ),
        (
            "GPL-2.0+",
            "GPL-2.0-or-later",
            f" | Normalized-From: GPL-2.0+ | Expansion-1: plus_to_or_later | {_TOOL}",
        ),
        (
            "LGPL-2.1 AND gpl-2.0",
            "GPL-2.0 AND LGPL-2.1",
            f" | Normalized-From: LGPL-2.1 AND gpl-2.0 | {_TOOL}"
            " | Deprecated-License-Id: GPL-2.0 (GPL-2.0-only or GPL-2.0-or-later);"
            " LGPL-2.1 (LGPL-2.1-only or LGPL-2.1-or-later)",
        ),
        ("UNKNOWN", "NOASSERTION", " | Normalized-From: UNKNOWN"),
    ],
    ids=["as-written", "form", "every-key", "expanded", "deprecated", "placeholder"],
)
def test_the_element_builder_names_what_was_rewritten(
    written: str, value: str, notes: str
) -> None:
    doc_uuid = compute_doc_uuid("demo", "1.0", [])
    _clear_doc_counters(doc_uuid)
    element = get_or_create_license_element(
        written, _KEY, _make_ci(), "demo", doc_uuid, Spdx3JsonExporter()
    )
    assert element is not None
    assert (element.value, element.provenance) == (value, _KEY + notes)


@pytest.mark.parametrize(
    "source", [INSTALLED_DEPENDENCY_SOURCE, DEPLOYED_PACKAGE_SOURCE]
)
@pytest.mark.parametrize(
    ("stated", "place"),
    [
        (None, f"File: {_ENTRY} | {_OWN}"),
        # The header holds the file's text: one statement, the header's.
        (_MIT, _OWN),
    ],
    ids=["silent", "body"],
)
def test_a_dependency_licence_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    source: str,
    stated: str | None,
    place: str,
) -> None:
    fields = (
        {"Version": "1.0"} if stated is None else {"Version": "1.0", "License": stated}
    )
    meta = _FakeMetadata(fields, license_files=["LICENSE"])
    dist = _FakeDistribution(tmp_path, [_FakePackagePath(tmp_path, _ENTRY, _MIT)])
    monkeypatch.setattr(deps_installed, "get_pkg_metadata", lambda name: meta)
    monkeypatch.setattr(files_mod, "get_pkg_distribution", lambda name: dist)
    doc_uuid = compute_doc_uuid("demo", "1.0", [])
    _clear_doc_counters(doc_uuid)
    exporter, creation = Spdx3JsonExporter(), _make_ci()
    dep = spdx3.software_Package(
        spdxId=generate_spdx_id("Package", doc_name="demo", doc_uuid=doc_uuid),
        name="dep",
        creationInfo=creation,
    )
    exporter.add_package(dep)
    _enrich_from_installed(
        "dep", dep, creation, "demo", doc_uuid, exporter, installed_source=source
    )
    entry = f"Source: {source} | Package: dep | {place}"
    assert entry in exporter.to_json(pretty=False).replace("\\n", "\n")


_CLASSIFIER = ["License :: OSI Approved :: MIT License"]
_WITH = "GPL-2.0-only WITH Classpath-exception-2.0"
#: The type of the element a placeholder alone is written as.
_NO_ASSERTION = "expandedlicensing_NoAssertionLicense"


def enriched(
    monkeypatch: pytest.MonkeyPatch, root: Path, source: str, meta: _FakeMetadata
) -> list[str]:
    """Every string of the SBOM of a dependency ``dep`` whose installed
    metadata is *meta*, with no file of its own."""
    dist = _FakeDistribution(root, [])
    monkeypatch.setattr(deps_installed, "get_pkg_metadata", lambda name: meta)
    monkeypatch.setattr(files_mod, "get_pkg_distribution", lambda name: dist)
    doc_uuid = compute_doc_uuid("demo", "1.0", [])
    _clear_doc_counters(doc_uuid)
    exporter, creation = Spdx3JsonExporter(), _make_ci()
    dep = spdx3.software_Package(
        spdxId=generate_spdx_id("Package", doc_name="demo", doc_uuid=doc_uuid),
        name="dep",
        creationInfo=creation,
    )
    exporter.add_package(dep)
    weak = WeakLicense()
    _enrich_from_installed(
        "dep",
        dep,
        creation,
        "demo",
        doc_uuid,
        exporter,
        installed_source=source,
        weak=weak,
    )
    emit_weak_license(weak, dep, (creation, "demo", doc_uuid), exporter)
    return _texts(exporter.to_json(pretty=False))


_RESOLVED = (
    " | Field: Classifier | Normalized-From: MIT License"
    " | Method: licenseid_resolution"
    f" | Resolution-1: MIT License -> MIT (listed_name) | {_TOOL}"
)


@pytest.mark.parametrize(
    "source", [INSTALLED_DEPENDENCY_SOURCE, DEPLOYED_PACKAGE_SOURCE]
)
@pytest.mark.parametrize(
    ("fields", "classifiers", "licence", "tail"),
    [
        ({"License-Expression": "MIT"}, [], "MIT", ""),
        ({"License-Expression": _WITH}, [], _WITH, ""),
        (
            {"License-Expression": "MIT OR Apache-2.0"},
            [],
            "Apache-2.0 OR MIT",
            f" | Normalized-From: MIT OR Apache-2.0 | {_TOOL}",
        ),
        # A placeholder alone is kept, as no assertion.
        ({"License": "UNKNOWN"}, [], _NO_ASSERTION, " | Normalized-From: UNKNOWN"),
        # A placeholder is not a claim: the next header is read.
        ({"License-Expression": "UNKNOWN", "License": "MIT"}, [], "MIT", ""),
        (
            {"License": "GPL-2.0"},
            [],
            "GPL-2.0",
            " | Deprecated-License-Id: GPL-2.0 (GPL-2.0-only or GPL-2.0-or-later)",
        ),
        ({"License": "UNKNOWN"}, _CLASSIFIER, "MIT", _RESOLVED),
        ({}, _CLASSIFIER, "MIT", _RESOLVED),
    ],
    ids=[
        "expression",
        "with",
        "or",
        "placeholder",
        "placeholder-expression",
        "deprecated",
        "placeholder-classifier",
        "classifier",
    ],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_dependency_licence_header(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    source: str,
    fields: dict[str, str],
    classifiers: list[str],
    licence: str,
    tail: str,
) -> None:
    meta = _FakeMetadata({"Version": "1.0", **fields}, classifiers=classifiers)
    texts = enriched(monkeypatch, tmp_path, source, meta)
    entry = f"Source: {source} | Package: dep{tail}"
    assert f"Metadata provenance: license: {entry}" in texts
    assert licence in texts


@pytest.mark.parametrize(
    "fields",
    [{}, {"License": ""}, {"License-Expression": ""}],
    ids=["absent", "empty", "empty-expression"],
)
def test_a_dependency_that_states_no_licence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fields: dict[str, str]
) -> None:
    """No header, or a blank one: no licence entry."""
    meta = _FakeMetadata({"Version": "1.0", **fields})
    texts = enriched(monkeypatch, tmp_path, INSTALLED_DEPENDENCY_SOURCE, meta)
    assert [text for text in texts if "license" in text.lower()] == []


def _texts(sbom: str) -> list[str]:
    """Every string of the SBOM *sbom*, in document order."""
    found: list[str] = []

    def walk(node: Any) -> None:
        if isinstance(node, str):
            found.append(node)
        elif isinstance(node, dict):
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(json.loads(sbom))
    return found
