# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for ``uv.lock`` resolved-dependency parsing
(:mod:`pitloom.extract.lock.uv`)'s core extraction correctness --
malformed/missing input handling, dependency-reference resolution, and
the marker-ambiguity skip policy.

See also: test_uv_transitive.py (the transitive-dependency walk
over a resolved package's own nested ``dependencies``),
test_uv_root_package.py (root/workspace-member package selection),
test_uv_integration.py (``read_project()`` cascade wiring and
real-world fixtures), test_pylock.py/test_poetry.py for the
sibling lock extractors this module's tests mirror in shape, and
test_cascade.py for the cascade mechanism's own tests.
"""

import logging
import tempfile
from pathlib import Path

import pytest

from pitloom.extract.lock.uv import (
    extract_uv_lock_dependencies,
    extract_uv_lock_extra_pins,
)
from pitloom.messages.lock_files import Said
from tests.extract.lock.lock_lines_shared import said, said_once

_LOCK_HEADER = 'version = 1\nrevision = 1\nrequires-python = ">=3.10"\n'

#: A minimal root/project package entry -- every test that needs one
#: root dependency composes this with its own `dependencies` block.
_ROOT_HEADER = (
    '[[package]]\nname = "demo"\nversion = "1.0.0"\nsource = { editable = "." }\n'
)


def _write_lock(tmp_dir: Path, body: str = "") -> None:
    (tmp_dir / "uv.lock").write_text(_LOCK_HEADER + body, encoding="utf-8")


def test_no_lock_file_returns_none() -> None:
    """`None` (absent/unusable), not `[]` (valid, zero dependencies) --
    the cascade in `cascade.py` relies on this distinction
    to let a lower-priority source apply when this one is truly absent."""
    with tempfile.TemporaryDirectory() as tmp:
        assert extract_uv_lock_dependencies(Path(tmp)) is None


def test_malformed_toml_returns_none_and_warns(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        (tmp_path / "uv.lock").write_text("this is not [ valid toml", encoding="utf-8")

        with caplog.at_level(logging.WARNING):
            result = extract_uv_lock_dependencies(tmp_path)

        assert result is None
        said(caplog, "lock-file-malformed", "FILE=uv.lock", "does not parse")


def test_missing_top_level_version_key_returns_none_and_warns(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A TOML file with no top-level `version` int is missing uv.lock's
    own format marker -- doesn't look genuine, matching poetry.lock's/
    pdm.lock's own genuineness check (`has_required_top_level_table`),
    adapted to uv.lock's flat (non-nested) marker key. Without this
    check, an unrelated/hand-edited TOML file could silently win the
    cascade over a genuinely usable lower-priority lock format via a
    spurious authoritative-empty `[[package]]` list."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        (tmp_path / "uv.lock").write_text(
            '[[package]]\nname = "demo"\nversion = "1.0.0"\n'
            'source = { editable = "." }\n',
            encoding="utf-8",
        )

        with caplog.at_level(logging.WARNING):
            result = extract_uv_lock_dependencies(tmp_path)

        assert result is None
        said(caplog, "lock-file-wrong-format", "FILE=uv.lock", "version")


def test_package_key_not_a_list_returns_none_and_warns(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(tmp_path, 'package = "not-a-list"\n')

        with caplog.at_level(logging.WARNING):
            result = extract_uv_lock_dependencies(tmp_path)

        assert result is None
        said(caplog, "lock-file-malformed", "FILE=uv.lock", "package is str")


def test_no_root_package_returns_none_and_warns(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A uv.lock with no `editable`/`virtual`-sourced entry has no
    identifiable project package -- nothing to resolve dependencies
    for."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(
            tmp_path,
            '[[package]]\nname = "requests"\nversion = "2.31.0"\n'
            'source = { registry = "https://pypi.org/simple" }\n',
        )

        with caplog.at_level(logging.WARNING):
            result = extract_uv_lock_dependencies(tmp_path)

        assert result is None
        said(caplog, "lock-file-unusable", "FILE=uv.lock", "no entry for the project")


def test_empty_string_expected_name_falls_back_to_pyproject_toml() -> None:
    """`ProjectMetadata.name` is typed `str`, never `None` -- a caller
    whose own name resolution failed passes `""`, not `None`. This must
    still trigger the same `_expected_project_name()` re-read fallback
    an explicit `None` gets, not be treated as a real (if unmatched)
    workspace-member name."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        (tmp_path / "pyproject.toml").write_text(
            '[project]\nname = "demo"\nversion = "1.0.0"\n', encoding="utf-8"
        )
        _write_lock(
            tmp_path,
            '[[package]]\nname = "demo"\nversion = "1.0.0"\n'
            'source = { editable = "." }\n'
            'dependencies = [{ name = "requests" }]\n\n'
            '[[package]]\nname = "other-member"\nversion = "1.0.0"\n'
            'source = { editable = "./other" }\n\n'
            '[[package]]\nname = "requests"\nversion = "2.31.0"\n'
            'source = { registry = "https://pypi.org/simple" }\n',
        )

        assert extract_uv_lock_dependencies(tmp_path, expected_name="") == [
            "requests==2.31.0"
        ]


