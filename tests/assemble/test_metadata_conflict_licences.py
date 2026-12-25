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
from pitloom.core import claim as cm
from pitloom.extract.project import read_project
from tests._license_graph import project_graph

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
def test_neither_stands_when_a_file_is_declared_instead(
    licence_file: bool, tmp_path: Path
) -> None:
    files = {
        "setup.py": f"{_SETUP}license='Commercial')\n",
        "setup.cfg": "[metadata]\nlicense = Internal\n",
    }
    if licence_file:
        files["LICENSE"] = "SPDX-License-Identifier: BSD-3-Clause\n"
    conflicts, entry, _ = _read(_written(tmp_path, files))
    assert entry["source"] == ("LICENSE" if licence_file else "setup.py")
    if licence_file:  # neither names a licence: nothing differs from the file's
        assert not conflicts and "rule" not in entry
        return
    (record,) = conflicts.values()
    assert _statuses(record) == [
        ("Commercial", "selected"),
        ("Internal", "passed-over"),
    ]
    assert record["candidate"][1]["eligibility_rule"] == "not-comparable"
    assert record["rule"] == {"license_declared": entry["rule"]}
    assert (entry["rule"], record["no_conclusion"]) == (
        *("source-order", cm.NO_CONCLUSION_RELATION_UNKNOWN),
    )


def test_a_licence_first_leaves_out_no_other_field(tmp_path: Path) -> None:
    """The licence's conflict is not written with the other fields'."""
    files = {
        "setup.py": f"{_SETUP}license='MIT')\n",
        "setup.cfg": "[metadata]\nversion = 2\nlicense = ISC\n",
    }
    metadata = read_project(_written(tmp_path, files))[0]
    held = metadata.field_conflicts
    metadata.field_conflicts = {k: held[k] for k in ("license", "version")}
    graph = project_graph(metadata)
    said = [json.loads(e["statement"]) for e in graph if "statement" in e]
    found = [one["field"] for one in said if one.get("kind") == "conflict"]
    assert sorted(found) == ["license", "version"]


def test_a_licence_file_that_differs_has_the_same_form(tmp_path: Path) -> None:
    """Both conflicts at once: one form and one count."""
    files = {
        "setup.py": f"{_SETUP}license='MIT')\n",
        "setup.cfg": "[metadata]\nversion = 2\nlicense = MIT\n",
        "LICENSE": "SPDX-License-Identifier: BSD-3-Clause\n",
    }
    conflicts, entry, _ = _read(_written(tmp_path, files))
    forms = {ident: (c["field"], c["schema"]) for ident, c in conflicts.items()}
    assert forms == {
        "Annotation-conflict-2": ("version", cm.CONFLICT_SCHEMA),
        "Annotation-conflict-1": ("license", cm.CONFLICT_SCHEMA),
    }
    assert "rule" not in entry


@pytest.mark.parametrize(
    ("stated", "read"), [("GPLv3", "GPL-3.0"), ("New BSD", "BSD-3-Clause")]
)
def test_a_licence_kept_as_spelt_is_selected(
    stated: str, read: str, tmp_path: Path
) -> None:
    """The licence is the one declared, and the spelling is beside it."""
    files = {
        "setup.py": f"{_SETUP}license='{stated}')\n",
        "setup.cfg": "[metadata]\nlicense = MIT\n",
    }
    conflicts, entry, _ = _read(_written(tmp_path, files))
    (record,) = conflicts.values()
    assert _statuses(record) == [(read, "selected"), ("MIT", "passed-over")]
    assert record["candidate"][0]["written"] == stated
    assert entry["rule"] == "source-order"
