# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence conflicts of a main package, by who differs: two statements
of its metadata are ``conflict/2``, a statement and a licence file (or a
caller) ``conflict/1``, each with its own ids.

See also: test_metadata_conflict_records.py (every field),
test_root_licences_metadata.py (which licences are declared).
"""

from __future__ import annotations

import io
import json
import tarfile
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.assemble.spdx3.provenance import CONFLICT_SCHEMA_URL
from pitloom.core import claim as cm

pytestmark = pytest.mark.platform

_APACHE = "License :: OSI Approved :: Apache Software License"
_TWO = (
    '[project]\nname = "p"\nversion = "1"\nlicense = {text = "MIT"}\n'
    f'classifiers = ["{_APACHE}"]\n'
)
_SETUP = "from setuptools import setup\nsetup(name='p', version='1', "


def _read(source: Path) -> tuple[dict[str, dict[str, Any]], dict[str, Any], set[str]]:
    """The conflict statements of the main package by the end of their id,
    its ``license`` entry, and the kinds of its licence relationships."""
    graph = json.loads(generate_project_sbom(source, offline=True))["@graph"]
    (sbom,) = (e for e in graph if e["type"] == "software_Sbom")
    (main,) = sbom["rootElement"]
    said = {
        e["spdxId"].rpartition("#")[2]: json.loads(e["statement"])
        for e in graph
        if e["type"] == "Annotation" and e["subject"] == main
    }
    entry: dict[str, Any] = {}
    for one in said.values():
        entry = one.get("legacy", {}).get("license", entry)
    kinds = {
        e["relationshipType"]
        for e in graph
        if e.get("from") == main and "License" in e["relationshipType"]
    }
    return {k: v for k, v in said.items() if v["kind"] == "conflict"}, entry, kinds


def _written(root: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(text.encode())
    return root


def _sdist(root: Path, files: dict[str, str]) -> Path:
    path = root / "p-1.tar.gz"
    with tarfile.open(path, "w:gz") as archive:
        for name, text in files.items():
            member = tarfile.TarInfo(f"p-1/{name}")
            member.size = len(text.encode())
            archive.addfile(member, io.BytesIO(text.encode()))
    return path


def _statuses(record: dict[str, Any]) -> list[tuple[str, str]]:
    return [(c["value"], c["status"]) for c in record["candidate"]]


@pytest.mark.parametrize("route", ["directory", "sdist"])
def test_a_field_and_a_classifier_of_one_source(route: str, tmp_path: Path) -> None:
    """The conflict no reader compared is written like any other, and the
    entry of the licence kept says its rule."""
    if route == "directory":
        source = _written(tmp_path, {"pyproject.toml": _TWO})
    else:
        header = "Metadata-Version: 2.1\nName: p\nVersion: 1\nLicense: MIT\n"
        header += f"Classifier: {_APACHE}\n"
        source = _sdist(tmp_path, {"PKG-INFO": header, "pyproject.toml": _TWO})
    conflicts, entry, kinds = _read(source)
    ((ident, record),) = conflicts.items()
    assert (ident, record["schema"]) == ("Annotation-conflict-1", cm.CONFLICT_SCHEMA)
    assert _statuses(record) == [
        ("MIT", "selected"),
        ("Apache Software License", "passed-over"),
    ]
    assert record["rule"] == {"license_declared": "source-order"}
    assert entry["rule"] == "source-order"
    assert kinds == {"hasDeclaredLicense"}


def test_a_licence_chosen_within_its_family_still_conflicts(tmp_path: Path) -> None:
    """``BSD License`` of ``setup.cfg`` gives way to ``BSD-3-Clause``, which
    still differs from the classifier beside it."""
    setup = f"{_SETUP}license='BSD-3-Clause', classifiers=['{_APACHE}'])\n"
    cfg = "[metadata]\nlicense = BSD License\n"
    conflicts, entry, kinds = _read(
        _written(tmp_path, {"setup.py": setup, "setup.cfg": cfg})
    )
    (record,) = conflicts.values()
    assert _statuses(record)[0] == ("BSD-3-Clause", "selected")
    assert (entry["narrowed-from"], entry["rule"]) == ("BSD License", "source-order")
    assert kinds == {"hasDeclaredLicense"}


@pytest.mark.parametrize("licence_file", [True, False])
def test_neither_is_selected_when_a_file_is_declared_instead(
    licence_file: bool, tmp_path: Path
) -> None:
    files = {
        "setup.py": f"{_SETUP}license='Proprietary')\n",
        "setup.cfg": "[metadata]\nlicense = Internal\n",
    }
    if licence_file:
        files["LICENSE"] = "SPDX-License-Identifier: BSD-3-Clause\n"
    conflicts, entry, _ = _read(_written(tmp_path, files))
    (record,) = conflicts.values()
    kept = "passed-over" if licence_file else "selected"
    assert sorted(_statuses(record)) == [
        ("Internal", "passed-over"),
        ("Proprietary", kept),
    ]
    assert ("rule" in record) is ("rule" in entry) is not licence_file
    assert entry["source"] == ("LICENSE" if licence_file else "setup.py")
    assert record["schema"] == cm.CONFLICT_SCHEMA


def test_a_licence_file_that_differs_is_the_other_form(tmp_path: Path) -> None:
    """Both conflicts at once: each by its own form and its own count."""
    files = {
        "setup.py": f"{_SETUP}license='MIT')\n",
        "setup.cfg": "[metadata]\nversion = 2\nlicense = MIT\n",
        "LICENSE": "SPDX-License-Identifier: BSD-3-Clause\n",
    }
    conflicts, entry, _ = _read(_written(tmp_path, files))
    forms = {ident: (c["field"], c["schema"]) for ident, c in conflicts.items()}
    (other,) = (ident for ident in forms if not ident.startswith("Annotation-conflict"))
    assert forms.pop(other) == ("license", CONFLICT_SCHEMA_URL)
    assert forms == {"Annotation-conflict-1": ("version", cm.CONFLICT_SCHEMA)}
    assert "rule" not in entry


@pytest.mark.parametrize("stated", ["GPLv3", "New BSD"])
def test_a_licence_kept_as_spelt_is_selected(stated: str, tmp_path: Path) -> None:
    """The value kept is compared with the licence declared by what each
    reads as, not by its spelling."""
    files = {
        "setup.py": f"{_SETUP}license='{stated}')\n",
        "setup.cfg": "[metadata]\nlicense = MIT\n",
    }
    conflicts, entry, _ = _read(_written(tmp_path, files))
    (record,) = conflicts.values()
    assert _statuses(record) == [(stated, "selected"), ("MIT", "passed-over")]
    assert entry["rule"] == "source-order"


_OR = "BSD-3-Clause OR MIT"


@pytest.mark.parametrize(
    ("files", "declared"),
    [
        (
            {
                "setup.py": f"{_SETUP}license='Proprietary')\n",
                "setup.cfg": "[metadata]\nlicense = Apache-2.0\n",
                "LICENSE": "SPDX-License-Identifier: Apache-2.0\n",
            },
            "Apache-2.0",
        ),
        (
            {
                "setup.py": f"{_SETUP}license='{_OR}', classifiers=['{_APACHE}'])\n",
                "p.egg-info/PKG-INFO": "Name: p\nVersion: 1\nLicense: MIT License\n",
            },
            _OR,
        ),
    ],
    ids=["equals-the-declared", "no-licence-file"],
)
def test_values_passed_over_may_be_licences(
    files: dict[str, str], declared: str, tmp_path: Path
) -> None:
    """Neither is, on its own, what the package declares, though each names
    a licence and one can equal it."""
    source = _written(tmp_path, files)
    conflicts, _, _ = _read(source)
    (record,) = conflicts.values()
    assert {status for _, status in _statuses(record)} == {"passed-over"}
    assert "rule" not in record
    graph = json.loads(generate_project_sbom(source, offline=True))["@graph"]
    assert [
        e["simplelicensing_licenseExpression"]
        for e in graph
        if e["type"] == "simplelicensing_LicenseExpression"
    ] == [declared]
