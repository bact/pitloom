# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What is said of a licence text that states no variant: the ``INFO:`` line
that names the variant concluded, and the one on a file of several licences,
which names none.

See also: tests/assemble/test_licence_settings.py (the settings themselves) and
tests/extract/test_licenseid_relay.py (what LicenseID says).
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any
from unittest.mock import create_autospec

import pytest
from licenseid import LicenseDetector

from pitloom.assemble import generate_project_sbom
from pitloom.core.creation import CreationMetadata
from pitloom.core.document import DocumentModel
from pitloom.core.licence_settings import LicenceSettings, LicenseVariant
from pitloom.core.project import ProjectMetadata
from pitloom.extract.remote._hub_files import HubFiles
from pitloom.extract.remote._hub_outcomes import FileOutcomes
from pitloom.extract.remote.huggingface_fetch import _detect_license_from_hf_files
from pitloom.logging_config import detail_lines
from tests._assembling import build
from tests._installed_dependency import demo_project, header_text, install
from tests._license_graph import graph_of
from tests._root_licence import MIT_TEXT, Sources, graph_of_sbom, said, write_project
from tests.extract.license_statement_rows import detector_of, row

# Licence files written and read back.
pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_TEXTS = Path(__file__).resolve().parents[1] / "fixtures" / "license-texts"
_GPL2_TEXT = (_TEXTS / "pylint-4.1.1-LICENSE").read_bytes()
_OPEN = "licenseid: input: variant not stated: GPL-2.0"
_SEVERAL = (
    "FILE={}: holds several licences (GPL-2.0, MIT); none concluded from it"
).format


def _lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    """The lines on an open variant or on several licences, in order."""
    told = ("variant not stated", "holds several licences")
    return [m for m in caplog.messages if any(one in m for one in told)]


