# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a lock's loss is said as: extras of the wrong type, a hash that is no
SHA-256, a package locked at one version per marker, and the texts of a few
lines; and that a lock read twice says each once.

See also: test_uv_warnings.py, test_lock_lines.py, test_extra_pins.py.
"""

from __future__ import annotations

import json
import logging
import shutil
from pathlib import Path

import pytest

from pitloom.core.locked_conflict import SeveralVersions
from pitloom.core.project import ProjectMetadata
from pitloom.extract.project import read_project
from tests._code_records import coded, has_parts

pytestmark = pytest.mark.platform  # files

_LOCKS = Path(__file__).parents[2] / "fixtures" / "real-world-locks"
_REG = 'source = { registry = "https://pypi.org/simple" }\n'
_PROJECT = """\
[project]
name = "demo"
version = "1.0"
dependencies = ["a"]

[project.optional-dependencies]
x = ["b"]
"""
_POETRY_PROJECT = """\
[tool.poetry]
name = "demo"
version = "1.0"

[tool.poetry.dependencies]
a = "*"
b = { version = "*", optional = true }

[tool.poetry.extras]
x = ["b"]
"""
_MALFORMED = "lock-entry-malformed"


def _uv(own: str, rest: str = "") -> str:
    """A ``uv.lock`` of demo: *own* ends its entry, *rest* the file."""
    return (
        'version = 1\nrequires-python = ">=3.10"\n\n[[package]]\nname = "demo"\n'
        'version = "1.0"\nsource = { editable = "." }\n'
        f'dependencies = [{{ name = "a" }}]\n{own}\n'
        f'[[package]]\nname = "a"\nversion = "1.0"\n{_REG}\n'
        f'[[package]]\nname = "b"\nversion = "2.0"\n{_REG}{rest}\n'
    )


def _poetry(head: str, rest: str = "") -> str:
    """A ``poetry.lock``: top-level *head*, then a and optional b."""
    return (
        f'{head}\n[[package]]\nname = "a"\nversion = "1.0"\ngroups = ["main"]\n\n'
        '[[package]]\nname = "b"\nversion = "2.0"\noptional = true\n'
        f'groups = ["main"]\n{rest}\n[metadata]\nlock-version = "2.1"\n'
    )


def _said(
    root: Path, caplog: pytest.LogCaptureFixture, name: str, lock: str, project: str
) -> tuple[ProjectMetadata, list[tuple[str | None, str]]]:
    (root / "pyproject.toml").write_bytes(project.encode())
    (root / name).write_bytes(lock.encode())
    with caplog.at_level(logging.WARNING):
        metadata = read_project(root)[0]
    return metadata, coded(caplog)


@pytest.mark.parametrize(
    ("name", "lock", "text"),
    [
        (
            "uv.lock",
            _uv('optional-dependencies = "x"\n'),
            "FILE=uv.lock PACKAGE=demo: optional-dependencies is str, expected a "
            "table; extras not pinned",
        ),
        (
            "uv.lock",
            _uv('optional-dependencies = { x = "b" }\n'),
            "FILE=uv.lock PACKAGE=demo: optional-dependencies of extra 'x' is str, "
            "expected a list; extra not pinned",
        ),
        (
            "poetry.lock",
            _poetry("extras = 5\n"),
            "FILE=poetry.lock: extras is int, expected a table; extras not pinned",
        ),
        (
            "poetry.lock",
            _poetry('extras = { x = "b" }\n'),
            "FILE=poetry.lock: extras of extra 'x' is str, expected a list; extra "
            "not pinned",
        ),
    ],
    ids=[
        "uv-table",
        "uv-list",
        "poetry-table",
        "poetry-list",
    ],
)
def test_extras_of_the_wrong_type_are_said(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, name: str, lock: str, text: str
) -> None:
    project = _POETRY_PROJECT if name == "poetry.lock" else _PROJECT
    metadata, lines = _said(tmp_path, caplog, name, lock, project)
    assert metadata.locked_dependencies == ["a==1.0"]
    assert lines == [(_MALFORMED, text)]


def test_a_lock_with_no_extras_says_nothing(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Locked before the extra was added, or the extra is empty."""
    for name, lock in {"uv.lock": _uv(""), "poetry.lock": _poetry("")}.items():
        root = tmp_path / name.partition(".")[0]
        root.mkdir()
        assert _said(root, caplog, name, lock, _PROJECT)[1] == []


