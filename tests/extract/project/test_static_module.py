# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``attr:`` directive reads what setuptools reads without an import:
the same assignment of the same module file, and no version where setuptools
would run the module.

See also: test_package_dir.py (where the module is), test_setup_cfg_directives.py
(``file:``) and test_unresolved_version.py (the line that says a version is not read).
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any

import pytest
from packaging.version import Version
from setuptools.command.egg_info import egg_info
from setuptools.config import expand
from setuptools.discovery import find_package_path
from setuptools.dist import Distribution

from pitloom.extract.project import _setup_cfg_directives
from pitloom.extract.project._package_dir import PackageDirs
from pitloom.extract.project._setup_cfg_directives import resolve_attr_directive
from pitloom.extract.project._static_module import module_files, static_version
from tests._bounded import run_bounded, run_bounded_in_child

pytestmark = pytest.mark.platform

_CLAIM = (
    "Source: {} | Kind: package-file | Location: __version__ | "
    "Asserter: originator | Method: parsed | Technique: module-attribute | "
    "Basis: declared"
)
_FLAT = PackageDirs([{}])
_REAL = "__version__ = '1.0.0'\n"
_DECOY = "__version__ = '9.9.9'\n"


@pytest.mark.parametrize(
    ("source", "version"),
    [
        pytest.param(f'"""Use:\n\n{_DECOY}"""\n{_REAL}', "1.0.0", id="docstring"),
        pytest.param(f"def f():\n    {_DECOY}{_REAL}", "1.0.0", id="function"),
        pytest.param(f"class C:\n    {_DECOY}{_REAL}", "1.0.0", id="class"),
        pytest.param(f"if True:\n    {_DECOY}{_REAL}", "1.0.0", id="block"),
        pytest.param(_REAL + _DECOY, "1.0.0", id="first-of-two"),
        pytest.param(f"o.{_DECOY}{_REAL}", "1.0.0", id="attribute-target"),
        pytest.param(
            f"a, __version__ = 1, '9.9.9'\n{_REAL}", "1.0.0", id="unpacked-target"
        ),
        pytest.param("__version__ = (\n    '1.0'\n)\n", "1.0", id="parenthesised"),
        pytest.param("__version__ = \\\n    '1.0'\n", "1.0", id="backslash"),
        pytest.param("x = 1; __version__ = '1.0'\n", "1.0", id="after-semicolon"),
        pytest.param("__version__: str\n__version__: str = '1.0'", "1.0", id="noted"),
        pytest.param("version = __version__ = '1.0'\n", "1.0", id="chained"),
        pytest.param("__version__ = '1.' '0'\n", "1.0", id="joined-strings"),
        pytest.param("__version__ = (1, 2, 'rc1')\n", "1.2.rc1", id="tuple"),
        pytest.param("__version__ = [1, 2.5]\n", "1.2.5", id="list"),
        pytest.param("__version__ = 1.0\n", "1.0", id="float"),
        pytest.param("__version__ = 0\n", "0", id="zero"),
        pytest.param("__version__ = 'v1.0-1'\n", "v1.0-1", id="not-normalised"),
        pytest.param(f"p = '\\d'\n{_REAL}", "1.0.0", id="invalid-escape"),
        pytest.param(f"__version__ = '1.0'{' ' * 300}# a\n", "1.0", id="long-line"),
        pytest.param(b"\xef\xbb\xbf__version__ = '1.0'\n", "1.0", id="bom"),
        pytest.param(
            b"# coding: latin-1\nn = '\xe9'\n__version__ = '1.0'\n", "1.0", id="latin-1"
        ),
    ],
)
@pytest.mark.filterwarnings("ignore:.*invalid escape:SyntaxWarning")
@pytest.mark.filterwarnings("ignore:.*invalid escape:DeprecationWarning")
def test_an_attribute_is_read_as_setuptools_reads_it(
    tmp_path: Path, source: str | bytes, version: str
) -> None:
    data = source if isinstance(source, bytes) else source.encode()
    (tmp_path / "m.py").write_bytes(data)
    found = resolve_attr_directive("m.__version__", tmp_path, "t", _FLAT)
    assert found == (version, _CLAIM.format("m.py"))
    assert expand.version(expand.read_attr("m.__version__", {}, tmp_path)) == version