@pytest.mark.parametrize(
    ("stated", "variant", "used"),
    [
        ("", "only", "; using GPL-2.0-only"),
        ("", "or-later", "; using GPL-2.0-or-later"),
        ("", "none", ""),
        # the stated variant is concluded, whatever the setting
        ('license = "GPL-2.0-or-later"\n', "only", "; using GPL-2.0-or-later"),
        # nothing is concluded, so none is used
        ('license = "MIT"\n', "only", ""),
        # the text in the manifest, read before the settings are known
        ('license = {file = "COPYING"}\n', "or-later", "; using GPL-2.0-or-later"),
        # both variants are concluded: the one the setting gave the open id
        (
            'license = "GPL-2.0-only OR GPL-2.0"\n',
            "or-later",
            "; using GPL-2.0-or-later",
        ),
        # one id stays open
        ('license = "GPL-2.0-only OR GPL-2.0"\n', "none", ""),
    ],
    ids=[
        "only",
        "or-later",
        "none",
        "stated",
        "conflict",
        "manifest-file",
        "one-of-two",
        "one-of-two-kept",
    ],
)
def test_the_line_on_an_open_variant_names_the_one_concluded(
    stated: str,
    variant: str,
    used: str,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    project = write_project(
        tmp_path / "p", Sources(stated, files={"COPYING": _GPL2_TEXT})
    )
    with caplog.at_level(logging.INFO):
        generate_project_sbom(project, offline=True, license_variant=variant)
    assert _lines(caplog) == [f"{_OPEN}{used}"]


@pytest.mark.parametrize(
    ("variant", "caller"),
    [
        ("only", "GPL-2.0-or-later"),
        ("or-later", "GPL-2.0-only"),
        ("none", "GPL-2.0-only"),
        # as a caller may write it; the SBOM holds the canonical id
        ("only", "GPL-2.0+"),
        ("only", "GPLv2+"),
        ("or-later", "gpl-2.0-only"),
    ],
)
def test_a_callers_conclusion_stands_and_is_the_one_named(
    variant: LicenseVariant, caller: str, caplog: pytest.LogCaptureFixture
) -> None:
    """Each *caller* is another licence than the setting would conclude."""
    canonical = "GPL-2.0-only" if "only" in caller else "GPL-2.0-or-later"
    project = ProjectMetadata(
        name="demo", license_name=_GPL2_TEXT.decode(), license_concluded=caller
    )
    doc = DocumentModel(project=project, creation_metadata=CreationMetadata())
    with caplog.at_level(logging.INFO):
        exporter = build(doc, offline=True, licence_settings=LicenceSettings(variant))
    found = said(graph_of(exporter))
    assert (found.declared, found.concluded) == (["GPL-2.0"], [canonical])
    assert _lines(caplog) == [f"{_OPEN}; using {canonical}"]


def test_a_text_an_expression_stands_before_is_said(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The ``License`` header beside ``License-Expression`` is not the
    dependency's licence, and still a text that leaves the variant open."""
    headers = "License-Expression: GPL-2.0-or-later\n" + header_text(_GPL2_TEXT)
    monkeypatch.syspath_prepend(str(install(tmp_path / "site", headers, {})))
    with caplog.at_level(logging.INFO):
        generate_project_sbom(demo_project(tmp_path), offline=True)
    assert _lines(caplog) == [f"{_OPEN}; using GPL-2.0-or-later"]


def _gfdl_detector() -> LicenseDetector:
    """Answers any text as a GFDL 1.3 one, of three families: no variant."""
    ids = [
        f"GFDL-1.3{family}-{variant}"
        for family in ("", "-invariants", "-no-invariants")
        for variant in ("only", "or-later")
    ]
    fields: dict[str, Any] = {"variant_stated": False, "texts": ids[2:3]}
    same = [row(one, same_text=[i for i in ids if i != one], **fields) for one in ids]
    return detector_of(same)


@pytest.mark.parametrize(
    ("stated", "concluded", "line"),
    [
        ("", [], "GFDL-1.3-invariants"),
        ('license = "MIT"\n', [], "GFDL-1.3-invariants"),
        (
            'license = "GFDL-1.3-or-later"\n',
            ["GFDL-1.3-or-later"],
            "GFDL-1.3; using GFDL-1.3-or-later",
        ),
    ],
    ids=["alone", "beside-mit", "stated"],
)
def test_a_text_that_no_bare_id_names_is_said(
    stated: str,
    concluded: list[str],
    line: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    detector = _gfdl_detector()
    monkeypatch.setattr(
        "pitloom.extract._license_text_match._detector",
        lambda *, declared=False: detector,
    )
    text = b"GNU Free Documentation License. " * 10
    project = write_project(tmp_path / "p", Sources(stated, files={"LICENSE": text}))
    with caplog.at_level(logging.INFO):
        sbom = generate_project_sbom(project, offline=True)
    assert said(graph_of_sbom(sbom)).concluded == concluded
    assert _lines(caplog) == [f"licenseid: input: variant not stated: {line}"]


# -- A file of several licences ---------------------------------------------

_BOTH_TEXTS = _GPL2_TEXT + b"\n\n" + MIT_TEXT


@pytest.mark.parametrize("variant", ["only", "or-later", "none"])
@pytest.mark.parametrize("source", ["file", "table", "dependency"])
def test_several_licences_are_named_as_the_texts_do(
    source: str,
    variant: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """No variant is named: the text states none and nothing is concluded."""
    shown = "LICENSE"
    if source == "dependency":
        tree = install(tmp_path / "site", "", {"licenses/LICENSE": _BOTH_TEXTS})
        monkeypatch.syspath_prepend(str(tree))
        project = demo_project(tmp_path)
        shown = "loomdep-1.0.dist-info/licenses/LICENSE"
    else:
        table = 'license = {file = "LICENSE"}\n' if source == "table" else ""
        sources = Sources(table, files={"LICENSE": _BOTH_TEXTS})
        project = write_project(tmp_path / "p", sources)
    # a dependency's files are said with -v only
    for verbose in (False, True):
        caplog.clear()
        with caplog.at_level(logging.INFO), detail_lines(verbose):
            sbom = generate_project_sbom(project, offline=True, license_variant=variant)
        assert said(graph_of_sbom(sbom)).concluded == []
        is_said = verbose == (source == "dependency")
        assert _lines(caplog) == ([_SEVERAL(shown)] if is_said else [])


@pytest.mark.parametrize(
    ("text", "licence", "line"),
    [
        (_BOTH_TEXTS, None, _SEVERAL("o/m/LICENSE")),
        (MIT_TEXT + b"\n\n" + _GPL2_TEXT, None, _SEVERAL("o/m/LICENSE")),
        (_GPL2_TEXT, "GPL-2.0-only", f"{_OPEN}; using GPL-2.0-only"),
    ],
    ids=["several", "several-other-order", "one"],
)
def test_a_hub_file_says_one_line(
    text: bytes,
    licence: str | None,
    line: str,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The variant LicenseID guesses is said only where it is taken."""
    (tmp_path / "LICENSE").write_bytes(text)
    hub = create_autospec(HubFiles, instance=True)
    hub.outcomes = FileOutcomes()
    hub.asks_hub = True
    hub.read.side_effect = lambda _model, name, **_kw: tmp_path / name
    with caplog.at_level(logging.INFO):
        found = _detect_license_from_hf_files(hub, "o/m", license_files=["LICENSE"])
    assert found[0] == licence
    assert _lines(caplog) == [line]
