# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The source outcomes of the usage scan: which script, which cause, which
models, how many.

See also: tests/assemble/test_usage_scan_outcomes.py (in an SBOM).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import errno
import io
from collections.abc import Callable, Iterable
from contextlib import AbstractContextManager
from pathlib import Path
from typing import IO

import pytest

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo, AiModelMetadata
from pitloom.core.clone_mark import reading_remote_clone
from pitloom.core.project import ProjectFile
from pitloom.core.source_path import SourceNames
from pitloom.extract._format_only import source_outcome
from pitloom.extract._model_licence_conflict import leaves_open
from pitloom.extract._usage_match import MAX_TEMPLATE_CHARS
from pitloom.extract.scan_candidates import UsageSource
from pitloom.extract.scanner import attach_usage_references
from pitloom.extract.scanner_project import project_sources

pytestmark = pytest.mark.platform  # paths, and what a system refuses

_MIB = 1024 * 1024
_BYTES = f"Note: usage scan, byte limit {_MIB}"
_REFUSED = (
    "Outcome: refused | Reason: over-reader-model-limit | Reason-Class: limit | "
    + _BYTES
)
_MALFORMED = (
    "Outcome: failed | Reason: source-malformed | Reason-Class: fault | "
    "Note: usage scan"
)
_UNREADABLE = _MALFORMED.replace("source-malformed", "file-unreadable")
_PARTIAL = (
    "Outcome: partial | Reason: over-reader-field-limit | Reason-Class: limit | "
    f"Note: usage scan template, character limit {MAX_TEMPLATE_CHARS}"
)
_BIG = b"#" * (_MIB + 1)
_TEMPLATES = (
    "# a.onnx\nA = '"
    + "%d/" * 1300
    + "'\n"
    # each a new template of 3,901 characters or more
    + "".join(f"print((A + '{n}') % 1)\n" for n in range(270))
).encode()


def _meta(name: str) -> AiModelMetadata:
    info = AiModelFormatInfo(file_name=name, model_format=AiModelFormat.ONNX)
    return AiModelMetadata(format_info=info)


def _source(path: str, data: bytes | Exception = b"\xff") -> UsageSource:
    def _open() -> AbstractContextManager[IO[bytes]]:
        if isinstance(data, Exception):
            raise data
        return io.BytesIO(data)

    return UsageSource(path, f"src/{path}", _open)


def _said(meta: AiModelMetadata) -> list[str]:
    return [cm.outcome_string(one) for one in meta.source_outcome]


def _scan(
    sources: Iterable[UsageSource], names: Iterable[str] = ("a.onnx",)
) -> list[list[str]]:
    models = [_meta(name) for name in names]
    attach_usage_references(models, sources)
    return [_said(meta) for meta in models]


@pytest.mark.parametrize(
    ("data", "expected", "on_every_model"),
    [
        pytest.param(_BIG, _REFUSED, True, id="over-file-cap"),
        pytest.param(b"#" * _MIB, None, True, id="at-file-cap"),
        pytest.param(b"# a.onnx \xff", _MALFORMED, True, id="not-utf8"),
        pytest.param(
            PermissionError(errno.EACCES, "denied"), _UNREADABLE, True, id="refused"
        ),
        pytest.param(OSError("bad member"), _MALFORMED, True, id="broken-archive"),
        pytest.param(
            FileNotFoundError(errno.ENOENT, "gone"), None, True, id="vanished"
        ),
        pytest.param(b"open('a.onnx'", _MALFORMED, False, id="not-parsed"),
        pytest.param(b"open('x.onnx'", None, False, id="not-parsed-none-named"),
        pytest.param(_TEMPLATES, _PARTIAL, False, id="over-template-cap"),
        pytest.param(b"open('a.onnx')", None, False, id="read"),
    ],
)
def test_a_script_not_read_in_full_is_an_outcome_of_the_models_it_may_use(
    data: bytes | Exception, expected: str | None, on_every_model: bool
) -> None:
    """A script whose text was read: only of a model it names."""
    named, other = _scan([_source("p/s.py", data)], ("a.onnx", "b.onnx"))
    line = f"Source: src/p/s.py | Kind: artifact-content | {expected}"
    wanted = [line] if expected else []
    assert named == wanted
    assert other == (wanted if on_every_model else [])


def test_a_path_not_followed_for_its_template_leaves_the_outcome_only() -> None:
    """The model is one the script may use, not one it is known to write."""
    meta = _meta("a.onnx")
    path = b"open('other/%s' % 'x' + '/a.onnx', 'wb')\n"
    attach_usage_references([meta], [_source("p/s.py", path + _TEMPLATES)])
    assert not meta.usage_files
    assert _said(meta) == [f"Source: src/p/s.py | Kind: artifact-content | {_PARTIAL}"]


def test_a_file_not_of_lower_case_py_has_none() -> None:
    assert _scan([_source("p/RUN.PY", _BIG)]) == [[]]


def test_a_model_with_no_file_name_was_not_looked_for() -> None:
    meta = AiModelMetadata(
        format_info=AiModelFormatInfo(model_format=AiModelFormat.ONNX)
    )
    attach_usage_references([meta], [_source("p/s.py")])
    assert not meta.source_outcome


