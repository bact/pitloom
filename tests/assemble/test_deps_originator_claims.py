# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The typed claim behind a dependency's ``originatedBy`` entry: its facets
through each reader route (installed metadata, deployed package metadata,
the PyPI JSON API answer held in the prefetch cache), and today's string
printed from it.

See also: test_deps_enrichment_originator_license.py (who the authors
are), tests/core/test_legacy_entry.py (the printer).
"""

# pylint: disable=protected-access

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3 import deps_installed as deps_mod
from pitloom.assemble.spdx3 import deps_originator
from pitloom.assemble.spdx3.deps import _enrich_from_pypi
from pitloom.assemble.spdx3.deps_installed import (
    _enrich_from_installed,
    package_provenance_source,
)
from pitloom.assemble.spdx3.provenance import (
    DEPLOYED_PACKAGE_SOURCE,
    INSTALLED_DEPENDENCY_SOURCE,
)
from pitloom.core import claim as cm
from pitloom.core.internal_error import InternalError
from pitloom.core.legacy_entry import LegacyForm, legacy_claim_entry
from pitloom.core.models import _clear_doc_counters, compute_doc_uuid, generate_spdx_id
from pitloom.core.provenance import provenance_segment
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.extract.remote.pypi_url import PYPI_JSON_API

from .conftest import _FakeMetadata, _make_ci

_ONE = "Ada Lovelace <ada@example.com>"
_TWO = "Ada Lovelace <ada@example.com>, Bob Smith <bob@example.com>"
_SPLIT = " | Method: parsed_author_list"

_Seen = list[tuple[cm.Claim, LegacyForm, str]]


def _spy(monkeypatch: pytest.MonkeyPatch) -> _Seen:
    """Record each claim the originator writer prints, and its entry."""
    seen: _Seen = []

    def spy(claim: cm.Claim, form: LegacyForm) -> str:
        entry = legacy_claim_entry(claim, form)
        seen.append((claim, form, entry))
        return entry

    monkeypatch.setattr(deps_originator, "legacy_claim_entry", spy)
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
    (claim, form, entry), *rest = seen
    assert not rest
    assert claim.field == "originatedBy"
    assert claim.source == cm.SourceRef(label=label, kind=kind)
    assert (claim.package, claim.asserter, claim.basis) == (
        "tomli",
        cm.ORIGINATOR,
        cm.DECLARED,
    )
    facets = (cm.effective_method(claim.asserter, claim.method), claim.technique)
    assert facets == ((cm.PARSED, "list-split") if split else (cm.READ, None))
    assert form.method == ("parsed_author_list" if split else None)
    tail = _SPLIT if split else ""
    assert entry == f"Source: {label} | Package: tomli{tail}"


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
def test_entry_is_todays_string(label: str, count: int, name: str) -> None:
    """The entry equals the string composed as before the claim: the
    ``Source | Package`` text of :func:`package_provenance_source`, then
    ``Method: parsed_author_list`` for several authors; a hostile name
    adds no segment."""
    old = package_provenance_source(label, name)
    if count > 1:
        old = provenance_segment(old, "Method", "parsed_author_list")
    package = MagicMock(spec=spdx3.software_Package)
    package.software_attributionText = None
    claim = deps_originator.dependency_author_claim(label, name)
    with patch.object(deps_originator, "emit_provenance", autospec=True) as emit:
        deps_originator._emit_originator_provenance(
            package, count, claim, None,
            MagicMock(), "doc", "uuid", MagicMock(), None, None,
        )  # fmt: skip
    assert emit.call_args.kwargs["provenance"] == {"originatedBy": old}


def test_no_claim_writes_no_entry() -> None:
    with patch.object(deps_originator, "emit_provenance", autospec=True) as emit:
        deps_originator._emit_originator_provenance(
            MagicMock(), 1, None, None,
            MagicMock(), "doc", "uuid", MagicMock(), None, None,
        )  # fmt: skip
    emit.assert_not_called()


def test_an_unknown_source_is_an_internal_error() -> None:
    with pytest.raises(InternalError, match="authors"):
        deps_originator.dependency_author_claim("lock file", "tomli")
