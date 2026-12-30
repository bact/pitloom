# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``setup.cfg`` and ``setup.py`` values Pitloom reads as setuptools does: a
computed keyword, the ``file:`` directives, the older spellings of a key, and
the ``PKG-INFO`` beside the two files.

See also: test_setuptools_merge.py (the merge of literals),
test_setuptools_dynamic_fields.py (beside a ``[project]`` table).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.core.project import ProjectMetadata
from pitloom.extract.project import read_project
from pitloom.extract.project._requirements_files import setup_cfg_requirement_lines
from tests._code_records import coded

pytestmark = pytest.mark.platform

_CFG = "[metadata]\nname = d\n"
_TOML = (
    '[build-system]\nrequires = []\nbuild-backend = "setuptools.build_meta"\n'
    '[project]\nname = "d"\ndynamic = ["version"]\n[tool.setuptools.dynamic]\n'
)


def _read(root: Path, files: dict[str, str]) -> ProjectMetadata:
    for name, text in files.items():
        (root / name).write_bytes(text.encode("utf-8"))
    return read_project(root)[0]


#: Field -> what setup.cfg states of it, the computed setup() keyword, none.
_COMPUTED: dict[str, tuple[str, str, object]] = {
    "version": ("version = 9", "version=v", None),
    "description": ("description = x", "description=v", None),
    "license_name": ("license = MIT", "license=v", None),
    "keywords": ("keywords = x", "keywords=v", []),
    "authors": ("author = x", "author=v", []),
    "urls": ("url = http://x", "url=v", {}),
    "readme": ("long_description = x", "long_description=v", None),
    "requires_python": ("[options]\npython_requires = >=3", "python_requires=v", None),
    "dependencies": ("[options]\ninstall_requires = x", "install_requires=v", []),
}


