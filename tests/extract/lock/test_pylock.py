# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for PEP 751 ``pylock.toml`` dependency parsing
(:mod:`pitloom.extract.lock.pylock`) and its overlay onto
``ProjectMetadata.locked_dependencies`` via ``read_project()``'s lock
cascade (:mod:`pitloom.extract.lock.cascade`).

See also: test_pylock_markers.py for this same module's
``dependency_groups``/``extras`` marker-evaluation tests, split out once
that cluster alone grew past this repo's per-file line-count guidance;
test_pylock_real_world.py for the vendored real-world ``pylock.toml``
fixtures and the fixture README's claims about them; test_poetry.py for
the sibling ``poetry.lock`` extractor this module's tests mirror in shape;
test_cascade.py for the
cascade mechanism's own tests (priority ordering, the ``setup.py``-only
wiring, the override provenance note).
"""

import logging
import tempfile
from pathlib import Path

import pytest

from pitloom.extract.lock.pylock import (
    _pinned_pair_for_package,
    extract_pylock_dependencies,
)
from pitloom.extract.project import read_project
from tests.extract.lock.lock_lines_shared import said

_LOCK_VERSION = 'lock-version = "1.0"\ncreated-by = "test"\n'
#: The "no extras, no default-groups active" environment --
#: `_pinned_pair_for_package()`'s second argument, built by
#: `extract_pylock_dependencies()` itself in normal use via
#: `_default_group_environment()`; unit tests calling the helper
#: directly supply it explicitly instead.
_NO_GROUPS_ENV: dict[str, frozenset[str]] = {
    "dependency_groups": frozenset(),
    "extras": frozenset(),
}

REAL_WORLD_LOCKS = (
    Path(__file__).parent.parent.parent / "fixtures" / "real-world-locks" / "pylock"
)


def _write_lock(tmp_dir: Path, packages: str = "") -> None:
    (tmp_dir / "pylock.toml").write_text(_LOCK_VERSION + packages, encoding="utf-8")


def test_no_lock_file_returns_none() -> None:
    """`None` (absent/unusable), not `[]` (valid, zero dependencies) --
    the cascade in `cascade.py` relies on this distinction
    to let a lower-priority source apply when this one is truly absent."""
    with tempfile.TemporaryDirectory() as tmp:
        assert extract_pylock_dependencies(Path(tmp)) is None


def test_valid_lock_with_no_packages_returns_empty_list_not_none() -> None:
    """A `pylock.toml` with zero resolved packages is a real, valid
    answer -- must be `[]`, not `None`, so the cascade treats it as a
    winning (if empty) result rather than "not present"."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(tmp_path, "packages = []\n")

        assert extract_pylock_dependencies(tmp_path) == []


