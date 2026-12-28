# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A project's own Python is parsed where a deep expression cannot end the
process: on a thread with room on a Python that checks no depth, in place on
any other.

See also: :mod:`tests.extract.scanner.test_usage_parse` (the stack's size).
"""

# pylint: disable=missing-function-docstring,protected-access

from __future__ import annotations

import ast
import threading
from contextvars import ContextVar
from functools import partial
from pathlib import Path

import pytest

from pitloom.core._models_wheel_setuptools import _setup_py_packaging_kwargs
from pitloom.extract import python_parse
from pitloom.extract._usage_parse import CHECKS_DEPTH
from pitloom.extract.project._unresolved_version import setuptools_version_setting
from pitloom.extract.project.flit import resolve_flit_dynamic_metadata
from pitloom.extract.project.setuptools_py import read_setup_py
from pitloom.extract.python_parse import (
    parse_source,
    python_limit,
    with_room_to_parse,
    with_room_to_parse_files,
)

pytestmark = pytest.mark.platform  # threads, stacks and files

_LONG = 2049
_VARIABLE: ContextVar[str] = ContextVar("_VARIABLE", default="unset")


@pytest.mark.parametrize(
    ("size", "checks_depth", "in_place"),
    [(2048, False, True), (_LONG, False, False), (10**9, True, True)],
    ids=["short", "long", "checked-depth"],
)
def test_a_thread_is_used_only_where_the_stack_could_overflow(
    size: int, checks_depth: bool, in_place: bool
) -> None:
    ran = with_room_to_parse(threading.get_ident, size, checks_depth=checks_depth)
    assert (ran == threading.get_ident()) is in_place


def test_the_callers_context_and_errors_cross_the_thread() -> None:
    token = _VARIABLE.set("caller's")
    try:
        assert with_room_to_parse(_VARIABLE.get, _LONG, checks_depth=False) == (
            "caller's"
        )
    finally:
        _VARIABLE.reset(token)
    with pytest.raises(SyntaxError):
        with_room_to_parse(lambda: ast.parse("("), _LONG, checks_depth=False)


def test_a_text_no_stack_fits_is_refused_unparsed() -> None:
    ran: list[None] = []
    with pytest.raises(MemoryError):
        with_room_to_parse(partial(ran.append, None), 10**8, checks_depth=False)
    assert not ran


def test_the_largest_file_decides(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked: list[int] = []

    def noted(call: object, size: int) -> str:
        del call
        asked.append(size)
        return "made"

    monkeypatch.setattr(python_parse, "with_room_to_parse", noted)
    small, large = tmp_path / "a.py", tmp_path / "b.py"
    small.write_bytes(b"x")
    large.write_bytes(b"xyz")
    files = [large, tmp_path / "absent.py", small]
    assert with_room_to_parse_files(str, files) == "made"
    assert with_room_to_parse_files(str, []) == "made"
    assert asked == [3, 0]


def test_bytes_keep_their_coding_line() -> None:
    tree = parse_source(b"# coding: latin-1\nx = '\xe9'\n", "m.py")
    assert ast.literal_eval(tree.body[0].value) == "\xe9"  # type: ignore[attr-defined]


#: Deep enough to end a Python 3.10 process, which later ones refuse.
_DEEP = "x = a" + ".f()" * 60_000 + "\n"


def test_a_deep_setup_py_ends_no_process(tmp_path: Path) -> None:
    path = tmp_path / "setup.py"
    path.write_text(f"from setuptools import setup\n{_DEEP}setup(name='demo')\n")
    try:
        assert read_setup_py(tmp_path)[0].name == "demo"
    except ValueError as exc:
        assert "setup.py" in str(exc)
    _setup_py_packaging_kwargs(path)


def test_a_deep_setup_py_asked_for_its_version_setting_ends_no_process(
    tmp_path: Path,
) -> None:
    path = tmp_path / "setup.py"
    path.write_text(f"{_DEEP}setup(use_scm_version=True)\n")
    found = setuptools_version_setting(tmp_path, None, cfg_directive=False)
    # a Python that checks the depth refuses the file
    refused = CHECKS_DEPTH and found is None
    assert refused or found == (str(path), "setup(use_scm_version=...)")


@pytest.mark.parametrize(
    "error", [ValueError("null"), RecursionError(), MemoryError(), SyntaxError("x")]
)
def test_packaging_arguments_are_none_when_the_parse_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    def refuse(*_: object) -> ast.Module:
        raise error

    path = tmp_path / "setup.py"
    path.write_text("setup(packages=['a'])\n")
    assert _setup_py_packaging_kwargs(path) is not None
    monkeypatch.setattr(python_parse, "parse_source", refuse)
    assert _setup_py_packaging_kwargs(path) is None


def test_a_deep_flit_module_ends_no_process(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["flit_core"]\n'
        'build-backend = "flit_core.buildapi"\n'
        '[project]\nname = "demo"\ndynamic = ["version", "description"]\n'
    )
    (tmp_path / "demo.py").write_text(f'"""D."""\n__version__ = "1.2"\n{_DEEP}')
    project = tmp_path / "pyproject.toml"
    found = resolve_flit_dynamic_metadata(project, ["version"], quiet=True)
    assert found.get("version", ("1.2",))[0] == "1.2"


@pytest.mark.parametrize(
    ("text", "size"),
    [
        ("x = '" + "Ab9_" * 100 + "'", 14),
        ("f()." * 100, 400),
        ("exactly8 ninechars", 17),
    ],
    ids=["embedded-file", "chain", "boundary"],
)
def test_a_long_word_asks_for_no_more_stack(
    monkeypatch: pytest.MonkeyPatch, text: str, size: int
) -> None:
    """A flat text too large for any stack, such as one that holds a file in
    base64, was refused on Python 3.10."""
    monkeypatch.setattr(python_parse, "CHECKS_DEPTH", False)
    assert python_parse._nesting_size(text) == len(text)
    monkeypatch.setattr(python_parse, "fits_a_stack", lambda _size: False)
    assert python_parse._nesting_size(text) == size
    assert python_parse._nesting_size(text.encode()) == size
    monkeypatch.setattr(python_parse, "CHECKS_DEPTH", True)
    assert python_parse._nesting_size(text) == len(text)


def test_a_large_file_is_measured_by_its_words(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "m.py"
    path.write_bytes(b"x" * 5000)
    asked: list[int] = []
    monkeypatch.setattr(python_parse, "CHECKS_DEPTH", False)
    monkeypatch.setattr(python_parse, "fits_a_stack", lambda size: size < 5000)
    monkeypatch.setattr(
        python_parse, "with_room_to_parse", lambda _call, size: asked.append(size)
    )
    with_room_to_parse_files(str, [path])
    assert asked == [8]


@pytest.mark.parametrize(
    ("head", "cut"),
    [
        (b"# -*- coding: UTF-8 -*-\n", True),
        (b"#!/usr/bin/python\n# coding=latin-1\n", True),
        (b"\n\n# coding: utf-7\n", True),
        (b"# coding: utf-7\n", False),
        (b"\r\n# coding=UTF-7\n", False),
        (b"#\r# vim: fileencoding=utf-7\r", False),
        (b"# coding: utf-8 coding: utf-7\n", False),
    ],
)
def test_a_word_is_cut_only_where_it_is_read_as_written(
    monkeypatch: pytest.MonkeyPatch, head: bytes, cut: bool
) -> None:
    """``AC4AYQAu`` is ``.a.`` in UTF-7: one long word may nest."""
    monkeypatch.setattr(python_parse, "CHECKS_DEPTH", False)
    monkeypatch.setattr(python_parse, "fits_a_stack", lambda _size: False)
    source = head + b"a" * 5000
    assert (python_parse._nesting_size(source) < 100) is cut


@pytest.mark.parametrize(
    ("source", "said"),
    [
        ("x = " + "(" * 300 + "1" + ")" * 300, "nested too deeply"),
        ("".join(" " * n + "if x:\n" for n in range(150)), "nested too deeply"),
        ("x = " + "-" * 100_000 + "1", "nested too deeply"),
        ("x = " + "9" * 5_000, "an integer of too many digits"),
        ("x = f'{" + "(" * 250 + "1" + ")" * 250 + "}'", "nested too deeply"),
        ("x = f'{1:" + "{1:" * 200 + "}" * 200 + "}'", "nested too deeply"),
        ("x = (", None),
        (b"# coding: set_int_max_str_digits\n", None),
        ("raise 'too many nested parentheses' 1", None),
        ("x = 1\0", None),
    ],
    ids=[
        "brackets",
        "blocks",
        "signs",
        "digits",
        "f-string-brackets",
        "f-string-specs",
        "syntax",
        "codec",
        "quoted",
        "nul",
    ],
)
def test_a_limit_of_the_parser_is_no_fault_of_the_text(
    source: str | bytes, said: str | None
) -> None:
    """What this Python raises, not a stand-in: its text is what is told."""
    with pytest.raises(
        (SyntaxError, ValueError, RecursionError, MemoryError)
    ) as raised:
        parse_source(source, "setup.py")
    limit = python_limit(raised.value)
    assert (limit is None) if said is None else (said in str(limit))