def test_the_outcomes_follow_those_of_the_model_by_the_text_of_the_path() -> None:
    """Causes and models in any order; a capital sorts before a lower case, and
    ``-`` before ``/``, on every system."""
    meta = _meta("a.onnx")
    own = source_outcome("a.onnx", cm.OUTCOME_FAILED, "no-reader")
    meta.source_outcome.append(own)
    names = ["p/b.py", "p-q/c.py", "p/B.py", "p/a.py"]
    data = [b"open('a.onnx'", _BIG, b"\xff", _BIG]
    attach_usage_references(
        [meta], [_source(n, d) for n, d in zip(names, data, strict=True)]
    )
    assert meta.source_outcome[0] == own
    assert [one.source.label for one in meta.source_outcome[1:]] == [
        "src/p-q/c.py",
        "src/p/B.py",
        "src/p/a.py",
        "src/p/b.py",
    ]


@pytest.mark.parametrize("more", [0, 1, 990])
def test_ten_scripts_of_one_cause_and_the_number_of_the_others(more: int) -> None:
    """The not decoded and the not parsed are one cause, counted together for
    the model that the latter name."""
    count = 10 + more
    sources = [
        _source(f"p/{n:03}.py", b"\xff" if n % 2 else b"open('a.onnx'")
        for n in reversed(range(count))
    ]
    sources.append(_source("p/big.py", _BIG))
    named, other = _scan(sources, ("a.onnx", "b.onnx"))
    *first, last, big = named
    assert big.endswith(_BYTES)  # a cause of its own, with its own ten
    assert all(line.endswith("Note: usage scan") for line in first)
    assert [line.split(" ")[1] for line in (*first, last)] == [
        f"src/p/{n:03}.py" for n in range(10)
    ]
    tail = {0: "", 1: "; 1 more file", 990: "; 990 more files"}[more]
    assert last.endswith("Note: usage scan" + tail)
    odd = count // 2
    assert len(other) == min(odd, 10) + 1
    assert ("more" in "".join(other)) == (odd > 10)


def test_a_file_the_package_holds_twice_is_one_outcome() -> None:
    twice = [
        UsageSource(name, "src/s.py", lambda: io.BytesIO(_BIG))
        for name in ("a/s.py", "b/s.py")
    ]
    ((line,),) = _scan(twice)
    assert line == f"Source: src/s.py | Kind: artifact-content | {_REFUSED}"


@pytest.mark.parametrize(
    "name",
    ["a|b.py", "a;b.py", "a\nOutcome: used.py", "https:/me:S3cr3tPw@h.example/s.py"],
    ids=["bar", "semicolon", "line-break", "credential"],
)
def test_a_script_name_is_written_as_that_of_a_model_file(name: str) -> None:
    """One builder and one encoder: no name forges a segment or a line."""
    source = UsageSource(name, name, lambda: io.BytesIO(b"\xff"))
    ((line,),) = _scan([source])
    model = source_outcome(name, cm.OUTCOME_FAILED, "source-malformed")
    assert line == cm.outcome_string(model) + " | Note: usage scan"
    parsed = cm.parse_outcome_string(line)
    assert parsed.outcome is not None and not parsed.problems
    assert (parsed.outcome.outcome, parsed.outcome.reason) == (
        cm.OUTCOME_FAILED,
        "source-malformed",
    )
    assert "\n" not in line


def test_the_note_of_the_container_comes_first() -> None:
    source = UsageSource(
        "p/s.py",
        "p/s.py",
        lambda: io.BytesIO(b"\xff"),
        lambda: SourceNames("q/s.py", "q/S.py"),
        "x.whl",
        "wheel name, character limit 255",
    )
    ((line,),) = _scan([source])
    assert line.startswith("Source: q/s.py | ")
    assert "Listed: q/S.py" in line and "Container: x.whl" in line
    assert line.endswith("Note: wheel name, character limit 255; usage scan")


def _in_clone(root: Path, scan: Callable[[], str]) -> str:
    with reading_remote_clone(str(root), url="https://h.example/o/r"):
        return scan()


@pytest.mark.parametrize("clone", [False, True], ids=["local", "clone"])
def test_the_path_in_the_project_or_the_repository(tmp_path: Path, clone: bool) -> None:
    project = tmp_path / "sub"
    (project / "src").mkdir(parents=True)
    (project / "src" / "s.py").write_bytes(b"\xff")

    def scan() -> str:
        files = [ProjectFile("src/s.py", "s.py")]
        ((line,),) = _scan(project_sources(project, files))
        return line

    line = _in_clone(tmp_path, scan) if clone else scan()
    held = " | Container: https://h.example/o/r" if clone else ""
    path = "sub/src/s.py" if clone else "src/s.py"
    assert line == f"Source: {path} | Kind: artifact-content{held} | {_MALFORMED}"


@pytest.mark.parametrize("data", [_BIG, b"\xff", _TEMPLATES, OSError(errno.EIO, "x")])
@pytest.mark.parametrize("declares", [True, False])
def test_none_keeps_a_licence_open(data: bytes | Exception, declares: bool) -> None:
    meta = _meta("a.onnx")
    attach_usage_references([meta], [_source("LICENSE.py", data)])
    (outcome,) = meta.source_outcome
    assert not leaves_open(outcome, declares=declares)
