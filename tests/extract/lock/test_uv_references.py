# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which entry a ``uv.lock`` reference is about, when the lock holds several
of one package: the versions the project's own references state, not those of
the table. The locks have the shapes ``uv lock`` writes (uv 0.11).

See also: test_uv.py (the walk), test_uv_warnings.py (malformed references),
test_lock_shapes.py (one record for uv.lock and pylock.toml).
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.core.lock_origin import LockOrigin
from pitloom.core.locked_conflict import SeveralVersions
from pitloom.core.project import ProjectMetadata
from pitloom.extract.lock.cascade import apply_locked_dependencies
from pitloom.extract.lock.uv import extract_uv_lock_extra_pins
from tests._code_records import coded

pytestmark = pytest.mark.platform  # files

_PYPI = 'source = { registry = "https://pypi.org/simple" }'
_TEST = 'source = { registry = "https://test.pypi.org/simple" }'
_GIT = 'source = { git = "https://h.example/idna?rev=3.4#0a1b" }'


def _ref(name: str, version: str = "", source: str = _PYPI, more: str = "") -> str:
    """A reference as uv writes it: *version* and *source* only when the
    lock holds several entries of *name*."""
    stated = f', version = "{version}", {source}' if version else ""
    return f'{{ name = "{name}"{stated}{more} }}'


# pylint: disable-next=keyword-arg-before-vararg
def _pkg(name: str, version: str, source: str = _PYPI, *refs: str) -> str:
    digest = f"{sum(map(ord, version + source)):064x}"
    return (
        f'[[package]]\nname = "{name}"\nversion = "{version}"\n{source}\n'
        f"dependencies = [{', '.join(refs)}]\n"
        f'sdist = {{ url = "https://h.example/{name}-{version}.tar.gz", '
        f'hash = "sha256:{digest}" }}\n'
    )


def _lock(refs: list[str], *packages: str, more: str = "") -> str:
    root = (
        '[[package]]\nname = "demo"\nversion = "0.1"\nsource = { virtual = "." }\n'
        f"dependencies = [{', '.join(refs)}]\n{more}\n"
    )
    head = 'version = 1\nrevision = 3\nrequires-python = ">=3.10"\n\n'
    return "\n".join([head, root, *packages])


def _read(
    root: Path, caplog: pytest.LogCaptureFixture, lock: str, *declared: str
) -> tuple[ProjectMetadata, LockOrigin, list[str]]:
    (root / "uv.lock").write_bytes(lock.encode())
    metadata = ProjectMetadata(name="demo", dependencies=list(declared))
    with caplog.at_level(logging.WARNING):
        apply_locked_dependencies(metadata, root)
    origin = metadata.locked_dependencies_origin
    assert origin is not None
    return metadata, origin, [f"{code}: {text}" for code, text in coded(caplog)]


def _dropped(name: str, *versions: str) -> str:
    listed = ", ".join(repr(version) for version in versions)
    return (
        f"lock-entry-conflict: FILE=uv.lock PACKAGE={name}: pinned to several "
        f"versions; skipped, dropped {listed}"
    )


_OLD, _NEW = _pkg("idna", "2.10", _PYPI, _ref("old-only")), _pkg("idna", "3.22")
_EXTRA = """
[package.optional-dependencies]
new = [{ name = "idna", version = "3.22", source = { registry = "https://pypi.org/simple" } }]
old = [{ name = "idna", version = "2.10", source = { registry = "https://pypi.org/simple" } }]
"""  # noqa: E501  # pylint: disable=line-too-long


