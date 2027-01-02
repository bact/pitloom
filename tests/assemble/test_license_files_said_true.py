# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The line of a licence file says what the SBOM holds: a file that names no
licence alone, that holds a value, or that is no text.

See also: tests/assemble/test_license_files_said.py (the lines of a file that
is read, and whether a dependency's are said) and
tests/assemble/test_license_files_own_words.py (a package's own terms).
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.core.license_text_ref import text_ref
from pitloom.logging_config import CODE_ATTR
from tests._lfs import lfs_pointer_bytes
from tests._root_licence import APACHE_TEXT, MIT_TEXT, ROUTES, Sources, said

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_OWN = (
    b"ACME Software Terms\n\nYou may look at this software on Tuesdays, when the "
    b"office is open. You may not feed it after midnight. Any use on a Wednesday "
    b"needs a letter from the president of ACME, signed twice.\n"
)
_OWN_TEXT = _OWN.decode().strip()
#: Two licences hold this wording of the Apache grant.
_GRANT = (
    b'Licensed under the Apache License, Version 2.0 (the "License");\n'
    b"you may not use this file except in compliance with the License.\n"
    b"You may obtain a copy of the License at the usual place.\n"
)
#: The Apache 2.0 notice, a part of the file only.
_NOTICE = (
    b'Licensed under the Apache License, Version 2.0 (the "License");\n'
    b"you may not use this file except in compliance with the License.\n"
    b"You may obtain a copy of the License at\n\n"
    b"    http://www.apache.org/licenses/LICENSE-2.0\n\n"
    b"Unless required by applicable law or agreed to in writing, software\n"
    b'distributed under the License is distributed on an "AS IS" BASIS,\n'
    b"WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.\n"
    b"See the License for the specific language governing permissions and\n"
    b"limitations under the License.\n"
    b"\nThe bundled fonts are the work of others and keep their own terms,\n"
    b"which are written beside each of them.\n"
)
#: The MIT text with one word in five changed.
_NEAR = b" ".join(
    b"quux" if n % 14 in (3, 8, 13) else word
    for n, word in enumerate(MIT_TEXT.split(b" "))
)
#: The MIT text with one term changed; LicenseID scores it over the gate.
_CHANGED = MIT_TEXT.replace(b"shall be included", b"need not be included")
_PDF = b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n" + bytes(range(256)) * 4
_RTF = b"{\\rtf1\\ansi " + _OWN.replace(b"\n", b" ") + b"}"

_READ = "licence file read as {}"
_NONE = "licence file names no licence; none read from it"
_NOT_TEXT = (
    "licence file is not plain UTF-8 text; no licence read from it, "
    "so Pitloom concludes no licence"
)
_VALUE = "licence file holds '{}', no SPDX licence; declared as written"
_TIE = "matches several licences alike (SHL-0.5, SHL-0.51); none read from it"
_NEAR_MIT = (
    "closest to MIT, whose whole text was not found in it; no licence read from it"
)
_SEVERAL = "holds several licences (Apache-2.0, MIT); none concluded from it"
_UNKNOWN = "no known licence's text; none read from it"
_BESIDE = ", and none concluded beside {}"

#: By case: the licence stated, the files, what is declared and concluded, and
#: the line said of each file.
_CASES: dict[
    str, tuple[str, dict[str, bytes], list[str], list[str], dict[str, str]]
] = {
    # one line that is no SPDX licence is declared: the line says so
    "broken": (
        "",
        {"LICENSE": b"MIT OR Foo\n"},
        ["MIT OR Foo"],
        [],
        {"LICENSE": _VALUE.format("MIT OR Foo")},
    ),
    "dual": (
        "",
        {"LICENSE": b"Dual\n"},
        ["Dual"],
        [],
        {"LICENSE": _VALUE.format("Dual")},
    ),
    "one-word": (
        "MIT",
        {"LICENSE": b"Dual\n"},
        ["MIT"],
        [],
        {"LICENSE": _UNKNOWN + _BESIDE.format("MIT")},
    ),
    "placeholder": (
        "",
        {"LICENSE": b"UNKNOWN\n"},
        ["expandedlicensing_NoAssertionLicense"],
        [],
        {
            "LICENSE": "licence file holds the placeholder 'UNKNOWN'; NOASSERTION "
            "unless another source states a licence"
        },
    ),
    "a-name-is-the-licence": (
        "",
        {"LICENSE": b"MIT License\n"},
        ["MIT"],
        ["MIT"],
        {"LICENSE": _READ.format("MIT")},
    ),
    # a tie
    "tie": ("", {"LICENSE": _GRANT}, [], [], {"LICENSE": _TIE}),
    "notice-as-stated": (
        "Apache-2.0",
        {"LICENSE": _NOTICE},
        ["Apache-2.0"],
        ["Apache-2.0"],
        {"LICENSE": "licence file names Apache-2.0, as stated"},
    ),
    "notice-as-stated-and-another-file": (
        "Apache-2.0",
        {"LICENSE": APACHE_TEXT, "COPYING": _NOTICE},
        ["Apache-2.0"],
        ["Apache-2.0"],
        {
            "LICENSE": _READ.format("Apache-2.0"),
            "COPYING": "licence file names Apache-2.0, as stated",
        },
    ),
    "notice-as-another-file": (
        "",
        {"LICENSE": APACHE_TEXT, "COPYING": _NOTICE},
        ["Apache-2.0"],
        ["Apache-2.0"],
        {
            "LICENSE": _READ.format("Apache-2.0"),
            "COPYING": "licence file names Apache-2.0, as another file does",
        },
    ),
    "tie-blocks": (
        "MIT",
        {"LICENSE": _GRANT},
        ["MIT"],
        [],
        {"LICENSE": _TIE + _BESIDE.format("MIT")},
    ),
    # a near miss is never the licence it is close to
    "near-miss": ("", {"LICENSE": _NEAR}, [], [], {"LICENSE": _NEAR_MIT}),
    "near-miss-as-stated": (
        "MIT",
        {"LICENSE": _NEAR},
        ["MIT"],
        [],
        {"LICENSE": _NEAR_MIT + _BESIDE.format("MIT")},
    ),
    "near-miss-blocks": (
        "ISC",
        {"LICENSE": _NEAR},
        ["ISC"],
        [],
        {"LICENSE": _NEAR_MIT + _BESIDE.format("ISC")},
    ),
    # only the tie is why: a notice of the licence stated agrees with it
    "one-of-two-blocks": (
        "Apache-2.0",
        {"LICENSE": _GRANT, "COPYING": _NOTICE},
        ["Apache-2.0"],
        [],
        {
            "LICENSE": _TIE + _BESIDE.format("Apache-2.0"),
            "COPYING": "only a notice or fragment of Apache-2.0; not concluded "
            "without a stated licence that agrees",
        },
    ),
    "two-block": (
        "MIT",
        {"LICENSE": _GRANT, "COPYING": _NEAR},
        ["MIT"],
        [],
        {
            "LICENSE": _TIE + _BESIDE.format("MIT"),
            "COPYING": _NEAR_MIT + _BESIDE.format("MIT"),
        },
    ),
    # a changed term is no wording of the licence, however high the score
    "changed-term": (
        "MIT",
        {"LICENSE": _CHANGED},
        ["MIT"],
        [],
        {"LICENSE": _NEAR_MIT + _BESIDE.format("MIT")},
    ),
    "changed-term-beside-its-own-text": (
        "",
        {"LICENSE": MIT_TEXT, "COPYING": _CHANGED},
        ["MIT"],
        [],
        {
            "LICENSE": _READ.format("MIT"),
            "COPYING": _NEAR_MIT + _BESIDE.format("MIT"),
        },
    ),
    "own-text-beside-a-changed-term": (
        "",
        {"LICENSE": _CHANGED, "COPYING": _OWN},
        [],
        [],
        {"LICENSE": _NEAR_MIT, "COPYING": _NONE},
    ),
    # beside what is stated, not the variant that would be concluded of it
    "near-miss-blocks-a-family": (
        "GPLv2",
        {"LICENSE": _NEAR},
        ["GPL-2.0"],
        [],
        {"LICENSE": _NEAR_MIT + _BESIDE.format("GPL-2.0")},
    ),
    "several-blocks": (
        "ISC",
        {"LICENSE": MIT_TEXT + b"\n\n" + APACHE_TEXT},
        ["ISC"],
        [],
        {"LICENSE": f"{_SEVERAL}, nor beside ISC"},
    ),
    "several-holds-the-stated-one": (
        "MIT",
        {"LICENSE": MIT_TEXT + b"\n\n" + APACHE_TEXT},
        ["MIT"],
        ["MIT"],
        {"LICENSE": _SEVERAL},
    ),
    # what applies is open: the own words are not all there is
    "own-text-beside-several": (
        "",
        {"LICENSE": MIT_TEXT + b"\n\n" + APACHE_TEXT, "COPYING": _OWN},
        [],
        [],
        {"LICENSE": _SEVERAL, "COPYING": _NONE},
    ),
    "own-text-beside-a-tie": (
        "",
        {"LICENSE": _GRANT, "COPYING": _OWN},
        [],
        [],
        {"LICENSE": _TIE, "COPYING": _NONE},
    ),
    # only a text is a licence
    "pdf": ("", {"LICENSE": _PDF}, [], [], {"LICENSE": _NOT_TEXT}),
    "rtf": ("", {"LICENSE.txt": _RTF}, [], [], {"LICENSE.txt": _NOT_TEXT}),
    "utf-16": (
        "",
        {"LICENSE": _OWN.decode().encode("utf-16")},
        [],
        [],
        {"LICENSE": _NOT_TEXT},
    ),
    "latin-1": (
        "",
        {"LICENSE": _OWN + b"Soci\xe9t\xe9\n"},
        [],
        [],
        {"LICENSE": _NOT_TEXT},
    ),
    "nul": ("", {"LICENSE": _OWN + b"\x00\n"}, [], [], {"LICENSE": _NOT_TEXT}),
    "blank": ("", {"LICENSE": b"\n  \n"}, [], [], {}),
    "bom": (
        "",
        {"LICENSE": b"\xef\xbb\xbf" + _OWN},
        [_OWN_TEXT],
        [],
        {
            "LICENSE": f"no known licence's text; declared as {text_ref(_OWN_TEXT)}, "
            "none concluded"
        },
    ),
    # copies and templates are no licence files
    "not-licence-files": (
        "",
        dict.fromkeys(
            ("LICENSE.orig", "LICENSE.rej", "LICENSE.bak", "LICENSE~")
            + ("LICENSE-HEADER", "license_header.txt", "LICENSE.old", "LICENSE.pdf"),
            _OWN,
        ),
        [],
        [],
        {},
    ),
}


def _said_of_files(caplog: pytest.LogCaptureFixture) -> dict[str, str]:
    """By licence file, the line on it, which is one."""
    found: dict[str, str] = {}
    for record in caplog.records:
        shown, _, text = record.getMessage().partition(": ")
        name = shown.removeprefix("FILE=").rpartition(":")[2]
        is_conflict = getattr(record, CODE_ATTR, "") == "license-conflict/license-file"
        if not shown.startswith("FILE=") or is_conflict:
            continue
        if name.upper().startswith(("LIC", "COP")):
            assert name not in found
            found[name] = text
    return found


@pytest.mark.parametrize("route", ["directory", "sdist"])
@pytest.mark.parametrize("case", _CASES)
def test_the_line_says_what_is_declared(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, route: str, case: str
) -> None:
    stated, files, declared, concluded, lines = _CASES[case]
    table = f'license = {{text = "{stated}"}}\n' if stated else ""
    headers = f"License: {stated}\n" if stated else ""
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES[route](tmp_path, Sources(table, headers, files)))
    assert (found.declared, found.concluded) == (declared, concluded)
    assert _said_of_files(caplog) == lines


@pytest.mark.parametrize("route", ["directory", "hook", "sdist"])
@pytest.mark.parametrize(
    ("data", "declared"), [(_RTF, []), (_OWN, [_OWN_TEXT])], ids=["rtf", "text"]
)
def test_a_file_table_declares_text_only(
    tmp_path: Path, route: str, data: bytes, declared: list[str]
) -> None:
    sources = Sources('license = {file = "LICENSE.rtf"}\n', "", {"LICENSE.rtf": data})
    assert said(ROUTES[route](tmp_path, sources)).declared == declared


def test_a_pointer_shipped_in_an_sdist_is_said(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Nobody can pull it: the line names no command."""
    pointer = lfs_pointer_bytes(MIT_TEXT, eol="\n")
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES["sdist"](tmp_path, Sources("", "", {"LICENSE": pointer})))
    assert not found.declared
    assert _said_of_files(caplog) == {
        "LICENSE": "Git LFS pointer, not the licence text; no licence read from it, "
        "so Pitloom concludes no licence"
    }
