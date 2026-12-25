# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``verified_using`` claim of a package's hash: from the lock (H1),
from PyPI (H2), of a bundled library's bytes (H3) and the Merkle root of the
main package (H4), ruled 2026-12-09; a hash not written has no claim.

See also: tests/extract/lock/test_hash_location.py (where in a lock).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_project_sbom, generate_wheel_sbom
from pitloom.assemble.spdx3 import deps_pypi
from pitloom.assemble.spdx3._dep_hashes import locked_hash_entry
from pitloom.assemble.spdx3.deps_phantom import bundled_library_entries
from pitloom.core import claim as cm
from pitloom.core.locked_hash import LockedHash
from pitloom.core.phantom_dependency import PhantomDependency
from pitloom.core.provenance import ProvenanceConfig
from tests._assembling import build_deployed
from tests._author_routes import CREATED
from tests._lfs import lfs_pointer_bytes, write_project
from tests._spdx3_validate import assert_spdx3_valid
from tests._wheel_fixtures import make_wheel
from tests.id_registry.package_ids_base import make_doc
from tests.provenance_helpers import statement_entries

pytestmark = pytest.mark.platform

_LOCKED = "a" * 64
_INDEXED = "b" * 64
_ROOT = {
    "asserter": "sbom-tool",
    "method": "derived",
    "technique": "merkle-root",
    "basis": "measured",
}
_LOCK = f"""\
version = 1
requires-python = ">=3.10"

[[package]]
name = "demo"
version = "1.0"
source = {{ editable = "." }}
dependencies = [{{ name = "zz-one" }}]

[[package]]
name = "zz-one"
version = "1.16.0"
source = {{ registry = "https://pypi.org/simple" }}
dependencies = [{{ name = "zz-two" }}]
sdist = {{ url = "https://h/zz_one-1.16.0.tar.gz", hash = "sha256:{"c" * 64}" }}
wheels = [
    {{ url = "https://h/zz_one-1.16.0-py3-none-any.whl", hash = "sha256:{_LOCKED}" }},
]

[[package]]
name = "zz-two"
version = "2.0"
source = {{ registry = "https://pypi.org/simple" }}
wheels = [
    {{ url = "https://h/zz_two-2.0-py3-none-any.whl", hash = "sha256:{_LOCKED}" }},
]
"""
_RELEASE = {
    "info": {"name": "zz-one"},
    "urls": [
        None,
        {"packagetype": "sdist", "filename": "a", "digests": {"sha256": "c" * 64}},
        {"packagetype": "bdist_wheel", "digests": {"sha256": _INDEXED}},
    ],
}


_INDEX_CLAIM = {
    "source": "PyPI JSON API",
    "kind": "registry",
    "location": "#/urls/2/digests/sha256",
    "package": "zz-one",
    "asserter": "other-party",
    "basis": "detected",
}


def _project(root: Path, requirement: str, *, lock: bool) -> Path:
    write_project(root, {"demo/__init__.py": b"x = 1\n"})
    (root / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1.0"\n'
        f'dependencies = ["{requirement}"]\n'
        '[build-system]\nrequires = ["hatchling"]\n'
        'build-backend = "hatchling.build"\n',
        encoding="utf-8",
    )
    if lock:
        (root / "uv.lock").write_text(_LOCK, encoding="utf-8")
    return root


def _hashes(sbom: str) -> dict[str, tuple[list[str], Any]]:
    """Each package's hash values and the record of its claim, by name; of a
    wheel's package, that of its root, before that of the archive."""
    graph = json.loads(sbom)["@graph"]
    claims = {
        e["subject"]: statement_entries(json.loads(e["statement"])).get(
            "verified_using"
        )
        for e in reversed(graph)
        if e["type"] == "Annotation"
        and json.loads(e["statement"]).get("kind") == "fields"
    }
    return {
        e["name"]: (
            [h["hashValue"] for h in e.get("verifiedUsing", [])],
            claims.get(e["spdxId"]),
        )
        for e in graph
        if e["type"] == "software_Package"
    }


def _sbom(root: Path, **kwargs: Any) -> str:
    config = ProvenanceConfig(format="annotation")
    return generate_project_sbom(
        root, creation_metadata=CREATED, provenance=config, **kwargs
    )


def _lock_claim(package: str, location: str) -> dict[str, str]:
    return {
        "source": "uv.lock",
        "kind": "lock-file",
        "location": location,
        "package": package,
        "asserter": "other-party",
        "basis": "declared",
    }


def test_a_locks_hash_names_the_entry_used(tmp_path: Path) -> None:
    """A direct and a transitive package, offline; the wheel's digest, not
    the source archive's. The document is valid and the same twice."""
    root = _project(tmp_path / "p", "zz-one>=1", lock=True)
    sbom = _sbom(root, offline=True)
    found = _hashes(sbom)
    where = "package[1].wheels[0].hash"
    assert found["zz-one"] == ([_LOCKED], _lock_claim("zz-one", where))
    where = "package[2].wheels[0].hash"
    assert found["zz-two"] == ([_LOCKED], _lock_claim("zz-two", where))
    values, claim = found["demo"]
    assert len(values) == 1 and claim == _ROOT
    assert _sbom(root, offline=True) == sbom
    out = tmp_path / "sbom.spdx3.json"
    out.write_text(sbom, encoding="utf-8")
    assert_spdx3_valid(out)