@pytest.mark.parametrize("field", _COMPUTED)
def test_setup_cfg_does_not_replace_a_computed_keyword(
    field: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    cfg, keyword, none = _COMPUTED[field]
    files = {"setup.cfg": f"{_CFG}{cfg}\n", "setup.py": f"setup({keyword})\n"}
    metadata = _read(tmp_path, files)
    assert metadata.name == "d"
    assert getattr(metadata, field) == none
    key = "license" if field == "license_name" else field
    assert key not in metadata.provenance
    ((_, line),) = coded(caplog)
    assert line.endswith("is not a literal; value not read, nor is setup.cfg's used")


def test_a_computed_extra_leaves_no_extra_of_setup_cfg(tmp_path: Path) -> None:
    cfg = f"{_CFG}[options.extras_require]\ndev = z\n"
    files = {"setup.cfg": cfg, "setup.py": "setup(extras_require={'a': E})\n"}
    assert _read(tmp_path, files).dependencies == []


@pytest.mark.parametrize(
    ("files", "description"),
    [
        ({"a": "Text here\nmore\n"}, "Text here"),
        ({"a": "\n\n  One\n", "b": "Two"}, "One"),
        ({"b": "Two"}, "Two"),
        ({"a": " \n"}, None),
    ],
    ids=["first-line", "blank-start", "one-missing", "blank"],
)
def test_the_first_line_of_a_description_file(
    files: dict[str, str],
    description: str | None,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    listed = {"setup.cfg": f"{_CFG}description = file: a, b\n", **files}
    assert _read(tmp_path, listed).description == description
    missing = [name for name in ("a", "b") if name not in files]
    assert [line for _, line in coded(caplog)] == [
        f"FILE={name}: listed by setup.cfg metadata.description, not found; skipped"
        for name in missing
    ]


def test_the_text_of_a_description_file_can_conflict(tmp_path: Path) -> None:
    files = {
        "setup.cfg": f"{_CFG}description = file: a\n",
        "a": "Other",
        "setup.py": "setup(description='Mine')\n",
    }
    metadata = _read(tmp_path, files)
    assert metadata.description == "Mine"
    assert "description" in metadata.field_conflicts


@pytest.mark.parametrize("cfg", [True, False], ids=["setup-cfg", "pyproject"])
@pytest.mark.parametrize(
    ("one", "two", "version"),
    [
        ("1.2.3\n", None, "1.2.3"),
        ("1.2.3 # rel\n", None, None),
        ("\ufeff1.2.3\n", None, None),
        ("# c\n1.2.3\n", None, None),
        ("1.2.3", "\n", "1.2.3"),
        ("\n", "1.2.3", "1.2.3"),
        ("1.2", "x", None),
    ],
    ids=["plain", "comment", "bom", "above", "blank-second", "blank-first", "two"],
)
def test_a_version_file_holds_a_version_alone(
    cfg: bool, one: str, two: str | None, version: str | None, tmp_path: Path
) -> None:
    names = ["V"] if two is None else ["V", "W"]
    files = {"V": one} if two is None else {"V": one, "W": two}
    if cfg:
        files["setup.cfg"] = f"{_CFG}version = file: {', '.join(names)}\n"
    else:
        files["pyproject.toml"] = f"{_TOML}version = {{file = {names}}}\n"
    metadata = _read(tmp_path, files)
    assert metadata.version == version
    setting = "metadata.version" if cfg else "tool.setuptools.dynamic.version"
    file = str(tmp_path / ("setup.cfg" if cfg else "pyproject.toml"))
    unresolved = None if version else (file, setting)
    assert metadata.unresolved_version == unresolved
    stated = "W" if not one.strip() else "V"
    source = metadata.provenance.get("version", "")
    assert source.startswith(f"Source: {stated} | ") == (version is not None)


@pytest.mark.parametrize(
    ("value", "lines"),
    [
        ('six; python_version < "3"', ['six; python_version < "3"']),
        ("six; attrs", ["six", "attrs"]),
        ('six; attrs; os_name == "nt"', ["six", 'attrs; os_name == "nt"']),
        ("six; os_name", ["six", "os_name"]),
        ("six; ??", ["six", "??"]),
        ('# c; os_name == "nt"', ['os_name == "nt"']),
    ],
    ids=["marker", "two", "marker-of-the-last", "a-name", "neither", "comment"],
)
def test_a_marker_stays_with_its_one_line_requirement(
    value: str, lines: list[str]
) -> None:
    assert setup_cfg_requirement_lines(value) == lines


@pytest.mark.parametrize(
    ("section", "field", "value", "location"),
    [
        ("author = A\nauthor-email = a@x.org", "authors",
         [{"name": "A", "email": "a@x.org"}], "metadata.author-email"),
        ("home-page = http://h", "urls", {"Homepage": "http://h"},
         "metadata.home-page"),
        ("home_page = http://h\nurl = http://u", "urls", {"Homepage": "http://h"},
         "metadata.home_page"),
        ("home_page =\nurl = http://u", "urls", {"Homepage": "http://u"},
         "metadata.url"),
        ("author_email = u@x.org\nauthor-email = d@x.org", "authors",
         [{"email": "d@x.org"}], "metadata.author-email"),
        ("summary = s\ndescription = t", "description", "s", "metadata.summary"),
        ("classifier = License :: OSI Approved :: MIT License", "license_name",
         "MIT License", "metadata.classifier"),
        ("license-expression = MIT\nlicense = BSD", "license_name", "MIT",
         "metadata.license-expression"),
        ("[options]\ninstall-requires = six", "dependencies", ["six"],
         "options.install-requires"),
        ("[options]\npython-requires = >=3", "requires_python", ">=3",
         "options.python-requires"),
    ],
    ids=[
        "author-email", "home-page", "first-name", "first-empty", "last-spelling",
        "summary", "classifier", "license-expression", "install-requires",
        "python-requires",
    ],
)  # fmt: skip
def test_an_older_spelling_of_a_key_is_read(
    section: str, field: str, value: object, location: str, tmp_path: Path
) -> None:
    metadata = _read(tmp_path, {"setup.cfg": f"{_CFG}{section}\n"})
    assert getattr(metadata, field) == value
    key = "license" if field == "license_name" else field
    assert location in metadata.provenance[key]


def test_an_older_spelling_with_a_percent_is_not_read(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Pitloom interpolates none of them; no other key stands in for it."""
    cfg = f"{_CFG}home-page = http://%(name)s\nurl = http://u\n"
    assert _read(tmp_path, {"setup.cfg": cfg}).urls == {}
    assert _read(tmp_path, {}).urls == {}
    file = tmp_path / "setup.cfg"
    assert coded(caplog) == [
        (
            "metadata-invalid",
            f"FILE={file}: [metadata] home-page has a percent sign and is not read;"
            " ignored",
        )
    ]


def test_the_licence_expression_of_setup_py(tmp_path: Path) -> None:
    files = {
        "setup.py": "setup(name='d', license_expression='MIT', license='GPL')\n",
        "setup.cfg": "[metadata]\nlicense = BSD\n",
    }
    metadata = _read(tmp_path, files)
    assert metadata.license_name == "MIT"
    assert "license_expression" in metadata.provenance["license"]
    assert [stated.text for stated in metadata.stated_licences] == ["MIT", "GPL", "BSD"]


@pytest.mark.parametrize(
    ("files", "version"),
    [
        ({"setup.cfg": _CFG}, "4.5"),
        ({"setup.cfg": f"{_CFG}version = file: V\n"}, "4.5"),
        ({"setup.py": "setup(name='D', version=v)\n"}, "4.5"),
        ({"setup.cfg": f"{_CFG}version = 1\n"}, "1"),
        ({"setup.cfg": "[metadata]\nname = other\n"}, None),
    ],
    ids=["none", "unread-directive", "computed", "stated", "another-project"],
)
def test_pkg_info_beside_the_files_gives_a_version_they_do_not(
    files: dict[str, str], version: str | None, tmp_path: Path
) -> None:
    pkg_info = "Metadata-Version: 2.1\nName: d\nVersion: 4.5\n"
    metadata = _read(tmp_path, {**files, "PKG-INFO": pkg_info})
    assert metadata.version == version
    held = "Source: PKG-INFO | " in metadata.provenance.get("version", "")
    assert held == (version == "4.5")
    assert version is None or metadata.unresolved_version is None
