# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The datasets a base model's own Hub card states reach the SBOM as
relationships of the base model's package on every surface that enriches
(the library and ``loom model`` for a folder and for a Hub model, a project
and the Hatchling build hook), never from the scanned model, and not at all
without ``--enrich`` or offline. The Hub is a fake.

See also: tests/assemble/test_ai_lineage_datasets.py (the assemblers),
tests/enrich/test_base_datasets.py (the gate) and
tests/extract/remote/test_huggingface_base.py (the read).
"""

# pylint: disable=missing-function-docstring,redefined-outer-name

from __future__ import annotations

import json
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from pitloom import __main__
from pitloom.assemble import generate_model_sbom, generate_project_sbom
from pitloom.extract.remote import huggingface_base as base
from tests._author_routes import CREATED, hook_sbom, isolate
from tests._base_datasets_fixtures import base_card_project
from tests._model_fixtures import make_hf_folder
from tests._spdx3_validate import assert_spdx3_valid
from tests.conformance.g7ai_shared import without_licence_database
from tests.extract.remote.hf_patches._hf_patches_base import (
    _make_card_data,
    _patch_hf_calls,
)

pytestmark = pytest.mark.platform  # processes, paths, argv

_CARD = "---\nbase_model: org/base\ndatasets:\n- o/own\n---\n# ft\n"
_BASE_CARD = {"datasets": ["o/d", "o/own"]}


@pytest.fixture
def hub(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[MagicMock]:
    """The fake Hub: ``org/base`` states ``o/d`` and ``o/own``; returns the
    ``model_info()`` request."""
    pytest.importorskip("safetensors")
    isolate(tmp_path, monkeypatch)
    info = MagicMock(return_value={"sha": "abc", "tags": []})
    with (
        without_licence_database(),
        patch.object(base, "_base_info", info),
        patch.object(base, "read_base_card", return_value=_BASE_CARD),
        patch.object(base, "add_hub_dataset_metadata"),
    ):
        yield info


def _folder(tmp_path: Path) -> Path:
    folder = make_hf_folder(tmp_path / "ft")
    (folder / "README.md").write_text(_CARD, encoding="utf-8")
    return folder


def _project(tmp_path: Path) -> Path:
    return base_card_project(tmp_path, _CARD)


def _trained(sbom: str) -> list[tuple[str, str]]:
    """Each ``trainedOn`` of the SBOM: (from name, dataset name), sorted."""
    graph = json.loads(sbom)["@graph"]
    names = {e["spdxId"]: e.get("name") for e in graph if "spdxId" in e}
    return sorted(
        (str(names[r["from"]]), str(names[r["to"][0]]))
        for r in graph
        if r["type"] == "Relationship" and r["relationshipType"] == "trainedOn"
    )


def _cli(mp: pytest.MonkeyPatch, tmp_path: Path, *args: str | Path) -> str:
    out = tmp_path / "out.json"
    mp.setattr(sys, "argv", ["loom", *map(str, args), "-o", str(out)])
    assert __main__.main() == 0
    return out.read_text(encoding="utf-8")


def _library(tmp_path: Path, mp: pytest.MonkeyPatch) -> str:
    _ = mp
    return generate_model_sbom(
        _folder(tmp_path), enrich=True, creation_metadata=CREATED
    )


def _loom_model(tmp_path: Path, mp: pytest.MonkeyPatch) -> str:
    return _cli(mp, tmp_path, "model", _folder(tmp_path), "--enrich")


def _loom_project(tmp_path: Path, mp: pytest.MonkeyPatch) -> str:
    _ = mp
    return generate_project_sbom(_project(tmp_path), creation_metadata=CREATED)


def _hook(tmp_path: Path, mp: pytest.MonkeyPatch) -> str:
    _ = mp
    return hook_sbom(_project(tmp_path))


_SURFACES: dict[str, Callable[[Path, pytest.MonkeyPatch], str]] = {
    "library": _library,
    "loom-model": _loom_model,
    "project": _loom_project,
    "hook": _hook,
}


@pytest.mark.parametrize("surface", list(_SURFACES))
def test_every_surface_hangs_the_datasets_from_the_base_model(
    surface: str, hub: MagicMock, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sbom = _SURFACES[surface](tmp_path, monkeypatch)
    hub.assert_called_once()
    assert hub.call_args.args[0].hub_id == "org/base"
    trained = _trained(sbom)
    # the base's datasets from the base's package; the model's own, from its
    # own: o/own is one package, with two relationships
    assert [t for f, t in trained if f == "org/base"] == ["o/d", "o/own"]
    assert len([t for f, t in trained if f != "org/base"]) == 1
    assert [t for f, t in trained if f != "org/base"] == ["o/own"]
    packages = [
        e["name"]
        for e in json.loads(sbom)["@graph"]
        if e["type"] == "dataset_DatasetPackage"
    ]
    assert sorted(packages) == ["o/d", "o/own"]  # one package each
    out = tmp_path / "check.json"
    out.write_text(sbom, encoding="utf-8")
    assert_spdx3_valid(out)


def test_the_surfaces_agree_with_each_other(
    hub: MagicMock, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    found = {}
    for index, (name, surface) in enumerate(_SURFACES.items()):
        folder = tmp_path / str(index)
        folder.mkdir()
        found[name] = [
            t for f, t in _trained(surface(folder, monkeypatch)) if f == "org/base"
        ]
    assert len({tuple(v) for v in found.values()}) == 1, found
    assert hub.call_count == len(_SURFACES)


def test_the_cli_and_the_library_write_the_same_bytes(
    hub: MagicMock, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = _loom_model(tmp_path, monkeypatch)
    assert first == _loom_model(tmp_path, monkeypatch)
    assert "o/d" in first and hub.call_count == 2  # not a vacuous pass


@pytest.mark.parametrize(
    ("args", "own"),
    [(["--offline", "--enrich"], ["o/own"]), ([], [])],
    ids=["offline", "no-enrichment"],
)
def test_nothing_is_asked_offline_or_without_enrichment(
    args: list[str],
    own: list[str],
    hub: MagicMock,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sbom = _cli(monkeypatch, tmp_path, "model", _folder(tmp_path), *args)
    hub.assert_not_called()
    # the card is read offline (the model's own datasets), the Hub is not
    assert [t for _f, t in _trained(sbom)] == own


def test_a_hub_model_gets_them_with_enrichment_only(
    hub: MagicMock, tmp_path: Path
) -> None:
    card = _make_card_data(base_model="org/base", datasets=["o/own"])

    def read(enrich: bool) -> str:
        with _patch_hf_calls(card_data=card):
            return generate_model_sbom(
                "acme/ft", enrich=enrich, creation_metadata=CREATED
            )

    plain = read(False)
    hub.assert_not_called()
    assert ("org/base", "o/d") not in _trained(plain)
    assert [t for f, t in _trained(plain)] == ["o/own"]
    with_enrichment = read(True)
    hub.assert_called_once()
    assert hub.call_args.args[0].hub_id == "org/base"
    assert [t for f, t in _trained(with_enrichment) if f == "org/base"] == [
        "o/d",
        "o/own",
    ]
    assert [t for f, t in _trained(with_enrichment) if f != "org/base"] == ["o/own"]
    out = tmp_path / "hub.json"
    out.write_text(with_enrichment, encoding="utf-8")
    assert_spdx3_valid(out)
