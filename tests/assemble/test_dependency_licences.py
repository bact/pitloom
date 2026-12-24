# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the SBOM says of a dependency's licence: each statement of its
metadata record and of its licence files declared, and one licence
concluded, by the rules of the main package.

See also: tests/assemble/test_root_licences.py (the main package's),
test_dependency_licences_pypi.py (its PyPI record),
test_deps_license_files.py (which files are read) and
tests/_root_licence.py (the reader of an SBOM used here).
"""

from __future__ import annotations

import json
import logging
import subprocess
import sys
from collections.abc import Mapping
from importlib.metadata import metadata
from pathlib import Path

import pytest

from pitloom.assemble.spdx3._deps_license_files import dist_licences
from tests._installed_dependency import (
    BSD,
    DEP,
    INFO,
    LICENSE,
    MIT,
    OSI,
    ROUTES,
    demo_project,
    header_text,
    install,
    library_graph,
    package_id,
)
from tests._root_licence import (
    APACHE_TEXT,
    LGPL3_TEXT,
    MIT_TEXT,
    Said,
    said,
)

# An installed tree is files, and its reader is the operating system's.
pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_TEXTS = Path(__file__).resolve().parents[1] / "fixtures" / "license-texts"
_LGPL3_PLUS = f"{OSI}GNU Lesser General Public License v3 or later (LGPLv3+)\n"
_NO_FILES: Mapping[str, bytes] = {}
_NONE = "expandedlicensing_NoneLicense"


#: The Apache 2.0 notice behind its copyright.
_APACHE_NOTICE = (
    (_TEXTS / "python-dateutil-4.0.0-LICENSE")
    .read_bytes()
    .replace(b"\r\n", b"\n")
    .split(b"\n\nThe above", 1)[0]
)


_EULA = (
    b"You may use this software for evaluation only. You may not copy, modify or "
    b"pass on any part of it without the written consent of Acme Corporation.\n"
)
_GPL2 = "GNU General Public License v2 (GPLv2)"
_LONG_LINE = (
    "GPLv2-or-later with a special exception which allows to use PyInstaller to "
    "build and distribute non-free programs (including commercial ones)"
)
_FOLD = "\n        "
_FOLDED = _LONG_LINE.replace(" which", "\nwhich")

#: Id -> the headers and files of the installed copy, what is said of it.
_CASES: dict[str, tuple[str, Mapping[str, bytes], Said]] = {
    "expression": (
        "License-Expression: Apache-2.0 OR BSD-2-Clause\n",
        # beside a stated SPDX licence no file is read
        {LICENSE: MIT_TEXT},
        Said(
            ["Apache-2.0 OR BSD-2-Clause"],
            ["Apache-2.0 OR BSD-2-Clause"],
            "sole-statement",
            [],
        ),
    ),
    "file-only": (
        "",
        {LICENSE: MIT_TEXT},
        Said(["MIT"], ["MIT"], "sole-statement", []),
    ),
    "name-beside-classifier-and-file": (  # mccabe
        f"License: Expat license\n{MIT}",
        {"LICENSE": MIT_TEXT},
        Said(["MIT"], ["MIT"], "statements-agree", [["Expat license", "MIT"]]),
    ),
    "family-and-member": (  # colorama
        BSD,
        {LICENSE: b"BSD-3-Clause\n"},
        Said(["BSD License", "BSD-3-Clause"], ["BSD-3-Clause"], "narrowed", []),
    ),
    "family-and-another": (
        BSD,
        {LICENSE: MIT_TEXT},
        Said(["BSD License", "MIT"], [], None, [["BSD License", "MIT"]]),
    ),
    "body-classifier-and-file": (  # fickling: one text, the classifier's variant
        header_text(LGPL3_TEXT) + _LGPL3_PLUS,
        {LICENSE: LGPL3_TEXT},
        Said(["LGPL-3.0"], ["LGPL-3.0-or-later"], "stated-twin", []),
    ),
    "body-and-another-file": (
        header_text(MIT_TEXT),
        {LICENSE: APACHE_TEXT},
        Said(["Apache-2.0", "MIT"], [], None, [["Apache-2.0", "MIT"]]),
    ),
    "notice-and-file": (  # a header that is a notice of the file's whole licence
        header_text(_APACHE_NOTICE) + f"{OSI}Apache Software License\n",
        {LICENSE: APACHE_TEXT},
        Said(["Apache-2.0"], ["Apache-2.0"], "statements-agree", []),
    ),
    "name-and-another-file": (
        f"{OSI}Apache Software License\n",
        {LICENSE: MIT_TEXT},
        Said(
            ["Apache Software License", "MIT"],
            [],
            None,
            [["Apache Software License", "MIT"]],
        ),
    ),
    "none-and-file": (
        "License: NONE\n",
        {LICENSE: MIT_TEXT},
        Said([_NONE], [_NONE], "sole-statement", []),
    ),
    "text-of-no-variant": (  # fickling: the classifier states the variant
        "License: GNU LGPL\n" + _LGPL3_PLUS,
        {LICENSE: (_TEXTS / "fickling-0.1.13-LICENSE").read_bytes()},
        Said(
            ["LGPL-3.0", "LGPL-3.0-or-later"], ["LGPL-3.0-or-later"], "stated-twin", []
        ),
    ),
    "several-texts": (
        "",
        {LICENSE: MIT_TEXT + b"\n\n" + APACHE_TEXT},
        Said([], [], None, []),
    ),
    # What a package lists beside its licence speaks of others.
    "notice-of-bundled-code": (
        f"{OSI}Apache Software License\n",
        {LICENSE: APACHE_TEXT, "licenses/NOTICE": MIT_TEXT, "licenses/AUTHORS": b"Jo"},
        Said(["Apache Software License", "Apache-2.0"], ["Apache-2.0"], "narrowed", []),
    ),
    "vendored": (
        "",
        {LICENSE: MIT_TEXT, "licenses/pkg/_vendor/x/LICENSE": APACHE_TEXT},
        Said(["MIT"], ["MIT"], "sole-statement", []),
    ),
    "only-in-a-folder": (
        "",
        {"licenses/LICENSES/MIT.txt": MIT_TEXT},
        Said(["MIT"], ["MIT"], "sole-statement", []),
    ),
    "authors-alone": ("", {"licenses/authors.rst": b"Jane"}, Said([], [], None, [])),
    # a file that speaks of others never says the package's licence
    "text-in-a-notice-alone": (
        "License: Proprietary\n",
        {"licenses/NOTICE": MIT_TEXT, "licenses/README.md": MIT_TEXT},
        Said(["Proprietary"], [], None, []),
    ),
    # REUSE: the file at the top names no licence, the folder does
    "top-file-points-to-the-folder": (
        "",
        {"licenses/LICENSE": b"See LICENSES.", "licenses/LICENSES/MIT.txt": MIT_TEXT},
        Said(["MIT"], ["MIT"], "sole-statement", []),
    ),
    # a top file that may be the licence stops the search
    "top-file-no-licence-text": (
        "",
        {LICENSE: _EULA, "licenses/ext/zlib/LICENSE": MIT_TEXT},
        Said([], [], None, []),
    ),
    "top-file-a-name": (
        "",
        {LICENSE: b"Proprietary\n", "licenses/LICENSES/MIT.txt": MIT_TEXT},
        Said(["Proprietary"], [], None, []),
    ),
    # a pointer leads to LICENSES only
    "top-file-says-nothing": (
        "",
        {LICENSE: b"Copyright 2024 Jane", "licenses/ext/zlib/LICENSE": MIT_TEXT},
        Said([], [], None, []),
    ),
    "a-name-that-holds-vendor": (
        "",
        {"licenses/LICENSES/multivendor-sdk.txt": MIT_TEXT},
        Said(["MIT"], ["MIT"], "sole-statement", []),
    ),
    # a later file would name one licence of several
    "several-at-the-top": (
        "",
        {
            LICENSE: MIT_TEXT + b"\n\n" + APACHE_TEXT,
            "licenses/LICENSES/MIT.txt": MIT_TEXT,
        },
        Said([], [], None, []),
    ),
    "bundled": (
        "",
        {
            "licenses/LICENSE-3RD-PARTY": APACHE_TEXT,
            "licenses/pkg/_vendor/x/LICENSE": APACHE_TEXT,
            "licenses/LICENSES/MIT.txt": MIT_TEXT,
        },
        Said(["MIT"], ["MIT"], "sole-statement", []),
    ),
    "only-bundled": (
        "",
        {"licenses/pkg/_vendor/x/LICENSE": APACHE_TEXT},
        Said([], [], None, []),
    ),
    # another folder is of another component, with no file at the top too
    "only-in-another-folder": (
        "",
        {"licenses/ext/zlib/LICENSE": MIT_TEXT},
        Said([], [], None, []),
    ),
    "top-file-names-the-one-of-the-folder": (
        "",
        {
            LICENSE: b"Licensed under the MIT License, see LICENSES.",
            "licenses/LICENSES/MIT.txt": MIT_TEXT,
        },
        Said(["MIT"], ["MIT"], "sole-statement", []),
    ),
    "top-file-names-another": (
        "",
        {
            LICENSE: b"This program is licensed under the GPL version 2.",
            "licenses/LICENSES/MIT.txt": MIT_TEXT,
        },
        Said([], [], None, []),
    ),
    "one-of-two-at-the-top-leads-there": (
        "",
        {
            LICENSE: b"See LICENSES.",
            "licenses/COPYING": _EULA,
            "licenses/LICENSES/MIT.txt": MIT_TEXT,
        },
        Said([], [], None, []),
    ),
    "top-file-empty": (
        "",
        {LICENSE: b"", "licenses/LICENSES/MIT.txt": MIT_TEXT},
        Said([], [], None, []),
    ),
    "one-licence-in-two-files": (
        "",
        {LICENSE: MIT_TEXT, "licenses/COPYING": b"MIT\n"},
        Said(["MIT"], ["MIT"], "statements-agree", []),
    ),
    "a-long-line": (  # pyinstaller: the exception is not passed over
        f"License: {_LONG_LINE}\n{OSI}{_GPL2}\n",
        _NO_FILES,
        Said([_LONG_LINE], [], None, [["GPL-2.0", _LONG_LINE]]),
    ),
    "a-long-value-folded": (
        f"License: {_LONG_LINE.replace(' which', _FOLD + 'which')}\n{OSI}{_GPL2}\n",
        _NO_FILES,
        Said([_FOLDED], [], None, [["GPL-2.0", _FOLDED]]),
    ),
    "two-files": (
        "",
        {"licenses/LICENSE.MIT": MIT_TEXT, "licenses/LICENSE.APACHE": APACHE_TEXT},
        Said(["Apache-2.0", "MIT"], [], None, [["Apache-2.0", "MIT"]]),
    ),
    "name-alone": ("License: BSD\n", _NO_FILES, Said(["BSD"], [], None, [])),  # ply
    "dual-by-name": (  # python-dateutil: classifiers do not say how they combine
        f"License: Dual License\n{BSD}{OSI}Apache Software License\n",
        {LICENSE: APACHE_TEXT},
        Said(
            ["Apache Software License", "Apache-2.0", "BSD License"],
            [],
            None,
            [["Apache Software License", "Apache-2.0", "BSD License", "Dual License"]],
        ),
    ),
    "placeholder": (
        "License: UNKNOWN\n",
        _NO_FILES,
        Said(["expandedlicensing_NoAssertionLicense"], [], None, []),
    ),
    "placeholder-and-file": (
        "License: UNKNOWN\n",
        {LICENSE: MIT_TEXT},
        Said(["MIT"], ["MIT"], "sole-statement", []),
    ),
    "placeholder-in-the-file": (
        "",
        {LICENSE: b"NOASSERTION\n"},
        Said(["expandedlicensing_NoAssertionLicense"], [], None, []),
    ),
    "none": (
        "License: NONE\n",
        _NO_FILES,
        Said([_NONE], [_NONE], "sole-statement", []),
    ),
    "headers-differ": (
        f"License: Apache-2.0\n{MIT}",
        _NO_FILES,
        Said(["Apache-2.0"], [], None, [["Apache-2.0", "MIT"]]),
    ),
    "header-adds-the-variant": (
        f"License: GPL-2.0\n{OSI}GNU General Public License v2 or later (GPLv2+)\n",
        _NO_FILES,
        Said(["GPL-2.0"], ["GPL-2.0-or-later"], "stated-twin", []),
    ),
    "silent": ("", _NO_FILES, Said([], [], None, [])),
}


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("case", _CASES)
def test_an_installed_dependency(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str, route: str
) -> None:
    """One package, the same licences whichever route reads it."""
    headers, files, expected = _CASES[case]
    monkeypatch.syspath_prepend(str(install(tmp_path / "site", headers, files)))
    graph = ROUTES[route](tmp_path)
    assert said(graph, package_id(graph)) == expected


def test_the_command_says_the_same(tmp_path: Path) -> None:
    """The CLI, in a process of its own: the licences, and each line on
    stderr that names the dependency."""
    headers = f"License: Expat license\n{MIT}"
    site = install(tmp_path / "site", headers, {"LICENSE": MIT_TEXT})
    code = (
        "import sys; sys.path.insert(0, sys.argv.pop(1)); "
        "from pitloom.__main__ import main; sys.exit(main())"
    )
    out = tmp_path / "out.json"
    done = subprocess.run(
        [sys.executable, "-c", code, str(site), "project", str(demo_project(tmp_path))]
        + ["--offline", "-o", str(out)],
        capture_output=True,
        check=False,
        timeout=300,
    )
    assert done.returncode == 0, done.stderr
    graph = json.loads(out.read_bytes())["@graph"]
    assert said(graph, package_id(graph)) == Said(
        ["MIT"], ["MIT"], "statements-agree", [["Expat license", "MIT"]]
    )
    lines = done.stderr.decode().splitlines()
    assert [line for line in lines if f"PACKAGE={DEP}" in line] == [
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
            f"License: Apache-2.0\n{MIT}",
            _NO_FILES,
            [
                "WARNING PACKAGE=loomdep: license: the metadata states two that "
                "differ; kept 'Apache-2.0', dropped 'MIT License'"
            ],
        ),
        # one line for one value, however it is written
        (
            f"License: Public domain\n{OSI}Public Domain\n".replace(
                "OSI Approved :: ", ""
            ),
            {LICENSE: MIT_TEXT},
            [
                "INFO PACKAGE=loomdep: license: 'Public domain' names no SPDX "
                "licence; passed over for MIT"
            ],
        ),
        # what is only listed beside the licence states none: nothing to say
        (
            "",
            {LICENSE: MIT_TEXT, "licenses/AUTHORS": b"Jo Doe\nSam Roe\n" * 9},
            [],
        ),
        (
            "",
            {LICENSE: MIT_TEXT, "licenses/LICENSE.old": b"Ask us first.\n" * 9},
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
        library_graph(tmp_path)
    assert _lines(caplog) == expected


def test_the_file_a_licence_is_from_is_in_its_entry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    site = install(tmp_path / "site", "", {LICENSE: MIT_TEXT})
    monkeypatch.syspath_prepend(str(site))
    (element,) = [
        e
        for e in library_graph(tmp_path)
        if e.get("simplelicensing_licenseExpression") == "MIT"
    ]
    assert (
        f"Source: installed metadata | Package: {DEP} | File: {INFO}/{LICENSE} | "
        "Method: licenseid_detection"
    ) in element["comment"]


def test_a_notice_of_another_licence_is_a_second_statement(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    headers = header_text(_APACHE_NOTICE) + MIT
    monkeypatch.syspath_prepend(str(install(tmp_path / "site", headers, {})))
    graph = library_graph(tmp_path)
    found = said(graph, package_id(graph))
    assert (found.concluded, len(found.conflicts)) == ([], 1)


@pytest.mark.parametrize(
    "name",
    [
        "ACKNOWLEDGEMENTS.txt",
        "AUTHORS.md",
        "CHANGELOG.md",
        "CHANGES",
        "CODE_OF_CONDUCT.md",
        "CONTRIBUTORS",
        "CREDITS",
        "LICENSE.dependencies",
        "LICENSE-3RD-PARTY",
        "LICENSE.3rd party",
        "LICENSE_3rd_parties",
        "LICENSE.bundled",
        "LICENSE.vendors",
        "LICENSE_VENDORED",
        "NOTICE",
        "OPEN_SOURCE_LICENSES.txt",
        "README.md",
        "THANKS",
        "THIRDPARTYLICENSES",
        "ThirdPartyNotices.txt",
        "third-party.txt",
    ],
)
def test_a_file_that_speaks_of_others_is_no_licence_of_the_package(
    name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    files = {f"licenses/{name}": APACHE_TEXT}
    monkeypatch.syspath_prepend(str(install(tmp_path / "site", "", files)))
    assert not dist_licences(DEP, metadata(DEP), None, "s")


def test_a_top_file_that_is_missing_may_be_the_licence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    files = {"licenses/LICENSES/MIT.txt": MIT_TEXT}
    site = install(tmp_path / "site", "License-File: LICENSE\n", files)
    monkeypatch.syspath_prepend(str(site))
    assert not dist_licences(DEP, metadata(DEP), None, "s")
