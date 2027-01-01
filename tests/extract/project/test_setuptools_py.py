# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for metadata extraction from setup.py.

See also:
- :mod:`tests.extract.project.test_setuptools_cfg` for setup.cfg field-level tests.
- :mod:`tests.extract.project.test_setuptools_integration` for merge, license, and
  fixture tests.
"""

from __future__ import annotations

import ast
import tempfile
from pathlib import Path

import pytest

from pitloom.extract.project import setuptools_py
from pitloom.extract.project._setup_literal import UNRESOLVABLE, ast_literal
from pitloom.extract.project.setuptools import read_setup_py
from pitloom.extract.project.setuptools_py import (
    _extract_setup_kwargs,
    read_setup_py_options,
)
from tests._claim_entries import CALL_KEYWORD, claim_entry

from ..conftest import assert_declared_empty_authors_no_copyright_text

FIXTURE_DIR = Path(__file__).parent.parent.parent / "fixtures"
SETUPTOOLS_FIXTURE = FIXTURE_DIR / "projects" / "sampleproject-setuptools"


def test_read_setup_py_basic() -> None:
    """Extracts core metadata from a fully-populated setup() call."""
    content = """
from setuptools import setup

setup(
    name="mypackage",
    version="1.0.0",
    description="A cool package",
    author="Bob",
    author_email="bob@example.com",
    license="Apache-2.0",
    url="https://example.com",
    python_requires=">=3.8",
    install_requires=["requests>=2.0", "click"],
    keywords=["foo", "bar"],
)
"""
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "setup.py").write_text(content)
        metadata, _ = read_setup_py(Path(d))

    assert metadata.name == "mypackage"
    assert metadata.version == "1.0.0"
    assert metadata.description == "A cool package"
    assert metadata.authors == [{"name": "Bob", "email": "bob@example.com"}]
    assert metadata.license_name == "Apache-2.0"
    assert metadata.urls == {"Homepage": "https://example.com"}
    assert metadata.requires_python == ">=3.8"
    assert "requests>=2.0" in metadata.dependencies
    assert "click" in metadata.dependencies
    assert "foo" in metadata.keywords


def test_read_setup_py_setuptools_dot_setup() -> None:
    """Recognise setuptools.setup() as well as bare setup()."""
    content = """
import setuptools
setuptools.setup(name="mypkg", version="0.1")
"""
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "setup.py").write_text(content)
        metadata, _ = read_setup_py(Path(d))
    assert metadata.name == "mypkg"
    assert metadata.version == "0.1"


def test_read_setup_py_missing_file() -> None:
    """Raises FileNotFoundError when setup.py does not exist."""
    with tempfile.TemporaryDirectory() as d:
        with pytest.raises(FileNotFoundError):
            read_setup_py(Path(d))


def test_read_setup_py_no_name_literal() -> None:
    """When name is a variable (not a literal), parsing should raise."""
    content = """
from setuptools import setup
pkg_name = "mypackage"
setup(name=pkg_name, version="1.0")
"""
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "setup.py").write_text(content)
        with pytest.raises(ValueError, match="project name"):
            read_setup_py(Path(d))


def test_read_setup_py_dynamic_version_skipped() -> None:
    """Dynamic version (function call) is silently skipped -- version is None."""
    content = """
from setuptools import setup
setup(name="mypkg", version=get_version())
"""
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "setup.py").write_text(content)
        metadata, _ = read_setup_py(Path(d))
    assert metadata.name == "mypkg"
    assert metadata.version is None


def test_read_setup_py_project_urls() -> None:
    """Reads project_urls dict literal from setup()."""
    content = """
