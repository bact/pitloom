# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which ``setup()`` call of a ``setup.py`` is read.

See also: test_setuptools_py.py (its keywords), test_package_dir.py.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

from pitloom.extract.project.setup_calls import setup_calls
from pitloom.extract.project.setuptools import read_setuptools
from tests._code_records import coded

pytestmark = pytest.mark.platform

_IMPORT = "import setuptools\nfrom setuptools import setup\n"
_EITHER = "if a:\n setup({})\nelse:\n setup({})"


@pytest.mark.parametrize(
    ("code", "versions"),
    [
        pytest.param(
            "def f():\n setup(version='9')\nsetup(version='1')", ["1"], id="f"
        ),
        pytest.param("def f():\n setup(version='1')\nf()", ["1"], id="called"),
        pytest.param(
            "def g():\n setup(version='1')\ndef f():\n g()\nf()", ["1"], id="chain"
        ),
        pytest.param(
            "def g():\n setup(version='1')\ndef f():\n g()\n", ["1"], id="chain-not-run"
        ),
        pytest.param(
            "def f():\n django.setup(version='9')\n setup(version='1')\n"
            " setup(version='2')",
            ["1"],
            id="none-run",
        ),
        pytest.param(
            "def f():\n setup(version='1')\nglobals()['f']()", ["1"], id="by-text"
        ),
        pytest.param("@run\ndef f():\n setup(version='1')\n", ["1"], id="decorated"),
        pytest.param(
            "class C:\n def __init__(self):\n  setup(version='1')\nC()",
            ["1"],
            id="method",
        ),
        pytest.param(
            "async def f(x=setup(version='1')):\n setup(version='9')",
            ["1"],
            id="default",
        ),
        pytest.param(
            "log.setup(version='9')\nsetuptools.setup(version='1')", ["1"], id="object"
        ),
        pytest.param("log.setup(version='1')", ["1"], id="object-alone"),
        pytest.param(
            "def setup(**k):\n setuptools.setup(version='9')\nsetup(version='1')",
            ["1"],
            id="own-setup",
        ),
        pytest.param(
            "try:\n setup(version='1')\nexcept E:\n setup(version='2')",
            ["1", "2"],
            id="try",
        ),
        pytest.param(
            "run = lambda: setup(version='9')\nsetup(version='1')", ["1"], id="lambda"
        ),
        pytest.param(
            "if False:\n setup(version='9')\nelif not 1:\n setup(version='8')\n"
            "else:\n setup(version='1')",
            ["1"],
            id="never-true",
        ),
        pytest.param(
            "if 1:\n setup(version='1')\nelse:\n setup(version='9')", ["1"], id="true"
        ),
        pytest.param(
            "while 0:\n setup(version='9')\nsetup(version='1') if 1 else None",
            ["1"],
            id="while",
        ),
        pytest.param(
            "import django, env.x\nfrom . import setuptools as s\n"
            "class C(Command):\n def run(self):\n"
            "  django.setup(version='9')\n  env.setup(version='8')\n"
            "  s.setup(version='7')\n  self.a().setup(version='6')\n"
            "setup(version='1')",
            ["1"],
            id="other-modules",
        ),
        pytest.param(
            "import distutils.core as c, numpy.distutils.core, numpy as np\n"
            "import setuptools as s, skbuild\nfrom distutils import core\n"
            "import numpy.random\nnumpy.random.setup(version='9')\n"
            "c.setup(version='1')\nnumpy.distutils.core.setup(version='2')\n"
            "np.distutils.core.setup(version='3')\ns.setup(version='4')\n"
            "skbuild.setup(version='5')\ncore.setup(version='6')",
            list("123456"),
            id="build-modules",
        ),
        pytest.param(
            "def f():\n setup(name='D_1', version='1')\n"
            "if a:\n f()\nelse:\n setup(name='d-1', version='2')\n"
            "setup(version='3')",
            ["2", "3", "1"],
            id="module-level-first",
        ),
        pytest.param(
            "def f():\n setup(name='e', version='9')\nf()\n"
            "setup(version='8')\nsetup(name='d', version='1')\n"
            "setup(name='e', version='7')\nsetup(name='d', version='2')",
            ["1", "2"],
            id="projects",
        ),
        pytest.param(
            "def setup():\n setuptools.setup(name='d', version='1')\n"
            "if a:\n setup(version='9')",
            ["1"],
            id="own-setup-states-the-name",
        ),
    ],
)
def test_the_calls_that_may_run_in_order(code: str, versions: list[str]) -> None:
    found = [
        ast.literal_eval({kw.arg: kw.value for kw in call.keywords}["version"])
        for call in setup_calls(ast.parse(_IMPORT + code))
    ]
    assert found == versions


