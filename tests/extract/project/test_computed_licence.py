# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence ``setup.py`` computes: what else states one still does, and a
licence file alone concludes nothing beside it.

See also: test_setup_files_values.py (the other computed keywords),
test_setuptools_dynamic_fields.py (beside a ``[project]`` table).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.core.project import ProjectMetadata
from pitloom.extract._license_root import read_root_licences
from pitloom.extract.project import read_project
from tests._code_records import coded

pytestmark = pytest.mark.platform

_CFG = "[metadata]\nname = d\n"
_MIT = "License :: OSI Approved :: MIT License"
_BSD = "License :: OSI Approved :: BSD License"
_ISC = "License :: OSI Approved :: ISC License (ISCL)"
_TOML = (
    '[build-system]\nrequires = []\nbuild-backend = "setuptools.build_meta"\n'
    '[project]\nname = "d"\nversion = "1"\ndynamic = ["license"]\n'
)


def _read(root: Path, files: dict[str, str]) -> ProjectMetadata:
    for name, text in files.items():
        (root / name).parent.mkdir(exist_ok=True)
        (root / name).write_bytes(text.encode("utf-8"))
    return read_project(root)[0]


@pytest.mark.parametrize(
    ("keywords", "cfg", "licence", "stated"),
    [
        (
            "license_expression=v",
            "license = BSD\nlicense_expression = MIT",
            "BSD",
            ["BSD"],
        ),
        (
            f"license_expression=v, license='X', classifiers=['{_MIT}']",
            "",
            "X",
            ["X", (_MIT,)],
        ),
        ("license=v", f"classifiers = {_MIT}", "MIT License", [(_MIT,)]),
        (f"license=v, classifiers=['{_MIT}']", "", "MIT License", [(_MIT,)]),
        (
            f"license=v, classifiers=['{_MIT}']",
            "license = BSD",
            "MIT License",
            [(_MIT,)],
        ),
        ("license=v", "license_expression = MIT", "MIT", ["MIT"]),
        ("license='X', classifiers=v", f"classifiers = {_MIT}", "X", ["X"]),
        ("license=v", "license = BSD", None, []),
    ],
    ids=[
        "expression", "own", "cfg-classifier", "own-classifier", "not-cfg", "higher",
        "lower", "alone",
    ],
)  # fmt: skip
def test_another_statement_beside_a_computed_licence_stands(
    keywords: str,
    cfg: str,
    licence: str | None,
    stated: list[str | tuple[str, ...]],
    tmp_path: Path,
) -> None:
    """All but setup.cfg's value of the computed keyword, which no build has."""
    files = {"setup.cfg": f"{_CFG}{cfg}\n", "setup.py": f"setup({keywords})\n"}
    metadata = _read(tmp_path, files)
    assert metadata.license_name == licence
    assert ("license" in metadata.provenance) == (licence is not None)
    assert [one.text for one in metadata.stated_licences] == stated
    assert metadata.field_conflicts == {}
    assert metadata.licence_unread == (not keywords.startswith("license='X'"))


def test_classifiers_of_the_two_files_can_conflict(tmp_path: Path) -> None:
    files = {
        "setup.cfg": f"{_CFG}classifiers = {_MIT}\n",
        "setup.py": f"setup(license=v, classifiers=['{_ISC}'])\n",
    }
    assert list(_read(tmp_path, files).field_conflicts) == ["license"]


_FILE = {"LICENSE": "MIT\n"}
_CODEMETA = {"codemeta.json": '{"license": "MIT"}'}
_EGG = {"d.egg-info/PKG-INFO": "Metadata-Version: 2.1\nName: d\nVersion: 1\n"}


@pytest.mark.parametrize("dynamic", [False, True], ids=["setup-py", "dynamic"])
@pytest.mark.parametrize(
    ("stated", "files", "expected"),
    [
        (("license=v", None), _FILE, (["MIT"], None)),
        (("license_expression=v", None), _FILE, (["MIT"], None)),
        (("license=v", None), _CODEMETA, (["MIT"], None)),
        (("license=v", None), {"LICENSE": "GPL-2.0\n"}, (["GPL-2.0"], None)),
        (("license=v", None), {**_FILE, **_EGG}, (["MIT"], None)),
        (("license=v", None), {**_FILE, **_CODEMETA}, (["MIT"], "MIT")),
        (("license=v", _MIT), _FILE, (["MIT License", "MIT"], "MIT")),
        (("license=v", _BSD), {"LICENSE": "BSD-3-Clause\n"},
         (["BSD License", "BSD-3-Clause"], "BSD-3-Clause")),
        (("license=v", _ISC), _FILE, (["ISC License (ISCL)", "MIT"], None)),
        (("license=v", _ISC), {}, (["ISC License (ISCL)"], "ISC")),
        (("license='MIT'", None), _FILE, (["MIT"], "MIT")),
        (("license=None", None), _FILE, (["MIT"], "MIT")),
        (("", None), _FILE, (["MIT"], "MIT")),
    ],
    ids=[
        "file", "expression", "codemeta", "variant", "egg-info", "two-files",
        "classifier-agrees", "family", "classifier-differs", "classifier-alone",
        "literal", "none", "absent",
    ],
)  # fmt: skip
def test_a_file_alone_concludes_nothing_beside_an_unread_licence(
    dynamic: bool,
    stated: tuple[str, str | None],
    files: dict[str, str],
    expected: tuple[list[str], str | None],
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """*stated*: the keyword and a classifier; *expected*: what is declared and
    concluded."""
    (keyword, classifier), (declared, concluded) = stated, expected
    listed = [] if classifier is None else [classifier]
    if dynamic:
        files = {**files, "pyproject.toml": f"{_TOML}classifiers = {listed}\n"}
        setup = f"setup({keyword})\n"
    else:
        setup = f"setup(name='d', version='1', classifiers={listed}, {keyword})\n"
    found = read_root_licences(_read(tmp_path, {**files, "setup.py": setup}))
    # each source's own, those that agree included
    assert list(dict.fromkeys(one.value for one in found.declared)) == declared
    value = None if found.concluded is None else found.concluded.value
    assert value == concluded
    codes = [code for code, _ in coded(caplog)]
    assert ("metadata-invalid" in codes) == keyword.endswith("=v")
    differ = len(declared) == 2 and concluded is None
    assert ("license-conflict/license-file" in codes) == differ