from setuptools import setup
setup(
    name="mypkg",
    version="1.0",
    project_urls={
        "Homepage": "https://example.com",
        "Source": "https://github.com/example/mypkg",
    },
)
"""
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "setup.py").write_text(content)
        metadata, _ = read_setup_py(Path(d))
    assert metadata.urls["Homepage"] == "https://example.com"
    assert metadata.urls["Source"] == "https://github.com/example/mypkg"


def test_read_setup_py_keywords_string() -> None:
    """Splits space-separated keywords string into a list."""
    content = (
        "from setuptools import setup\n"
        "setup(name='pkg', version='1.0', keywords='a b c')\n"
    )
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "setup.py").write_text(content)
        metadata, _ = read_setup_py(Path(d))
    assert metadata.keywords == ["a", "b", "c"]


def test_read_setup_py_provenance() -> None:
    """Each extracted field records setup.py as its source in provenance."""
    content = (
        "from setuptools import setup\nsetup(name='pkg', version='1.0', author='X')\n"
    )
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "setup.py").write_text(content)
        metadata, _ = read_setup_py(Path(d))
    assert "setup.py" in metadata.provenance["name"]
    assert "setup.py" in metadata.provenance["version"]
    assert "setup.py" in metadata.provenance["authors"]


def test_read_setup_py_empty_install_requires_gets_provenance() -> None:
    """An explicitly declared but empty install_requires=[] must still
    record provenance -- merge_project_metadata() relies on that
    presence to treat the empty list as authoritative, not absent."""
    content = (
        "from setuptools import setup\n"
        "setup(name='pkg', version='1.0', install_requires=[])\n"
    )
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "setup.py").write_text(content)
        metadata, _ = read_setup_py(Path(d))
    assert metadata.dependencies == []
    assert "dependencies" in metadata.provenance


def test_read_setup_py_declared_empty_author_no_copyright_text() -> None:
    """An explicitly declared but empty author='' must still record
    provenance for `authors`, but with no author to derive a name from,
    no `copyright_text` is inferred."""
    content = (
        "from setuptools import setup\nsetup(name='pkg', version='1.0', author='')\n"
    )
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "setup.py").write_text(content)
        metadata, _ = read_setup_py(Path(d))
    assert_declared_empty_authors_no_copyright_text(metadata)


def test_read_setup_py_empty_python_requires_gets_provenance() -> None:
    """An explicitly declared but empty python_requires='' must still
    record provenance -- merge_project_metadata() relies on that presence
    to treat the resulting None as authoritative, not absent."""
    content = (
        "from setuptools import setup\n"
        "setup(name='pkg', version='1.0', python_requires='')\n"
    )
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "setup.py").write_text(content)
        metadata, _ = read_setup_py(Path(d))
    assert metadata.requires_python is None
    assert "requires_python" in metadata.provenance


def test_read_setup_py_unresolvable_install_requires_is_not_declared(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A statically-unresolvable install_requires (a module-level variable,
    not a literal) must be treated as undeclared, not as an authoritative
    empty list -- Pitloom has no real value for it, and asserting
    'declared, zero dependencies' would block merge_project_metadata()'s
    fallback to a lower-priority source that might actually have the
    real dependency list. A WARNING names the dropped kwarg instead."""
    content = (
        "from setuptools import setup\n"
        "DEPS = ['requests']\n"
        "setup(name='pkg', version='1.0', install_requires=DEPS)\n"
    )
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "setup.py").write_text(content)
        with caplog.at_level("WARNING"):
            metadata, _ = read_setup_py(Path(d))
    assert metadata.dependencies == []
    assert "dependencies" not in metadata.provenance
    assert "install_requires" in caplog.text


def test_read_setup_py_returns_default_pitloom_config() -> None:
    """setup.py provides no pitloom config -- defaults are returned."""
    content = "from setuptools import setup\nsetup(name='pkg', version='1.0')\n"
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "setup.py").write_text(content)
        _, config = read_setup_py(Path(d))
    assert config.pretty is False
    assert config.sbom_basename is None


def test_fixture_read_setup_py_bare_setup() -> None:
    """setup.py with bare setup() call extracts no metadata (all in setup.cfg)."""
    with pytest.raises(ValueError, match="project name"):
        read_setup_py(SETUPTOOLS_FIXTURE)


def test_read_setup_py_syntax_error() -> None:
    """read_setup_py raises ValueError on invalid Python syntax."""
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "setup.py").write_text("def unclosed_syntax(")
        with pytest.raises(ValueError, match="not valid Python"):
            read_setup_py(Path(d))


def test_read_setup_py_long_description_and_tuples() -> None:
    """read_setup_py handles long_description and tuple arguments."""
    content = (
        "import setuptools\n"
        "setuptools.setup(\n"
        "    name='full-pkg',\n"
        "    version='2.0.0',\n"
        "    long_description='A detailed description',\n"
        "    keywords=123,\n"
        "    install_requires=('dep1', 'dep2'),\n"
        ")\n"
    )
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "setup.py").write_text(content)
        metadata, _ = read_setup_py(Path(d))
    assert metadata.readme == "A detailed description"
    assert metadata.dependencies == ["dep1", "dep2"]
    assert "readme" in metadata.provenance