_GOOD = "a" * 64


@pytest.mark.parametrize(
    ("digest", "hostile"),
    [("zz", False), (_GOOD[1:], False), ("\\u001b[31m\\n::error::x", True)],
    ids=["not-hex", "short", "hostile"],
)
def test_a_sha256_that_is_none_is_said_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, digest: str, hostile: bool
) -> None:
    """Said once for two files with it; the other file's hash is recorded."""
    wheels = "".join(
        f'{{ url = "https://h/b-2.0-{tag}.whl", hash = "{value}" }}, '
        for tag, value in [
            ("py2-none-any", f"sha256:{digest}"),
            ("py3-none-any", f"sha256:{digest}"),
            ("cp313-none-any", f"sha256:{_GOOD.upper()}"),
        ]
    )
    own = 'optional-dependencies = { x = [{ name = "b" }] }\n'
    lock = _uv(own, f"wheels = [{wheels}]\n")
    metadata, lines = _said(tmp_path, caplog, "uv.lock", lock, _PROJECT)
    assert metadata.locked_dependency_hashes["b"].digest.lower() == _GOOD
    [(code, text)] = lines
    assert code == _MALFORMED and len(text.splitlines()) == 1
    assert has_parts(text, "FILE=uv.lock PACKAGE=b: hash 'sha256:", "not a SHA-256")
    assert "\x1b" not in text
    assert hostile or f"hash 'sha256:{digest}' is" in text


@pytest.mark.parametrize("name", ["poetry.lock", "pdm.lock"])
def test_a_bad_hash_names_its_lock(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, name: str
) -> None:
    files = 'files = [{ file = "a-1.0.tar.gz", hash = "sha256:zz" }]'
    marker = "lock-version" if name == "poetry.lock" else "lock_version"
    lock = f'{_TWICE.format("a", "1.0", files)}[metadata]\n{marker} = "2.1"\n'
    [(code, text)] = _said(tmp_path, caplog, name, lock, _PROJECT)[1]
    assert code == _MALFORMED and has_parts(text, f"FILE={name} PACKAGE=a: hash")


@pytest.mark.parametrize("value", ["sha512:zz", "md5:zz", "zz"])
def test_a_hash_of_another_algorithm_is_silent(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, value: str
) -> None:
    lock = {
        "_meta": {"pipfile-spec": 6},
        "default": {"a": {"version": "==1.0", "hashes": [value]}},
    }
    metadata, lines = _said(
        tmp_path, caplog, "Pipfile.lock", json.dumps(lock), _PROJECT
    )
    assert metadata.locked_dependencies == ["a==1.0"]
    assert (metadata.locked_dependency_hashes, lines) == ({}, [])


@pytest.mark.parametrize(
    ("lock", "code"),
    [
        ("]]", "lock-file-malformed"),
        ('[[package]]\nname = "a"\n', "lock-file-wrong-format"),
        (None, "file-unreadable"),
    ],
    ids=["not-toml", "no-marker", "a-directory"],
)
@pytest.mark.parametrize("named", [True, False], ids=["named", "nameless"])
def test_an_unusable_poetry_lock_is_said_once(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    lock: str | None,
    code: str,
    named: bool,
) -> None:
    """Read with ``pyproject.toml`` and not again by the cascade, which goes
    on to the next lock."""
    project = _POETRY_PROJECT if named else "[tool.poetry]\npackages = []\n"
    if not named:
        (tmp_path / "setup.cfg").write_bytes(b"[metadata]\nname = demo\nversion = 1\n")
    (tmp_path / "requirements.txt").write_bytes(b"a==3.0\n")
    if lock is None:
        (tmp_path / "poetry.lock").mkdir()
        (tmp_path / "pyproject.toml").write_bytes(project.encode())
        with caplog.at_level(logging.WARNING):
            metadata = read_project(tmp_path)[0]
        lines = coded(caplog)
    else:
        metadata, lines = _said(tmp_path, caplog, "poetry.lock", lock, project)
    assert [c for c, text in lines if "poetry.lock" in text] == [code]
    assert metadata.locked_dependencies == ["a==3.0"]


