# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A local model card that gives the location of a dataset the model file
already names: ``--enrich`` records it; a ``loom enrich`` or
``enrich_model()`` fragment cannot carry it and says so once per dataset, in
the surface's wording (``field-not-recordable/fragment``).

See also: tests/extract/remote/test_huggingface_dataset_routes.py (the
reader routes).
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import pytest

from pitloom import __main__
from pitloom.assemble import enrich_model
from tests.extract.ai_model.gguf_builders import STRING, array, gguf_file, string

pytestmark = pytest.mark.platform

_PAGE = "https://huggingface.co/datasets/o/d"
_CODE = "field-not-recordable/fragment"
_CANNOT = (
    "DATASET='O/D': an enrichment fragment cannot carry its download "
    "location from the model card; "
)


def _model(tmp_path: Path, card: list[str]) -> Path:
    pytest.importorskip("gguf")
    listed = array(STRING, 1, string("O/D"), key=b"general.datasets")
    model = tmp_path / "m.gguf"
    model.write_bytes(gguf_file(0, 1, listed))
    lines = "".join(f"  - {entry}\n" for entry in card)
    (tmp_path / "README.md").write_text(f"---\ndatasets:\n{lines}---\n")
    return model


def _run(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, *argv: str
) -> tuple[list[tuple[str, str | None]], list[tuple[int, str]]]:
    """Run ``loom *argv -o <file>``: the SBOM's datasets and the lines."""
    out = Path(argv[1]).with_name("out.json")
    caplog.clear()
    monkeypatch.setattr(sys, "argv", ["loom", *argv, "-o", str(out)])
    with caplog.at_level(logging.INFO, logger="pitloom"):
        assert __main__.main() == 0
    return _datasets(out), _said(caplog)


def _datasets(out: Path) -> list[tuple[str, str | None]]:
    """The name and download location of each dataset of the SBOM *out*."""
    graph = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    return [
        (e["name"], e.get("software_downloadLocation"))
        for e in graph
        if e["type"] == "dataset_DatasetPackage"
    ]


def _said(caplog: pytest.LogCaptureFixture) -> list[tuple[int, str]]:
    """The level and text of each ``field-not-recordable/fragment`` line."""
    return [
        (r.levelno, r.getMessage())
        for r in caplog.records
        if getattr(r, "pitloom_code", None) == _CODE
    ]


@pytest.mark.parametrize(
    ("card", "filled"),
    [([_PAGE, "o/d", _PAGE], True), (["o/d"], False)],
    ids=["page", "no-location"],
)
def test_a_fill_the_fragment_cannot_carry_is_said_once(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    card: list[str],
    filled: bool,
) -> None:
    model = str(_model(tmp_path, card))
    enriched, said = _run(monkeypatch, caplog, "model", model, "--enrich")
    assert enriched == [("O/D", _PAGE if filled else None)] and not said
    fragment, said = _run(monkeypatch, caplog, "enrich", model)
    assert fragment == []  # no element the base's dataset could merge with
    line = _CANNOT + "loom model --enrich records it"  # as the run above
    assert said == ([(logging.WARNING, line)] if filled else [])


def test_the_library_names_its_own_call(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """``enrich_model()`` says the call that records the location, not the
    flag."""
    model = _model(tmp_path, [_PAGE])
    out = tmp_path / "fragment.json"
    caplog.clear()
    with caplog.at_level(logging.INFO, logger="pitloom"):
        enrich_model(model, output_path=out)
    assert _datasets(out) == []
    line = _CANNOT + "generate_model_sbom(enrich=True) records it"
    assert _said(caplog) == [(logging.WARNING, line)]
