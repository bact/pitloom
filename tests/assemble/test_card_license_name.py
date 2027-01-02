# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model card whose ``license`` is ``other`` alone states the licence that its
``license_name`` names: the same in a folder, on the Hub and after a merge.

See also: tests/assemble/test_card_licence_list.py (an ``other`` in a list),
tests/assemble/test_model_placeholder_licence.py (a card that names none).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import enrich_model, generate_model_sbom
from tests._code_records import coded
from tests._license_graph import license_targets
from tests._root_licence import APACHE_TEXT, MIT_TEXT, graph_of_sbom
from tests._wheel_models import safetensors_bytes
from tests.assemble._licence_notes_models import _hub_graph

from .fragment_licences_shared import merge_files

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_OWN = b"Acme model terms. You may use this model for tea only.\n" * 3
_TEXT = _OWN.decode().strip()
_CONFLICT, _CUSTOM = "license-conflict/license-file", "license-ambiguous/custom-text"
_LINKED = "acme-1 (https://acme.example/L)"


def _folder(tmp: Path, card: dict[str, Any], files: dict[str, bytes]) -> Path:
    folder = tmp / "m"
    folder.mkdir()
    (folder / "m.safetensors").write_bytes(safetensors_bytes())
    (folder / "README.md").write_text(f"---\n{json.dumps(card)}\n---\n", "utf-8")
    for name, data in files.items():
        (folder / name).write_bytes(data)
    return folder


def _of_a_folder(
    tmp: Path, card: dict[str, Any], files: dict[str, bytes]
) -> list[dict[str, Any]]:
    folder = _folder(tmp, card, files)
    return graph_of_sbom(generate_model_sbom(folder, enrich=True))


def _of_a_merge(
    tmp: Path, card: dict[str, Any], files: dict[str, bytes]
) -> list[dict[str, Any]]:
    """The SBOM of the folder without its card, and the card's fragment."""
    folder = _folder(tmp, card, files)
    base, fragment = tmp / "base.json", tmp / "fragment.json"
    generate_model_sbom(folder, output_path=base)
    enrich_model(folder / "m.safetensors", output_path=fragment)
    return merge_files(tmp, [base, fragment])


_CARDS: dict[str, tuple[dict[str, str], bytes | None, list[str], list[str]]] = {
    "no-file": ({"license_name": "acme-1"}, None, ["acme-1"], []),
    "no-file-link": (
        {"license_name": "acme-1", "license_link": "https://acme.example/L"},
        None,
        [_LINKED],
        [],
    ),
    "no-file-spdx": (
        {"license_name": "apache-2.0"},
        None,
        ["Apache-2.0"],
        ["Apache-2.0"],
    ),
    "no-file-two": (
        {
            "license_name": "apache-2.0-and-acme-terms",
            "license_link": "https://acme.example/" + "a" * 90,
        },
        None,
        ["apache-2.0-and-acme-terms (https://acme.example/" + "a" * 90 + ")"],
        [],
    ),
    "apart": (
        {"license_name": "mit-with-limits"},
        MIT_TEXT,
        ["MIT", "mit-with-limits"],
        [],
    ),
    "apart-spdx": ({"license_name": "mit"}, APACHE_TEXT, ["Apache-2.0", "MIT"], []),
    "agrees": ({"license_name": "mit"}, MIT_TEXT, ["MIT"], ["MIT"]),
    "agrees-name": ({"license_name": "MIT License"}, MIT_TEXT, ["MIT"], ["MIT"]),
    "agrees-link": (
        {"license_name": "The MIT License (MIT)", "license_link": "LICENSE"},
        MIT_TEXT,
        ["MIT"],
        ["MIT"],
    ),
}


@pytest.mark.parametrize("case", _CARDS)
@pytest.mark.parametrize("route", [_of_a_folder, _hub_graph, _of_a_merge])
def test_the_name_is_the_licence(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, case: str, route: Any
) -> None:
    named, text, declared, concluded = _CARDS[case]
    files = {} if text is None else {"LICENSE": text}
    with caplog.at_level(logging.INFO, logger="pitloom"):
        graph = route(tmp_path, {"license": "other", **named}, files)
    assert sorted(license_targets(graph, ("hasDeclaredLicense",))) == declared
    # a fragment declares the card's licence, and concludes none
    if route is _of_a_merge and text is None:
        concluded = []
    assert license_targets(graph, ("hasConcludedLicense",)) == concluded
    if route is not _of_a_merge:
        told = [code for code, _ in coded(caplog)]
        assert told.count(_CONFLICT) == (case in ("apart", "apart-spdx"))


@pytest.mark.parametrize("name", ["other", "custom", "unknown", "tbd", "see LICENSE"])
@pytest.mark.parametrize("route", [_of_a_folder, _hub_graph])
def test_a_name_that_says_nothing(tmp_path: Path, name: str, route: Any) -> None:
    card = {"license": "other", "license_name": name}
    graph = route(tmp_path, card, {"LICENSE": MIT_TEXT})
    assert license_targets(graph, ("hasDeclaredLicense",)) == ["MIT"]
    assert license_targets(graph, ("hasConcludedLicense",)) == ["MIT"]


@pytest.mark.parametrize("route", [_of_a_folder, _hub_graph])
@pytest.mark.parametrize(
    ("name", "files", "declared", "said"),
    [
        ("acme-1", {"LICENSE": _OWN}, [_TEXT], [_CUSTOM]),
        ("mit", {"LICENSE": _OWN}, ["MIT"], [_CUSTOM]),
        (
            "acme-1",
            {"LICENSE": MIT_TEXT, "LICENSE-MODEL": _OWN},
            ["MIT", "acme-1"],
            [_CONFLICT, _CUSTOM],
        ),
    ],
    ids=["text", "spdx-name", "text-and-mit"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_beside_a_text_in_words_of_its_own(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    route: Any,
    name: str,
    files: dict[str, bytes],
    declared: list[str],
    said: list[str],
) -> None:
    """The text that the name is of is declared; the name alone says less."""
    card = {"license": "other", "license_name": name}
    with caplog.at_level(logging.INFO, logger="pitloom"):
        graph = route(tmp_path, card, files)
    assert sorted(license_targets(graph, ("hasDeclaredLicense",))) == declared
    assert not license_targets(graph, ("hasConcludedLicense",))
    told = [code for code, _ in coded(caplog)]
    assert sorted(c for c in told if c in (_CONFLICT, _CUSTOM)) == sorted(said)


@pytest.mark.parametrize("route", [_of_a_folder, _hub_graph, _of_a_merge])
@pytest.mark.parametrize("text", [None, MIT_TEXT], ids=["alone", "beside-mit"])
def test_a_secret_in_the_link_is_told_and_not_shown(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
    route: Any,
    text: bytes | None,
) -> None:
    """As one in any other licence: a line of its own, and masked in each line."""
    link = "https://ann:hunter2SECRET@acme.example/L"
    card = {"license": "other", "license_name": "acme-1", "license_link": link}
    files = {} if text is None else {"LICENSE": text}
    with caplog.at_level(logging.INFO, logger="pitloom"):
        graph = route(tmp_path, card, files)
    declared = license_targets(graph, ("hasDeclaredLicense",))
    assert any("@acme.example/L" in one for one in declared)
    assert "credentials-unsafe/written" in [code for code, _ in coded(caplog)]
    assert "hunter2SECRET" not in caplog.text + capsys.readouterr().err