def test_a_version_of_a_group_only_is_no_candidate(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """``conflicts`` between the project and a dependency group: the lock
    holds two versions, the project's reference states one, pinned with its
    hash and its own dependencies."""
    refs = [_ref("click"), _ref("idna", "2.10", more=", marker = \"extra == 'x'\"")]
    dev = f"[package.dev-dependencies]\ndev = [{_ref('idna', '3.22')}]\n"
    lock = _lock(
        refs, _pkg("click", "8.5.1"), _OLD, _NEW, _pkg("old-only", "1"), more=dev
    )
    metadata, origin, lines = _read(tmp_path, caplog, lock, "idna<3", "click")
    assert metadata.locked_dependencies == ["click==8.5.1", "idna==2.10", "old-only==1"]
    assert metadata.locked_dependency_hashes["idna"].location == "package[2].sdist.hash"
    assert (origin.unsupported, origin.several_versions, lines) == ((), (), [])


@pytest.mark.parametrize("transitive", [False, True], ids=["root", "transitive"])
def test_only_the_versions_referenced_are_candidates(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, transitive: bool
) -> None:
    """Three of four versions are referenced, one by a cycle; markers are not
    evaluated. The fourth is noted beside them. What only a conflicting package
    needs is not pinned."""
    forked = [
        _ref("idna", "2.10", more=", marker = \"python_full_version < '3'\""),
        _ref("idna", "3.4", more=", marker = \"python_full_version >= '3'\""),
    ]
    top = [_ref("req", more=', extra = ["socks"]')]
    req = _pkg("req", "1", _PYPI, *(forked if transitive else []))
    req += f"[package.optional-dependencies]\nSocks = [{_ref('socks')}]\n"
    lock = _lock(
        top + ([] if transitive else forked),
        req,
        _pkg("socks", "1", _PYPI, _ref("req"), _ref("idna", "3.10")),
        _OLD,
        _pkg("idna", "3.4"),
        _pkg("idna", "3.10"),
        _NEW,
        _pkg("old-only", "1"),
    )
    metadata, origin, lines = _read(tmp_path, caplog, lock)
    assert metadata.locked_dependencies == ["req==1", "socks==1"]
    versions = ("2.10", "3.10", "3.4")
    assert origin.several_versions == (SeveralVersions("idna", versions, ("3.22",)),)
    assert lines == [_dropped("idna", *versions)]


@pytest.mark.parametrize("gated", [False, True], ids=["runtime", "extras"])
def test_a_reference_that_picks_no_version_means_each(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, gated: bool
) -> None:
    """Not written by uv: the reference states no version of several."""
    more = f"[package.optional-dependencies]\nx = [{_ref('idna')}]\n"
    lock = _lock([] if gated else [_ref("idna")], _OLD, _NEW, more=more * gated)
    _metadata, origin, lines = _read(tmp_path, caplog, lock, 'idna; extra == "x"')
    assert origin.several_versions == (SeveralVersions("idna", ("2.10", "3.22")),)
    assert lines == [_dropped("idna", "2.10", "3.22")]


@pytest.mark.parametrize("second", [True, False], ids=["both", "one"])
def test_one_version_from_two_indexes_is_pinned_with_no_hash(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, second: bool
) -> None:
    """Each entry's own dependencies are followed, and only those of the
    entries the project references."""
    refs = [_ref("idna", "3.4", source) for source in (_PYPI, _TEST)[: 1 + second]]
    lock = _lock(
        refs,
        _pkg("idna", "3.4", _PYPI, _ref("a")),
        _pkg("idna", "3.4", _TEST, _ref("b")),
        _pkg("a", "1"),
        _pkg("b", "1"),
    )
    metadata, origin, lines = _read(tmp_path, caplog, lock)
    pins = ["idna==3.4", "a==1", "b==1"]
    assert metadata.locked_dependencies == pins[: 2 + second]
    assert set(metadata.locked_dependency_hashes) == {"a", "b"} - (
        set() if second else {"b"}
    )
    assert (origin.unsupported, origin.several_versions, lines) == ((), (), [])


@pytest.mark.parametrize("gated", [False, True], ids=["runtime", "extras"])
def test_one_version_from_an_index_and_a_repository_is_unsupported(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, gated: bool
) -> None:
    refs = [_ref("idna", "3.4"), _ref("idna", "3.4", _GIT)]
    extras = "".join(
        f"{name} = [{ref}]\n" for name, ref in zip("xy", refs, strict=True)
    )
    lock = _lock(
        [] if gated else refs,
        _pkg("idna", "3.4"),
        _pkg("idna", "3.4", _GIT),
        more=f"[package.optional-dependencies]\n{extras}" if gated else "",
    )
    declared = 'idna; extra == "x"' if gated else "idna"
    metadata, origin, lines = _read(tmp_path, caplog, lock, declared)
    assert metadata.locked_dependencies == []
    assert origin.unsupported == ("idna",)
    assert [line.partition(":")[0] for line in lines] == ["lock-entry-unsupported"]


def test_a_reference_whose_source_no_entry_has(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Hand-edited: the version alone picks the entry."""
    lock = _lock([_ref("idna", "3.22", _TEST)], _OLD, _NEW)
    metadata, _origin, lines = _read(tmp_path, caplog, lock)
    assert (metadata.locked_dependencies, lines) == (["idna==3.22"], [])


def test_extras_requested_under_the_older_key(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    req = _pkg("req", "1") + f"[package.optional-dependencies]\nx = [{_ref('a')}]\n"
    lock = _lock([_ref("req", more=', extras = ["x"]')], req, _pkg("a", "1"))
    metadata, _origin, lines = _read(tmp_path, caplog, lock)
    assert (metadata.locked_dependencies, lines) == (["req==1", "a==1"], [])


def test_an_extra_spelt_twice_in_an_entry(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The extra spelt as the reference requests it, not the first of its
    PEP 503 name."""
    req = _pkg("req", "1") + (
        f"[package.optional-dependencies]\nX = [{_ref('a')}]\nx = [{_ref('b')}]\n"
    )
    lock = _lock(
        [_ref("req", more=', extra = ["x"]')], req, _pkg("a", "1"), _pkg("b", "1")
    )
    assert _read(tmp_path, caplog, lock)[0].locked_dependencies == ["req==1", "b==1"]


def test_a_workspace_member_has_its_own_version(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Members that conflict, with one lock: another member's version is no
    candidate, through a dependency either."""
    other = _pkg("other", "1", 'source = { editable = "o" }', _ref("idna", "3.22"))
    lock = _lock(
        [_ref("req")],
        other,
        _pkg("req", "1", _PYPI, _ref("idna", "2.10")),
        _OLD,
        _NEW,
        _pkg("old-only", "1"),
    )
    metadata, origin, lines = _read(tmp_path, caplog, lock)
    assert metadata.locked_dependencies == ["req==1", "idna==2.10", "old-only==1"]
    assert (origin.several_versions, lines) == ((), [])


def test_extras_that_conflict_have_a_record(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    lock = _lock([_ref("click")], _pkg("click", "8.5.1"), _OLD, _NEW, more=_EXTRA)
    declared = ("click", 'idna<3; extra == "old"', 'idna>=3; extra == "new"')
    metadata, origin, lines = _read(tmp_path, caplog, lock, *declared)
    assert metadata.locked_dependencies == ["click==8.5.1"]
    assert origin.several_versions == (SeveralVersions("idna", ("2.10", "3.22")),)
    assert lines == [_dropped("idna", "2.10", "3.22")]
    apply_locked_dependencies(metadata, tmp_path)
    assert metadata.locked_dependencies_origin == origin


def test_a_runtime_conflict_is_not_pinned_from_an_extra(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A package the runtime closure holds at two versions, that an extra
    states at one: no pin beside the conflict record."""
    req = _pkg("req", "1", _PYPI, _ref("idna", "2.10"), _ref("idna", "3.22"))
    more = f"[package.optional-dependencies]\nx = [{_ref('idna', '3.22')}]\n"
    lock = _lock([_ref("req")], req, _OLD, _NEW, more=more)
    declared = ("req", 'idna; extra == "x"')
    metadata, origin, lines = _read(tmp_path, caplog, lock, *declared)
    assert metadata.locked_dependencies == ["req==1"]
    assert [several.package for several in origin.several_versions] == ["idna"]
    assert lines == [_dropped("idna", "2.10", "3.22")]


def test_what_the_runtime_and_an_extra_leave_out_is_recorded_together(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    forked = [_ref("k", "1"), _ref("k", "2")]
    more = (
        f"[package.optional-dependencies]\nx = [{', '.join([*forked, _ref('g2')])}]\n"
    )
    lock = _lock(
        [_ref("g1"), _ref("idna", "2.10"), _ref("idna", "3.22")],
        *(_pkg(name, "1", _GIT) for name in ("g1", "g2")),
        *(_pkg("k", version) for version in "12"),
        _OLD,
        _NEW,
        more=more,
    )
    declared = ("g1", "idna", 'k; extra == "x"', 'g2; extra == "x"')
    metadata, origin, lines = _read(tmp_path, caplog, lock, *declared)
    assert metadata.locked_dependencies == []
    assert origin.unsupported == ("g1", "g2")
    assert [several.package for several in origin.several_versions] == ["idna", "k"]
    assert len(lines) == 4


def test_an_extra_that_is_unsupported_has_its_outcome(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    more = f"[package.optional-dependencies]\nx = [{_ref('idna')}]\n"
    lock = _lock([], _pkg("idna", "3.4", _GIT), more=more)
    _metadata, origin, lines = _read(tmp_path, caplog, lock, 'idna; extra == "x"')
    assert origin.unsupported == ("idna",)
    assert len(lines) == 1


def test_an_extra_pin_read_alone(tmp_path: Path) -> None:
    """With no memo, and one reference in two extras."""
    more = "[package.optional-dependencies]\n" + "".join(
        f"{extra} = [{_ref('idna', '3.22')}]\n" for extra in "xy"
    )
    (tmp_path / "uv.lock").write_bytes(_lock([], _OLD, _NEW, more=more).encode())
    pins = extract_uv_lock_extra_pins(tmp_path, "demo", frozenset({"idna"}))
    assert pins == ["idna==3.22"]
