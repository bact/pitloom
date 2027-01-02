# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence file in words of its own that leaves the licence stated beside it as it
is, and one that may hold further terms.

See also: tests/assemble/test_license_files_own_words.py (what the SBOM holds) and
tests/assemble/test_model_licences.py (AI models).
"""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_model_sbom
from pitloom.core import claim as cm
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._license_limits import restricts
from pitloom.extract._license_own_words import (
    is_custom_licence_text,
    is_unrecognised,
)
from pitloom.extract._license_root_read import read_alone
from pitloom.extract._license_words_beside import (
    is_notice_alone,
    tells_licence_beside,
)
from pitloom.logging_config import CODE_ATTR, detail_lines
from tests._installed_dependency import install, library_graph, package_id
from tests._root_licence import (
    APACHE_TEXT,
    MIT_TEXT,
    ROUTES,
    Sources,
    graph_of_sbom,
    said,
)
from tests._wheel_models import safetensors_bytes

pytestmark = pytest.mark.platform

_EITHER = "This software is made available under the terms of *either* of {}."
_FILES = ("LICENSE.APACHE", "LICENSE.MIT")

_BY_NC = "Creative Commons Attribution-NonCommercial"
_POLYFORM = (
    "PolyForm Noncommercial\nhttps://polyformproject.org/licenses/noncommercial/1.0.0"
)
_IN_USE = [
    ("Copyright (c) 2020 Ann\n\nReleased under the BSD license.", ["BSD-3-Clause"]),
    ("This project is BSD licensed.", ["BSD-3-Clause"]),
    ("Licensed under Apache 2.0, see the web site.", ["Apache-2.0"]),
    ("This is GPLv2 software.", ["GPL-2.0-only"]),
    ("It is free software: GPLv3 or later.", ["GPL-3.0-or-later"]),
    ("Under the GNU GPL v3.", ["GPL-3.0-only"]),
    ("Distributed under the PSF license. Changes by Ann.", ["PSF-2.0"]),
]


@pytest.mark.parametrize(
    "text",
    [
        "Not for sale.",
        "You may\nnot use it at work.",
        "It must not be shared.",
        "Copies shall not be made.",
        "No sale of this work.",
        "Do not redistribute.",
        "It cannot be sold.",
        "Commercial use is not permitted.",
        "Commercial use is prohibited.",
        "For non-commercial use.",
        "Noncommercial use.",
        "Research only.",
        "For research and teaching purposes only.",
        "For academic use.",
        "Only for members.",
        "Ask first: no copies without written agreement.",
        "No use without the prior written consent of Acme.",
        "Additional terms apply.",
        "With other restrictions.",
        "With additional use restrictions.",
        "MIT License + Commons\nClause",
        "No resale.",
        "Rental needs a licence.",
        "A commercial license is needed at work.",
        "Proprietary and confidential.",
        "No commercial use.",
        "The software may only be used for research.",
        "Use is limited to research.",
        "Its use is restricted to members.",
        "For testing purposes only.",
        "This may be used solely at Acme.",
        "Commercial use requires a paid license.",
        "Not to be sold.",
        "Don't sell it.",
        "You can't sell it.",
        "You can not copy it.",
        "\u03b1\u03b2",
        # for use that makes no money only, in a script that is not read
        "\u975e\u5546\u7528",
    ],
)
def test_a_phrase_that_restricts(text: str) -> None:
    assert restricts(text)
    # it does so beside the name of the licence stated
    named = f"Licensed under the MIT License. {text}"
    assert not tells_licence_beside(named, ["MIT"], ["LICENSE"])
    assert tells_licence_beside("Licensed under the MIT License.", ["MIT"], [])


@pytest.mark.parametrize(
    "text",
    [
        "The source code is not the copyright of any single person.",
        "It does not include the database.",
        "The only licence is this one.",
        "Including, but not limited to, the warranties of fitness.",
        "It is not covered by any warranty.",
        "Submitted by you, without any additional terms or conditions.",
        "Shared without additional restrictions.",
        "Do not edit this section.",
        "Merci \xe0 \u0141ukasz et \u1ea4n.",
        "Copyright (c) 2020 \u5f20\u4e09\nAll of it is free.",
        "Lines of 5 \u03bcm, in a \ufb01le.",
        'Licensed under the Apache License, Version 2.0 (the "License"); you may not '
        "use this file except in compliance with the License.",
    ],
)
def test_words_that_restrict_nothing(text: str) -> None:
    assert not restricts(text)


@pytest.mark.parametrize(
    ("text", "licences", "files", "expected"),
    [
        # by the name or the id of the licence, or of one of an expression
        ("Under the Mozilla Public License, v. 2.0.", ["MPL-2.0"], [], True),
        ("Under the Mozilla Public License, v. 2.0.", ["MIT"], [], False),
        ("Released as Apache-2.0, all of it.", ["Apache-2.0 OR MIT"], [], True),
        ("THIS OR THAT, AS YOU LIKE.", ["Apache-2.0 OR MIT"], [], False),
        ("Summit licence", ["MIT"], [], False),
        # by the file that holds its text
        (_EITHER.format(" or ".join(_FILES)), ["Apache-2.0 OR MIT"], _FILES, True),
        (_EITHER.format(" or ".join(_FILES)), ["Zlib"], ["LICENSE.ZLIB"], False),
        ("See the LICENSE file.", ["Zlib"], ["LICENSE"], True),
        ("The terms are in `LICENSE`.", ["Zlib"], ["LICENSE"], True),
        ("The [LICENSE] file has the terms.", ["Zlib"], ["LICENSE"], True),
        ("LICENSE\n\nPay the author.", ["Zlib"], ["LICENSE"], False),
        ("See the LICENSE.old file.", ["Zlib"], ["LICENSE"], False),
        ("See MY-LICENSE.", ["Zlib"], ["LICENSE"], False),
        ("See `LICENSE`.", ["Zlib"], ["licenses/LICENSE"], True),
        ("All is under LICENSE", ["Zlib"], ["LICENSE"], True),
        ("Use the LICENSE file.", ["Zlib"], ["LICENSE"], True),
        ("Read LICENSE", ["Zlib"], ["LICENSE"], False),
        ("See the LICENSES/MIT.txt file", ["Zlib"], ["a/LICENSES/MIT.txt"], True),
        ("see LICENSES/MIT", ["Zlib"], ["a/LICENSES/MIT"], True),
        ("MIT.txt has it", ["Zlib"], ["a/LICENSES/MIT.txt"], True),
        ("see ./LICENSE.MIT.", ["Zlib"], ["LICENSE.MIT"], True),
        ("see vendor/LICENSE", ["Zlib"], ["LICENSE"], False),
        ("see https://acme.example/LICENSE.MIT", ["Zlib"], ["LICENSE.MIT"], False),
        ("see ... and pay", ["Zlib"], ["LICENSE"], False),
        ("../LICENSE", ["Zlib"], ["LICENSE"], True),
        ("See ../LICENSE.txt", ["Zlib"], ["LICENSE.txt"], True),
        ("Please refer to LICENSE.", ["Zlib"], ["LICENSE"], True),
        ("See: LICENSE", ["Zlib"], ["LICENSE"], True),
        ("The file called LICENSE.", ["Zlib"], ["LICENSE"], True),
        (f"see{' ' * 30}LICENSE", ["Zlib"], ["LICENSE"], True),
        # by a name in use, alone in its part of a sentence
        *((text, licences, [], True) for text, licences in _IN_USE),
        ("This is not under the BSD license.", ["BSD-3-Clause"], [], False),
        ("It is code, not BSD.", ["BSD-3-Clause"], [], False),
        ("Under the BSD 2-clause license.", ["BSD-3-Clause"], [], False),
        ("Under a BSD-like license.", ["BSD-3-Clause"], [], False),
        ("Under the BSD license of Acme.", ["BSD-3-Clause"], [], False),
        ("This is GPLv2 software.", ["GPL-3.0-only"], [], False),
        # by holding no more than copyright lines
        ("Copyright (c) 2020 Ann Example\n", ["Zlib"], [], True),
        ("Copyright (c) 2020 Ann Example\nPay her.\n", ["Zlib"], [], False),
        ("Acme Licence", ["Zlib"], ["LICENSE"], False),
        # the limit of the licence's own name, and another
        (f"Under {_BY_NC} 4.0 International.", ["CC-BY-NC-4.0"], [], True),
        (f"Under {_BY_NC} 4.0, for research only.", ["CC-BY-NC-4.0"], [], False),
        (f"Under {_BY_NC} 4.0 or MIT.", ["MIT"], [], False),
        ("PolyForm Noncommercial.", ["PolyForm-Noncommercial-1.0.0"], [], True),
        ("PolyForm Noncommercial, or MIT.", ["MIT"], [], False),
        (_POLYFORM, ["PolyForm-Noncommercial-1.0.0"], [], True),
    ],
)
def test_what_tells_the_licence_stated_beside_it(
    text: str, licences: list[str], files: list[str], expected: bool
) -> None:
    assert tells_licence_beside(text, licences, files) is expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("* Copyright (c) 2020 Ann Example\n\nAll rights reserved.\n---\n", True),
        ("Copyright (c) 2020 Ann Example\nAll rights reserved by its terms.\n", False),
        ("", True),
        # and a heading that names no licence
        ("# License\n\nCopyright (c) 2020 Ann Example\n", True),
        ("The Licence:\n============\n", True),
        ("COPYRIGHT AND LICENSE\n", True),
        ("Copyright notice\n", True),
        ("Acme License\n", False),
        ("License to kill\n", False),
    ],
)
def test_a_file_of_copyright_lines_alone(text: str, expected: bool) -> None:
    assert is_notice_alone(text) is expected


_PAY = b"Pay the author.\n"
_BOTH = {"LICENSE.APACHE": APACHE_TEXT, "LICENSE.MIT": MIT_TEXT}


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize(
    ("stated", "files", "is_open"),
    [
        ("MIT", {"LICENSE": _PAY}, True),
        ("MIT", {"LICENSE": _PAY, "LICENSE.MIT": MIT_TEXT}, True),
        ("MIT", {"LICENSE": b"Licensed under the MIT license.\n"}, False),
        (
            "Apache-2.0 OR MIT",
            {"LICENSE": _EITHER.format(" or ".join(_FILES)).encode(), **_BOTH},
            False,
        ),
        # a file that is not named as a licence file is no licence of the package
        ("MIT", {"LICENSE": MIT_TEXT, "NOTICE": _PAY}, False),
    ],
    ids=["short", "beside-its-text", "names", "points", "notice"],
)
def test_the_licence_stated_beside_a_file_in_its_own_words(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    route: str,
    stated: str,
    files: dict[str, bytes],
    is_open: bool,
) -> None:
    """The licence is declared; where the file may be further terms, none is
    concluded and one ``WARNING:`` says why."""
    sources = Sources(
        f'license = "{stated}"\n', f"License-Expression: {stated}\n", files
    )
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES[route](tmp_path, sources))
    assert stated in found.declared
    assert found.concluded == ([] if is_open else [stated])
    warned = [r for r in caplog.records if r.levelno == logging.WARNING]
    codes = [getattr(r, CODE_ATTR, "") for r in warned]
    assert codes == ["license-ambiguous/custom-text"] * is_open


_TERMS = b"Acme terms.\nThis software is proprietary. You may not sell it.\n"


@pytest.mark.parametrize(
    ("licences", "files", "expected"),
    [
        (["DocumentRef-a:LicenseRef-Acme"], 1, True),
        (["LicenseRef-Acme", "MIT"], 1, False),
        (["LicenseRef-Acme"], 0, False),
        ([], 1, False),
    ],
)
def test_the_text_of_a_custom_licence(
    licences: list[str], files: int, expected: bool
) -> None:
    assert is_custom_licence_text(licences, files) is expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Dual", True),
        ("Foo OR\nBar", True),
        # each has a line of its own
        ("MIT OR Foo", False),
        ("acme words " * 40_000, False),
        ("{\\rtf1 Terms of Acme" + " of some more words" * 20 + "}", False),
        ("UNKNOWN", False),
    ],
    ids="word lines broken over-cap rtf placeholder".split(),
)
def test_a_file_that_is_no_known_licence(text: str, expected: bool) -> None:
    source = cm.SourceRef(label="LICENSE")
    read = read_alone(StatedLicence(text, source, is_file=True), beside_stated=True)
    assert read is not None
    assert is_unrecognised(read) is expected


_UNDER_MIT = b"Licensed under the MIT license"
#: Copyright lines only, with more words than a text that is too short to match.
_HOLDERS = b"# License\n\n%bAll rights reserved.\n" % b"".join(
    b"Copyright (c) %d Ann Example and Bob Example\n" % year
    for year in range(2016, 2026)
)
_MORE_TERMS = b"More terms of Acme.\nPay the author.\n"


@pytest.mark.parametrize("route", [*ROUTES, "dependency", "model"])
@pytest.mark.parametrize(
    ("stated", "files", "blocking"),
    [
        ("LicenseRef-Acme", {"LICENSE": _TERMS}, 0),
        ("licenseref-acme", {"LICENSE": _TERMS}, 0),
        ("LicenseRef-A OR LicenseRef-B", {"LICENSE": _TERMS}, 0),
        ("LicenseRef-Acme", {"LICENSE": _TERMS, "COPYING": _HOLDERS}, 0),
        ("LicenseRef-Acme", {"LICENSE": _TERMS, "LICENSE-B": _MORE_TERMS}, 2),
        ("MIT AND LicenseRef-Acme", {"LICENSE": _TERMS}, 1),
        ("LicenseRef-loom-text-0123456789abcdef", {"LICENSE": _TERMS}, 1),
        # the file that names the licence is not why
        ("MIT", {"LICENSE": _MORE_TERMS, "LICENSE-B": _UNDER_MIT + b".\n"}, 1),
        ("MIT", {"LICENSE": _UNDER_MIT + b", for research only.\n"}, 1),
        ("cc-by-4.0", {"LICENSE": b"Released under CC BY 4.0."}, 0),
        ("cc-by-nc-sa-4.0", {"LICENSE": b"Released under CC BY-NC-SA 4.0."}, 0),
        ("mit-0", {"LICENSE": b"Released under the MIT No Attribution."}, 0),
    ],
    ids="one small-letters two-ids holders two-files listed-too made-of-a-text "
    "beside-a-name name-and-limit by by-nc-sa mit-0".split(),
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_which_files_leave_a_licence_open(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    route: str,
    stated: str,
    files: dict[str, bytes],
    blocking: int,
) -> None:
    """One file of a custom licence is its text; and so many *blocking* files are
    said to leave the licence open."""
    headers = f"License-Expression: {stated}\n"
    subject = None
    with caplog.at_level(logging.INFO, logger="pitloom"), detail_lines(True):
        if route == "dependency":
            listed = {f"licenses/{name}": text for name, text in files.items()}
            site = install(tmp_path / "site", headers, listed)
            monkeypatch.syspath_prepend(str(site))
            graph = library_graph(tmp_path, read_files=True)
            subject = package_id(graph)
        elif route == "model":
            graph = _model_graph(tmp_path / "m", stated, files)
            (subject,) = [e["spdxId"] for e in graph if e["type"] == "ai_AIPackage"]
        else:
            sources = Sources(f'license = "{stated}"\n', headers, files)
            graph = ROUTES[route](tmp_path, sources)
    found = said(graph, subject)
    assert [one.casefold() for one in found.declared] == [stated.casefold()]
    assert found.concluded == ([] if blocking else found.declared)
    codes = [getattr(r, CODE_ATTR, "") for r in caplog.records]
    assert codes.count("license-ambiguous/custom-text") == blocking


def _model_graph(
    folder: Path, stated: str, files: dict[str, bytes]
) -> list[dict[str, Any]]:
    pytest.importorskip("safetensors")
    folder.mkdir()
    data = safetensors_bytes(metadata={"k": "v", "modelspec.license": stated})
    (folder / "m.safetensors").write_bytes(data)
    for name, text in files.items():
        (folder / name).write_bytes(text)
    return graph_of_sbom(generate_model_sbom(folder))


_APACHE = "License :: OSI Approved :: Apache Software License"


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize(
    ("value", "classifier", "text", "is_concluded"),
    [
        ("", _APACHE, "See LICENSE.", True),
        ("", _APACHE, "Licensed under the Apache License 2.0.", True),
        ("Apache", "", "See LICENSE.", True),
        ("", _APACHE, "For students only, see LICENSE.", False),
        ("Dual", "", "See LICENSE.", False),
        ("", "", "See LICENSE.", False),
    ],
    ids="family names value limit dual none".split(),
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_name_of_no_one_licence_tells_of_the_file(
    tmp_path: Path,
    route: str,
    value: str,
    classifier: str,
    text: str,
    is_concluded: bool,
) -> None:
    """Metadata with less than an id says which licence the file is: it is no file
    alone, whatever the other file says."""
    table = f'license = {{text = "{value}"}}\n' if value else ""
    table += f'classifiers = ["{classifier}"]\n' if classifier else ""
    headers = f"License: {value}\n" if value else ""
    headers += f"Classifier: {classifier}\n" if classifier else ""
    files = {"LICENSE": APACHE_TEXT, "COPYING": text.encode()}
    found = said(ROUTES[route](tmp_path, Sources(table, headers, files)))
    assert bool(found.concluded) is is_concluded


@pytest.mark.parametrize(
    ("value", "is_concluded"),
    [
        ("This is MIT software.\nMade by Ann Example.", True),
        ("See the LICENSE file\nfor details.", True),
        ("MIT License\nfor students only", False),
    ],
)
def test_a_value_of_several_lines_of_a_model(
    tmp_path: Path, value: str, is_concluded: bool
) -> None:
    graph = _model_graph(tmp_path / "m", value, {"LICENSE": MIT_TEXT})
    (subject,) = [one["spdxId"] for one in graph if one["type"] == "ai_AIPackage"]
    assert bool(said(graph, subject).concluded) is is_concluded


def test_a_listed_licence_file_needs_no_licence_file_s_name(tmp_path: Path) -> None:
    files = {"LICENSE": MIT_TEXT, "pay.txt": _PAY}
    for listed, concluded in (("", ["MIT"]), ("License-File: pay.txt\n", [])):
        sources = Sources("", f"License-Expression: MIT\n{listed}", files)
        folder = tmp_path / str(len(listed))
        folder.mkdir()
        assert said(ROUTES["wheel"](folder, sources)).concluded == concluded


@pytest.mark.parametrize(
    "unit",
    [
        "file ",
        "in the ",
        "LICENSE ",
        "a/",
        "LICENSE/",
        ". ",
        ".\n",
        "! ",
        "- \n",
        "3, ",
        "licen",
        "http",
    ],
)
def test_a_long_run_takes_no_longer(unit: str) -> None:
    """A bound far above what it takes, and far below what a scan of the run from
    each of its places does."""
    text = f"{unit * (100_000 // len(unit))}x"
    start = time.monotonic()
    assert not tells_licence_beside(text, ["Zlib"], ["LICENSE"]) or "LIC" in unit
    assert time.monotonic() - start < 10


def test_with_no_metadata_a_second_file_leaves_the_licence_open(tmp_path: Path) -> None:
    """Though it names the licence of the other: the package's may be either."""
    files = {
        "LICENSE": b"Licensed under the MIT license.\nAsk.\n",
        "LICENSE-B": MIT_TEXT,
    }
    assert said(ROUTES["directory"](tmp_path, Sources("", "", files))).concluded == []