def test_root_dependencies_not_a_list_returns_none_and_warns(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(
            tmp_path,
            '[[package]]\nname = "demo"\nversion = "1.0.0"\n'
            'source = { editable = "." }\ndependencies = "not-a-list"\n',
        )

        with caplog.at_level(logging.WARNING):
            result = extract_uv_lock_dependencies(tmp_path)

        assert result is None
        said(caplog, "lock-file-malformed", "FILE=uv.lock", "dependencies is str")


def test_root_with_no_dependencies_key_returns_empty_list_not_none() -> None:
    """A project with zero runtime dependencies is valid, not an error --
    and must return `[]`, not `None`, so the cascade treats this lock as
    a real, winning (if empty) answer rather than "not present"."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(tmp_path, _ROOT_HEADER)

        assert extract_uv_lock_dependencies(tmp_path) == []


def test_simple_dependency_resolved() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(
            tmp_path,
            _ROOT_HEADER + 'dependencies = [{ name = "requests" }]\n\n'
            '[[package]]\nname = "requests"\nversion = "2.31.0"\n'
            'source = { registry = "https://pypi.org/simple" }\n',
        )

        assert extract_uv_lock_dependencies(tmp_path) == ["requests==2.31.0"]


def test_dependency_with_extra_traverses_optional_dependencies() -> None:
    """When a dependency specifies an extra (e.g. coverage[toml]), dependencies
    under pkg['optional-dependencies'][extra] are traversed and resolved."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(
            tmp_path,
            _ROOT_HEADER
            + 'dependencies = [{ name = "coverage", extra = ["toml"] }]\n\n'
            '[[package]]\nname = "coverage"\nversion = "7.5.0"\n'
            'source = { registry = "https://pypi.org/simple" }\n'
            "[package.optional-dependencies]\n"
            'toml = [{ name = "tomli" }]\n\n'
            '[[package]]\nname = "tomli"\nversion = "2.0.1"\n'
            'source = { registry = "https://pypi.org/simple" }\n',
        )

        result = extract_uv_lock_dependencies(tmp_path)

        assert sorted(result or []) == ["coverage==7.5.0", "tomli==2.0.1"]