_TWICE = '[[package]]\nname = "{0}"\nversion = "{1}"\n{2}\n'


@pytest.mark.parametrize("name", ["poetry.lock", "pdm.lock"])
@pytest.mark.parametrize("poetry_read_first", [True, False])
def test_a_package_in_both_passes_is_said_once(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    name: str,
    poetry_read_first: bool,
) -> None:
    """b is required and in an extra: skipped by the runtime pass, met again
    by the extras pass."""
    if name == "poetry.lock":
        groups = 'groups = ["main"]'
        source = '[package.source]\ntype = "git"\nurl = "https://h/c"\n'
        end = '[extras]\nx = ["b", "c"]\n\n[metadata]\nlock-version = "2.1"\n'
    else:
        groups = 'groups = ["default", "x"]'
        source = 'git = "https://h/c"\n'
        end = '[metadata]\nlock_version = "4"\n'
    lock = "".join(
        [
            _TWICE.format("b", "1", groups),
            _TWICE.format("b", "2", groups),
            _TWICE.format("c", "1", f"{groups}\n{source}"),
            end,
        ]
    )
    project = _PROJECT.replace('["b"]', '["b", "c"]')
    if poetry_read_first:
        project += "\n[tool.poetry]\npackages = []\n"
    metadata, lines = _said(tmp_path, caplog, name, lock, project)
    assert sorted(str(code) for code, _text in lines) == [
        "lock-entry-conflict",
        "lock-entry-unsupported",
    ]
    assert metadata.locked_dependencies == []


@pytest.mark.parametrize("name", ["poetry.lock", "pdm.lock"])
@pytest.mark.parametrize("poetry_read_first", [True, False])
def test_what_only_an_extra_needs_is_recorded(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    name: str,
    poetry_read_first: bool,
) -> None:
    if name == "poetry.lock":
        group = 'optional = true\ngroups = ["main"]'
        git = '[package.source]\ntype = "git"\nurl = "https://h/c"\n'
        end = '[extras]\nx = ["b", "c"]\n\n[metadata]\nlock-version = "2.1"\n'
    else:
        group = 'groups = ["x"]'
        git, end = 'git = "https://h/c"\n', '[metadata]\nlock_version = "4"\n'
    entries = [("b", "1", group), ("b", "2", group), ("c", "1", f"{group}\n{git}")]
    lock = "".join([*(_TWICE.format(*entry) for entry in entries), end])
    project = _PROJECT.replace('["b"]', '["b", "c"]')
    if poetry_read_first:
        project += "\n[tool.poetry]\npackages = []\n"
    metadata, lines = _said(tmp_path, caplog, name, lock, project)
    origin = metadata.locked_dependencies_origin
    assert origin is not None and origin.unsupported == ("c",)
    assert origin.several_versions == (SeveralVersions("b", ("1", "2")),)
    assert len(lines) == 2


