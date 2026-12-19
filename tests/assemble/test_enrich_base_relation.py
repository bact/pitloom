# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A local model card's ``base_model_relation`` for a base model the model
file names: ``--enrich`` writes it on the ``descendantOf``; a ``loom
enrich`` or ``enrich_model()`` fragment cannot, and says so once, in the
surface's wording (``field-not-recordable/fragment-relation``). A base
model only the card names is drawn in the fragment, with the relation.

See also: tests/assemble/test_enrich_dataset_fill.py (a dataset location
a fragment cannot carry) and tests/core/test_dataset_roles.py.
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import pytest

from pitloom import __main__
from pitloom.assemble import enrich_model
from tests.extract.ai_model.gguf_builders import STRING, UINT32, gguf_file, kv, string

pytestmark = pytest.mark.platform

_CODE = "field-not-recordable/fragment-relation"
_CANNOT = (
    "m.gguf: an enrichment fragment cannot carry the model card's "
    "base_model_relation onto a base model the model file names; "
)
_RELATED = ("org/base", "base_model_relation:finetune")


def _model(
    tmp_path: Path,
    file_base: str | None,
    card_base: str | None,
    relation: str = "base_model_relation: finetune\n",
) -> Path:
    """A GGUF file naming *file_base* (its Hub page) as its base model, or
    none, beside a card stating *relation* (a fine-tune) of *card_base*, or
    of none."""
    pytest.importorskip("gguf")
    pairs = []
    if file_base is not None:
        pairs = [
            kv(b"general.base_model.count", UINT32, (1).to_bytes(4, "little")),
            kv(
                b"general.base_model.0.repo_url",
                STRING,
                string(f"https://huggingface.co/{file_base}"),
            ),
        ]
    model = tmp_path / "m.gguf"
    model.write_bytes(gguf_file(0, len(pairs), b"".join(pairs)))
    stated = "" if card_base is None else f"base_model: {card_base}\n"
    (tmp_path / "README.md").write_text(
        f"---\n{stated}{relation}---\n", encoding="utf-8"
    )
    return model


def _related(out: Path) -> list[tuple[str, str | None]]:
    """The base model and comment of each ``descendantOf`` of the SBOM or
    fragment *out*."""
    graph = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    names = {e["spdxId"]: e.get("name") for e in graph if "spdxId" in e}
    return [
        (names.get(e["to"][0], e["to"][0]), e.get("comment"))
        for e in graph
        if e.get("relationshipType") == "descendantOf"
    ]


def _run(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, *argv: str
) -> tuple[list[tuple[str, str | None]], list[tuple[int, str]]]:
    """Run ``loom *argv -o <file>``: its ``descendantOf`` edges and lines."""
    out = Path(argv[1]).with_name("out.json")
    caplog.clear()
    monkeypatch.setattr(sys, "argv", ["loom", *argv, "-o", str(out)])
    with caplog.at_level(logging.INFO, logger="pitloom"):
        assert __main__.main() == 0
    return _related(out), _said(caplog)


def _said(caplog: pytest.LogCaptureFixture) -> list[tuple[int, str]]:
    """The level and text of each ``field-not-recordable/fragment-relation``
    line."""
    return [
        (r.levelno, r.getMessage())
        for r in caplog.records
        if getattr(r, "pitloom_code", None) == _CODE
    ]


def _assert_said(said: list[tuple[int, str]], ending: str | None) -> None:
    """*said* is one ``WARNING:`` naming the model file and ending in
    *ending*, or nothing for ``None``."""
    if ending is None:
        assert not said
        return
    ((level, line),) = said
    assert level == logging.WARNING
    assert line.startswith("FORMAT=gguf FILE=")
    assert line.endswith(_CANNOT + ending)


@pytest.mark.parametrize(
    ("file_base", "card_base", "expected"),
    [
        ("org/base", None, ([], True)),
        ("org/base", "org/base", ([], True)),
        (None, "org/base", ([_RELATED], False)),
        ("org/base", "org/other", ([("org/other", _RELATED[1])], True)),
        ("m", None, ([], False)),
        ("m", "org/other", ([("org/other", _RELATED[1])], False)),
    ],
    ids=[
        "file-names-it",
        "both-name-it",
        "card-names-it",
        "each-one",
        "self",
        "self-and-card",
    ],
)
def test_a_relation_the_fragment_cannot_carry_is_said_once(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    file_base: str | None,
    card_base: str | None,
    expected: tuple[list[tuple[str, str | None]], bool],
) -> None:
    """The two routes differ on a base model the model file names: the
    SBOM made with enrichment writes the relation on it, a fragment says
    it cannot; none is said when the file names no base the SBOM draws
    (none, or the model itself). *expected*: the fragment's edges, and
    whether it warns."""
    fragment, warned = expected
    model = str(_model(tmp_path, file_base, card_base))
    enriched, said = _run(monkeypatch, caplog, "model", model, "--enrich")
    drawn = {b for b in (file_base, card_base) if b not in (None, "m")}
    assert sorted(enriched) == [(b, _RELATED[1]) for b in sorted(drawn)]
    assert not said
    fragment_edges, said = _run(monkeypatch, caplog, "enrich", model)
    assert fragment_edges == fragment
    _assert_said(said, "loom model --enrich records it" if warned else None)


def test_no_relation_read_is_none_to_say(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A card stating no relation leaves the base's edge as it is: nothing
    to say."""
    model = str(_model(tmp_path, "org/base", None, relation="license: mit\n"))
    edges, said = _run(monkeypatch, caplog, "enrich", model)
    assert not edges and not said


def test_the_library_names_its_own_call(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """``enrich_model()`` says the call that records the relation."""
    model = _model(tmp_path, "org/base", None)
    out = tmp_path / "fragment.json"
    with caplog.at_level(logging.INFO, logger="pitloom"):
        enrich_model(model, output_path=out)
    assert not _related(out)
    _assert_said(_said(caplog), "generate_model_sbom(enrich=True) records it")
