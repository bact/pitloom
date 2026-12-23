# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for PEP 751 ``pylock.toml`` SHA-256 digest extraction
(:mod:`pitloom.extract.lock.pylock_hash`).
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

from packaging.utils import canonicalize_name

from pitloom.extract.lock.pylock import extract_pylock_dependencies
from pitloom.extract.lock.pylock_hash import (
    _artifact_hash_candidates,
    extract_pylock_hashes,
)

REAL_WORLD_LOCKS = (
    Path(__file__).parent.parent.parent / "fixtures" / "real-world-locks" / "pylock"
)


def _artifacts(pkg: dict[str, Any]) -> list[tuple[str | None, str]]:
    """The file and digest of each candidate of *pkg*."""
    found = _artifact_hash_candidates(pkg, ("packages", 0))
    return [(one.file, one.digest) for one in found]


def _write_lock(tmp_dir: Path, body: str) -> None:
    (tmp_dir / "pylock.toml").write_text(
        f'lock-version = "1.0"\ncreated-by = "test"\n{body}', encoding="utf-8"
    )


#: annotated-types' wheel hash from
#: tests/fixtures/real-world-locks/pylock/snowflake-cli-3.26.0/pylock.toml --
#: its sdist hash differs, so this also confirms wheel-over-sdist preference.
_ANNOTATED_TYPES_WHEEL_HASH = (
    "1f02e8b43a8fbbc3f3e0d4f0f4bfc8131bcb4eebe8849b8e5c773f3a1c582a53"
)


def test_no_lock_file_returns_none() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        assert extract_pylock_hashes(Path(tmp), []) is None


def test_real_world_snowflake_cli_annotated_types_wheel_hash() -> None:
    project_dir = REAL_WORLD_LOCKS / "snowflake-cli-3.26.0"
    deps = extract_pylock_dependencies(project_dir)
    assert deps is not None

    hashes = extract_pylock_hashes(project_dir, deps)
    assert hashes is not None
    assert (
        hashes[canonicalize_name("annotated-types")].digest
        == _ANNOTATED_TYPES_WHEEL_HASH
    )


def test_missing_lock_version_marker_returns_none(tmp_path: Path) -> None:
    lock_file = tmp_path / "pylock.toml"
    # Missing version field entirely
    lock_file.write_text('[[package]]\nname = "foo"\nversion = "1.0"\n')
    assert extract_pylock_hashes(tmp_path, []) is None


def test_missing_dependency_omitted_not_error() -> None:
    project_dir = REAL_WORLD_LOCKS / "snowflake-cli-3.26.0"
    hashes = extract_pylock_hashes(project_dir, ["nonexistent-package==1.0"])
    assert hashes == {}


def test_invalid_top_level_keys_returns_none() -> None:
    """`_extract_validated_packages()` rejects a `pylock.toml` missing its
    required top-level keys -- hash extraction must fail the same way as
    pin extraction."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        (tmp_path / "pylock.toml").write_text(
            'lock-version = "1.0"\n', encoding="utf-8"
        )  # missing 'created-by'
        assert extract_pylock_hashes(tmp_path, []) is None


def test_locked_dependency_not_a_single_exact_pin_skipped() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(
            tmp_path,
            '[[packages]]\nname = "requests"\nversion = "2.31.0"\n'
            'wheels = [{ url = "requests-2.31.0.whl", '
            'hashes = { sha256 = "' + "a" * 64 + '" } }]\n',
        )
        hashes = extract_pylock_hashes(tmp_path, ["requests>=2.0"])
        assert hashes == {}


def test_artifact_hash_candidates_skips_malformed_artifacts() -> None:
    assert not _artifacts({"sdist": "not-a-dict", "wheels": []})
    assert not _artifacts(
        {"sdist": {"url": "pkg.tar.gz", "hashes": "not-a-dict"}, "wheels": []}
    )
    assert not _artifacts(
        {
            "sdist": {"url": "pkg.tar.gz", "hashes": {"blake2b": "notsha256"}},
            "wheels": [],
        }
    )
    assert _artifacts(
        {
            "sdist": None,
            "wheels": [
                {"url": "pkg.whl", "hashes": {"sha256": "b" * 64}},
            ],
        }
    ) == [("pkg.whl", "b" * 64)]


def test_artifact_hash_candidates_supports_name_and_strips_url_query() -> None:
    """PEP 751 allows name on artifact; URL query string must be stripped."""
    digest = "c" * 64
    candidates = _artifacts(
        {
            "wheels": [
                {"name": "pkg-1.0-py3-none-any.whl", "hashes": {"sha256": digest}},
                {
                    "url": "https://example.com/pkg-1.0.whl?token=123",
                    "hashes": {"sha256": digest},
                },
            ]
        }
    )
    assert candidates == [
        ("pkg-1.0-py3-none-any.whl", digest),
        ("pkg-1.0.whl", digest),
    ]


def test_artifact_hash_candidates_non_list_wheels_degrades_gracefully() -> None:
    """Malformed non-list wheels must not crash with TypeError."""
    # pylint: disable-next=use-implicit-booleaness-not-comparison
    assert _artifacts({"wheels": 123}) == []
    # pylint: disable-next=use-implicit-booleaness-not-comparison
    assert _artifacts({"wheels": "not-a-list"}) == []


def test_artifact_hash_candidates_supports_path() -> None:
    """PEP 751 allows path on artifact; filename is extracted from basename."""
    digest = "d" * 64
    candidates = _artifacts(
        {
            "wheels": [
                {
                    "path": "dist/pkg-1.0-py3-none-any.whl",
                    "hashes": {"sha256": digest},
                },
            ]
        }
    )
    assert candidates == [("pkg-1.0-py3-none-any.whl", digest)]


def test_artifact_hash_candidates_supports_windows_path() -> None:
    """Windows backslash path is correctly parsed to basename on all platforms."""
    digest = "e" * 64
    candidates = _artifacts(
        {
            "wheels": [
                {
                    "path": r"dist\pkg-1.0-py3-none-any.whl",
                    "hashes": {"sha256": digest},
                },
            ]
        }
    )
    assert candidates == [("pkg-1.0-py3-none-any.whl", digest)]


def test_artifact_hash_candidates_nameless_when_name_url_path_absent() -> None:
    """Artifact lacking name, url, and path is treated as nameless candidate."""
    digest = "f" * 64
    candidates = _artifacts({"sdist": {"hashes": {"sha256": digest}}})
    assert candidates == [(None, digest)]


def test_artifact_hash_candidates_pathless_url_gives_none_filename() -> None:
    """A URL with no path component should produce filename=None,
    not the domain name."""
    digest = "g" * 64
    candidates = _artifacts(
        {"wheels": [{"url": "https://example.com", "hashes": {"sha256": digest}}]}
    )
    assert candidates == [(None, digest)]

    # Trailing-slash URL should also produce None
    candidates2 = _artifacts(
        {"wheels": [{"url": "https://example.com/", "hashes": {"sha256": digest}}]}
    )
    assert candidates2 == [(None, digest)]


def test_artifact_hash_candidates_name_with_query_fragment_stripped() -> None:
    """PEP 751 name field with stray ?/# chars should be cleaned."""
    digest = "h" * 64
    candidates = _artifacts(
        {"wheels": [{"name": "pkg-1.0.whl?token=x#frag", "hashes": {"sha256": digest}}]}
    )
    assert candidates == [("pkg-1.0.whl", digest)]