def test_a_pdm_package_of_the_runtime_and_an_extra_is_said_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The extra's set of versions differs from the runtime one: one line and
    one record, of both."""
    groups = ('["default", "x"]', '["default", "x"]', '["x"]')
    entries = [
        _TWICE.format("b", str(number), f"groups = {group}")
        for number, group in enumerate(groups, 1)
    ]
    lock = "".join(entries) + '[metadata]\nlock_version = "4"\n'
    metadata, lines = _said(tmp_path, caplog, "pdm.lock", lock, _PROJECT)
    origin = metadata.locked_dependencies_origin
    assert origin is not None
    assert origin.several_versions == (SeveralVersions("b", ("1", "2", "3")),)
    assert len(lines) == 1


_PYLOCK = 'lock-version = "1.0"\ncreated-by = "uv"\n'


def test_a_project_forked_by_marker_is_one_code_in_both_locks(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """``uv.lock`` and ``pylock.toml`` of one project: the same code, with
    the versions, and the same record."""
    fork = _uv('optional-dependencies = { x = [{ name = "b" }] }\n').replace(
        '[{ name = "a" }]',
        f'[{{ name = "a", version = "1.0", {_REG.strip()}, marker = "x" }}, '
        f'{{ name = "a", version = "1.1", {_REG.strip()}, marker = "y" }}]',
    )
    fork += f'[[package]]\nname = "a"\nversion = "1.1"\n{_REG}'
    pylock = _PYLOCK + "".join(
        f'[[packages]]\nname = "{name}"\nversion = "{version}"\n'
        for name, version in [("a", "1.0"), ("a", "1.1"), ("b", "2.0")]
    )
    found = []
    for name, lock in {"uv.lock": fork, "pylock.toml": pylock}.items():
        root = tmp_path / name.partition(".")[0]
        root.mkdir()
        caplog.clear()
        metadata, lines = _said(root, caplog, name, lock, _PROJECT)
        origin = metadata.locked_dependencies_origin
        assert origin is not None and origin.unsupported == ()
        [(code, text)] = lines
        assert has_parts(text, f"FILE={name} PACKAGE=a", "dropped '1.0', '1.1'")
        pins = metadata.locked_dependencies
        found.append((code, origin.several_versions, pins))
    assert found[0] == found[1]
    assert found[0][0] == "lock-entry-conflict" and found[0][2] == ["b==2.0"]


def test_a_real_forked_uv_lock_holds_the_versions(tmp_path: Path) -> None:
    root = tmp_path / "flask"
    shutil.copytree(_LOCKS / "uv" / "flask-3.1.3", root)
    origin = read_project(root)[0].locked_dependencies_origin
    assert origin is not None
    pinned = [entry.package for entry in origin.several_versions if entry.versions]
    assert pinned == ["click"]


@pytest.mark.parametrize(
    ("lock", "code", "text"),
    [
        (
            _PYLOCK.replace('"uv"', '" "') + "packages = []\n",
            "lock-file-malformed",
            "FILE=pylock.toml: top-level created-by is blank; no pins read from it",
        ),
        (
            _PYLOCK.replace('"uv"', "5") + "packages = []\n",
            "lock-file-malformed",
            "FILE=pylock.toml: top-level created-by is int, expected a non-empty "
            "string; no pins read from it",
        ),
        (
            _PYLOCK + 'default-groups = ["dev", 5]\npackages = []\n',
            "lock-file-malformed",
            "FILE=pylock.toml: top-level default-groups holds an item that is not a "
            "string; read as empty",
        ),
        (
            _PYLOCK + 'default-groups = "dev"\npackages = []\n',
            "lock-file-malformed",
            "FILE=pylock.toml: top-level default-groups is str, expected a list of "
            "strings; read as empty",
        ),
        (
            _PYLOCK + '[[packages]]\nversion = "1"\n',
            _MALFORMED,
            "FILE=pylock.toml: an entry of packages has no name; skipped",
        ),
        (
            _PYLOCK + '[[packages]]\nname = "e"\ndirectory = { path = "." }\n',
            "lock-entry-unsupported",
            "FILE=pylock.toml PACKAGE=e: source is 'directory', not a registry "
            "version; skipped",
        ),
    ],
    ids=["blank", "not-text", "group-item", "groups", "no-name", "source"],
)
def test_the_text_of_a_pylock_line(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, lock: str, code: str, text: str
) -> None:
    assert _said(tmp_path, caplog, "pylock.toml", lock, _PROJECT)[1] == [(code, text)]


def test_a_marker_that_does_not_parse_is_quoted_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Not the marker again with the parser's caret line under it."""
    marker = "python_version >> 3"
    lock = f'{_PYLOCK}[[packages]]\nname = "a"\nversion = "1"\nmarker = "{marker}"\n'
    metadata, lines = _said(tmp_path, caplog, "pylock.toml", lock, _PROJECT)
    assert metadata.locked_dependencies == ["a==1"]
    [(code, text)] = lines
    assert code == _MALFORMED and text.count(marker) == 1 and "^" not in text
    assert has_parts(text, "does not parse: ", "; kept, its marker read as true")