def test_ast_literal_distinguishes_none_element_from_unresolvable() -> None:
    """A literal `None` list element resolves to the list `[None]`, not treated
    like an unresolvable element (a Name/Call node), so a list containing a
    real `None` stays valid."""
    literal_none_list = ast.parse("[None]", mode="eval").body
    assert ast_literal(literal_none_list) == [None]

    unresolvable_list = ast.parse("[SOME_VAR]", mode="eval").body
    assert ast_literal(unresolvable_list) is UNRESOLVABLE


def test_ast_literal_dict_unpacking_and_calls() -> None:
    """_extract_setup_kwargs handles dict unpacking and non-setup calls."""
    code = (
        "print('hello')\n"
        "extra = {'a': 1}\n"
        "setup(name='pkg', version='1.0', "
        "project_urls={'Docs': 'https://doc', 1: 'num', **extra}, "
        "**extra)\n"
    )
    tree = ast.parse(code)
    kwargs = _extract_setup_kwargs(tree, file=Path("setup.py"))
    assert kwargs.stated["name"] == "pkg"
    # a dict is a literal only whole
    assert "project_urls" not in kwargs.stated and list(kwargs.given) == [
        "project_urls"
    ]
    for urls in ("{'Docs': U, 'H': 'h'}", "{U: 'x'}", "{1: 'x', 'D': 'd'}", "{**E}"):
        tree = ast.parse(f"setup(project_urls={urls})")
        kwargs = _extract_setup_kwargs(tree, file=Path("setup.py"))
        assert "project_urls" not in kwargs.stated

    # No setup call in AST: no keyword
    no_setup_tree = ast.parse("x = 1\ny = 2\n")
    kwargs = _extract_setup_kwargs(no_setup_tree, file=Path("setup.py"))
    assert kwargs == ({}, {})

    # a non-string key: not a dict setuptools reads as Pitloom does
    expr_stmt = ast.parse("{1: 'val', 'k': 'v'}").body[0]
    dict_node = expr_stmt.value  # type: ignore[attr-defined]
    assert ast_literal(dict_node) is UNRESOLVABLE


def test_read_setup_py_options_values_and_sources(tmp_path: Path) -> None:
    """Strings stripped (a licence as written), blanks left out, and the
    provenance of each option."""
    (tmp_path / "setup.py").write_text(
        "setup(name=' p ', license=' MIT ', classifiers=['a', ' '],"
        " author_email='e@x', project_urls={'A': 'u'}, install_requires=None)\n",
        encoding="utf-8",
    )
    options = read_setup_py_options(tmp_path)
    assert {k: o.value for k, o in options.items()} == {
        "name": "p",
        "license": " MIT ",
        "classifiers": ["a"],
        "author_email": "e@x",
        "project_urls": {"A": "u"},
    }
    for key in ("author_email", "project_urls"):
        assert options[key].source == claim_entry(
            "setup.py | Kind: manifest", key, how=CALL_KEYWORD
        )
    # None is setuptools' "not set": not a declared empty list
    assert "install_requires" not in options
    metadata = read_setup_py(tmp_path)[0]
    assert "dependencies" not in metadata.provenance


def test_read_setup_py_options_directory_is_no_setup_py(tmp_path: Path) -> None:
    (tmp_path / "setup.py").mkdir()  # as a FIFO: none, never opened
    with pytest.raises(FileNotFoundError):
        read_setup_py_options(tmp_path)


@pytest.mark.parametrize(
    ("error", "message"),
    # a too deeply nested expression (a crash on Python 3.10)
    [
        (PermissionError("denied"), "could not read for the project metadata"),
        (FileNotFoundError(), "setup.py"),  # gone since the check
        (RecursionError(), "Python not parsed; nested"),
        (MemoryError(), "Python not parsed; too long or nested"),
    ],
    ids=["unreadable", "vanished", "recursion", "memory"],
)
def test_read_setup_py_options_unreadable_file(
    error: BaseException,
    message: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    (tmp_path / "setup.py").write_bytes(b"setup()\n")

    def fail(*_args: object, **_kwargs: object) -> bytes:
        raise error

    # Patched on this module's own names, not for every thread.
    # pylint: disable-next=too-few-public-methods
    class _Path(type(tmp_path)):  # type: ignore[misc]
        read_bytes = fail

    if isinstance(error, OSError):
        project_dir: Path = _Path(tmp_path)
    else:
        project_dir = tmp_path
        monkeypatch.setattr(setuptools_py, "parse_source", fail)
    with pytest.raises((ValueError, FileNotFoundError), match=message):
        read_setup_py_options(project_dir)