def test_a_hash_of_another_version_leaves_no_claim(tmp_path: Path) -> None:
    """The declared pin stands over the lock: neither hash nor claim."""
    root = _project(tmp_path / "p", "zz-one==1.10", lock=True)
    assert _hashes(_sbom(root, offline=True))["zz-one"] == ([], None)


@pytest.mark.parametrize("lock", [False, True], ids=["index", "lock-first"])
def test_the_index_is_read_only_without_a_locks_hash(
    tmp_path: Path, lock: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        deps_pypi, "_fetch_pypi_release_info", lambda _name, _version: _RELEASE
    )
    root = _project(tmp_path / "p", "zz-one==1.16.0", lock=lock)
    values, claim = _hashes(_sbom(root, offline=False))["zz-one"]
    if lock:
        assert values == [_LOCKED]
        assert claim == _lock_claim("zz-one", "package[1].wheels[0].hash")
        return
    assert values == [_INDEXED]
    assert claim == _INDEX_CLAIM


def test_an_installed_packages_hash_names_the_index(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``loom env`` takes the hash from PyPI only, claimed as elsewhere."""
    monkeypatch.setattr(
        deps_pypi, "_fetch_pypi_release_info", lambda _name, _version: _RELEASE
    )
    package = {"key": "zz-one", "package_name": "zz-one", "installed_version": "1"}
    config = ProvenanceConfig(format="annotation")
    found = build_deployed(
        make_doc(name="env"), [{"package": package}], provenance=config
    )
    assert _hashes(found.to_json())["zz-one"] == ([_INDEXED], _INDEX_CLAIM)


def test_a_lock_entry_with_no_claim_gives_none() -> None:
    """A library caller's lock entry of today's form names no typed source."""
    entry = "Source: uv.lock | Method: resolved_lockfile"
    assert locked_hash_entry(entry, "x", LockedHash(_LOCKED)) is None


@pytest.mark.parametrize(
    ("digest", "stated", "claim"),
    [
        (None, False, None),
        (
            _LOCKED,
            False,
            "Kind: artifact-content | Asserter: sbom-tool | Method: derived"
            " | Technique: content-hash | Basis: measured",
        ),
        (
            _LOCKED,
            True,
            "Kind: pointer | Location: oid | Asserter: originator"
            " | Technique: pointer-oid | Basis: declared",
        ),
    ],
    ids=["not-hashed", "measured", "pointer"],
)
def test_a_bundled_librarys_hash(
    digest: str | None, stated: bool, claim: str | None
) -> None:
    path = "pkg/libbar.so"
    entries = bundled_library_entries(
        PhantomDependency("libbar", path, digest, digest_stated=stated)
    )
    expected = None if claim is None else f"Source: {path} | {claim}"
    assert entries.get("verified_using") == expected
    if expected is not None:
        assert not cm.parse_claim_string(expected, field="verified_using").problems


def test_a_wheels_library_and_root(tmp_path: Path) -> None:
    wheel = make_wheel(tmp_path, extra={"demo.libs/libfoo-1a.so": b"\x7fELF"})
    found = _hashes(
        generate_wheel_sbom(
            wheel,
            creation_metadata=CREATED,
            offline=True,
            provenance=ProvenanceConfig(format="annotation"),
        )
    )
    values, claim = found["libfoo-1a"]
    assert len(values) == 2
    assert (claim["source"], claim["technique"]) == (
        "demo.libs/libfoo-1a.so",
        "content-hash",
    )
    assert len(found["demo"][0]) == 2  # the root and the archive's
    assert found["demo"][1] == _ROOT


def test_no_root_over_a_digest_a_pointer_states(tmp_path: Path) -> None:
    """One Git LFS pointer among the files: the main package has no hash and
    no claim of one. The document's id is that of the tree after ``git lfs
    pull``: the root still names it."""
    content = b"real content"
    pulled = _project(tmp_path / "pulled", "zz-one", lock=False)
    pointed = _project(tmp_path / "pointed", "zz-one", lock=False)
    (pulled / "demo/data.bin").write_bytes(content)
    (pointed / "demo/data.bin").write_bytes(lfs_pointer_bytes(content))
    after, before = (_sbom(root, offline=True) for root in (pulled, pointed))
    assert _hashes(after)["demo"][1] == _ROOT
    assert _hashes(before)["demo"] == ([], None)
    ids = [
        {e["spdxId"] for e in json.loads(s)["@graph"] if e["type"] == "SpdxDocument"}
        for s in (after, before)
    ]
    assert ids[0] == ids[1]
