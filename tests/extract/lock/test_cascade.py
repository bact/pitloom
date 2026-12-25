# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the lock/pin priority cascade
(:mod:`pitloom.extract.lock.cascade`) as a mechanism: priority
ordering, the override provenance note, and -- most importantly -- that
``read_project()`` applies it uniformly regardless of which metadata
source (``pyproject.toml`` or bare ``setup.py``/``setup.cfg``) resolved
the project's name/version.

Per-format parsing correctness lives in each format's own
``test_<format>.py`` (e.g. test_pylock.py, test_poetry.py); this
file only exercises the cascade and wiring, using ``pylock.toml`` and
``poetry.lock`` as the two currently-registered/available sources.
"""

import logging
import os
import tempfile
from pathlib import Path

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.core import claim as cm
from pitloom.core.internal_error import InternalError
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.lock_origin import LockOrigin
from pitloom.core.locked_hash import LockedHash
from pitloom.core.project import ProjectMetadata
from pitloom.extract.lock import apply_locked_dependencies, cascade
from pitloom.extract.lock.common import POETRY_LOCK_SOURCE_NAME
from pitloom.extract.project import read_project
from pitloom.messages.lock_files import LOCK_ORDER
from tests._code_records import coded, has_parts
from tests.assemble.embed_surfaces_shared import run_cli


def _write_pylock(tmp_dir: Path, name: str, version: str) -> None:
    (tmp_dir / "pylock.toml").write_text(
        f'lock-version = "1.0"\ncreated-by = "test"\n'
        f'[[packages]]\nname = "{name}"\nversion = "{version}"\n',
        encoding="utf-8",
    )


def _write_pylock_with_hash(
    tmp_dir: Path, name: str, version: str, sha256: str
) -> None:
    (tmp_dir / "pylock.toml").write_text(
        f'lock-version = "1.0"\ncreated-by = "test"\n'
        f'[[packages]]\nname = "{name}"\nversion = "{version}"\n'
        f'wheels = [{{ url = "{name}-{version}-py3-none-any.whl", '
        f'hashes = {{ sha256 = "{sha256}" }} }}]\n',
        encoding="utf-8",
    )


def _refuse_text(value: str) -> dict[str, str]:
    raise AssertionError(f"provenance string read back: {value}")


def _lock_claim(name: str) -> cm.Claim:
    """The claim that the lock file *name* states the locked list."""
    return cm.Claim(
        field="locked_dependencies",
        source=cm.SourceRef(label=name, kind=cm.KIND_LOCK_FILE),
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
    )


def test_apply_locked_dependencies_sets_provenance_when_no_prior_source() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_pylock(tmp_path, "requests", "2.31.0")
        metadata = ProjectMetadata(name="pkg")

        apply_locked_dependencies(metadata, tmp_path)

        assert metadata.locked_dependencies == ["requests==2.31.0"]
        assert metadata.provenance["locked_dependencies"] == (
            "Source: pylock.toml | Kind: lock-file"
            " | Asserter: originator | Basis: declared"
        )


def test_apply_locked_dependencies_populates_hash_for_winning_source() -> None:
    """The cascade calls the winning source's own hash extractor and
    stores the result on ``locked_dependency_hashes`` -- see
    lock-hash-preservation.md."""
    sha256 = "a" * 64
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_pylock_with_hash(tmp_path, "requests", "2.31.0", sha256)
        metadata = ProjectMetadata(name="pkg")

        apply_locked_dependencies(metadata, tmp_path)

        assert metadata.locked_dependency_hashes == {
            "requests": LockedHash(sha256, "packages[0].wheels[0].hashes.sha256")
        }


def test_apply_locked_dependencies_no_hash_data_leaves_hashes_empty() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_pylock(tmp_path, "requests", "2.31.0")
        metadata = ProjectMetadata(name="pkg")

        apply_locked_dependencies(metadata, tmp_path)

        assert not metadata.locked_dependency_hashes


def test_apply_locked_dependencies_no_source_present_leaves_metadata_untouched() -> (
    None
):
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        metadata = ProjectMetadata(name="pkg")

        apply_locked_dependencies(metadata, tmp_path)

        # pylint: disable-next=use-implicit-booleaness-not-comparison
        assert metadata.locked_dependencies == []
        assert "locked_dependencies" not in metadata.provenance


def test_apply_locked_dependencies_overrides_prior_source_with_note(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A source already recorded in `metadata.provenance` (e.g. by
    `poetry.lock` via `_try_read_poetry()`, which runs before this
    cascade in `read_pyproject()`) is overridden by a higher-priority
    cascade entry -- logged, and recorded in the provenance string
    itself, not only logged."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        # `_write_pylock()` carries no hash data -- this also verifies the
        # stale `requests` hash left over from the superseded poetry.lock
        # source doesn't survive alongside the new locked_dependencies.
        _write_pylock(tmp_path, "httpx", "0.27.0")
        metadata = ProjectMetadata(
            name="pkg",
            locked_dependencies=["requests==2.31.0"],
            locked_dependency_hashes={"requests": LockedHash("a" * 64)},
            provenance={
                "locked_dependencies": "Source: poetry.lock | Method: resolved_lockfile"
            },
        )

        with caplog.at_level(logging.WARNING):
            apply_locked_dependencies(metadata, tmp_path)

        assert metadata.locked_dependencies == ["httpx==0.27.0"]
        assert metadata.provenance["locked_dependencies"] == (
            "Source: pylock.toml | Kind: lock-file | Asserter: originator "
            "| Basis: declared | Note: supersedes poetry.lock"
        )
        assert not metadata.locked_dependency_hashes
        [(code, text)] = coded(caplog)
        assert code == "lock-file-conflict"
        assert has_parts(text, "kept 'pylock.toml'", "dropped 'poetry.lock'")


@pytest.mark.parametrize("known", [True, False])
def test_the_previous_source_is_read_from_the_typed_origin(
    known: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The lock result a reader recorded is ranked by its
    :class:`~pitloom.core.lock_origin.LockOrigin`, the provenance string
    never parsed; an origin naming no lock source is the same internal
    error."""

    monkeypatch.setattr(cascade, "parse_provenance_value", _refuse_text)
    with tempfile.TemporaryDirectory() as tmp:
        _write_pylock(Path(tmp), "httpx", "0.27.0")
        metadata = ProjectMetadata(name="pkg", locked_dependencies=["a==1"])
        name = "poetry.lock" if known else "mystery-tool"
        metadata.record_lock_origin(LockOrigin(name, "resolved_lockfile"))
        if not known:
            with pytest.raises(InternalError, match="mystery-tool"):
                apply_locked_dependencies(metadata, Path(tmp))
            return
        apply_locked_dependencies(metadata, Path(tmp))
    assert metadata.locked_dependencies_origin == LockOrigin(
        "pylock.toml", "resolved_lockfile", "poetry.lock"
    )


