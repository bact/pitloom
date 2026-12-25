# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The hash of the archive a main package was read from
(:mod:`pitloom.assemble.spdx3._archive_hash`), and what a merge does with it.

See also: tests/assemble/test_generate_pypi_provenance.py (through a
download), tests/assemble/test_provenance_acquisition_claims.py (the entry
with the index's claim).
"""

from __future__ import annotations

import hashlib
import io
import json
import sys
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from pitloom.__main__ import main
from pitloom.assemble import (
    generate_project_sbom,
    generate_pypi_sbom,
)
from pitloom.assemble.spdx3._archive_hash import archive_hash_entry
from pitloom.core.hash_comments import ARCHIVE_HASH_COMMENT
from tests._fake_pypi_server import Dist, FakePypi
from tests._spdx3_validate import assert_spdx3_valid
from tests.assemble._pypi_dists import (
    CREATION,
    NAME,
    SDIST_NAME,
    URL,
    VERSION,
    WHEEL_NAME,
    fake_pypi,
    graph,
    publish_demo,
    sdist_bytes,
    wheel_bytes,
)


@pytest.fixture(name="fake")
def _fake(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[FakePypi]:
    for fake, _temp in fake_pypi(monkeypatch, tmp_path):
        publish_demo(fake)
        yield fake


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _merged(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, *sboms: str
) -> list[dict[str, Any]]:
    """The graph of the merge of *sboms*, in order; schema and SHACL valid."""
    folder = tmp_path / "fragments"
    folder.mkdir()
    for index, sbom in enumerate(sboms):
        (folder / f"{index}.json").write_text(sbom, encoding="utf-8")
    out = tmp_path / "merged.spdx3.json"
    monkeypatch.setattr(sys, "argv", ["loom", "merge", str(folder), "-o", str(out)])
    assert main() == 0
    assert_spdx3_valid(out)
    return graph(out.read_text(encoding="utf-8"))


def _demo_packages(elements: list[dict[str, Any]]) -> list[list[str]]:
    """The hash values of each ``demo`` package of *elements*."""
    return [
        [digest["hashValue"] for digest in one.get("verifiedUsing", [])]
        for one in elements
        if one.get("type") == "software_Package" and one["name"] == NAME
    ]


def test_a_file_no_index_vouches_for_has_one_claim() -> None:
    entry = archive_hash_entry("demo.whl", "a" * 64)
    assert entry == (
        "Source: demo.whl | Kind: artifact-content | Asserter: sbom-tool"
        " | Method: derived | Technique: content-hash | Basis: measured"
        f" | Value: sha256:{'a' * 64} | Note: {ARCHIVE_HASH_COMMENT}"
    )


@pytest.mark.loopback
@pytest.mark.parametrize("reverse", [False, True], ids=["project-first", "sdist-first"])
def test_an_sdist_is_the_dependency_locked_by_its_hash(
    monkeypatch: pytest.MonkeyPatch, fake: FakePypi, tmp_path: Path, reverse: bool
) -> None:
    """The SBOM of a project whose lock names an sdist by its SHA-256, merged
    with that sdist's own SBOM: one ``demo``, which the project depends on. Its
    hash is there twice, as the lock's has no comment."""
    del fake
    digest = _sha256(sdist_bytes())
    project = tmp_path / "app"
    project.mkdir()
    (project / "pyproject.toml").write_text(
        f'[project]\nname = "app"\nversion = "1"\ndependencies = ["{NAME}"]\n',
        encoding="utf-8",
    )
    (project / "uv.lock").write_text(
        "version = 1\n\n[[package]]\n"
        f'name = "app"\nversion = "1"\nsource = {{ virtual = "." }}\n'
        f'dependencies = [{{ name = "{NAME}" }}]\n\n[[package]]\n'
        f'name = "{NAME}"\nversion = "{VERSION}"\n'
        'source = { registry = "https://pypi.org/simple" }\n'
        f'sdist = {{ url = "https://e.org/{SDIST_NAME}", '
        f'hash = "sha256:{digest}" }}\n',
        encoding="utf-8",
    )
    app = generate_project_sbom(project, creation_metadata=CREATION, offline=True)
    sdist = generate_pypi_sbom(URL, kind="sdist", creation_metadata=CREATION)
    docs = [app, sdist]
    merged = _merged(monkeypatch, tmp_path, *(reversed(docs) if reverse else docs))
    ((*values,),) = _demo_packages(merged)
    assert values == [digest, digest]
    (package,) = (e for e in merged if e.get("name") == NAME)
    (depends,) = (e for e in merged if e.get("relationshipType") == "dependsOn")
    assert depends["to"] == [package["spdxId"]]


def _repacked(wheel: bytes) -> bytes:
    """*wheel* with the same members under another date."""
    buffer = io.BytesIO()
    with (
        zipfile.ZipFile(io.BytesIO(wheel)) as old,
        zipfile.ZipFile(buffer, "w") as new,
    ):
        for member in old.infolist():
            info = zipfile.ZipInfo(member.filename, (1999, 1, 1, 0, 0, 0))
            new.writestr(info, old.read(member))
    return buffer.getvalue()


@pytest.mark.loopback
def test_two_wheels_of_one_payload_keep_both_hashes(
    monkeypatch: pytest.MonkeyPatch, fake: FakePypi, tmp_path: Path
) -> None:
    """Two builds of the same files share the document and the package id:
    their merge holds the one Merkle root, then each file's hash, each with
    the claims that name it."""
    first, second = wheel_bytes(), _repacked(wheel_bytes())
    assert first != second
    sboms = []
    for data in (first, second):
        publish_demo(fake, {VERSION: [Dist(WHEEL_NAME, data)]})
        sboms.append(generate_pypi_sbom(URL, creation_metadata=CREATION))
    merged = _merged(monkeypatch, tmp_path, *sboms)
    ((root, *archives),) = _demo_packages(merged)
    assert archives == [_sha256(first), _sha256(second)]
    assert root not in archives
    statements = [
        json.loads(e["statement"]) for e in merged if e.get("type") == "Annotation"
    ]
    claims = [
        claim
        for one in statements
        for entry in [one.get("field", {}).get("verified_using", [])]
        for claim in (entry if isinstance(entry, list) else [entry])
    ]
    named = {one["value"] for one in claims if "value" in one}
    assert named == {f"sha256:{digest}" for digest in archives}
    assert sum(one.get("technique") == "merkle-root" for one in claims) == 1
