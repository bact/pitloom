# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licences the main package declares and the one Pitloom concludes, on
each route: a directory, the Hatchling hook, an sdist, ``embed-wheel``,
a wheel (which holds no ``CITATION.cff`` or ``codemeta.json``).

See also: tests/extract/test_license_root.py (the rules, statement by
statement) and tests/assemble/test_fragments_concluded.py (a fragment that
concludes otherwise).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import generate_project_sbom
from pitloom.assemble.spdx3._license_conclusion import attach_package_licenses
from pitloom.core.creation import CreationMetadata
from pitloom.core.project import ProjectMetadata
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.extract._license_root import RootLicence, RootLicences
from tests._code_records import coded
from tests._license_graph import project_graph
from tests._root_licence import (
    APACHE_TEXT,
    LGPL3_TEXT,
    LGPL_TEXT,
    MIT_TEXT,
    ROUTES,
    Said,
    Sources,
    main_package,
    said,
    write_project,
)
from tests._spdx3_validate import assert_spdx3_valid

pytestmark = pytest.mark.platform

_TROVE = "License :: OSI Approved :: "


def _expression(value: str) -> tuple[str, str]:
    return f'license = "{value}"\n', f"License-Expression: {value}\n"


def _text(value: str) -> tuple[str, str]:
    return f'license = {{text = "{value}"}}\n', f"License: {value}\n"


def _classifiers(*names: str) -> tuple[str, str]:
    table = ", ".join(f'"{_TROVE}{name}"' for name in names)
    return (
        f"classifiers = [{table}]\n",
        "".join(f"Classifier: {_TROVE}{name}\n" for name in names),
    )


def _both(first: tuple[str, str], second: tuple[str, str]) -> tuple[str, str]:
    return first[0] + second[0], first[1] + second[1]