@pytest.mark.parametrize(
    ("later", "superseded"),
    [
        (None, None),
        (
            f"Source: {POETRY_LOCK_SOURCE_NAME} | Kind: lock-file"
            " | Asserter: originator | Basis: declared",
            "poetry.lock",
        ),
    ],
    ids=["removed", "changed"],
)
def test_a_lock_origin_is_not_used_once_its_string_changed(
    later: str | None, superseded: str | None
) -> None:
    """A provenance string set or removed after the origin was recorded is
    the newer statement: the string is ranked (no string, no earlier
    result), not the origin, here one naming no lock source."""
    with tempfile.TemporaryDirectory() as tmp:
        _write_pylock(Path(tmp), "httpx", "0.27.0")
        metadata = ProjectMetadata(name="pkg", locked_dependencies=["a==1"])
        metadata.record_lock_origin(LockOrigin("mystery-tool", "resolved_lockfile"))
        assert metadata.stated_lock_origin() is not None
        if later is None:
            del metadata.provenance["locked_dependencies"]
        else:
            metadata.provenance["locked_dependencies"] = later
        assert metadata.stated_lock_origin() is None
        apply_locked_dependencies(metadata, Path(tmp))
    assert metadata.locked_dependencies_origin == LockOrigin(
        "pylock.toml", "resolved_lockfile", superseded
    )


