# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An ``attr:`` version is read from the module file setuptools reads, by the
``package_dir`` the project declares or its ``find:`` fills in; none where
only running the project could tell. Each case is read by setuptools too.

See also: test_static_module.py (the value) and
test_unresolved_version.py (the line that says a version is not read).
"""

from __future__ import annotations

import importlib
import os
import sys
from pathlib import Path

import pytest

from pitloom.extract.project import read_project
from tests._bounded import run_bounded

pytestmark = [
    pytest.mark.platform,
    # setuptools on package-dir, and on a module and a package of one name.
    pytest.mark.filterwarnings("ignore::Warning:setuptools"),
]

_HAS_FIFO = hasattr(os, "mkfifo")
_V = "pk.__version__"
_CFG = f"[metadata]\nname = demo\nversion = attr: {_V}\n[options]\n"
_FIND = "packages = find:\n[options.packages.find]\nwhere ="
_HEAD = (
    '[build-system]\nrequires = ["setuptools"]\n'
    'build-backend = "setuptools.build_meta"\n'
    '[project]\nname = "demo"\ndynamic = ["version"]\n'
)
_TOML = (
    f'{_HEAD}[tool.setuptools.dynamic]\nversion = {{attr = "{_V}"}}\n'
    "[tool.setuptools]\n"
)
_LIB = 'package-dir = {"" = "lib"}\n'
_SETUP = "from setuptools import setup, find_packages\n"

_EXTENSION = "from setuptools import Extension\nsetup(ext_modules=[Extension('x', [])])"

_FLAT, _SRC, _LIB_AT = (f"{at}pk/__init__.py" for at in ("", "src/", "lib/"))


def _cfg(options: str = "", setup: str | None = None, toml: str = "") -> dict[str, str]:
    files = {"setup.cfg": _CFG + options}
    if setup is not None:
        files["setup.py"] = _SETUP + setup
    return {**files, "pyproject.toml": toml} if toml else files


def _toml(
    tool: str = "", options: str = "", setup: str | None = None
) -> dict[str, str]:
    files = {"pyproject.toml": _TOML + tool}
    if options:
        files["setup.cfg"] = f"[options]\n{options}"
    return files if setup is None else {**files, "setup.py": _SETUP + setup}


def _write(root: Path, files: dict[str, str], where: str | None) -> None:
    """*files* and a module at each place: ``9.9.9``, but ``1.0.0`` at
    *where*, so a wrong place is told."""
    places = {
        f"{at}pk/{name}.py": "__version__ = '9.9.9'\n"
        for at in ("", "src/", "lib/")
        for name in ("v", "__init__")
    }
    real = {} if where is None else {where: "__version__ = '1.0.0'\n"}
    for name, text in {**places, **files, **real}.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def _setuptools_version(root: Path, monkeypatch: pytest.MonkeyPatch) -> object:
    """The version setuptools gives the project at *root* (a tiny one written
    here), or ``None`` when it fails on it."""
    script = root / "setup.py"
    if not script.exists():
        script.write_text(f"{_SETUP}setup()\n", encoding="utf-8")
    monkeypatch.chdir(root)
    # It would install handlers on the root logger.
    monkeypatch.setattr("setuptools.logging.configure", lambda: None)
    importlib.import_module("setuptools")  # brings its own distutils
    core = importlib.import_module("distutils.core")
    try:
        dist = core.run_setup("setup.py", stop_after="config")
    except (Exception, SystemExit):  # pylint: disable=broad-exception-caught
        return None
    return dist.metadata.version


@pytest.mark.parametrize(
    ("files", "where"),
    [
        pytest.param(_cfg("package_dir =\n    = lib\n    o = o\n"), _LIB_AT, id="cfg"),
        pytest.param(_cfg("package_dir = pk=lib/x, =src\n"), "lib/x.py", id="commas"),
        pytest.param(
            _cfg("package-dir =\n    = lib\n"), _LIB_AT, id="cfg-old-spelling"
        ),
        pytest.param(
            _cfg("package-dir = =src\npackage_dir = =lib\n"), _LIB_AT, id="cfg-twice"
        ),
        pytest.param(
            _cfg("package_dir = =src\n", "setup(package_dir={'': 'lib'})"),
            _LIB_AT,
            id="setup-py-over-cfg",
        ),
        # Not key by key: "pk" of setup.cfg is not kept.
        pytest.param(
            _cfg("package_dir = pk=src/pk\n", "setup(package_dir={'': 'lib'})"),
            _LIB_AT,
            id="setup-py-whole-over-cfg",
        ),
        pytest.param(
            _cfg("package_dir = =lib\n", "setup(package_dir={})"),
            _LIB_AT,
            id="setup-py-empty-so-cfg",
        ),
        pytest.param(
            _cfg("package_dir = =lib\n", "setup(package_dir=None)"),
            _LIB_AT,
            id="setup-py-none-so-cfg",
        ),
        pytest.param(
            _cfg("", "kw = {}\nsetup(package_dir={'': 'lib'}, **kw)"),
            _LIB_AT,
            id="setup-py-declared-and-unpacked",
        ),
        pytest.param(
            _cfg("", "dict(package_dir={'': 'src'})\nsetup(package_dir={'': 'lib'})"),
            _LIB_AT,
            id="setup-py-call-only",
        ),
        pytest.param(_cfg(f"{_FIND} lib\n"), _LIB_AT, id="cfg-find"),
        pytest.param(_cfg(f"{_FIND}\n  lib\n  src\n"), _LIB_AT, id="cfg-find-first"),
        pytest.param(
            _cfg(_FIND.replace("find:", "find_namespace:") + " lib\n"),
            _LIB_AT,
            id="cfg-find-namespace",
        ),
        pytest.param(
            _cfg(f"package_dir = =lib\n{_FIND} src\n"), _LIB_AT, id="cfg-over-find"
        ),
        pytest.param(_cfg(f"{_FIND} .\n"), _FLAT, id="cfg-find-root"),
        pytest.param(_cfg("packages = find:\n"), _FLAT, id="cfg-find-no-where"),
        pytest.param(
            _cfg("packages = pk\n[options.packages.find]\nwhere = lib\n"),
            _FLAT,
            id="cfg-listed-where-unused",
        ),
        pytest.param(
            _cfg(f"{_FIND} lib\n", "setup(packages=['pk'])"),
            _FLAT,
            id="cfg-find-unused-with-setup-py-packages",
        ),
        pytest.param(
            _cfg(f"{_FIND} lib\n", "setup(packages=[])"),
            _LIB_AT,
            id="cfg-find-used-with-empty-packages",
        ),
        # Nothing declared: "src" by itself, unless the packages are listed.
        pytest.param(_cfg(), _SRC, id="undeclared"),
        pytest.param(_cfg("py_modules = pk\n"), _FLAT, id="cfg-py-modules"),
        pytest.param(
            _cfg("", "setup(packages=find_packages() + ['x'])"),
            _FLAT,
            id="setup-py-found-packages",
        ),
        pytest.param(
            _cfg("", _EXTENSION),
            _FLAT,
            id="setup-py-ext-modules",
        ),
        pytest.param(_cfg("", "setup(packages=None)"), _SRC, id="setup-py-no-packages"),
        pytest.param(_toml(), _SRC, id="pyproject-undeclared"),
        pytest.param(_toml('packages = ["pk"]\n'), _FLAT, id="pyproject-packages"),
        pytest.param(_toml('py-modules = ["pk"]\n'), _FLAT, id="pyproject-py-modules"),
        pytest.param(
            _toml("", "", _EXTENSION),
            _SRC,
            id="pyproject-ext-modules",
        ),
        pytest.param(_toml(_LIB), _LIB_AT, id="pyproject"),
        pytest.param(
            _toml('package-dir = {"" = "src"}\n', "package_dir = =lib\n"),
            _LIB_AT,
            id="cfg-over-pyproject",
        ),
        # Key by key here: both apply, whichever file has the most specific.
        pytest.param(
            _toml('package-dir = {pk = "lib/pk"}\n', "package_dir = =src\n"),
            _LIB_AT,
            id="pyproject-key-kept",
        ),
        pytest.param(
            _toml('package-dir = {"" = "src"}\n', "package_dir = pk=lib/pk\n"),
            _LIB_AT,
            id="cfg-key-added",
        ),
        pytest.param(
            _toml('packages.find.where = ["lib"]\n'), _LIB_AT, id="pyproject-find"
        ),
        pytest.param(
            _toml(f'{_LIB}packages.find.where = ["lib"]\n'),
            _LIB_AT,
            id="pyproject-find-as-declared",
        ),
        pytest.param(
            _toml(f'{_LIB}packages.find.where = ["./lib/"]\n'),
            _LIB_AT,
            id="pyproject-find-as-declared-spelled",
        ),
        pytest.param(
            _toml('packages.find.where = ["./"]\n'), _FLAT, id="pyproject-find-root"
        ),
        pytest.param(_toml("packages.find = {}\n"), _FLAT, id="pyproject-find-default"),
        pytest.param(
            _toml('packages.find.where = ["src"]\n', f"{_FIND} lib\n"),
            _LIB_AT,
            id="cfg-find-over-pyproject-find",
        ),
        pytest.param(
            _cfg("package_dir = =lib\n", None, _HEAD), _LIB_AT, id="cfg-of-pyproject"
        ),
        pytest.param(
            _cfg(
                "",
                "class L:\n    def setup(self): pass\n"
                "L().setup()\nsetup(package_dir={'': 'lib'})",
            ),
            _LIB_AT,
            id="py-unrelated-call-first",
        ),
    ],
)
def test_the_module_setuptools_reads_is_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, files: dict[str, str], where: str
) -> None:
    _write(tmp_path, files, where)
    metadata = read_project(tmp_path, quiet=True)[0]
    assert metadata.version == "1.0.0"
    assert f"Source: {where} | " in str(metadata.provenance["version"])
    assert _setuptools_version(tmp_path, monkeypatch) == "1.0.0"


_IN_LIB = "d = {'': 'lib'}\n"


@pytest.mark.parametrize("declared", ["", "package_dir = =src\n"], ids=["alone", "cfg"])
@pytest.mark.parametrize(
    "setup",
    [
        pytest.param(f"{_IN_LIB}setup(package_dir=d)", id="variable"),
        pytest.param("setup(package_dir=dict([('', 'lib')]))", id="call"),
        pytest.param("setup(package_dir={'': str('lib')})", id="value"),
        pytest.param(f"{_IN_LIB}setup(package_dir={{**d}})", id="unpacked-dict"),
        pytest.param(f"{_IN_LIB}setup(**dict(package_dir=d))", id="unpacked"),
        # The first call is not the one that runs, or not known to be.
        pytest.param(
            "if setup is None:\n    setup(package_dir={'': 'src'})\n"
            "else:\n    setup(package_dir={'': 'lib'})",
            id="two-calls",
        ),
        pytest.param(f"{_IN_LIB}run = setup\nrun(package_dir=d)", id="no-call-found"),
    ],
)
def test_no_version_where_setup_py_computes_the_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, setup: str, declared: str
) -> None:
    """In ``setup.cfg`` and ``pyproject.toml`` alike; what they declare is
    not what setuptools uses."""
    for name, files in {
        "c": _cfg(declared, setup),
        "p": _toml('package-dir = {"" = "src"}\n', declared, setup),
    }.items():
        _write(tmp_path / name, files, _LIB_AT)
        assert read_project(tmp_path / name, quiet=True)[0].version is None
        assert _setuptools_version(tmp_path / name, monkeypatch) == "1.0.0"


@pytest.mark.parametrize(
    "files",
    [
        pytest.param(_cfg("package_dir = =src\n", "setup("), id="setup-py-malformed"),
        pytest.param(_toml(_LIB, "", "setup("), id="pyproject-setup-py-malformed"),
        pytest.param(_cfg("package_dir = lib\n"), id="cfg-no-equals"),
        pytest.param(_cfg("", "setup(package_dir='lib')"), id="setup-py-string"),
        pytest.param(_cfg("", "setup(package_dir={'': 1})"), id="setup-py-number"),
        pytest.param(_toml('package-dir = {"" = "lib", o = 1}\n'), id="non-string"),
        pytest.param(_toml('packages.find.where = "lib"\n'), id="find-where-string"),
        pytest.param(
            {**_toml(_LIB), "setup.cfg": "[options\n"}, id="pyproject-cfg-malformed"
        ),
        pytest.param(_toml(_LIB, "package_dir = =%(x)s\n"), id="cfg-interpolation"),
        pytest.param(_cfg(f"{_FIND} %(x)s\n"), id="cfg-where-interpolation"),
        pytest.param(_toml('packages.find.where = ["a\\u0000"]\n'), id="nul"),
        pytest.param(_cfg(f"{_FIND} a\0\n"), id="cfg-nul"),
        pytest.param(_cfg("package_dir = =a\0\n"), id="cfg-package-dir-nul"),
        pytest.param(
            _cfg("", "setup(package_dir={'': 'a\\0'})"), id="setup-py-package-dir-nul"
        ),
        pytest.param(_toml('package-dir = {"" = "a\\u0000"}\n'), id="package-dir-nul"),
    ],
)
def test_no_version_where_no_build_reads_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, files: dict[str, str]
) -> None:
    _write(tmp_path, files, None)
    assert read_project(tmp_path, quiet=True)[0].version is None
    assert _setuptools_version(tmp_path, monkeypatch) is None


@pytest.mark.parametrize(
    ("files", "where"),
    [
        pytest.param(
            _toml('packages.find.where = ["src", "lib"]\n'), _LIB_AT, id="find-several"
        ),
        pytest.param(
            _toml('package-dir = {"" = "src"}\npackages.find.where = ["lib"]\n'),
            _LIB_AT,
            id="find-elsewhere-than-declared",
        ),
        pytest.param(
            _toml(
                'package-dir = {"" = "lib", pk = "src/pk"}\n'
                'packages.find.where = ["lib/"]\n'
            ),
            _LIB_AT,
            id="find-as-declared-with-another",
        ),
        pytest.param(
            _cfg(f"{_FIND} lib\n", "setup(packages=find_packages())"),
            _FLAT,
            id="cfg-find-with-found-packages",
        ),
        pytest.param(
            _cfg("", "p = ['pk']\nsetup(packages=p)"), _FLAT, id="packages-variable"
        ),
        # A value with interpolation is not read.
        pytest.param(
            _cfg("lib = lib\npackage_dir = =%(lib)s\n"), _LIB_AT, id="interpolated"
        ),
        pytest.param(
            _cfg(f"{_FIND} %(lib)s\nlib = lib\n"), _LIB_AT, id="where-interpolated"
        ),
        pytest.param(
            _cfg(
                f"{_FIND} lib\n".replace("find:", "%(how)s", 1) + "[DEFAULT]\nhow=find:"
            ),
            _LIB_AT,
            id="packages-interpolated",
        ),
    ],
)
def test_no_version_where_the_place_is_not_known(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, files: dict[str, str], where: str
) -> None:
    _write(tmp_path, files, where)
    assert read_project(tmp_path, quiet=True)[0].version is None
    assert _setuptools_version(tmp_path, monkeypatch) == "1.0.0"


@pytest.mark.parametrize(
    ("backend", "legacy"),
    [
        ("", True),
        ("[build-system]\nrequires = []\n", True),
        (_HEAD.replace("build_meta", "build_meta:__legacy__"), True),
        (_HEAD, False),
        ('[build-system]\nbuild-backend = "be"\nbackend-path = ["./"]\n', True),
    ],
    ids=["no-table", "no-backend", "named", "not-legacy", "in-tree"],
)
@pytest.mark.parametrize(
    "options",
    ["", "package_dir = =src\n", f"{_FIND} src\n"],
    ids=["undeclared", "declared", "find"],
)
@pytest.mark.parametrize("project", [False, True], ids=["cfg", "pyproject"])
@pytest.mark.parametrize(
    ("module", "files"),
    [
        ("pkflat", ["pkflat.py"]),
        ("src.pkflat", ["src/pkflat.py"]),
        # An import takes the package; the lookup in a folder, the module.
        ("pkflat", ["pkflat/__init__.py", "pkflat.py"]),
    ],
    ids=["module", "through-src", "package-first"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_legacy_build_imports_from_the_project_itself(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    backend: str,
    legacy: bool,
    options: str,
    project: bool,
    module: str,
    files: list[str],
) -> None:
    """A module in no folder declared or found; no other build finds it."""
    texts = dict.fromkeys(files, "__version__ = '9.9.9'\n")
    texts[files[0]] = "__version__ = '1.0.0'\n"
    texts["src/pk/__init__.py"] = ""
    head = backend.partition("[project]")[0]
    texts["setup.cfg"] = (_CFG + options).replace(_V, f"{module}.__version__")
    texts["pyproject.toml"] = head
    if project:
        texts["setup.cfg"] = f"[options]\n{options}"
        table = _TOML.partition("[project]")[2].replace(_V, f"{module}.__version__")
        texts["pyproject.toml"] = f"{head}[project]{table}"
    for name, text in texts.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text, encoding="utf-8")
    expected = "1.0.0" if legacy else None
    assert read_project(tmp_path, quiet=True)[0].version == expected
    if legacy:
        monkeypatch.syspath_prepend(tmp_path)
    for name in ("pkflat", "src", "src.pkflat"):
        monkeypatch.delitem(sys.modules, name, raising=False)
    assert _setuptools_version(tmp_path, monkeypatch) == expected


@pytest.mark.skipif(not _HAS_FIFO, reason="needs POSIX FIFOs")
def test_a_fifo_named_setup_py_is_none(tmp_path: Path) -> None:
    """Not opened, so the read never waits for a writer."""
    _write(tmp_path, _toml(_LIB), _LIB_AT)
    os.mkfifo(tmp_path / "setup.py")
    read = run_bounded(lambda: read_project(tmp_path, quiet=True)[0])
    assert read.version == "1.0.0"