_FILE = {"LICENSE": b"MIT\n"}
#: Values that need no LicenseID database: what each project states, and
#: what its SBOM says.
_STATED: dict[str, tuple[Sources, Said]] = {
    "stated-alone": (
        Sources(*_expression("MIT")),
        Said(["MIT"], ["MIT"], "sole-statement", []),
    ),
    "file-agrees": (
        Sources(*_expression("MIT"), _FILE),
        Said(["MIT"], ["MIT"], "statements-agree", []),
    ),
    "file-alone": (
        Sources("", "", _FILE),
        Said(["MIT"], ["MIT"], "sole-statement", []),
    ),
    "file-differs": (
        Sources(*_expression("Apache-2.0"), _FILE),
        Said(["Apache-2.0", "MIT"], [], None, [["Apache-2.0", "MIT"]]),
    ),
    "placeholder": (
        Sources(*_text("UNKNOWN"), _FILE),
        Said(["MIT"], ["MIT"], "sole-statement", []),
    ),
    "family-narrowed": (
        Sources(*_classifiers("BSD License"), {"LICENSE": b"BSD-3-Clause\n"}),
        Said(["BSD License", "BSD-3-Clause"], ["BSD-3-Clause"], "narrowed", []),
    ),
    "family-alone": (
        Sources(*_classifiers("BSD License")),
        Said(["BSD License"], [], None, []),
    ),
    "family-of-another": (
        Sources(*_classifiers("BSD License"), _FILE),
        Said(["BSD License", "MIT"], [], None, [["BSD License", "MIT"]]),
    ),
    "names-none": (
        Sources(*_text("Proprietary")),
        Said(["Proprietary"], [], None, []),
    ),
    "names-none-beside-a-file": (
        Sources(*_text("Commercial"), _FILE),
        Said(["MIT"], ["MIT"], "sole-statement", []),
    ),
    # A bare "Proprietary" is a claim: it is beside no open licence.
    "proprietary-beside-a-file": (
        Sources(*_text("Proprietary"), _FILE),
        Said(["MIT", "Proprietary"], [], None, [["MIT", "Proprietary"]]),
    ),
    "proprietary-file": (
        Sources(*_expression("MIT"), {"LICENSE": b"Proprietary\n"}),
        Said(["MIT", "Proprietary"], [], None, [["MIT", "Proprietary"]]),
    ),
    "variant-guessed": (
        Sources(*_text("GPLv2")),
        Said(["GPL-2.0"], ["GPL-2.0-only"], "variant-default", []),
    ),
    "variant-stated-by-the-file": (
        Sources(*_text("GPLv2"), {"LICENSE": b"GPL-2.0-or-later\n"}),
        Said(["GPL-2.0", "GPL-2.0-or-later"], ["GPL-2.0-or-later"], "stated-twin", []),
    ),
    "two-files-differ": (
        Sources(
            "",
            "",
            {
                "CITATION.cff": b"cff-version: 1.2.0\nlicense: MIT\n",
                "codemeta.json": b'{"license": "Apache-2.0"}',
            },
        ),
        Said(["Apache-2.0", "MIT"], [], None, [["Apache-2.0", "MIT"]]),
    ),
    "two-files-agree": (
        Sources(
            "",
            "",
            {
                "CITATION.cff": b"cff-version: 1.2.0\nlicense: MIT\n",
                "codemeta.json": b'{"license": "MIT"}',
            },
        ),
        Said(["MIT"], ["MIT"], "statements-agree", []),
    ),
    # The next source of the metadata speaks when the first names none.
    "names-none-beside-a-classifier": (
        Sources(*_both(_text("see LICENSE"), _classifiers("MIT License"))),
        Said(["MIT"], ["MIT"], "sole-statement", []),
    ),
    "names-none-classifier-differs": (
        Sources(
            *_both(_text("see LICENSE"), _classifiers("MIT License")),
            {"CITATION.cff": b"cff-version: 1.2.0\nlicense: ISC\n"},
        ),
        Said(["ISC", "MIT"], [], None, [["ISC", "MIT", "see LICENSE"]]),
    ),
    # What a broken expression declares is not known.
    "broken-expression": (
        Sources(*_text("MIT OR Foo-1.0"), _FILE),
        Said(["MIT", "MIT OR Foo-1.0"], [], None, [["MIT", "MIT OR Foo-1.0"]]),
    ),
    "broken-sentence": (
        Sources(*_text("dual licensed under MIT or Apache-2.0"), _FILE),
        Said(
            ["MIT", "dual licensed under MIT or Apache-2.0"],
            [],
            None,
            [["MIT", "dual licensed under MIT or Apache-2.0"]],
        ),
    ),
    # One declared licence of the metadata, both on record.
    "classifier-differs": (
        Sources(*_both(_text("MIT"), _classifiers("Apache Software License"))),
        Said(["MIT"], [], None, [["Apache Software License", "MIT"]]),
    ),
    "classifier-of-another-family": (
        Sources(*_both(_text("MIT"), _classifiers("BSD License")), _FILE),
        Said(["MIT"], [], None, [["BSD License", "MIT"]]),
    ),
    "classifier-of-its-family": (
        Sources(*_both(_text("BSD-3-Clause"), _classifiers("BSD License"))),
        Said(["BSD-3-Clause"], ["BSD-3-Clause"], "sole-statement", []),
    ),
    "one-of-the-classifiers": (
        Sources(
            *_both(_text("MIT"), _classifiers("MIT License", "Apache Software License"))
        ),
        Said(["Apache Software License", "MIT"], [], None, []),
    ),
    "none-of-the-classifiers": (
        Sources(
            *_both(_text("ISC"), _classifiers("MIT License", "Apache Software License"))
        ),
        Said(
            ["ISC"],
            [],
            None,
            [["Apache Software License", "ISC", "MIT"]],
        ),
    ),
    # Classifiers do not say how they combine: each is declared, none concluded.
    "several-classifiers": (
        Sources(*_classifiers("MIT License", "ISC License (ISCL)")),
        Said(["ISC", "MIT"], [], None, []),
    ),
    "several-classifiers-and-one-is-the-file": (
        Sources(*_classifiers("MIT License", "ISC License (ISCL)"), _FILE),
        Said(["ISC", "MIT"], [], None, []),
    ),
    "several-classifiers-and-another-file": (
        Sources(
            *_classifiers("ISC License (ISCL)", "Zope Public License"),
            _FILE,
        ),
        Said(
            ["ISC", "MIT", "Zope Public License"],
            [],
            None,
            [["ISC", "MIT", "Zope Public License"]],
        ),
    ),
    "several-classifiers-beside-a-name": (
        Sources(
            *_both(
                _text("Dual License"), _classifiers("MIT License", "ISC License (ISCL)")
            )
        ),
        Said(["ISC", "MIT"], [], None, []),
    ),
    "citation-list": (
        Sources(files={"CITATION.cff": b"license:\n  - MIT\n  - Apache-2.0\n"}),
        Said(["Apache-2.0 OR MIT"], ["Apache-2.0 OR MIT"], "sole-statement", []),
    ),
    "codemeta-slash": (
        Sources(files={"codemeta.json": b'{"license": "MIT/Apache-2.0"}'}),
        Said(["Apache-2.0 OR MIT"], ["Apache-2.0 OR MIT"], "sole-statement", []),
    ),
    "codemeta-address": (
        Sources(
            files={
                "codemeta.json": b'{"license":'
                b' "http://www.apache.org/licenses/LICENSE-2.0"}'
            }
        ),
        Said(["Apache-2.0"], ["Apache-2.0"], "sole-statement", []),
    ),
    "citation-slash": (
        Sources(files={"CITATION.cff": b"license: MIT/Apache-2.0\n"}),
        Said(["Apache-2.0 OR MIT"], ["Apache-2.0 OR MIT"], "sole-statement", []),
    ),
    "file-names-none": (
        Sources(*_expression("MIT"), {"LICENSE": b"Commercial\n"}),
        Said(["MIT"], ["MIT"], "sole-statement", []),
    ),
    "two-name-none": (
        Sources(
            *_text("Own"),
            {"CITATION.cff": b"cff-version: 1.2.0\nlicense: Commercial\n"},
        ),
        Said(["Commercial", "Own"], [], None, [["Commercial", "Own"]]),
    ),
    "none": (Sources(), Said([], [], None, [])),
}

