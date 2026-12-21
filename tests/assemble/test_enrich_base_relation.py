# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A local model card's ``base_model_relation`` is stated of the base
models the card names, or, when it names none, of the model file's: for
one the model file names, ``--enrich`` writes it on the ``descendantOf``;
a ``loom enrich`` or ``enrich_model()`` fragment cannot, and says so once
per base model, in the surface's wording
(``field-not-recordable/fragment-relation``). A base model only the card
names is drawn in the fragment, with the relation; one only the file
names gets none when the card names any.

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
from pitloom.assemble.spdx3._ai_base_model_stated import say_related_held
from pitloom.core.ai_metadata import AiModelMetadata
from tests.extract.ai_model.gguf_builders import STRING, UINT32, gguf_file, kv, string

pytestmark = pytest.mark.platform

_CODE = "field-not-recordable/fragment-relation"
_CANNOT = (
    ", which the model file states, is stated with a relation the model file "
    "does not state; an enrichment fragment cannot add it; "
)
_FT = "derivation: finetune"


def _model(
    tmp_path: Path,
    file_base: str | list[str] | None,
    card_base: str | None,
    relation: str = "base_model_relation: finetune\n",
) -> Path:
    """A GGUF file naming *file_base* (each at its Hub page) as its base
    models, or none, beside a card stating *relation* (a fine-tune) of
    *card_base*, or of none."""
    pytest.importorskip("gguf")
    pairs = []
    if file_base is not None:
        bases = [file_base] if isinstance(file_base, str) else file_base
        pairs = [
            kv(b"general.base_model.count", UINT32, len(bases).to_bytes(4, "little"))
        ] + [
            kv(
                f"general.base_model.{i}.repo_url".encode(),
                STRING,
                string(f"https://huggingface.co/{base}"),
            )
            for i, base in enumerate(bases)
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
    assert "m.gguf: base model " in line and "org/base" in line
    assert line.endswith(_CANNOT + ending)


@pytest.mark.parametrize(
    ("file_base", "card_base", "enriched", "fragment", "warned"),
    [
        ("org/base", None, [("org/base", _FT)], [], True),
        (
            ["org/base", "org/other"],
            "org/base",
            [("org/base", _FT), ("org/other", None)],
            [],
            True,
        ),
        (None, None, [], [], False),
        ("org/base", "org/base", [("org/base", _FT)], [], True),
        (None, "org/base", [("org/base", _FT)], [("org/base", _FT)], False),
        (
            "org/base",
            "org/other",
            [("org/base", None), ("org/other", _FT)],
            [("org/other", _FT)],
            False,
        ),
        ("m", None, [], [], False),
        ("m", "org/other", [("org/other", _FT)], [("org/other", _FT)], False),
    ],
    ids=[
        "file-names-it",
        "card-names-one-of-two",
        "none-names-one",
        "both-name-it",
        "card-names-it",
        "each-one",
        "self",
        "self-and-card",
    ],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_relation_the_fragment_cannot_carry_is_said_once(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    file_base: str | list[str] | None,
    card_base: str | None,
    enriched: list[tuple[str, str | None]],
    fragment: list[tuple[str, str | None]],
    warned: bool,
) -> None:
    """The two routes differ on a base model the model file names and the
    card's relation is of (the card names it, or names none): the SBOM
    made with enrichment writes the relation on it, a fragment says it
    cannot. A base model only the file names gets no relation when the
    card names one."""
    model = str(_model(tmp_path, file_base, card_base))
    found, said = _run(monkeypatch, caplog, "model", model, "--enrich")
    assert sorted(found, key=lambda e: e[0]) == enriched
    assert not said
    found, said = _run(monkeypatch, caplog, "enrich", model)
    assert found == fragment
    _assert_said(said, "loom model --enrich records it" if warned else None)


def test_a_card_naming_only_the_model_itself_names_none(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A card whose ``base_model`` names only the model itself names no
    base model: its relation is on the file's, and the base naming the
    model is still said (``model-field-invalid/own-base``)."""
    model = str(_model(tmp_path, "org/base", "m"))
    found, said = _run(monkeypatch, caplog, "model", model, "--enrich")
    assert found == [("org/base", _FT)] and not said
    codes = [getattr(r, "pitloom_code", None) for r in caplog.records]
    assert "model-field-invalid/own-base" in codes
    found, said = _run(monkeypatch, caplog, "enrich", model)
    assert not found
    _assert_said(said, "loom model --enrich records it")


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
    model = _model(tmp_path, "org/base", "org/base")
    out = tmp_path / "fragment.json"
    with caplog.at_level(logging.INFO, logger="pitloom"):
        enrich_model(model, output_path=out)
    assert not _related(out)
    _assert_said(_said(caplog), "generate_model_sbom(enrich=True) records it")


def test_a_fragment_says_only_the_bases_the_run_related(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Of the model file's base models, only each the run stated its
    relation of is said (a card naming none skips a base the file states a
    relation of)."""
    model = AiModelMetadata(name="m", base_models=["org/src", "org/base", "M"])
    with caplog.at_level(logging.INFO, logger="pitloom"):
        say_related_held(model, (1, 2))
        say_related_held(model, ())
    ((level, line),) = _said(caplog)
    assert level == logging.WARNING
    assert "base model org/base," in line and "org/src" not in line