def test_dependency_with_marker_but_no_inline_version_still_resolved() -> None:
    """A `marker` field alone (conditional presence, not a version
    conflict) doesn't block resolution -- same "no marker evaluation,
    include regardless" simplification as poetry.lock/pylock.toml."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(
            tmp_path,
            _ROOT_HEADER + 'dependencies = [{ name = "requests", '
            "marker = \"python_full_version < '3.11'\" }]\n\n"
            '[[package]]\nname = "requests"\nversion = "2.31.0"\n'
            'source = { registry = "https://pypi.org/simple" }\n',
        )

        assert extract_uv_lock_dependencies(tmp_path) == ["requests==2.31.0"]


def test_malformed_top_level_package_entry_warns(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A corrupted top-level `[[package]]` entry (not a table, or
    missing/non-string `name`) must warn like every sibling lock
    format's own malformed-entry check -- even when nothing in the
    resolved dependency graph ever references it by name, so it can't
    silently vanish with zero diagnostic."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(
            tmp_path,
            _ROOT_HEADER + "dependencies = []\n\n"
            '[[package]]\nversion = "9.9.9"\n'
            'source = { registry = "https://pypi.org/simple" }\n',
        )

        with caplog.at_level(logging.WARNING):
            result = extract_uv_lock_dependencies(tmp_path)

        assert result == []
        said(caplog, "lock-entry-malformed", "FILE=uv.lock", "name None")


def test_non_table_top_level_package_entry_warns(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The other half of `scan_packages()`'s malformed-entry check: a
    top-level `package` array entry that isn't a table at all (not just
    one missing `name`), e.g. a bare string slipped in alongside genuine
    `[[package]]` tables -- must also warn, matching every sibling
    format's own "expected a table, got %s" malformed-entry check."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        (tmp_path / "uv.lock").write_text(
            _LOCK_HEADER + 'package = ["not-a-table", '
            '{ name = "demo", version = "1.0.0", '
            'source = { editable = "." }, dependencies = [] }]\n',
            encoding="utf-8",
        )

        with caplog.at_level(logging.WARNING):
            result = extract_uv_lock_dependencies(tmp_path)

        assert result == []
        said(caplog, "lock-entry-malformed", "FILE=uv.lock", "package is str")
        said(caplog, "lock-entry-malformed", "expected a table")


def test_dependency_resolved_across_name_case_difference() -> None:
    """A dependency reference and the package's own top-level entry are
    two separately-literal strings in the file -- resolution must
    compare them PEP 503-canonicalized, the same as the `visited`-set
    dedup guard already does, so a differently-cased/`-`-vs-`_` name
    still resolves instead of spuriously reporting "not found"."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(
            tmp_path,
            _ROOT_HEADER + 'dependencies = [{ name = "My_Package" }]\n\n'
            '[[package]]\nname = "my-package"\nversion = "1.2.3"\n'
            'source = { registry = "https://pypi.org/simple" }\n',
        )

        assert extract_uv_lock_dependencies(tmp_path) == ["my-package==1.2.3"]


