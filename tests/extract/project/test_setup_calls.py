# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which ``setup()`` call of a ``setup.py`` is read.

See also: test_setuptools_py.py (its keywords), test_package_dir.py.
"""

from __future__ import annotations

import ast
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
            "def g():\n setup(version='9')\ndef f():\n g()\n", [], id="chain-not-run"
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
    ],
)
def test_the_calls_that_may_run_in_order(code: str, versions: list[str]) -> None:
    found = [
        ast.literal_eval(call.keywords[0].value)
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
            "cfg",
            "1",
            "name differs between the setup() calls; treated as undeclared",
        ),
    ],
    ids=["not-run", "alike", "differs", "one-without", "types", "name"],
)
def test_a_keyword_the_calls_do_not_agree_on_has_no_value(
    calls: str,
    name: str,
    version: str | None,
    condition: str | None,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """``setup.cfg``'s is taken for the name only: a project needs one."""
    (tmp_path / "setup.py").write_text(_IMPORT + calls, encoding="utf-8")
    (tmp_path / "setup.cfg").write_text(
        "[metadata]\nname = cfg\nversion = 7\n", encoding="utf-8"
    )
    metadata = read_setuptools(tmp_path)[0]
    assert (metadata.name, metadata.version) == (name, version)
    said = [text for code, text in coded(caplog) if code == "metadata-invalid"]
    assert len(said) == (condition is not None)
    assert condition is None or f"keyword {condition}" in said[0]
