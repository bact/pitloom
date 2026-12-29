# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence file whose text Pitloom matches to an id is the element's own
statement on every surface (owner, 2026-12-21): asserter ``originator``,
basis ``declared``, whatever kind the file is (a project's file, a file of
a model's hosting repository, a file beside a local model), never from a
linked document. ``loom project`` writes the project's ``LICENSE`` so;
``loom model`` and ``loom enrich`` read no licence file beside a local
model, so neither writes a licence of another asserter from it.

See also: ``tests/core/claim/test_defaults.py`` (the rule, case by case),
``tests/assemble/test_licence_writer_claims.py`` (the writers' claims).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from pitloom import __main__
from pitloom.core import claim as cm
from pitloom.core.claim import kind_names
from pitloom.extract._license_entries import LicenceOrigin, matched_claim
from tests._root_licence import main_package
from tests.provenance_helpers import licence_claims

# A licence text is read from a file.
pytestmark = pytest.mark.platform

_FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"
_MIT = (_FIXTURES / "license-texts" / "attrs-26.1.0-LICENSE").read_bytes()
_MODEL = (
    _FIXTURES / "aimodels" / "safetensors" / "whisper-tiny-random.safetensors"
).read_bytes()

#: The kind of each place a surface may read a model's licence file from.
_KINDS: dict[str, cm.SourceKind] = {
    "project": cm.KIND_PACKAGE_FILE,
    "hub-repository": cm.KIND_REPOSITORY,
    "beside-model": kind_names.KIND_COMPANION_FILE,
}


@pytest.mark.parametrize("kind", sorted(_KINDS.values()))
def test_a_matched_licence_file_is_the_originators_on_every_kind(
    kind: cm.SourceKind,
) -> None:
    asserter = cm.default_asserter(kind, cm.MATCHED, own_licence_text=True)
    assert asserter == cm.ORIGINATOR
    assert cm.default_basis(asserter, cm.MATCHED) == cm.DECLARED
    claim = cm.Claim(
        field=cm.LICENSE_FIELD,
        source=cm.SourceRef(label="LICENSE", kind=kind),
        asserter=asserter,
        method=cm.MATCHED,
        technique=cm.TECHNIQUE_LICENSE_TEXT,
        tool="licenseid 0.10.2",
        basis=cm.DECLARED,
        value="MIT",
    )
    assert not cm.claim_problems(claim)


def _run(monkeypatch: pytest.MonkeyPatch, *argv: str) -> str:
    monkeypatch.setattr(sys, "argv", ["loom", *argv])
    assert __main__.main() == 0
    return Path(argv[-1]).read_text(encoding="utf-8")


def _licence_entries(sbom: str) -> list[str]:
    """Every provenance entry of the ``license`` field, in the comment
    lines and the ``fields`` statements, of 0.25.2's form."""
    found: list[str] = []
    for node in json.loads(sbom)["@graph"]:
        for line in str(node.get("comment", "")).splitlines():
            found += [
                p
                for p in line.split("; ")
                if "license: " in p and " | Basis: " not in p
            ]
        statement = node.get("statement")
        if node.get("type") == "Annotation" and statement:
            try:
                fields = json.loads(statement)
            except ValueError:
                continue
            if isinstance(fields, dict) and "license" in (fields.get("legacy") or {}):
                found.append(json.dumps(fields["legacy"]["license"], sort_keys=True))
    return found


def test_loom_project_writes_its_licence_file_as_the_originators(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    project = tmp_path / "proj"
    (project / "src" / "projpkg").mkdir(parents=True)
    (project / "src" / "projpkg" / "__init__.py").write_bytes(b"")
    (project / "pyproject.toml").write_bytes(
        b'[build-system]\nrequires = ["hatchling"]\n'
        b'build-backend = "hatchling.build"\n'
        b'[project]\nname = "projpkg"\nversion = "1.0"\n'
    )
    (project / "LICENSE").write_bytes(_MIT)
    sbom = _run(
        monkeypatch, "project", str(project), "--offline", "-o", str(tmp_path / "p")
    )
    assert not _licence_entries(sbom)  # of 0.25.2's form
    graph = json.loads(sbom)["@graph"]
    declared = licence_claims(graph, main_package(graph))[0]
    assert (declared["asserter"], declared["method"]) == ("originator", "matched")
    # the entry's claim: the element's own text, matched
    ref = cm.SourceRef(label="LICENSE", kind=cm.KIND_PACKAGE_FILE)
    claim = matched_claim(LicenceOrigin(ref))
    assert (claim.asserter, claim.basis) == (cm.ORIGINATOR, cm.DECLARED)


@pytest.mark.parametrize(
    "command",
    [("model", "{dir}"), ("model", "{file}"), ("enrich", "{file}")],
    ids=["model-folder", "model-file", "enrich"],
)
def test_a_licence_file_beside_a_local_model_gives_no_other_asserter(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, command: tuple[str, str]
) -> None:
    folder = tmp_path / "m"
    folder.mkdir()
    (folder / "model.safetensors").write_bytes(_MODEL)
    (folder / "LICENSE").write_bytes(_MIT)
    name, target = command
    target = target.format(dir=folder, file=folder / "model.safetensors")
    sbom = _run(monkeypatch, name, target, "-o", str(tmp_path / "out"))
    assert "LICENSE" not in sbom  # the file was there and is not read
    assert not _licence_entries(sbom)
