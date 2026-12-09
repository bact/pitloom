# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The concurrent PyPI release-info prefetch, a live
PyPI JSON API sanity check, and supplier/originator/remote-authors
handling in ``pitloom.assemble.spdx3.deps``.

See also: test_deps_enrichment_names_versions.py,
test_deps_enrichment_originator_license.py,
test_deps_enrichment_pypi_fallback.py -- the siblings for the rest of
dependency enrichment.
"""

# pylint: disable=protected-access
# pylint: disable=missing-function-docstring

from __future__ import annotations

import io
import threading
from email.message import Message
from importlib.metadata import PackageNotFoundError
from typing import Any
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3 import deps_installed as deps_mod
from pitloom.assemble.spdx3 import deps_originator, deps_pypi
from pitloom.assemble.spdx3._dep_groups import project_dependencies
from pitloom.assemble.spdx3.deps import add_dependencies
from pitloom.assemble.spdx3.deps_pypi import (
    _extract_release_hash,
    _fetch_pypi_release_info,
    _prefetch_pypi_release_infos,
)
from pitloom.assemble.spdx3.document import _prefetch_combined_release_info
from pitloom.core.models import _clear_doc_counters, compute_doc_uuid, generate_spdx_id
from pitloom.core.project import ProjectMetadata
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id
from pitloom.extract._extract_utils import fetch_json
from tests._network import skip_on_network_error
from tests._network_retry import retry_on_transient_server_error

from .conftest import _make_ci


def _uninstalled(*_args: object, **_kwargs: object) -> None:
    raise PackageNotFoundError


# ---------------------------------------------------------------------------
# _prefetch_pypi_release_infos -- concurrency, dedup, offline integration
# ---------------------------------------------------------------------------


def test_prefetch_pypi_release_infos_runs_concurrently(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """add_dependencies fetches dependencies from PyPI concurrently: N
    dependencies cost roughly one round-trip, not N blocking ones (each up
    to _PYPI_TIMEOUT_SECONDS on failure)."""

    # All six fetches must be running at once to pass the barrier: no clock
    # decides, and a sequential prefetch breaks the barrier after its timeout.
    barrier = threading.Barrier(6, timeout=10)
    met: list[int] = []

    def _meeting_fetch(_name: str, _version: str | None) -> None:
        met.append(barrier.wait())

    monkeypatch.setattr(deps_pypi, "_fetch_pypi_release_info", _meeting_fetch)

    _prefetch_pypi_release_infos([(f"pkg{i}", "unknown") for i in range(6)])

    assert sorted(met) == list(range(6))


def test_prefetch_pypi_release_infos_dedupes_same_name_version(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    call_count = 0

    def _counting_fetch(_name: str, _version: str | None) -> dict[str, Any]:
        nonlocal call_count
        call_count += 1
        return {"info": {}}

    monkeypatch.setattr(deps_pypi, "_fetch_pypi_release_info", _counting_fetch)

    _prefetch_pypi_release_infos(
        [("samepkg", "1.0.0"), ("samepkg", "1.0.0"), ("samepkg", "1.0.0")]
    )
    assert call_count == 1


def test_prefetch_pypi_release_infos_dedupes_canonical_name_variants(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    call_count = 0
    requested_names: list[str] = []

    def _counting_fetch(name: str, _version: str | None) -> dict[str, Any]:
        nonlocal call_count
        call_count += 1
        requested_names.append(name)
        return {"info": {}}

    monkeypatch.setattr(deps_pypi, "_fetch_pypi_release_info", _counting_fetch)

    _prefetch_pypi_release_infos(
        [
            ("Flask", "1.0.0"),
            ("flask", "1.0.0"),
            ("pydantic-core", "2.0.0"),
            ("pydantic_core", "2.0.0"),
        ]
    )
    assert call_count == 2
    assert set(requested_names) == {"flask", "pydantic-core"}


def test_prefetch_pypi_release_infos_normalizes_unknown_to_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen_versions: list[str | None] = []

    def _record_fetch(_name: str, version: str | None) -> None:
        seen_versions.append(version)

    monkeypatch.setattr(deps_pypi, "_fetch_pypi_release_info", _record_fetch)

    _prefetch_pypi_release_infos([("pkg", "unknown")])
    assert seen_versions == [None]


def test_prefetch_pypi_release_infos_empty_input() -> None:
    assert not _prefetch_pypi_release_infos([])


def test_add_dependencies_uses_prefetch_cache_not_individual_fetches(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """add_dependencies must fetch each distinct dependency's PyPI data
    exactly once via the concurrent prefetch, not once per call inside
    the per-dependency enrichment loop."""
    monkeypatch.setattr(deps_mod, "get_package_version", _uninstalled)
    monkeypatch.setattr(deps_mod, "get_pkg_metadata", _uninstalled)

    call_count = 0

    def _counting_fetch(_name: str, _version: str | None) -> dict[str, Any]:
        nonlocal call_count
        call_count += 1
        return {"info": {"license_expression": "MIT"}}

    monkeypatch.setattr(deps_pypi, "_fetch_pypi_release_info", _counting_fetch)

    doc_uuid = compute_doc_uuid("prefetchtest", "1.0", [])
    _clear_doc_counters(doc_uuid)
    exporter = Spdx3JsonExporter()
    ci = _make_ci()
    main_pkg = spdx3.software_Package(
        spdxId=generate_spdx_id("Package", doc_name="prefetchtest", doc_uuid=doc_uuid),
        name="prefetchtest",
        creationInfo=ci,
    )
    exporter.add_package(main_pkg)

    add_dependencies(
        ["pkg-a==1.0", "pkg-b==1.0", "pkg-c==1.0"],
        "Source: pyproject.toml | Field: project.dependencies",
        require_spdx_id(main_pkg),
        ci,
        "prefetchtest",
        doc_uuid,
        exporter,
        offline=False,
    )

    assert call_count == 3


# ---------------------------------------------------------------------------
# Live PyPI JSON API sanity check -- real network, opts out of conftest's
# default block. "packaging" is a long-established, guaranteed-published
# PyPI project, chosen to keep this stable over time.
# ---------------------------------------------------------------------------


@pytest.mark.network
def test_fetch_pypi_release_info_live_network(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # _fetch_pypi_release_info returns None on any failure, hiding the cause.
    # Record what the real fetch_json raised so a network cause skips (with
    # the reason) and anything else fails.
    raised: list[BaseException] = []

    def _recording_fetch_json(*args: Any, **kwargs: Any) -> dict[str, Any]:
        try:
            return fetch_json(*args, **kwargs)
        except ValueError as exc:
            raised.append(exc)
            raise

    monkeypatch.setattr(
        "pitloom.assemble.spdx3.deps_pypi.fetch_json", _recording_fetch_json
    )

    def _fetch_or_raise_cause() -> dict[str, Any] | None:
        raised.clear()
        found = _fetch_pypi_release_info("packaging", None)
        if found is None and raised:
            raise raised[0]
        return found

    release_info: dict[str, Any] | None = None
    with skip_on_network_error():
        release_info = retry_on_transient_server_error(_fetch_or_raise_cause)
    assert release_info is not None
    assert release_info["info"]["name"].lower() == "packaging"
    digest = _extract_release_hash(release_info)
    assert digest is not None
    assert len(digest) == 64  # hex sha256


def test_apply_originator_creates_others_external_ref() -> None:
    doc_uuid = compute_doc_uuid("otherstest", "1.0", [])
    _clear_doc_counters(doc_uuid)
    exporter = Spdx3JsonExporter()
    ci = _make_ci()
    dep_package = spdx3.software_Package(
        spdxId=generate_spdx_id("Package", doc_name="otherstest", doc_uuid=doc_uuid),
        name="test",
        creationInfo=ci,
    )
    exporter.add_package(dep_package)

    originators: list[tuple[str | None, str | None]] = [
        ("Alice", None),
        ("Others (See OTHER_AUTHORS.md)", None),
    ]
    deps_originator._apply_originator(
        originators,
        dep_package,
        ci,
        "otherstest",
        doc_uuid,
        exporter,
        repo_url="https://github.com/foo/bar.git",
        offline=True,
    )

    agents = [
        o
        for o in exporter.object_set.objects
        if isinstance(o, (spdx3.Person, spdx3.Organization))
    ]
    assert len(agents) == 2

    others = next(
        (
            a
            for a in agents
            if a.name and "Others" in a.name and isinstance(a, spdx3.Organization)
        ),
        None,
    )
    assert others is not None
    assert len(others.externalRef) == 1
    ref = others.externalRef[0]
    assert isinstance(ref, spdx3.ExternalRef)
    assert ref.externalRefType == spdx3.ExternalRefType.documentation

    assert len(dep_package.software_attributionText) > 0
    assert (
        "Attribution: This package includes contributions from additional authors"
        in dep_package.software_attributionText[0]
    )
    assert ref.locator == ["https://github.com/foo/bar/blob/HEAD/OTHER_AUTHORS.md"]
    assert ref.comment == "Refers to OTHER_AUTHORS.md"


def test_resolve_remote_authors_file_offline_and_errors() -> None:
    """Test offline behaviour and network-failure fallback for remote authors
    files.

    ``ftp://`` as the *repo_url* scheme does not exercise the function's
    "disallowed scheme" ``ValueError`` branch: ``_resolve_remote_authors_file``
    only inspects ``netloc`` (which ``urlparse`` populates the same way
    regardless of scheme) and always builds an ``https://`` raw-content URL
    for recognised hosts, so a non-http(s) *repo_url* still reaches the real
    fetch path. This test therefore mocks the fetch instead of relying on a
    real network call.
    """
    # Test offline returns immediately without trying to fetch
    locator, ctype, content = deps_originator._resolve_remote_authors_file(
        "https://github.com/foo/pkg",
        "AUTHORS",
        offline=True,
        content_type_detector="auto",
    )
    assert locator == "https://github.com/foo/pkg/blob/HEAD/AUTHORS"
    assert ctype is None
    assert content is None

    # Test the URLError/OSError fallback path returns a locator-only result,
    # without making a real network call.
    with patch("urllib.request.urlopen", side_effect=URLError("simulated failure")):
        locator, ctype, content = deps_originator._resolve_remote_authors_file(
            "https://github.com/foo/pkg-offline-fallback",
            "AUTHORS",
            offline=False,
            content_type_detector="auto",
        )
    assert locator == "https://github.com/foo/pkg-offline-fallback/blob/HEAD/AUTHORS"
    assert ctype is None
    assert content is None

    # Test lru_cache behaviour (call twice, check it returns identical)
    # without hitting the network again on the second call.
    locator2, ctype2, content2 = deps_originator._resolve_remote_authors_file(
        "https://github.com/foo/pkg-offline-fallback",
        "AUTHORS",
        offline=False,
        content_type_detector="auto",
    )
    assert locator2 == locator
    assert ctype2 == ctype
    assert content2 == content


def test_resolve_remote_authors_file_closes_http_error() -> None:
    """A 404 on the authors file falls back to the locator and closes the
    ``HTTPError``, which otherwise warns at garbage collection on 3.14."""
    exc = HTTPError("https://example.com/x", 404, "Not Found", Message(), io.BytesIO())
    assert not exc.fp.closed
    deps_originator._resolve_remote_authors_file.cache_clear()
    with patch("urllib.request.urlopen", side_effect=exc):
        locator, _ctype, content = deps_originator._resolve_remote_authors_file(
            "https://github.com/foo/pkg-http-404",
            "AUTHORS",
            offline=False,
            content_type_detector="auto",
        )
    deps_originator._resolve_remote_authors_file.cache_clear()
    assert locator == "https://github.com/foo/pkg-http-404/blob/HEAD/AUTHORS"
    assert content is None
    assert exc.fp.closed


@patch("urllib.request.urlopen")
def test_resolve_remote_authors_file_success_and_branches(
    mock_urlopen: MagicMock,
) -> None:
    """Test successful URL fetch and other repository branches."""
    # Mock successful response
    mock_response = MagicMock()
    mock_response.read.return_value = b"Author1\nAuthor2"
    mock_urlopen.return_value.__enter__.return_value = mock_response

    # Test github.com with successful fetch
    locator, _ctype, content = deps_originator._resolve_remote_authors_file(
        "https://github.com/foo/pkg",
        "AUTHORS",
        offline=False,
        content_type_detector="auto",
    )
    assert locator == "https://github.com/foo/pkg/blob/HEAD/AUTHORS"
    assert content == "Author1\nAuthor2"

    # Test gitlab.com
    locator, _ctype, content = deps_originator._resolve_remote_authors_file(
        "https://gitlab.com/foo/pkg",
        "AUTHORS",
        offline=True,
        content_type_detector="auto",
    )
    assert locator == "https://gitlab.com/foo/pkg/-/blob/HEAD/AUTHORS"

    # Test unknown host
    locator, _ctype, content = deps_originator._resolve_remote_authors_file(
        "https://example.com/foo/pkg",
        "AUTHORS",
        offline=True,
        content_type_detector="auto",
    )
    assert locator == "https://example.com/foo/pkg"

    # Test short path
    locator, _ctype, content = deps_originator._resolve_remote_authors_file(
        "https://github.com/foo",
        "AUTHORS",
        offline=True,
        content_type_detector="auto",
    )
    assert locator == "https://github.com/foo"


def test_prefetch_pypi_release_infos_worker_exception(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """_prefetch_pypi_release_infos safely captures exceptions from worker threads."""

    def _fail_fetch(name: str, version: str | None) -> dict[str, Any] | None:
        raise RuntimeError("Worker thread error")

    monkeypatch.setattr(deps_pypi, "_fetch_pypi_release_info", _fail_fetch)
    results = _prefetch_pypi_release_infos([("requests", "2.31.0")])
    assert results == {("requests", "2.31.0"): None}


def test_prefetch_combined_release_info_with_transitive_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """_prefetch_combined_release_info fetches the versions the groups resolved,
    transitive-only dependencies included."""
    calls: list[tuple[str, str]] = []

    def _mock_prefetch(pairs: Any) -> dict[Any, Any]:
        calls.extend(pairs)
        return {}

    monkeypatch.setattr(
        "pitloom.assemble.spdx3._document_locked_deps._prefetch_pypi_release_infos",
        _mock_prefetch,
    )
    project = ProjectMetadata(name="main", dependencies=["requests>=2.0"])
    _prefetch_combined_release_info(
        project_dependencies(project, ["urllib3==2.0.0"], {"requests": "2.31.0"})
    )
    assert ("requests", "2.31.0") in calls
    assert ("urllib3", "2.0.0") in calls

    # Also test the unlocked branch
    calls.clear()
    project = ProjectMetadata(name="main", dependencies=["requests==2.31.0"])
    _prefetch_combined_release_info(
        project_dependencies(project, ["urllib3==2.0.0"], {})
    )
    assert ("requests", "2.31.0") in calls
    assert ("urllib3", "2.0.0") in calls