#: The licence sources of a project that its wheel does not hold.
_NOT_IN_A_WHEEL = ("CITATION.cff", "codemeta.json")


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("case", _STATED)
def test_what_the_package_declares_and_what_is_concluded(
    tmp_path: Path, case: str, route: str
) -> None:
    sources, expected = _STATED[case]
    if route == "wheel" and any(name in _NOT_IN_A_WHEEL for name in sources.files):
        pytest.skip("a wheel holds none of the case's files")
    assert said(ROUTES[route](tmp_path, sources)) == expected


_LGPL3_LATER = "GNU Lesser General Public License v3 or later (LGPLv3+)"
_SEVERAL = MIT_TEXT + b"\n\n" + APACHE_TEXT
#: Licence texts, which LicenseID reads.
_TEXTS: dict[str, tuple[Sources, Said]] = {
    "text-agrees": (
        Sources(*_expression("MIT"), {"LICENSE": MIT_TEXT}),
        Said(["MIT"], ["MIT"], "statements-agree", []),
    ),
    "text-differs": (
        Sources(*_expression("Apache-2.0"), {"LICENSE": MIT_TEXT}),
        Said(["Apache-2.0", "MIT"], [], None, [["Apache-2.0", "MIT"]]),
    ),
    "text-alone": (
        Sources("", "", {"LICENSE": MIT_TEXT}),
        Said(["MIT"], ["MIT"], "sole-statement", []),
    ),
    # A text of no variant takes the one stated, and is guessed alone.
    "variant-stated": (
        Sources(*_expression("LGPL-2.1-or-later"), {"LICENSE": LGPL_TEXT}),
        Said(
            ["LGPL-2.1", "LGPL-2.1-or-later"], ["LGPL-2.1-or-later"], "stated-twin", []
        ),
    ),
    "names-none-classifier-states-the-variant": (
        Sources(
            *_both(_text("LGPL"), _classifiers(_LGPL3_LATER)), {"LICENSE": LGPL3_TEXT}
        ),
        Said(
            ["LGPL-3.0", "LGPL-3.0-or-later"], ["LGPL-3.0-or-later"], "stated-twin", []
        ),
    ),
    # A word that names a licence, beside another one.
    "gpl-beside-a-text": (
        Sources(*_text("GPL"), {"LICENSE": MIT_TEXT}),
        Said(["GPL", "MIT"], [], None, [["GPL", "MIT"]]),
    ),
    "two-named-beside-one": (
        Sources(*_text("MIT, Apache-2.0"), {"LICENSE": MIT_TEXT}),
        Said(["MIT", "MIT, Apache-2.0"], [], None, [["MIT", "MIT, Apache-2.0"]]),
    ),
    "mit-beside-its-text": (
        Sources(*_text("the MIT one"), {"LICENSE": MIT_TEXT}),
        Said(["MIT"], ["MIT"], "sole-statement", []),
    ),
    "several-texts": (
        Sources(*_expression("ISC"), {"LICENSE": _SEVERAL}),
        Said(["ISC"], [], None, [["Apache-2.0", "ISC", "MIT"]]),
    ),
    # The text of all that is stated, and one of code the package bundles.
    "several-texts-one-stated": (
        Sources(*_expression("MIT"), {"LICENSE": _SEVERAL}),
        Said(["MIT"], ["MIT"], "sole-statement", [["Apache-2.0", "MIT"]]),
    ),
    "several-texts-all-stated": (
        Sources(*_expression("MIT AND Apache-2.0"), {"LICENSE": _SEVERAL}),
        Said(["Apache-2.0 AND MIT"], ["Apache-2.0 AND MIT"], "sole-statement", []),
    ),
    "several-texts-one-stated-of-two": (
        Sources(*_expression("MIT AND ISC"), {"LICENSE": _SEVERAL}),
        Said(["ISC AND MIT"], [], None, [["Apache-2.0", "ISC AND MIT"]]),
    ),
    "several-texts-a-variant-stated": (
        Sources(
            *_expression("LGPL-2.1-or-later"),
            {"LICENSE": LGPL_TEXT + b"\n\n" + APACHE_TEXT},
        ),
        Said(
            ["LGPL-2.1-or-later"],
            ["LGPL-2.1-or-later"],
            "sole-statement",
            [["Apache-2.0", "LGPL-2.1-or-later"]],
        ),
    ),
    # Another file differs still.
    "several-texts-and-another-file": (
        Sources(
            *_expression("MIT"), {"LICENSE": _SEVERAL, "LICENSE-APACHE": APACHE_TEXT}
        ),
        Said(["Apache-2.0", "MIT"], [], None, [["Apache-2.0", "MIT"]]),
    ),
}


