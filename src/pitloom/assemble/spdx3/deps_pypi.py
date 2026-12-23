# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""PyPI JSON API lookups for dependency enrichment.

See also: :mod:`pitloom.assemble.spdx3.deps`, which calls into this module
for whatever installed metadata doesn't cover.
"""

from __future__ import annotations

from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from packaging.utils import canonicalize_name

from pitloom.core.internal_error import reraise_internal
from pitloom.core.locked_hash import HashCandidate
from pitloom.core.stand_in_values import UNKNOWN_VERSION
from pitloom.extract._core_metadata import classifier_provenance, license_cascade
from pitloom.extract._extract_utils import fetch_json
from pitloom.extract._license import warn_unless_expression
from pitloom.extract.dependency_authors import dependency_originator_pairs
from pitloom.extract.lock._hash_selection import select_sha256_hash
from pitloom.extract.remote.pypi_url import pypi_json_url

# Best-effort PyPI JSON API fetch timeout -- short enough that a blocked or
# slow network doesn't meaningfully stall a build; see _fetch_pypi_release_info.
_PYPI_TIMEOUT_SECONDS = 5.0

# A `license` field this long is almost certainly a project pasting its
# entire LICENSE file into PyPI's free-text `license` metadata (a known,
# common anti-pattern) rather than a short identifier/expression -- treated
# as absent rather than polluting the license/copyright fields with it.
_PYPI_LICENSE_FIELD_MAX_LEN = 200

# Cap on concurrent PyPI JSON API requests, so a project with hundreds of
# dependencies doesn't open hundreds of sockets at once.
_PYPI_MAX_CONCURRENT_FETCHES = 8


def _extract_pypi_originator(
    info: dict[str, Any], package: str
) -> list[tuple[str | None, str | None]]:
    """Return a list of ``(name, email)`` tuples for the dependency
    *package*'s originator from a PyPI JSON API ``info`` object, or an
    empty list. Same author-then-maintainer precedence and reading as
    :func:`~pitloom.assemble.spdx3.deps_originator._resolve_author_or_maintainer`
    (:func:`~pitloom.extract.dependency_authors.dependency_originator_pairs`)."""
    return dependency_originator_pairs(
        package,
        (("author", "author_email"), ("maintainer", "maintainer_email")),
        lambda key: _text(info.get(key)),
    )


def _text(value: Any) -> str | None:
    """A JSON field as text: ``None`` unless a string."""
    return value if isinstance(value, str) else None


def _extract_pypi_license(info: dict[str, Any], source: str) -> tuple[str | None, str]:
    """Return ``(licence, provenance)`` from a PyPI JSON API ``info`` object
    read from *source*; the licence is ``None`` when the record states none.
    Prefers PEP 639 ``license_expression`` (one that is no SPDX expression
    is text, with a ``WARNING:``), then the legacy free-text
    ``license`` field (skipped if implausibly long -- see
    :data:`_PYPI_LICENSE_FIELD_MAX_LEN`), then an OSI/other ``License ::``
    trove classifier, whose provenance says so (``Field: Classifier``).

    ``UNKNOWN``/``NOASSERTION`` (any case) is a placeholder, skipped while
    looking for a better value; when nothing better exists the first one seen
    is returned, so the record's "I do not know" is not lost. ``NONE`` is a
    statement and is returned as any other value.
    """
    # As recorded: the licence element builder normalises a text's ends.
    expression = _text(info.get("license_expression")) or None
    legacy = _text(info.get("license")) or None
    if legacy and len(legacy.strip()) > _PYPI_LICENSE_FIELD_MAX_LEN:
        legacy = None
    classifiers = info.get("classifiers")
    index, licence = license_cascade(
        [expression, legacy], classifiers if isinstance(classifiers, list) else []
    )
    if index == 0:
        warn_unless_expression(licence, "license_expression")
    return licence, classifier_provenance(source) if index == 2 else source


def _fetch_pypi_release_info(name: str, version: str | None) -> dict[str, Any] | None:
    """Best-effort fetch of PyPI JSON API release info for *name*, optionally
    pinned to *version* (the unversioned endpoint returns the latest
    release). Returns ``None`` on any failure -- no network, DNS blocked,
    timeout, non-200, or a malformed response -- so this is always a
    silent, non-blocking enrichment layer, never a hard requirement.

    Delegates the actual fetch to :func:`~pitloom.extract._extract_utils.
    fetch_json` (also used for Croissant metadata) rather than a second
    urlopen/json.loads implementation, so the scheme-restriction and
    HTTP-exception handling only need to be reviewed and gotten right once.
    The URL is :func:`~pitloom.extract.remote.pypi_url.pypi_json_url`'s, as
    the PyPI URL target's is: each segment quoted whole, a ``/`` too.
    """
    url = pypi_json_url(name, version or None)
    try:
        return fetch_json(
            url, timeout=_PYPI_TIMEOUT_SECONDS, use="for the PyPI release metadata"
        )
    except ValueError as exc:
        reraise_internal(exc)
        return None


def _extract_release_hash(release_info: dict[str, Any]) -> HashCandidate | None:
    """Return the SHA-256 digest, and the keys to it, of the release's wheel
    (preferred), else sdist, else any other artifact, from a PyPI JSON API
    response -- or ``None``.

    A release commonly ships several ``bdist_wheel`` entries (one per
    platform/ABI tag); picking one deterministically among artifacts of
    the same preference tier is
    :func:`~pitloom.extract.lock._hash_selection.select_sha256_hash`'s job --
    shared with every lock-file hash extractor so a package's selected
    hash follows the same tie-break rule regardless of source. The tiering
    itself is decided here via PyPI's own authoritative ``packagetype``
    field (``bdist_wheel`` > ``sdist`` > anything else), not the shared
    helper's filename-suffix heuristic (which lock files must fall back
    to, having no ``packagetype`` of their own) -- a wheel URL entry
    missing its ``filename`` would otherwise go undetected as a wheel.
    """
    wheel_candidates: list[HashCandidate] = []
    sdist_candidates: list[HashCandidate] = []
    other_candidates: list[HashCandidate] = []
    for place, url_entry in enumerate(release_info.get("urls") or []):
        if not isinstance(url_entry, dict):
            continue
        digests = url_entry.get("digests")
        if not isinstance(digests, dict):
            continue
        digest = digests.get("sha256")
        if not isinstance(digest, str):
            continue
        filename = url_entry.get("filename")
        candidate = HashCandidate(
            filename if isinstance(filename, str) else None,
            digest,
            ("urls", place, "digests", "sha256"),
        )
        packagetype = url_entry.get("packagetype")
        if packagetype == "bdist_wheel":
            wheel_candidates.append(candidate)
        elif packagetype == "sdist":
            sdist_candidates.append(candidate)
        else:
            other_candidates.append(candidate)
    return (
        select_sha256_hash(wheel_candidates)
        or select_sha256_hash(sdist_candidates)
        or select_sha256_hash(other_candidates)
    )


def _prefetch_pypi_release_infos(
    name_versions: Iterable[tuple[str, str]],
) -> dict[tuple[str, str | None], dict[str, Any] | None]:
    """Concurrently fetch PyPI JSON API release info for each distinct
    ``(canonicalize_name(name), version)`` pair, so N dependencies cost roughly
    one network round-trip's worth of wall time instead of N sequential ones (each
    with its own TCP+TLS handshake and up to a
    :data:`_PYPI_TIMEOUT_SECONDS` timeout on failure).

    ``version == "unknown"`` is normalised to ``None`` here, matching
    :func:`_fetch_pypi_release_info`'s own "no pin -> latest release"
    semantics -- so two dependencies that both have an unresolved version
    share a single fetch instead of one per occurrence.
    """
    canon_keys: set[tuple[str, str | None]] = {
        (str(canonicalize_name(name)), version if version != UNKNOWN_VERSION else None)
        for name, version in name_versions
    }
    if not canon_keys:
        return {}
    results: dict[tuple[str, str | None], dict[str, Any] | None] = {}
    with ThreadPoolExecutor(
        max_workers=min(_PYPI_MAX_CONCURRENT_FETCHES, len(canon_keys))
    ) as pool:
        futures = {
            pool.submit(_fetch_pypi_release_info, canon_name, norm_ver): (
                canon_name,
                norm_ver,
            )
            for canon_name, norm_ver in canon_keys
        }
        for future, k in futures.items():
            try:
                results[k] = future.result()
            # pylint: disable-next=broad-exception-caught
            except Exception as exc:
                reraise_internal(exc)
                results[k] = None
    return results