def test_missing_created_by_returns_none_and_warns(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        (tmp_path / "pylock.toml").write_text(
            'lock-version = "1.0"\npackages = []\n',
            encoding="utf-8",
        )

        with caplog.at_level(logging.WARNING):
            result = extract_pylock_dependencies(tmp_path)

        assert result is None
        said(caplog, "lock-file-malformed", "FILE=pylock.toml", "created-by missing")


def test_empty_created_by_returns_none_and_warns(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        (tmp_path / "pylock.toml").write_text(
            'lock-version = "1.0"\ncreated-by = "   "\npackages = []\n',
            encoding="utf-8",
        )

        with caplog.at_level(logging.WARNING):
            result = extract_pylock_dependencies(tmp_path)

        assert result is None
        said(caplog, "lock-file-malformed", "FILE=pylock.toml", "created-by is blank")


def test_missing_packages_key_returns_none_and_warns(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A file with only lock-version and created-by is truncated, not a valid
    empty lockfile -- must return None and warn so fallback cascades continue."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        (tmp_path / "pylock.toml").write_text(
            'lock-version = "1.0"\ncreated-by = "test"\n',
            encoding="utf-8",
        )

        with caplog.at_level(logging.WARNING):
            result = extract_pylock_dependencies(tmp_path)

        assert result is None
        said(caplog, "lock-file-malformed", "FILE=pylock.toml", "packages missing")


def test_malformed_toml_returns_none_and_warns(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        (tmp_path / "pylock.toml").write_text(
            "this is not [ valid toml", encoding="utf-8"
        )

        with caplog.at_level(logging.WARNING):
            result = extract_pylock_dependencies(tmp_path)

        assert result is None
        said(caplog, "lock-file-malformed", "FILE=pylock.toml", "does not parse")


def test_missing_lock_version_returns_none_and_warns(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        (tmp_path / "pylock.toml").write_text(
            '[[packages]]\nname = "requests"\nversion = "2.31.0"\n',
            encoding="utf-8",
        )

        with caplog.at_level(logging.WARNING):
            result = extract_pylock_dependencies(tmp_path)

        assert result is None
        said(caplog, "lock-file-wrong-format", "FILE=pylock.toml", "lock-version")


@pytest.mark.parametrize("lock_version", ["garbage", "1", "1.0.0", "not.a.version"])
def test_malformed_lock_version_returns_none_and_warns(
    lock_version: str, caplog: pytest.LogCaptureFixture
) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        (tmp_path / "pylock.toml").write_text(
            f'lock-version = "{lock_version}"\n'
            '[[packages]]\nname = "requests"\nversion = "2.31.0"\n',
            encoding="utf-8",
        )

        with caplog.at_level(logging.WARNING):
            result = extract_pylock_dependencies(tmp_path)

        assert result is None
        said(
            caplog,
            "lock-file-wrong-format",
            "FILE=pylock.toml",
            "lock-version",
            lock_version,
        )


def test_unsupported_major_lock_version_returns_none_and_warns(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        (tmp_path / "pylock.toml").write_text(
            'lock-version = "2.0"\n'
            'created-by = "test"\n'
            '[[packages]]\nname = "requests"\nversion = "2.31.0"\n',
            encoding="utf-8",
        )

        with caplog.at_level(logging.WARNING):
            result = extract_pylock_dependencies(tmp_path)

        assert result is None
        said(
            caplog,
            "lock-file-wrong-format",
            "FILE=pylock.toml",
            "'2.0'",
            "major version",
        )


def test_newer_minor_lock_version_still_parsed_with_warning(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A newer *minor* version within the same major is forward-compatible
    per PEP 751 -- read anyway, just with a warning that some content may
    be unrecognised."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        (tmp_path / "pylock.toml").write_text(
            'lock-version = "1.5"\n'
            'created-by = "test"\n'
            '[[packages]]\nname = "requests"\nversion = "2.31.0"\n',
            encoding="utf-8",
        )

        with caplog.at_level(logging.WARNING):
            result = extract_pylock_dependencies(tmp_path)

        assert result == ["requests==2.31.0"]
        said(caplog, "lock-file-wrong-format", "FILE=pylock.toml", "'1.5'", "newer")


def test_package_included() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(tmp_path, '[[packages]]\nname = "requests"\nversion = "2.31.0"\n')

        assert extract_pylock_dependencies(tmp_path) == ["requests==2.31.0"]


def test_same_name_same_version_duplicate_entries_deduped() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(
            tmp_path,
            '[[packages]]\nname = "httpx"\nversion = "0.28.1"\n\n'
            '[[packages]]\nname = "httpx"\nversion = "0.28.1"\n',
        )

        assert extract_pylock_dependencies(tmp_path) == ["httpx==0.28.1"]


def test_same_name_equivalent_versions_not_conflicted() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(
            tmp_path,
            '[[packages]]\nname = "pkg"\nversion = "1.0"\n\n'
            '[[packages]]\nname = "pkg"\nversion = "1.0.0"\n',
        )

        assert extract_pylock_dependencies(tmp_path) == ["pkg==1.0"]


def test_same_name_conflicting_versions_skipped_and_warns(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Only `extras`/`dependency_groups` markers are evaluated; other PEP 508
    variables (`python_version`, `sys_platform`, ...) stay unevaluated, so a
    multi-platform `pylock.toml` can list one name twice at different
    versions. Both are skipped with a warning, not emitted as two
    conflicting `name==version` lines (the `pdm.lock`/`requirements.txt`
    "don't guess" policy)."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(
            tmp_path,
            '[[packages]]\nname = "conflicted"\nversion = "1.0.0"\n'
            "marker = \"python_version < '3.10'\"\n\n"
            '[[packages]]\nname = "conflicted"\nversion = "2.0.0"\n'
            "marker = \"python_version >= '3.10'\"\n",
        )

        with caplog.at_level(logging.WARNING):
            result = extract_pylock_dependencies(tmp_path)

        assert not result
        said(caplog, "lock-entry-conflict", "PACKAGE=conflicted", "'1.0.0'", "'2.0.0'")


def test_packages_key_not_a_list_returns_none_and_warns(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(tmp_path, 'packages = "not-a-list"\n')

        with caplog.at_level(logging.WARNING):
            result = extract_pylock_dependencies(tmp_path)

        assert result is None
        said(caplog, "lock-file-malformed", "FILE=pylock.toml", "packages is str")


def test_pathological_nested_marker_does_not_crash_and_defaults_to_included(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A deeply nested or pathological marker must not cause a RecursionError or crash,
    and should safely degrade to treating the package as included with a warning."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        nested = "'default' in dependency_groups"
        for _ in range(300):
            nested = f"({nested} and 'default' in dependency_groups)"
        _write_lock(
            tmp_path,
            'default-groups = ["default"]\n'
            '[[packages]]\nname = "deep-marker-pkg"\nversion = "1.0.0"\n'
            f'marker = "{nested}"\n',
        )

        with caplog.at_level(logging.WARNING):
            result = extract_pylock_dependencies(tmp_path)

        assert result == ["deep-marker-pkg==1.0.0"]


def test_pinned_pair_for_package_non_dict_entry_returns_none() -> None:
    assert _pinned_pair_for_package("not-a-dict", _NO_GROUPS_ENV) is None
    assert (
        _pinned_pair_for_package(["still", "not", "a", "dict"], _NO_GROUPS_ENV) is None
    )


def test_malformed_package_entry_skipped_and_warns(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(
            tmp_path,
            '[[packages]]\nversion = "1.0.0"\n\n'
            '[[packages]]\nname = "complete-pkg"\nversion = "2.0.0"\n',
        )

        with caplog.at_level(logging.WARNING):
            result = extract_pylock_dependencies(tmp_path)

        assert result == ["complete-pkg==2.0.0"]
        said(caplog, "lock-entry-malformed", "FILE=pylock.toml", "has no name")


def test_missing_version_skipped_and_warns(caplog: pytest.LogCaptureFixture) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(tmp_path, '[[packages]]\nname = "no-version"\n')

        with caplog.at_level(logging.WARNING):
            result = extract_pylock_dependencies(tmp_path)

        assert not result
        said(caplog, "lock-entry-malformed", "PACKAGE=no-version", "version")


def test_version_validated_even_when_group_marker_excludes_package(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A malformed `version` on a non-default-group (marker-excluded)
    package still warns -- version validation must not be short-circuited
    by the group/marker filter, matching poetry.lock's/pdm.lock's own
    unconditional name/version check ordering."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(
            tmp_path,
            'default-groups = ["default"]\n'
            '[[packages]]\nname = "dev-only"\n'
            "marker = \"'dev' in dependency_groups\"\n",
        )

        with caplog.at_level(logging.WARNING):
            result = extract_pylock_dependencies(tmp_path)

        assert not result
        said(caplog, "lock-entry-malformed", "PACKAGE=dev-only", "version")


@pytest.mark.parametrize("source_key", ["vcs", "directory", "archive"])
@pytest.mark.parametrize("has_version", [True, False])
def test_non_registry_sourced_package_excluded(
    source_key: str, has_version: bool, caplog: pytest.LogCaptureFixture
) -> None:
    """A package pinned via `vcs`/`directory`/`archive` has no meaningful
    PyPI version pin -- excluded whether a version is present or omitted."""
    version_line = 'version = "0.1.0"\n' if has_version else ""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(
            tmp_path,
            f'[[packages]]\nname = "local-dep"\n{version_line}'
            f'[packages.{source_key}]\nurl = "https://example.com"\n',
        )

        with caplog.at_level(logging.WARNING):
            result = extract_pylock_dependencies(tmp_path)

        assert not result
        said(caplog, "lock-entry-unsupported", f"local-dep: source is {source_key!r}")


@pytest.mark.parametrize("source_key", ["vcs", "directory", "archive"])
def test_marker_excluded_non_registry_sourced_package_is_silent(
    source_key: str, caplog: pytest.LogCaptureFixture
) -> None:
    """A package that is both marker-excluded (e.g. dev-only) and
    non-registry-sourced must be dropped with no warning at all -- it's
    excluded either way, and warning about a source type that's being
    discarded regardless is noise, matching poetry.lock's/pdm.lock's
    equivalents, which check group membership before source type."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(
            tmp_path,
            'default-groups = ["default"]\n'
            '[[packages]]\nname = "dev-only-vcs"\n'
            "marker = \"'dev' in dependency_groups\"\n"
            f'[packages.{source_key}]\nurl = "https://example.com"\n',
        )

        with caplog.at_level(logging.WARNING):
            result = extract_pylock_dependencies(tmp_path)

        assert not result
        assert caplog.text == ""


def test_sdist_sourced_package_included() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(
            tmp_path,
            '[[packages]]\nname = "requests"\nversion = "2.31.0"\n'
            '[packages.sdist]\nurl = "https://example.com/requests-2.31.0.tar.gz"\n',
        )

        assert extract_pylock_dependencies(tmp_path) == ["requests==2.31.0"]


def test_read_project_populates_locked_dependencies() -> None:
    """Integration: `read_project()`'s lock cascade overlays `pylock.toml`
    parsing onto `ProjectMetadata.locked_dependencies` with its own
    provenance entry, for a plain PEP 621 project (no `[tool.poetry]`
    involved)."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        (tmp_path / "pyproject.toml").write_text(
            '[project]\nname = "pkg"\nversion = "1.0.0"\n', encoding="utf-8"
        )
        _write_lock(tmp_path, '[[packages]]\nname = "requests"\nversion = "2.31.0"\n')

        metadata, _config, _path = read_project(tmp_path)

        assert metadata.locked_dependencies == ["requests==2.31.0"]
        held = metadata.provenance["locked_dependencies"]
        claim = "Source: pylock.toml | Kind: lock-file | Asserter: originator"
        assert held == f"{claim} | Basis: declared"


def test_read_project_no_lock_file_leaves_locked_dependencies_empty() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        (tmp_path / "pyproject.toml").write_text(
            '[project]\nname = "pkg"\nversion = "1.0.0"\n', encoding="utf-8"
        )

        metadata, _config, _path = read_project(tmp_path)

        assert metadata.locked_dependencies == []
        assert "locked_dependencies" not in metadata.provenance


def test_read_project_pylock_takes_priority_over_poetry_lock(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """With both a `poetry.lock` and a `pylock.toml`, PEP 751's `pylock.toml`
    wins, and the override is logged and recorded in the provenance string."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        (tmp_path / "pyproject.toml").write_text(
            '[tool.poetry]\nname = "pkg"\nversion = "1.0.0"\n', encoding="utf-8"
        )
        (tmp_path / "poetry.lock").write_text(
            '[[package]]\nname = "requests"\nversion = "2.31.0"\ngroups = ["main"]\n'
            '[metadata]\nlock-version = "2.1"\n',
            encoding="utf-8",
        )
        _write_lock(tmp_path, '[[packages]]\nname = "httpx"\nversion = "0.27.0"\n')

        with caplog.at_level(logging.WARNING):
            metadata, _config, _path = read_project(tmp_path)

        assert metadata.locked_dependencies == ["httpx==0.27.0"]
        assert metadata.provenance["locked_dependencies"] == (
            "Source: pylock.toml | Kind: lock-file | Asserter: originator "
            "| Basis: declared | Note: supersedes poetry.lock"
        )
        said(
            caplog, "lock-file-conflict", "kept 'pylock.toml'", "dropped 'poetry.lock'"
        )


def test_real_world_snowflake_cli() -> None:
    """`snowflakedb/snowflake-cli` -- a real, committed `pylock.toml` at
    the GitHub tag matching its PyPI release (not in the sdist itself;
    see tests/fixtures/real-world-locks/README.md)."""
    metadata, _config, _path = read_project(REAL_WORLD_LOCKS / "snowflake-cli-3.26.0")

    assert metadata.name == "snowflake-cli"
    assert metadata.locked_dependencies
    assert metadata.provenance["locked_dependencies"] == (
        "Source: pylock.toml | Kind: lock-file | Asserter: originator | Basis: declared"
    )


def test_real_world_pipenv() -> None:
    """`pypa/pipenv` -- PEP 751's own reference implementation
    (`pipenv/utils/pylock.py`), and a real, committed `pylock.toml` at
    the GitHub tag matching its PyPI release."""
    metadata, _config, _path = read_project(REAL_WORLD_LOCKS / "pipenv-2026.8.0")

    assert metadata.name == "pipenv"
    assert metadata.locked_dependencies
    assert metadata.provenance["locked_dependencies"] == (
        "Source: pylock.toml | Kind: lock-file | Asserter: originator | Basis: declared"
    )
