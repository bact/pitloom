# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``license-files`` patterns that may take long to match."""

from __future__ import annotations

import logging
import time
from functools import partial
from pathlib import Path
from unittest.mock import create_autospec

import pytest

from pitloom.core import discovery_limit
from pitloom.core.own_process import (
    NotStartedError,
    ProcessEndedError,
    call_in_own_process,
)
from pitloom.extract.project import _license_files_check as check
from pitloom.extract.project.pyproject import read_pyproject
from pitloom.logging_config import CODE_ATTR
from pitloom.messages import CodedValueError
from tests._linear_time import assert_linear_time
from tests._slow_listing import DEEP, FOLDERS, limit_past

pytestmark = pytest.mark.platform

_STATIC = 'version = "1"\n'
_BACKENDS = {
    "none": _STATIC,
    "flit": (
        'dynamic = ["version", "description"]\n'
        '[build-system]\nrequires = []\nbuild-backend = "flit_core.buildapi"\n'
    ),
    "pdm": (
        'dynamic = ["version"]\n[tool.pdm.version]\nsource = "file"\npath = "p.py"\n'
        '[build-system]\nrequires = []\nbuild-backend = "pdm.backend"\n'
    ),
}


def _project(root: Path, pattern: str, rest: str = _STATIC) -> Path:
    path = root / "pyproject.toml"
    path.write_text(
        f'[project]\nname = "p"\nlicense-files = ["{pattern}"]\n{rest}',
        encoding="utf-8",
    )
    (root / "p.py").write_bytes(b'"""D."""\n__version__ = "2"\n')
    (root / DEEP).parent.mkdir(parents=True)
    (root / "docs" / "x").mkdir(parents=True)
    (root / "docs" / "x" / "LICENSE").write_bytes(b"")
    return path


@pytest.mark.parametrize(
    ("backend", "version"), [("none", "1"), ("flit", "2"), ("pdm", None)]
)
def test_a_slow_pattern_is_left_unchecked_at_the_limit(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, backend: str, version: str | None
) -> None:
    """Also where the backend's own reader, asked for the version, matches it.
    The two reads of a run say it once, the first that is not quiet."""
    path = _project(tmp_path, FOLDERS, _BACKENDS[backend])
    limit = limit_past(partial(check.check_costly_patterns, _ONE, tmp_path, quiet=True))
    started = time.monotonic()
    with discovery_limit.file_list_limit(limit), discovery_limit.one_run():
        read_pyproject(path, quiet=True)
        assert not caplog.records and discovery_limit.time_allowed().seconds == 0
        metadata, _config = read_pyproject(path)
        read_pyproject(path, quiet=True)
    assert (metadata.name, metadata.version) == ("p", version)
    assert time.monotonic() - started < limit + 30
    said = ["license-files patterns not matched"]
    said += ["version not recorded"] if version is None else []
    assert [r.getMessage().split("cap; ")[1] for r in caplog.records] == said
    assert {getattr(r, CODE_ATTR, None) for r in caplog.records} == {"over-cap"}


#: A pattern of a process of its own, soon matched.
_ONE = {"project": {"license-files": ["**/pyproject.toml"]}}


@pytest.mark.parametrize("backend", ["flit", "pdm"])
def test_the_backends_version_is_the_same_beside_a_costly_pattern(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, backend: str
) -> None:
    found = []
    for name, pattern in (("own", "**/p.py"), ("here", "p.py")):
        (tmp_path / name).mkdir()
        path = _project(tmp_path / name, pattern, _BACKENDS[backend])
        metadata, _config = read_pyproject(path)
        found.append((metadata.version, metadata.provenance["version"]))
    assert found[0] == found[1] and found[0][0] == "2" and not caplog.records


@pytest.mark.parametrize("quiet", [False, True])
def test_a_costly_pattern_is_refused_as_any_other_is(
    tmp_path: Path, quiet: bool
) -> None:
    """With the text the library gives for one matched in this process, by a
    quiet read too, which may be the only one of a command."""
    texts = []
    for name, pattern in (("own", "**/none.x"), ("here", "none.x")):
        root = tmp_path / name
        root.mkdir()
        path = _project(root, pattern)
        with pytest.raises(CodedValueError) as raised:
            read_pyproject(path, quiet=quiet)
        texts.append(str(raised.value).replace(str(root), "").replace("**/", ""))
    assert "must match at least one file" in texts[0] and texts[0] == texts[1]


@pytest.mark.parametrize(
    "rest",
    [
        _STATIC,
        _BACKENDS["flit"],
        _BACKENDS["pdm"],
        'version = "1"\nlicense = {text = "MIT"}\n',
        'license = {text = "MIT"}\n' + _BACKENDS["flit"],
        'version = "1"\nrequires-python = "x"\n',
        'version = "1"\nurls = {x = 1}\n',
        "scripts = 1\n" + _BACKENDS["flit"],
        "readme = 1\n" + _BACKENDS["flit"],
    ],
    ids=[
        "static",
        "flit",
        "pdm",
        "licence-table",
        "flit-licence-table",
        "bad-before",
        "bad-after",
        "flit-bad-after",
        "flit-bad-before",
    ],
)
@pytest.mark.parametrize(
    "pattern",
    # The third is no path, the last two are none that pathlib takes.
    ["none.x", "../p.py", "p.py\\u0000", "", "."],
    ids=["no-match", "parent", "nul", "empty", "here"],
)
def test_a_refused_pattern_is_said_as_where_no_process_matches_it(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    pattern: str,
    rest: str,
) -> None:
    """The same lines in the same order, whatever else is wrong."""
    path = _project(tmp_path, pattern, rest)
    said = []
    for costly in (False, True):
        monkeypatch.setattr(check, "_is_costly", lambda _pattern, is_=costly: is_)
        caplog.clear()
        with pytest.raises(CodedValueError) as raised:
            read_pyproject(path)
        said.append([*(r.getMessage() for r in caplog.records), str(raised.value)])
    assert said[0] == said[1]