@pytest.mark.parametrize(
    "source",
    [
        pytest.param("__version__ = str(1)\n", id="call"),
        pytest.param(f"__version__ = str(1)\n{_DECOY}", id="call-then-literal"),
        pytest.param(f"try:\n    {_DECOY}except E:\n    {_DECOY}", id="try-only"),
        pytest.param(f"if a:\n    {_DECOY}", id="block-only"),
        pytest.param(f'"""{_DECOY}"""\n', id="docstring-only"),
        pytest.param("__version__: str\n", id="no-value"),
        pytest.param("__version__ += '9'\n", id="augmented"),
        pytest.param("__version__ = f'9'\n", id="f-string"),
        pytest.param("__version__ = {[]: 1}\n", id="unhashable-key"),
        # setuptools joins the keys; not read here.
        pytest.param("__version__ = {'9': 1}\n", id="dict"),
        # Literals of which setuptools makes text that no build accepts.
        pytest.param("__version__ = None\n", id="none"),
        pytest.param("__version__ = True\n", id="true"),
        pytest.param("__version__ = -1\n", id="negative"),
        pytest.param("__version__ = 'dev'\n", id="no-version"),
        pytest.param("__version__ = ' 1.0 '\n", id="spaces-around"),
        pytest.param("__version__ = (1, (2, 3))\n", id="nested"),
        pytest.param("__version__ = ' '\n", id="blank"),
        pytest.param("__version__ = ()\n", id="empty"),
        pytest.param("__version__ = 1e999\n", id="infinite"),
        pytest.param(f"__version__ = 0x{'f' * 5000}\n", id="too-many-digits"),
        pytest.param(f"{_DECOY}def f(", id="syntax-error"),
        pytest.param(f"{_DECOY}\0", id="nul"),
        pytest.param("# coding: no-such\n" + _DECOY, id="unknown-coding"),
        pytest.param(f"n = '\udce9'\n{_DECOY}", id="not-utf-8"),
    ],
)
def test_no_version_where_only_an_import_could_tell(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, source: str
) -> None:
    """Silently here: the line that a build is needed is said once every
    source was asked. The next place the module could be is not a source."""
    (tmp_path / "m.py").write_bytes(source.encode("utf-8", "surrogateescape"))
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "m.py").write_text(_DECOY, encoding="utf-8")
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        found = resolve_attr_directive("m.__version__", tmp_path, "t", _FLAT)
    assert found == (None, None)
    assert not caplog.records


@pytest.mark.parametrize(
    ("text", "version"),
    [("1.0 beta", "1.0.beta"), ("1.0?rc1", "1.0-rc1"), ("1.0\n", "1.0")],
    ids=["space", "unsafe", "line-end"],
)
def test_a_text_setuptools_rewrites_is_the_version_it_builds(
    text: str, version: str
) -> None:
    assert static_version(f"v = {text!r}".encode(), "m.py", "v") == version
    dist = Distribution({"name": "m"})
    dist.metadata.version = text
    command: Any = egg_info(dist)
    assert command.tagged_version() == str(Version(version))


def test_no_file_is_named_like_a_directory(tmp_path: Path) -> None:
    """setuptools asks for a regular file: the next name is looked at."""
    (tmp_path / "m.py").mkdir()
    (tmp_path / "m").mkdir()
    (tmp_path / "m" / "__init__.py").write_text(_REAL, encoding="utf-8")
    found = resolve_attr_directive("m.__version__", tmp_path, "t", _FLAT)
    assert found == ("1.0.0", _CLAIM.format("m/__init__.py"))
    assert expand.read_attr("m.__version__", {}, tmp_path) == "1.0.0"


@pytest.mark.parametrize("key", ["", "a.a", "b"])
def test_a_long_module_name_is_split_once(key: str) -> None:
    """A directive may be as long as its file; not one prefix at a time."""
    module = ".".join(["a"] * 500_000)
    first, _ = run_bounded(lambda: list(module_files(module, {key: "lib"})))
    assert first.startswith("a/a/" if key == "b" else "lib/a/")


@pytest.mark.parametrize("module", ["a.b.c", "a", "a..b", ".a", "__init__"])
@pytest.mark.parametrize(
    "package_dir",
    [
        {"": "lib"},
        {"": "root/nested/"},
        {"": "."},
        {"": "/lib"},
        {"a": "lib/x"},
        {"a": "lib/x", "a.b": "y", "": "src"},
        {"a.b.c": "z"},
        {"other": "lib"},
        {"a": ""},
        {"a.": "x", "a.b.": "y", "ab": "z"},
    ],
    ids=lambda folders: ",".join(f"{k}={v}" for k, v in folders.items()),
)
def test_a_module_is_looked_for_where_setuptools_looks(
    tmp_path: Path, module: str, package_dir: dict[str, str]
) -> None:
    """Pitloom's lookup and setuptools' own, on one table."""
    start = find_package_path(module, package_dir, str(tmp_path))
    expected = [f"{start}.py", os.path.join(start, "__init__.py")]
    ours = [str(tmp_path / name) for name in module_files(module, package_dir)]
    assert ours == [str(Path(path)) for path in expected]


