# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``setup.cfg`` and ``setup.py`` values Pitloom reads as setuptools does: a
computed keyword, the ``file:`` directives, the older spellings of a key, and
the ``PKG-INFO`` beside the two files.

See also: test_computed_licence.py (a computed licence),
test_setuptools_merge.py (the merge of literals),
test_setuptools_dynamic_fields.py (beside a ``[project]`` table).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.core.project import ProjectMetadata
from pitloom.extract.project import _listed_file, _setup_cfg_directives, read_project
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


def _count_reads(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """The name of each file a directive lists, once per read of it."""
    read: list[str] = []
    real = _setup_cfg_directives.read_listed_file

    def counted(root: Path, name: str, what: str) -> tuple[bool, str | None]:
        read.append(name)
        return real(root, name, what)

    monkeypatch.setattr(_setup_cfg_directives, "read_listed_file", counted)
    return read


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


@pytest.mark.parametrize("cfg", [True, False], ids=["setup-cfg", "pyproject"])
@pytest.mark.parametrize(
    ("listed", "version"),
    [
        (["B"] * 40 + ["V"] + ["B"] * 40, "1.2"),
        (["V"] * 40, None),
        (["V", "B", "V"], None),
        (["U"] * 40, None),
    ],
    ids=["blank", "version", "around", "placeholder"],
)
def test_a_version_file_listed_again_is_read_once(
    cfg: bool,
    listed: list[str],
    version: str | None,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Its text counts as often as it is listed, as in a build."""
    read = _count_reads(monkeypatch)
    files = {"B": "\n", "V": "1.2\n", "U": "UNKNOWN\n"}
    if cfg:
        files["setup.cfg"] = f"{_CFG}version = file: {', '.join(listed)}\n"
    else:
        files["pyproject.toml"] = f"{_TOML}version = {{file = {listed}}}\n"
    metadata = _read(tmp_path, files)
    assert metadata.version == version
    assert metadata.version_placeholder_files == ()
    assert sorted(read) == sorted(set(listed))


@pytest.mark.parametrize(
    ("listed", "texts", "version"),
    [
        (["a", "b", "c"], ["1.0", "post1", "dev2"], "1.0.post1.dev2"),
        (["a", "a", "a"], ["1"], None),
        (["a", "b", "c"], ["1.0", "post1", "junk!"], None),
        (["a", "b"], ["1.0 ", "post1"], None),
        (["a", "b", "a"], ["1", "rc1"], "1rc1.post1"),
    ],
    ids=["three", "repeated", "junk-third", "inner-space", "order"],
)
def test_version_files_are_joined_as_listed(
    listed: list[str], texts: list[str], version: str | None, tmp_path: Path
) -> None:
    files = dict(zip(dict.fromkeys(listed), texts, strict=True))
    files["pyproject.toml"] = f"{_TOML}version = {{file = {listed}}}\n"
    assert _read(tmp_path, files).version == version


@pytest.mark.parametrize(("copies", "built"), [(2, True), (3, False)])
def test_a_joined_version_over_the_cap_is_not_built(
    copies: int,
    built: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Two copies and their newline are at the cap, three are over it."""
    monkeypatch.setattr(_listed_file, "MAX_LISTED_FILE_BYTES", 7)
    (tmp_path / "V").write_bytes(b"1.2")
    held: list[str] = []
    _setup_cfg_directives.resolve_version_files(
        ["V"] * copies, tmp_path, "version", held.append
    )
    assert held == (["1.2\n1.2"] if built else [])
    assert len(caplog.messages) == (0 if built else 1)


def test_a_description_file_listed_again_is_read_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    read = _count_reads(monkeypatch)
    names = ", ".join(["B", "A", "C"] * 40)
    files = {"setup.cfg": f"{_CFG}description = file: {names}\n"}
    files |= {"B": "\n", "A": "One\nmore", "C": "Two"}
    assert _read(tmp_path, files).description == "One"
    assert read == ["B", "A", "C"]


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


_MIT = "License :: OSI Approved :: MIT License"


@pytest.mark.parametrize("key", ["license_expression", "license", "license-expression"])
def test_a_licence_of_setup_cfg_is_no_file(
    key: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    cfg = f"{_CFG}{key} = file: L\nclassifiers = {_MIT}\n"
    metadata = _read(tmp_path, {"setup.cfg": cfg, "L": "BSD-3-Clause\n"})
    assert metadata.license_name == "MIT License"
    assert coded(caplog) == [
        (
            "metadata-invalid",
            f"FILE={tmp_path / 'setup.cfg'}: [metadata] {key} cannot be a 'file:'"
            " directive; ignored",
        )
    ]


_PKG_INFO = "Metadata-Version: 2.1\nName: d\nVersion: 4.5\n"
_SCM = {"pyproject.toml": "[tool.setuptools_scm]\n"}


@pytest.mark.parametrize(
    ("files", "version", "line"),
    [
        ({"setup.py": "setup(name='D', version=v)\n"}, "4.5", "PKG-INFO's 4.5 taken"),
        (
            {"setup.cfg": f"{_CFG}version = 1\n", "setup.py": "setup(version=v)\n"},
            "4.5",
            "PKG-INFO's 4.5 taken",
        ),
        ({"setup.py": "setup(name='e', version=v)\n"}, None, "setup.cfg's used"),
        ({"setup.cfg": _CFG, **_SCM}, "4.5", None),
        ({"setup.py": "setup(name='d', use_scm_version=True)\n"}, "4.5", None),
        ({"setup.cfg": f"{_CFG}version = file: V\n", **_SCM}, None, None),
        ({"setup.cfg": _CFG}, None, None),
        ({"setup.cfg": f"{_CFG}version = 1\n"}, "1", None),
        ({"setup.cfg": f"{_CFG}version = UNKNOWN\n"}, None, None),
        ({"setup.cfg": f"{_CFG}version = file: V\n", "V": "a b"}, None, None),
        (
            {
                "setup.py": "if a:\n setup(name='d', version='1')\nelse:\n"
                " setup(name='d', version='2')\n"
            },
            None,
            "setup.cfg's used",
        ),
        (
            {
                "setup.py": "if a:\n setup(name='d', version='1')\nelse:\n"
                " setup(name='d', version=v)\n"
            },
            None,
            "setup.cfg's used",
        ),
    ],
    ids=[
        "computed", "over-cfg", "another-project", "scm", "scm-keyword",
        "scm-directive", "none", "stated", "placeholder", "no-version", "differs",
        "computed-in-one",
    ],
)  # fmt: skip
def test_pkg_info_gives_a_version_a_build_would_find(
    files: dict[str, str],
    version: str | None,
    line: str | None,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """One ``setup.py`` computes, which the line says, or setuptools-scm
    finds; not one a build does not look for there."""
    metadata = _read(tmp_path, {**files, "PKG-INFO": _PKG_INFO})
    assert metadata.version == version
    held = "Source: PKG-INFO | " in metadata.provenance.get("version", "")
    assert held == (version == "4.5")
    assert version is None or metadata.unresolved_version is None
    assert metadata.field_conflicts == {}
    said = [text for code, text in coded(caplog) if code == "metadata-invalid"]
    assert len(said) == (line is not None)
    assert line is None or said[0].endswith(line)
