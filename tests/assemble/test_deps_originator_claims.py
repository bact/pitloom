# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claim of a dependency's ``author`` entry: its facets through each
reader route (installed metadata, deployed package metadata, the PyPI JSON
API answer held in the prefetch cache), written in the claim form.

See also: test_deps_enrichment_originator_license.py (who the authors
are), tests/core/test_legacy_entry.py (the printer).
"""

# pylint: disable=protected-access

from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3 import deps_installed as deps_mod
from pitloom.assemble.spdx3 import deps_originator
from pitloom.assemble.spdx3.deps import _enrich_from_pypi
from pitloom.assemble.spdx3.deps_installed import _enrich_from_installed
from pitloom.assemble.spdx3.provenance import (
    DEPLOYED_PACKAGE_SOURCE,
    INSTALLED_DEPENDENCY_SOURCE,
)
from pitloom.core import claim as cm
from pitloom.core.field_origin import split_claim
from pitloom.core.internal_error import InternalError
from pitloom.core.legacy_entry import claim_entry
from pitloom.core.models import _clear_doc_counters, compute_doc_uuid, generate_spdx_id
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.extract.remote.pypi_url import PYPI_JSON_API

from .conftest import _FakeDistribution, _FakeMetadata, _FakePackagePath, _make_ci

_ONE = "Ada Lovelace <ada@example.com>"
_TWO = "Ada Lovelace <ada@example.com>, Bob Smith <bob@example.com>"
_Seen = list[tuple[cm.Claim, str]]


def _spy(monkeypatch: pytest.MonkeyPatch) -> _Seen:
    """Record each claim the originator writer prints, and its entry."""
    seen: _Seen = []

    def spy(claim: cm.Claim) -> str:
        entry = claim_entry(claim)
        seen.append((claim, entry))
        return entry

    monkeypatch.setattr(deps_originator, "claim_entry", spy)
    return seen


def _package() -> tuple[
    spdx3.software_Package, spdx3.CreationInfo, str, Spdx3JsonExporter
]:
    doc_uuid = compute_doc_uuid("claimtest", "1.0", [])
    _clear_doc_counters(doc_uuid)
    ci = _make_ci()
    package = spdx3.software_Package(
        spdxId=generate_spdx_id("Package", doc_name="claimtest", doc_uuid=doc_uuid),
        name="tomli",
        creationInfo=ci,
    )
    package.software_packageVersion = "2.4.1"
    exporter = Spdx3JsonExporter()
    exporter.add_package(package)
    return package, ci, doc_uuid, exporter


def _check(seen: _Seen, label: str, kind: cm.SourceKind, split: bool) -> None:
    """One claim: *label* of *kind* states the authors of ``tomli``."""
    (claim, entry), *rest = seen
    assert not rest
    assert claim.field == "author"
    assert claim.source == cm.SourceRef(label=label, kind=kind)
    assert (claim.package, claim.asserter, claim.basis) == (
        "tomli",
        cm.ORIGINATOR,
        cm.DECLARED,
    )
    facets = (cm.effective_method(claim.asserter, claim.method), claim.technique)
    assert facets == ((cm.PARSED, "list-split") if split else (cm.READ, None))
    how = " | Method: parsed | Technique: list-split" if split else ""
    assert entry == (
        f"Source: {label} | Kind: {kind} | Package: tomli | Asserter: originator"
        f"{how} | Basis: declared"
    )


@pytest.mark.parametrize("authors", [_ONE, _TWO], ids=["one", "split"])
@pytest.mark.parametrize(
    "label", [INSTALLED_DEPENDENCY_SOURCE, DEPLOYED_PACKAGE_SOURCE]
)
def test_installed_route_claim(
    monkeypatch: pytest.MonkeyPatch, label: str, authors: str
) -> None:
    monkeypatch.setattr(
        deps_mod,
        "get_pkg_metadata",
        lambda _name: _FakeMetadata({"Author-email": authors}),
    )
    seen = _spy(monkeypatch)
    package, ci, doc_uuid, exporter = _package()
    _enrich_from_installed(
        "tomli", package, ci, "claimtest", doc_uuid, exporter,
        offline=True, installed_source=label,
    )  # fmt: skip
    _check(seen, label, cm.KIND_ENVIRONMENT, authors == _TWO)


@pytest.mark.parametrize("authors", [_ONE, _TWO], ids=["one", "split"])
def test_pypi_route_claim(monkeypatch: pytest.MonkeyPatch, authors: str) -> None:
    """The PyPI answer comes from the prefetch cache: no network."""
    seen = _spy(monkeypatch)
    package, ci, doc_uuid, exporter = _package()
    cache: dict[tuple[str, str | None], dict[str, Any] | None] = {
        ("tomli", "2.4.1"): {"info": {"author_email": authors}}
    }
    _enrich_from_pypi(
        "tomli", "2.4.1", package, ci, "claimtest", doc_uuid, exporter,
        already_filled={"license", "hash"}, release_info_cache=cache, offline=True,
    )  # fmt: skip
    _check(seen, PYPI_JSON_API, cm.KIND_REGISTRY, authors == _TWO)


@pytest.mark.parametrize("name", ["tomli", "a | Method: x", "a\nb"])
@pytest.mark.parametrize("count", [1, 2])
@pytest.mark.parametrize(
    "label", [INSTALLED_DEPENDENCY_SOURCE, DEPLOYED_PACKAGE_SOURCE, PYPI_JSON_API]
)
def test_entry_is_the_claim_form(label: str, count: int, name: str) -> None:
    """The ``author`` entry is the claim, split for several authors; a
    hostile name adds no segment and no line."""
    claim = deps_originator.dependency_author_claim(label, name)
    if count > 1:
        claim = split_claim(claim)
    package = MagicMock(spec=spdx3.software_Package)
    package.software_attributionText = None
    written = deps_originator.dependency_author_claim(label, name)
    with patch.object(deps_originator, "emit_provenance", autospec=True) as emit:
        deps_originator._emit_originator_provenance(
            package, count, written, (),
            MagicMock(), "doc", "uuid", MagicMock(), None, None,
        )  # fmt: skip
    entry = emit.call_args.kwargs["provenance"]["author"]
    assert entry == claim_entry(claim)
    assert "\n" not in entry
    parsed = cm.parse_claim_string(entry, field="author")
    assert not parsed.problems
    # A pipe in a value is escaped, never a segment, and read back as given.
    assert "| Method: x" not in entry
    assert parsed.claim == claim


def test_no_claim_writes_no_entry() -> None:
    with patch.object(deps_originator, "emit_provenance", autospec=True) as emit:
        deps_originator._emit_originator_provenance(
            MagicMock(), 1, None, (),
            MagicMock(), "doc", "uuid", MagicMock(), None, None,
        )  # fmt: skip
    emit.assert_not_called()


def test_an_unknown_source_is_an_internal_error() -> None:
    with pytest.raises(InternalError, match="authors"):
        deps_originator.dependency_author_claim("lock file", "tomli")


def test_a_dependencys_copyright_has_a_claim_for_each_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The files a notice is from, not the one that repeats one."""
    names = [f"mypkg-1.0.dist-info/licenses/{name}" for name in ("A", "B", "C")]
    texts = ["Copyright 2020 A\n", "Copyright 2020 A\n", "Copyright 2021 C\n"]
    pairs = zip(names, texts, strict=True)
    dist = _FakeDistribution(
        tmp_path, [_FakePackagePath(tmp_path, name, text) for name, text in pairs]
    )
    monkeypatch.setattr(deps_originator, "get_pkg_distribution", lambda name: dist)
    meta = _FakeMetadata({}, license_files=["A", "B", "C"])
    found = deps_originator._find_license_copyright("mypkg", meta)
    assert found is not None
    assert found[1].splitlines() == [
        f"Source: {name} | Kind: package-file | Package: mypkg"
        " | Asserter: originator | Method: parsed | Technique: copyright-lines"
        " | Basis: declared"
        for name in (names[0], names[2])
    ]
    # The package takes the claims where its entries are collected, and the
    # text with or without them.
    monkeypatch.setattr(deps_mod, "get_pkg_metadata", lambda _name: meta)
    entries: dict[str, str] = {}
    for given in (entries, None):
        package, ci, doc_uuid, exporter = _package()
        _enrich_from_installed(
            "mypkg", package, ci, "claimtest", doc_uuid, exporter,
            offline=True, entries=given,
        )  # fmt: skip
        assert package.software_copyrightText == found[0]
    assert entries["copyright_text"] == found[1]