@pytest.mark.parametrize("several", [False, True], ids=["one", "several"])
def test_a_callers_claim_is_ranked_by_its_source(
    several: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The first claim of a library caller's typed entry names the earlier
    lock; its text is not parsed."""
    monkeypatch.setattr(cascade, "parse_provenance_value", _refuse_text)
    claims = [_lock_claim("poetry.lock"), _lock_claim("mystery-tool")]
    entry = claims_entry(*claims[: 1 + several])
    metadata = ProjectMetadata(name="pkg", provenance={"locked_dependencies": entry})
    with tempfile.TemporaryDirectory() as tmp:
        _write_pylock(Path(tmp), "httpx", "0.27.0")
        apply_locked_dependencies(metadata, Path(tmp))
    assert metadata.locked_dependencies_origin == LockOrigin(
        "pylock.toml", "resolved_lockfile", "poetry.lock"
    )


@pytest.mark.parametrize(
    ("entry", "named"),
    [
        (claims_entry(held=[cm.Claim(field="locked_dependencies")]), "None"),
        (cm.ClaimText("Source: mystery-tool | Basis: unknown"), "mystery-tool"),
    ],
    ids=["no-source", "unreadable"],
)
def test_a_callers_claim_that_names_no_lock_is_not_passed_over(
    entry: str, named: str
) -> None:
    metadata = ProjectMetadata(name="pkg", provenance={"locked_dependencies": entry})
    with tempfile.TemporaryDirectory() as tmp:
        with pytest.raises(InternalError, match=f"of the cascade: {named}"):
            apply_locked_dependencies(metadata, Path(tmp))


def test_apply_locked_dependencies_unrecognized_previous_source_is_internal() -> None:
    """A `provenance["locked_dependencies"]` source name that doesn't
    match any entry in `_LOCK_SOURCES` (a table that drifted from the
    provenance writers) can't be ranked: a programming error, never a
    line a user reads."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_pylock(tmp_path, "requests", "2.31.0")
        metadata = ProjectMetadata(
            name="pkg",
            locked_dependencies=["mystery==1.0.0"],
            provenance={
                "locked_dependencies": (
                    "Source: mystery-tool | Method: resolved_lockfile"
                )
            },
        )

        with pytest.raises(InternalError, match="mystery-tool"):
            apply_locked_dependencies(metadata, tmp_path)

        assert metadata.locked_dependencies == ["mystery==1.0.0"]


def test_every_lock_source_is_in_the_documented_order() -> None:
    """The names `_LOCK_SOURCES` ranks by are the ones the provenance
    writers record (`poetry.lock` by the pyproject reader) and the
    `lock-file-conflict` advice lists, in that order."""
    # pylint: disable-next=protected-access
    table = cascade._LOCK_SOURCES  # the one drift check on the private table
    names = [source.name for source in table]
    assert POETRY_LOCK_SOURCE_NAME in names
    assert all(name in LOCK_ORDER for name in names)
    positions = [LOCK_ORDER.index(name) for name in names]
    assert positions == sorted(positions)
    assert names == [
        "pylock.toml",
        "uv.lock",
        "poetry.lock",
        "pdm.lock",
        "Pipfile.lock",
        "requirements.txt",
    ]


def test_apply_locked_dependencies_valid_empty_source_wins_over_lower_priority() -> (
    None
):
    """A valid, higher-priority lock that resolves to zero runtime dependencies
    wins over a lower-priority source that has some: an empty result is
    authoritative ("this lock says there are none"), not "this source does
    not apply". ``uv.lock`` adds nothing the winning ``pylock.toml`` omits."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        (tmp_path / "pylock.toml").write_text(
            'lock-version = "1.0"\ncreated-by = "test"\npackages = []\n',
            encoding="utf-8",
        )
        (tmp_path / "uv.lock").write_text(
            'version = 1\nrevision = 1\nrequires-python = ">=3.10"\n'
            '[[package]]\nname = "demo"\nversion = "1.0.0"\n'
            'source = { editable = "." }\n'
            'dependencies = [{ name = "requests" }]\n\n'
            '[[package]]\nname = "requests"\nversion = "2.31.0"\n'
            'source = { registry = "https://pypi.org/simple" }\n',
            encoding="utf-8",
        )
        metadata = ProjectMetadata(name="demo")

        apply_locked_dependencies(metadata, tmp_path)

        # pylint: disable-next=use-implicit-booleaness-not-comparison
        assert metadata.locked_dependencies == []
        assert metadata.provenance["locked_dependencies"] == (
            "Source: pylock.toml | Kind: lock-file"
            " | Asserter: originator | Basis: declared"
        )

        (tmp_path / "pylock.toml").unlink()
        metadata_uv = ProjectMetadata(name="demo")
        apply_locked_dependencies(metadata_uv, tmp_path)
        assert metadata_uv.locked_dependencies == ["requests==2.31.0"]


def test_apply_locked_dependencies_truncated_pylock_falls_back_to_lower_priority(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A truncated pylock.toml (e.g. missing 'packages') is not a valid empty lock;
    it must warn and let the cascade fall back to lower-priority sources."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        (tmp_path / "pylock.toml").write_text(
            'lock-version = "1.0"\ncreated-by = "test"\n', encoding="utf-8"
        )
        (tmp_path / "uv.lock").write_text(
            'version = 1\nrevision = 1\nrequires-python = ">=3.10"\n'
            '[[package]]\nname = "demo"\nversion = "1.0.0"\n'
            'source = { editable = "." }\n'
            'dependencies = [{ name = "requests" }]\n\n'
            '[[package]]\nname = "requests"\nversion = "2.31.0"\n'
            'source = { registry = "https://pypi.org/simple" }\n',
            encoding="utf-8",
        )
        metadata = ProjectMetadata(name="demo")

        with caplog.at_level(logging.WARNING):
            apply_locked_dependencies(metadata, tmp_path)

        assert metadata.locked_dependencies == ["requests==2.31.0"]
        assert metadata.provenance["locked_dependencies"] == (
            "Source: uv.lock | Kind: lock-file | Asserter: originator | Basis: declared"
        )
        [(code, text)] = coded(caplog)
        assert code == "lock-file-malformed"
        assert has_parts(text, "FILE=pylock.toml", "packages missing")


def test_read_project_applies_cascade_for_setup_py_only_project() -> None:
    """A project with no `pyproject.toml`, just a bare `setup.py` (the usual
    pairing for `Pipfile.lock`/pinned `requirements.txt`), still gets
    `locked_dependencies` via `read_project()`'s cascade."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        (tmp_path / "setup.py").write_text(
            "from setuptools import setup\nsetup(name='pkg', version='1.0')\n",
            encoding="utf-8",
        )
        _write_pylock(tmp_path, "requests", "2.31.0")

        metadata, _config, _path = read_project(tmp_path)

        assert metadata.name == "pkg"
        assert metadata.locked_dependencies == ["requests==2.31.0"]
        assert metadata.provenance["locked_dependencies"] == (
            "Source: pylock.toml | Kind: lock-file"
            " | Asserter: originator | Basis: declared"
        )


