# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The SBOM a project with dependencies gives, in the claim form: the main
package's ``dependencies`` and ``locked_dependency`` claims and its lock's
``partial`` outcomes, each dependency's edge and version claims, no
requirement text, no version ``unknown``; the same bytes twice.

See also: tests/assemble/test_dep_claims.py (the entries, unit by unit).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.core.creation import CreationMetadata
from pitloom.core.provenance import ProvenanceConfig
from tests._spdx3_validate import assert_spdx3_valid

pytestmark = pytest.mark.platform  # files

_PROJECT = (
    '[project]\nname = "demo"\nversion = "1.0"\n'
    'dependencies = ["idna>=99", "six==1.0.0", "notinstalledpkgxyz>=1"]\n'
)
_PINS = b"idna==3.10\nsix==1.16.0\nurllib3==2.2.3\n"
_WHEN = CreationMetadata(creation_datetime="2026-01-01T00:00:00Z")
_FULL = ProvenanceConfig(format="annotation", detail="full")


def _sbom(root: Path, files: dict[str, bytes]) -> dict[str, Any]:
    root.mkdir()
    for name, data in files.items():
        (root / name).write_bytes(data)
    text = generate_project_sbom(
        root, offline=True, provenance=_FULL, creation_metadata=_WHEN
    )
    written = root / "sbom.json"
    written.write_bytes(text.encode("utf-8"))
    assert_spdx3_valid(written)
    loaded: dict[str, Any] = json.loads(text)
    return loaded


def _fields(sbom: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Each package's name -> its ``fields/2`` entries, merged, with its
    ``source_outcome`` list."""
    names = {e["spdxId"]: e["name"] for e in sbom["@graph"] if "name" in e}
    out: dict[str, dict[str, Any]] = {}
    for element in sbom["@graph"]:
        if element.get("type") != "Annotation":
            continue
        said = json.loads(element["statement"])
        if said.get("kind") != "fields":
            continue
        held = out.setdefault(names[element["subject"]], {})
        held.update(said.get("field", {}))
        held.update({f"legacy:{k}": v for k, v in said.get("legacy", {}).items()})
        held["source_outcome"] = said.get("source_outcome", [])
    return out


def _packages(sbom: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {e["name"]: e for e in sbom["@graph"] if e["type"] == "software_Package"}


def test_a_pin_file_project_in_the_claim_form(tmp_path: Path) -> None:
    sbom = _sbom(
        tmp_path / "p", {"pyproject.toml": _PROJECT.encode(), "requirements.txt": _PINS}
    )
    fields = _fields(sbom)
    pins = {"source": "requirements.txt", "kind": "pin-file"}
    assert fields["demo"]["locked_dependency"] == {
        **pins,
        "asserter": "originator",
        "basis": "declared",
    }
    assert "legacy:locked_dependencies" not in fields["demo"]
    # A lock version over a range it does not meet: explicit-pin.
    assert fields["idna"]["version"] == {
        **pins, "package": "idna", "asserter": "originator",
        "basis": "declared", "rule": "explicit-pin",
    }  # fmt: skip
    # An exact pin over the lock's version: parsed from the list, located
    # at the list's key as the main package's claim names it.
    assert fields["six"]["version"] == {
        "source": "pyproject.toml", "kind": "manifest",
        "location": "project.dependencies", "asserter": "originator",
        "method": "parsed", "basis": "declared", "rule": "explicit-pin",
    }  # fmt: skip
    # A package only the pin file lists: no key located, no rule.
    assert fields["urllib3"]["dependency"] == {
        **pins, "package": "urllib3", "asserter": "originator", "basis": "declared"
    }  # fmt: skip
    assert fields["urllib3"]["version"] == fields["urllib3"]["dependency"]
    for held in fields.values():
        assert not [k for k in held if "declared_constraint" in k]
    packages = _packages(sbom)
    assert "software_packageVersion" not in packages["notinstalledpkgxyz"]
    assert packages["notinstalledpkgxyz"]["software_packageUrl"] == (
        "pkg:pypi/notinstalledpkgxyz"
    )
    assert "version" not in fields["notinstalledpkgxyz"]


_UV = (
    'version = 1\nrevision = 1\nrequires-python = ">=3.10"\n'
    '[[package]]\nname = "demo"\nversion = "1.0"\nsource = { editable = "." }\n'
    'dependencies = [{ name = "idna" }, { name = "six" }]\n\n'
    '[[package]]\nname = "idna"\nversion = "3.10"\n'
    'source = { registry = "https://pypi.org/simple" }\n\n'
    '[[package]]\nname = "six"\nversion = "1.16.0"\n'
    'source = { git = "https://h.example/six#0a1b" }\n'
)


def test_an_unsupported_lock_entry_is_a_partial_outcome(
    tmp_path: Path,
) -> None:
    project = '[project]\nname = "demo"\nversion = "1.0"\ndependencies = ["idna"]\n'
    files = {"pyproject.toml": project.encode(), "uv.lock": _UV.encode()}
    sbom = _sbom(tmp_path / "p", files)
    assert _fields(sbom)["idna"]["version"] == {
        "source": "uv.lock", "kind": "lock-file", "location": "version",
        "package": "idna", "asserter": "originator", "basis": "declared",
    }  # fmt: skip
    assert _fields(sbom)["demo"]["source_outcome"] == [
        "Source: uv.lock | Kind: lock-file | Outcome: partial"
        " | Reason: entry-unsupported | Reason-Class: unable | Note: six"
    ]
    again = _sbom(tmp_path / "q", files)
    # Determinism: the ids differ by nothing but the run's path.
    assert _fields(again) == _fields(sbom)


def test_a_pin_the_lock_agrees_with_stands_over_a_range(tmp_path: Path) -> None:
    """``idna>=99`` (resolved by the pin file to 3.10, which it does not
    meet) and ``idna==3.10`` (agreeing with it) are one package: the pin
    stands over the range by the rule, and names the pin file (step 8 Q18)."""
    project = (
        '[project]\nname = "demo"\nversion = "1.0"\n'
        'dependencies = ["idna>=99", "idna==3.10"]\n'
    )
    files = {"pyproject.toml": project.encode(), "requirements.txt": b"idna==3.10\n"}
    sbom = _sbom(tmp_path / "p", files)
    version = _fields(sbom)["idna"]["version"]
    assert (version["method"], version["rule"]) == ("parsed", "explicit-pin")
    assert [found["source"] for found in version["agrees"]] == ["requirements.txt"]
    statements = [
        json.loads(e["statement"]) for e in sbom["@graph"] if "statement" in e
    ]
    assert [s["field"] for s in statements if s.get("kind") == "conflict"] == [
        "version"
    ]


def test_no_lock_and_an_empty_lock(tmp_path: Path) -> None:
    """No lock: no lock claim and no outcome; a lock that resolves to zero
    entries is a lock claim with no outcome."""
    bare = _fields(_sbom(tmp_path / "a", {"pyproject.toml": _PROJECT.encode()}))
    assert "locked_dependency" not in bare["demo"]
    assert bare["demo"]["source_outcome"] == []
    empty = _fields(
        _sbom(
            tmp_path / "b",
            {"pyproject.toml": _PROJECT.encode(), "requirements.txt": b""},
        )
    )
    assert empty["demo"]["locked_dependency"]["source"] == "requirements.txt"
    assert empty["demo"]["source_outcome"] == []