@pytest.mark.usefixtures("licenseid_db_path")
@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("case", _TEXTS)
def test_a_licence_text_is_one_statement(tmp_path: Path, case: str, route: str) -> None:
    sources, expected = _TEXTS[case]
    assert said(ROUTES[route](tmp_path, sources)) == expected


def _folded(text: bytes) -> str:
    """*text* as a ``License`` header holds it."""
    return "License: " + "\n        ".join(text.decode().split("\n")) + "\n"


@pytest.mark.usefixtures("licenseid_db_path")
@pytest.mark.parametrize("route", ROUTES)
def test_a_file_table_and_its_file_are_one_source(tmp_path: Path, route: str) -> None:
    """The same text in the ``file`` table's ``License`` header and in the
    file counts once; a second file is another statement."""
    table = 'license = {file = "LICENSE"}\n'
    sources = Sources(table, _folded(MIT_TEXT), {"LICENSE": MIT_TEXT})
    (tmp_path / "one").mkdir()
    (tmp_path / "two").mkdir()
    one = said(ROUTES[route](tmp_path / "one", sources))
    assert one == Said(["MIT"], ["MIT"], "sole-statement", [])
    more = sources._replace(
        files={**sources.files, "codemeta.json": b'{"license":"MIT"}'}
    )
    two = said(ROUTES[route](tmp_path / "two", more))
    rule = "sole-statement" if route == "wheel" else "statements-agree"
    assert two == Said(["MIT"], ["MIT"], rule, [])


def test_a_conflict_names_each_source_as_declared(tmp_path: Path) -> None:
    graph = ROUTES["directory"](tmp_path, _STATED["file-differs"][0])
    (record,) = [
        json.loads(e["statement"])
        for e in graph
        if e["type"] == "Annotation"
        and e["subject"] == main_package(graph)
        and '"conflict"' in e["statement"]
    ]
    sides = [(c["source"], c["slot"], c["value"]) for c in record["candidate"]]
    assert sorted(sides) == [
        ("LICENSE", "license_declared", "MIT"),
        ("pyproject.toml", "license_declared", "Apache-2.0"),
    ]