def test_read_project_no_metadata_source_never_reaches_cascade() -> None:
    """A directory with neither `pyproject.toml` nor `setup.cfg`/
    `setup.py` still raises before the cascade runs -- a lock file alone
    is optional enrichment, never a metadata source of record."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_pylock(tmp_path, "requests", "2.31.0")

        with pytest.raises(FileNotFoundError):
            read_project(tmp_path)


def _dynamic_project(root: Path, listed: str, text: str) -> Path:
    """A setuptools project reading its dependencies from *listed*
    (``[tool.setuptools.dynamic]``), with ``requirements.txt`` holding
    *text*, ``other.txt`` a copy and ``linked.txt`` a hard link to it."""
    root.mkdir(exist_ok=True)
    (root / "pyproject.toml").write_text(
        '[build-system]\nbuild-backend = "setuptools.build_meta"\n'
        '[project]\nname = "demo"\nversion = "1"\ndynamic = ["dependencies"]\n'
        f'[tool.setuptools.dynamic]\ndependencies = {{file = "{listed}"}}\n',
        encoding="utf-8",
    )
    (root / "requirements.txt").write_text(text, encoding="utf-8")
    (root / "other.txt").write_text(text, encoding="utf-8")
    os.link(root / "requirements.txt", root / "linked.txt")
    return root


@pytest.mark.parametrize("surface", ["cli", "lib"])
@pytest.mark.parametrize(
    ("listed", "ignored"),
    [
        ("requirements.txt", False),
        ("./requirements.txt", False),
        ("linked.txt", False),
        ("other.txt", True),
    ],
    ids=["named", "dot-slash", "hard-link", "merely-present"],
)
def test_dynamic_dependencies_file_is_not_a_lock(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    surface: str,
    listed: str,
    ignored: bool,
) -> None:
    """``requirements.txt`` the project reads its dependencies from is not
    tried as a lock, so nothing is "ignored"; one merely present still is
    (and says so)."""
    project = _dynamic_project(tmp_path / "p", listed, "requests>=2\n")
    out = tmp_path / "sbom.json"

    with caplog.at_level(logging.WARNING):
        if surface == "cli":
            run_cli(["project", str(project), "--offline", "-o", str(out)], monkeypatch)
        else:
            generate_project_sbom(project, output_path=out, offline=True)

    ignoring = [
        m for _code, m in coded(caplog) if has_parts(m, "FILE=requirements.txt")
    ]
    assert len(ignoring) == ignored
    assert "requests" in out.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("listed", "locked"),
    [("requirements.txt", []), ("other.txt", ["requests==2.0"])],
    ids=["named", "merely-present"],
)
def test_pinned_dynamic_dependencies_file_is_not_a_lock(
    tmp_path: Path, listed: str, locked: list[str]
) -> None:
    """A fully pinned ``requirements.txt`` read as the dependencies is not
    also their lock; one merely present is."""
    project = _dynamic_project(tmp_path, listed, "requests==2.0\n")

    metadata = read_project(project)[0]

    assert metadata.dependencies == ["requests==2.0"]
    assert metadata.dependency_files == [listed]
    assert metadata.locked_dependencies == locked


@pytest.mark.parametrize(
    ("listed", "ignored"),
    [("./requirements.txt", False), ("linked.txt", True)],
    ids=["by-path", "link-unknown"],
)
def test_without_file_identity_the_path_decides(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    listed: str,
    ignored: bool,
) -> None:
    """With no file identity (FAT/exFAT), the listed path alone tells the
    dependencies file: a hard link is then a different file."""
    monkeypatch.setattr(cascade, "file_id", lambda _path: None)
    project = _dynamic_project(tmp_path, listed, "requests>=2\n")

    with caplog.at_level(logging.WARNING):
        read_project(project)

    ignoring = [m for _code, m in coded(caplog) if "FILE=requirements.txt" in m]
    assert bool(ignoring) == ignored
