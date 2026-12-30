# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``attr:`` directive reads what setuptools reads without an import:
the same assignment of the same module file, and no version where setuptools
would run the module.

See also: test_setup_cfg_directives.py (``file:``) and
test_unresolved_version.py (the line that says a version is not read).
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

import pytest
from setuptools.config import expand
from setuptools.discovery import find_package_path

from pitloom.extract.project import _setup_cfg_directives, read_project
from pitloom.extract.project._setup_cfg_directives import resolve_attr_directive
from pitloom.extract.project._static_module import module_files, static_version
from tests._bounded import run_bounded_in_child

pytestmark = pytest.mark.platform

_CLAIM = (
    "Source: {} | Kind: package-file | Location: __version__ | "
    "Asserter: originator | Method: parsed | Technique: module-attribute | "
    "Basis: declared"
)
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
        pytest.param(f"p = '\\d'\n{_REAL}", "1.0.0", id="invalid-escape"),
        pytest.param(f"__version__ = '{'1' * 300}'\n", "1" * 300, id="long-line"),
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
    found = resolve_attr_directive("m.__version__", tmp_path, "t", {})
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
        # Literals of which setuptools makes text that is no version.
        pytest.param("__version__ = None\n", id="none"),
        pytest.param("__version__ = True\n", id="true"),
        pytest.param("__version__ = {'9': 1}\n", id="dict"),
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
        found = resolve_attr_directive("m.__version__", tmp_path, "t", {})
    assert found == (None, None)
    assert not caplog.records


@pytest.mark.parametrize("module", ["a.b.c", "a", "__init__"])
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


_CFG = "[metadata]\nname = demo\nversion = attr: {}\n"
_TOML = (
    '[build-system]\nbuild-backend = "setuptools.build_meta"\n'
    '[project]\nname = "demo"\ndynamic = ["version"]\n'
    '[tool.setuptools.dynamic]\nversion = {{attr = "{}"}}\n'
)
_SETUP = "from setuptools import setup\nsetup({})\n"
_V = "pk.__version__"


@pytest.mark.parametrize(
    ("files", "where"),
    [
        pytest.param(
            {"setup.cfg": _CFG.format(_V)}, "pk/__init__.py", id="undeclared-flat"
        ),
        pytest.param(
            {
                "setup.cfg": _CFG.format(_V)
                + "[options]\npackage_dir =\n    = lib\n    other = o\n"
            },
            "lib/pk/__init__.py",
            id="cfg",
        ),
        pytest.param(
            {
                "setup.cfg": _CFG.format("pk.v.__version__")
                + "[options]\npackage_dir = pk=lib/x, =src\n"
            },
            "lib/x/v.py",
            id="cfg-one-package-commas",
        ),
        pytest.param(
            {
                "setup.cfg": _CFG.format(_V) + "[options]\npackage_dir =\n    =src\n",
                "setup.py": _SETUP.format("package_dir={'': 'lib'}"),
            },
            "lib/pk/__init__.py",
            id="setup-py-over-cfg",
        ),
        pytest.param(
            {
                "setup.cfg": _CFG.format(_V) + "[options]\npackage_dir =\n    =lib\n",
                "setup.py": _SETUP.format("package_dir=folders()"),
            },
            "lib/pk/__init__.py",
            id="setup-py-computed-so-cfg",
        ),
        pytest.param(
            {
                "setup.cfg": _CFG.format(_V) + "[options]\npackage_dir =\n    =lib\n",
                "setup.py": "setup(",
            },
            "lib/pk/__init__.py",
            id="setup-py-malformed-so-cfg",
        ),
        pytest.param(
            {
                "pyproject.toml": _TOML.format(_V)
                + '[tool.setuptools]\npackage-dir = {"" = "lib"}\n'
            },
            "lib/pk/__init__.py",
            id="pyproject",
        ),
        pytest.param(
            {
                "pyproject.toml": _TOML.format(_V)
                + '[tool.setuptools]\npackage-dir = {"" = "src"}\n',
                "setup.cfg": "[options]\npackage_dir =\n    =lib\n",
            },
            "lib/pk/__init__.py",
            id="cfg-over-pyproject",
        ),
        pytest.param(
            {
                "pyproject.toml": _TOML.format(_V)
                + '[tool.setuptools]\npackage-dir = {"" = "lib"}\n',
                "setup.cfg": "[options\n",
            },
            "lib/pk/__init__.py",
            id="cfg-malformed-so-pyproject",
        ),
        pytest.param(
            {"setup.cfg": _CFG.format("__version__")}, "__init__.py", id="no-module"
        ),
    ],
)
def test_the_declared_package_dir_says_which_file_is_read(
    tmp_path: Path, files: dict[str, str], where: str
) -> None:
    """Each other place holds a version too, so a wrong one is told."""
    modules = dict.fromkeys(
        (
            f"{at}pk/{name}.py"
            for at in ("", "src/", "lib/")
            for name in ("v", "__init__")
        ),
        _DECOY,
    )
    for name, text in {**modules, **files, where: _REAL}.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    metadata = read_project(tmp_path, quiet=True)[0]
    assert metadata.version == "1.0.0"
    assert metadata.provenance["version"] == _CLAIM.format(where)


def test_a_package_dir_out_of_the_project_is_not_followed(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    root = tmp_path / "p"
    root.mkdir()
    (tmp_path / "m.py").write_text(_DECOY, encoding="utf-8")
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        found = resolve_attr_directive("m.__version__", root, "t", {"": ".."})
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
        found = resolve_attr_directive("m.__version__", tmp_path, "t", {})
    assert found[0] == (None if over else "1.0.0")
    line = f"FILE=m.py: larger than the {cap}-byte file-directive cap; skipped for t"
    assert caplog.messages == [line] * over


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
    version, _ = run_bounded_in_child(target, "m.__version__", tmp_path, "t", {})
    if assigned:
        assert version is None or version == deep.strip("'")
        assert version != "7"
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
