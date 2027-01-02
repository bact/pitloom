# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence text of several lines in the metadata, beside a classifier and a file.

See also: test_license_own_words.py (licence files) and
test_license_commons_clause.py (that clause in both).
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.assemble import generate_model_sbom
from pitloom.logging_config import CODE_ATTR
from tests._root_licence import (
    APACHE_TEXT,
    MIT_TEXT,
    ROUTES,
    Said,
    Sources,
    folded,
    graph_of_sbom,
    said,
)
from tests._wheel_models import safetensors_bytes

pytestmark = pytest.mark.platform

_TROVE = "License :: OSI Approved :: "
_OWN = (
    "ACME Software Terms\n\nYou may look at this software on Tuesdays, when the office "
    "is open. Any use on a Wednesday needs a letter from the president of ACME."
)


def _codes(caplog: pytest.LogCaptureFixture) -> set[str]:
    found = (r for r in caplog.records if r.levelno == logging.WARNING)
    return {getattr(one, CODE_ATTR) for one in found}


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize(
    "value",
    [
        "Apache License 2.0\nfor research only",
        "Apache License\nwith the Commons Clause",
        "Free software.\nDo as you like.",
        _OWN,
    ],
    ids="limit clause unknown text".split(),
)
def test_a_family_and_its_file_leave_further_terms_open(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, route: str, value: str
) -> None:
    """A header of several lines that no file holds is a value, as in a manifest."""
    family = f"{_TROVE}Apache Software License"
    sources = Sources(
        f'license = {{text = """{value}"""}}\nclassifiers = ["{family}"]\n',
        f"{folded(value.encode())}Classifier: {family}\n",
        {"LICENSE": APACHE_TEXT},
    )
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES[route](tmp_path, sources))
    assert found.concluded == []
    assert value in found.declared and "Apache-2.0" in found.declared
    assert len(found.conflicts) == 1
    assert _codes(caplog) == {"license-conflict/license-file"}


@pytest.mark.parametrize("route", ROUTES)
def test_the_text_of_a_file_in_the_metadata_is_no_value(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, route: str
) -> None:
    sources = Sources(
        f'license = {{file = "LICENSE"}}\nclassifiers = ["{_TROVE}MIT License"]\n',
        f"{folded(_OWN.encode())}Classifier: {_TROVE}MIT License\n",
        {"LICENSE": _OWN.encode()},
    )
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES[route](tmp_path, sources))
    assert found == Said(["MIT"], [], None, [])
    assert _codes(caplog) == {"license-ambiguous/custom-text"}


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize(
    ("text", "is_concluded"),
    [
        ("Licensed under the MIT License. You may <b>not</b> sell it.", False),
        ("Licensed under the MIT License. You may&nbsp;not sell it.", False),
        ("Licensed under the <b>MIT</b> License &amp; nothing else.", True),
    ],
)
def test_a_tag_in_a_phrase_of_limit_does_not_hide_it(
    tmp_path: Path, route: str, text: str, is_concluded: bool
) -> None:
    files = {"LICENSE.md": text.encode()}
    sources = Sources('license = "MIT"\n', "License-Expression: MIT\n", files)
    found = said(ROUTES[route](tmp_path, sources))
    assert found.concluded == (["MIT"] if is_concluded else [])


@pytest.mark.parametrize(
    ("stated", "text", "declared"),
    [(APACHE_TEXT, APACHE_TEXT, ["Apache-2.0"]), (MIT_TEXT, MIT_TEXT, ["MIT"])],
    ids=["apache", "mit"],
)
def test_a_model_that_states_a_whole_licence_text(
    tmp_path: Path, stated: bytes, text: bytes, declared: list[str]
) -> None:
    pytest.importorskip("safetensors")
    data = safetensors_bytes(metadata={"modelspec.license": stated.decode()})
    (tmp_path / "m.safetensors").write_bytes(data)
    (tmp_path / "LICENSE").write_bytes(text)
    graph = graph_of_sbom(generate_model_sbom(tmp_path))
    (subject,) = [one["spdxId"] for one in graph if one["type"] == "ai_AIPackage"]
    found = said(graph, subject)
    assert (found.declared, found.concluded) == (declared, declared)


_TITLE = "GNU GENERAL PUBLIC LICENSE\nVersion 3, 29 June 2007"


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize(
    ("stated", "text", "is_concluded"),
    [
        ("GPL-3.0-or-later", _TITLE, True),
        ("GPL-3.0-only", f"Under the {_TITLE}.\n\nCopyright 2020 Ann", True),
        ("LGPL-3.0-only", _TITLE.replace("GENERAL", "LESSER GENERAL"), True),
        ("AGPL-3.0-only", _TITLE.replace("GENERAL", "AFFERO GENERAL"), True),
        ("Apache-2.0", "Apache License, Version 2.0, 2020 Ann", True),
        ("GPL-2.0-only", _TITLE, False),
        ("LGPL-2.0-only", "GNU LESSER GENERAL PUBLIC LICENSE 2.1, 2020", False),
    ],
    ids="later only lgpl agpl apache other-version other-minor".split(),
)
def test_the_date_of_a_licence_is_no_part_of_its_version(
    tmp_path: Path, route: str, stated: str, text: str, is_concluded: bool
) -> None:
    sources = Sources(
        f'license = "{stated}"\n',
        f"License-Expression: {stated}\n",
        {"LICENSE": text.encode()},
    )
    found = said(ROUTES[route](tmp_path, sources))
    assert (found.declared, found.concluded) == (
        [stated],
        [stated] if is_concluded else [],
    )


@pytest.mark.parametrize("route", ROUTES)
def test_a_licence_title_as_the_license_text(tmp_path: Path, route: str) -> None:
    trove = f"{_TROVE}GNU General Public License v3 (GPLv3)"
    sources = Sources(
        f'license = {{text = """{_TITLE}"""}}\nclassifiers = ["{trove}"]\n',
        f"{folded(_TITLE.encode())}Classifier: {trove}\n",
        {},
    )
    found = said(ROUTES[route](tmp_path, sources))
    assert found == Said(["GPL-3.0"], ["GPL-3.0-only"], found.rule, [])
