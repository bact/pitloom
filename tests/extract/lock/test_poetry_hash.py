# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for ``poetry.lock`` SHA-256 digest extraction
(:mod:`pitloom.extract.lock.poetry_hash`).

Poetry's hash location isn't uniform across lock versions -- both real
fixture shapes are exercised: ``pendulum-3.2.0`` (lock-version 2.1,
per-package ``files``) and ``pastel-0.2.1`` (lock-version 1.1, legacy
top-level ``[metadata.files]``).
"""

import tempfile
from pathlib import Path

from packaging.utils import canonicalize_name

from pitloom.extract.lock.poetry import extract_poetry_lock_dependencies
from pitloom.extract.lock.poetry_hash import (
    _filename_matches_version,
    _legacy_candidates_by_canonical_name,
    _parse_artifact_version,
    extract_poetry_lock_hashes,
    normalize_distribution_name,
    normalize_distribution_version,
)


def test_normalize_distribution_name_and_version() -> None:
    assert normalize_distribution_name("foo.bar_baz-qux") == "foo_bar_baz_qux"
    assert normalize_distribution_name("Flask") == "flask"
    assert normalize_distribution_version("1.0.0") == "1.0.0"
    assert normalize_distribution_version("2.0.0+cpu") == "2.0.0_cpu"


REAL_WORLD_LOCKS = (
    Path(__file__).parent.parent.parent / "fixtures" / "real-world-locks" / "poetry"
)

_METADATA = '[metadata]\nlock-version = "2.1"\n'


def _write_lock(tmp_dir: Path, body: str) -> None:
    (tmp_dir / "poetry.lock").write_text(body + _METADATA, encoding="utf-8")


#: six's wheel hash from
#: tests/fixtures/real-world-locks/poetry/pendulum-3.2.0/poetry.lock
#: (modern per-package `files`) -- its sdist hash differs, confirming
#: wheel-over-sdist preference.
_SIX_WHEEL_HASH = "8abb2f1d86890a2dfb989f9a77cfcfd3e47c2a354b01111771326f8aa26e0254"

#: appdirs' wheel hash from
#: tests/fixtures/real-world-locks/poetry/pastel-0.2.1/poetry.lock
#: (legacy top-level `[metadata.files]`).
_APPDIRS_WHEEL_HASH = "a841dacd6b99318a741b166adb07e19ee71a274450e68237b4650ca1055ab128"


def test_no_lock_file_returns_none() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        assert extract_poetry_lock_hashes(Path(tmp), []) is None


def test_real_world_pendulum_six_wheel_hash_per_package_files() -> None:
    project_dir = REAL_WORLD_LOCKS / "pendulum-3.2.0"
    deps = extract_poetry_lock_dependencies(project_dir)
    assert deps is not None

    hashes = extract_poetry_lock_hashes(project_dir, deps)
    assert hashes is not None
    assert hashes[canonicalize_name("six")].digest == _SIX_WHEEL_HASH


def test_real_world_pastel_appdirs_wheel_hash_legacy_metadata_files() -> None:
    project_dir = REAL_WORLD_LOCKS / "pastel-0.2.1"

    # appdirs is a "dev"-category-only entry in this fixture, so it never
    # survives extract_poetry_lock_dependencies()'s main-group filter --
    # this test targets hash extraction's independent name/version lookup
    # against the legacy `[metadata.files]` table directly.
    hashes = extract_poetry_lock_hashes(project_dir, ["appdirs==1.4.4"])
    assert hashes is not None
    assert hashes[canonicalize_name("appdirs")].digest == _APPDIRS_WHEEL_HASH


def test_real_world_pastel_colorama_wheel_hash_matches_resolved_version() -> None:
    """When `[metadata.files]` holds files for several versions of one package
    (e.g. across marker branches), hash extraction picks only files matching
    the resolved version."""
    project_dir = REAL_WORLD_LOCKS / "pastel-0.2.1"
    colorama_043_hash = (
        "7d73d2a99753107a36ac6b455ee49046802e59d9d076ef8e47b61499fa29afff"
    )
    colorama_041_hash = (
        "f8ac84de7840f5b9c4e3347b3c1eaa50f7e49c2b07596221daec5edaabbd7c48"
    )

    hashes_043 = extract_poetry_lock_hashes(project_dir, ["colorama==0.4.3"])
    assert hashes_043 is not None
    assert hashes_043[canonicalize_name("colorama")].digest == colorama_043_hash

    hashes_041 = extract_poetry_lock_hashes(project_dir, ["colorama==0.4.1"])
    assert hashes_041 is not None
    assert hashes_041[canonicalize_name("colorama")].digest == colorama_041_hash


def test_missing_dependency_omitted_not_error() -> None:
    project_dir = REAL_WORLD_LOCKS / "pendulum-3.2.0"
    hashes = extract_poetry_lock_hashes(project_dir, ["nonexistent-package==1.0"])
    assert hashes == {}


def test_package_key_wrong_type_returns_none() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(tmp_path, 'package = "not-a-list"\n')
        assert extract_poetry_lock_hashes(tmp_path, []) is None


def test_locked_dependency_not_a_single_exact_pin_skipped() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(
            tmp_path,
            '[[package]]\nname = "requests"\nversion = "2.31.0"\n'
            'files = [{file = "requests-2.31.0.whl", hash = "sha256:'
            + "a" * 64
            + '"}]\n',
        )
        hashes = extract_poetry_lock_hashes(tmp_path, ["requests>=2.0"])
        assert hashes == {}


def test_filename_matches_version_rejects_non_string_filename() -> None:
    assert not _filename_matches_version(None, "1.0.0")


def test_filename_matches_version_arbitrary_equality_falls_back_to_substring() -> None:
    """A ``===``-pinned, non-PEP-440 *expected_version* can't be built into
    a `Version` to compare against a parsed wheel/sdist version -- falls
    back to the plain substring/suffix heuristic."""
    assert _filename_matches_version(
        "pkg-2021.01.01-legacy-py3-none-any.whl", "2021.01.01-legacy"
    )
    assert not _filename_matches_version(
        "pkg-2021.01.02-legacy-py3-none-any.whl", "2021.01.01-legacy"
    )


def test_filename_matches_version_unparseable_filename_falls_back_to_substring() -> (
    None
):
    """A filename that's neither a valid wheel nor sdist filename (an
    unrecognised extension) still falls back to the substring/suffix
    heuristic rather than raising."""
    assert _filename_matches_version("pkg-1.0.0-linux.tar.bz2", "1.0.0")
    assert not _filename_matches_version("pkg-2.0.0-linux.tar.bz2", "1.0.0")


def test_legacy_candidates_by_canonical_name_merges_casing_variations() -> None:
    data = {
        "metadata": {
            "files": {
                "PyYAML": [{"file": "PyYAML-5.4.1.tar.gz", "hash": "sha256:aaa"}],
                "pyyaml": [
                    {"file": "pyyaml-5.4.1-py3-none-any.whl", "hash": "sha256:bbb"}
                ],
                "foo_bar": [{"file": "foo_bar-1.0.tar.gz", "hash": "sha256:ccc"}],
                "foo-bar": [
                    {"file": "foo_bar-1.0-py3-none-any.whl", "hash": "sha256:ddd"}
                ],
            }
        }
    }
    index = _legacy_candidates_by_canonical_name(data)
    assert len(index["pyyaml"]) == 2
    assert len(index["foo-bar"]) == 2


def test_filename_matches_version_supports_legacy_sdist_extensions() -> None:
    assert _filename_matches_version("foo-1.0.tar.bz2", "1.0")
    assert _filename_matches_version("foo-1.0.tgz", "1.0")
    assert _filename_matches_version("foo-1.0.tar.xz", "1.0")
    assert not _filename_matches_version("foo-2.0.tar.bz2", "1.0")
    # PEP 440 normalisation across trailing zeros
    assert _filename_matches_version("foo-1.0.0.tar.bz2", "1.0")
    assert _filename_matches_version("foo-1.0.tar.bz2", "1.0.0")
    # Pre-release rejection
    assert not _filename_matches_version("foo-1.0a1.tar.bz2", "1.0")
    assert not _filename_matches_version("foo-1.0rc1.tar.bz2", "1.0")


def test_filename_matches_version_supports_local_version_normalization() -> None:
    """PEP 427/625 normalises '+' in local versions to '_' in filenames."""
    assert _filename_matches_version(
        "torch-2.0.0_cpu-cp310-cp310-linux_x86_64.whl", "2.0.0+cpu"
    )
    assert _filename_matches_version("torch-2.0.0_cpu.tar.gz", "2.0.0+cpu")
    assert not _filename_matches_version(
        "torch-2.0.1_cpu-cp310-cp310-linux_x86_64.whl", "2.0.0+cpu"
    )


def test_missing_lock_version_marker_returns_none() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        (tmp_path / "poetry.lock").write_text(
            '[[package]]\nname = "foo"\nversion = "1.0"\n', encoding="utf-8"
        )
        assert extract_poetry_lock_hashes(tmp_path, ["foo==1.0"]) is None


def test_filename_matches_version_anchored_rejects_name_version_substring() -> None:
    """With canon_name, a version-like substring in the package name portion
    of the filename must NOT false-positive match.

    Uses a non-PEP-440 version string to force the string-fallback path
    (structured parsers handle standard versions correctly and wouldn't
    reach the fallback).
    """
    # Non-PEP-440 version forces string fallback.
    # Without canon_name, "-beta1-" in the package name false-positives.
    assert _filename_matches_version("lib-beta1-tools-beta2.tar.gz", "beta1")
    # With canon_name anchoring, the match is correctly rejected
    assert not _filename_matches_version(
        "lib_beta1_tools-beta2.tar.gz", "beta1", canon_name="lib-beta1-tools"
    )
    # With canon_name, the correct version still matches
    assert _filename_matches_version(
        "lib_beta1_tools-beta2.tar.gz", "beta2", canon_name="lib-beta1-tools"
    )
    # A completely different prefix is rejected
    assert not _filename_matches_version(
        "other_package-beta1.tar.gz", "beta1", canon_name="lib-beta1-tools"
    )


def test_filename_matches_version_case_insensitive_fallback() -> None:
    """The string-fallback path must match case-insensitively, since
    filenames can have different casing from the expected version string
    (e.g. ``1.0RC1`` vs ``1.0rc1`` in legacy sdist archives)."""
    # Non-PEP-440 version forces string fallback.
    # With canon_name (anchored path): uppercase version vs lowercase filename
    assert _filename_matches_version(
        "mypkg-1.0rc1.tar.gz", "1.0RC1", canon_name="mypkg"
    )
    # Without canon_name (unanchored path): mixed casing
    assert _filename_matches_version("MyPkg-1.0RC1.tar.gz", "1.0rc1")
    # Wheel extension, anchored
    assert _filename_matches_version(
        "mypkg-1.0rc1-py3-none-any.whl", "1.0RC1", canon_name="mypkg"
    )


def test_parse_artifact_version_catches_invalid_filenames() -> None:
    """Invalid wheel or sdist filenames containing the target version string
    are caught and swallowed during PEP 427/625 local version normalisation."""
    # A filename containing "-1.0_cpu-" but which is not a valid wheel (too few tags)
    assert _parse_artifact_version("pkg-1.0_cpu-invalid.whl", "1.0+cpu") is None
    # To trigger the sdist exception, we pass a version string that is
    # invalid for PEP 440, so `parse_sdist_filename` fails when it tries to parse it.
    assert _parse_artifact_version("pkg-not_a_version.tar.gz", "not+a+version") is None


def test_legacy_metadata_files_skips_invalid_types() -> None:
    """Invalid keys or values in the legacy [metadata.files] table are skipped."""
    data = {
        "metadata": {
            "files": {
                "valid": [{"file": "foo-1.0.whl", "hash": "sha256:..."}],
                "invalid_value": "not-a-list",
                123: [{"file": "bar-1.0.whl", "hash": "sha256:..."}],
            }
        }
    }
    index = _legacy_candidates_by_canonical_name(data)
    assert list(index.keys()) == ["valid"]


def test_filename_matches_version_legacy_sdist_with_hyphen() -> None:
    """Legacy sdists with hyphens (e.g. pytest-cov-2.8.1.tar.gz) must match."""
    assert _filename_matches_version(
        "pytest-cov-2.8.1.tar.gz", "2.8.1", canon_name="pytest-cov"
    )
    assert _filename_matches_version(
        "pytest_cov-2.8.1.tar.gz", "2.8.1", canon_name="pytest-cov"
    )