@pytest.mark.parametrize("case", ["file-differs", "two-files-differ"])
def test_two_declared_licences_validate_and_repeat(tmp_path: Path, case: str) -> None:
    """Valid SPDX, and the same bytes again whatever order the files were
    written in."""
    sources = _STATED[case][0]
    names = sorted(sources.files)
    turned = sources._replace(files={n: sources.files[n] for n in reversed(names)})
    built = []
    for number, given in enumerate((sources, turned)):
        root = write_project(tmp_path / str(number) / "demo", given)
        out = tmp_path / f"{number}.spdx3.json"
        generate_project_sbom(
            root,
            output_path=out,
            offline=True,
            creation_metadata=CreationMetadata(
                creation_datetime="2026-01-01T00:00:00Z"
            ),
        )
        built.append(out)
    assert built[0].read_bytes() == built[1].read_bytes()
    assert_spdx3_valid(built[0])


def _caller(**fields: Any) -> Said:
    return said(project_graph(ProjectMetadata(name="p", version="1", **fields)))


@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        (
            {"license_name": "MIT"},
            Said(["MIT"], ["MIT"], "sole-statement", []),
        ),
        # The caller concludes: Pitloom does not.
        (
            {"license_name": "MIT", "license_concluded": "MIT"},
            Said(["MIT"], ["MIT"], None, []),
        ),
        (
            {"license_name": "GPL-2.0", "license_concluded": "GPL-2.0-only"},
            Said(["GPL-2.0"], ["GPL-2.0-only"], None, []),
        ),
        (
            {"license_name": "MIT", "license_concluded": "Apache-2.0"},
            Said(["MIT"], ["Apache-2.0"], None, [["Apache-2.0", "MIT"]]),
        ),
        ({"license_concluded": "MIT"}, Said([], ["MIT"], None, [])),
        # A placeholder concludes nothing.
        (
            {"license_name": "MIT", "license_concluded": " "},
            Said(["MIT"], ["MIT"], "sole-statement", []),
        ),
    ],
    ids=["declares", "concludes", "variant", "differs", "concludes-only", "blank"],
)
def test_what_a_library_caller_gives(fields: dict[str, str], expected: Said) -> None:
    assert _caller(**fields) == expected


def test_a_blank_value_makes_no_element() -> None:
    exporter = Spdx3JsonExporter()
    package = spdx3.software_Package(spdxId="https://e.org/p", name="p")
    blank = RootLicence(" ", "Source: x")
    info = spdx3.CreationInfo()
    attach_package_licenses(
        RootLicences((blank,), blank), package, (info, "d", "u"), exporter
    )
    assert not exporter.object_set.objects


def test_a_broken_expression_beside_a_file_is_still_warned(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """It names licences, so it is not said to name none."""
    with caplog.at_level(logging.INFO, logger="pitloom"):
        ROUTES["directory"](tmp_path, _STATED["broken-expression"][0])
    codes = [code for code, _ in coded(caplog)]
    assert "license-expression-invalid" in codes
    assert "metadata-no-effect/no-license-named" not in codes


def test_a_one_line_file_that_names_none_is_said(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        ROUTES["directory"](tmp_path, _STATED["file-names-none"][0])
    assert "FILE=LICENSE: licence file names no licence; none read from it" in [
        r.getMessage() for r in caplog.records
    ]


@pytest.mark.usefixtures("licenseid_db_path")
@pytest.mark.parametrize("route", ROUTES)
def test_a_file_table_of_several_texts_is_said(
    tmp_path: Path, route: str, caplog: pytest.LogCaptureFixture
) -> None:
    sources = Sources(
        'license = {file = "LICENSE"}\n', _folded(_SEVERAL), {"LICENSE": _SEVERAL}
    )
    with caplog.at_level(logging.INFO, logger="pitloom"):
        assert said(ROUTES[route](tmp_path, sources)).concluded == []
    assert [c for c, _ in coded(caplog)].count("license-ambiguous/several-texts") == 1


def test_a_classifier_that_differs_is_said_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    sources = _STATED["classifier-differs"][0]
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        for name in ("a", "b"):
            ROUTES["directory"](tmp_path / name, sources)
    assert [m for c, m in coded(caplog) if c == "metadata-conflict"] == [
        "FILE=pyproject.toml: license: the metadata states licences that differ; "
        "kept 'MIT', dropped 'Apache Software License'"
    ]
