# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for ``uv.lock`` SHA-256 digest extraction
(:mod:`pitloom.extract.lock.uv_hash`).
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

from packaging.utils import canonicalize_name

from pitloom.extract.lock.uv import extract_uv_lock_dependencies
from pitloom.extract.lock.uv_hash import (
    _artifact_hash_candidates,
    extract_uv_lock_hashes,
)

REAL_WORLD_LOCKS = (
    Path(__file__).parent.parent.parent / "fixtures" / "real-world-locks" / "uv"
)


def _artifacts(pkg: dict[str, Any]) -> list[tuple[str | None, str]]:
    """The file and digest of each candidate of *pkg*."""
    found = _artifact_hash_candidates(pkg, ("package", 0))
    return [(one.file, one.digest) for one in found]


def _write_lock(tmp_dir: Path, body: str) -> None:
    (tmp_dir / "uv.lock").write_text(f"version = 1\n{body}", encoding="utf-8")


#: jinja2's wheel hash from tests/fixtures/real-world-locks/uv/flask-3.1.3/uv.lock --
#: its sdist hash differs, so this also confirms wheel-over-sdist preference.
_JINJA2_WHEEL_HASH = "85ece4451f492d0c13c5dd7c13a64681a86afae63a5f347908daf103ce6d2f67"


def test_no_lock_file_returns_none() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        assert extract_uv_lock_hashes(Path(tmp), []) is None


def test_real_world_flask_jinja2_wheel_hash() -> None:
    project_dir = REAL_WORLD_LOCKS / "flask-3.1.3"
    deps = extract_uv_lock_dependencies(project_dir, expected_name="Flask")
    assert deps is not None

    hashes = extract_uv_lock_hashes(project_dir, deps)
    assert hashes is not None
    assert hashes[canonicalize_name("jinja2")].digest == _JINJA2_WHEEL_HASH


def test_missing_lock_version_marker_returns_none(tmp_path: Path) -> None:
    lock_file = tmp_path / "uv.lock"
    # Missing version field entirely
    lock_file.write_text('[[package]]\nname = "foo"\nversion = "1.0"\n')
    assert extract_uv_lock_hashes(tmp_path, []) is None


def test_missing_dependency_omitted_not_error() -> None:
    project_dir = REAL_WORLD_LOCKS / "flask-3.1.3"
    hashes = extract_uv_lock_hashes(project_dir, ["nonexistent-package==1.0"])
    assert hashes == {}


def test_no_genuine_version_marker_returns_none() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        (tmp_path / "uv.lock").write_text(
            '[[package]]\nname = "requests"\nversion = "2.31.0"\n',
            encoding="utf-8",
        )  # missing top-level int `version` marker
        assert extract_uv_lock_hashes(tmp_path, []) is None


def test_package_key_wrong_type_returns_none() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(tmp_path, 'package = "not-a-list"\n')
        assert extract_uv_lock_hashes(tmp_path, []) is None


def test_locked_dependency_not_a_single_exact_pin_skipped() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(
            tmp_path,
            '[[package]]\nname = "requests"\nversion = "2.31.0"\n'
            'wheels = [{ url = "requests-2.31.0.whl", hash = "sha256:'
            + "a" * 64
            + '" }]\n',
        )
        hashes = extract_uv_lock_hashes(tmp_path, ["requests>=2.0"])
        assert hashes == {}


def test_artifact_hash_candidates_skips_non_sha256_hash() -> None:
    assert not _artifacts(
        {"sdist": {"url": "pkg.tar.gz", "hash": "md5:deadbeef"}, "wheels": []}
    )
    assert _artifacts(
        {
            "sdist": None,
            "wheels": [{"url": "pkg.whl", "hash": "sha256:" + "b" * 64}],
        }
    ) == [("pkg.whl", "b" * 64)]


def test_artifact_hash_candidates_strips_url_query_and_fragment() -> None:
    digest = "c" * 64
    candidates = _artifacts(
        {
            "wheels": [
                {
                    "url": "https://example.com/pkg-1.0.whl?auth=secret#frag",
                    "hash": "sha256:" + digest,
                }
            ]
        }
    )
    assert candidates == [("pkg-1.0.whl", digest)]


def test_artifact_hash_candidates_non_list_wheels_degrades_gracefully() -> None:
    """Malformed non-list wheels must not crash with TypeError."""
    # pylint: disable-next=use-implicit-booleaness-not-comparison
    assert _artifacts({"wheels": 123}) == []
    # pylint: disable-next=use-implicit-booleaness-not-comparison
    assert _artifacts({"wheels": "not-a-list"}) == []


def test_wheels_tiebreak_sorts_by_filename_not_url_hash_path() -> None:
    """When multiple wheels exist, candidate tie-break must sort by artifact
    filename rather than PyPI's content-addressable URL hash directory."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        hash1 = "1" * 64
        hash2 = "2" * 64
        url1 = "https://files.pythonhosted.org/packages/00/pkg-1.0-py3-none-any.whl"
        url2 = (
            "https://files.pythonhosted.org/packages/99/pkg-1.0-cp310-cp310-linux.whl"
        )
        _write_lock(
            tmp_path,
            '[[package]]\nname = "pkg"\nversion = "1.0"\n'
            "wheels = [\n"
            f'  {{ url = "{url1}", hash = "sha256:{hash1}" }},\n'
            f'  {{ url = "{url2}", hash = "sha256:{hash2}" }},\n'
            "]\n",
        )
        hashes = extract_uv_lock_hashes(tmp_path, ["pkg==1.0"])
        assert hashes is not None
        assert hashes["pkg"].digest == hash2


def test_artifact_hash_candidates_pathless_url_gives_none_filename() -> None:
    """A URL with no path component (e.g. 'https://example.com') should
    produce filename=None, not the domain name."""
    digest = "d" * 64
    candidates = _artifacts(
        {"wheels": [{"url": "https://example.com", "hash": "sha256:" + digest}]}
    )
    assert candidates == [(None, digest)]

    # Trailing-slash URL should also produce None
    candidates2 = _artifacts(
        {"wheels": [{"url": "https://example.com/", "hash": "sha256:" + digest}]}
    )
    assert candidates2 == [(None, digest)]


def test_artifact_hash_candidates_handles_missing_or_invalid_url() -> None:
    """Artifacts with missing or non-string URLs should produce None filename."""
    digest = "e" * 64
    candidates = _artifacts(
        {
            "wheels": [
                {"hash": "sha256:" + digest},  # missing url
                {"url": 12345, "hash": "sha256:" + digest},  # invalid type
            ]
        }
    )
    assert candidates == [(None, digest), (None, digest)]


def test_artifact_hash_candidates_supports_path() -> None:
    digest = "f" * 64
    candidates = _artifacts(
        {
            "wheels": [
                {
                    "path": "dist/pkg-1.0-py3-none-any.whl",
                    "hash": "sha256:" + digest,
                },
                {
                    "path": r"C:\dist\pkg-1.0-cp310-cp310-win_amd64.whl",
                    "hash": "sha256:" + digest,
                },
            ]
        }
    )
    assert candidates == [
        ("pkg-1.0-py3-none-any.whl", digest),
        ("pkg-1.0-cp310-cp310-win_amd64.whl", digest),
    ]