@pytest.mark.parametrize(
    ("calls", "name", "version", "condition"),
    [
        (
            "def f():\n setup(name='x', version='9')\nsetup(name='d', version='1')",
            "d",
            "1",
            None,
        ),
        (
            _EITHER.format("name='d', version='1'", "name='d', version='1'"),
            "d",
            "1",
            None,
        ),
        (
            _EITHER.format("name='d', version='1'", "name='d', version='2'"),
            "d",
            None,
            "version differs between the setup() calls; value not read",
        ),
        (
            _EITHER.format("name='d', version='1'", "name='d'"),
            "d",
            None,
            "version differs between the setup() calls; value not read",
        ),
        (
            _EITHER.format("name='d', version=1", "name='d', version=True"),
            "d",
            None,
            "version differs between the setup() calls; value not read",
        ),
        (
            _EITHER.format("name='e', version='1'", "name='d', version='1'"),
            "e",
            "1",
            "name differs between the setup() calls; that of 'e' read",
        ),
        (
            _EITHER.format("name='d', version='1'", "name=n, version='1'"),
            "d",
            "1",
            "name differs between the setup() calls; that of 'd' read",
        ),
        (
            _EITHER.format("version='1'", "name='D_', version='1'") + "\nsetup()",
            "D_",
            None,
            "version differs between the setup() calls; value not read",
        ),
        (_EITHER.format("version='1'", "name='d', version=1"), "d", "1", None),
        (_EITHER.format("version='1.0'", "version='1.0.0'"), "cfg", "1.0", None),
    ],
    ids=[
        "not-run", "alike", "differs", "one-without", "types", "name",
        "computed-name", "no-name", "number", "release",
    ],
)  # fmt: skip
def test_a_keyword_the_calls_do_not_agree_on_has_no_value(
    calls: str,
    name: str,
    version: str | None,
    condition: str | None,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A name one call states stands, that of the first where they differ."""
    (tmp_path / "setup.py").write_text(_IMPORT + calls, encoding="utf-8")
    (tmp_path / "setup.cfg").write_text(
        "[metadata]\nname = cfg\nversion = 7\n", encoding="utf-8"
    )
    metadata = read_setuptools(tmp_path)[0]
    assert (metadata.name, metadata.version) == (name, version)
    said = [text for code, text in coded(caplog) if code == "metadata-invalid"]
    assert len(said) == (condition is not None)
    assert condition is None or f"keyword {condition}" in said[0]


@pytest.mark.parametrize(
    ("one", "other", "field", "value"),
    [
        ("keywords='a b'", "keywords=['a', 'b']", "keywords", ["a", "b"]),
        ("install_requires='x'", "install_requires=['x']", "dependencies", ["x"]),
        ("description=' s'", "description='s'", "description", "s"),
        ("description=''", "", "description", None),
        ("description=1", "description=1", "description", None),
        ("keywords='a'", "keywords=['b']", "keywords", []),
    ],
    ids=["keywords", "requirement", "spaces", "empty", "unread", "differs"],
)
def test_one_value_in_two_spellings_is_one(
    one: str, other: str, field: str, value: object, tmp_path: Path
) -> None:
    calls = _EITHER.format(f"name='d', {one}", f"name='d', {other}")
    (tmp_path / "setup.py").write_text(_IMPORT + calls, encoding="utf-8")
    assert getattr(read_setuptools(tmp_path)[0], field) == value


def test_a_double_star_leaves_a_keyword_of_another_call_unknown(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """It may hold the keyword; each ``**`` is named once."""
    calls = "\n".join(
        [
            _EITHER.format("name='d', url='u', version='1'", "version='1', **kw"),
            "setup(url='u', version='1', **kw)",
        ]
    )
    (tmp_path / "setup.py").write_text(_IMPORT + calls, encoding="utf-8")
    metadata = read_setuptools(tmp_path)[0]
    assert (metadata.name, metadata.version, metadata.urls) == ("d", "1", {})
    said = [text.partition("keyword ")[2] for _, text in coded(caplog)]
    assert said == [
        "**kw is not read; treated as undeclared",
        "url may differ in a ** of another setup() call; value not read, nor is"
        " setup.cfg's used",
    ]


def _calls_made(tree: ast.Module, found: int) -> int:
    """How many functions a :func:`setup_calls` of *tree* that gives *found*
    calls or resumes: its work, whatever the machine."""
    made = 0

    def count(_frame: object, event: str, _arg: object) -> None:
        nonlocal made
        made += event in ("call", "c_call")

    held = sys.getprofile()
    sys.setprofile(count)
    try:
        calls = setup_calls(tree)
    finally:
        sys.setprofile(held)
    assert len(calls) == found
    return made


@pytest.mark.parametrize("module", ["m{}", "setuptools.m{}"], ids=["other", "build"])
def test_the_work_grows_with_the_file_not_its_square(module: str) -> None:
    """A name imported many times, and called as often."""

    def tree(lines: int) -> ast.Module:
        code = [f"import {module.format(i)} as x" for i in range(lines)]
        return ast.parse("\n".join(code + ["x.setup(name='a')"] * lines))

    # of no build module, the first call alone is read
    few, many = (1, 1) if module == "m{}" else (100, 400)
    assert _calls_made(tree(400), many) < 6 * _calls_made(tree(100), few)