def test_a_package_dir_out_of_the_project_is_not_followed(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    root = tmp_path / "p"
    root.mkdir()
    (tmp_path / "m.py").write_text(_DECOY, encoding="utf-8")
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        found = resolve_attr_directive(
            "m.__version__", root, "t", PackageDirs([{"": ".."}])
        )
    assert found == (None, None)
    (message,) = caplog.messages
    assert "could not read for t; outside the project directory" in message


@pytest.mark.parametrize("over", [0, 1], ids=["at-cap", "over-cap"])
def test_a_module_over_the_cap_is_not_parsed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    over: int,
) -> None:
    cap = len(_REAL)
    monkeypatch.setattr(_setup_cfg_directives, "MAX_LISTED_FILE_BYTES", cap)
    (tmp_path / "m.py").write_bytes((_REAL + "#" * over).encode())
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        found = resolve_attr_directive("m.__version__", tmp_path, "t", _FLAT)
    assert found[0] == (None if over else "1.0.0")
    line = f"FILE=m.py: larger than the {cap}-byte file-directive cap; skipped for t"
    assert caplog.messages == [line] * over


@pytest.mark.parametrize(
    ("source", "over"),
    [
        (f"'{'1' * 256}'", 0),
        (f"'{'1' * 257}'", 1),
        (f"({'1,' * 128}10)", 1),  # 258 with its dots
    ],
    ids=["at-cap", "over-cap", "tuple-over-cap"],
)
def test_a_version_over_the_cap_is_not_read(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, source: str, over: int
) -> None:
    (tmp_path / "m.py").write_text(f"__version__ = {source}\n", encoding="utf-8")
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        found = [  # said once
            resolve_attr_directive("m.__version__", tmp_path, "t", _FLAT)[0]
            for _ in range(2)
        ]
    assert found == [None if over else "1" * 256] * 2
    line = "FILE=m.py: larger than the 256-character attr-version cap; __version__ "
    assert caplog.messages == [f"{line}skipped for t"] * over


@pytest.mark.parametrize(
    "deep",
    [
        ".".join(["a"] * 500_000),
        "-" * 1_000_000 + "1",
        "not " * 250_000 + "1",
        "(" * 500_000 + "1" + ")" * 500_000,
        "+".join(["1"] * 500_000),
        "a" + "()" * 500_000,
        "'" + "1" * 1_000_000 + "'",
    ],
    ids="attributes minus not brackets sum calls long-text".split(),
)
@pytest.mark.parametrize("assigned", [True, False], ids=["value", "elsewhere"])
def test_a_deep_or_large_module_never_ends_the_run(
    tmp_path: Path, deep: str, assigned: bool
) -> None:
    """Just under the cap, in the version or in another statement, on every
    Python (3.10 checks no depth: a stack overflow there). In a child, so a
    crash fails the test and not the session. What a parser of one Python can
    hold and another cannot is a version or none, never another version."""
    text = f"{'__version__' if assigned else 'x'} = {deep}\n__version__ = '7'\n"
    assert len(text) < _setup_cfg_directives.MAX_LISTED_FILE_BYTES
    (tmp_path / "m.py").write_text(text, encoding="utf-8")
    target = f"{resolve_attr_directive.__module__}:{resolve_attr_directive.__name__}"
    version, _ = run_bounded_in_child(target, "m.__version__", tmp_path, "t", _FLAT)
    if assigned:
        assert version is None
    else:
        assert version in (None, "7")


def test_a_value_too_deep_to_evaluate_is_the_parsers_limit() -> None:
    """A tree the parser made, deeper than ``literal_eval`` can go, is not
    the same as no literal: the caller says which."""
    with pytest.raises((RecursionError, MemoryError)):
        run_bounded_in_child(
            f"{static_version.__module__}:{static_version.__name__}",
            b"v = " + b"-" * 200_000 + b"1\n",
            "m.py",
            "v",
        )
