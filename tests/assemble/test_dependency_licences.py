# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the SBOM says of a dependency's licence: each statement of its
metadata record and of its licence files declared, and one licence
concluded, by the rules of the main package.

See also: tests/assemble/test_root_licences.py (the main package's),
test_deps_license_files.py (which files are read) and
tests/_root_licence.py (the reader of an SBOM used here).
"""

from __future__ import annotations

import json
import logging
import subprocess
import sys
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.core.creation import CreationMetadata
from pitloom.core.document import DocumentModel
from pitloom.core.project import ProjectMetadata
from tests._assembling import build_deployed
from tests._license_graph import dependency_graph, graph_of, hook_metadata
from tests._license_graph import project_graph as graph_of_project
from tests._root_licence import (
    APACHE_TEXT,
    LGPL3_TEXT,
    MIT_TEXT,
    Said,
    graph_of_sbom,
    said,
)

# An installed tree is files, and its reader is the operating system's.
pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_TEXTS = Path(__file__).resolve().parents[1] / "fixtures" / "license-texts"
_DEP = "loomdep"
_INFO = f"{_DEP}-1.0.dist-info"
_OSI = "Classifier: License :: OSI Approved :: "
_BSD = f"{_OSI}BSD License\n"
_MIT = f"{_OSI}MIT License\n"
_LGPL3_PLUS = f"{_OSI}GNU Lesser General Public License v3 or later (LGPLv3+)\n"
_NO_FILES: Mapping[str, bytes] = {}
_NONE = "expandedlicensing_NoneLicense"
_LICENSE = "licenses/LICENSE"


#: The Apache 2.0 notice behind its copyright.
_APACHE_NOTICE = (
    (_TEXTS / "python-dateutil-4.0.0-LICENSE")
    .read_bytes()
    .replace(b"\r\n", b"\n")
    .split(b"\n\nThe above", 1)[0]
)


def _header_text(text: bytes) -> str:
    """*text* as a build writes it in a ``License`` header."""
    return "License: " + text.decode().replace("\n", "\n        ").rstrip() + "\n"


def install(root: Path, headers: str, files: Mapping[str, bytes]) -> Path:
    """An installed tree at *root* holding ``loomdep`` 1.0, whose
    ``METADATA`` adds *headers* and whose ``.dist-info`` holds *files*."""
    info = root / _INFO
    listed = "".join(
        f"License-File: {name.removeprefix('licenses/')}\n"
        for name in files
        if name.startswith("licenses/")
    )
    members = {
        "METADATA": f"Metadata-Version: 2.4\nName: {_DEP}\nVersion: 1.0\n"
        f"{headers}{listed}".encode(),
        **files,
    }
    for name, data in members.items():
        (info / name).parent.mkdir(parents=True, exist_ok=True)
        (info / name).write_bytes(data)
    record = "".join(f"{_INFO}/{name},,\n" for name in [*members, "RECORD"])
    (info / "RECORD").write_bytes(record.encode())
    return root


def _package(graph: list[dict[str, Any]], name: str = _DEP) -> str:
    (package,) = [
        e["spdxId"]
        for e in graph
        if e["type"] == "software_Package" and e["name"] == name
    ]
    return str(package)


def _project(tmp: Path) -> Path:
    (tmp / "p" / "demo").mkdir(parents=True)
    (tmp / "p" / "demo" / "__init__.py").write_bytes(b"")
    (tmp / "p" / "pyproject.toml").write_bytes(
        b'[build-system]\nrequires = ["hatchling"]\n'
        b'build-backend = "hatchling.build"\n[project]\nname = "demo"\n'
        b'version = "1.0"\ndependencies = ["loomdep==1.0"]\n'
    )
    return tmp / "p"


def _library(tmp: Path) -> list[dict[str, Any]]:
    return graph_of_sbom(generate_project_sbom(_project(tmp), offline=True))


def _hook(tmp: Path) -> list[dict[str, Any]]:
    return graph_of_project(hook_metadata(_project(tmp)))


def _env(_tmp: Path) -> list[dict[str, Any]]:
    doc = DocumentModel(
        project=ProjectMetadata(name="env", version="0"),
        creation_metadata=CreationMetadata(),
    )
    package = {"key": _DEP, "package_name": _DEP, "installed_version": "1.0"}
    return graph_of(build_deployed(doc, [{"package": package}], offline=True))


_ROUTES: dict[str, Callable[[Path], list[dict[str, Any]]]] = {
    "library": _library,
    "hook": _hook,
    "env": _env,
}

#: Id -> the headers and files of the installed copy, what is said of it.
_CASES: dict[str, tuple[str, Mapping[str, bytes], Said]] = {
    "expression": (
        "License-Expression: Apache-2.0 OR BSD-2-Clause\n",
        # beside a stated SPDX licence no file is read
        {_LICENSE: MIT_TEXT},
        Said(
            ["Apache-2.0 OR BSD-2-Clause"],
            ["Apache-2.0 OR BSD-2-Clause"],
            "sole-statement",
            [],
        ),
    ),
    "file-only": (
        "",
        {_LICENSE: MIT_TEXT},
        Said(["MIT"], ["MIT"], "sole-statement", []),
    ),
    "name-beside-classifier-and-file": (  # mccabe
        f"License: Expat license\n{_MIT}",
        {"LICENSE": MIT_TEXT},
        Said(["MIT"], ["MIT"], "statements-agree", []),
    ),
    "family-and-member": (  # colorama
        _BSD,
        {_LICENSE: b"BSD-3-Clause\n"},
        Said(["BSD License", "BSD-3-Clause"], ["BSD-3-Clause"], "narrowed", []),
    ),
    "family-and-another": (
        _BSD,
        {_LICENSE: MIT_TEXT},
        Said(["BSD License", "MIT"], [], None, [["BSD License", "MIT"]]),
    ),
    "body-classifier-and-file": (  # fickling: one text, the classifier's variant
        _header_text(LGPL3_TEXT) + _LGPL3_PLUS,
        {_LICENSE: LGPL3_TEXT},
        Said(["LGPL-3.0"], ["LGPL-3.0-or-later"], "stated-twin", []),
    ),
    "body-and-another-file": (
        _header_text(MIT_TEXT),
        {_LICENSE: APACHE_TEXT},
        Said(["Apache-2.0", "MIT"], [], None, [["Apache-2.0", "MIT"]]),
    ),
    "notice-and-file": (  # a header that is a notice of the file's whole licence
        _header_text(_APACHE_NOTICE) + f"{_OSI}Apache Software License\n",
        {_LICENSE: APACHE_TEXT},
        Said(["Apache-2.0"], ["Apache-2.0"], "statements-agree", []),
    ),
    "name-and-another-file": (
        f"{_OSI}Apache Software License\n",
        {_LICENSE: MIT_TEXT},
        Said(
            ["Apache Software License", "MIT"],
            [],
            None,
            [["Apache Software License", "MIT"]],
        ),
    ),
    "none-and-file": (
        "License: NONE\n",
        {_LICENSE: MIT_TEXT},
        Said([_NONE], [_NONE], "sole-statement", []),
    ),
    "text-of-no-variant": (  # fickling: the classifier states the variant
        "License: GNU LGPL\n" + _LGPL3_PLUS,
        {_LICENSE: (_TEXTS / "fickling-0.1.13-LICENSE").read_bytes()},
        Said(
            ["LGPL-3.0", "LGPL-3.0-or-later"], ["LGPL-3.0-or-later"], "stated-twin", []
        ),
    ),
    "several-texts": (
        "",
        {_LICENSE: MIT_TEXT + b"\n\n" + APACHE_TEXT},
        Said([], [], None, []),
    ),
    # What a package lists beside its licence speaks of others.
    "notice-of-bundled-code": (
        f"{_OSI}Apache Software License\n",
        {_LICENSE: APACHE_TEXT, "licenses/NOTICE": MIT_TEXT, "licenses/AUTHORS": b"Jo"},
        Said(["Apache Software License", "Apache-2.0"], ["Apache-2.0"], "narrowed", []),
    ),
    "vendored": (
        "",
        {_LICENSE: MIT_TEXT, "licenses/pkg/_vendor/x/LICENSE": APACHE_TEXT},
        Said(["MIT"], ["MIT"], "sole-statement", []),
    ),
    "only-in-a-folder": (
        "",
        {"licenses/LICENSES/MIT.txt": MIT_TEXT},
        Said(["MIT"], ["MIT"], "sole-statement", []),
    ),
    "authors-alone": ("", {"licenses/AUTHORS": b"Jane"}, Said([], [], None, [])),
    "two-files": (
        "",
        {"licenses/LICENSE.MIT": MIT_TEXT, "licenses/LICENSE.APACHE": APACHE_TEXT},
        Said(["Apache-2.0", "MIT"], [], None, [["Apache-2.0", "MIT"]]),
    ),
    "name-alone": ("License: BSD\n", _NO_FILES, Said(["BSD"], [], None, [])),  # ply
    "dual-by-name": (  # python-dateutil: a file never narrows several classifiers
        f"License: Dual License\n{_BSD}{_OSI}Apache Software License\n",
        {_LICENSE: APACHE_TEXT},
        Said(["Dual License"], [], None, []),
    ),
    "placeholder": (
        "License: UNKNOWN\n",
        _NO_FILES,
        Said(["expandedlicensing_NoAssertionLicense"], [], None, []),
    ),
    "placeholder-and-file": (
        "License: UNKNOWN\n",
        {_LICENSE: MIT_TEXT},
        Said(["MIT"], ["MIT"], "sole-statement", []),
    ),
    "placeholder-in-the-file": (
        "",
        {_LICENSE: b"NOASSERTION\n"},
        Said(["expandedlicensing_NoAssertionLicense"], [], None, []),
    ),
    "none": (
        "License: NONE\n",
        _NO_FILES,
        Said([_NONE], [_NONE], "sole-statement", []),
    ),
    "headers-differ": (
        f"License: Apache-2.0\n{_MIT}",
        _NO_FILES,
        Said(["Apache-2.0"], [], None, [["Apache-2.0", "MIT License"]]),
    ),
    "header-adds-the-variant": (
        f"License: GPL-2.0\n{_OSI}GNU General Public License v2 or later (GPLv2+)\n",
        _NO_FILES,
        Said(["GPL-2.0"], ["GPL-2.0-or-later"], "stated-twin", []),
    ),
    "silent": ("", _NO_FILES, Said([], [], None, [])),
}


@pytest.mark.parametrize("route", _ROUTES)
@pytest.mark.parametrize("case", _CASES)
def test_an_installed_dependency(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str, route: str
) -> None:
    """One package, the same licences whichever route reads it."""
    headers, files, expected = _CASES[case]
    monkeypatch.syspath_prepend(str(install(tmp_path / "site", headers, files)))
    graph = _ROUTES[route](tmp_path)
    assert said(graph, _package(graph)) == expected


def test_the_command_says_the_same(tmp_path: Path) -> None:
    """The CLI, in a process of its own: the licences, and each line on
    stderr that names the dependency."""
    headers = f"License: Expat license\n{_MIT}"
    site = install(tmp_path / "site", headers, {"LICENSE": MIT_TEXT})
    code = (
        "import sys; sys.path.insert(0, sys.argv.pop(1)); "
        "from pitloom.__main__ import main; sys.exit(main())"
    )
    out = tmp_path / "out.json"
    done = subprocess.run(
        [sys.executable, "-c", code, str(site), "project", str(_project(tmp_path))]
        + ["--offline", "-o", str(out)],
        capture_output=True,
        check=False,
        timeout=300,
    )
    assert done.returncode == 0, done.stderr
    graph = json.loads(out.read_bytes())["@graph"]
    assert said(graph, _package(graph)) == Said(
        ["MIT"], ["MIT"], "statements-agree", []
    )
    lines = done.stderr.decode().splitlines()
    assert [line for line in lines if f"PACKAGE={_DEP}" in line] == [
        "INFO: PACKAGE=loomdep: license: 'Expat license' names no SPDX licence; "
        "passed over for MIT [metadata-no-effect/no-license-named]"
    ]


def _lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        f"{r.levelname} {r.getMessage()}"
        for r in caplog.records
        if "PACKAGE=" in r.getMessage()
    ]


@pytest.mark.parametrize(
    ("headers", "files", "expected"),
    [
        (
            f"License: Apache-2.0\n{_MIT}",
            _NO_FILES,
            [
                "WARNING PACKAGE=loomdep: license: the metadata states two that "
                "differ; kept 'Apache-2.0', dropped 'MIT License'"
            ],
        ),
        # one line for one value, however it is written
        (
            f"License: Public domain\n{_OSI}Public Domain\n".replace(
                "OSI Approved :: ", ""
            ),
            {_LICENSE: MIT_TEXT},
            [
                "INFO PACKAGE=loomdep: license: 'Public domain' names no SPDX "
                "licence; passed over for MIT"
            ],
        ),
        # what is only listed beside the licence states none: nothing to say
        (
            "",
            {_LICENSE: MIT_TEXT, "licenses/AUTHORS": b"Jo Doe\nSam Roe\n" * 9},
            [],
        ),
        (
            "",
            {_LICENSE: MIT_TEXT, "licenses/LICENSE.old": b"Ask us first.\n" * 9},
            [
                "INFO PACKAGE=loomdep: license: '" + "Ask us first. " * 8 + "Ask us f'"
                "... names no SPDX licence; passed over for MIT"
            ],
        ),
        ("License: BSD\n", _NO_FILES, []),
    ],
    ids=["headers-differ", "one-value", "authors", "custom-text", "nothing-beside"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_what_is_said_of_a_dependency(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    headers: str,
    files: Mapping[str, bytes],
    expected: list[str],
) -> None:
    monkeypatch.syspath_prepend(str(install(tmp_path / "site", headers, files)))
    with caplog.at_level(logging.INFO):
        _library(tmp_path)
    assert _lines(caplog) == expected


_SOLE = (["MIT"], ["MIT"], "sole-statement")


def _trove(line: str) -> str:
    return line.removeprefix("Classifier: ").strip()


def _pypi(**info: Any) -> dict[str, Any]:
    return {"classifiers": [], **info}


@pytest.mark.parametrize(
    ("installed", "info", "expected"),
    [
        # one statement in two records is one statement
        (
            {"License": "MIT"},
            _pypi(license="MIT"),
            _SOLE,
        ),
        # the installed copy names a licence: its PyPI record is not asked
        (
            {"License": "MIT"},
            _pypi(license="Apache-2.0"),
            _SOLE,
        ),
        (
            {"License": "UNKNOWN"},
            _pypi(license_expression="MIT"),
            _SOLE,
        ),
        (
            None,
            _pypi(license="MIT License"),
            _SOLE,
        ),
        (
            None,
            _pypi(
                license="BSD", classifiers=[_BSD.removeprefix("Classifier: ").strip()]
            ),
            (["BSD License"], [], None),
        ),
    ],
    ids=["same", "installed-first", "placeholder", "not-installed", "classifier"],
)
def test_a_pypi_record_is_no_second_statement(
    installed: dict[str, str] | None,
    info: dict[str, Any],
    expected: tuple[list[str], list[str], str | None],
) -> None:
    graph = dependency_graph(installed, info)
    assert said(graph, _package(graph, "dep")) == Said(*expected, [])


def test_two_statements_of_a_pypi_record_that_differ() -> None:
    info = _pypi(license="Apache-2.0", classifiers=[_trove(_MIT)])
    graph = dependency_graph(None, info)
    package = _package(graph, "dep")
    assert said(graph, package) == Said(
        ["Apache-2.0"], [], None, [["Apache-2.0", "MIT License"]]
    )
    (note,) = [
        json.loads(e["statement"])
        for e in graph
        if e["type"] == "Annotation" and '"candidates"' in e["statement"]
    ]
    assert [c["source"] for c in note["candidates"]] == [
        "Source: PyPI JSON API | Package: dep",
        "Source: PyPI JSON API | Package: dep | Field: info.classifiers",
    ]


def test_a_hostile_value_is_escaped_in_the_conflict() -> None:
    # it names a licence (GPL), and not which: it differs from the classifier
    info = _pypi(license="Apache-2.0 \u202e GPL", classifiers=[_trove(_MIT)])
    (statement,) = [
        e["statement"]
        for e in dependency_graph(None, info)
        if e["type"] == "Annotation" and '"candidates"' in e["statement"]
    ]
    value = json.loads(statement)["candidates"][0]["value"]
    assert "GPL" in value and "\u202e" not in value and "u202e" in value


def test_a_dependency_with_no_record_has_no_licence() -> None:
    graph = dependency_graph(None, None)
    assert said(graph, _package(graph, "dep")) == Said([], [], None, [])


def test_the_file_a_licence_is_from_is_in_its_entry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    site = install(tmp_path / "site", "", {_LICENSE: MIT_TEXT})
    monkeypatch.syspath_prepend(str(site))
    (element,) = [
        e
        for e in _library(tmp_path)
        if e.get("simplelicensing_licenseExpression") == "MIT"
    ]
    assert (
        f"Source: installed metadata | Package: {_DEP} | File: {_INFO}/{_LICENSE} | "
        "Method: licenseid_detection"
    ) in element["comment"]