def test_malformed_dependency_reference_skipped_and_warns(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(tmp_path, _ROOT_HEADER + 'dependencies = ["not-a-table"]\n')

        with caplog.at_level(logging.WARNING):
            result = extract_uv_lock_dependencies(tmp_path)

        assert not result
        said(caplog, "lock-entry-malformed", "FILE=uv.lock", "dependencies is str")


def test_dependency_reference_missing_name_skipped_and_warns(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(tmp_path, _ROOT_HEADER + "dependencies = [{ extra = ['x'] }]\n")

        with caplog.at_level(logging.WARNING):
            result = extract_uv_lock_dependencies(tmp_path)

        assert not result
        said(caplog, "lock-entry-malformed", "FILE=uv.lock", "name None")


def test_marker_conditional_root_dependency_skipped_and_warns(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """An inline `version` directly on the root's own dependency
    reference means the resolved version differs per environment marker
    -- ambiguous without evaluating markers, so it's skipped, not
    guessed."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(
            tmp_path,
            _ROOT_HEADER + 'dependencies = [{ name = "click", version = "8.1.8", '
            'source = { registry = "https://pypi.org/simple" }, '
            "marker = \"python_full_version < '3.10'\" }]\n",
        )

        with caplog.at_level(logging.WARNING):
            result = extract_uv_lock_dependencies(tmp_path)

        assert not result
        said(caplog, "lock-entry-unsupported", "PACKAGE=click", "version per marker")


def test_dependency_not_found_in_package_table_skipped_and_warns(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(
            tmp_path, _ROOT_HEADER + 'dependencies = [{ name = "ghost-pkg" }]\n'
        )

        with caplog.at_level(logging.WARNING):
            result = extract_uv_lock_dependencies(tmp_path)

        assert not result
        said(caplog, "lock-entry-malformed", "PACKAGE=ghost-pkg", "not in the lock")


def test_ambiguous_multi_version_dependency_skipped_and_warns(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The same package name resolved at two different versions (e.g.
    one per Python-version marker branch) can't be picked between
    without marker evaluation -- skip both, don't guess."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(
            tmp_path,
            _ROOT_HEADER + 'dependencies = [{ name = "click" }]\n\n'
            '[[package]]\nname = "click"\nversion = "8.1.8"\n'
            'source = { registry = "https://pypi.org/simple" }\n\n'
            '[[package]]\nname = "click"\nversion = "8.3.1"\n'
            'source = { registry = "https://pypi.org/simple" }\n',
        )

        with caplog.at_level(logging.WARNING):
            result = extract_uv_lock_dependencies(tmp_path)

        assert not result
        said(caplog, "lock-entry-conflict", "PACKAGE=click", "'8.1.8'", "'8.3.1'")


def test_same_name_agreeing_version_candidates_collapsed() -> None:
    """Two `[[package]]` entries for the same name from different
    `resolution-markers` branches that happen to pin the *same* PEP 440
    version aren't ambiguous -- the resolved output is identical
    regardless of which marker branch applies, so this collapses to one
    entry instead of being skipped like a genuine version conflict."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(
            tmp_path,
            _ROOT_HEADER + 'dependencies = [{ name = "click" }]\n\n'
            '[[package]]\nname = "click"\nversion = "8.1.8"\n'
            'source = { registry = "https://pypi.org/simple" }\n\n'
            '[[package]]\nname = "click"\nversion = "8.1.8.0"\n'
            'source = { registry = "https://pypi.org/simple" }\n',
        )

        result = extract_uv_lock_dependencies(tmp_path)

        assert result == ["click==8.1.8"]


@pytest.mark.parametrize(
    "source_key", ["git", "url", "path", "directory", "editable", "virtual"]
)
def test_non_registry_sourced_dependency_excluded(
    source_key: str, caplog: pytest.LogCaptureFixture
) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        # A real pyproject.toml (matching _ROOT_HEADER's "demo") is
        # needed here specifically for the "editable"/"virtual"
        # source_key cases: without it, "local-dep" (also
        # editable/virtual-sourced by this test's own parametrization)
        # would be a second candidate root package indistinguishable
        # from "demo", and find_root_package() would correctly refuse
        # to guess between them -- unrelated to what this test checks
        # (that a non-registry-sourced *dependency* is excluded).
        (tmp_path / "pyproject.toml").write_text(
            '[project]\nname = "demo"\nversion = "1.0.0"\n', encoding="utf-8"
        )
        _write_lock(
            tmp_path,
            _ROOT_HEADER + 'dependencies = [{ name = "local-dep" }]\n\n'
            f'[[package]]\nname = "local-dep"\nversion = "0.1.0"\n'
            f'source = {{ {source_key} = "some-value" }}\n',
        )

        with caplog.at_level(logging.WARNING):
            result = extract_uv_lock_dependencies(tmp_path)

        assert not result
        said(caplog, "lock-entry-unsupported", f"PACKAGE=local-dep: a {source_key}")


def test_dependency_missing_version_skipped_and_warns(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(
            tmp_path,
            _ROOT_HEADER + 'dependencies = [{ name = "no-version" }]\n\n'
            '[[package]]\nname = "no-version"\n'
            'source = { registry = "https://pypi.org/simple" }\n',
        )

        with caplog.at_level(logging.WARNING):
            result = extract_uv_lock_dependencies(tmp_path)

        assert not result
        said(caplog, "lock-entry-malformed", "PACKAGE=no-version", "version")


def test_dependency_with_malformed_scalar_extra_warns_and_skips(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A malformed truthy scalar such as extra = 1 must not crash with TypeError;
    it should log a warning and skip the invalid extra reference."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_lock(
            tmp_path,
            _ROOT_HEADER + 'dependencies = [{ name = "coverage", extra = 1 }]\n\n'
            '[[package]]\nname = "coverage"\nversion = "7.5.0"\n'
            'source = { registry = "https://pypi.org/simple" }\n',
        )

        with caplog.at_level(logging.WARNING):
            result = extract_uv_lock_dependencies(tmp_path)

        assert result == ["coverage==7.5.0"]
        said(caplog, "lock-entry-malformed", "PACKAGE=coverage", "extra is int")


@pytest.mark.parametrize(
    ("entry", "code"),
    [
        ('source = { git = "https://example.org/baz" }\n', "lock-entry-unsupported"),
        ("", "lock-entry-malformed"),
    ],
    ids=["git-source", "no-version"],
)
def test_a_skipped_entry_said_once_across_runtime_and_extras_pass(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, entry: str, code: str
) -> None:
    """A package the runtime walk and an extra both reach is said once
    when the two passes share one memo."""
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1.0.0"\n', encoding="utf-8"
    )
    _write_lock(
        tmp_path,
        _ROOT_HEADER
        + 'dependencies = [{ name = "baz" }]\n'
        + 'optional-dependencies = { x = [{ name = "baz" }] }\n\n'
        + f'[[package]]\nname = "baz"\n{entry}',
    )
    memo: Said = set()
    with caplog.at_level(logging.WARNING):
        assert not extract_uv_lock_dependencies(tmp_path, said=memo)
        assert not extract_uv_lock_extra_pins(
            tmp_path, "demo", frozenset({"baz"}), memo
        )
    said_once(caplog, code, "PACKAGE=baz")