@pytest.mark.parametrize("costly", [False, True])
def test_a_pattern_that_only_flit_refuses_is_flits_to_say(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    costly: bool,
) -> None:
    path = _project(tmp_path, "p+.py", _BACKENDS["flit"])
    (tmp_path / "p+.py").write_bytes(b"")
    monkeypatch.setattr(check, "_is_costly", lambda _pattern: costly)
    metadata, _config = read_pyproject(path)
    assert metadata.version is None
    record = caplog.records[0]
    assert "'p+.py'. Pattern contains invalid characters" in record.getMessage()


def test_a_costly_pattern_that_matches_is_accepted_in_silence(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    metadata, _config = read_pyproject(_project(tmp_path, "**/LICENSE"))
    assert metadata.name == "p" and not caplog.records


@pytest.mark.parametrize(
    ("pattern", "calls"),
    [
        ("LICEN[CS]E*", 0),
        ("docs/*.t*", 0),
        ("**/LICENSE", 1),
        ("*/*/LICENSE", 1),
        ("a*\\b*", 1),
        ("[ab]/[cd]", 1),
        ("*a*a*", 1),
        ("a" * 256, 0),
        ("a" * 257, 1),
    ],
    ids=[
        "usual",
        "folder",
        "recursive",
        "two-levels",
        "backslash",
        "brackets",
        "stars",
        "longest",
        "too-long",
    ],
)
def test_only_a_pattern_that_may_take_long_has_its_own_process(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pattern: str, calls: int
) -> None:
    call = create_autospec(call_in_own_process, return_value=[None, None])
    monkeypatch.setattr(check, "call_in_own_process", call)
    data = {"project": {"license-files": [pattern]}}
    given, refused = check.check_costly_patterns(data, tmp_path, quiet=False)
    assert call.call_count == calls and refused is None
    assert given["project"]["license-files"] == ([] if calls else [pattern])
    assert data == {"project": {"license-files": [pattern]}}
    with discovery_limit.one_run():  # one check for the reads of a run
        for quiet in (True, False):
            check.check_costly_patterns(data, tmp_path, quiet=quiet)
    assert call.call_count == 2 * calls


def test_other_patterns_in_a_run_are_matched_anew(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    call = create_autospec(
        call_in_own_process,
        side_effect=lambda _name, asked, *_args, **_kw: [asked["patterns"][0], None],
    )
    monkeypatch.setattr(check, "call_in_own_process", call)
    refused = []
    with discovery_limit.one_run():
        for pattern in ("**/a", "**/b"):
            data = {"project": {"license-files": [pattern]}}
            refused.append(check.check_costly_patterns(data, tmp_path, quiet=False)[1])
    assert [str(one.error) for one in refused if one] == ["**/a", "**/b"]


def test_a_list_that_is_not_all_text_is_left_to_the_reader(tmp_path: Path) -> None:
    data = {"project": {"license-files": ["**/a", 1]}}
    assert check.check_costly_patterns(data, tmp_path, quiet=False) == (data, None)


@pytest.mark.parametrize(("many", "calls"), [(64, 0), (65, 1)], ids=["at", "over"])
def test_many_patterns_have_their_own_process(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, many: int, calls: int
) -> None:
    call = create_autospec(call_in_own_process, return_value=[None, None])
    monkeypatch.setattr(check, "call_in_own_process", call)
    data = {"project": {"license-files": ["LICENSE"] * many}}
    check.check_costly_patterns(data, tmp_path, quiet=False)
    assert call.call_count == calls


@pytest.mark.parametrize(
    ("error", "code", "kept"),
    [
        (NotStartedError("no"), "file-discovery-unsafe", True),
        (ProcessEndedError("ended"), "file-discovery-unusable", False),
    ],
    ids=["not-started", "no-answer"],
)
def test_without_a_process_or_an_answer_a_line_says_so(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    error: Exception,
    code: str,
    kept: bool,
) -> None:
    call = create_autospec(call_in_own_process, side_effect=error)
    monkeypatch.setattr(check, "call_in_own_process", call)
    data = {"project": {"license-files": ["**/x"]}}
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        given, refused = check.check_costly_patterns(data, tmp_path, quiet=False)
    assert refused is None and (given is data) is kept
    assert [getattr(r, CODE_ATTR) for r in caplog.records] == [code]


@pytest.mark.parametrize("part", ["*", "[", "a/", "\\", "?/"])
def test_whether_a_pattern_is_costly_takes_linear_time(part: str) -> None:
    is_costly = check._is_costly  # pylint: disable=protected-access
    assert_linear_time(is_costly, lambda n: part * (n // len(part)))
